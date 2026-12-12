"""Pinned native renewal/directory execution in the one-shot private sandbox."""

import base64
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core
from scripts.owner_week_load_sandbox import file_binding

BASE = '/var/lib/fc-profile-control/mesh2-fcb3116414571654'
RUNTIME = BASE + '/renewal'
KEY = '/opt/apps/family_connect/friends-restricted/sync.key'
HOSTS = '/var/lib/fc-profile-control/pinned-venv-cutover/nl-replacement-known-hosts'
HOSTS_SECONDARY = BASE + '/ams2-known-hosts'
PUBLIC = '/opt/fc-root-runtime'
PRIVATE = '/opt/apps/family_connect/friends-restricted/native-root'
RECEIVER = '/opt/fc-root-receiver'
SOURCE_SHA = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
CLIENTS = {'renewal': ('production_transport.py', '596120f562ea50ea13a29f143393db3688eeab845bf2fa19f47499fc0012c7ef'),
           'directory': ('scheduled_evaluate.py', '53f5e256667b8724d344b216b4e51e1986c7ce8eadb875ab77f06d55fd866c0e')}
GATEWAYS = {'nl1': '185.10.158.212', 'nl2': '185.10.158.196'}
RECEIVER_SHA = '0120dad028ead353b8b83a600538f3e578b2b46ddf871bf16e97529f9449f450'
API_SHA = '24713376b3e91a39041f651cc99f849497c1a9d373464ace8828cf5e60b5fbe9'


def selected_inputs(package, generation, transitions, identity):
    report = json.loads((Path(package) / 'inventory.private.json').read_bytes())
    core.require(identity == dict(uid=0, gid=0, groups=[0], environment_files=[]), 'ROOT_IDENTITY')
    sources = {}
    for path in report['consumers']['renewal']['source_paths']:
        entry = report['executable_sources'][path]
        raw = (Path(package) / 'executable_sources' / path.lstrip('/')).read_bytes()
        core.require(core.digest(raw) == entry['sha256'], 'ROOT_SOURCE_PIN')
        sources[path] = dict(entry, bytes_b64=base64.b64encode(raw).decode())
    modules = {Path(path).name: entry['sha256'] for path, entry in sources.items() if Path(path).parent == Path(RUNTIME)}
    core.require(len(modules) == 14 and core.digest(core.canonical(modules)) == SOURCE_SHA, 'ROOT_INSTALLED_MODULE_SET')
    for filename, expected in CLIENTS.values():
        core.require(modules[filename] == expected, 'ROOT_CLIENT_PIN')
    carrier = generation['carriers']['roots']['root']
    files = {path: entry for path, entry in generation['carriers']['files'].items() if str(Path(path).parent) == carrier}
    core.require(len(files) == 4, 'ROOT_CARRIER_SET')
    for path, entry in files.items():
        core.require(core.digest(base64.b64decode(entry['bytes_b64'])) == entry['sha256'], 'ROOT_CARRIER_PIN')
        if path.endswith('.py'):
            old = next(value for name, value in report['original_carriers'].items() if name.endswith('-root/' + Path(path).name))
            core.require(old['sha256'] == entry['sha256'], 'ROOT_HELPER_CHANGED')
    consumers = {}
    for name in CLIENTS:
        source = report['consumers'][name]
        properties = source['installed_properties']
        core.require(properties['User'] == 'root' and properties['Group'] == properties['Environment'] ==
                     properties['SupplementaryGroups'] == '', 'ROOT_SERVICE_IDENTITY')
        transition = transitions[source['unit']]
        core.require(core.digest(base64.b64decode(transition['override_b64'])) == transition['sha256'], 'ROOT_OVERRIDE_PIN')
        consumers[name] = dict(properties=properties, transition=transition)
    return dict(operation=generation['operation'], expires_at=generation['expires_at'], sources=sources,
                source_files=modules, source_sha256=SOURCE_SHA, files=files, carrier_root=carrier,
                config=copy.deepcopy(generation['carriers']['configs']['root']), consumers=consumers, identity=identity)


def imports():
    sys.path[:0] = [RUNTIME, PUBLIC + '/python', PUBLIC + '/api.pyz']


