import os
from pathlib import Path
import shutil
import time

import pytest
from cryptography.exceptions import InvalidSignature

from control import capture_receiver, mesh_host_rpc as rpc
from control.capture_gate import GateError, initialize
from scripts import mesh_successor_host as host
from scripts import mesh_successor_receiver as receiver
from test_mesh_successor_receiver import prepared, snapshot, write

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='physical successor host root-owned fixture')


@pytest.fixture
def local(prepared, monkeypatch):
    original = prepared['plan']
    root = prepared['root']
    role = 'NL2'
    for name in ('prepared.json', 'prepare-intent.json', 'controller.lock'):
        (root/name).unlink()
    endpoints, policies, files = {}, {}, []
    for name, old in original['endpoints'].items():
        if name != role:
            shutil.rmtree(Path(old['entrypoint']).parent)
            continue
        item = {key: value for key, value in old.items() if key not in ('view', 'route')}
        Path(item['entrypoint']).unlink()
        Path(old['route']['identity']['path']).unlink()
        shutil.rmtree(item['gate'])
        shutil.rmtree(item['old_gate'])
        gate = initialize(Path(item['old_gate']))
        policy = write(root/(name+'-old-policy.json'), dict(schema=1, generation='old-native-generation',
                                                         capture_gate=str(gate.directory)))
        files.append(write(Path(item['old_entrypoint']), b'raise SystemExit(75)\n'))
        endpoints[name], policies[name] = item, policy
    key = rpc.Ed25519PrivateKey.generate()
    plan = dict(schema=host.SCHEMA, root=str(root), source_sha256=receiver.pin(host.__file__)['sha256'],
        role=role, machine_id=original['machine_id'], python=original['python'], dependencies=host.dependencies(),
        endpoints=endpoints, authority=dict(machine_id='b'*32, public=key.public_key().public_bytes_raw().hex(), generation=7),
        operation='native-successor-physical-test', manifest_sha256='e'*64, old_policies=policies,
        boot_fences=dict(files=files, units={}), api_unit=None)
    path = root/'host-plan.json'
    pin = write(path, plan)['sha256']
    monkeypatch.setenv('SSH_CONNECTION', '127.0.0.1 1 127.0.0.1 22')
    monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'register')
    return plan, path, pin, key


def close_old(local):
    plan, path, pin, key = local
    for role, binding in plan['old_policies'].items():
        gate = host.Gate(plan['endpoints'][role]['old_gate'])
        capture_receiver.close_admission(gate, Path(binding['path']), binding['sha256'], plan['operation'], plan['manifest_sha256'])


def grant(local, **changes):
    plan, path, pin, key = local
    value = dict(purpose=host.ADMISSION, issuer=plan['authority']['machine_id'], generation=7,
        target=plan['machine_id'], role=plan['role'], host_plan_sha256=pin, contract_sha256='a'*64,
        operation=plan['operation'], manifest_sha256=plan['manifest_sha256'], effect_id='b'*64,
        admission_sha256='c'*64, runtime_plan_sha256='d'*64,
        snapshot={name: plan['authority']['machine_id'] if name == 'machine_id' else 'f'*64 for name in receiver.SNAPSHOT},
        issued_at=int(time.time())-1, expires_at=int(time.time())+60, boot_fences_sha256=host.fences(plan, closed=True))
    value.update(changes)
    return rpc.signed(value, key)


def ready(local):
    plan, path, pin, key = local
    assert host.prepare(path, pin)['result'] == 'INACTIVE'
    assert host.qualify(path, pin)['boot_qualified'] is True
    close_old(local)
    return plan, path, pin, key


def test_local_native_effect_needs_signed_admission_and_no_foreign_files(local):
    plan, path, pin, key = ready(local)
    item = plan['endpoints']['NL2']
    with pytest.raises(ValueError, match='INACTIVE'):
        host.dispatch(path, pin, 'NL2')
    assert host.activate(path, pin, grant(local))['result'] == 'ACTIVE'
    host.dispatch(path, pin, 'NL2')
    assert (Path(item['entrypoint']).parent/'effect').read_bytes() == b'actual child effect'
    assert not list((Path(item['gate'])/'pending').iterdir())
    assert not any((Path(plan['root'])/name).exists() for name in ('RU', 'NL1', 'chat'))
    before = snapshot(Path(plan['root']))
    assert host.observe(path, pin)['boot_qualified'] is True
    assert snapshot(Path(plan['root'])) == before


