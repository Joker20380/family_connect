"""Disposable offline route contract; no PID1, timer or NEW OWNER claim."""

import base64
import copy
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

sys.path.insert(0, '/source')
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_root_sandbox as native

WORK = Path('/work')
BASE = Path(native.BASE)


def load_fixture(name):
    specification = importlib.util.spec_from_file_location(name, '/source/tests/fixtures/' + name + '.py')
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def event(**value):
    with (WORK / 'route-events.jsonl').open('a') as stream:
        stream.write(json.dumps(value, sort_keys=True) + '\n')


def events():
    path = WORK / 'route-events.jsonl'
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def select_role_units(role):
    for name, definition in runtime.gateway_units(role).items():
        issuance.write(Path('/etc/systemd/system') / name, definition, 0o644)


def install_boundaries():
    if getattr(sys, '_fc_route_boundaries', False):
        return
    if Path(sys.argv[0]).name not in ('scheduled_evaluate.py', 'run_serialized_renewal.py',
                                     'runtime_controller.py', 'node.py'):
        return
    sys._fc_route_boundaries = True
    native.imports()
    import control.friends.profile_store
    import node
    import production_node
    from production_transport import snapshot_command
    original_run = subprocess.run
    original_output = subprocess.check_output
    allowed = issuance.read(WORK / 'allowed-routes.json')
    event(entrypoint=Path(sys.argv[0]).name, argv=sys.argv, uid=os.geteuid(), gid=os.getegid())

    class Barrier:
        def __init__(self, role, state, **unused):
            self.role, self.state, self.active = role, Path(state), True
            self.receipt = WORK / ('barrier-' + self.state.parent.name + '.json')
            if self.receipt.exists():
                self.active = issuance.read(self.receipt)['active']

        def stopped(self):
            return not self.active

        def quiesce(self):
            self.active = False
            issuance.write(self.receipt, dict(active=False))

        def resume(self, *, commit_decided, equality_verified):
            assert commit_decided and equality_verified
            self.active = True
            issuance.write(self.receipt, dict(active=True))
            if self.role == 'NL':
                load_fixture('owner_week_issuance_runtime_preboot').publisher(self.state.parent.name)

    def transport(command, **kwargs):
        if command[0] != '/usr/bin/ssh':
            return original_run(command, **kwargs)
        matches = [role for role, route in allowed.items() if command == snapshot_command(route)]
        if len(matches) != 1:
            event(boundary='SSH_REJECTED')
            return subprocess.CompletedProcess(command, 255)
        role = matches[0]
        select_role_units(role)
        request = json.loads(kwargs['input'])
        event(boundary='SSH', role=role, operation=request['operation'],
              action=request.get('request', {}).get('action'))
        if request['operation'] == 'READ_ONLY_SECURITY_SNAPSHOT':
            fixture = load_fixture('owner_week_issuance_runtime_preboot')
            program = ('import sys;sys.path.insert(0,"/source");'
                'from scripts.owner_week_issuance_sandbox import canonical_snapshot;'
                'sys.stdout.buffer.write(canonical_snapshot("/opt/fc-issuance",sys.argv[1],sys.stdin.buffer.read(20001)))')
            answer = original_run(['/usr/bin/python3.14', '-I', '-B', '-c', program, role],
                input=kwargs['input'], capture_output=True, timeout=20, preexec_fn=fixture.demote)
            assert answer.returncode == 0, 'CANONICAL_RECEIVER_READ'
            raw = answer.stdout
        else:
            assert request['operation'] == 'CREDENTIAL_RENEWAL_RPC'
            participant, source = node.construct(runtime.ROOT / role / 'private/node.json')
            try:
                payload = node.dispatch(participant, request['request'])
                raw = issuance.core.canonical(dict(schema=1, role='NL',
                    operation_id=request['request']['operation_id'], action=request['request']['action'],
                    source_sha256=source, result='PASS', payload=payload))
            except Exception as error:
                import traceback
                event(boundary='RPC_EXCEPTION', kind=type(error).__name__,
                    frames=[dict(file=Path(frame.filename).name, line=frame.lineno)
                            for frame in traceback.extract_tb(error.__traceback__)[-5:]])
                raise
            finally:
                os.close(participant.pinned_archive_descriptor)
        kwargs['stdout'].write(raw)
        return subprocess.CompletedProcess(command, 0)

    def systemctl(command, **kwargs):
        if command[0] != 'systemctl':
            return original_output(command, **kwargs)
        action, unit = command[1:3]
        assert unit in ('family-connect-restricted-directory-sync.timer',
                        'family-connect-restricted-directory-sync.service')
        event(boundary='SYSTEMD', action=action, unit=unit)
        state = issuance.read(WORK / 'systemd.json')
        if action == 'show':
            return 'LoadState=loaded\nActiveState=' + (state['timer'] if unit.endswith('.timer') else 'inactive') + '\nMainPID=0\n'
        assert action in ('stop', 'start') and unit.endswith('.timer')
        issuance.write(WORK / 'systemd.json', dict(timer='inactive' if action == 'stop' else 'active'))
        return ''

    production_node.SystemdBarrier = Barrier
    subprocess.run = transport
    subprocess.check_output = systemctl


