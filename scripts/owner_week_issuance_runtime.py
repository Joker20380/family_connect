"""Source-bound disposable issuance receiver and guest configuration preparation."""

import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_root_sandbox as native
from scripts import owner_week_mixed_runtime as mixed_runtime

ROOT = Path('/opt/fc-issuance')
HELPER = Path('/opt/apps/family_connect/friends-restricted/bin/credential-node-rpc')
CONTEXT = Path('/etc/fc-issuance-receiver.json')
JOURNAL = Path('/var/lib/fc-issuance-receiver')
PUBLISHER = Path('/opt/fc-issuance-public/mesh-core-publisher')
PUBLISHER_SHA = '968216f5ddc5442229d667e07ce1a9bbd038a9574e0edd8709f396980d0c39ff'
NATIVE_EXECUTION_TIMEOUT = 22000
SNAPSHOT = Path('/etc/fc-profile-snapshot.json')
SOURCE_FILES = ('scripts/owner_week_issuance_runtime.py', 'scripts/owner_week_issuance_sandbox.py',
                'scripts/owner_week_mixed_runtime.py',
                'scripts/owner_week_adapter.py', 'scripts/owner_week_production_backend.py',
                'scripts/owner_week_backend_primitives.py', 'scripts/owner_week_durable_ledger.py',
                'scripts/owner_week_production_contract.py', 'scripts/owner_week_transition_evidence.py',
                'scripts/owner_week_generation.py', 'scripts/owner_week_operator_approval.py',
                'scripts/owner_week_native_plan.py', 'scripts/owner_week_login_adapter.py',
                'scripts/owner_week_command_acceptance.py',
                'scripts/owner_week_consumer_batch_reader.py',
                'scripts/owner_week_issuance_images.py',
                'scripts/owner_week_issuance_observer.py',
                'scripts/owner_week_issuance_acceptance.py',
                'scripts/owner_week_issuance_validator.py',
                'scripts/owner_week_issuance_execution.py',
                'scripts/owner_week_tail_component.py',
                'scripts/owner_week_timer_coordination.py',
                'scripts/owner_week_full_timer_binding.py',
                'scripts/owner_week_full_login.py',
                'scripts/owner_week_full_login_protocol.py',
                'scripts/owner_week_disposable_parent.py',
                'scripts/owner_week_login_binding.py',
                'scripts/owner_week_login_contract.py',
                'scripts/owner_week_login_contract_adapter.py',
                'scripts/owner_week_login_lifecycle.py',
                'scripts/owner_week_login_invariance_review.py',
                'scripts/owner_week_login_systemd_probe.py',
                'scripts/owner_week_process_evidence.py',
                'scripts/owner_week_lifecycle.py',
                'scripts/owner_week_lifecycle_reader.py',
                'scripts/owner_week_issuance_launch.py',
                'scripts/owner_week_preservation_audit.py',
                'control/friends/profile_snapshot.py')


def snapshot_module():
    native.imports()
    source = Path(__file__).resolve().parents[1] / 'control/friends/profile_snapshot.py'
    issuance.core.require(issuance.core.digest(source.read_bytes()) == issuance.SNAPSHOT_SOURCE_SHA,
                          'ISSUANCE_CANONICAL_SNAPSHOT_PIN')
    specification = importlib.util.spec_from_file_location('control.friends.profile_snapshot', source)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    issuance.core.require(module.store.__file__ == native.PUBLIC + '/api.pyz/control/friends/profile_store.py',
                          'ISSUANCE_PROFILE_STORE_ORIGIN')
    import zipfile
    archive_path = Path(native.PUBLIC) / 'api.pyz'
    issuance.core.require(issuance.core.digest(archive_path.read_bytes()) == mixed_runtime.api_sha(native.API_SHA), 'ISSUANCE_API_PIN')
    with zipfile.ZipFile(archive_path) as archive:
        issuance.core.require(issuance.core.digest(archive.read('control/friends/profile_store.py')) ==
                              issuance.PROFILE_STORE_SHA, 'ISSUANCE_PROFILE_STORE_PIN')
    return module