def canonical_locator(folder):
    from scripts.owner_week_service_sandbox import put
    from control.friends.profile_store import Locator, metadata
    canonical_folder = folder / 'canonical'
    canonical_folder.mkdir(mode=0o750, exist_ok=True)
    canonical_folder.chmod(0o750)
    os.chown(canonical_folder, 0, 991)
    put(canonical_folder / 'profile.json', (folder / 'live/gateway.json').read_bytes(), 0o640)
    os.chown(canonical_folder / 'profile.json', 0, 991)
    for name in ('control', 'operations'):
        (folder / name).mkdir(mode=0o700, exist_ok=True)
    put(folder / 'control/lock', b'')
    publisher = folder / 'live'
    info = publisher.stat()
    locator = dict(schema=1, lock_version=1, profile=str(canonical_folder / 'profile.json'),
        lock=str(folder / 'control/lock'), operations=str(folder / 'operations'), reader_gid=991,
        directory=dict(path=str(publisher / 'directory.json'), metadata=metadata((publisher / 'directory.json').stat()),
            publisher_parent=dict(path=str(publisher), **metadata(info), device=info.st_dev, inode=info.st_ino),
            publisher_contract=[[PUBLIC + '/receiver.pyz', RECEIVER_SHA, dict(uid=0, gid=0, mode=0o644)]]))
    path = folder / 'locator.json'
    put(path, core.canonical(locator))
    loaded = Locator.load(path)
    if Path('/proc/self/mountinfo').exists():
        loaded.validate()
    return dict(profile_locator=str(path), profile_locator_sha256=core.digest(path.read_bytes()))


