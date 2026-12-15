"""Pinned HTTP registration and native paid gateway fixtures, isolated guests only."""

import base64
import copy
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core
from scripts.owner_week_load_sandbox import file_binding
from scripts.owner_week_root_sandbox import client_identity, qualification_unit_state

HTTP_SHA = '58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627'
RECEIVER_SHA = '69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf'
PAID_SHA = 'f7571bd42bbd583017fc590b20c7c7097059d7f202fef8323558c4fa8f47885d'
ROOT = Path('/opt/apps/family_connect/friends-access')
AWG = Path('/opt/apps/family_connect/friends-awg')
TCP = Path('/opt/apps/family_connect/friends-tcp')
PUBLIC = Path('/opt/fc-http-runtime')
ARCHIVE = Path('/opt/apps/family_connect/private-ha02-receiver-0d181404201b8d27/activation/friends-http.pyz')
KEY = AWG / 'registration-key'
HOSTS = AWG / 'known_hosts'
UNIT = 'fc-native-http-qualification.service'
NODES = {'nl1': '185.10.158.212', 'nl2': '185.10.158.196'}


def environment_files(metadata):
    observed = metadata.get('environment_files_dbus')
    core.require(isinstance(observed, dict) and observed.get('type') == 'a(sb)'
                 and isinstance(observed.get('data'), list), 'HTTP_ENVIRONMENT_FILES_UNKNOWN')
    core.require(observed['data'] == [], 'HTTP_ENVIRONMENT_FILES_BINDINGS_REQUIRED')
    return []


def selected_inputs(package, generation, transition, metadata):
    report = json.loads((Path(package) / 'inventory.private.json').read_bytes())
    consumer = report['consumers']['http']
    source = Path(package) / 'executable_sources' / str(ARCHIVE).lstrip('/')
    core.require(core.digest(source.read_bytes()) == HTTP_SHA, 'HTTP_ARCHIVE_PIN')
    core.require(metadata['identity']['Uid'] == metadata['identity']['Gid'] == [0, 0, 0, 0]
                 and set(metadata['identity']['Groups']) <= {0}, 'HTTP_INSTALLED_IDENTITY')
    core.require(metadata['properties']['Environment_matches_saved'] is True, 'HTTP_ENVIRONMENT_CONTRACT')
    environment_files(metadata)
    properties = consumer['installed_properties']
    for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'WorkingDirectory'):
        core.require(properties[name] == metadata['properties'][name], 'HTTP_INSTALLED_PROPERTY:' + name)
    carrier = generation['carriers']['roots']['http']
    files = {path: entry for path, entry in generation['carriers']['files'].items() if str(Path(path).parent) == carrier}
    core.require({Path(path).name for path in files} == {'ssh', 'route.json', 'carrier.pyz'}, 'HTTP_CARRIER_SET')
    for path, entry in files.items():
        core.require(core.digest(base64.b64decode(entry['bytes_b64'])) == entry['sha256'], 'HTTP_CARRIER_PIN')
        if path.endswith('carrier.pyz'):
            original = next(value for name, value in report['original_carriers'].items() if name.endswith('/carrier.pyz'))
            core.require(entry['sha256'] == original['sha256'], 'HTTP_HELPER_CHANGED')
    core.require(core.digest(base64.b64decode(transition['override_b64'])) == transition['sha256'], 'HTTP_OVERRIDE_PIN')
    helpers = {path: entry for path, entry in generation['carriers']['files'].items()
               if str(Path(path).parent) == generation['carriers']['roots']['root'] and path.endswith('.py')}
    core.require(len(helpers) == 2, 'HTTP_PROXY_HELPERS')
    for path, entry in helpers.items():
        original = next(value for name, value in report['original_carriers'].items() if name.endswith('-root/' + Path(path).name))
        core.require(core.digest(base64.b64decode(entry['bytes_b64'])) == entry['sha256'] == original['sha256'], 'HTTP_PROXY_PIN')
    return dict(operation=generation['operation'], expires_at=generation['expires_at'], files=files,
                helpers=helpers, carrier_root=carrier, config=copy.deepcopy(generation['carriers']['configs']['http']),
                properties=properties, transition=transition, installed_metadata=metadata)


def imports():
    sys.path.insert(0, str(ARCHIVE))