def process_binding():
    status = Path('/proc/self/status').read_text().splitlines()
    values = {line.split(':', 1)[0]: line.split(':', 1)[1].strip() for line in status if ':' in line}
    identity = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    return dict(pid=os.getpid(), parent=os.getppid(), starttime=identity[19],
        uid=values['Uid'].split(), gid=values['Gid'].split(),
        namespace_inode=os.stat('/proc/self/ns/mnt').st_ino,
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        cgroup=Path('/proc/self/cgroup').read_text().strip(),
        executable=os.readlink('/proc/self/exe'),
        receiver_sha256=issuance.core.digest(Path(__file__).read_bytes()))


def dispatch(raw, context, *, run=subprocess.run):
    module = snapshot_module()
    source = str(Path(__file__).resolve().parents[1])
    command = ['/usr/bin/python3.14', '-I', '-B', '-c',
        'import sys;sys.path.insert(0,' + repr(source) + ');'
        'from scripts.owner_week_issuance_runtime import snapshot_module;'
        'raise SystemExit(snapshot_module().main([]))']
    def invoke(request):
        return run(command, input=request, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120,
                   env=dict(PATH='/usr/bin:/bin', LANG='C', SSH_ORIGINAL_COMMAND='restricted-sync'))
    value = json.loads(raw)
    from scripts.owner_week_service_sandbox import save
    process = process_binding()
    context = issuance.safe_record(**context)
    trace = str(time.time_ns())
    save(JOURNAL / ('process-' + trace + '.before.json'), dict(process=process, context=context,
         request_sha256=issuance.core.digest(raw), at=time.time(), monotonic_ns=time.monotonic_ns()))
    if value == module.SNAPSHOT_REQUEST:
        answer = invoke(raw)
        receipt = issuance.safe_record(**context, action='READ_ONLY_SECURITY_SNAPSHOT', at=time.time(),
            stage='ACK' if answer.returncode == 0 else 'UNKNOWN', outcome='PASS' if answer.returncode == 0 else 'REFUSED',
            returncode=answer.returncode, request_sha256=issuance.core.digest(raw),
            response_sha256=issuance.core.digest(answer.stdout))
        save(JOURNAL / ('snapshot-' + str(time.time_ns()) + '.json'), receipt)
        issuance.core.require(process_binding() == process, 'ISSUANCE_RECEIVER_PROCESS_CHANGED')
        save(JOURNAL / ('process-' + trace + '.after.json'), dict(process=process, context=context,
             response_sha256=issuance.core.digest(answer.stdout), at=time.time(), monotonic_ns=time.monotonic_ns()))
        return answer.returncode, answer.stdout
    journal = issuance.DispatchJournal(JOURNAL)
    response, receipt = issuance.receive_rpc(raw, invoke, context, journal)
    save(JOURNAL / ('readback-' + str(time.time_ns()) + '.json'), receipt)
    issuance.core.require(process_binding() == process, 'ISSUANCE_RECEIVER_PROCESS_CHANGED')
    save(JOURNAL / ('process-' + trace + '.after.json'), dict(process=process, context=context,
             response_sha256=issuance.core.digest(response), at=time.time(), monotonic_ns=time.monotonic_ns()))
    return 0, response


def receiver():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    stage = 'IDENTITY'
    try:
        issuance.core.require(os.getuid() == os.getgid() == 991 and
            os.environ.get('SSH_ORIGINAL_COMMAND') == 'restricted-sync' and len(sys.argv) == 1,
            'ISSUANCE_RECEIVER_SCOPE')
        stage = 'SOURCE'
        module = snapshot_module()
        stage = 'CONTEXT'
        raw_context = module.store.read_regular(CONTEXT, dict(uid=0, gid=991, mode=0o640), 8192)
        context = json.loads(raw_context)
        issuance.core.require(set(context) == {'role', 'sandbox_operation', 'generation', 'expires_at',
            'snapshot_configuration_sha256'} and time.time() < context['expires_at'] and
            context['snapshot_configuration_sha256'] == issuance.core.digest(SNAPSHOT.read_bytes()),
            'ISSUANCE_RECEIVER_BINDING')
        stage = 'CONFIGURATION'
        module.Configuration.load()
        stage = 'DISPATCH'
        code, response = dispatch(sys.stdin.buffer.read(1048577), dict(
            role=context['role'], sandbox_operation=context['sandbox_operation'], generation=context['generation'],
            connection=os.environ['SSH_CONNECTION']))
        sys.stdout.buffer.write(response)
        return code
    except Exception:
        sys.stderr.write('ISSUANCE_RECEIVER_REFUSED:' + stage + ':UNKNOWN_NO_REPLAY\n')
        return 2


