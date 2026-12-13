"""Semantic readers on disposable ext4 extractions, never sealed-image writes."""

import base64
import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

sys.path.insert(0, '/opt/fc-source' if Path('/opt/fc-source').exists() else '/source')
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_images as images


def inner(role):
    runtime.native.imports()
    import control.friends.profile_store
    from node import construct
    base = Path(runtime.native.BASE)
    if role != 'RU':
        rebound = issuance.rebind_profile_after_copy(runtime.ROOT, role)
        config_path = runtime.ROOT / role / 'private/node.json'
        assert 'snapshot_target' not in issuance.read(config_path)
        participant, source = construct(config_path)
        try:
            participant.public_gateway()
        finally:
            os.close(participant.pinned_archive_descriptor)
        os.setgroups([])
        os.setgid(991)
        os.setuid(991)
        snapshot = json.loads(issuance.canonical_snapshot(runtime.ROOT, role,
            issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'))))
        return dict(role=role, source=source, rebound_on_disposable_extraction_only=rebound, snapshot=snapshot)
    import scheduled_evaluate
    from production_transport import snapshot_command
    config = issuance.read(base / 'node-fleet.json')
    controller = issuance.read(base / 'controller-fleet.json')
    participant, source = construct(base / 'node-fleet.json')
    try:
        routes = scheduled_evaluate.gateway_routes((base / 'gateway-routes.json').read_bytes(),
            dict(key=runtime.native.KEY, known_hosts=runtime.native.HOSTS, target=participant.snapshot_target))
    finally:
        os.close(participant.pinned_archive_descriptor)
    assert controller['node_config'] == str(base / 'node-fleet.json')
    assert controller['ssh'] == routes['nl-amsterdam-1']['ssh']
    assert controller['secondary']['ssh'] == routes['nl-amsterdam-2']['ssh']
    assert config['snapshot_target'] == controller['ssh']['target']
    expected = {role: dict(key=runtime.native.KEY,
        known_hosts=runtime.native.HOSTS if role == 'NL1' else runtime.native.HOSTS_SECONDARY,
        target='family-restricted@' + runtime.native.GATEWAYS[role.lower()]) for role in ('NL1', 'NL2')}
    assert [entry['ssh'] for entry in routes.values()] == list(expected.values())
    snapshots = issuance.read('/route-snapshots.json')
    reads = []
    original = subprocess.run

    def transport(command, **kwargs):
        if command[0] != '/usr/bin/ssh':
            return original(command, **kwargs)
        matches = [role for role, route in expected.items() if command == snapshot_command(route)]
        assert len(matches) == 1, 'EXTRACTED_ROUTE_NOT_ALLOWED'
        assert json.loads(kwargs['input']) == dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')
        reads.append(matches[0])
        kwargs['stdout'].write(issuance.core.canonical(snapshots[matches[0]]['snapshot']))
        return subprocess.CompletedProcess(command, 0)

    unit = Path('/etc/systemd/system/family-connect-restricted-directory-sync.service').read_text()
    argv = shlex.split(next(line.removeprefix('ExecStart=') for line in unit.splitlines() if line.startswith('ExecStart=')))
    sys.argv = argv[argv.index(runtime.native.RUNTIME + '/scheduled_evaluate.py'):]
    output = io.StringIO()
    subprocess.run = transport
    try:
        with contextlib.redirect_stdout(output):
            scheduled_evaluate.main()
    except BaseException:
        sys.stderr.write(output.getvalue())
        raise
    finally:
        subprocess.run = original
    result = json.loads(output.getvalue())
    assert result['result'] == 'DIRECTORIES_SYNCED' and reads == ['NL1', 'NL2'], result
    for role, relative in (('NL1', 'directory.json'), ('NL2', 'gateways/nl-amsterdam-2/directory.json')):
        assert (runtime.ROOT / 'RU/live' / relative).read_bytes() == base64.b64decode(snapshots[role]['snapshot']['directory'])
    carriers = []
    for path in Path('/var/lib/fc-profile-control').glob('owner-control-*/route.json'):
        carrier = issuance.read(path)
        specification = importlib.util.spec_from_file_location('accepted_carrier', path.parent / 'owner_control_ssh.py')
        module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(module)
        bindings = carrier['bindings'] + [binding for route in carrier['routes'] for binding in route['files']]
        for binding in bindings:
            module.checked_file(binding)
        binding = next(value for value in bindings if value['path'] == str(base / 'node-fleet.json'))
        copied = base / 'stale-node-copy.json'
        issuance.write(copied, dict(config, snapshot_target=None))
        damaged = copy.deepcopy(carrier)
        for value in damaged['bindings'] + [value for route in damaged['routes'] for value in route['files']]:
            if value['path'] == binding['path']:
                value['path'] = str(copied)
        try:
            module.command(damaged, damaged['routes'][0]['argv'], 0, time.time())
        except ValueError as error:
            assert str(error) == 'FILE_CHANGED', str(error)
        else:
            raise AssertionError('STALE_CARRIER_ACCEPTED')
        copied.unlink()
        carriers.append(dict(root=str(path.parent), binding='PASS', stale='FILE_CHANGED'))
    assert len(carriers) == 2, carriers
    return dict(role=role, source=source, argv=argv, directory=result, reads=reads, carriers=carriers,
                substitutions=['SSH boundary to real extracted NL snapshots; no systemd invocation'])


def outer():
    root = Path('/work')
    result = {}
    for role in ('NL1', 'NL2', 'RU'):
        tree = root / ('route-extracted-' + role)
        tree.mkdir(mode=0o755)
        images.checked(['debugfs', '-R', 'rdump / ' + str(tree), str(root / (role + '.img'))])
        issuance.write(tree / 'route-semantic.py', Path(__file__).read_bytes(), 0o644)
        issuance.write(tree / 'route-snapshots.json', result)
        images.checked(['mount', '-t', 'proc', 'proc', str(tree / 'proc')])
        try:
            answer = images.checked(['chroot', str(tree), images.INTERPRETER if role == 'RU' else '/usr/bin/python3.14',
                                     '-I', '-B', '/route-semantic.py', role])
            result[role] = json.loads(answer.stdout)
        except subprocess.CalledProcessError as error:
            sys.stderr.buffer.write(error.stderr)
            raise
        finally:
            images.checked(['umount', str(tree / 'proc')])
            shutil.rmtree(tree)
    issuance.write(root / 'extracted-route-contract.json', dict(status='PASS', scope='OFFLINE_EXTRACTED_READERS',
        roles=result, physical_acceptance='NOT_RUN'))
    os.chown(root / 'extracted-route-contract.json', int(os.environ['OUTPUT_UID']), int(os.environ['OUTPUT_GID']))
    print(json.dumps(dict(status='PASS', roles=list(result), stale_carriers=2)))


if __name__ == '__main__':
    if len(sys.argv) == 2:
        print(json.dumps(inner(sys.argv[1]), sort_keys=True))
    else:
        outer()