def materials():
    imports()
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
    from device_identity.device import DeviceIdentity
    from control.friends.restricted import DOMAIN, PROTOCOL, iso, utc, directory, delegation
    from credential_renewal import Validator, canonical, atomic, private_directory
    from scripts.owner_week_service_sandbox import put
    spec = json.loads(Path('/opt/fc-test/root.json').read_bytes())
    now = int(time.time())
    private_directory(Path(PRIVATE))
    fixture = {}
    for node in GATEWAYS:
        folder = Path(PRIVATE) / node
        folder.mkdir(mode=0o700)
        private_directory(folder)
        for name in ('live', 'state'):
            (folder / name).mkdir(mode=0o700)
            private_directory(folder / name)
        anchor, signer = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
        identity = DeviceIdentity.generate()
        public = base64.b64decode(identity.public_identity)
        leaf_key = Ed25519PrivateKey.from_private_bytes(identity._identity.get_private_key()[32:])
        family, gateway = 'a' * 32, identity.reference
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'isolated-' + node)])
        authority = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(signer.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(utc(now - 5)).not_valid_after(utc(now + 86395))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
            .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(signer.public_key()), False).sign(signer, None))
        claims = x509.Name([x509.NameAttribute(NameOID.SERIAL_NUMBER, gateway)] +
            [x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, claim) for claim in
             ('protocol=' + PROTOCOL, 'family=' + family, 'role=gateway', 'revision=1')])
        leaf = (x509.CertificateBuilder().subject_name(claims).issuer_name(subject).public_key(leaf_key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(utc(now - 5)).not_valid_after(utc(now + 14395))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), False)
            .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier('urn:family-connect:identity:' + public.hex())]), False)
            .sign(signer, None))
        crl = (x509.CertificateRevocationListBuilder().issuer_name(subject).last_update(utc(now - 5))
            .next_update(utc(now + 14395)).add_extension(x509.CRLNumber(1), False).sign(signer, None))
        trust = dict(version=1, sequence=1, family=family, gateway=gateway, authority=authority.public_bytes(Encoding.PEM).decode(),
                     minimum_revision=1, issued_at=now - 5, expires_at=now + 86395)
        payload = canonical(trust)
        manifest = dict(payload=base64.b64encode(payload).decode(), signature=base64.b64encode(anchor.sign(DOMAIN + payload)).decode())
        profile = dict(authority=trust['authority'], certificate=leaf.public_bytes(Encoding.PEM).decode(),
                       revocations=crl.public_bytes(Encoding.PEM).decode(), family=family, gateway=gateway,
                       minimum_revision=1, minimum_crl=1,
                       private_key=base64.b64encode(identity._identity.get_private_key()).decode())
        seeds = canonical(dict(version=1, family=family, issued_at=iso(now - 1), expires_at=iso(now + 3599),
                               seeds=[dict(transport='telemost-webrtc', join_url='https://telemost.yandex.ru/j/isolated-' + node, gateway=gateway)]))
        directory(seeds, family, gateway, now)
        atomic(folder / 'live/gateway.json', canonical(profile))
        atomic(folder / 'live/directory.json', seeds)
        atomic(folder / 'anchor', base64.b64encode(anchor.public_key().public_bytes_raw()))
        node_config = dict(schema=1, role='NL', live=str(folder / 'live'), state=str(folder / 'state'), database=None,
            anchor=str(folder / 'anchor'), anchor_sha256=core.digest(anchor.public_key().public_bytes_raw()),
            api_archive=PUBLIC + '/api.pyz', api_sha256=API_SHA, service_units=['fc-test-gateway.service'],
            source_files=spec['source_files'], source_sha256=SOURCE_SHA)
        node_config.update(canonical_locator(folder))
        atomic(folder / 'node.json', canonical(node_config))
        grant = dict(device=gateway, family=family, revision=1, expires=now + 14395, revoked=0)
        public_authority = dict(authority=manifest, crl=profile['revocations'], grants=[grant], pending_revocations=0)
        Validator(anchor.public_key().public_bytes_raw(), delegation).validate(canonical(dict(schema=1,
            authority=manifest, crl=profile['revocations'], certificate=profile['certificate'], grants=[grant])), now)
        fixture[node] = dict(gateway=gateway, anchor=base64.b64encode(anchor.public_key().public_bytes_raw()).decode(),
                             authority=public_authority, node_config=node_config,
                             expected_snapshot=dict(schema=1, profile={key: value for key, value in profile.items() if key != 'private_key'},
                                                    directory=base64.b64encode(seeds).decode()))
    routes = {node: dict(key=KEY, known_hosts=HOSTS if node == 'nl1' else HOSTS_SECONDARY,
                        target='family-restricted@' + address) for node, address in GATEWAYS.items()}
    controller = dict(schema=2, node_config=BASE + '/node-fleet.json', coordinator_state=PRIVATE + '/coordinator',
                      nl_source_sha256=SOURCE_SHA, ssh=routes['nl1'], approved_leaf_crl_schedule=False,
                      secondary=dict(source_sha256=SOURCE_SHA, ssh=routes['nl2']))
    put(BASE + '/controller-fleet.json', core.canonical(controller))
    put(BASE + '/node-fleet.json', core.canonical(fixture['nl1']['node_config']))
    put(PRIVATE + '/fixtures.json', core.canonical(fixture))
    from node import construct
    for node in GATEWAYS if Path('/proc/self/mountinfo').exists() else ():
        participant, expected = construct(Path(PRIVATE) / node / 'node.json')
        core.require(expected == SOURCE_SHA, 'ROOT_CONSTRUCT_SOURCE')
        fixture[node]['expected_inspect'] = participant.inspect()
        os.close(participant.pinned_archive_descriptor)
    put(PRIVATE + '/fixtures.json', core.canonical(fixture))