def rendered_commands():
    commands = {}
    for consumer, prefix in (('directory', 'restricted-directory-sync'), ('renewal', 'credential-renewal')):
        unit = Path('/etc/systemd/system/family-connect-' + prefix + '.service').read_text()
        commands[consumer] = shlex.split(next(line.removeprefix('ExecStart=') for line in unit.splitlines()
                                             if line.startswith('ExecStart=')))
    assert commands == issuance.read(WORK / 'source-audit.json')['exec_argv']
    return commands


def invoke(command, **kwargs):
    offset = len(events())
    answer = subprocess.run(command, capture_output=True, timeout=120, **kwargs)
    rows = [json.loads(line) for line in answer.stdout.splitlines() if line.startswith(b'{')]
    assert rows, 'ENTRYPOINT_JSON_MISSING:' + answer.stderr.decode()[-1500:]
    return dict(exit=answer.returncode, result=rows[-1], events=events()[offset:])


def directory_assertion(result):
    assert result['exit'] == 0 and result['result']['result'] == 'DIRECTORIES_SYNCED', result
    assert [entry['role'] for entry in result['events'] if entry.get('boundary') == 'SSH'] == ['NL1', 'NL2']
    for role, relative in (('NL1', 'directory.json'), ('NL2', 'gateways/nl-amsterdam-2/directory.json')):
        assert (runtime.ROOT / 'RU/live' / relative).read_bytes() == (runtime.ROOT / role / 'live/directory.json').read_bytes()


def public_snapshots(operation=None):
    from scripts import owner_week_issuance_validator as validator
    result = {}
    for role in issuance.ROLES:
        if role != 'RU':
            select_role_units(role)
        result[role] = validator.snapshot_role(role, operation=operation, physical=False)
    return result