@pytest.mark.parametrize('bad', ['generation', 'target', 'issuer', 'role', 'snapshot', 'host_plan_sha256',
                                  'expires_at', 'issued_at', 'manifest_sha256', 'boot_fences_sha256'])
def test_foreign_expired_or_stale_admission_is_refused(local, bad):
    plan, path, pin, key = ready(local)
    values = dict(generation=6, target='c'*32, issuer='c'*32, role='RU', snapshot={}, host_plan_sha256='a'*64,
                  expires_at=1, issued_at=int(time.time())+60, manifest_sha256='c'*64, boot_fences_sha256='c'*64)
    with pytest.raises(ValueError):
        host.activate(path, pin, grant(local, **{bad: values[bad]}))
    assert not (Path(plan['root'])/'activation-intent.json').exists()


def test_no_activation_before_permanent_local_old_fence(local):
    plan, path, pin, key = local
    host.prepare(path, pin)
    host.qualify(path, pin)
    with pytest.raises(FileNotFoundError):
        host.fences(plan, closed=True)
    assert not (Path(plan['root'])/'active.json').exists()


def test_wrong_signer_and_modified_signature_cannot_admit(local):
    plan, path, pin, key = ready(local)
    certificate = grant(local)
    certificate['signature'] = '00'*64
    with pytest.raises((ValueError, InvalidSignature)):
        host.activate(path, pin, certificate)
    assert not (Path(plan['root'])/'active.json').exists()


def test_reboot_needs_actual_fresh_local_qualification_without_reactivation(local, monkeypatch, tmp_path):
    plan, path, pin, key = ready(local)
    host.activate(path, pin, grant(local))
    saved = (Path(plan['root'])/'active.json').read_bytes()
    boot = tmp_path/'new-boot-id'
    write(boot, b'11111111-2222-3333-4444-555555555555\n')
    monkeypatch.setattr(receiver, 'BOOT', boot)
    assert host.observe(path, pin)['boot_qualified'] is False
    with pytest.raises(ValueError, match='BOOT_NOT_QUALIFIED'):
        host.dispatch(path, pin, 'NL2')
    assert host.qualify(path, pin)['boot_qualified'] is True
    host.dispatch(path, pin, 'NL2')
    assert (Path(plan['root'])/'active.json').read_bytes() == saved
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        host.activate(path, pin, grant(local))


@pytest.mark.parametrize('target', ['old', 'new'])
def test_unsettled_operation_survives_and_prevents_requalification(local, target):
    plan, path, pin, key = ready(local)
    host.activate(path, pin, grant(local))
    item = plan['endpoints']['NL2']
    directory = Path(item['old_gate'] if target == 'old' else item['gate'])
    write(directory/'pending'/('a'*32), b'uncertain-native-effect')
    before = (Path(plan['root'])/'qualified.json').read_bytes()
    with pytest.raises(GateError, match='UNSETTLED'):
        host.qualify(path, pin)
    assert (directory/'pending'/('a'*32)).read_bytes() == b'uncertain-native-effect'
    assert (Path(plan['root'])/'qualified.json').read_bytes() == before


def test_partial_activation_is_retained_and_never_replayed(local, monkeypatch):
    plan, path, pin, key = ready(local)
    original = host.save

    def failed(path, value):
        if path.name == 'active.json': raise OSError('simulated lost write')
        return original(path, value)

    monkeypatch.setattr(host, 'save', failed)
    with pytest.raises(OSError): host.activate(path, pin, grant(local))
    before = snapshot(Path(plan['root']))
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): host.observe(path, pin)
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): host.activate(path, pin, grant(local))
    assert snapshot(Path(plan['root'])) == before