def materials():
    from scripts.owner_week_service_sandbox import put
    imports()
    from control.friends.access import Access
    from control.friends import paid_beta
    from control.friends.gateway_routing import Policy, install, canonical, digest
    from control.friends.gateway_selection import install as install_selection
    from control.capture_gate import initialize
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from provisioning.friends_catalog import DOMAIN
    ROOT.mkdir(parents=True, mode=0o700, exist_ok=True)
    access = Access(ROOT / 'access.db')
    access.initialize()
    with paid_beta.connection(access.path, write=True) as database:
        paid_beta.migrate(database)
    put(ROOT / 'invites.json', core.canonical({node: access.invite() for node in NODES}))
    initialize(ARCHIVE.parent / 'gate')
    template = json.loads((PUBLIC / 'catalog-template.json').read_bytes())
    templates = [json.loads(base64.b64decode(value['payload'])) for value in template['legacy_catalogs'][:2]]
    signing = Ed25519PrivateKey.generate()
    anchor = signing.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    def signed(value):
        raw = canonical(value)
        return canonical(dict(payload=base64.b64encode(raw).decode(), signature=base64.b64encode(signing.sign(DOMAIN + raw)).decode()))
    envelopes = []
    selected = []
    for index, (node, host) in enumerate(NODES.items()):
        value = templates[index]
        value['sequence'] = index + 1
        gateway = next(item for item in value['gateways'] if item['country'] == 'nl')
        gateway['tcp']['server'] = host
        gateway['awg'] = re.sub(r'(?m)^Endpoint = [^\n]+', 'Endpoint = ' + host + ':51820', gateway['awg'])
        selected.append(dict(gateway, gateway_id='nl-amsterdam-' + node[-1]))
        envelopes.append(signed(value))
    hashes = [digest(raw) for raw in envelopes]
    raw = canonical(dict(schema=1, generation=1, legacy=hashes[0], admit=hashes[1],
        catalogs=[dict(node='nl-amsterdam-' + node[-1], sha256=sha) for node, sha in zip(NODES, hashes)]))
    policy = Policy(raw, anchor, dict(zip(hashes, envelopes)))
    directory = ROOT / 'gateway-routing'
    directory.mkdir(mode=0o700)
    put(directory / 'anchor.pub', base64.b64encode(anchor))
    put(directory / (policy.sha256 + '.policy.json'), raw)
    for sha, envelope in zip(hashes, envelopes):
        put(directory / (sha + '.catalog.json'), envelope)
    selection = signed(dict(schema=3, sequence=3, access='invite-test', gateways=selected))
    put(directory / (digest(selection) + '.selection.json'), selection)
    install(access, policy, envelopes[0])
    install_selection(access, ROOT, dict(schema=1, action='install-selection', operation_id='http-fixture-selection',
        policy_sha256=policy.sha256, catalog_sha256=digest(selection), previous_sha256=None))
    put(ROOT / 'catalog.json', envelopes[0])
    put(ROOT / 'transport-enforcement.json', core.canonical(dict(schema=1, profile='paid-transports-v2', enabled=True,
        hosts={'185.251.89.19': 'gateway-ru', **{host: 'nl-amsterdam-' + node[-1] for node, host in NODES.items()}})))


def stage_dependencies(tree, root):
    from scripts.owner_week_service_sandbox import put
    dependencies = json.loads((root / 'http-dependencies.json').read_bytes())
    core.require(dependencies['friends-http.pyz'] == HTTP_SHA and dependencies['gateway.py'] == RECEIVER_SHA
                 and dependencies['paid-transport.pyz'] == PAID_SHA, 'HTTP_DEPENDENCY_PINS')
    for relative, expected in dependencies.items():
        source = root / 'http-dependencies' / relative
        core.require(core.digest(source.read_bytes()) == expected, 'HTTP_DEPENDENCY_HASH')
        destination = PUBLIC / relative
        if relative.startswith('python/'):
            destination = Path('/usr/local/lib/python3.14/dist-packages') / relative.removeprefix('python/')
        put(tree / str(destination).lstrip('/'), source.read_bytes(), 0o755 if relative.startswith('native/') else 0o644)
    put(tree / str(ARCHIVE).lstrip('/'), (root / 'http-dependencies/friends-http.pyz').read_bytes())
    for name, source in [('awg-gateway.py', 'gateway.py'), ('paid-transport.pyz', 'paid-transport.pyz')]:
        put(tree / str(AWG / name).lstrip('/'), (root / 'http-dependencies' / source).read_bytes())
    for directory, name in [(AWG, 'awg'), (AWG, 'amneziawg-go'), (TCP, 'xray')]:
        put(tree / str(directory / name).lstrip('/'), (root / 'http-dependencies/native' / name).read_bytes(), 0o755)
    return dependencies