def negatives(commands):
    node_path, routes_path = BASE / 'node-fleet.json', BASE / 'gateway-routes.json'
    generated_node, generated_routes = issuance.read(node_path), issuance.read(routes_path)
    folder = BASE / 'negative-copies'
    folder.mkdir(mode=0o700)
    issuance.write(folder / 'other.key', Path(native.KEY).read_bytes())
    results = {}
    cases = ['missing', 'null', 'other-target', 'primary-key', 'primary-known-hosts', 'primary-target',
             'swapped', 'wrong-primary-gateway', 'wrong-secondary-gateway', 'duplicate-gateway', 'duplicate-host',
             'secondary-unknown-route']
    for case in cases:
        config, routes = copy.deepcopy(generated_node), copy.deepcopy(generated_routes)
        primary, secondary = routes['gateways'].values()
        if case == 'missing':
            del config['snapshot_target']
        elif case == 'null':
            config['snapshot_target'] = None
        elif case == 'other-target':
            config['snapshot_target'] = secondary['ssh']['target']
        elif case.startswith('primary-'):
            field = {'primary-key': 'key', 'primary-known-hosts': 'known_hosts', 'primary-target': 'target'}[case]
            primary['ssh'][field] = secondary['ssh'][field] if field != 'key' else str(folder / 'other.key')
        elif case == 'swapped':
            routes['gateways'] = dict(zip(routes['gateways'], (secondary, primary)))
        elif case.startswith('wrong-'):
            (primary if case == 'wrong-primary-gateway' else secondary)['gateway'] = '0' * 32
        elif case == 'duplicate-gateway':
            secondary['gateway'] = primary['gateway']
        elif case == 'duplicate-host':
            secondary['ssh']['target'] = primary['ssh']['target']
        else:
            secondary['ssh']['target'] = 'family-restricted@192.0.2.1'
        issuance.write(folder / 'node.json', config)
        issuance.write(folder / 'routes.json', routes)
        command = list(commands['directory'])
        command[command.index('--config') + 1] = str(folder / 'node.json')
        command[command.index('--gateway-routes') + 1] = str(folder / 'routes.json')
        result = invoke(command)
        assert result['exit'] != 0, case
        reads = [entry['role'] for entry in result['events'] if entry.get('boundary') == 'SSH']
        if case in ('missing', 'null', 'other-target', 'primary-key', 'primary-known-hosts', 'primary-target', 'swapped'):
            assert result['exit'] == 1 and result['result']['result'] == 'FAIL_CLOSED'
            assert result['result']['cause'] == 'PRIMARY_ROUTE_CHANGED' and not reads, (case, result)
        if case.startswith('wrong-'):
            assert result['exit'] == 75 and reads == ['NL1', 'NL2']
        if case == 'secondary-unknown-route':
            assert reads == ['NL1'] and result['exit'] == 75
        results[case] = result
    for role in ('NL1', 'NL2'):
        for value in (None, generated_node['snapshot_target']):
            config = issuance.read(runtime.ROOT / role / 'private/node.json')
            config['snapshot_target'] = value
            issuance.write(folder / 'nl.json', config)
            request = dict(schema=1, role='NL', action='inspect', operation_id='route-contract-negative',
                expected_source_sha256=native.SOURCE_SHA, payload=None)
            result = invoke([commands['directory'][0], '-I', native.RUNTIME + '/node.py', '--config',
                             str(folder / 'nl.json')], input=issuance.core.canonical(request))
            assert result['exit'] == 1 and result['result']['cause'] == 'NODE_CONFIG_SCHEMA', result
            results[role + '-snapshot-' + str(value is None)] = result
    from scripts.owner_week_load_sandbox import file_binding
    inventory = issuance.read('/inputs/inventory.private.json')
    name, pinned = next((name, value['sha256']) for name, value in inventory['original_carriers'].items()
                       if name.endswith('-root/owner_control_ssh.py'))
    source = Path('/inputs/original-carriers') / name.lstrip('/')
    assert issuance.core.digest(source.read_bytes()) == pinned
    specification = importlib.util.spec_from_file_location('accepted_carrier', source)
    carrier = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(carrier)
    copied = folder / 'stale-node.json'
    issuance.write(copied, generated_node)
    binding = file_binding(str(copied), copied)
    assert carrier.checked_file(binding) == copied.read_bytes()
    issuance.write(copied, dict(generated_node, snapshot_target=None))
    try:
        carrier.checked_file(binding)
    except ValueError as error:
        assert str(error) == 'FILE_CHANGED'
        results['stale-carrier-binding'] = dict(boundary='accepted carrier checked_file', cause=str(error))
    else:
        raise AssertionError('STALE_BINDING_ACCEPTED')
    return results


