"""Join actual physical retirement gates to inactive successor endpoints."""
import base64
import json
import os
from pathlib import Path
import sys

from control import capture_mailbox, mesh_host_rpc as rpc
from scripts import mesh_successor_distributed as distributed
from scripts import mesh_successor_host as successor
from scripts.mesh_host_rpc import wrapper

import successor_agent as native

ROOT = Path('/var/lib/fc-physical-closure')
HOST_ROOT = ROOT/'successor-host'
CONTROLLER_ROOT = ROOT/'successor-controller'
PREFIX = 'fc-mesh-successor-physical'
LOCAL_UNIT = PREFIX+'-host-qualify.service'
RPC_UNIT = PREFIX+'-rpc-qualify.service'


def identity():
    import closure_agent as agent
    agent.guard()
    assert native.ROLE == 'NL1'
    result = native.load('identity.json')
    result['successor_business'] = {role: native.key('successor-'+role) for role in ('RU', 'NL1', 'NL2', 'chat')}
    result['successor_rpc'] = native.key('successor-rpc')
    result['maintenance'] = {role: native.key('maintenance-'+role) for role in ('NL1', 'NL2')}
    return result


def prepare(controller):
    import closure_agent as agent
    agent.guard()
    assert not HOST_ROOT.exists()
    common = agent.read('plan.json')
    assert controller['machine_id'] == common['participants']['NL1']['machine_id']
    HOST_ROOT.mkdir(mode=0o700)
    endpoints, policies, files, lines = {}, {}, [], []
    for role in sorted(successor.ROLES[native.ROLE]):
        old = json.loads((ROOT/('entry-'+role)/'plan.json').read_bytes())
        assert old['operation'] == common['operation']
        location = HOST_ROOT/role
        location.mkdir(mode=0o700)
        original = successor.receiver.pinned(old['native'])
        retained = native.store(location/'native.py', original)
        paid = None if role == 'chat' else native.store(location/'paid.pyz', successor.receiver.pinned(old['paid']))
        gate = str(location/'gate')
        entry = location/'entry.py'
        line = 'restrict,command="'+native.PYTHON+' -I -B '+str(entry)+'" '+controller['successor_business'][role]
        lines.append(line)
        policies[role] = old['policy']
        old_policy = json.loads(successor.receiver.pinned(old['policy']))
        binding = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=gate, native=retained,
            python=successor.receiver.pin(native.PYTHON), imports=[dict(path=str(capture_mailbox.ROOT/'app'/name),
                sha256=checksum) for name, checksum in capture_mailbox.IMPORTS]) if role == 'chat' else dict(
            schema=1, kind='awg-register', capture_gate=gate, entry_path=retained['path'],
            entry_sha256=retained['sha256'], libraries=[paid])
        key = native.store(location/'authorized_keys', (line+'\n').encode())
        public = base64.b64decode(controller['successor_business'][role].split()[1])
        key.update(line_sha256=rpc.digest(line.encode()), fingerprint='SHA256:'+base64.b64encode(
            bytes.fromhex(rpc.digest(public))).decode().rstrip('='))
        endpoints[role] = dict(kind='chat-sync' if role == 'chat' else 'awg-register', entrypoint=str(entry),
            native=retained, paid=paid, gate=gate, old_gate=old_policy['capture_gate'], old_entrypoint=old['entrypoint'],
            binding=native.store(location/'binding.json', binding),
            policy=native.store(location/'policy.json', dict(schema=1, generation='successor-'+role.lower(), capture_gate=gate)),
            key=key)
        files.append(successor.receiver.pin(old['entrypoint']))
    old_unit = agent.read('setup.json')['unit']
    units = {old_unit: dict(fragment=successor.receiver.pin(Path('/etc/systemd/system')/old_unit), dropins=[],
        retirement=successor.retirement_fence(old_unit,
            str(Path(endpoints[native.ROLE]['old_gate'])/'receiver-closed.json')))}
    plan = dict(schema=successor.SCHEMA, root=str(HOST_ROOT), source_sha256=successor.receiver.pin(successor.__file__)['sha256'],
        machine_id=rpc.MACHINE.read_text().strip(), role=native.ROLE, python=successor.receiver.pin(native.PYTHON),
        dependencies=successor.dependencies(), endpoints=endpoints, old_policies=policies,
        operation=common['operation'], manifest_sha256=common['manifest_sha256'],
        authority=dict(machine_id=controller['machine_id'], public=controller['authority_public'], generation=1),
        boot_fences=dict(files=files, units=units), api_unit=PREFIX+'-api.service' if native.ROLE == 'NL1' else None)
    binding = native.store(HOST_ROOT/'plan.json', plan)
    successor.prepare(Path(binding['path']), binding['sha256'])
    unit = Path('/etc/systemd/system')/LOCAL_UNIT
    native.store(unit, successor.boot_unit(Path(binding['path']), binding['sha256']).encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'enable', '--now', LOCAL_UNIT])
    signing = rpc.Ed25519PrivateKey.generate()
    native.store(HOST_ROOT/'receipt.key', signing.private_bytes_raw())
    journal = HOST_ROOT/'rpc'
    journal.mkdir(mode=0o700)
    endpoint = dict(schema=rpc.PURPOSE, root=str(journal), machine_id=plan['machine_id'], role=native.ROLE, generation=1,
        controller={name: plan['authority'][name] for name in ('machine_id', 'public')},
        receipt_key=str(HOST_ROOT/'receipt.key'), receipt_public=signing.public_key().public_bytes_raw().hex(),
        **successor.rpc_bindings(Path(binding['path']), binding['sha256']))
    endpoint_binding = native.store(HOST_ROOT/'rpc.json', endpoint)
    rpc.Host(endpoint, endpoint_binding['sha256']).prepare()
    boot = native.store(HOST_ROOT/'rpc-boot.json', dict(rpc=endpoint_binding,
        local_unit=dict(name=LOCAL_UNIT, fragment=successor.receiver.pin(unit))))
    native.store(Path('/etc/systemd/system')/RPC_UNIT, successor.rpc_boot_unit(Path(binding['path']), binding['sha256'],
        Path(boot['path']), boot['sha256']).encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    native.command(['systemctl', 'enable', '--now', RPC_UNIT])
    native.store(HOST_ROOT/'rpc-entry.py', wrapper(Path(endpoint_binding['path']), endpoint_binding['sha256']))
    lines.append('restrict,command="'+native.PYTHON+' -I -B '+str(HOST_ROOT/'rpc-entry.py')+'" '+controller['successor_rpc'])
    with (ROOT/'successor-keys').open('ab') as stream:
        assert stream.tell() == 0
        stream.write(('\n'.join(lines)+'\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    observed = successor.observe(Path(binding['path']), binding['sha256'])
    assert observed['result'] == 'INACTIVE' and observed['boot_qualified'] and not observed['old_closed']
    return dict(result='PHYSICAL_SUCCESSOR_PREPARED_INACTIVE', configuration=binding, plan=plan,
        receipt_public=endpoint['receipt_public'], config_sha256=endpoint_binding['sha256'], observation=observed)


def connect(hosts, gateways=None):
    import closure_agent as agent
    agent.guard()
    assert native.ROLE == 'NL1' and set(hosts) == {'RU', 'NL1', 'NL2'} and not CONTROLLER_ROOT.exists()
    CONTROLLER_ROOT.mkdir(mode=0o700)
    bindings, endpoints = {}, {}
    for role, value in hosts.items():
        configuration = native.store(CONTROLLER_ROOT/(role+'-host.json'), value['plan'])
        assert configuration['sha256'] == value['configuration']['sha256']
        peer = agent.read('peer-'+role+'.json')
        journal = CONTROLLER_ROOT/('outbound-'+role)
        journal.mkdir(mode=0o700)
        peer.update(config_sha256=value['config_sha256'], receipt_public=value['receipt_public'], journal=str(journal),
            ssh=dict(peer['ssh'], key=successor.receiver.pin(native.ROOT/'successor-rpc')))
        peer_binding = native.store(CONTROLLER_ROOT/(role+'-peer.json'), peer)
        bindings[role] = dict(configuration=configuration, peer=peer_binding, observe='successor-observe',
            closed='successor-closed', activate='successor-activate')
        for name, endpoint in value['plan']['endpoints'].items():
            endpoints[name] = dict(entrypoint=endpoint['entrypoint'], route=dict(host=native.ADDRESSES[role], port=22,
                user='root', identity=successor.receiver.pin(native.ROOT/('successor-'+name)),
                known_hosts=successor.receiver.pin(ROOT/('hosts-'+role)), command='chat-sync' if name == 'chat' else 'register'))
    common = agent.read('controller-plan.json')
    local = native.load('identity.json')
    plan = dict(schema=distributed.SCHEMA, root=str(CONTROLLER_ROOT), source_sha256=successor.receiver.pin(distributed.__file__)['sha256'],
        dependencies=distributed.dependencies(), python=successor.receiver.pin(sys.executable), machine_id=local['machine_id'],
        generation=1, operation=common['operation'], manifest_sha256=common['manifest_sha256'],
        authority_key=str(native.ROOT/'authority.key'), authority_public=local['authority_public'], hosts=bindings, endpoints=endpoints)
    if gateways is not None:
        assert set(gateways) == {'NL1', 'NL2'}
        plan['maintenance'] = {}
        for role, value in gateways.items():
            policy = native.store(CONTROLLER_ROOT/(role+'-maintenance.json'), value['configuration'])
            assert policy['sha256'] == value['policy']['sha256']
            plan['maintenance'][role] = dict(policy=policy, source_sha256=value['source_sha256'], route=dict(
                key=successor.receiver.pin(native.ROOT/('maintenance-'+role)),
                known_hosts=successor.receiver.pin(ROOT/('hosts-'+role)), target='root@'+native.ADDRESSES[role]))
    binding = native.store(CONTROLLER_ROOT/'plan.json', plan)
    value = distributed.prepare(Path(binding['path']), binding['sha256'])
    assert value['result'] == 'INACTIVE'
    return dict(result='PHYSICAL_DISTRIBUTED_RECEIVERS_PREPARED', script=successor.receiver.pin(distributed.__file__), plan=binding,
        observation=value)


def maintenance_preflight():
    import closure_agent as agent
    agent.guard()
    path = CONTROLLER_ROOT/'plan.json'
    binding = successor.receiver.pin(path)
    plan, hosts, peers = distributed.load(path, binding['sha256'])
    operation = 'physical-maintenance-preflight'
    outcomes = {}
    for role, value in plan['maintenance'].items():
        route = value['route']
        request = dict(schema=1, role='NL', action='inspect', operation_id=operation,
            expected_source_sha256=value['source_sha256'], payload=None)
        envelope = dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=request)
        arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile='+route['known_hosts']['path'],
            '-o', 'ConnectTimeout=5', '-i', route['key']['path'], route['target'], 'restricted-sync']
        response = json.loads(native.command(arguments, envelope).stdout)
        assert response['result'] == 'PASS' and response['operation_id'] == operation and response['action'] == 'inspect'
        assert response['source_sha256'] == value['source_sha256']
        outcomes[role] = response
        request['action'] = 'stop'
        refused = native.command(arguments, envelope, check=False)
        assert refused.returncode != 0 and b'MAINTENANCE_CYCLE_REQUIRED' in refused.stderr
    native.store(CONTROLLER_ROOT/'maintenance-preflight.json', outcomes)
    return dict(result='ACTUAL_PHYSICAL_MAINTENANCE_PREFLIGHT_PASS', roles=sorted(outcomes),
        unadmitted_mutations_refused=True, remote_pid_or_filesystem=False)
