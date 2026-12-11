import copy
import os
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization

from control import mesh_host_rpc as rpc
from scripts import mesh_successor_distributed as distributed
from scripts import mesh_successor_host as host
from scripts import mesh_successor_receiver as receiver
from test_mesh_successor_receiver import prepared, snapshot, write

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned canonical admission fixture')


@pytest.fixture
def contract(prepared, monkeypatch):
    original = prepared['plan']
    root = prepared['root']/'distributed'
    root.mkdir(mode=0o700)
    key = rpc.Ed25519PrivateKey.generate()
    key_path = root/'receipt.key'
    write(key_path, key.private_bytes_raw())
    hosts, endpoints, nodes = {}, {}, {}
    for role, roles in host.ROLES.items():
        machine = original['machine_id'] if role == 'NL1' else ('b' if role == 'RU' else 'c')*32
        local = dict(schema=host.SCHEMA, role=role, machine_id=machine,
            source_sha256=receiver.pin(host.__file__)['sha256'], operation=prepared['runtime']['operation'],
            manifest_sha256=prepared['runtime']['manifest_sha256'], endpoints={},
            authority=dict(machine_id=original['machine_id'], generation=2, public=key.public_key().public_bytes_raw().hex()))
        for endpoint in sorted(roles):
            item = original['endpoints'][endpoint]
            route = copy.deepcopy(item['route'])
            ssh_key = rpc.Ed25519PrivateKey.generate()
            route['identity'] = write(root/(endpoint+'-ssh.key'), ssh_key.private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()))
            public = ssh_key.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
            fingerprint = 'SHA256:'+distributed.base64.b64encode(distributed.hashlib.sha256(
                distributed.base64.b64decode(public.split()[1])).digest()).decode().rstrip('=')
            local['endpoints'][endpoint] = dict(entrypoint=item['entrypoint'], kind=item['kind'], key=dict(fingerprint=fingerprint))
            endpoints[endpoint] = dict(entrypoint=item['entrypoint'], route=route)
        configuration = write(root/(role+'-host.json'), local)
        peer = dict(target=machine, role=role, controller=original['machine_id'], generation=2)
        hosts[role] = dict(configuration=configuration, peer=write(root/(role+'-peer.json'), rpc.canonical(peer)),
                           observe='successor-observe', closed='successor-closed', activate='successor-activate')
        nodes[role] = dict(result='INACTIVE', plan_sha256=configuration['sha256'],
            source_sha256=local['source_sha256'], machine_id=machine, role=role,
            boot_id=original['boot_id'], endpoints_sha256=rpc.digest(role.encode()), boot_qualified=True,
            fences_sha256='f'*64, old_closed=True, certificate=None)
    plan = dict(schema=distributed.SCHEMA, root=str(root), source_sha256=receiver.pin(distributed.__file__)['sha256'],
        dependencies=distributed.dependencies(), python=original['python'], machine_id=original['machine_id'],
        generation=2, operation=prepared['runtime']['operation'], manifest_sha256=prepared['runtime']['manifest_sha256'],
        authority_key=str(key_path), authority_public=key.public_key().public_bytes_raw().hex(), hosts=hosts, endpoints=endpoints)
    plan['maintenance'] = {role: dict(policy=write(root/(role+'-maintenance.json'),
        dict(schema=distributed.maintenance.SCHEMA, source_sha256=receiver.pin(distributed.maintenance.__file__)['sha256'],
             host=hosts[role]['configuration'], cycle_seconds=600)), source_sha256='e'*64,
        route=dict(key=endpoints[role]['route']['identity'], known_hosts=endpoints[role]['route']['known_hosts'],
                   target='root@'+endpoints[role]['route']['host'])) for role in ('NL1', 'NL2')}
    path = root/'plan.json'
    expected = write(path, plan)['sha256']
    config = prepared['config']
    config['successor_receiver'] = dict(script=receiver.pin(distributed.__file__), plan=dict(path=str(path), sha256=expected))
    local, chat = endpoints['NL1'], endpoints['chat']['route']
    config['api_bindings'] = dict(registration_entry=receiver.pin(local['entrypoint']),
        registration_key=local['route']['identity'], registration_hosts=local['route']['known_hosts'])
    config['publishers']['chat']['bindings'].update({'chat-sync-key': chat['identity'], 'chat-known-hosts': chat['known_hosts']})
    config['publishers']['paid']['commands'] = write(root/'commands.json', {name: receiver.route_command(endpoints[role]['route'])
        for role, name in dict(RU='gateway-ru', NL1='nl-amsterdam-1', NL2='nl-amsterdam-2').items()})
    config_pin = write(Path(prepared['config_pin']['path']), config)
    runtime = prepared['runtime']
    runtime['pinnedconfigs']['normal_target'] = config_pin
    runtime_pin = write(prepared['runtime_path'], runtime)['sha256']
    admission = prepared['admission']
    admission['plan_sha256'] = runtime_pin
    admission['effect_id'] = rpc.digest(rpc.canonical(dict(operation=runtime['operation'], plan_sha256=runtime_pin,
                                                         config_sha256=config_pin['sha256'])))
    admission['snapshot']['runtime_sha256'] = config_pin['sha256']
    admission_pin = write(prepared['admission_path'], admission)['sha256']
    write(prepared['claim'], dict(admission, successor='NL1', plan_sha256=admission['operation_plan_sha256']))
    calls = []
    options = dict(lose_after=None, unresolved=None, proven_pending=False)

    class Peer:
        def __init__(self, value): self.config = value

        def call(self, action, payload, boot):
            role = self.config['role']
            node = nodes[role]
            calls.append((role, action, copy.deepcopy(payload)))
            identity = dict(machine_id=node['machine_id'], role=role, boot_id=node['boot_id'])
            if action == 'status':
                return dict(body=dict(identity=identity, result=dict(unresolved=int(options['unresolved'] == role),
                    pending='e'*64 if options['unresolved'] == role and options['proven_pending'] else None)))
            assert boot == node['boot_id']
            if action == 'reconcile':
                assert options['proven_pending'] and options['unresolved'] == role and node['result'] == 'ACTIVE'
                options['unresolved'] = None
                return dict(body=dict(identity=identity, result=dict(state='COMPLETED', replay_permitted=False)))
            if action == 'qualify':
                assert options['unresolved'] != role
                return dict(body=dict(identity=identity, result=dict(result='LOCAL_RUNTIME_QUALIFIED')))
            if action == 'successor-activate':
                assert node['result'] == 'INACTIVE'
                node.update(result='ACTIVE', certificate=payload)
                if options['lose_after'] == role: raise ConnectionError('response lost after actual acceptance')
            else:
                assert action == 'observe' and payload['name'] in ('successor-observe', 'successor-closed')
            return dict(body=dict(identity=identity, result=copy.deepcopy(node)))

    monkeypatch.setattr(distributed, 'Peer', Peer)
    return dict(prepared=prepared, plan=plan, path=path, pin=expected, key=key, nodes=nodes, calls=calls, options=options,
        runtime_path=prepared['runtime_path'], runtime_pin=runtime_pin, admission_path=prepared['admission_path'],
        admission_pin=admission_pin)


