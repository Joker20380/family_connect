"""Separate fresh-test image construction; no implicit physical launch permission."""

import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox

TEST = Path('/opt/fc-test')
PUBLIC = Path('/etc/fc-issuance-ssh')
INTERPRETER = '/opt/apps/family_connect/friends-access/venv/bin/python'
UNIT = 'fc-kernel-fixture.service'
DEFAULT_SSH_CONFIG = 'Include /etc/ssh/sshd_config.fc-test\n'


def native_ssh_prerequisite(role):
    issuance.fixture_boundary()
    sandbox.require(native_specification(TEST) is not None and
                    Path('/etc/fc-fixture-role').read_text() == role, 'ISSUANCE_NATIVE_SSH_ROLE')
    commands = []
    for arguments in (['/usr/sbin/sshd', '-t'],
                      ['/usr/sbin/sshd', '-t', '-f', '/etc/ssh/sshd_config.fc-test']):
        started = time.monotonic_ns()
        result = subprocess.run(arguments, capture_output=True, timeout=15)
        commands.append(dict(argv=arguments, returncode=result.returncode,
            stderr=result.stderr.decode(errors='replace'), elapsed_ns=time.monotonic_ns()-started))
        sandbox.require(result.returncode == 0, 'ISSUANCE_NATIVE_SSH_COMMAND:' + json.dumps(commands))
    private = Path('/opt/fc-test/host')
    metadata = private.lstat()
    sandbox.require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == metadata.st_gid == 0 and
                    stat.S_IMODE(metadata.st_mode) == 0o600, 'ISSUANCE_NATIVE_HOST_METADATA')
    public = checked(['/usr/bin/ssh-keygen', '-y', '-f', str(private)]).stdout.split()[:2]
    expected = Path('/etc/fc-native-host.pub').read_bytes().split()[:2]
    sandbox.require(public == expected and len(public) == 2, 'ISSUANCE_NATIVE_HOST_IDENTITY')
    sandbox.require(Path('/etc/ssh/sshd_config').read_text() == DEFAULT_SSH_CONFIG and
                    Path('/etc/ssh/sshd_config.fc-test').read_text() == ssh_config(role, native_mode=True),
                    'ISSUANCE_NATIVE_SSH_CONFIG')
    sandbox.require(Path('/run/sshd').is_dir(), 'ISSUANCE_NATIVE_SSH_RUNTIME')
    return dict(role=role, commands=commands, public_sha256=issuance.core.digest(b' '.join(public)),
                read_only=True, private_keys_printed=False)


def native_tail_prerequisites(role, *, live=False):
    result = native_ssh_prerequisite(role)
    executables = ['/usr/sbin/sshd', '/usr/bin/ssh', '/usr/bin/ssh-keygen', '/usr/bin/ssh-add', '/usr/bin/python3',
        '/usr/bin/python3.14', '/usr/bin/systemctl', '/usr/bin/systemd-run', '/usr/bin/systemd-analyze',
        '/usr/bin/ss', '/usr/lib/systemd/systemd-socket-proxyd']
    if role == 'RU':
        from scripts import owner_week_http_sandbox as http
        from scripts import owner_week_load_sandbox as load
        executables += [INTERPRETER, '/usr/bin/loginctl', str(http.ROOT / 'venv/bin/python')]
        for filename in (http.ARCHIVE, load.MONITOR, load.CONFIG):
            sandbox.require(Path(filename).is_file(), 'ISSUANCE_NATIVE_CONSUMER_INPUT:' + str(filename))
    for filename in executables:
        sandbox.require(Path(filename).is_file() and os.access(filename, os.X_OK),
                        'ISSUANCE_NATIVE_EXECUTABLE:' + filename)
    for filename in ('/etc/pam.d/sshd', '/etc/pam.d/common-session',
                     '/usr/lib/x86_64-linux-gnu/security/pam_systemd.so'):
        sandbox.require(Path(filename).is_file(), 'ISSUANCE_NATIVE_CONFIGURATION:' + filename)
    result['executables'] = {name: issuance.core.digest(Path(name).read_bytes()) for name in executables}
    if live and role == 'RU':
        from scripts import owner_week_adapter as adapter
        units = list(adapter.UNITS.values())
        units += [adapter.UNITS[name].replace('.service', '.timer') for name in ('renewal', 'directory')]
        result['units'] = {}
        for unit in units:
            raw = checked(['/usr/bin/systemctl', 'show', unit, '-p',
                'LoadState,FragmentPath,NeedDaemonReload']).stdout.decode()
            observed = dict(line.split('=', 1) for line in raw.splitlines())
            sandbox.require(observed['LoadState'] == 'loaded' and observed['NeedDaemonReload'] == 'no' and
                            Path(observed['FragmentPath']).is_file(), 'ISSUANCE_NATIVE_UNIT:' + unit)
            result['units'][unit] = dict(observed, definition_sha256=issuance.core.digest(
                checked(['/usr/bin/systemctl', 'cat', unit]).stdout))
    return result


def boot_unit():
    return '[Unit]\nAfter=local-fs.target\n[Service]\nExecStart=/usr/bin/python3.14 -B /opt/fc-source/scripts/owner_week_service_sandbox.py --guest\nRestart=no\nUMask=0077\n[Install]\nWantedBy=multi-user.target\n'


def checked(arguments, **kwargs):
    return subprocess.run(arguments, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=180, **kwargs)


def copy_tree(source, destination):
    checked(['cp', '-a', str(source) + '/.', str(destination)])


def private_key_locations(tree):
    result = set()
    pattern = re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |ENCRYPTED )?PRIVATE KEY-----(?:\n|\\n)[A-Za-z0-9+/=]{32}')
    for path in Path(tree).rglob('*'):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open('rb') as stream:
            previous = b''
            while chunk := stream.read(1024 * 1024):
                if pattern.search(previous + chunk):
                    result.add(str(path.relative_to(tree)))
                    break
                previous = chunk[-512:]
    return result