def prepare_tree(tree, root):
    from scripts.owner_week_service_sandbox import put, run, save
    spec = json.loads((root / 'root.json').read_bytes())
    dependencies = json.loads((root / 'root-dependencies.json').read_bytes())
    for relative, expected in dependencies.items():
        source = root / 'root-dependencies' / relative
        core.require(core.digest(source.read_bytes()) == expected, 'ROOT_DEPENDENCY_PIN')
        put(tree / PUBLIC.lstrip('/') / relative, source.read_bytes(), 0o644)
    core.require(dependencies['receiver.pyz'] == RECEIVER_SHA and dependencies['api.pyz'] == API_SHA, 'ROOT_ARCHIVE_PIN')
    put(tree / 'usr/bin/sudo', (root / 'root-dependencies/sudo').read_bytes(), 0o4755)
    put(tree / 'etc/pam.d/sudo', (root / 'root-dependencies/sudo.pam').read_bytes(), 0o644)
    put(tree / 'etc/sudoers', 'Defaults !requiretty\nroot ALL=(ALL) ALL\nfamily-restricted ALL=(root) NOPASSWD: '
        '/opt/apps/family_connect/friends-restricted/bin/credential-node-rpc\n', 0o440)
    for path, entry in {**spec['sources'], **spec['files']}.items():
        put(tree / path.lstrip('/'), base64.b64decode(entry['bytes_b64']), entry['mode'])
    for path in (PRIVATE, '/opt/apps/family_connect/friends-access'):
        (tree / path.lstrip('/')).mkdir(parents=True, mode=0o700, exist_ok=True)
    test = tree / 'opt/fc-test'
    put(test / 'root.json', core.canonical(spec))
    run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'root-sandbox-only', '-f', str(test / 'root-client')])
    put(tree / KEY.lstrip('/'), (test / 'root-client').read_bytes())
    put(tree / HOSTS.lstrip('/'), (test / 'known_hosts').read_bytes())
    put(tree / HOSTS_SECONDARY.lstrip('/'), (test / 'known_hosts').read_bytes())
    put(tree / 'run/family-connect-ssh-original', (tree / 'usr/bin/ssh').read_bytes(), 0o755)
    run(['chroot', str(tree), '/usr/bin/python3.14', '/opt/fc-source/scripts/owner_week_root_sandbox.py', '--materials'], timeout=30)
    replacements = {path: file_binding(path, tree / path.lstrip('/')) for path in
                    (KEY, HOSTS, HOSTS_SECONDARY, BASE + '/controller-fleet.json', BASE + '/node-fleet.json')}
    spec['config']['routes'] = [route for route in spec['config']['routes'] if route['argv'][-1] == 'restricted-sync']
    core.require(len(spec['config']['routes']) == 2, 'ROOT_SELECTED_ROUTES')
    checked = []
    def replace(value):
        if isinstance(value, dict):
            if set(value) == {'path', 'sha256', 'uid', 'gid', 'mode'}:
                actual = file_binding(value['path'], tree / value['path'].lstrip('/'))
                core.require(actual == replacements.get(value['path'], value), 'ROOT_NESTED_BINDING:' + value['path'])
                checked.append(actual)
                return actual
            return {key: replace(item) for key, item in value.items()}
        return [replace(item) for item in value] if isinstance(value, list) else value
    config = replace(spec['config'])
    carrier = tree / spec['carrier_root'].lstrip('/')
    old_hash = core.digest((carrier / 'route.json').read_bytes())
    put(carrier / 'route.json', core.canonical(config), 0o644)
    wrapper = (carrier / 'ssh').read_text()
    core.require(wrapper.count(old_hash) == 1, 'ROOT_WRAPPER_REFERENCE')
    put(carrier / 'ssh', wrapper.replace(old_hash, core.digest(core.canonical(config))), 0o755)
    spec.update(wrapper_sha256=core.digest((carrier / 'ssh').read_bytes()), checked_bindings=checked)
    put(test / 'root.json', core.canonical(spec))
    for start in (tree / PUBLIC.lstrip('/'), tree / 'opt/fc-source'):
        for directory, unused_dirs, unused_files in os.walk(start):
            Path(directory).chmod(0o755)
        parent = start
        while parent != tree:
            parent.chmod(0o755)
            parent = parent.parent
    core.require((tree / PRIVATE.lstrip('/')).stat().st_mode & 0o777 == 0o700, 'ROOT_PRIVATE_PERMISSIONS')
    save(root / 'root-fixture-bindings.json', spec)
    return ('restrict,command="/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_root_sandbox.py --receiver",'
            'expiry-time="' + time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])) + '" ' +
            (test / 'root-client.pub').read_text().strip())