def main():
    os.umask(0o077)
    original = WORK / 'original-materials.py'
    if original.exists():
        specification = importlib.util.spec_from_file_location('original_materials', original)
        module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(module)
        issuance.materials = module.materials
    fixture = load_fixture('owner_week_issuance_runtime_preboot')
    fixture.prepare()
    for role in ('NL1', 'NL2'):
        select_role_units(role)
        fixture.publisher(role)
    routes = issuance.read(BASE / 'gateway-routes.json')['gateways']
    issuance.write(WORK / 'allowed-routes.json', {role: entry['ssh'] for role, entry in zip(('NL1', 'NL2'), routes.values())})
    issuance.write(WORK / 'systemd.json', dict(timer='active'))
    site = Path('/opt/apps/family_connect/friends-access/venv/lib/python3.14/site-packages')
    issuance.write(site / 'zz-route-contract.pth',
        '/source/tests/fixtures\nimport owner_week_route_contract; owner_week_route_contract.install_boundaries()\n', 0o644)
    commands = rendered_commands()
    from scripts import owner_week_issuance_validator as validator
    preserved = {str(path): issuance.core.digest(path.read_bytes()) for path in
        [BASE / name for name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json')] +
        [runtime.ROOT / 'RU/live/issuer.key', runtime.ROOT / 'RU/anchor.pub'] +
        [runtime.ROOT / role / relative for role in ('NL1', 'NL2')
         for relative in ('locator.json', 'private/node.json', 'private/anchor.pub')]}
    leaf_keys = {role: issuance.core.digest(issuance.read(runtime.ROOT / role / 'canonical/profile.json')['private_key'].encode())
                 for role in ('NL1', 'NL2')}
    initial = invoke(commands['directory'])
    if original.exists():
        assert initial['exit'] == 1 and initial['result']['cause'] == 'PRIMARY_ROUTE_CHANGED', initial
        assert not any(entry.get('boundary') == 'SSH' for entry in initial['events'])
        issuance.write(WORK / 'route-contract.json', dict(scope='ORIGINAL_FAIL_REPRODUCED', initial=initial))
        return
    directory_assertion(initial)
    before_public = public_snapshots()
    before = validator.public_materials(before_public, require_due=True)
    assert issuance.read(BASE / 'node-fleet.json')['snapshot_target'] == routes['nl-amsterdam-1']['ssh']['target']
    controller = issuance.read(BASE / 'controller-fleet.json')
    assert controller['node_config'] == str(BASE / 'node-fleet.json')
    assert controller['ssh'] == routes['nl-amsterdam-1']['ssh']
    assert controller['secondary']['ssh'] == routes['nl-amsterdam-2']['ssh']
    for name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json'):
        assert (BASE / name).read_bytes() == (Path('/guest-payloads/RU') / str(BASE).lstrip('/') / name).read_bytes()
    rejected = negatives(commands)
    renewal = invoke(commands['renewal'])
    assert renewal['exit'] == 0 and renewal['result']['result'] == 'COMMITTED', renewal
    child = [entry for entry in renewal['events'] if entry.get('entrypoint') == 'runtime_controller.py']
    assert len(child) == 1 and child[0]['argv'][1:] == ['--config', str(BASE / 'controller-fleet.json'), '--mode', 'scheduled']
    assert issuance.read(WORK / 'systemd.json')['timer'] == 'active'
    post = invoke(commands['directory'])
    directory_assertion(post)
    transaction = issuance.read(runtime.ROOT / 'coordinator/transaction.json')
    assert transaction['state'] == 'COMMITTED' and transaction['commit_decided'] and transaction['first_cause'] is None
    after_public = public_snapshots(transaction['operation_id'])
    after = validator.public_materials(after_public)
    issuance.verify_material_change(before, after)
    complete = dict(operation=transaction['operation_id'], state=transaction['state'], before=before, after=after,
        terminals={role: report['terminal'] for role, report in after_public.items()})
    assert preserved == {path: issuance.core.digest(Path(path).read_bytes()) for path in preserved}
    for role in ('NL1', 'NL2'):
        assert 'snapshot_target' not in issuance.read(runtime.ROOT / role / 'private/node.json')
        assert 'snapshot_target' not in issuance.read(Path('/guest-payloads') / role /
            str(runtime.ROOT).lstrip('/') / role / 'private/node.json')
        assert not (runtime.ROOT / role / 'live/issuer.key').exists()
        assert leaf_keys[role] == issuance.core.digest(issuance.read(runtime.ROOT / role / 'canonical/profile.json')['private_key'].encode())
        for reports in (before_public, after_public):
            assert {name: reports[role]['canonical'][name] for name in ('mode', 'uid', 'gid')} == dict(mode='0640', uid=0, gid=991)
    issuance.write(WORK / 'route-contract.json', dict(scope='OFFLINE_ACCEPTANCE', status='PASS',
        initial=initial, renewal=renewal, post=post, complete=complete, negatives=rejected,
        configurations_preserved=preserved, argv=commands, production_connections=0, production_mutations=0,
        substitutions=['exact two-route SSH transport to canonical UID991 snapshot/real node dispatch',
                       'SystemdBarrier lifecycle and sequential per-role unit namespace; real mesh publisher on resume',
                       'serializer systemctl boundary; real serializer main and subprocess child'],
        physical_acceptance='NOT_RUN'))


if __name__ == '__main__':
    try:
        main()
    finally:
        for path in WORK.glob('*.json*'):
            os.chown(path, int(os.environ['OUTPUT_UID']), int(os.environ['OUTPUT_GID']))