def install_receiver(role, operation, expires_at):
    issuance.fixture_boundary()
    issuance.core.require(role in ('NL1', 'NL2') and expires_at > time.time(), 'ISSUANCE_RECEIVER_ROLE')
    module = snapshot_module()
    folder = ROOT / role
    helper = ('#!/bin/sh\nexport PYTHONPATH=' + native.PUBLIC + '/python\nexec /usr/bin/python3.14 ' +
              native.RUNTIME + '/node.py --config ' + str(folder / 'private/node.json') + '\n')
    HELPER.parent.mkdir(parents=True, mode=0o755, exist_ok=True)
    for parent in HELPER.parents:
        if parent == Path('/opt'):
            break
        parent.chmod(0o755)
    issuance.write(HELPER, helper, 0o755)
    locator = folder / 'locator.json'
    issuance.write(SNAPSHOT, dict(schema=1, profile_locator=str(locator),
        profile_locator_sha256=issuance.core.digest(locator.read_bytes()), renewal_helper=str(HELPER),
        renewal_helper_sha256=issuance.core.digest(HELPER.read_bytes()),
        renewal_helper_metadata=dict(uid=0, gid=0, mode=0o755)), 0o640)
    os.chown(SNAPSHOT, 0, 991)
    issuance.write(CONTEXT, dict(role=role, sandbox_operation=operation, generation='new', expires_at=expires_at,
        snapshot_configuration_sha256=issuance.core.digest(SNAPSHOT.read_bytes())), 0o640)
    os.chown(CONTEXT, 0, 991)
    JOURNAL.mkdir(mode=0o700, exist_ok=True)
    os.chown(JOURNAL, 991, 991)
    issuance.write('/etc/sudoers.d/fc-issuance',
        'family-restricted ALL=(root) NOPASSWD: ' + str(HELPER) + '\n', 0o440)
    loaded = module.Configuration.load()
    loaded.validate_helper()
    return dict(role=role, helper_sha256=loaded.helper_sha256,
                locator_sha256=issuance.core.digest(locator.read_bytes()), forced_command='restricted-sync',
                receiver_uid=991, receiver_gid=991, route_proof='NOT_ATTESTED')


def verifier_configuration_sources(role):
    issuance.core.require(role in issuance.ROLES, 'ISSUANCE_VERIFIER_ROLE')
    if role != 'RU':
        return {'node-fleet.json': ROOT / role / 'private/node.json'}
    return {'controller-fleet.json': ROOT / 'private/controller.json',
        'node-fleet.json': ROOT / 'RU/node.json', 'gateway-routes.json': ROOT / 'private/gateway-routes.json'}


def install_config_paths(role='RU'):
    issuance.fixture_boundary()
    base = Path(native.BASE)
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    configurations = verifier_configuration_sources(role)
    for name, source in configurations.items():
        value = issuance.read(source)
        if name == 'controller-fleet.json':
            value['node_config'] = str(base / 'node-fleet.json')
        issuance.write(base / name, value)
    interpreter = Path('/opt/apps/family_connect/friends-access/venv/bin/python')
    interpreter.parent.mkdir(parents=True, exist_ok=True)
    if not interpreter.exists():
        interpreter.symlink_to('/usr/bin/python3.14')
    issuance.write(interpreter.parents[1] / 'pyvenv.cfg',
        'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n', 0o644)
    site = interpreter.parents[1] / 'lib/python3.14/site-packages'
    site.mkdir(parents=True, exist_ok=True)
    issuance.write(site / 'fc-pinned.pth', native.PUBLIC + '/python\n' + native.PUBLIC +
                   '/api.pyz\n/usr/lib/python3/dist-packages\n', 0o644)
    if role == 'RU':
        issuance.core.require(issuance.core.digest(Path(issuance.LAUNCHER).read_bytes()) == issuance.LAUNCHER_SHA,
                              'ISSUANCE_SERIALIZED_PIN')
        mixed_runtime.install_configs()
    return {str(base / name): issuance.core.digest((base / name).read_bytes()) for name in configurations}