def native_specification(root):
    filename = Path(root) / 'native-executor.json'
    if not filename.exists():
        return None
    specification = issuance.read(filename)
    marker = issuance.read(Path(root) / 'issuance-mode.json')
    sandbox.require(specification['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and
                    specification['production_credentials'] == [] and
                    specification['fixture_operation'] == marker['operation'] and
                    marker['scope'] == 'FRESH_TEST_ONLY', 'ISSUANCE_NATIVE_SCOPE')
    return specification


def custody(tree, role):
    tree = Path(tree)
    sandbox.require(tree.stat().st_mode & 0o7777 == 0o755, 'ISSUANCE_ROOT_TRAVERSAL')
    scoped = tree / str(runtime.ROOT).lstrip('/')
    sandbox.require({path.name for path in scoped.iterdir() if path.name in issuance.ROLES} == {role},
                    'ISSUANCE_FOREIGN_ROLE')
    private = {path.name for path in (tree / 'opt/fc-test').iterdir()
               if path.is_file() and b'PRIVATE KEY' in path.read_bytes()}
    native_mode = native_specification(tree / 'opt/fc-test') is not None
    expected_ssh = {'host', 'old', 'new'} if role == 'RU' else {'host'}
    if native_mode and role == 'RU':
        expected_ssh |= {'native-admin', 'native-signing', 'load', 'http-client'}
    sandbox.require(private == expected_ssh,
                    'ISSUANCE_SSH_KEY_CUSTODY')
    sandbox.require(len(list(scoped.rglob('issuer.key'))) == (1 if role == 'RU' else 0),
                    'ISSUANCE_AUTHORITY_CUSTODY')
    sandbox.require(not (tree / 'opt/fc-test/root.json').exists(), 'ISSUANCE_LEGACY_ROOT_SETUP')
    sandbox.require((tree / 'opt/fc-test').stat().st_mode & 0o7777 == 0o700, 'ISSUANCE_TEST_PRIVATE')
    expected = {'opt/fc-test/host'}
    expected |= {'opt/fc-test/old', 'opt/fc-test/new', runtime.native.KEY.lstrip('/'),
                 'opt/fc-issuance/RU/live/issuer.key'} if role == 'RU' else {
                 'opt/fc-issuance/' + role + '/canonical/profile.json'}
    if native_mode and role == 'RU':
        from scripts import owner_week_load_sandbox as load
        from scripts import owner_week_http_sandbox as http
        expected |= {'opt/fc-test/native-admin', 'opt/fc-test/native-signing',
                     'opt/fc-test/load', 'opt/fc-test/http-client', load.KEY.lstrip('/'), str(http.KEY).lstrip('/')}
    sandbox.require(private_key_locations(tree) == expected, 'ISSUANCE_IMAGE_PRIVATE_KEY_SET')
    if role != 'RU':
        for relative, mode, owner in (('canonical/profile.json', 0o640, (0, 991)),
                                      ('private', 0o700, (0, 0)), ('state', 0o700, (0, 0))):
            info = (scoped / role / relative).stat()
            sandbox.require((info.st_mode & 0o7777, info.st_uid, info.st_gid) == (mode, *owner),
                            'ISSUANCE_ROLE_METADATA')
    return dict(role=role, foreign_private_keys=False, signer=role == 'RU', test_directory='0700',
                private_key_files=sorted(expected), native_disposable=native_mode)


def finalize(role, *, boot=False):
    issuance.fixture_boundary()
    runtime.verify_capsule('/opt/fc-source', issuance.read(TEST / 'source-manifest.json'))
    sandbox.require(Path('/etc/fc-fixture-role').read_text() == role, 'ISSUANCE_FINAL_ROLE')
    runtime.runtime_state().mkdir(mode=0o700, parents=True, exist_ok=True)
    ssh = native_ssh_prerequisite(role) if (TEST / 'native-executor.json').exists() else None
    if role == 'RU':
        configurations = runtime.install_config_paths()
        answer = checked([INTERPRETER, '-I', '-B', '-c',
            'import cryptography,control.friends.profile_store; import sys; assert sys.prefix != sys.base_prefix'])
        audit = issuance.read(TEST / 'source-audit.json')
        for argv in audit['exec_argv'].values():
            checked([*argv, '--help'])
        return dict(role=role, ssh=ssh, configurations=configurations, interpreter_imports=answer.returncode == 0,
                    boot_bindings='PENDING' if not boot else 'VERIFIED')
    rebound = issuance.rebind_profile_after_copy(runtime.ROOT, role)
    spec = issuance.read(TEST / 'issuance-mode.json')
    receiver = runtime.install_receiver(role, spec['operation'], spec['expires_at'])
    configurations = runtime.install_config_paths(role) if (TEST / 'native-executor.json').exists() else None
    if configurations is not None:
        checked([INTERPRETER, '-I', '-B', '-c',
            'import cryptography,control.friends.profile_store; import sys; assert sys.prefix != sys.base_prefix'])
    runtime.snapshot_module().Configuration.load().validate_helper()
    checked(['/usr/bin/sudo', '-V'])
    checked(['/usr/sbin/sshd', '-t', '-f', '/etc/ssh/sshd_config.fc-test'])
    return dict(role=role, ssh=ssh, rebound=rebound, receiver=receiver, verifier_configurations=configurations,
                boot_bindings='PENDING_DEVICE_INODE_REBIND' if not boot else 'VERIFIED')


def ssh_config(role, *, native_mode=False):
    authorized = '.ssh/authorized_keys' if native_mode else str(PUBLIC / 'authorized_keys')
    return ('Port 22\nListenAddress 0.0.0.0\nHostKey /opt/fc-test/host\n'
        'PidFile /run/fc-test-sshd.pid\nAuthorizedKeysFile ' + authorized + '\n'
        'PasswordAuthentication no\nKbdInteractiveAuthentication no\n'
        'PermitRootLogin ' + ('prohibit-password' if role == 'RU' or native_mode else 'no') + '\n'
        'UsePAM ' + ('yes' if native_mode else 'no') + '\nStrictModes yes\nAllowTcpForwarding ' + ('remote' if role == 'RU' else 'no') + '\n'
        'GatewayPorts no\nLogLevel VERBOSE\nAllowUsers ' + ('root family-restricted' if native_mode else
        'root' if role == 'RU' else 'family-restricted') + '\n')


def role_keys(tree, keys, role, specs):
    target = tree / 'opt/fc-test'
    issuance.write(target / 'host', (keys / ('host-' + role)).read_bytes())
    public = tree / str(PUBLIC).lstrip('/')
    public.mkdir(mode=0o755, parents=True, exist_ok=True)
    public.chmod(0o755)
    grants = []
    for generation in ('old', 'new'):
        spec = specs[generation]
        if role == 'RU':
            issuance.write(target / generation, (keys / generation).read_bytes())
            issuance.write(target / (generation + '.pub'), (keys / (generation + '.pub')).read_bytes())
            issuance.write(target / (generation + '.json'), spec)
            restrictions = ','.join('permitlisten="127.0.0.1:' + str(spec['ports'][node]) + '"'
                                    for node in issuance.core.NODES)
            forced = '/usr/bin/python3.14 -B /opt/fc-source/scripts/owner_week_service_sandbox.py --forced ' + generation
            grants.append('restrict,port-forwarding,' + restrictions + ',command="' + forced + '",' +
                'expiry-time="' + time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['forward_expires_at'])) + '" ' +
                (keys / (generation + '.pub')).read_text().strip())
    if role != 'RU':
        grants.append('restrict,command="/usr/bin/python3.14 -I -B '
            '/opt/fc-source/scripts/owner_week_issuance_runtime.py" ' + (keys / 'sync.pub').read_text().strip())
    issuance.write(public / 'authorized_keys', '\n'.join(grants) + '\n', 0o644)
    pins = '\n'.join(address + ' ' + ' '.join((keys / ('host-' + name + '.pub')).read_text().split()[:2])
        for name, address in (('RU', '127.0.0.1'), ('NL1', sandbox.GATEWAYS['nl1']), ('NL2', sandbox.GATEWAYS['nl2']))) + '\n'
    if role == 'RU':
        issuance.write(target / 'known_hosts', pins)
        for path in (runtime.native.HOSTS, runtime.native.HOSTS_SECONDARY):
            issuance.write(tree / path.lstrip('/'), pins)
        issuance.write(tree / runtime.native.KEY.lstrip('/'), (keys / 'sync').read_bytes())
    issuance.write(tree / 'etc/ssh/sshd_config.fc-test', ssh_config(role))