def gateway_setup():
    from scripts.owner_week_service_sandbox import guest_boundary, put, run, save
    node = guest_boundary().lower()
    core.require(node in GATEWAYS, 'ROOT_GATEWAY_ONLY')
    save('/opt/fc-test/root-setup.intent.json', dict(outcome='UNKNOWN', replay='FORBIDDEN', action='SETUP_TEST_RECEIVER'))
    imports()
    private = Path(PRIVATE) / node
    config = json.loads((private / 'node.json').read_bytes())
    config.update(canonical_locator(private))
    put(private / 'node.json', core.canonical(config))
    run(['groupadd', '-g', '991', 'family-restricted'])
    run(['useradd', '-u', '991', '-g', '991', '-M', '-d', RECEIVER, '-s', '/bin/sh', 'family-restricted'])
    run(['usermod', '-p', '*', 'family-restricted'])
    folder = Path(RECEIVER)
    folder.mkdir(mode=0o700)
    os.chown(folder, 991, 991)
    for name, source in [('profile.json', 'gateway.json'), ('directory.json', 'directory.json')]:
        put(folder / name, (Path(PRIVATE) / node / 'live' / source).read_bytes())
        os.chown(folder / name, 991, 991)
    spec = json.loads(Path('/opt/fc-test/root.json').read_bytes())
    put(folder / 'operation.json', core.canonical(dict(operation=spec['operation'], expires_at=spec['expires_at'], node=node)))
    os.chown(folder / 'operation.json', 991, 991)
    grants = Path('/opt/fc-test/authorized_keys').read_text().splitlines()
    put(folder / 'authorized_keys', next(line for line in grants if 'owner_week_root_sandbox.py' in line) + '\n')
    os.chown(folder / 'authorized_keys', 991, 991)
    path = '/opt/apps/family_connect/friends-restricted/bin/credential-node-rpc'
    put(path, '#!/bin/sh\nexport PYTHONPATH=' + PUBLIC + '/python\nexec /usr/bin/python3.14 ' +
        RUNTIME + '/node.py --config ' + PRIVATE + '/' + node + '/node.json\n', 0o755)
    with open('/etc/ssh/sshd_config.fc-test', 'a') as output:
        output.write('\nMatch User family-restricted\nAuthorizedKeysFile ' + RECEIVER + '/authorized_keys\n')
    run(['systemctl', 'restart', 'fc-test-sshd.service'])
    result = readback()
    save('/opt/fc-test/root-setup.result.json', dict(outcome='READY', replay='FORBIDDEN', readback=result))
    return result


def readback(*, isolated=False):
    if not isolated and Path('/opt/fc-test/combined.json').exists():
        from scripts.owner_week_service_sandbox import run
        return json.loads(run(['/usr/bin/python3.14', '-I', str(Path(__file__).resolve()),
            '--readback-isolated'], env=dict(PATH='/usr/bin:/bin', LANG='C')).stdout)
    from scripts.owner_week_service_sandbox import guest_boundary
    node = guest_boundary().lower()
    imports()
    if isolated:
        from control.friends import profile_store
        core.require(core.digest(Path(PUBLIC + '/api.pyz').read_bytes()) == API_SHA and
            profile_store.__file__ == PUBLIC + '/api.pyz/control/friends/profile_store.py', 'ROOT_PROFILE_MODULE_ORIGIN')
    from node import construct
    participant, expected = construct(Path(PRIVATE) / node / 'node.json')
    try:
        files = {name: core.digest((Path(PRIVATE) / node / 'live' / name).read_bytes()) for name in ('gateway.json', 'directory.json')}
        profile = json.loads(Path(RECEIVER + '/profile.json').read_bytes())
        snapshot = dict(schema=1, profile={name: value for name, value in profile.items() if name != 'private_key'},
                        directory=base64.b64encode(Path(RECEIVER + '/directory.json').read_bytes()).decode())
        core.require(snapshot == json.loads(Path(PRIVATE + '/fixtures.json').read_bytes())[node]['expected_snapshot'],
                     'ROOT_FIXTURE_READBACK')
        return dict(node=node, source_sha256=expected, inspect=participant.inspect(), files=files,
                    snapshot=snapshot)
    finally:
        os.close(participant.pinned_archive_descriptor)