def native_runtime_binding(role):
    issuance.fixture_boundary()
    issuance.core.require(role in issuance.ROLES and Path('/etc/fc-fixture-role').read_text() == role,
                          'ISSUANCE_VERIFIER_ROLE')
    specification = issuance.read('/opt/fc-test/native-executor.json')
    issuance.core.require(specification['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and
        specification['production_credentials'] == [],
        'ISSUANCE_VERIFIER_SCOPE')
    capsule = issuance.read('/opt/fc-test/source-manifest.json')
    verify_capsule('/opt/fc-source', capsule)
    configurations = {}
    for name in verifier_configuration_sources(role):
        path = Path(native.BASE) / name
        value = issuance.core.binding(path)
        issuance.core.require((value['uid'], value['gid'], value['mode']) == (0, 0, 0o600),
                              'ISSUANCE_VERIFIER_CONFIGURATION_METADATA')
        configurations[name] = dict(path=str(path), **value)
    node = issuance.read(Path(native.BASE) / 'node-fleet.json')
    issuance.core.require(node['live'] == str(ROOT / role / 'live') and node['state'] == str(ROOT / role / 'state') and
                          node['source_sha256'] == native.SOURCE_SHA, 'ISSUANCE_VERIFIER_NODE_LAYOUT')
    for name, expected in node['source_files'].items():
        issuance.core.require(Path(name).name == name and
            issuance.core.digest((Path(native.RUNTIME) / name).read_bytes()) == expected,
            'ISSUANCE_VERIFIER_RUNTIME_SOURCE')
    issuance.core.require(issuance.core.digest(issuance.core.canonical(node['source_files'])) == native.SOURCE_SHA,
                          'ISSUANCE_VERIFIER_RUNTIME_MANIFEST')
    coordinator = None
    if role == 'RU':
        controller = issuance.read(Path(native.BASE) / 'controller-fleet.json')
        coordinator = controller['coordinator_state']
        issuance.core.require(coordinator == str(ROOT / 'coordinator') and
            controller['node_config'] == str(Path(native.BASE) / 'node-fleet.json'), 'ISSUANCE_VERIFIER_CONTROLLER_LAYOUT')
    result = dict(schema='fc-disposable-native-runtime-binding-v1', role=role, read_only=True,
        scope='DISPOSABLE_RUNTIME_CONFIGURATION_ONLY', production_authorization=False,
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        configurations=configurations, source_sha256=native.SOURCE_SHA, source_capsule_sha256=issuance.core.digest(
            issuance.core.canonical(capsule)), live=node['live'], state=node['state'], coordinator=coordinator,
        package=native.BASE, interpreter='/opt/apps/family_connect/friends-access/venv/bin/python',
        publisher_unit=None if role == 'RU' else 'fc-test-gateway.service')
    spec = mixed_runtime.selected()
    if spec is not None:
        issuance.core.require(issuance.read('/opt/fc-test/source-audit.json')['mixed_runtime'] == spec,
            'MIXED_RUNTIME_AUDIT_CHANGED')
        mixed_runtime.files(Path('/'), role, spec)
        for package in ([mixed_runtime.BASE, mixed_runtime.PACKAGE] if role == 'RU' else [mixed_runtime.BASE]):
            program = ('import importlib,json,sys;sys.path.insert(0,sys.argv[1]);'
                'print(json.dumps({name:importlib.import_module(name[:-3]).__file__ for name in json.loads(sys.argv[2])}))')
            child = subprocess.run([result['interpreter'], '-I', '-B', '-c', program, package+'/renewal',
                json.dumps(sorted(spec['baseline_files']))], capture_output=True, timeout=15)
            issuance.core.require(child.returncode == 0 and json.loads(child.stdout) ==
                {name:package+'/renewal/'+name for name in spec['baseline_files']}, 'MIXED_RUNTIME_IMPORT_ORIGINS')
        mixed_runtime.files(Path('/'), role, spec)
        candidate_configs = {}
        if role == 'RU':
            expected = mixed_runtime.configs(node, controller, spec)
            for name in ('node', 'controller'):
                path = Path(mixed_runtime.PACKAGE)/(name+'-fleet.json')
                issuance.core.require(issuance.read(path) == expected[name], 'MIXED_RUNTIME_CONFIG_CONTENT')
                candidate_configs[path.name] = dict(path=str(path), **issuance.core.binding(path))
        result = mixed_runtime.extend(result, spec, candidate_configs)
    return result


def renewal_units(audit, properties, *, native_mode=False):
    import shlex
    result = {}
    for consumer, prefix in (('renewal', 'family-connect-credential-renewal'),
                             ('directory', 'family-connect-restricted-directory-sync')):
        lines = ['[Unit]', 'Description=Isolated actual ' + consumer,
                 '[Service]', 'Type=oneshot', 'Restart=no', 'RemainAfterExit=no']
        for name, value in properties[consumer].items():
            if name in ('EnvironmentFiles', 'SystemCallFilter'):
                issuance.core.require(value in (None, '', '~'), 'ISSUANCE_UNSUPPORTED_PROPERTY')
            elif name == 'ReadWritePaths':
                lines.append('ReadWritePaths=' + str(ROOT) + ' ' + str(runtime_state()))
            elif value is not None:
                lines.append(name + '=' + value)
        lines.append('ExecStart=' + shlex.join(audit['exec_argv'][consumer]))
        result[prefix + '.service'] = '\n'.join(lines) + '\n'
        schedule = 'OnActiveSec=3s\n' if consumer == 'renewal' else 'OnActiveSec=1s\nOnUnitInactiveSec=30s\n'
        if native_mode and consumer == 'renewal':
            schedule += 'OnUnitInactiveSec=30s\n'
        result[prefix + '.timer'] = '[Unit]\nDescription=Test interval only; unchanged issuance TTL\n' + \
            '[Timer]\nUnit=' + prefix + '.service\n' + schedule + 'AccuracySec=100ms\nRandomizedDelaySec=0\nPersistent=false\n'
    for name in ('fc-test-api', 'fc-test-chat'):
        result[name + '.service'] = '[Service]\nType=simple\nExecStart=/usr/bin/sleep infinity\nRestart=no\n'
    result['fc-test-chat.timer'] = '[Timer]\nUnit=fc-test-chat.service\nOnActiveSec=1h\n'
    return result


def runtime_state():
    return Path('/var/lib/fc-issuance-runtime')


def stage_capsule(destination, source=None):
    from scripts import owner_week_service_sandbox as sandbox
    source = Path(source or Path(__file__).resolve().parents[1])
    destination = Path(destination)
    result = {}
    for name in tuple(dict.fromkeys((*sandbox.FILES, *SOURCE_FILES))):
        raw = (source / name).read_bytes()
        issuance.write(destination / name, raw, 0o644)
        result[name] = issuance.core.digest(raw)
    for path in destination.rglob('*'):
        if path.is_dir():
            path.chmod(0o755)
    destination.chmod(0o755)
    issuance.core.require(result['control/friends/profile_snapshot.py'] == issuance.SNAPSHOT_SOURCE_SHA,
                          'ISSUANCE_CAPSULE_SNAPSHOT')
    issuance.write(destination / 'issuance-sources.json', result, 0o644)
    return result


def verify_capsule(destination, expected):
    from scripts import owner_week_service_sandbox as sandbox
    destination = Path(destination)
    issuance.core.require(issuance.read(destination / 'issuance-sources.json') == expected,
                          'ISSUANCE_CAPSULE_MANIFEST')
    issuance.core.require(set(expected) == set((*sandbox.FILES, *SOURCE_FILES)), 'ISSUANCE_CAPSULE_COMPLETE')
    entries = list(destination.rglob('*'))
    issuance.core.require(not any(path.is_symlink() for path in entries) and
        {str(path.relative_to(destination)) for path in entries if path.is_file()} ==
        set(expected) | {'issuance-sources.json'}, 'ISSUANCE_CAPSULE_UNMANIFESTED')
    for name, digest in expected.items():
        path = destination / name
        issuance.core.require(not path.is_symlink() and issuance.core.digest(path.read_bytes()) == digest,
                              'ISSUANCE_CAPSULE_HASH')
    return expected


def executor_source_manifest(capsule):
    from scripts import owner_week_production_backend as backend
    location = Path(backend.__file__).absolute()
    binding = issuance.core.binding(location)
    if binding['uid'] == os.geteuid():
        return backend.source_manifest()
    issuance.core.require(os.geteuid() == 0 and binding['uid'] > 0, 'ISSUANCE_SOURCE_READER_IDENTITY')
    source = location.parents[1]
    verify_capsule(source, capsule)
    program = ('import json,sys;sys.path.insert(0,sys.argv[1]);'
        'from scripts import owner_week_production_backend as backend;'
        'print(json.dumps(backend.source_manifest(),sort_keys=True))')
    result = subprocess.run([sys.executable, '-I', '-B', '-c', program, str(source)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, cwd=source,
        user=binding['uid'], group=binding['gid'], extra_groups=(),
        env=dict(PATH='/usr/bin:/bin', LANG='C', PYTHONDONTWRITEBYTECODE='1'))
    issuance.core.require(result.returncode == 0 and len(result.stdout) <= 65536,
                          'ISSUANCE_SOURCE_READER_FAILED')
    manifest = json.loads(result.stdout)
    issuance.core.require(type(manifest) is dict and manifest and all(
        type(name) is str and capsule.get('scripts/' + name) == digest for name, digest in manifest.items()),
        'ISSUANCE_SOURCE_READER_MANIFEST')
    issuance.core.require(issuance.core.binding(location) == binding, 'ISSUANCE_SOURCE_READER_CHANGED')
    verify_capsule(source, capsule)
    return manifest


def stage_guest_payload(root, destination, role, *, audit=None, properties=None, native_mode=False):
    import shutil
    issuance.fixture_boundary()
    root, destination = Path(root), Path(destination)
    issuance.core.require(not destination.exists(), 'ISSUANCE_GUEST_TREE_CREATE_ONLY')
    destination.mkdir(mode=0o700, parents=True)
    scoped = destination / str(ROOT).lstrip('/')
    result = issuance.stage_role(root, scoped, role)
    for name in ('RU', 'NL1', 'NL2'):
        issuance.core.require((scoped / name).exists() == (name == role), 'ISSUANCE_GUEST_KEY_CUSTODY')
    profile_keys = list(scoped.glob('*/canonical/profile.json'))
    issuance.core.require(len(profile_keys) == (0 if role == 'RU' else 1), 'ISSUANCE_GUEST_LEAF_CUSTODY')
    result['source_capsule'] = stage_capsule(destination / 'opt/fc-source')
    if audit is not None:
        for name, expected in audit['source_files'].items():
            path = Path(native.RUNTIME) / name
            issuance.core.require(issuance.core.digest(path.read_bytes()) == expected, 'ISSUANCE_SOURCE_PIN')
            issuance.write(destination / str(path).lstrip('/'), path.read_bytes())
        public = destination / native.PUBLIC.lstrip('/')
        shutil.copytree(native.PUBLIC, public)
        for path in (public, *(entry for entry in public.rglob('*') if entry.is_dir())):
            path.chmod(0o755)
        if audit.get('mixed_runtime') is not None:
            mixed_runtime.stage_overlay(destination, role, audit['mixed_runtime'])
        if role == 'RU':
            issuance.write(destination / issuance.LAUNCHER.lstrip('/'), Path(issuance.LAUNCHER).read_bytes())
            for name in ('controller-fleet.json', 'node-fleet.json', 'gateway-routes.json'):
                path = Path(native.BASE) / name
                issuance.write(destination / str(path).lstrip('/'), path.read_bytes())
            for name, definition in renewal_units(audit, properties, native_mode=native_mode).items():
                issuance.write(destination / 'etc/systemd/system' / name, definition, 0o644)
        else:
            issuance.core.require(issuance.core.digest(PUBLISHER.read_bytes()) == PUBLISHER_SHA,
                                  'ISSUANCE_PUBLISHER_PIN')
            issuance.write(destination / str(PUBLISHER).lstrip('/'), PUBLISHER.read_bytes(), 0o755)
            (destination / str(PUBLISHER.parent).lstrip('/')).chmod(0o755)
            for name, definition in gateway_units(role).items():
                issuance.write(destination / 'etc/systemd/system' / name, definition, 0o644)
            locator = issuance.read(scoped / role / 'locator.json')
            for spelling, expected, metadata in locator['directory']['publisher_contract']:
                path = destination / spelling.lstrip('/')
                issuance.core.require(issuance.core.digest(path.read_bytes()) == expected and
                    path.stat().st_mode & 0o7777 == metadata['mode'], 'ISSUANCE_STAGED_PUBLISHER_CONTRACT')
    result.update(final_image=False, rebind_required_before_activation=role != 'RU')
    return result


def gateway_units(role):
    issuance.core.require(role in ('NL1', 'NL2'), 'ISSUANCE_NODE_ROLE')
    folder = ROOT / role
    hardening = 'User=family-restricted\nGroup=family-restricted\nNoNewPrivileges=yes\nProtectHome=yes\n' + \
        'ProtectSystem=strict\nReadWritePaths=' + str(folder / 'live') + '\nUMask=0077\nRestart=no\n'
    return {'fc-test-relay.service': '[Unit]\nDescription=Isolated local relay\n[Service]\n' + hardening +
        'Environment=FC_LOCAL_CORE=1\nExecStart=' + str(PUBLISHER) + ' -mode relay -listen 127.0.0.1:19090\n',
        'fc-test-gateway.service': '[Unit]\nRequires=fc-test-relay.service\nAfter=fc-test-relay.service\n' +
        '[Service]\n' + hardening + 'Environment=FC_LOCAL_CORE=1\nExecStart=' + str(PUBLISHER) +
        ' -mode gateway -listen 127.0.0.1:18444 -relay 127.0.0.1:19090 -family-config ' +
        str(folder / 'canonical/profile.json') + ' -directory-export ' + str(folder / 'live/directory.json') +
        ' -duration ' + str(NATIVE_EXECUTION_TIMEOUT + 600) + 's -echo 127.0.0.1:4242 -https 127.0.0.1:8443\n'}


def bind_publisher(role, binary):
    issuance.fixture_boundary()
    issuance.core.require(issuance.core.digest(Path(binary).read_bytes()) == PUBLISHER_SHA, 'ISSUANCE_PUBLISHER_PIN')
    PUBLISHER.parent.mkdir(mode=0o755, exist_ok=True)
    PUBLISHER.parent.chmod(0o755)
    issuance.write(PUBLISHER, Path(binary).read_bytes(), 0o755)
    contracts = [[str(PUBLISHER), PUBLISHER_SHA, dict(uid=0, gid=0, mode=0o755)]]
    for name, unit in gateway_units(role).items():
        target = Path('/etc/systemd/system') / name
        issuance.write(target, unit, 0o644)
        contracts.append([str(target), issuance.core.digest(target.read_bytes()), dict(uid=0, gid=0, mode=0o644)])
    path = ROOT / role / 'locator.json'
    locator = issuance.read(path)
    locator['directory']['publisher_contract'] = contracts
    issuance.write(path, locator, 0o640)
    node_path = ROOT / role / 'private/node.json'
    node = issuance.read(node_path)
    node['profile_locator_sha256'] = issuance.core.digest(path.read_bytes())
    issuance.write(node_path, node)
    return issuance.rebind_profile_after_copy(ROOT, role)


if __name__ == '__main__':
    raise SystemExit(receiver())