def activate(contract):
    return distributed.activate(contract['path'], contract['pin'], contract['runtime_path'], contract['runtime_pin'],
                                contract['admission_path'], contract['admission_pin'])


def prepare(contract):
    assert distributed.prepare(contract['path'], contract['pin'])['result'] == 'INACTIVE'


def test_actual_canonical_claim_issues_only_bound_host_certificates(contract):
    prepare(contract)
    result = activate(contract)
    assert result['result'] == 'ACTIVE'
    assert result['admission_sha256'] == contract['admission_pin']
    for role, node in contract['nodes'].items():
        value = rpc.verified(node['certificate'], contract['plan']['authority_public'])
        assert value['purpose'] == host.ADMISSION
        assert value['role'] == role and value['target'] == node['machine_id']
        assert value['host_plan_sha256'] == node['plan_sha256']
        assert value['contract_sha256'] == contract['pin']
        assert value['expires_at'] <= contract['prepared']['admission']['expires_at']
    before = snapshot(Path(contract['plan']['root']))
    assert distributed.observe(contract['path'], contract['pin']) == result
    assert snapshot(Path(contract['plan']['root'])) == before
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): activate(contract)
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 3


def test_missing_canonical_authority_never_issues_or_invokes(contract):
    prepare(contract)
    contract['prepared']['claim'].unlink()
    with pytest.raises(FileNotFoundError): activate(contract)
    assert not (Path(contract['plan']['root'])/'activation-intent.json').exists()
    assert not any(action == 'successor-activate' for role, action, payload in contract['calls'])


@pytest.mark.parametrize('bad', ['generation', 'target', 'controller', 'role'])
def test_pinned_peer_must_match_local_contract_not_just_trusted_key(contract, bad):
    plan = contract['plan']
    binding = plan['hosts']['RU']['peer']
    peer = receiver.parsed(binding['path'])
    peer[bad] = 999 if bad == 'generation' else 'd'*32
    plan['hosts']['RU']['peer'] = write(Path(binding['path']), rpc.canonical(peer))
    contract['pin'] = write(contract['path'], plan)['sha256']
    with pytest.raises(ValueError, match='PEER_BINDING'): prepare(contract)


@pytest.mark.parametrize('bad', ['boot_qualified', 'old_closed'])
def test_unqualified_boot_or_old_writer_blocks_before_any_mutation(contract, bad):
    prepare(contract)
    contract['nodes']['NL2'][bad] = False
    with pytest.raises(ValueError, match='FRESH_LOCAL_OBSERVATION'): activate(contract)
    assert not (Path(contract['plan']['root'])/'activation-intent.json').exists()


def test_wrong_forced_business_key_is_rejected(contract):
    plan = contract['plan']
    plan['endpoints']['RU']['route']['identity'] = plan['endpoints']['NL2']['route']['identity']
    contract['pin'] = write(contract['path'], plan)['sha256']
    with pytest.raises(ValueError, match='NATIVE_KEY_IDENTITY'): prepare(contract)