def boot_binding_fixture(local, monkeypatch):
    plan, path, expected, key = ready(local)
    root = Path(plan['root'])
    journal = root/'rpc'
    journal.mkdir(mode=0o700)
    receipt = rpc.Ed25519PrivateKey.generate()
    receipt_path = root/'receipt.key'
    write(receipt_path, receipt.private_bytes_raw())
    config = dict(schema=rpc.PURPOSE, root=str(journal), machine_id=plan['machine_id'], role=plan['role'],
        generation=plan['authority']['generation'], controller={name: plan['authority'][name] for name in ('machine_id', 'public')},
        receipt_key=str(receipt_path), receipt_public=receipt.public_key().public_bytes_raw().hex(),
        **host.rpc_bindings(path, expected))
    config_path = root/'rpc.json'
    config_pin = write(config_path, rpc.canonical(config))
    unit_raw = host.boot_unit(path, expected).encode()
    unit_pin = dict(path='/etc/systemd/system/fc-mesh-test-local.service', sha256=rpc.digest(unit_raw))
    original = receiver.pinned

    def pinned(binding, *args, **kwargs):
        return unit_raw if binding == unit_pin else original(binding, *args, **kwargs)

    monkeypatch.setattr(receiver, 'pinned', pinned)
    monkeypatch.setattr(rpc, 'MACHINE', receiver.MACHINE)
    binding = dict(rpc=config_pin, local_unit=dict(name='fc-mesh-test-local.service', fragment=unit_pin))
    binding_path = root/'boot-binding.json'
    pin = write(binding_path, binding)['sha256']
    return path, expected, binding_path, pin, config, binding


def test_rpc_boot_unit_binds_exact_local_predecessor_and_keeps_hardening(local, monkeypatch):
    path, expected, binding_path, pin, config, binding = boot_binding_fixture(local, monkeypatch)
    unit = host.rpc_boot_unit(path, expected, binding_path, pin)
    assert 'Requires=fc-mesh-test-local.service\nAfter=fc-mesh-test-local.service\n' in unit
    assert 'CapabilityBoundingSet=\n' in unit and 'ProtectSystem=strict\n' in unit
    assert ' rpc-boot --boot-binding '+str(binding_path)+' --boot-binding-sha256 '+pin in unit
    assert 'activate' not in unit and 'Restart=' not in unit


@pytest.mark.parametrize('bad', ['generation', 'controller', 'handlers', 'root'])
def test_rpc_boot_rejects_foreign_or_rebound_configuration(local, monkeypatch, bad):
    path, expected, binding_path, pin, config, binding = boot_binding_fixture(local, monkeypatch)
    if bad == 'generation':
        config['generation'] += 1
    elif bad == 'controller':
        config['controller']['machine_id'] = 'c'*32
    elif bad == 'handlers':
        config['qualification']['argv'][-1] = 'prepare'
    else:
        external = Path(config['root']).parents[1]/'external-rpc'
        external.mkdir(mode=0o700)
        config['root'] = str(external)
    binding['rpc'] = write(Path(binding['rpc']['path']), rpc.canonical(config))
    pin = write(binding_path, binding)['sha256']
    with pytest.raises(ValueError, match='HOST_SUCCESSOR_RPC_BOOT'):
        host.rpc_boot_unit(path, expected, binding_path, pin)


def test_rpc_boot_refuses_failed_predecessor_without_running_qualifier(local, monkeypatch):
    path, expected, binding_path, pin, config, binding = boot_binding_fixture(local, monkeypatch)
    monkeypatch.delenv('SSH_CONNECTION')
    monkeypatch.delenv('SSH_ORIGINAL_COMMAND')
    monkeypatch.setattr(host, 'command', lambda *args, **kwargs: 'LoadState=loaded\nActiveState=failed\n')
    before = snapshot(Path(local[0]['root']))
    with pytest.raises(ValueError, match='BOOT_PREDECESSOR_UNIT'):
        host.rpc_boot(path, expected, binding_path, pin)
    assert snapshot(Path(local[0]['root'])) == before


def test_removed_old_fence_blocks_new_dispatch(local):
    plan, path, pin, key = ready(local)
    host.activate(path, pin, grant(local))
    (Path(plan['endpoints']['NL2']['old_gate'])/'receiver-closed.json').unlink()
    with pytest.raises(FileNotFoundError): host.dispatch(path, pin, 'NL2')


def test_unknown_prepare_cannot_be_replayed(local):
    plan, path, pin, key = local
    host.prepare(path, pin)
    before = snapshot(Path(plan['root']))
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'): host.prepare(path, pin)
    assert snapshot(Path(plan['root'])) == before