def native_role_keys(tree, root, keys, role):
    specification = native_specification(root)
    sandbox.require(specification is not None, 'ISSUANCE_NATIVE_SPEC_REQUIRED')
    target = tree / 'opt/fc-test'
    ports = {generation: issuance.read(root / (generation + '.json'))['ports'] for generation in ('old', 'new')}
    issuance.write(target / 'native-executor.json', dict(specification, route_ports=ports))
    issuance.write(tree / 'etc/fc-owner-kvm-test', 'NO_PRODUCTION_AUTHORITY\n', 0o644)
    issuance.write(tree / 'etc/fc-fixture-role', role, 0o644)
    authority = json.loads(base64.b64decode(issuance.read(runtime.ROOT / 'RU/live/issuer.json')['payload']))['authority']
    sandbox.require(authority.startswith('-----BEGIN CERTIFICATE-----'), 'ISSUANCE_NATIVE_PUBLIC_AUTHORITY')
    issuance.write(tree / 'etc/fc-native-authority.pem', authority, 0o644)
    issuance.write(tree / 'etc/fc-native-host.pub', (keys / ('host-' + role + '.pub')).read_bytes(), 0o644)
    if specification.get('tail_component') is True:
        from scripts import owner_week_tail_component as tail
        issuance.write(tree/'etc/fc-tail-component.json', dict(specification, component_scope=tail.SCOPE,
            source_capsule_sha256=issuance.core.digest(issuance.core.canonical(
                issuance.read(root/'source/issuance-sources.json')))), 0o644)
        issuance.write(tree/'etc/fc-tail-component.pub', (keys/'native-signing.pub').read_bytes(), 0o644)
    else:
        issuance.write(tree/'etc/fc-full-login.pub', (keys/'native-signing.pub').read_bytes(), 0o644)
        issuance.write(tree/'etc/fc-full-login.json', dict(schema='fc-full-disposable-login-v4',
            fixture_operation=specification['fixture_operation'], component_authority=False,
            source_capsule_sha256=issuance.core.digest(issuance.core.canonical(runtime.executor_source_manifest(
                issuance.read(root/'source/issuance-sources.json'))))), 0o644)
    admin = ('from="185.251.89.19,127.0.0.1",no-agent-forwarding,no-X11-forwarding,no-pty ' +
             (keys / 'native-admin.pub').read_text().strip())
    legacy = (tree / str(PUBLIC / 'authorized_keys').lstrip('/')).read_text() if role == 'RU' else ''
    directory = tree / 'root/.ssh'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    issuance.write(directory / 'authorized_keys', legacy + admin + '\n')
    restricted = tree / 'var/lib/family-connect-restricted/.ssh'
    restricted.mkdir(mode=0o700, parents=True, exist_ok=True)
    for path in (restricted.parent, restricted):
        path.chmod(0o700)
        os.chown(path, 991, 991)
    issuance.write(restricted / 'authorized_keys', '', 0o640)
    os.chown(restricted / 'authorized_keys', 0, 979)
    if role == 'RU':
        issuance.write(target / 'host-RU.pub', (keys / 'host-RU.pub').read_bytes())
        for name in ('native-admin', 'native-admin.pub', 'native-signing', 'native-signing.pub'):
            issuance.write(target / name, (keys / name).read_bytes())
        pins = (target / 'known_hosts').read_text() + '185.251.89.19 ' + ' '.join(
            (keys / 'host-RU.pub').read_text().split()[:2]) + '\n'
        issuance.write(target / 'native-known-hosts', pins)
    issuance.write(tree / 'etc/ssh/sshd_config.fc-test', ssh_config(role, native_mode=True))