def test_last_response_loss_is_independently_observed_without_mutation_replay(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'NL2'
    with pytest.raises(ConnectionError): activate(contract)
    before = snapshot(Path(contract['plan']['root']))
    assert distributed.observe(contract['path'], contract['pin'])['result'] == 'ACTIVE'
    assert snapshot(Path(contract['plan']['root'])) == before
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): activate(contract)
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 3


def test_partial_acceptance_is_unknown_and_cannot_replay_or_reopen(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): distributed.observe(contract['path'], contract['pin'])
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): activate(contract)
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 1
    assert contract['nodes']['RU']['result'] == 'ACTIVE'
    assert contract['nodes']['NL1']['result'] == 'INACTIVE'


def test_unresolved_rpc_has_no_implicit_retry_or_settlement(contract):
    prepare(contract)
    contract['options']['unresolved'] = 'NL1'
    with pytest.raises(ValueError, match='RPC_UNRESOLVED'): activate(contract)
    assert not (Path(contract['plan']['root'])/'activation-intent.json').exists()


def test_stale_independent_observation_is_not_admission(contract, monkeypatch):
    prepare(contract)
    original = distributed.Peer.call

    def stale(peer, action, payload, boot):
        value = original(peer, action, payload, boot)
        if action == 'observe': value['body']['result']['boot_id'] = 'stale-boot'
        return value

    monkeypatch.setattr(distributed.Peer, 'call', stale)
    with pytest.raises(ValueError, match='FRESH_LOCAL_OBSERVATION'): activate(contract)
    assert not (Path(contract['plan']['root'])/'activation-intent.json').exists()


def test_forward_recovery_executes_only_proven_unattempted_hosts(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    original = (Path(contract['plan']['root'])/'activation-intent.json').read_bytes()
    contract['options']['lose_after'] = None
    assert distributed.recover(contract['path'], contract['pin'])['result'] == 'ACTIVE'
    assert distributed.recover(contract['path'], contract['pin'])['result'] == 'ACTIVE'
    assert (Path(contract['plan']['root'])/'activation-intent.json').read_bytes() == original
    assert [role for role, action, payload in contract['calls'] if action == 'successor-activate'] == ['RU', 'NL1', 'NL2']


def test_forward_recovery_cannot_retry_attempted_but_unconfirmed_host(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    contract['nodes']['RU'].update(result='INACTIVE', certificate=None)
    before = snapshot(Path(contract['plan']['root']))
    with pytest.raises(ValueError, match='ATTEMPTED_UNKNOWN_NO_REPLAY'):
        distributed.recover(contract['path'], contract['pin'])
    assert snapshot(Path(contract['plan']['root'])) == before
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 1


def test_expired_grant_never_extends_or_mutates_unattempted_participant(contract, monkeypatch):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    expires = contract['nodes']['RU']['certificate']['body']['expires_at']
    monkeypatch.setattr(distributed.time, 'time', lambda: expires+1)
    before = snapshot(Path(contract['plan']['root']))
    with pytest.raises(ValueError, match='EXACT_SEPARATE_ADMISSION|GRANT_EXPIRED'):
        distributed.recover(contract['path'], contract['pin'])
    assert snapshot(Path(contract['plan']['root'])) == before
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 1


def test_fully_accepted_lost_response_recovers_after_grant_expiry_without_reexecution(contract, monkeypatch):
    prepare(contract)
    contract['options']['lose_after'] = 'NL2'
    with pytest.raises(ConnectionError): activate(contract)
    expires = contract['nodes']['NL2']['certificate']['body']['expires_at']
    monkeypatch.setattr(distributed.time, 'time', lambda: expires+1000)
    assert distributed.recover(contract['path'], contract['pin'])['result'] == 'ACTIVE'
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 3


def test_unresolved_remote_record_prevents_forward_recovery(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    contract['options']['unresolved'] = 'RU'
    before = snapshot(Path(contract['plan']['root']))
    with pytest.raises(ValueError, match='RPC_UNRESOLVED'):
        distributed.recover(contract['path'], contract['pin'])
    assert snapshot(Path(contract['plan']['root'])) == before


def test_forward_recovery_reconciles_proven_effect_without_reactivation(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    contract['options'].update(unresolved='RU', proven_pending=True, lose_after=None)
    assert distributed.recover(contract['path'], contract['pin'])['result'] == 'ACTIVE'
    assert sum(action == 'successor-activate' for role, action, payload in contract['calls']) == 3
    assert sum(action == 'reconcile' for role, action, payload in contract['calls']) == 1


def test_forward_recovery_never_reconciles_absent_business_effect(contract):
    prepare(contract)
    contract['options']['lose_after'] = 'RU'
    with pytest.raises(ConnectionError): activate(contract)
    contract['options'].update(unresolved='RU', proven_pending=True)
    contract['nodes']['RU']['result'] = 'INACTIVE'
    with pytest.raises(ValueError, match='RECONCILIATION_NOT_PROVEN'):
        distributed.recover(contract['path'], contract['pin'])
    assert not any(action == 'reconcile' for role, action, payload in contract['calls'])
