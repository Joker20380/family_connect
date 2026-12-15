"""Selected native load qualification using retained client and carrier bytes."""

import base64
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core


MONITOR_SHA = 'f9ec91fbcc680faf3b3b0e176b4cae38b6c6b09cbd3707dc5155ae4257253299'
BASE = '/opt/apps/family_connect/server-load'
MONITOR = BASE + '/monitor.py'
CONFIG = BASE + '/config.json'
KEY = BASE + '/state/read-nl'
HOSTS = BASE + '/state/known_hosts'
UNIT = 'fc-native-load-qualification.service'
GATEWAYS = {'nl1': '185.10.158.212', 'nl2': '185.10.158.196'}


def selected_inputs(package, generation, transition, identity):
    report = json.loads((Path(package) / 'inventory.private.json').read_bytes())
    load = report['consumers']['load']
    core.require(load['missing_sources'] == [] and load['unbound_entrypoints'] == [], 'LOAD_SOURCE_INCOMPLETE')
    core.require(identity == dict(uid=994, gid=982, groups=[982], environment_files=[]), 'LOAD_IDENTITY')
    source = report['executable_sources'][MONITOR]
    raw = (Path(package) / 'executable_sources' / MONITOR.lstrip('/')).read_bytes()
    core.require(core.digest(raw) == source['sha256'] == MONITOR_SHA, 'LOAD_MONITOR_PIN')
    root = generation['carriers']['roots']['load']
    files = {path: entry for path, entry in generation['carriers']['files'].items()
             if str(Path(path).parent) == root}
    core.require({Path(path).name for path in files} ==
                 {'ssh', 'route.json', 'owner_control_ssh.py', 'owner_control_stream.py'}, 'LOAD_CARRIER_SET')
    for path, entry in files.items():
        core.require(core.digest(base64.b64decode(entry['bytes_b64'])) == entry['sha256'], 'LOAD_CARRIER_PIN')
        if path.endswith('.py'):
            original = next(value for name, value in report['original_carriers'].items()
                            if name.endswith('-load/' + Path(path).name))
            core.require(entry['sha256'] == original['sha256'], 'LOAD_HELPER_CHANGED')
    properties = load['installed_properties']
    core.require(properties['Environment'] == '' and properties['SupplementaryGroups'] == '' and
                 properties['User'] == properties['Group'] == 'fc-load', 'LOAD_SERVICE_IDENTITY')
    core.require(core.digest(base64.b64decode(transition['override_b64'])) == transition['sha256'],
                 'LOAD_OVERRIDE_PIN')
    return dict(schema='fc-native-load-execution-v1', operation=generation['operation'],
                monitor_b64=base64.b64encode(raw).decode(), monitor_sha256=MONITOR_SHA,
                carrier_root=root, files=files, config=copy.deepcopy(generation['carriers']['configs']['load']),
                load_view=generation['carriers']['load_view'], properties=properties,
                identity=identity, transition=transition, expires_at=generation['expires_at'])


def file_binding(path, actual):
    metadata = actual.lstat()
    core.require(stat.S_ISREG(metadata.st_mode), 'LOAD_REGULAR_FILE')
    return dict(path=path, sha256=core.digest(actual.read_bytes()), uid=metadata.st_uid,
                gid=metadata.st_gid, mode=stat.S_IMODE(metadata.st_mode))


def native_monitor_configuration():
    return dict(interface='lo', country='ru', capacity_mbps=100, capacity_direction='duplex',
        capacity_basis='isolated-loopback-test', key=KEY, known_hosts=HOSTS,
        snapshot=BASE + '/snapshot/local.json', public=BASE + '/public/gateways.json',
        nodes={'nl-amsterdam-' + node[-1]: address for node, address in GATEWAYS.items()})


def native_snapshot_configuration(role):
    core.require(role in ('NL1', 'NL2'), 'LOAD_NATIVE_SNAPSHOT_ROLE')
    return dict(interface='lo', country='nl', gateway_id='nl-amsterdam-' + role[-1], capacity_mbps=100,
        capacity_direction='duplex', capacity_basis='isolated-loopback-test', snapshot=BASE + '/snapshot/snapshot.json')


def public_directories(tree, starts):
    for start in starts:
        core.require(start.is_relative_to(tree), 'LOAD_PUBLIC_SCOPE')
        for directory, unused_directories, unused_files in os.walk(start):
            Path(directory).chmod(0o755)
        parent = start
        while parent != tree:
            parent.chmod(0o755)
            parent = parent.parent