def native_helpers(tree, root):
    source = root / 'native-helpers'
    route, unused_services, unused_verifier = issuance.core.legacy_components(source / 'tools')
    groups = {'tools': issuance.core.TOOL_HASHES, 'frozen': route.COMPONENT_HASHES,
              'login': {'fc_owner_autostart.py': issuance.core.LOGIN_SOURCE_SHA256}}
    manifest = {}
    for group, files in groups.items():
        for name, expected in files.items():
            raw = (source / group / name).read_bytes()
            sandbox.require(issuance.core.digest(raw) == expected, 'ISSUANCE_NATIVE_HELPER_HASH:' + name)
            destination = Path('/opt/fc-native') / group / name
            issuance.write(tree / str(destination).lstrip('/'), raw, 0o644)
            manifest[str(destination)] = expected
        if group in ('tools', 'frozen'):
            recorded = issuance.read(source / group / 'SHA256.json')
            sandbox.require(all(recorded.get(name) == digest for name, digest in files.items()),
                            'ISSUANCE_NATIVE_HELPER_MANIFEST')
            issuance.write(tree / ('opt/fc-native/' + group + '/SHA256.json'), recorded, 0o644)
    issuance.write(tree / 'opt/fc-test/native-helper-sources.json', manifest)
    for path in (tree / 'opt/fc-native', *[tree / ('opt/fc-native/' + group) for group in groups]):
        path.chmod(0o755)
    return manifest


def native_consumers(tree, root, keys, role):
    from scripts import owner_week_http_sandbox as http
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_issuance_execution as execution
    expiry = issuance.read(root / 'old.json')['expires_at']
    if role == 'RU':
        rendered = execution.native_consumer_units(issuance.read(root / 'load.json'), issuance.read(root / 'http.json'))
        issuance.write(root / 'native-initial-consumer-rendering.json', dict(scope='PREBOOT_RENDERING_ONLY',
            physical_acceptance=False, units={name: {kind: issuance.core.digest(text.encode()) for kind, text in value.items()}
                for name, value in rendered.items()}))
        native_helpers(tree, root)
        load.prepare_tree(tree, root)
        http.prepare_tree(tree, root)
        unit_directory = tree / 'run/fc-native-unit-preboot'
        for name, value in rendered.items():
            issuance.write(unit_directory / name, value['definition'], 0o644)
        verified = checked(['chroot', str(tree), '/usr/bin/systemd-analyze', 'verify',
                            *['/run/fc-native-unit-preboot/' + name for name in rendered]])
        issuance.write(root / 'native-consumer-unit-preboot.json', dict(returncode=verified.returncode,
            stderr=verified.stderr.decode(errors='replace'), definitions={name: issuance.core.digest(
                value['definition'].encode()) for name, value in rendered.items()}))
        shutil.rmtree(unit_directory)
        blueprint = issuance.read(root / 'native-rendering-blueprint.json')
        issuance.write(tree / 'opt/fc-native/initial-template.json', native_initial_template(blueprint), 0o644)
        public = {name: (tree / ('opt/fc-test/' + filename)).read_text().strip()
                  for name, filename in (('load', 'load.pub'), ('http', 'http-client.pub'))}
        public['root'] = (keys / 'sync.pub').read_text().strip()
        issuance.write(root / 'native-consumer-public-keys.json', public)
        issuance.write(tree / 'opt/fc-native/consumer-public-keys.json', public, 0o644)
        for filename in issuance.read(tree / 'opt/fc-test/source-manifest.json'):
            os.chown(tree / ('opt/fc-source/' + filename), 993, 993)
        return
    http.stage_dependencies(tree, root)
    native_helpers(tree, root)
    issuance.write(tree / 'opt/fc-native/initial-template.json',
        native_initial_template(issuance.read(root / 'native-rendering-blueprint.json')), 0o644)
    issuance.write(tree / 'opt/fc-native/consumer-public-keys.json',
        issuance.read(root / 'native-consumer-public-keys.json'), 0o644)
    issuance.write(tree / 'opt/fc-test/http.json', issuance.read(root / 'http.json'))
    load_specification = issuance.read(root / 'load.json')
    issuance.write(tree / 'opt/fc-test/load.json', load_specification)
    monitor = base64.b64decode(load_specification['monitor_b64'], validate=True)
    sandbox.require(issuance.core.digest(monitor) == load.MONITOR_SHA, 'ISSUANCE_NATIVE_MONITOR_PIN')
    issuance.write(tree / load.MONITOR.lstrip('/'), monitor, 0o644)
    public = issuance.read(root / 'native-consumer-public-keys.json')
    grants = native_initial_authorized_lines(public, expiry)
    authorized = tree / 'root/.ssh/authorized_keys'
    issuance.write(authorized, authorized.read_text() + '\n'.join(grants['/root/.ssh/authorized_keys']) + '\n')
    restricted = tree / 'var/lib/family-connect-restricted/.ssh/authorized_keys'
    issuance.write(restricted, '\n'.join(grants['/var/lib/family-connect-restricted/.ssh/authorized_keys']) + '\n', 0o640)
    os.chown(restricted, 0, 979)