@pytest.mark.parametrize('field', ['view', 'route'])
def test_foreign_namespace_or_client_private_key_is_not_a_host_input(local, field):
    plan, path, pin, key = local
    plan['endpoints']['NL2'][field] = {'pid': 1}
    pin = write(path, plan)['sha256']
    with pytest.raises(ValueError, match='ENDPOINT_FIELDS'): host.prepare(path, pin)


def test_existing_admission_survives_grant_expiry_but_cannot_be_reused(local, monkeypatch):
    plan, path, pin, key = ready(local)
    certificate = grant(local)
    host.activate(path, pin, certificate)
    saved = (Path(plan['root'])/'active.json').read_bytes()
    monkeypatch.setattr(host.time, 'time', lambda: certificate['body']['expires_at']+1000)
    assert host.qualify(path, pin)['boot_qualified'] is True
    host.dispatch(path, pin, 'NL2')
    assert (Path(plan['root'])/'active.json').read_bytes() == saved
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        host.activate(path, pin, certificate)


def test_current_qualification_does_not_drain_or_settle_new_pending_effect(local):
    plan, path, pin, key = ready(local)
    host.activate(path, pin, grant(local))
    pending = Path(plan['endpoints']['NL2']['gate'])/'pending'/('a'*32)
    write(pending, b'uncertain-effect')
    before = snapshot(Path(plan['root']))
    assert host.observe(path, pin)['boot_qualified'] is True
    assert snapshot(Path(plan['root'])) == before
    with pytest.raises(GateError, match='UNSETTLED'):
        host.qualify(path, pin)


@pytest.mark.parametrize('bad', ['NeedDaemonReload=yes', 'ActiveState=active', 'MainPID=123',
                               'Job=123 start', 'DropInPaths=/different', 'FragmentPath=/different'])
def test_old_pid1_profile_must_be_exact_and_inactive(local, monkeypatch, bad):
    plan, path, pin, key = ready(local)
    fragment = write(Path(plan['root'])/'old-writer.service', b'[Unit]\nDescription=old writer\n')
    dropin = write(Path(plan['root'])/'fence.conf', b'[Service]\nExecStart=\nExecStart=/bin/false\n')
    plan['boot_fences']['units'] = {'fc-mesh-old-writer.service': dict(fragment=fragment, dropins=[dropin])}
    valid = dict(LoadState='loaded', NeedDaemonReload='no', ActiveState='inactive', MainPID='0', Job='',
                 FragmentPath=fragment['path'], DropInPaths=dropin['path'])
    monkeypatch.setattr(host, 'command', lambda *args, **kwargs: '\n'.join(f'{name}={value}' for name, value in valid.items()))
    assert host.fences(plan, closed=True)
    name, value = bad.split('=', 1)
    valid[name] = value
    with pytest.raises(ValueError, match='OLD_UNIT_PROFILE|OLD_WRITER_RUNNING'):
        host.fences(plan, closed=True)


def test_planned_retirement_profile_is_exact_and_cannot_reopen_after_close(local, monkeypatch):
    from scripts import mesh_receiver_retirement as retirement
    plan, path, pin, key = local
    directory = Path(plan['root'])/'systemd'
    directory.mkdir(mode=0o700)
    monkeypatch.setattr(host, 'SYSTEMD_ROOT', directory)
    unit = 'fc-mesh-old-writer.service'
    fragment = write(directory/unit, b'[Service]\nExecStart=/bin/false\n')
    marker = str(Path(plan['endpoints']['NL2']['old_gate'])/'receiver-closed.json')
    future = host.retirement_fence(unit, marker)
    plan['boot_fences']['units'] = {unit: dict(fragment=fragment, dropins=[], retirement=future)}
    properties = dict(LoadState='loaded', NeedDaemonReload='no', ActiveState='active', MainPID='123', Job='',
                      FragmentPath=fragment['path'], DropInPaths='')
    monkeypatch.setattr(host, 'command', lambda *args, **kwargs:
        '\n'.join(f'{name}={value}' for name, value in properties.items()))
    before = host.fences(plan, closed=False)
    close_old(local)
    with pytest.raises(ValueError, match='RETIREMENT_FENCE_MISSING'):
        host.fences(plan, closed=False)
    Path(future['path']).parent.mkdir(mode=0o700)
    assert write(Path(future['path']), retirement.fence_bytes(marker))['sha256'] == future['sha256']
    with pytest.raises(ValueError, match='OLD_UNIT_PROFILE'):
        host.fences(plan, closed=False)
    properties['DropInPaths'] = future['path']
    assert host.fences(plan, closed=False) == before
    with pytest.raises(ValueError, match='OLD_WRITER_RUNNING'):
        host.fences(plan, closed=True)
    properties.update(ActiveState='inactive', MainPID='0')
    assert host.fences(plan, closed=True) == before
    properties['DropInPaths'] += ' /unexpected.conf'
    with pytest.raises(ValueError, match='OLD_UNIT_PROFILE'):
        host.fences(plan, closed=True)
    properties['DropInPaths'] = future['path']
    Path(future['path']).write_bytes(b'[Unit]\nRefuseManualStart=no\n')
    with pytest.raises(ValueError):
        host.fences(plan, closed=True)
    Path(future['path']).unlink()
    properties['DropInPaths'] = ''
    with pytest.raises(ValueError, match='RETIREMENT_FENCE_MISSING'):
        host.fences(plan, closed=True)