def prepare_tree(tree, root):
    from scripts.owner_week_service_sandbox import put, run, save
    spec = json.loads((root / 'load.json').read_bytes())
    test = tree / 'opt/fc-test'
    run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'load-sandbox-only', '-f', str(test / 'load')])
    put(tree / MONITOR.lstrip('/'), base64.b64decode(spec['monitor_b64']), 0o644)
    put(tree / KEY.lstrip('/'), (test / 'load').read_bytes(), 0o600)
    os.chown(tree / KEY.lstrip('/'), 994, 982)
    put(tree / HOSTS.lstrip('/'), (test / 'known_hosts').read_bytes(), 0o644)
    configuration = {node: dict(remote_host=address, key=KEY, known_hosts=HOSTS,
                               gateway_id='nl-amsterdam-' + node[-1]) for node, address in GATEWAYS.items()}
    if (root / 'native-executor.json').exists():
        from scripts.owner_week_issuance_images import native_specification
        core.require(native_specification(root) is not None, 'LOAD_NATIVE_SCOPE')
        configuration = native_monitor_configuration()
    put(tree / CONFIG.lstrip('/'), core.canonical(configuration), 0o644)
    put(tree / 'run/family-connect-ssh-original', (tree / 'usr/bin/ssh').read_bytes(), 0o755)
    for path, entry in spec['files'].items():
        put(tree / path.lstrip('/'), base64.b64decode(entry['bytes_b64']), entry['mode'])
    replacements = {path: file_binding(path, tree / path.lstrip('/')) for path in (KEY, HOSTS, CONFIG)}
    checked = []

    def replace(value):
        if isinstance(value, dict):
            if set(value) == {'path', 'sha256', 'uid', 'gid', 'mode'}:
                expected = replacements.get(value['path'], value)
                actual = file_binding(value['path'], tree / value['path'].lstrip('/'))
                core.require(actual == expected, 'LOAD_NESTED_BINDING:' + value['path'])
                checked.append(actual)
                return actual
            return {key: replace(item) for key, item in value.items()}
        return [replace(item) for item in value] if isinstance(value, list) else value

    config = replace(spec['config'])
    carrier = tree / spec['carrier_root'].lstrip('/')
    old_hash = core.digest((carrier / 'route.json').read_bytes())
    put(carrier / 'route.json', core.canonical(config), 0o644)
    wrapper = (carrier / 'ssh').read_text()
    core.require(wrapper.count(old_hash) == 1, 'LOAD_WRAPPER_HASH_REFERENCE')
    put(carrier / 'ssh', wrapper.replace(old_hash, core.digest(core.canonical(config))), 0o755)
    view = tree / spec['load_view'].lstrip('/')
    view.mkdir(parents=True, exist_ok=True)
    shutil.copytree(carrier, view / carrier.name)
    for name in ('snapshot', 'public'):
        target = tree / BASE.lstrip('/') / name
        target.mkdir(parents=True, exist_ok=True)
        os.chown(target, 994, 982)
    public = tree / 'opt/apps/family_connect/state-product-https/config/server-load'
    public.mkdir(parents=True, exist_ok=True)
    os.chown(public, 994, 982)
    public_directories(tree, (tree / BASE.lstrip('/'), tree / 'opt/fc-source', carrier, view))
    spec['checked_bindings'] = checked
    spec['wrapper_sha256'] = core.digest((carrier / 'ssh').read_bytes())
    spec['route_sha256'] = core.digest(core.canonical(config))
    put(tree / (BASE + '/qualification.json').lstrip('/'), core.canonical(spec), 0o644)
    put(test / 'load.json', core.canonical(spec))
    save(root / 'load-fixture-bindings.json', spec)
    return ('restrict,command="/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_load_sandbox.py --receiver",'
            'expiry-time="' + time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])) + '" ' +
            (test / 'load.pub').read_text().strip())


def receiver():
    from scripts.owner_week_service_sandbox import guest_boundary
    role = guest_boundary()
    core.require(role in ('NL1', 'NL2') and os.environ.get('SSH_ORIGINAL_COMMAND') == 'load', 'LOAD_RECEIVER_COMMAND')
    spec = json.loads(Path('/opt/fc-test/load.json').read_bytes())
    core.require(time.time() < spec['expires_at'], 'LOAD_RECEIVER_EXPIRY')
    snapshot = Path(BASE + '/snapshot/snapshot.json')
    with open('/opt/fc-test/load-requests.jsonl', 'a') as output:
        output.write(json.dumps(dict(operation=spec['operation'], role=role, command='load',
            executable='/usr/bin/cat', executable_sha256=core.digest(Path('/usr/bin/cat').read_bytes()),
            argv=['/usr/bin/cat', str(snapshot)], snapshot_sha256=core.digest(snapshot.read_bytes()),
            connection=os.environ['SSH_CONNECTION'], pid=os.getpid(), at=time.time())) + '\n')
    os.execv('/usr/bin/cat', ['/usr/bin/cat', str(snapshot)])