def prepare_interpreter(tree):
    interpreter = tree / str(ROOT / 'venv/bin/python').lstrip('/')
    interpreter.parent.mkdir(parents=True, exist_ok=True)
    if interpreter.is_symlink():
        core.require(os.readlink(interpreter) == '/usr/bin/python3.14' and
                     (tree / 'usr/bin/python3.14').is_file(), 'HTTP_EXISTING_INTERPRETER_CHANGED')
        return interpreter
    core.require(not interpreter.exists(), 'HTTP_EXISTING_INTERPRETER_CHANGED')
    interpreter.symlink_to('/usr/bin/python3.14')
    return interpreter


def prepare_tree(tree, root):
    from scripts.owner_week_service_sandbox import put, run, save
    spec = json.loads((root / 'http.json').read_bytes())
    stage_dependencies(tree, root)
    prepare_interpreter(tree)
    test = tree / 'opt/fc-test'
    put(test / 'http.json', core.canonical(spec))
    run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'http-sandbox-only', '-f', str(test / 'http-client')])
    put(tree / str(KEY).lstrip('/'), (test / 'http-client').read_bytes())
    put(tree / str(HOSTS).lstrip('/'), (test / 'known_hosts').read_bytes())
    put(tree / 'run/family-connect-http-ssh-original', (tree / 'usr/bin/ssh').read_bytes(), 0o755)
    for path, entry in {**spec['files'], **spec['helpers']}.items():
        put(tree / path.lstrip('/'), base64.b64decode(entry['bytes_b64']), entry['mode'])
    run(['chroot', str(tree), '/usr/bin/python3.14', '-I', '-B',
         '/opt/fc-source/scripts/owner_week_http_sandbox.py', '--materials'], timeout=30)
    replacements = {str(path): file_binding(str(path), tree / str(path).lstrip('/')) for path in (KEY, HOSTS)}
    checked = []
    def replace(value):
        if isinstance(value, dict):
            if set(value) == {'path', 'sha256', 'uid', 'gid', 'mode'}:
                actual = file_binding(value['path'], tree / value['path'].lstrip('/'))
                core.require(actual == replacements.get(value['path'], value), 'HTTP_NESTED_BINDING:' + value['path'])
                checked.append(actual)
                return actual
            return {key: replace(item) for key, item in value.items()}
        return [replace(item) for item in value] if isinstance(value, list) else value
    config = replace(spec['config'])
    carrier = tree / spec['carrier_root'].lstrip('/')
    old_hash = core.digest((carrier / 'route.json').read_bytes())
    put(carrier / 'route.json', core.canonical(config), 0o644)
    wrapper = (carrier / 'ssh').read_text()
    core.require(wrapper.count(old_hash) == 1, 'HTTP_WRAPPER_REFERENCE')
    put(carrier / 'ssh', wrapper.replace(old_hash, core.digest(core.canonical(config))), 0o755)
    spec.update(wrapper_sha256=core.digest((carrier / 'ssh').read_bytes()), checked_bindings=checked,
                interpreter_sha256=core.digest((tree / 'usr/bin/python3.14').read_bytes()),
                catalog=json.loads(next((tree / str(ROOT / 'gateway-routing').lstrip('/')).glob('*.selection.json')).read_bytes()))
    put(test / 'http.json', core.canonical(spec))
    save(root / 'http-fixture-bindings.json', spec)
    if (root / 'http-old.json').exists():
        from scripts import owner_week_http_lifecycle_sandbox as lifecycle
        lifecycle.prepare_old(tree, root, spec)
    return ('restrict,command="/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_http_sandbox.py --receiver",'
            'expiry-time="' + time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])) + '" ' +
            (test / 'http-client.pub').read_text().strip())