def native_initial_authorized_lines(public_keys, expires_at):
    from scripts import owner_week_issuance_execution as execution
    specifications = execution.native_initial_grant_specs(public_keys)['NL1']
    sandbox.require(type(expires_at) is int and expires_at > 0, 'ISSUANCE_NATIVE_INITIAL_GRANT_WINDOW')
    expiry = time.strftime('%Y%m%d%H%M%SZ', time.gmtime(expires_at))
    result = {}
    for role, specification in zip(('root', 'load', 'http'), specifications):
        suffix = 'restrict,command="' + specification['command'] + '" ' + public_keys[role].strip()
        result.setdefault(specification['path'], []).extend((
            'from="185.251.89.19",' + suffix, 'expiry-time="' + expiry + '",' + suffix))
    return result


def native_initial_template(blueprint):
    sandbox.require(blueprint['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and
                    blueprint['accepted_generation'] is False and blueprint['production_credentials'] == [],
                    'ISSUANCE_NATIVE_INITIAL_TEMPLATE_SCOPE')
    generation = blueprint['generation']
    source = base64.b64decode(generation['runtime']['source_b64'], validate=True)
    sandbox.require(issuance.core.digest(source) == generation['runtime']['sha256'] and
                    generation['paths'] == issuance.core.paths_for(generation['operation'], generation['runtime']['sha256']),
                    'ISSUANCE_NATIVE_INITIAL_TEMPLATE_SOURCE')
    sandbox.require(generation['expires_at'] - generation['created_at'] == issuance.core.WEEK and
                    generation['forward_expires_at'] == generation['expires_at'] - 1,
                    'ISSUANCE_NATIVE_INITIAL_TEMPLATE_WINDOW')
    return dict(scope='DISPOSABLE_INITIAL_INSTALLATION_TEMPLATE_ONLY', accepted_generation=False,
        production_credentials=[], operation=generation['operation'], created_at=generation['created_at'],
        expires_at=generation['expires_at'], forward_expires_at=generation['forward_expires_at'],
        paths=generation['paths'], ports=generation['ports'], runtime=generation['runtime'],
        carrier_roots=generation['carriers']['roots'], load_view=generation['carriers']['load_view'],
        approved_helpers=issuance.core.helper_hashes(generation['carriers']),
        helper_bundle='/opt/fc-native/frozen', helper_source_sha256=blueprint['parent_plan']['source_sha256'])


def prepare_carriers(tree, root):
    from scripts.owner_week_load_sandbox import file_binding
    replacements = {runtime.native.KEY, runtime.native.HOSTS, runtime.native.HOSTS_SECONDARY,
        runtime.native.BASE + '/controller-fleet.json', runtime.native.BASE + '/node-fleet.json'}
    issuance.write(tree / 'run/family-connect-ssh-original', (tree / 'usr/bin/ssh').read_bytes(), 0o755)
    result = {}
    for generation in ('old', 'new'):
        spec = issuance.read(root / ('issuance-carrier-' + generation + '.json'))
        for path, entry in spec['files'].items():
            raw = base64.b64decode(entry['bytes_b64'], validate=True)
            sandbox.require(issuance.core.digest(raw) == entry['sha256'], 'ISSUANCE_CARRIER_SOURCE')
            issuance.write(tree / path.lstrip('/'), raw, entry['mode'])
        spec['config']['routes'] = [route for route in spec['config']['routes'] if route['argv'][-1] == 'restricted-sync']
        sandbox.require(len(spec['config']['routes']) == 2, 'ISSUANCE_CARRIER_ROUTES')
        def rebind(value):
            if isinstance(value, dict):
                if set(value) == {'path', 'sha256', 'uid', 'gid', 'mode'}:
                    actual = file_binding(value['path'], tree / value['path'].lstrip('/'))
                    sandbox.require(value['path'] in replacements or actual == value, 'ISSUANCE_CARRIER_BINDING')
                    return actual
                return {name: rebind(entry) for name, entry in value.items()}
            return [rebind(entry) for entry in value] if isinstance(value, list) else value
        config = rebind(spec['config'])
        carrier = tree / spec['carrier_root'].lstrip('/')
        previous = issuance.core.digest((carrier / 'route.json').read_bytes())
        wrapper = (carrier / 'ssh').read_text()
        sandbox.require(wrapper.count(previous) == 1, 'ISSUANCE_CARRIER_WRAPPER')
        issuance.write(carrier / 'route.json', config, 0o644)
        issuance.write(carrier / 'ssh', wrapper.replace(previous, issuance.core.digest(issuance.core.canonical(config))), 0o755)
        result[generation] = {str(path.relative_to(tree)): issuance.core.digest(path.read_bytes())
                              for path in carrier.iterdir()}
        if generation == ('old' if native_specification(root) else 'new'):
            for consumer, entry in spec['consumers'].items():
                name = 'family-connect-' + ('credential-renewal' if consumer == 'renewal' else 'restricted-directory-sync')
                override = base64.b64decode(entry['transition']['override_b64'], validate=True)
                sandbox.require(issuance.core.digest(override) == entry['transition']['sha256'], 'ISSUANCE_OVERRIDE_HASH')
                issuance.write(tree / ('etc/systemd/system/' + name + '.service.d/route.conf'), override, 0o644)
    return result


def receiver_preboot(tree, keys, role):
    runtime.native.imports()
    from production_transport import SshNode, snapshot_command
    pins = keys / ('loopback-' + role)
    issuance.write(pins, '127.0.0.1 ' + ' '.join((keys / ('host-' + role + '.pub')).read_text().split()[:2]) + '\n')
    route = dict(key=str(keys / 'sync'), known_hosts=str(pins), target='family-restricted@127.0.0.1')
    process = subprocess.Popen(['chroot', str(tree), '/usr/sbin/sshd', '-D', '-e', '-f', '/etc/ssh/sshd_config.fc-test'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(.2)
        sandbox.require(process.poll() is None, 'ISSUANCE_PREBOOT_SSHD')
        raw = issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'))
        snapshot = checked(snapshot_command(route), input=raw)
        inspected = SshNode('NL', runtime.native.SOURCE_SHA, forced=route).call('inspect', 'preboot-readonly-' + role.lower())
        journal = tree / str(runtime.JOURNAL).lstrip('/')
        sandbox.require(not list(journal.glob('*.intent.json')), 'ISSUANCE_PREBOOT_EFFECT_FORBIDDEN')
        records = {path.name: issuance.read(path) for path in journal.glob('*.json')}
        for path in journal.iterdir():
            path.unlink()
        return dict(scope='REAL_SSH_FINAL_TREE_READ_ONLY_NOT_PID1', snapshot_sha256=issuance.core.digest(snapshot.stdout),
            inspected_sha256=issuance.core.digest(issuance.core.canonical(inspected)), receiver_records=records)
    finally:
        process.terminate()
        process.wait(timeout=5)


def prepare_images(root, *, build_disks=True):
    root = Path(root)
    issuance.fixture_boundary()
    sandbox.require(not (root / 'root.json').exists(), 'ISSUANCE_LEGACY_ROOT_SETUP')
    marker = issuance.read(root / 'issuance-mode.json')
    sandbox.require(marker['scope'] == 'FRESH_TEST_ONLY', 'ISSUANCE_IMAGE_SCOPE')
    native = native_specification(root)
    manifest = issuance.read(root / 'source/issuance-sources.json')
    runtime.verify_capsule(root / 'source', manifest)
    base = root / 'clean-base'
    base.mkdir(mode=0o700)
    checked(['tar', '-xf', str(root / 'rootfs.tar'), '-C', str(base)])
    (base / '.dockerenv').unlink(missing_ok=True)
    (base / 'var/lib/dbus/machine-id').unlink(missing_ok=True)
    sandbox.require(not any((base / 'etc/ssh').glob('ssh_host_*_key')), 'ISSUANCE_BASE_PRIVATE_KEY')
    sandbox.require(not (base / 'opt/fc-test').exists(), 'ISSUANCE_BASE_TEST_KEYS')
    sandbox.require(not private_key_locations(base), 'ISSUANCE_BASE_PRIVATE_KEYS')
    sources = runtime.stage_capsule(base / 'opt/fc-source', root / 'source')
    runtime.verify_capsule(base / 'opt/fc-source', sources)
    for path in (base / 'opt', base / 'opt/fc-source'):
        path.chmod(0o755)
    keys = root / 'fresh-ssh'
    keys.mkdir(mode=0o700)
    key_names = ('host-RU', 'host-NL1', 'host-NL2', 'old', 'new', 'sync')
    if native:
        key_names += ('native-admin', 'native-signing')
    for name in key_names:
        checked(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'fresh-test-only', '-f', str(keys / name)])
    specs = {name: issuance.read(root / (name + '.json')) for name in ('old', 'new')}
    audit = issuance.read(root / 'source-audit.json')
    properties = issuance.read(root / 'properties.json')
    results = {}
    for role in issuance.ROLES:
        overlay = root / 'overlays' / role
        runtime.stage_guest_payload(runtime.ROOT, overlay, role, audit=audit, properties=properties,
                                    native_mode=native is not None)
        tree = root / ('tree-' + role)
        tree.mkdir(mode=0o700)
        checked(['cp', '-al', str(base) + '/.', str(tree)])
        for name in ('etc', 'var'):
            shutil.rmtree(tree / name)
            shutil.copytree(base / name, tree / name, symlinks=True)
        copy_tree(overlay, tree)
        tree.chmod(0o755)
        for name in ('opt', 'opt/fc-source', 'opt/fc-source/scripts', 'etc', 'etc/systemd', 'etc/systemd/system', 'var', 'var/lib'):
            (tree / name).chmod(0o755)
        issuance.write(tree / 'etc/fstab', '/dev/vda / ext4 defaults 0 1\n', 0o644)
        issuance.write(tree / 'etc/fc-owner-kvm-test', 'NO_PRODUCTION_AUTHORITY\n')
        issuance.write(tree / 'etc/fc-fixture-role', role)
        issuance.write(tree / 'etc/hostname', 'fc-owner-test-' + role.lower())
        issuance.write(tree / 'opt/fc-test/issuance-mode.json', marker)
        (tree / 'opt/fc-test').chmod(0o700)
        issuance.write(tree / 'opt/fc-test/source-manifest.json', manifest)
        issuance.write(tree / 'opt/fc-test/source-audit.json', audit)
        role_keys(tree, keys, role, specs)
        checked(['chroot', str(tree), 'groupadd', '-g', '991', 'family-restricted'])
        checked(['chroot', str(tree), 'useradd', '-u', '991', '-g', '991', '-M', '-d',
            '/var/lib/family-connect-restricted' if native else '/nonexistent', '-s', '/bin/sh', 'family-restricted'])
        checked(['chroot', str(tree), 'usermod', '-p', '*', 'family-restricted'])
        if native:
            checked(['chroot', str(tree), 'groupadd', '-g', '979', 'fc-native-authorized-keys'])
            checked(['chroot', str(tree), 'usermod', '-a', '-G', 'fc-native-authorized-keys', 'family-restricted'])
            native_role_keys(tree, root, keys, role)
        if role != 'RU':
            (tree / 'usr/bin/sudo').unlink(missing_ok=True)
            issuance.write(tree / 'usr/bin/sudo', Path(runtime.native.PUBLIC + '/sudo').read_bytes(), 0o4755)
            issuance.write(tree / 'etc/pam.d/sudo', Path(runtime.native.PUBLIC + '/sudo.pam').read_bytes(), 0o644)
            (tree / 'etc/sudoers.d').mkdir(mode=0o755, exist_ok=True)
            issuance.write(tree / 'etc/sudoers', 'Defaults !requiretty\nroot ALL=(ALL) ALL\n@includedir /etc/sudoers.d\n', 0o440)
        definition = boot_unit()
        issuance.write(tree / 'etc/systemd/system' / UNIT, definition, 0o644)
        wants = tree / 'etc/systemd/system/multi-user.target.wants'
        wants.mkdir(parents=True, exist_ok=True)
        (wants / UNIT).symlink_to('../' + UNIT)
        (tree / 'run/sshd').mkdir(parents=True, exist_ok=True)
        os.mknod(tree / 'dev/null', stat.S_IFCHR | 0o666, os.makedev(1, 3))
        (tree / 'dev/null').chmod(0o666)
        checked(['mount', '-t', 'proc', 'proc', str(tree / 'proc')])
        carriers = None
        try:
            if native:
                arguments = ['chroot', str(tree), '/usr/sbin/sshd', '-t']
                refused = subprocess.run(arguments, capture_output=True, timeout=15)
                sandbox.require(refused.returncode != 0 and b'no hostkeys available' in refused.stderr,
                                'ISSUANCE_DEFAULT_SSH_RED_REPRODUCTION')
                issuance.write(root / ('default-sshd-red-' + role + '.json'), dict(argv=arguments,
                    returncode=refused.returncode, stderr=refused.stderr.decode(),
                    binary_sha256=issuance.core.digest((tree / 'usr/sbin/sshd').read_bytes())))
                checked(['chroot', str(tree), '/usr/sbin/sshd', '-t', '-f', '/etc/ssh/sshd_config.fc-test'])
                issuance.write(tree / 'etc/ssh/sshd_config', DEFAULT_SSH_CONFIG, 0o644)
            preboot = checked(['chroot', str(tree), '/usr/bin/python3.14', '-B',
                '/opt/fc-source/scripts/owner_week_issuance_images.py', '--finalize', role])
            if role == 'RU':
                carriers = prepare_carriers(tree, root)
            if native:
                native_consumers(tree, root, keys, role)
                prerequisites = checked(['chroot', str(tree), '/usr/bin/python3.14', '-I', '-B', '-c',
                    'import sys,json; sys.path.insert(0,"/opt/fc-source"); '
                    'from scripts.owner_week_issuance_images import native_tail_prerequisites; '
                    'print(json.dumps(native_tail_prerequisites(' + repr(role) + ')))'])
                issuance.write(root / ('native-prerequisites-' + role + '.json'), json.loads(prerequisites.stdout))
            receiver = receiver_preboot(tree, keys, role) if role != 'RU' else None
        finally:
            checked(['umount', str(tree / 'proc')])
        results[role] = dict(custody=custody(tree, role), preboot=json.loads(preboot.stdout),
                            source_capsule=runtime.verify_capsule(tree / 'opt/fc-source', manifest), receiver=receiver)
        if carriers is not None:
            results[role]['carriers'] = carriers
        if build_disks:
            image = root / (role + '.img')
            with image.open('xb') as output:
                output.truncate(2 * 1024**3)
            checked(['mkfs.ext4', '-q', '-F', '-d', str(tree), str(image)])
            shutil.rmtree(tree)
            shutil.rmtree(overlay)
            results[role]['offline'] = offline_image(root, image, role, manifest)
        else:
            shutil.rmtree(tree)
            shutil.rmtree(overlay)
        issuance.write(root / ('image-' + role + '.json'), results[role])
    issuance.write(root / 'final-images.json', dict(roles=results, final_role_images='PASS' if build_disks else 'NOT_BUILT',
        boot_bindings='PENDING_REAL_BOOT', physical_attempts=0, physical_launch_allowed=False))
    return results


def offline_image(root, image, role, manifest):
    extracted = root / ('offline-' + role)
    extracted.mkdir(mode=0o700)
    checked(['debugfs', '-R', 'rdump / ' + str(extracted), str(image)])
    try:
        runtime.verify_capsule(extracted / 'opt/fc-source', manifest)
        result = custody(extracted, role)
        audit = issuance.read(root / 'source-audit.json')
        for name, expected in audit['source_files'].items():
            path = extracted / runtime.native.RUNTIME.lstrip('/') / name
            sandbox.require(issuance.core.digest(path.read_bytes()) == expected, 'ISSUANCE_IMAGE_RUNTIME_HASH')
        sandbox.require(issuance.core.digest((extracted / runtime.native.PUBLIC.lstrip('/') / 'api.pyz').read_bytes()) ==
                        runtime.mixed_runtime.api_sha(runtime.native.API_SHA, extracted), 'ISSUANCE_IMAGE_API_HASH')
        mixed = runtime.mixed_runtime.selected(extracted)
        if mixed is not None:
            runtime.mixed_runtime.files(extracted, role, mixed)
            if role == 'RU':
                candidate = runtime.mixed_runtime.PACKAGE.lstrip('/')
                baseline = runtime.mixed_runtime.BASE.lstrip('/')
                expected = runtime.mixed_runtime.configs(issuance.read(extracted/baseline/'node-fleet.json'),
                    issuance.read(extracted/baseline/'controller-fleet.json'), mixed)
                for name in ('node', 'controller'):
                    path = extracted/candidate/(name+'-fleet.json')
                    sandbox.require(issuance.read(path) == expected[name], 'MIXED_RUNTIME_IMAGE_CONFIG')
                import shlex
                for name, consumer in (('credential-renewal','renewal'), ('restricted-directory-sync','directory')):
                    raw = (extracted/('etc/systemd/system/family-connect-'+name+'.service')).read_text()
                    sandbox.require('ExecStart='+shlex.join(audit['exec_argv'][consumer])+'\n' in raw,
                        'MIXED_RUNTIME_IMAGE_EXECSTART')
        for entry in ('passwd', 'group'):
            sandbox.require(any(line.startswith('family-restricted:') and ':991:' in line
                for line in (extracted / 'etc' / entry).read_text().splitlines()), 'ISSUANCE_IMAGE_IDENTITY')
        paths = ['etc/fc-fixture-role', 'etc/systemd/system/' + UNIT, 'opt/fc-test/host',
                 'etc/ssh/sshd_config.fc-test', 'etc/fc-issuance-ssh/authorized_keys']
        if result['native_disposable']:
            paths += ['etc/ssh/sshd_config', 'etc/fc-native-authority.pem', 'etc/fc-native-host.pub',
                      'etc/pam.d/sshd', 'etc/pam.d/common-session']
            sandbox.require((extracted / 'etc/ssh/sshd_config').read_text() == DEFAULT_SSH_CONFIG and
                (extracted / 'etc/ssh/sshd_config.fc-test').read_text() == ssh_config(role, native_mode=True),
                'ISSUANCE_IMAGE_SSH_INCLUDES')
            public = checked(['ssh-keygen', '-y', '-f', str(extracted / 'opt/fc-test/host')]).stdout.split()[:2]
            sandbox.require(public == (root / ('fresh-ssh/host-' + role + '.pub')).read_bytes().split()[:2] ==
                (extracted / 'etc/fc-native-host.pub').read_bytes().split()[:2], 'ISSUANCE_IMAGE_HOST_IDENTITY')
            sandbox.require('pam_systemd.so' in (extracted / 'etc/pam.d/common-session').read_text() and
                (extracted / 'usr/lib/x86_64-linux-gnu/security/pam_systemd.so').is_file(),
                'ISSUANCE_NATIVE_PAM_SESSION_UNAVAILABLE')
        if role == 'RU':
            paths += [str(Path(INTERPRETER).parents[1] / 'pyvenv.cfg').lstrip('/'),
                str(Path(INTERPRETER).parents[1] / 'lib/python3.14/site-packages/fc-pinned.pth').lstrip('/'),
                *(runtime.native.BASE.lstrip('/') + '/' + name for name in
                  ('controller-fleet.json', 'node-fleet.json', 'gateway-routes.json'))]
            sandbox.require((extracted / 'var/lib/fc-issuance-runtime').is_dir(), 'ISSUANCE_RUNTIME_STATE')
            sandbox.require(issuance.core.digest((extracted / issuance.LAUNCHER.lstrip('/')).read_bytes()) ==
                            issuance.LAUNCHER_SHA, 'ISSUANCE_IMAGE_LAUNCHER_HASH')
            for consumer in ('credential-renewal', 'restricted-directory-sync'):
                unit = 'etc/systemd/system/family-connect-' + consumer + '.service'
                paths += [unit, unit + '.d/route.conf']
                raw = (extracted / unit).read_text()
                sandbox.require('ExecStart=' + INTERPRETER in raw and 'ReadWritePaths=/opt/fc-issuance ' in raw,
                                'ISSUANCE_IMAGE_EXECSTART')
        else:
            paths += [str(runtime.HELPER).lstrip('/'), str(runtime.SNAPSHOT).lstrip('/'),
                      str(runtime.CONTEXT).lstrip('/'), 'etc/sudoers.d/fc-issuance']
            sandbox.require(issuance.core.digest((extracted / str(runtime.PUBLISHER).lstrip('/')).read_bytes()) ==
                            runtime.PUBLISHER_SHA, 'ISSUANCE_IMAGE_PUBLISHER_HASH')
            snapshot = issuance.read(extracted / str(runtime.SNAPSHOT).lstrip('/'))
            sandbox.require(snapshot['renewal_helper_sha256'] == issuance.core.digest(
                (extracted / str(runtime.HELPER).lstrip('/')).read_bytes()) and
                snapshot['profile_locator_sha256'] == issuance.core.digest(
                (extracted / str(runtime.ROOT).lstrip('/') / role / 'locator.json').read_bytes()),
                'ISSUANCE_IMAGE_HELPER_BINDINGS')
        hashes = {name: issuance.core.digest((extracted / name).read_bytes()) for name in paths}
        metadata = {name: checked(['debugfs', '-R', 'stat /' + name, str(image)]).stdout.decode()
                    for name in paths}
        sandbox.require(all('Inode:' in value for value in metadata.values()), 'ISSUANCE_IMAGE_BINDING_ABSENT')
        result.update(method='read-only debugfs rdump/stat; no mount', hashes=hashes, metadata=metadata,
                      source_count=len(manifest), runtime_inode_binding='DEFERRED_UNTIL_BOOT')
        return result
    finally:
        shutil.rmtree(extracted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', choices=issuance.ROLES)
    parser.add_argument('--prepare')
    arguments = parser.parse_args()
    if arguments.finalize:
        print(json.dumps(finalize(arguments.finalize), sort_keys=True))
    elif arguments.prepare:
        prepare_images(arguments.prepare)
    else:
        parser.error('explicit preparation mode required; physical execution is not implicit')