def snapshot():
    from scripts.owner_week_service_sandbox import guest_boundary, put
    node = guest_boundary().lower()
    value = dict(country='nl', gateway_id='nl-amsterdam-' + node[-1], observed_at=int(time.time()),
                 cpu_percent=11 if node == 'nl1' else 22, rx_mbps=1, tx_mbps=2,
                 capacity_mbps=100, capacity_direction='duplex', capacity_basis='isolated-test',
                 channel_percent=2, load_percent=11 if node == 'nl1' else 22, reason=None)
    put(BASE + '/snapshot/snapshot.json', core.canonical(value), 0o644)
    return value


def client(mode):
    from scripts.owner_week_service_sandbox import save
    spec = json.loads(Path(BASE + '/qualification.json').read_bytes())
    core.require(os.getuid() == 994 and os.getgid() == 982 and os.getgroups() == [982], 'LOAD_PROCESS_IDENTITY')
    core.require(core.digest(Path(MONITOR).read_bytes()) == MONITOR_SHA, 'LOAD_EXECUTED_MONITOR')
    module_spec = importlib.util.spec_from_file_location('pinned_monitor', MONITOR)
    monitor = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(monitor)
    configs = json.loads(Path(CONFIG).read_bytes())
    result = dict(mode=mode, operation=spec['operation'], started_at=time.time(),
                  monitor_sha256=MONITOR_SHA, client='monitor.remote', pid=os.getpid(), uid=os.getuid(), gid=os.getgid(),
                  groups=os.getgroups(), environment=dict(os.environ), mount_namespace=os.readlink('/proc/self/ns/mnt'),
                  mountinfo=Path('/proc/self/mountinfo').read_text(), status=Path('/proc/self/status').read_text(),
                  wrapper_sha256=core.digest(Path('/usr/bin/ssh').read_bytes()),
                  original_ssh_sha256=core.digest(Path('/run/family-connect-ssh-original').read_bytes()),
                  sockets={node: dict(inode=os.stat('/run/fc-mesh-owner-control-20261202/' + node + '.sock').st_ino,
                                       device=os.stat('/run/fc-mesh-owner-control-20261202/' + node + '.sock').st_dev)
                           for node in GATEWAYS}, results={})
    for node in GATEWAYS:
        config = configs['nl2'] if mode == 'swapped' and node == 'nl1' else configs[node]
        try:
            value = monitor.remote(config, gateway_id='nl-amsterdam-' + node[-1])
            result['results'][node] = dict(status='PASS', value=value, requested_host=config['remote_host'])
        except Exception as error:
            result['results'][node] = dict(status='FAIL', error_type=type(error).__name__, reason=str(error),
                                           stderr=getattr(error, 'stderr', b'').decode(errors='replace'))
    result['finished_at'] = time.time()
    save(BASE + '/snapshot/qualification-' + mode + '.json', result)
    time.sleep(20)