def initialize_paid_state(root, node):
    core.require(node in ('nl-amsterdam-1', 'nl-amsterdam-2'), 'HTTP_PAID_NODE')
    descriptor = os.open(root / 'transport-state.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(core.canonical(dict(schema=1, node=node, records={}, observed_at=int(time.time()))))
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def paid_readback(*, isolated=False):
    if not isolated and any(Path('/opt/fc-test', name).exists() for name in ('combined.json', 'native-executor.json')):
        from scripts.owner_week_service_sandbox import run
        return json.loads(run(['/usr/bin/python3.14', '-I', '-B', str(Path(__file__).resolve()),
            '--paid-readback-isolated'], env=dict(PATH='/usr/bin:/bin', LANG='C')).stdout)
    archive = AWG / 'paid-transport.pyz'
    core.require(core.digest(archive.read_bytes()) == PAID_SHA, 'HTTP_PAID_ARCHIVE')
    sys.path.insert(0, str(archive))
    from control.friends import transport_gateway
    core.require(transport_gateway.__file__ == str(archive) + '/control/friends/transport_gateway.py', 'HTTP_PAID_MODULE_ORIGIN')
    gateway = transport_gateway.Gateway(SimpleNamespace(ROOT=AWG))
    state = gateway.load()
    return state, dict(archive_sha256=PAID_SHA, module=transport_gateway.__file__, validated=True)


def validate_empty_gateway(readback, node):
    state = readback.get('state')
    core.require(readback.get('node') == node and isinstance(state, dict)
                 and state == dict(schema=1, node='nl-amsterdam-' + node[-1], records={}, observed_at=state.get('observed_at'))
                 and type(state.get('observed_at')) is int and state['observed_at'] > 0
                 and readback.get('paid_validation', {}).get('validated') is True
                 and readback['paid_validation']['archive_sha256'] == PAID_SHA, 'HTTP_PAID_PRESTATE_UNKNOWN')
    core.require(readback['peers'] == [] and not readback['awg'].strip()
                 and readback['tcp'].get('users', []) == [] and readback['records'] == [], 'HTTP_GATEWAY_NOT_EMPTY')


def gateway_setup():
    from scripts.owner_week_service_sandbox import guest_boundary, put, run
    node = guest_boundary().lower()
    core.require(node in NODES, 'HTTP_GATEWAY_SCOPE')
    core.require(os.geteuid() == 0, 'HTTP_PAID_OWNER')
    put(AWG / 'settings.json', core.canonical(dict(network='10.91.' + node[-1] + '.0/24')))
    put(AWG / 'transport-enforcement.json', core.canonical(dict(schema=1, profile='paid-transports-v2',
                                                            node='nl-amsterdam-' + node[-1], enabled=True)))
    initialize_paid_state(AWG, 'nl-amsterdam-' + node[-1])
    with sqlite3.connect(AWG / 'peers.db') as database:
        database.execute('CREATE TABLE peers (id INTEGER PRIMARY KEY AUTOINCREMENT, public TEXT UNIQUE NOT NULL)')
    (AWG / 'peers.db').chmod(0o600)
    put('/run/systemd/system/family-connect-friends-awg.service', '[Service]\nEnvironment=WG_I_PREFER_BUGGY_USERSPACE_TO_POLISHED_KMOD=1\n'
        'ExecStart=' + str(AWG / 'amneziawg-go') + ' -f fcopen31\nRestart=no\n', 0o644)
    config = dict(log=dict(loglevel='warning'), api=dict(tag='api', services=['HandlerService']),
        inbounds=[dict(tag='friends', listen='127.0.0.1', port=18443, protocol='vless',
                       settings=dict(clients=[], decryption='none')),
                  dict(tag='api', listen='127.0.0.1', port=18085, protocol='dokodemo-door', settings=dict(address='127.0.0.1'))],
        outbounds=[dict(protocol='freedom', tag='direct')],
        routing=dict(rules=[dict(type='field', inboundTag=['api'], outboundTag='api')]))
    put(TCP / 'server.json', core.canonical(config), 0o640)
    put('/run/systemd/system/family-connect-friends-tcp.service', '[Service]\nExecStart=' + str(TCP / 'xray') +
        ' run -config ' + str(TCP / 'server.json') + '\nRestart=no\n', 0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', 'family-connect-friends-awg.service', 'family-connect-friends-tcp.service'])
    deadline = time.monotonic() + 8
    while not Path('/sys/class/net/fcopen31').exists() and time.monotonic() < deadline:
        time.sleep(.1)
    run(['ip', 'link', 'set', 'fcopen31', 'up'])
    return gateway_readback()


def gateway_readback():
    from scripts.owner_week_service_sandbox import guest_boundary, run
    with sqlite3.connect(AWG / 'peers.db') as database:
        peers = list(database.execute('SELECT id,public FROM peers ORDER BY id'))
    state, validation = paid_readback()
    records = Path('/opt/fc-test/http-requests.jsonl')
    return dict(node=guest_boundary().lower(), peers=peers,
        awg=run([str(AWG / 'awg'), 'show', 'fcopen31', 'allowed-ips']).stdout.decode(),
        tcp=json.loads(run([str(TCP / 'xray'), 'api', 'inbounduser', '--server=127.0.0.1:18085', '-tag=friends']).stdout),
        state=state, paid_validation=validation,
        records=[json.loads(line) for line in records.read_text().splitlines()] if records.exists() else [])


def receiver():
    from scripts.owner_week_service_sandbox import guest_boundary
    node = guest_boundary().lower()
    spec = json.loads(Path('/opt/fc-test/http.json').read_bytes())
    core.require(node in NODES and os.environ.get('SSH_ORIGINAL_COMMAND') == 'register'
                 and time.time() < spec['expires_at'], 'HTTP_RECEIVER_SCOPE')
    core.require(core.digest((AWG / 'awg-gateway.py').read_bytes()) == RECEIVER_SHA
                 and core.digest((AWG / 'paid-transport.pyz').read_bytes()) == PAID_SHA, 'HTTP_RECEIVER_PIN')
    raw = sys.stdin.buffer.read(8193)
    core.require(len(raw) <= 8192, 'HTTP_REQUEST_LIMIT')
    request = json.loads(raw)
    core.require(set(request) == {'device', 'public_key', 'tcp_id', 'paid'}, 'HTTP_PAID_REQUIRED')
    started = time.time()
    from scripts.owner_week_service_sandbox import save
    lifecycle = Path('/opt/fc-test/http-lifecycle.json').exists()
    attempt = len(list(Path('/opt/fc-test').glob('http-register-' + request['device'] + '*.intent.json'))) + 1
    core.require(not lifecycle or attempt <= 2, 'HTTP_REGISTER_REPLAY_FORBIDDEN')
    suffix = '-' + str(attempt) if lifecycle else ''
    save('/opt/fc-test/http-register-' + request['device'] + suffix + '.intent.json',
         dict(operation=spec['operation'], at=started, outcome='UNKNOWN', replay='FORBIDDEN', request=request))
    answer = subprocess.run(['/usr/bin/python3.14', str(AWG / 'awg-gateway.py'), 'register'], input=raw,
                            capture_output=True, timeout=30)
    record = dict(operation=spec['operation'], node=node, at=started, finished_at=time.time(),
                  request=request, returncode=answer.returncode, receiver_sha256=RECEIVER_SHA, paid_sha256=PAID_SHA,
                  response=json.loads(answer.stdout) if answer.stdout.strip().startswith(b'{') else None,
                  stderr=answer.stderr.decode(errors='replace'), connection=os.environ['SSH_CONNECTION'])
    if lifecycle:
        record['operation_label_source'] = 'shared-spec-not-generation-proof'
        record['route_generation'] = 'UNKNOWN_UNTIL_OWNER_FLOW_CORRELATION'
    with open('/opt/fc-test/http-requests.jsonl', 'a') as output:
        output.write(json.dumps(record) + '\n'); output.flush()
    if lifecycle:
        from scripts import owner_week_http_lifecycle_sandbox as lifecycle_driver
        lifecycle_driver.receiver_barrier(node, attempt, record)
    sys.stdout.buffer.write(answer.stdout)
    sys.stderr.buffer.write(answer.stderr)
    raise SystemExit(answer.returncode)


def client(spec_path='/opt/fc-test/http.json', identity_name='actual-identity.json'):
    from scripts.owner_week_service_sandbox import save, process_start
    identity = client_identity('http')
    spec = json.loads(Path(spec_path).read_bytes())
    core.require(core.digest(ARCHIVE.read_bytes()) == HTTP_SHA, 'HTTP_EXECUTED_ARCHIVE')
    identity.update(mount_namespace=os.readlink('/proc/self/ns/mnt'), wrapper_sha256=core.digest(Path('/usr/bin/ssh').read_bytes()),
        starttime=process_start(os.getpid()), boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        invocation_id=os.environ.get('INVOCATION_ID', 'UNKNOWN'),
        interpreter_sha256=core.digest(Path('/proc/self/exe').read_bytes()), archive_sha256=HTTP_SHA,
        sockets={node: dict(inode=Path('/run/fc-mesh-owner-control-20261202/' + node + '.sock').stat().st_ino,
                           device=Path('/run/fc-mesh-owner-control-20261202/' + node + '.sock').stat().st_dev) for node in NODES})
    core.require(identity['wrapper_sha256'] == spec['wrapper_sha256'], 'HTTP_WRAPPER')
    save(ROOT / identity_name, identity)
    python = str(ROOT / 'venv/bin/python')
    os.execv(python, [python, '-I', str(ARCHIVE), '--port', '18086', '--capture-gate', str(ARCHIVE.parent / 'gate')])


def post(path, value):
    connection = http.client.HTTPConnection('127.0.0.1', 18086, timeout=20)
    try:
        connection.request('POST', path, body=core.canonical(value), headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        return dict(status=response.status, body=json.loads(response.read()))
    finally:
        connection.close()


def qualification_steps():
    from scripts.owner_week_service_sandbox import guest_boundary, run, put, save, route_chain
    core.require(guest_boundary() == 'RU', 'HTTP_CLIENT_SCOPE')
    imports()
    from device_identity.device import DeviceIdentity
    spec = json.loads(Path('/opt/fc-test/http.json').read_bytes())
    generation = json.loads(Path('/opt/fc-test/new.json').read_bytes())
    properties = spec['properties']
    environment_files(spec['installed_metadata'])
    lines = ['[Service]', 'Restart=no']
    for name, value in properties.items():
        if name in ('EnvironmentFiles', 'SystemCallFilter'):
            core.require(value in (None, '', '~'), 'HTTP_UNSUPPORTED_PROPERTY')
        elif value is not None:
            lines.append(name + '=' + value)
    put('/run/systemd/system/' + UNIT, '\n'.join(lines) + '\nExecStart=/usr/bin/python3.14 '
        '/opt/fc-source/scripts/owner_week_http_sandbox.py --client\n', 0o644)
    put('/run/systemd/system/' + UNIT + '.d/route.conf', base64.b64decode(spec['transition']['override_b64']), 0o644)
    result = dict(cases={}, operation=spec['operation'])
    key = KEY.read_bytes()
    save('/opt/fc-test/http-start.intent.json', dict(operation=spec['operation'], outcome='UNKNOWN', replay='FORBIDDEN'))
    try:
        run(['systemctl', 'daemon-reload'])
        started = run(['systemctl', 'start', UNIT], check=False)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            check = run(['ss', '-ltnH', 'sport', '=', ':18086'])
            if check.stdout.strip(): break
            time.sleep(.1)
        result['unit'] = qualification_unit_state(run, UNIT, properties)
        if started.returncode or not check.stdout.strip():
            result['unit_failure'] = dict(unit=result['unit'], start_returncode=started.returncode,
                journal=run(['journalctl', '-u', UNIT, '--no-pager', '-n', '45']).stdout.decode())
            return result
        actual = json.loads((ROOT / 'actual-identity.json').read_bytes())
        effective = dict(line.split('=', 1) for line in result['unit'].splitlines() if '=' in line)
        core.require(effective['MainPID'] == str(actual['pid']) and actual['mount_namespace'] != os.readlink('/proc/self/ns/mnt'), 'HTTP_PROCESS_NAMESPACE')
        for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'ProtectSystem', 'PrivateTmp',
                     'ProtectHome', 'NoNewPrivileges', 'MemoryMax', 'TasksMax', 'Environment', 'WorkingDirectory'):
            core.require(effective[name] == properties[name], 'HTTP_EFFECTIVE_PROPERTY:' + name)
        actual['parent_wrapper_sha256'] = core.digest(Path('/proc/' + str(actual['pid']) + '/root/usr/bin/ssh').read_bytes())
        core.require(actual['parent_wrapper_sha256'] == spec['wrapper_sha256'] and actual['interpreter_sha256'] == spec['interpreter_sha256'], 'HTTP_EXECUTABLE_NAMESPACE')
        core.require(actual['sockets'] == {node: dict(inode=Path(path).stat().st_ino, device=Path(path).stat().st_dev)
                     for node, path in generation['paths']['sockets'].items()}, 'HTTP_SOCKET_BINDING')
        result['identity'] = actual
        invites = json.loads((ROOT / 'invites.json').read_bytes())
        for node in NODES:
            identity = DeviceIdentity.generate()
            def proof(purpose, invitation=''):
                challenge = post('/friends/challenge', dict(public_identity=identity.public_identity,
                    wireguard_public_key=identity.wireguard_public_key, purpose=purpose, invitation=invitation))
                core.require(challenge['status'] == 200, 'HTTP_CHALLENGE_FAILED')
                return identity.prove_transport_key(challenge['body']['challenge'])
            activation = post('/friends/activate', proof('activate', invites[node]))
            core.require(activation['status'] == 200, 'HTTP_ACTIVATION_FAILED')
            target = 'nl-amsterdam-' + node[-1]
            path = '/friends/gateway-configuration/' + target
            valid = proof('gateway:' + target)
            wrong = dict(valid, signature=base64.b64encode(bytes(64)).decode())
            cases = {}
            for mode, payload in [('bad-proof', wrong), ('positive', valid), ('spent-proof', valid)]:
                yield dict(phase='before', node=node, case=mode, operation=spec['operation'])
                save('/opt/fc-test/http-' + node + '-' + mode + '.intent.json', dict(operation=spec['operation'], outcome='UNKNOWN', replay='FORBIDDEN'))
                before = time.time()
                cases[mode] = dict(started_at=before, response=post(path, payload), finished_at=time.time())
                yield dict(phase='after', node=node, case=mode, operation=spec['operation'])
            fresh = proof('gateway:' + target)
            yield dict(phase='before', node=node, case='bad-binding', operation=spec['operation'])
            save('/opt/fc-test/http-' + node + '-bad-binding.intent.json', dict(operation=spec['operation'], outcome='UNKNOWN', replay='FORBIDDEN'))
            KEY.write_bytes(key + b'\n')
            try:
                before = time.time()
                cases['bad-binding'] = dict(started_at=before, response=post(path, fresh), finished_at=time.time())
            finally:
                KEY.write_bytes(key)
            yield dict(phase='after', node=node, case='bad-binding', operation=spec['operation'])
            with sqlite3.connect(ROOT / 'access.db') as database:
                device = database.execute('SELECT device,public,wg,tcp,revoked FROM devices WHERE device=?', (identity.reference,)).fetchone()
                import hashlib
                consumed = database.execute('SELECT used FROM challenges WHERE nonce=?', (hashlib.sha256(fresh['challenge'].encode()).hexdigest(),)).fetchone()[0]
            result['cases'][node] = dict(cases=cases, expected=dict(device=identity.reference,
                public_key=identity.wireguard_public_key, public_identity=identity.public_identity, tcp_id=device[3],
                address='10.91.' + node[-1] + '.2/32', gateway_id=target, catalog=spec['catalog']), api_device=device,
                binding_negative_proof_consumed=consumed)
            save('/opt/fc-test/http-' + node + '.result.json', result)
        result['chains'] = {node: route_chain(generation, node, 'new') for node in NODES}
    except Exception as error:
        result['unit_failure'] = dict(error=str(error), unit=qualification_unit_state(run, UNIT, properties),
            journal=run(['journalctl', '-u', UNIT, '--no-pager', '-n', '45']).stdout.decode())
    finally:
        KEY.write_bytes(key)
        result['binding_restored'] = KEY.read_bytes() == key
        stopped = run(['systemctl', 'stop', UNIT], check=False)
        core.require(stopped.returncode == 0, 'HTTP_STOP_UNKNOWN_NO_REPLAY')
        result['stopped_unit'] = qualification_unit_state(run, UNIT, properties)
        save('/opt/fc-test/http.result.json', result)
    return result


_qualification = None


def qualify():
    global _qualification
    core.require(_qualification is None, 'HTTP_REPLAY_FORBIDDEN')
    _qualification = qualification_steps()
    return qualification_next()


def qualification_next():
    core.require(_qualification is not None, 'HTTP_NOT_STARTED')
    try:
        return dict(done=False, barrier=next(_qualification))
    except StopIteration as finished:
        return dict(done=True, result=finished.value)


def qualification_close():
    if _qualification is not None:
        _qualification.close()
    path = Path('/opt/fc-test/http.result.json')
    return json.loads(path.read_bytes()) if path.exists() else dict(observation_error='HTTP_RESULT_UNKNOWN')


def run_qualification(controller, guests, evidence):
    from scripts.owner_week_service_sandbox import save
    deadline = time.monotonic() + 120
    observations = []
    first_native_failure = None
    def request(guest, action):
        remaining = deadline - time.monotonic()
        core.require(remaining > 0, 'HTTP_QUALIFICATION_DEADLINE')
        return guest.request(action, _timeout=remaining)
    try:
        step = request(controller, 'http-qualify')
        while not step['done']:
            observed = dict(barrier=step['barrier'], readbacks={
                node: request(guests[node.upper()], 'http-readback') for node in NODES})
            save(evidence / ('http-observation-' + str(len(observations)) + '.json'), observed)
            observations.append(observed)
            if first_native_failure is None:
                for node, value in observed['readbacks'].items():
                    failed = next((record for record in value['records'] if record['returncode'] != 0), None)
                    if failed is not None:
                        first_native_failure = dict(stage='PINNED_REGISTER', node=node,
                            returncode=failed['returncode'], stderr=failed['stderr'], barrier=step['barrier'])
                        break
            step = request(controller, 'http-next')
        result = step['result']
    except Exception as error:
        result = controller.request('http-close', _timeout=15)
        result['observation_error'] = str(error)
    result['causal_readbacks'] = observations
    if first_native_failure is not None:
        result['first_native_failure'] = first_native_failure
    return result


def evaluate_causality(result, readbacks):
    observations = result.get('causal_readbacks')
    core.require(not result.get('observation_error') and isinstance(observations, list)
                 and len(observations) == 16, 'HTTP_RECEIVER_OBSERVATION_UNKNOWN')
    previous = {node: [] for node in NODES}
    offset = 0
    for selected in NODES:
        for mode in ('bad-proof', 'positive', 'spent-proof', 'bad-binding'):
            pair = observations[offset:offset + 2]
            offset += 2
            snapshots = []
            for phase, observed in zip(('before', 'after'), pair):
                core.require(observed.get('barrier') == dict(phase=phase, node=selected, case=mode,
                    operation=result['operation']), 'HTTP_OBSERVATION_SCOPE')
                values = observed.get('readbacks')
                core.require(isinstance(values, dict) and set(values) == set(NODES), 'HTTP_RECEIVER_OBSERVATION_UNKNOWN')
                snapshot = {}
                for node in NODES:
                    value = values[node]
                    core.require(isinstance(value, dict) and value.get('node') == node
                                 and isinstance(value.get('records'), list), 'HTTP_RECEIVER_OBSERVATION_UNKNOWN')
                    core.require(all(record.get('node') == node and record.get('operation') == result['operation']
                                     for record in value['records']), 'HTTP_RECEIVER_SCOPE')
                    snapshot[node] = value['records']
                snapshots.append(snapshot)
            before, after = snapshots
            core.require(before == previous, 'HTTP_UNCORRELATED_DISPATCH')
            expected = copy.deepcopy(before)
            if mode == 'positive':
                expected[selected] = readbacks[selected]['records']
                core.require(len(expected[selected]) == 1 and not before[selected], 'HTTP_POSITIVE_DISPATCH')
            core.require(after == expected, 'HTTP_NEGATIVE_DISPATCH' if mode != 'positive' else 'HTTP_POSITIVE_DISPATCH')
            previous = after
    core.require(previous == {node: readbacks[node]['records'] for node in NODES}, 'HTTP_UNCORRELATED_DISPATCH')


def evaluate(result, readbacks):
    core.require(result.get('binding_restored') is True and set(result.get('cases', {})) == set(NODES), 'HTTP_CASES_INCOMPLETE')
    for node in NODES:
        entry = result['cases'][node]
        expected, cases, readback = entry['expected'], entry['cases'], readbacks[node]
        positive = cases['positive']['response']
        core.require(positive['status'] == 200 and set(positive['body']) == {'device', 'country', 'address', 'tcp_id', 'catalog', 'gateway_id'}, 'HTTP_SUCCESS_SCHEMA:' + node)
        core.require(all(positive['body'][name] == expected[name] for name in ('device', 'address', 'tcp_id', 'gateway_id'))
                     and positive['body']['country'] == 'nl' and positive['body']['catalog'] == expected['catalog'], 'HTTP_RESPONSE_BINDING')
        records = readback['records']
        core.require(readback['node'] == node and len(records) == 1 and records[0]['returncode'] == 0
                     and records[0]['operation'] == result['operation'] and records[0]['node'] == node, 'HTTP_NATIVE_RECORD_COUNT')
        core.require(records[0]['receiver_sha256'] == RECEIVER_SHA and records[0]['paid_sha256'] == PAID_SHA, 'HTTP_NATIVE_PINS')
        request = records[0]['request']
        core.require(all(request[name] == expected[name] for name in ('device', 'public_key', 'tcp_id')), 'HTTP_RECEIVER_REQUEST_BINDING')
        core.require(records[0]['response'] == dict(public_key=expected['public_key'], address=expected['address'], transport='amneziawg-3.1'), 'HTTP_RECEIVER_REPLY')
        core.require(readback['peers'] == [[1, expected['public_key']]] and readback['awg'].split() == [expected['public_key'], expected['address']], 'HTTP_NATIVE_AWG_STATE')
        users = readback['tcp'].get('users', [])
        core.require(len(users) == 1 and users[0]['email'] == expected['device'] + '@family.test'
                     and users[0]['account']['id'] == expected['tcp_id'], 'HTTP_NATIVE_TCP_STATE')
        core.require(set(readback['state']['records']) == {expected['device']}
                     and readback['state']['records'][expected['device']]['applied']['allowed'] is True, 'HTTP_PAID_APPLIED')
        core.require(readback['state']['schema'] == 1 and readback['state']['node'] == expected['gateway_id']
                     and readback['paid_validation']['validated'] is True
                     and all(readback['state']['records'][expected['device']]['decision'][name] == expected[name]
                             for name in ('device', 'public_key', 'tcp_id')), 'HTTP_PAID_BINDING')
        core.require(entry['api_device'] == [expected['device'], expected['public_identity'],
                     expected['public_key'], expected['tcp_id'], 0], 'HTTP_API_IDENTITY')
        core.require(cases['bad-proof']['response']['status'] in (400, 403)
                     and cases['spent-proof']['response']['status'] == 403
                     and cases['bad-binding']['response']['status'] == 503
                     and entry['binding_negative_proof_consumed'] == 1, 'HTTP_NEGATIVE_REFUSAL')
    evaluate_causality(result, readbacks)
    return 'PASS'


if __name__ == '__main__':
    if sys.argv[1:] == ['--paid-readback-isolated']:
        print(json.dumps(paid_readback(isolated=True)))
    else:
        {'--materials': materials, '--receiver': receiver, '--client': client}[sys.argv[1]]()