def receiver():
    core.require(os.getuid() == 991 and os.environ.get('SSH_ORIGINAL_COMMAND') == 'restricted-sync', 'ROOT_RECEIVER_SCOPE')
    spec = json.loads(Path(RECEIVER + '/operation.json').read_bytes())
    core.require(time.time() < spec['expires_at'], 'ROOT_RECEIVER_EXPIRED')
    raw = sys.stdin.buffer.read(1048577)
    core.require(len(raw) <= 1048576, 'ROOT_REQUEST_LIMIT')
    command = ['/usr/bin/python3.14', PUBLIC + '/receiver.pyz', 'gateway', '--profile', RECEIVER + '/profile.json',
               '--directory', RECEIVER + '/directory.json']
    answer = subprocess.run(command, input=raw, capture_output=True, timeout=120,
                            env=dict(PATH='/usr/bin:/bin', LANG='C', PYTHONPATH=PUBLIC + '/python'))
    record = dict(operation=spec['operation'], node=spec['node'], at=time.time(), connection=os.environ['SSH_CONNECTION'],
                  argv=command, receiver_sha256=core.digest(Path(PUBLIC + '/receiver.pyz').read_bytes()),
                  request=json.loads(raw), returncode=answer.returncode,
                  response=json.loads(answer.stdout) if answer.stdout.strip().startswith(b'{') else None,
                  stderr=answer.stderr.decode(errors='replace'))
    with open(RECEIVER + '/requests.jsonl', 'a') as output:
        output.write(json.dumps(record) + '\n')
    sys.stdout.buffer.write(answer.stdout)
    sys.stderr.buffer.write(answer.stderr)
    raise SystemExit(answer.returncode)


def client_identity(consumer):
    identity = dict(event='ROOT_CLIENT_IDENTITY', consumer=consumer, pid=os.getpid(),
                    uid=os.getuid(), euid=os.geteuid(), gid=os.getgid(), egid=os.getegid(),
                    groups=os.getgroups())
    print(json.dumps(identity, sort_keys=True), file=sys.stderr, flush=True)
    core.require(all(identity[name] == 0 for name in ('uid', 'euid', 'gid', 'egid'))
                 and set(identity['groups']) <= {0}, 'ROOT_CLIENT_IDENTITY')
    return identity


def qualification_unit_state(run, unit, properties):
    names = sorted(set(properties) | {'User', 'Group', 'SupplementaryGroups', 'PrivateUsers',
        'MainPID', 'InvocationID', 'ControlGroup', 'BindPaths', 'BindReadOnlyPaths', 'Result', 'ExecMainCode',
        'ExecMainStatus', 'ActiveState', 'SubState'})
    return run(['systemctl', 'show', unit, '-p', ','.join(names)]).stdout.decode()


def client(consumer, mode):
    identity = client_identity(consumer)
    imports()
    from credential_renewal import Validator
    from production_transport import SshNode
    from scheduled_evaluate import read_gateway, inspect_gateway
    from control.friends.restricted import delegation
    from scripts.owner_week_service_sandbox import save
    spec = json.loads(Path('/opt/fc-test/root.json').read_bytes())
    fixtures = json.loads(Path(PRIVATE + '/fixtures.json').read_bytes())
    controller = json.loads(Path(BASE + '/controller-fleet.json').read_bytes())
    routes = dict(nl1=controller['ssh'], nl2=controller['secondary']['ssh'])
    result = dict(identity, mode=mode, operation=spec['operation'], environment=dict(os.environ), started_at=time.time(),
                  mount_namespace=os.readlink('/proc/self/ns/mnt'), mountinfo=Path('/proc/self/mountinfo').read_text(),
                  process_status=Path('/proc/self/status').read_text(), wrapper_sha256=core.digest(Path('/usr/bin/ssh').read_bytes()),
                  sockets={node: dict(inode=os.stat('/run/fc-mesh-owner-control-20261202/' + node + '.sock').st_ino,
                                       device=os.stat('/run/fc-mesh-owner-control-20261202/' + node + '.sock').st_dev) for node in GATEWAYS}, results={})
    filename, expected = CLIENTS[consumer]
    core.require(core.digest(Path(RUNTIME + '/' + filename).read_bytes()) == expected, 'ROOT_EXECUTED_CLIENT')
    result['client_sha256'] = expected
    for node in GATEWAYS:
        try:
            route = routes['nl2'] if mode == 'wrong-destination' and node == 'nl1' else routes[node]
            if consumer == 'renewal':
                value = SshNode('NL', '0' * 64 if mode == 'bad-source' else SOURCE_SHA, forced=route).call('inspect', spec['operation'])
            else:
                value = read_gateway(KEY, route['known_hosts'], route['target'])
                fixture = fixtures[node]
                participant = SimpleNamespace(validator=Validator(base64.b64decode(fixture['anchor']), delegation))
                inspect_gateway(participant, value, fixture['authority'], fixture['authority']['authority'], fixture['gateway'], int(time.time()))
            result['results'][node] = dict(status='PASS', value=value)
        except Exception as error:
            result['results'][node] = dict(status='FAIL', reason=str(error), error_type=type(error).__name__)
    result['finished_at'] = time.time()
    save(PRIVATE + '/' + consumer + '-' + mode + '.json', result)
    time.sleep(20)