@pytest.mark.parametrize('change', ['path', 'sha256', 'closed_path'])
def test_retirement_future_binding_cannot_select_another_unit_or_gate(local, monkeypatch, change):
    plan, path, pin, key = local
    directory = Path(plan['root'])/'systemd'
    directory.mkdir(mode=0o700)
    monkeypatch.setattr(host, 'SYSTEMD_ROOT', directory)
    unit = 'fc-mesh-old-writer.service'
    fragment = write(directory/unit, b'[Service]\nExecStart=/bin/false\n')
    future = host.retirement_fence(unit, str(Path(plan['endpoints']['NL2']['old_gate'])/'receiver-closed.json'))
    future[change] = 'a' * 64 if change == 'sha256' else '/another/receiver-closed.json'
    plan['boot_fences']['units'] = {unit: dict(fragment=fragment, dropins=[], retirement=future)}
    with pytest.raises(ValueError, match='RETIREMENT_BINDING'):
        host.fences(plan, closed=False)


def test_foreign_machine_cannot_prepare_local_role(local, monkeypatch, tmp_path):
    plan, path, pin, key = local
    machine = tmp_path/'foreign-machine'
    write(machine, b'cccccccccccccccccccccccccccccccc\n')
    monkeypatch.setattr(receiver, 'MACHINE', machine)
    with pytest.raises(ValueError, match='LOCAL_ROLES'):
        host.prepare(path, pin)
    assert not (Path(plan['root'])/'prepare-intent.json').exists()


def identity(local):
    plan, path, pin, key = local
    return dict(machine_id=plan['machine_id'], role=plan['role'], generation=plan['authority']['generation'],
                config_sha256='a'*64, boot_id=receiver.BOOT.read_text().strip())


def test_rpc_qualifier_requires_existing_actual_local_boot_check(local):
    plan, path, pin, key = local
    host.prepare(path, pin)
    with pytest.raises(ValueError, match='BOOT_NOT_QUALIFIED'): host.rpc_qualify(path, pin, identity(local))
    host.qualify(path, pin)
    before = snapshot(Path(plan['root']))
    assert host.rpc_qualify(path, pin, identity(local))['result'] == 'LOCAL_RUNTIME_QUALIFIED'
    assert snapshot(Path(plan['root'])) == before


def test_rpc_authorizer_binds_business_admission_or_read_only_allowlist(local):
    plan, path, pin, key = ready(local)
    current = identity(local)
    request = dict(purpose=rpc.PURPOSE, controller=plan['authority']['machine_id'], target=plan['machine_id'],
        generation=7, config_sha256=current['config_sha256'], boot_id=current['boot_id'],
        action='successor-activate', payload=grant(local))
    payload = dict(identity=current, request=request)
    assert host.rpc_authorize(path, pin, payload)['admission_sha256'] == 'c'*64
    request.update(action='observe', payload=dict(name='successor-observe', value=None))
    assert host.rpc_authorize(path, pin, payload)['admission_sha256'] == pin
    request['action'] = 'arbitrary-command'
    with pytest.raises(ValueError, match='ALLOWLIST'): host.rpc_authorize(path, pin, payload)
    assert not (Path(plan['root'])/'active.json').exists()