def qualify():
    from scripts.owner_week_service_sandbox import guest_boundary, put, run, route_chain, save
    core.require(guest_boundary() == 'RU', 'LOAD_RU_ONLY')
    spec = json.loads(Path('/opt/fc-test/load.json').read_bytes())
    generation = json.loads(Path('/opt/fc-test/new.json').read_bytes())
    run(['useradd', '-u', '994', '-g', '982', '-M', '-s', '/usr/sbin/nologin', 'fc-load'])
    properties = spec['properties']
    lines = ['[Service]', 'Type=simple', 'Restart=no']
    for key, value in properties.items():
        if key in ('EnvironmentFiles', 'SystemCallFilter'):
            core.require(value in (None, '', '~'), 'LOAD_UNSUPPORTED_SERVICE_PROPERTY')
            continue
        if value is not None:
            lines.append(key + '=' + value)
    base = '\n'.join(lines) + '\n'
    override = base64.b64decode(spec['transition']['override_b64'])
    put('/run/systemd/system/' + UNIT + '.d/route.conf', override, 0o644)
    before = {node: dict(inode=os.stat(path).st_ino, device=os.stat(path).st_dev)
              for node, path in generation['paths']['sockets'].items()}
    result = dict(expected_sockets=before, cases={})
    key_bytes = Path(KEY).read_bytes()
    try:
        for mode in ('positive', 'bad-binding', 'swapped'):
            save('/opt/fc-test/load-' + mode + '.intent.json', dict(operation=spec['operation'],
                 outcome='UNKNOWN', replay='FORBIDDEN', action='START_QUALIFICATION_UNIT'))
            if mode == 'bad-binding':
                Path(KEY).write_bytes(key_bytes + b'\n')
            else:
                Path(KEY).write_bytes(key_bytes)
            put('/run/systemd/system/' + UNIT, base + 'ExecStart=/usr/bin/python3.14 '
                '/opt/fc-source/scripts/owner_week_load_sandbox.py --client ' + mode + '\n', 0o644)
            run(['systemctl', 'daemon-reload'])
            run(['systemctl', 'start', UNIT])
            output = Path(BASE + '/snapshot/qualification-' + mode + '.json')
            deadline = time.monotonic() + 16
            while not output.exists() and time.monotonic() < deadline:
                time.sleep(.1)
            if not output.exists():
                result['cases'][mode] = dict(status='FAIL', journal=run(['journalctl', '-u', UNIT, '--no-pager', '-n', '30']).stdout.decode())
                break
            case = json.loads(output.read_bytes())
            case['unit'] = run(['systemctl', 'show', UNIT, '-p', ','.join(properties) + ',MainPID,InvocationID,BindPaths,BindReadOnlyPaths']).stdout.decode()
            actual = dict(line.split('=', 1) for line in case['unit'].splitlines() if '=' in line)
            core.require(actual['MainPID'] == str(case['pid']) and
                         case['mount_namespace'] != os.readlink('/proc/self/ns/mnt') and
                         'SSH_AUTH_SOCK' not in case['environment'], 'LOAD_LIVE_PROCESS')
            for name in ('User', 'Group', 'PrivateTmp', 'PrivateDevices', 'ProtectSystem', 'ProtectHome',
                         'NoNewPrivileges', 'MemoryMax', 'TasksMax', 'UMask', 'RestrictAddressFamilies'):
                core.require(actual[name] == properties[name], 'LOAD_EFFECTIVE_PROPERTY:' + name)
            case['parent_namespace_readback'] = dict(
                wrapper_sha256=core.digest(Path('/proc/' + str(case['pid']) + '/root/usr/bin/ssh').read_bytes()),
                mount_namespace=os.readlink('/proc/' + str(case['pid']) + '/ns/mnt'))
            core.require(case['wrapper_sha256'] == spec['wrapper_sha256'] and case['sockets'] == before,
                         'LOAD_NAMESPACE_BINDING')
            core.require(case['parent_namespace_readback']['wrapper_sha256'] == spec['wrapper_sha256'],
                         'LOAD_PARENT_NAMESPACE_READBACK')
            result['cases'][mode] = case
            run(['systemctl', 'stop', UNIT])
            save('/opt/fc-test/load-' + mode + '.result.json', dict(operation=spec['operation'],
                 outcome='STOPPED', replay='FORBIDDEN'))
        result['chains'] = {node: route_chain(generation, node, 'new') for node in GATEWAYS}
    finally:
        Path(KEY).write_bytes(key_bytes)
        run(['systemctl', 'stop', UNIT], check=False)
    result['test_binding_restored'] = Path(KEY).read_bytes() == key_bytes
    return result


def evaluate(result, snapshots, records):
    cases = result['cases']
    positives = cases.get('positive', {}).get('results', {})
    for node in GATEWAYS:
        core.require(positives.get(node, {}).get('status') == 'PASS', 'LOAD_CLIENT_FAILED:' + node)
        core.require(positives[node]['value'] == snapshots[node], 'LOAD_SNAPSHOT_MISMATCH')
        core.require(-15 <= cases['positive']['finished_at'] - snapshots[node]['observed_at'] <= 45,
                     'LOAD_SAMPLE_FRESHNESS')
        core.require(any(record['snapshot_sha256'] == core.digest(core.canonical(snapshots[node])) and
                         record['operation'] == cases['positive']['operation'] and record['role'] == node.upper()
                         for record in records[node]), 'LOAD_INDEPENDENT_RECEIVER')
        core.require(cases['bad-binding']['results'][node]['status'] == 'FAIL' and
                     'OWNER_CONTROL_ROUTE_REFUSED' in cases['bad-binding']['results'][node]['stderr'],
                     'LOAD_BINDING_NEGATIVE')
        core.require(not any(cases['bad-binding']['started_at'] <= record['at'] <=
                             cases['bad-binding']['finished_at'] for record in records[node]), 'LOAD_NEGATIVE_FALLBACK')
        core.require(len(records[node]) == (1 if node == 'nl1' else 3), 'LOAD_RECEIVER_CALL_COUNT')
    core.require(cases['swapped']['results']['nl1']['status'] == 'FAIL' and
                 cases['swapped']['results']['nl1']['reason'] == 'Wrong gateway sample', 'LOAD_DESTINATION_NEGATIVE')
    return 'PASS'


if __name__ == '__main__':
    if sys.argv[1:] == ['--receiver']:
        receiver()
    elif len(sys.argv) == 3 and sys.argv[1] == '--client':
        client(sys.argv[2])
    else:
        raise SystemExit('LOAD_MODE_REQUIRED')