def qualify(consumer):
    from scripts.owner_week_service_sandbox import guest_boundary, put, run, route_chain, save
    core.require(guest_boundary() == 'RU' and consumer in CLIENTS, 'ROOT_QUALIFICATION_SCOPE')
    spec = json.loads(Path('/opt/fc-test/root.json').read_bytes())
    generation = json.loads(Path('/opt/fc-test/new.json').read_bytes())
    properties = spec['consumers'][consumer]['properties']
    unit = 'fc-native-' + consumer + '-qualification.service'
    lines = ['[Service]', 'Restart=no']
    for name, value in properties.items():
        if name in ('EnvironmentFiles', 'SystemCallFilter'):
            core.require(value in (None, '', '~'), 'ROOT_UNSUPPORTED_PROPERTY')
        elif value is not None:
            lines.append(name + '=' + value)
    put('/run/systemd/system/' + unit + '.d/route.conf', base64.b64decode(spec['consumers'][consumer]['transition']['override_b64']), 0o644)
    expected_sockets = {node: dict(inode=os.stat(path).st_ino, device=os.stat(path).st_dev) for node, path in generation['paths']['sockets'].items()}
    result = dict(cases={}, expected_sockets=expected_sockets)
    key_bytes = Path(KEY).read_bytes()
    try:
        modes = ('positive', 'bad-source') if consumer == 'renewal' else ('positive', 'bad-binding', 'wrong-destination')
        for mode in modes:
            save('/opt/fc-test/' + consumer + '-' + mode + '.intent.json', dict(operation=spec['operation'],
                 outcome='UNKNOWN', replay='FORBIDDEN', action='START_QUALIFICATION_UNIT'))
            Path(KEY).write_bytes(key_bytes + b'\n' if mode == 'bad-binding' else key_bytes)
            put('/run/systemd/system/' + unit, '\n'.join(lines) + '\nExecStart=/usr/bin/python3.14 '
                '/opt/fc-source/scripts/owner_week_root_sandbox.py --client ' + consumer + ' ' + mode + '\n', 0o644)
            run(['systemctl', 'daemon-reload'])
            started = run(['systemctl', 'start', unit], check=False)
            output = Path(PRIVATE + '/' + consumer + '-' + mode + '.json')
            deadline = time.monotonic() + 30
            while not output.exists() and time.monotonic() < deadline:
                time.sleep(.1)
            unit_state = qualification_unit_state(run, unit, properties)
            if not output.exists() or started.returncode != 0:
                result['first_failure'] = dict(mode=mode, start_returncode=started.returncode, unit=unit_state,
                    journal=run(['journalctl', '-u', unit, '--no-pager', '-n', '30']).stdout.decode())
                result['unit_failure'] = result['first_failure']
                break
            case = json.loads(output.read_bytes())
            case['unit'] = unit_state
            actual = dict(line.split('=', 1) for line in case['unit'].splitlines() if '=' in line)
            core.require(actual['MainPID'] == str(case['pid']) and case['mount_namespace'] != os.readlink('/proc/self/ns/mnt')
                         and 'SSH_AUTH_SOCK' not in case['environment'], 'ROOT_LIVE_NAMESPACE')
            core.require(case['wrapper_sha256'] == spec['wrapper_sha256'] and case['sockets'] == expected_sockets, 'ROOT_NAMESPACE_BINDING')
            for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateTmp', 'PrivateDevices', 'ProtectSystem', 'ProtectHome',
                         'PrivateNetwork', 'PrivateUsers', 'NoNewPrivileges', 'MemoryMax', 'TasksMax',
                         'UMask', 'RestrictAddressFamilies', 'CapabilityBoundingSet'):
                core.require(actual[name] == properties[name], 'ROOT_EFFECTIVE_PROPERTY:' + name)
            case['parent_wrapper_sha256'] = core.digest(Path('/proc/' + str(case['pid']) + '/root/usr/bin/ssh').read_bytes())
            core.require(case['parent_wrapper_sha256'] == spec['wrapper_sha256'], 'ROOT_PARENT_NAMESPACE_BINDING')
            result['cases'][mode] = case
            run(['systemctl', 'stop', unit])
            save('/opt/fc-test/' + consumer + '-' + mode + '.result.json', dict(operation=spec['operation'],
                 outcome='STOPPED', replay='FORBIDDEN'))
        result['chains'] = {node: route_chain(generation, node, 'new') for node in GATEWAYS}
    finally:
        Path(KEY).write_bytes(key_bytes)
        stopped = run(['systemctl', 'stop', unit], check=False)
        core.require(stopped.returncode == 0, 'ROOT_STOP_UNKNOWN_NO_REPLAY')
    result['binding_restored'] = Path(KEY).read_bytes() == key_bytes
    return result