def reconciliation_request(local, certificate):
    plan, path, pin, key = local
    current = identity(local)
    return dict(identity=current, request=dict(purpose=rpc.PURPOSE, controller=plan['authority']['machine_id'],
        target=plan['machine_id'], generation=plan['authority']['generation'], config_sha256=current['config_sha256'],
        action='successor-activate', payload=certificate, issued_at=int(time.time())-1, deadline=int(time.time())+30))


def test_reconciliation_reads_exact_durable_activation_without_replaying(local, monkeypatch):
    plan, path, pin, key = ready(local)
    certificate = grant(local)
    payload = reconciliation_request(local, certificate)
    host.activate(path, pin, certificate)
    monkeypatch.setattr(host.time, 'time', lambda: certificate['body']['expires_at']+1000)
    before = snapshot(Path(plan['root']))
    result = host.rpc_reconcile(path, pin, payload)
    assert result['result'] == 'PROVEN_COMPLETED' and result['value']['result'] == 'ACTIVE'
    assert result['request_sha256'] == rpc.digest(rpc.canonical(payload['request']))
    assert snapshot(Path(plan['root'])) == before


@pytest.mark.parametrize('defect', ['inactive', 'partial', 'different-certificate', 'wrong-generation', 'wrong-window', 'missing-fence'])
def test_reconciliation_never_settles_unproven_activation(local, defect):
    plan, path, pin, key = ready(local)
    certificate = grant(local)
    payload = reconciliation_request(local, certificate)
    if defect != 'inactive': host.activate(path, pin, certificate)
    if defect == 'partial': (Path(plan['root'])/'active.json').unlink()
    if defect == 'different-certificate': payload['request']['payload'] = grant(local, effect_id='e'*64)
    if defect == 'wrong-generation': payload['request']['generation'] += 1
    if defect == 'wrong-window': payload['request']['deadline'] = 1
    if defect == 'missing-fence': (Path(plan['endpoints']['NL2']['old_gate'])/'receiver-closed.json').unlink()
    before = snapshot(Path(plan['root']))
    with pytest.raises((ValueError, FileNotFoundError)): host.rpc_reconcile(path, pin, payload)
    assert snapshot(Path(plan['root'])) == before


@pytest.mark.parametrize('bad', ['machine_id', 'role', 'generation', 'boot_id'])
def test_rpc_local_identity_cannot_be_substituted(local, bad):
    plan, path, pin, key = ready(local)
    value = identity(local)
    value[bad] = 8 if bad == 'generation' else 'foreign'
    with pytest.raises(ValueError, match='RPC_IDENTITY'): host.rpc_qualify(path, pin, value)


def test_boot_unit_requalifies_without_activation_or_broad_capabilities(local):
    plan, path, pin, key = ready(local)
    unit = host.boot_unit(path, pin)
    assert '--plan-sha256 '+pin+' qualify\n' in unit
    assert ' activate' not in unit
    assert 'CapabilityBoundingSet=\n' in unit
    assert 'ProtectSystem=strict\n' in unit and 'NoNewPrivileges=yes\n' in unit
    assert 'WantedBy=multi-user.target\n' in unit


def test_closed_preflight_reads_actual_local_fence(local):
    plan, path, pin, key = local
    host.prepare(path, pin)
    host.qualify(path, pin)
    assert host.observe(path, pin)['old_closed'] is False
    with pytest.raises(FileNotFoundError): host.observe(path, pin, closed=True)
    close_old(local)
    before = snapshot(Path(plan['root']))
    assert host.observe(path, pin, closed=True)['old_closed'] is True
    assert snapshot(Path(plan['root'])) == before


def test_generated_rpc_actions_are_pinned_allowlisted_and_read_only_when_required(local):
    plan, path, pin, key = ready(local)
    bindings = host.rpc_bindings(path, pin)
    assert set(bindings['actions']) == {'successor-activate'}
    assert bindings['actions']['successor-activate']['mutating'] is True
    assert bindings['actions']['successor-activate']['terminal_results'] == ['ACTIVE']
    for action in [bindings['qualification'], bindings['authorization'], *bindings['observations'].values()]:
        assert action['mutating'] is False
        assert '--plan-sha256' in action['argv'] and pin in action['argv']
        assert dict(path=str(path), sha256=pin) in action['pins']
        assert host.dependencies() == action['pins'][3:]