def evaluate(consumer, result, readbacks, records):
    cases = result['cases']
    core.require(result['binding_restored'], 'ROOT_BINDING_NOT_RESTORED')
    positive = cases.get('positive', {}).get('results', {})
    for node in GATEWAYS:
        core.require(positive.get(node, {}).get('status') == 'PASS', 'ROOT_NATIVE_CLIENT_FAILED:' + consumer + ':' + node)
        expected = readbacks[node]['inspect' if consumer == 'renewal' else 'snapshot']
        core.require(positive[node]['value'] == expected, 'ROOT_INDEPENDENT_READBACK_MISMATCH')
        action = 'CREDENTIAL_RENEWAL_RPC' if consumer == 'renewal' else 'READ_ONLY_SECURITY_SNAPSHOT'
        matches = [record for record in records[node] if record['request']['operation'] == action and
                   record['returncode'] == 0 and record['operation'] == cases['positive']['operation']]
        core.require(bool(matches) and all(record['receiver_sha256'] == RECEIVER_SHA for record in matches), 'ROOT_GATEWAY_RECORD')
        if consumer == 'renewal':
            core.require(any(record['response'] == dict(schema=1, role='NL', operation_id=cases['positive']['operation'],
                action='inspect', source_sha256=SOURCE_SHA, result='PASS', payload=expected) for record in matches), 'ROOT_RPC_ENVELOPE')
            core.require(cases['bad-source']['results'][node]['reason'] == 'RPC_RESPONSE_BINDING', 'ROOT_SOURCE_NEGATIVE')
            core.require(any(record['response'] and record['response'].get('result') == 'REJECTED' and
                record['response'].get('payload') == dict(cause='SOURCE_IDENTITY_MISMATCH') for record in records[node]), 'ROOT_RECEIVER_SOURCE_NEGATIVE')
        else:
            core.require('private_key' not in positive[node]['value']['profile'], 'ROOT_PRIVATE_RESPONSE')
            core.require(cases['bad-binding']['results'][node]['reason'] == 'GATEWAY_READ_UNAVAILABLE', 'ROOT_BINDING_NEGATIVE')
            core.require(not any(cases['bad-binding']['started_at'] <= record['at'] <= cases['bad-binding']['finished_at']
                                 for record in records[node]), 'ROOT_FALLBACK')
    if consumer == 'directory':
        core.require(cases['wrong-destination']['results']['nl1']['status'] == 'FAIL', 'ROOT_DESTINATION_NEGATIVE')
    return 'PASS'


if __name__ == '__main__':
    if sys.argv[1:] == ['--readback-isolated']:
        print(json.dumps(readback(isolated=True)))
    elif sys.argv[1:] == ['--materials']:
        materials()
    elif sys.argv[1:] == ['--receiver']:
        receiver()
    elif len(sys.argv) == 4 and sys.argv[1] == '--client':
        client(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit('ROOT_MODE_REQUIRED')
