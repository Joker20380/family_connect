"""Disposable native/PAM retirement builder; no hand-authored closure proofs."""
import argparse
import base64
from contextlib import ExitStack
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import stat
import subprocess
import sys
import time
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

import mesh_transfer_native as native
import mesh_transfer_paid_terminal as paid_terminal
from control.capture_gate import Gate, initialize
from control import capture_mailbox
from scripts import mesh_closure_proof as closure
from scripts import mesh_cohort_retirement as cohort
from scripts import mesh_http_retirement as http
from scripts import mesh_http_proof as http_proof
from scripts import mesh_receiver_entrypoint as entrypoint
from scripts import mesh_mailbox_entrypoint as mailbox_entrypoint
from scripts import mesh_receiver_retirement as receiver
from scripts import mesh_receiver_jobs as jobs
from scripts import mesh_sender_retirement as sender
from scripts import mesh_ssh_retirement as ssh
from scripts import mesh_successor_receiver as successor
from scripts import mesh_static_close as static
from scripts.package_capture_receivers import build as package_receiver
from scripts.package_mesh_mailbox import build as package_mailbox

ROOT = native.ROOT
PYTHON = Path('/usr/bin/python3.14')
HTTP_UNIT = 'fc-mesh-http-retirement-installed.service'
RENEWAL = Path('/var/lib/fc-profile-control/mesh2-fcb3116414571654')
SERIALIZER = Path('/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py')
SERIALIZER_SHA256 = '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
SERIALIZED_PROBE = SERIALIZER.with_name('fc-mesh-launch-serialized-probe.py')
SUCCESSOR_PREPLAN_SOURCE = '247939fd18323e8dbeadc098c18b309894c5dc3799e175e477eea395bdef6f35'
MAILBOX_NATIVE_SHA256 = '7e575dd6d3f030b1fc5e6398491088ad5e5a29a99331c14afa99f0d20f2d0023'
SSH_SESSION_EXECUTABLE = Path('/usr/lib/openssh/sshd-session')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    http.save(Path(path), value)
    return sha(path)


def read(path):
    return json.loads(http.read(path))


def pin(path):
    return dict(path=str(path), sha256=sha(path))


def inode(path):
    info = Path(path).stat()
    return [info.st_dev, info.st_ino]


def file_pin(path):
    return sender.runtime_file_read(Path(path))


def wait(test, seconds=12):
    deadline = time.monotonic()+seconds
    while True:
        value = test()
        if value:
            return value
        if time.monotonic() >= deadline:
            raise RuntimeError('FIXTURE_READINESS_TIMEOUT')
        time.sleep(.05)


def namespace(unit):
    process = receiver.process_read(int(native.process(unit)['MainPID']))
    return dict(process=process, **{kind: inode(Path('/proc', str(process['pid']), 'ns', kind))
                                   for kind in ('mnt', 'net')})


def view(binding):
    return closure.entered(binding, http.Budget(time.time()+60))


def guarded(root):
    native.guard()
    root = Path(root)
    assert ROOT == root or ROOT in root.parents or Path('/var/lib/fc-mesh-chain') in root.parents
    cohort.secure_directory(root if root.exists() else root.parent)
    assert PYTHON == Path(sys.executable).resolve(), 'ACTUAL_INSTALLED_PYTHON_REQUIRED'
    return root


def unit(name, value):
    native.unit(name, value)


def stage_http(root):
    archive = static.BASE/next(iter(static.SOURCES))
    assert sha(archive) == http.ARCHIVE_SHA256
    gate = ROOT/'http-gate'
    python = static.BASE/'friends-access/venv/bin/python'
    native.call(str(python), '-I', '-c',
        'import sys;sys.path.insert(0,sys.argv[1]);from control.capture_gate import initialize,MARKER;'
        'gate=initialize(sys.argv[2]);(gate.directory/"pending"/"historical-unknown").write_bytes(MARKER)',
        str(archive), str(gate))
    unit(HTTP_UNIT, f'[Service]\nType=simple\nExecStart={python} -I {archive} '
         f'--root {static.BASE}/friends-access --port 18219 --capture-gate {gate}\nRestart=no\n'
         'KillMode=mixed\nKillSignal=SIGTERM\nSendSIGKILL=no\nTimeoutStopSec=infinity\n')
    native.call('systemctl', 'daemon-reload')
    native.call('systemctl', 'start', HTTP_UNIT)
    wait(lambda: native.call('/usr/bin/ss', '-ltnH', 'sport = :18219').stdout)
    expected = http.prepare(root/'http', HTTP_UNIT, archive)
    return dict(root=str(root/'http'), plan_sha256=expected)


def serialized_release_readback(root):
    release = read(root/'release.json')
    assert read(root/'input-release-intent.json') == release, 'SERIALIZER_RELEASE_OWNER'
    assert read(root/'release-authorized.json') == dict(operation=release['operation'],
        manifest_sha256=release['manifest_sha256'], release_sha256=sha(root/'release.json'))
    plan_path = root/'cohort/plan.json'
    plan = read(plan_path)
    assert all(plan[key] == release[key] for key in ('operation', 'manifest_sha256', 'expires_at'))
    current = receiver.process_read(os.getpid())
    bindings = [item for item in plan['steps']['cohort']['processes'] if item['pid'] == current['pid']]
    assert len(bindings) == 1, 'SERIALIZER_PROBE_NOT_IN_FINITE_CENSUS'
    receiver.process_matches(current, bindings[0])
    observed = cohort.observe(plan_path.parent, sha(plan_path))
    assert observed['result'] == 'RETIRING' and 'pid:'+str(current['pid']) in observed['outstanding_workloads']
    return observed


def serialized_probe(root):
    root = guarded(Path(root))
    binding = read(root/'serialized-probe-plan.json')
    assert binding['serializer'] == pin(SERIALIZER) and sha(SERIALIZER) == SERIALIZER_SHA256
    assert binding['fixture'] == pin(__file__)
    spec = importlib.util.spec_from_file_location('installed_serialized_renewal', SERIALIZER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    before = module.state(module.TIMER)
    assert before['ActiveState'] == 'active', 'REAL_TIMER_RESTORE_PRECONDITION'

    def held_no_business_callback():
        save(root/'serialized-probe-ready.json', dict(process=receiver.process_read(os.getpid()),
            serializer_sha256=SERIALIZER_SHA256, before=before, business_effects='NONE_CALLBACK_ONLY'))
        while time.time() < binding['hold_until']:
            if (root/'input-release-intent.json').exists():
                observed = serialized_release_readback(root)
                save(root/'serialized-probe-release.json', dict(observation=observed,
                    result='REAL_PERMANENT_FENCE_OBSERVED_BEFORE_FINALLY', business_effects='NONE_CALLBACK_ONLY'))
                return 0
            time.sleep(.05)
        raise RuntimeError('SERIALIZER_CALLBACK_HOLD_EXPIRED')

    try:
        module.run_serialized(held_no_business_callback)
    except subprocess.CalledProcessError as error:
        assert error.cmd == ['systemctl', 'start', module.TIMER] and error.returncode != 0
        assert (root/'serialized-probe-release.json').exists(), 'FINALLY_FAILED_BEFORE_RELEASE'
        observed = serialized_release_readback(root)
        properties = sender.unit_read(module.TIMER, http.Budget(observed['expires_at']))
        assert properties['ActiveState'] == 'inactive' and properties['MainPID'] == '0'
        assert properties['Job'] == '' and properties['RefuseManualStart'] == 'yes'
        save(root/'serialized-probe-result.json', dict(result='REAL_SERIALIZER_FINALLY_RESTART_REFUSED',
            operation=observed['operation'], manifest_sha256=observed['manifest_sha256'],
            expires_at=observed['expires_at'], observed_at=time.time(), serializer_sha256=SERIALIZER_SHA256,
            returncode=error.returncode, command=error.cmd, timer=properties,
            business_effects='NONE_CALLBACK_ONLY', activation_permitted=False))
        return 73
    raise RuntimeError('SERIALIZER_FINALLY_UNEXPECTEDLY_RESTORED_TIMER')


def stage_extra(source, root):
    source = Path(source)
    assert source.is_dir() and not RENEWAL.exists() and not SERIALIZER.exists()
    RENEWAL.mkdir(mode=0o700, parents=True)
    (RENEWAL/'renewal').mkdir(mode=0o700)
    names = sorted(path.name for path in source.glob('*.py'))
    assert 'node.py' in names and 'run_serialized_renewal.py' in names
    assert sha(source/'run_serialized_renewal.py') == SERIALIZER_SHA256, 'INSTALLED_SERIALIZER_SOURCE_PIN'
    records = {}
    for name in names:
        target = SERIALIZER if name == 'run_serialized_renewal.py' else RENEWAL/'renewal'/name
        native.write(target, http.read(source/name))
        if name != 'run_serialized_renewal.py':
            records[name] = sha(target)
    state = RENEWAL/'fixture-settled-state'
    state.mkdir(mode=0o700)
    native.write(state/'operation.lock', b'')
    save(state/'completed.json', {})
    (state/'archive').mkdir(mode=0o700)
    save(RENEWAL/'node-fleet.json', dict(schema=1, role='RU', state=str(state),
        source_files=records, source_sha256=http.digest(cohort.canonical(records)),
        fixture='EMPTY_SETTLED_HISTORY_NO_PRODUCTION_CREDENTIALS'))
    save(RENEWAL/'controller-fleet.json', dict(schema=1, node_config=str(RENEWAL/'node-fleet.json'),
        fixture='NO_EXTERNAL_ROUTES'))
    save(RENEWAL/'gateway-routes.json', dict(schema=1, routes=[], fixture='NO_EXTERNAL_ROUTES'))
    native.write(SERIALIZED_PROBE, 'import runpy\n'
        f'module = runpy.run_path({str(Path(__file__).resolve())!r}, run_name="fc_mesh_fixture_import")\n'
        f'raise SystemExit(module["serialized_probe"]({str(root)!r}))\n')
    save(root/'serialized-probe-plan.json', dict(serializer=pin(SERIALIZER), fixture=pin(__file__),
        hold_until=time.time()+1200, scope='REAL_SERIALIZER_FINALLY_NO_RENEWAL_BUSINESS_CALLBACK'))
    for name in sorted(cohort.UNIT_NAMES):
        if name.endswith('.service'):
            if name == 'family-connect-credential-renewal.service':
                arguments = f'{SERIALIZED_PROBE}'
            else:
                arguments = f'{SERIALIZER} --runtime {RENEWAL}/renewal --config {RENEWAL}/controller-fleet.json'
            value = f'[Service]\nType=exec\nExecStart={PYTHON} -B {arguments}\nRestart=no\n'
            value += 'ProtectControlGroups=yes\nNoNewPrivileges=yes\nSendSIGKILL=no\n'
        else:
            value = '[Timer]\nOnActiveSec=300\nUnit='+name.removesuffix('.timer')+'.service\n'
        native.write(Path('/etc/systemd/system')/name, value, 0o644)
    native.call('systemctl', 'daemon-reload')
    native.call('systemctl', 'start', 'family-connect-restricted-directory-sync.timer')
    native.call('systemctl', 'start', '--no-block', 'family-connect-credential-renewal.service')
    wait(lambda: (root/'serialized-probe-ready.json').exists())
    probe = read(root/'serialized-probe-ready.json')
    receiver.process_matches(receiver.process_read(probe['process']['pid']), probe['process'])
    return dict(state=str(state), files=[str(SERIALIZER), str(SERIALIZED_PROBE), *[str(RENEWAL/name) for name in
        ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json')]],
        runtime=[str(RENEWAL/'renewal'/name) for name in records]+[str(PYTHON), str(Path(__file__).resolve())],
        serialized_probe=pin(root/'serialized-probe-ready.json'))


def stage_views():
    observations = {}
    for role in native.NODES:
        node = ROOT/role
        units = native.names(role)
        observer = 'fc-mesh-transfer-observer-'+role.lower()+'.service'
        unit(observer, f'[Unit]\nJoinsNamespaceOf={units["network"]}\n[Service]\nType=exec\n'
             f'ExecStart=/usr/bin/sleep infinity\nPrivateNetwork=yes\n'
             f'BindPaths={node}/awg:{native.CANONICAL} {node}/tcp:{static.BASE}/friends-tcp '
             f'{node}/uapi:/run/amneziawg\nBindReadOnlyPaths={node}/systemctl-real:/usr/bin/systemctl\n'
             'Restart=no\nProtectControlGroups=yes\nNoNewPrivileges=yes\n')
        wrapper = node/'systemctl'
        raw = wrapper.read_text()
        assert "mapping={" in raw and 'family-connect-mailbox.service' not in raw
        wrapper.write_text(raw.replace('mapping={', "mapping={'family-connect-mailbox': 'family-connect-mailbox.service', 'family-connect-mailbox.service': 'family-connect-mailbox.service', ", 1))
        native.call('systemctl', 'daemon-reload')
        native.call('systemctl', 'start', observer, units['watch'])
        observations[role] = namespace(observer)
    return observations


def ssh_argv(role):
    mailbox = role == 'chat'
    node = 'NL1' if mailbox else role
    key = ROOT/('chat-client' if mailbox else 'client')
    address = read(ROOT/'substrate.json')['nodes'][node]['address']
    return ['/usr/bin/ssh', '-F', '/dev/null', '-i', str(key), '-o', 'IdentitiesOnly=yes', '-o',
        'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=3', '-o',
        'UserKnownHostsFile='+str(ROOT/'known_hosts'), 'root@'+address, 'chat-sync' if mailbox else 'register']


def held_readback(clients, descriptors):
    result = {}
    for role, process in clients.items():
        value = dict(pid=process.pid, returncode=process.poll())
        try:
            value['process'] = receiver.process_read(process.pid)
            value['stdin'] = os.readlink('/proc/'+str(process.pid)+'/fd/0')
        except (FileNotFoundError, ProcessLookupError, PermissionError) as error:
            value['process_readback'] = type(error).__name__
        descriptor = descriptors['ssh-'+role]
        info = os.fstat(descriptor)
        value['holder_stdin'] = dict(device=info.st_dev, inode=info.st_ino, mode=info.st_mode,
                                    flags=fcntl.fcntl(descriptor, fcntl.F_GETFL))
        result[role] = value
    return result


def hold(root):
    guarded(root)
    with ExitStack() as stack:
        descriptors = {}
        for name in ['legacy-'+role for role in native.NODES]+['ssh-'+role for role in (*native.NODES, 'chat')]:
            descriptor = os.open(root/(name+'.fifo'), os.O_RDWR | os.O_CLOEXEC)
            stack.callback(os.close, descriptor)
            descriptors[name] = descriptor
        clients = {}
        for role in (*native.NODES, 'chat'):
            output = stack.enter_context((root/('ssh-'+role+'.out')).open('xb'))
            error = stack.enter_context((root/('ssh-'+role+'.err')).open('xb'))
            input_descriptor = os.open(root/('ssh-'+role+'.fifo'), os.O_RDONLY | os.O_CLOEXEC)
            stack.callback(os.close, input_descriptor)
            clients[role] = subprocess.Popen(ssh_argv(role), stdin=input_descriptor,
                                             stdout=output, stderr=error, close_fds=True)
        save(root/'holder-ready.json', dict(pid=os.getpid(), clients={role: process.pid for role, process in clients.items()},
            processes=held_readback(clients, descriptors)))
        deadline = time.monotonic()+1200
        while time.monotonic() < deadline:
            if any(process.poll() is not None for process in clients.values()):
                save(root/'holder-refused.json', dict(result='HELD_NATIVE_SSH_EXITED', observed_at=time.time(),
                    children=held_readback(clients, descriptors), released=(root/'input-release-intent.json').exists()))
                raise RuntimeError('HELD_NATIVE_SSH_EXITED')
            if (root/'release.json').exists():
                release = read(root/'release.json')
                assert time.time() < release['expires_at'], 'FIXTURE_RELEASE_EXPIRED'
                if all(Path(path).exists() for path in release['prepared']) and (root/'release-authorized.json').exists():
                    authorization = read(root/'release-authorized.json')
                    assert authorization == dict(operation=release['operation'], manifest_sha256=release['manifest_sha256'],
                        release_sha256=sha(root/'release.json')), 'FIXTURE_RELEASE_AUTHORIZATION'
                    for path in release['prepared']:
                        receipt = read(path)
                        assert receipt.get('operation', release['operation']) == release['operation']
                    save(root/'input-release-intent.json', release)
                    inputs = read(root/'late-inputs.json')
                    assert sha(root/'late-inputs.json') == release['inputs_sha256']
                    for role in (*native.NODES, 'chat'):
                        payload = cohort.canonical(inputs['requests'][role])
                        assert len(payload) < 4096
                        assert os.write(descriptors['ssh-'+role], payload) == len(payload)
                        if role != 'chat':
                            assert os.write(descriptors['legacy-'+role], payload) == len(payload)
                    break
            time.sleep(.05)
        else:
            raise RuntimeError('FIXTURE_HELD_INPUT_DEADLINE')
    for process in clients.values():
        process.wait(timeout=20)
    codes = {role: process.returncode for role, process in clients.items()}
    save(root/'input-release-result.json', dict(result='OWNED_STDIN_EOF', returncodes=codes,
        activation_permitted=False, business_effects='REQUIRES_INDEPENDENT_READBACK'))
    assert all(value == 0 for value in codes.values()), 'RELEASED_NATIVE_REQUEST_FAILED'


def stage_held(root):
    for name in ['legacy-'+role for role in native.NODES]+['ssh-'+role for role in (*native.NODES, 'chat')]:
        os.mkfifo(root/(name+'.fifo'), 0o600)
    holder = 'fc-mesh-transfer-input-holder.service'
    unit(holder, f'[Service]\nType=exec\nExecStart={PYTHON} -B {Path(__file__).resolve()} hold --root {root}\n'
         'Restart=no\nNoNewPrivileges=yes\nProtectControlGroups=yes\n')
    native.call('systemctl', 'daemon-reload')
    native.call('systemctl', 'start', holder)
    wait(lambda: (root/'holder-ready.json').exists())
    legacy = {}
    for role in native.NODES:
        node = ROOT/role
        name = 'fc-mesh-legacy-'+role.lower()+'.service'
        unit(name, f'[Unit]\nJoinsNamespaceOf={native.names(role)["network"]}\n[Service]\nType=exec\n'
            f'ExecStart={PYTHON} {native.CANONICAL}/awg-gateway.py register\n'
            f'StandardInput=file:{root}/legacy-{role}.fifo\nPrivateNetwork=yes\n'
            f'BindPaths={node}/awg:{native.CANONICAL} {node}/tcp:{static.BASE}/friends-tcp '
            f'{node}/uapi:/run/amneziawg\nBindReadOnlyPaths={node}/systemctl:/usr/bin/systemctl\n'
            'Restart=no\nProtectControlGroups=yes\nNoNewPrivileges=yes\nSendSIGKILL=no\nKillMode=control-group\n')
        native.call('systemctl', 'daemon-reload')
        native.call('systemctl', 'start', name)
        legacy[role] = name
    return legacy


def sessions_read():
    found = {}
    for entry in json.loads(native.call('loginctl', 'list-sessions', '--json=short').stdout):
        identifier = str(entry['session'])
        observed = native.call('loginctl', 'show-session', identifier, '--all', check=False)
        if observed.returncode:
            raise RuntimeError('PAM_SESSION_DISAPPEARED_DURING_CENSUS:'+identifier)
        raw = observed.stdout.decode()
        properties = dict(line.split('=', 1) for line in raw.splitlines())
        if properties.get('Service') != 'sshd' or properties.get('Remote') != 'yes':
            continue
        group = Path('/sys/fs/cgroup/user.slice/user-0.slice')/properties['Scope']
        for value in (group/'cgroup.procs').read_text().split():
            path = Path('/proc', value)
            try:
                words = path.joinpath('cmdline').read_bytes().split(b'\0')[:-1]
                if len(words) != 3 or not (words[2] == b'register' or words[1] == b'-B'):
                    continue
                if words[2] == b'register' and words[1] == str(native.CANONICAL/'awg-gateway.py').encode():
                    visible = inode(path/'root'/str(native.CANONICAL/'awg-gateway.py').lstrip('/'))
                    matches = [role for role in native.NODES if inode(ROOT/role/'awg/awg-gateway.py') == visible]
                    assert len(matches) == 1
                    role = matches[0]
                elif words[1:] == [b'-B', str(capture_mailbox.ROOT/'accept_membership.py').encode()]:
                    role = 'chat'
                else:
                    continue
                found.setdefault(role, []).append(dict(session=identifier, receiver=receiver.process_read(int(value))))
            except FileNotFoundError:
                continue
    return found if set(found) == {*native.NODES, 'chat'} else None


def stage_entry(root, role, binding, operation):
    assert isinstance(operation, str) and re.fullmatch('[a-z0-9-]{8,100}', operation), 'ENTRY_OPERATION_REQUIRED'
    directory = root/('entry-'+role)
    directory.mkdir(mode=0o700)
    gate = initialize(directory/'gate')
    mailbox = role == 'chat'
    target = capture_mailbox.ROOT/'accept_membership.py' if mailbox else native.CANONICAL/'awg-gateway.py'
    retained = target.with_name('fc-mesh-retained-'+target.name)
    with view(binding):
        native.write(retained, http.read(target))
        launcher = directory/'launcher.pyz'
        (package_mailbox if mailbox else package_receiver)(launcher)
        launcher.chmod(0o600)
        if mailbox:
            configuration = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=str(gate.directory),
                native=pin(retained), python=pin(PYTHON), imports=[dict(path=str(capture_mailbox.ROOT/'app'/name),
                sha256=checksum) for name, checksum in capture_mailbox.IMPORTS])
        else:
            configuration = dict(schema=1, kind='awg-register', capture_gate=str(gate.directory),
                entry_path=str(retained), entry_sha256=sha(retained), libraries=[pin(target.parent/'paid-transport.pyz')])
        save(directory/'binding.json', configuration)
        save(directory/'policy.json', dict(schema=1, generation='fixture-legacy', capture_gate=str(gate.directory)))
        plan = dict(schema='fc-mesh-mailbox-entrypoint-v1' if mailbox else 1, operation=operation,
            participant='NL1' if mailbox else role, entrypoint=str(target), native=pin(retained),
            launcher=pin(launcher), binding=pin(directory/'binding.json'), policy=pin(directory/'policy.json'),
            python=pin(PYTHON))
        if not mailbox:
            plan['paid'] = pin(target.parent/'paid-transport.pyz')
        expected = save(directory/'plan.json', plan)
        (mailbox_entrypoint if mailbox else entrypoint).install(directory/'plan.json', expected)
    return dict(path=str(directory/'plan.json'), sha256=expected)


def prepare(root, runtime_source=None, *, operation):
    assert isinstance(operation, str) and re.fullmatch('[a-z0-9-]{8,100}', operation), 'PREPARE_OPERATION_REQUIRED'
    root = guarded(root)
    assert not root.exists(), 'FIXTURE_PREPARE_IS_CREATE_ONLY_RETAIN_PARTIAL_STATE'
    root.mkdir(mode=0o700)
    observations = stage_views()
    save(root/'ssh-clock-anchor.json', ssh.clock_sample(http.Budget(time.time()+15)))
    legacy = stage_held(root)
    sessions = wait(sessions_read)
    result = dict(schema='fc-mesh-native-retirement-staged-v1', operation=operation, root=str(root), source_sha256=sha(__file__),
        namespaces=observations, legacy=legacy, sessions=sessions,
        clock_anchor=pin(root/'ssh-clock-anchor.json'),
        http=stage_http(root), extra=stage_extra(runtime_source or ROOT/'RU-runtime', root),
        result='NATIVE_PAM_STAGED_NOT_CLOSED', activation_permitted=False)
    save(root/'readiness.json', result)
    return result


def flock_owner(path, process):
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_uid == 0 and before.st_nlink == 1 and not before.st_mode & 0o077, 'CHAT_LOCK_METADATA'
    expected = (os.major(before.st_dev), os.minor(before.st_dev), before.st_ino)
    owners = []
    for line in Path('/proc/locks').read_text().splitlines():
        fields = line.split()
        if len(fields) != 8 or fields[1:4] != ['FLOCK', 'ADVISORY', 'WRITE']:
            continue
        major, minor, number = fields[5].split(':')
        if (int(major, 16), int(minor, 16), int(number)) == expected:
            owners.append(int(fields[4]))
    assert owners == [process['pid']], 'CHAT_MANUAL_FLOCK_OWNER'
    descriptors = []
    directory = Path('/proc', str(process['pid']))
    for descriptor in (directory/'fd').iterdir():
        observed = descriptor.stat()
        if (observed.st_dev, observed.st_ino) == (before.st_dev, before.st_ino):
            raw = (directory/'fdinfo'/descriptor.name).read_text()
            assert any(line.split()[2:6] == ['FLOCK', 'ADVISORY', 'WRITE', str(process['pid'])]
                       for line in raw.splitlines() if line.startswith('lock:')), 'CHAT_FD_FLOCK_BINDING'
            descriptors.append(descriptor.name)
    assert len(descriptors) == 1 and inode(path) == [before.st_dev, before.st_ino], 'CHAT_LOCK_FD_OR_INODE_CHANGED'
    receiver.process_matches(receiver.process_read(process['pid']), process)
    return dict(identity=[before.st_dev, before.st_ino], descriptor=descriptors[0], owner=process)


def manual_chat_lock(root, expected=None):
    readiness = read(root/'readiness.json')
    assert readiness['source_sha256'] == sha(__file__), 'CHAT_STAGING_SOURCE_CHANGED'
    selected = readiness['sessions']['chat']
    assert len(selected) == 1, 'ONE_MANUAL_CHAT_RECEIVER_REQUIRED'
    process = selected[0]['receiver']
    receiver.process_matches(receiver.process_read(process['pid']), process)
    assert process['executable'] == str(PYTHON) and process['uid'] == process['gid'] == ['0']*4, 'CHAT_NATIVE_INTERPRETER_IDENTITY'
    source = capture_mailbox.ROOT/'accept_membership.py'
    assert file_pin(source)['sha256'] == MAILBOX_NATIVE_SHA256, 'CHAT_NATIVE_LOCK_CONTROL_FLOW'
    visible = Path('/proc', str(process['pid']), 'root')/str(source).lstrip('/')
    assert inode(visible) == inode(source) and sha(visible) == MAILBOX_NATIVE_SHA256, 'CHAT_NATIVE_NAMESPACE_BINDING'
    assert not any((root/name).exists() for name in ('input-release-intent.json', 'release-authorized.json', 'holder-refused.json')), 'CHAT_INPUT_ALREADY_RELEASED_OR_UNKNOWN'
    held = read(root/'holder-ready.json')
    holder = receiver.process_read(held['pid'])
    assert holder['state'] != 'Z' and holder['executable'] == str(PYTHON), 'CHAT_INPUT_HOLDER_EXITED'
    arguments = [str(PYTHON), '-B', str(Path(__file__).resolve()), 'hold', '--root', str(root)]
    assert holder['argv_sha256'] == http.digest(('\0'.join(arguments)+'\0').encode()), 'CHAT_INPUT_HOLDER_SOURCE_BINDING'
    client = held['processes']['chat']['process']
    receiver.process_matches(receiver.process_read(client['pid']), client)
    assert client['ppid'] == holder['pid'] and inode(Path('/proc', str(client['pid']), 'fd/0')) == inode(root/'ssh-chat.fifo'), 'CHAT_HELD_INPUT_REPLACED'
    assert inode(root/'ssh-chat.fifo') == [held['processes']['chat']['holder_stdin'][key] for key in ('device', 'inode')], 'CHAT_HELD_INPUT_REPLACED'
    result = flock_owner(capture_mailbox.ROOT/'.members.lock', process)
    result.update(session=selected[0]['session'], native_sha256=MAILBOX_NATIVE_SHA256,
                  holder=holder, observed_at=time.time())
    if expected is not None:
        assert all(result[key] == expected[key] for key in ('identity', 'descriptor', 'session', 'native_sha256')), 'CHAT_MANUAL_LOCK_REPLACED'
        receiver.process_matches(result['owner'], expected['owner'])
        receiver.process_matches(result['holder'], expected['holder'])
    return result


def chat_sequence():
    path = static.BASE/'friends-access/access.db'
    before = inode(path)
    database = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=1)
    try:
        database.execute('PRAGMA query_only=ON')
        rows = database.execute('SELECT id,value FROM chat_sequence').fetchall()
    finally:
        database.close()
    assert len(rows) == 1 and rows[0][0] == 1 and type(rows[0][1]) is int and rows[0][1] >= 0, 'CHAT_SOURCE_SEQUENCE_UNKNOWN'
    assert inode(path) == before, 'CHAT_SOURCE_DB_REPLACED'
    return rows[0][1]


def chat_source_state(budget):
    name = sender.SERVICES[0]
    item = dict(kind='sender', runtime_contract=pin(ROOT/'sender-runtime-contract.json'))
    with closure.component_runtime(item):
        runtime = sender.runtime_read()
    runtime['ssh_session'] = file_pin(SSH_SESSION_EXECUTABLE)
    properties = sender.unit_read(name, budget)
    assert properties['ExecStart'][:2] == [sender.launch_arguments()[name][0], sender.launch_arguments()[name]], 'CHAT_INSTALLED_EXECSTART'
    raw = http.command('/usr/bin/systemctl', 'show', name, '-p',
        'Result,ExecMainCode,ExecMainStatus,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic,NRestarts', budget=budget)
    return dict(unit=properties, group=sender.group_read(name, budget), runtime=runtime,
                outcome=dict(line.split('=', 1) for line in raw.splitlines()), sequence=chat_sequence())


def chat_socket_peer(process, connection):
    path = Path('/proc', str(process['pid']))
    words = path.joinpath('cmdline').read_bytes().split(b'\0')[:-1]
    if not words or words[0] != b'/usr/bin/ssh' or words[-1] != b'chat-sync' or process['executable'] != str(Path('/usr/bin/ssh').resolve()):
        return False
    descriptors = {os.readlink(item) for item in (path/'fd').iterdir()}
    for line in (path/'net/tcp').read_text().splitlines()[1:]:
        fields = line.split()
        if fields[3] != '01' or 'socket:['+fields[9]+']' not in descriptors:
            continue
        endpoints = []
        for value in fields[1:3]:
            address, port = value.split(':')
            endpoints.extend([socket.inet_ntoa(bytes.fromhex(address)[::-1]), str(int(port, 16))])
        if endpoints == connection:
            receiver.process_matches(receiver.process_read(process['pid']), process)
            return True
    return False


def held_session_read(role, target, budget, *, diagnostics=None, clock_anchor=None):
    properties = ssh.session_read(target['session'], budget)
    scope = ssh.scope_read(properties, budget)
    if diagnostics is not None:
        candidate = dict(verification='NOT_VERIFIED', target=target, properties=properties,
                         scope=scope, observed_at=time.time(), argv={})
        diagnostics.append(candidate)
        for process in (scope or {}).get('processes', []):
            try:
                candidate['argv'][str(process['pid'])] = Path('/proc', str(process['pid']), 'cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
            except (OSError, UnicodeError) as error:
                candidate['argv'][str(process['pid'])] = dict(read_error=type(error).__name__)
    assert scope is not None and not scope['empty'], 'HELD_PAM_SCOPE_MISSING'
    processes = {process['pid']: process for process in scope['processes']}
    leader = processes[int(properties['Leader'])]
    receiver.process_matches(processes[target['receiver']['pid']], target['receiver'])
    session_binary = file_pin(SSH_SESSION_EXECUTABLE)
    executable = session_binary['path']
    assert properties['Name'] == 'root' and properties['User'] == '0' and leader['executable'] == executable and leader['uid'] == leader['gid'] == ['0']*4, 'HELD_SSH_SESSION_HELPER_IDENTITY'
    assert sha(Path('/proc', str(leader['pid']), 'exe')) == session_binary['sha256'], 'HELD_LOADED_SESSION_BINARY'
    assert target['receiver']['executable'] == str(PYTHON) and target['receiver']['uid'] == target['receiver']['gid'] == ['0']*4, 'HELD_NATIVE_INTERPRETER_IDENTITY'
    ssh.lineage(processes, leader, target['receiver'], executable)
    mailbox = role == 'chat'
    source = capture_mailbox.ROOT/'accept_membership.py' if mailbox else native.CANONICAL/'awg-gateway.py'
    physical = source if mailbox else ROOT/role/'awg/awg-gateway.py'
    expected_hash = MAILBOX_NATIVE_SHA256 if mailbox else native.RECEIVERS[role][0]
    assert file_pin(physical)['sha256'] == expected_hash, 'HELD_NATIVE_SOURCE_PIN'
    process_root = Path('/proc', str(target['receiver']['pid']))
    arguments = [b'/usr/bin/python3', b'-B', str(source).encode()] if mailbox else [b'/usr/bin/python3', str(source).encode(), b'register']
    assert process_root.joinpath('cmdline').read_bytes().split(b'\0')[:-1] == arguments, 'HELD_NATIVE_ARGUMENTS'
    assert inode(process_root/'root'/str(source).lstrip('/')) == inode(physical), 'HELD_NATIVE_NAMESPACE_BINDING'
    authentication = dict(principal='root', authorized_key=key_binding(role),
        journal='/var/log/journal/'+cohort.MACHINE.read_text().strip()+'/system.journal')
    if clock_anchor is not None:
        authentication['clock_anchor'] = clock_anchor
    auth = ssh.authentication_read(authentication, properties, leader, budget)
    assert file_pin(SSH_SESSION_EXECUTABLE) == session_binary, 'HELD_SESSION_BINARY_CHANGED'
    receiver.process_matches(receiver.process_read(target['receiver']['pid']), target['receiver'])
    return dict(target=target, properties=properties, scope=scope, authentication=auth,
                session_binary=session_binary, observed_at=time.time())


def held_pam_preflight(root, *, stage_source=None):
    root = guarded(root)
    budget = http.Budget(time.time()+15)
    readiness = read(root/'readiness.json')
    source = stage_source or pin(Path(__file__).resolve())
    assert set(source) == {'path', 'sha256'} and http.digest(http.read(source['path'])) == source['sha256'] == readiness['source_sha256'], 'HELD_PREFLIGHT_PREPARATION_SOURCE'
    current = sessions_read()
    assert current is not None and set(current) == set(readiness['sessions']) == {*native.NODES, 'chat'}, 'HELD_PREFLIGHT_SESSION_CENSUS'
    observations = {}
    clock_anchor = readiness.get('clock_anchor')
    assert clock_anchor is not None and clock_anchor == pin(root/'ssh-clock-anchor.json'), 'HELD_PREFLIGHT_PREBIRTH_ANCHOR_REQUIRED'
    ssh.clock_anchor_read(clock_anchor)
    binary = file_pin(SSH_SESSION_EXECUTABLE)
    for role, targets in readiness['sessions'].items():
        assert len(targets) == len(current[role]) == 1 and current[role][0]['session'] == targets[0]['session'], 'HELD_PREFLIGHT_BASELINE_SESSIONS'
        receiver.process_matches(current[role][0]['receiver'], targets[0]['receiver'])
        observations[role] = held_session_read(role, current[role][0], budget, clock_anchor=clock_anchor)
        assert observations[role]['session_binary'] == binary, 'HELD_PREFLIGHT_SESSION_BINARY_CHANGED'
    locked = flock_owner(capture_mailbox.ROOT/'.members.lock', current['chat'][0]['receiver'])
    state = chat_source_state(budget)
    assert state['unit']['ActiveState'] in ('inactive', 'failed') and state['unit']['MainPID'] == '0' and not state['group']['populated'] and not state['group']['processes'], 'HELD_PREFLIGHT_SOURCE_ALREADY_RUNNING'
    timer = sender.unit_read(sender.TIMERS[0], budget)
    assert timer['ActiveState'] == 'inactive', 'CHAT_TIMER_MUST_BE_INACTIVE'
    budget.remaining()
    return dict(result='HELD_PAM_AND_SOURCE_PROFILE_OBSERVED_READ_ONLY', preparation_source=source,
        readiness=pin(root/'readiness.json'), helper_source=pin(Path(__file__).resolve()),
        sessions=observations, session_binary=binary, held_lock=locked, source=state, timer=timer,
        clock_anchor=clock_anchor,
        observed_at=time.time(), activation_permitted=False, historical_source_attempt='NOT_RECONCILED')


def chat_sender_session(target, group, budget, *, diagnostics=None, clock_anchor=None):
    observed = held_session_read('chat', target, budget, diagnostics=diagnostics, clock_anchor=clock_anchor)
    environment = Path('/proc', str(target['receiver']['pid']), 'environ').read_bytes().split(b'\0')
    connections = [entry.removeprefix(b'SSH_CONNECTION=').decode().split() for entry in environment if entry.startswith(b'SSH_CONNECTION=')]
    assert len(connections) == 1 and len(connections[0]) == 4, 'SOURCE_CHAT_SSH_CONNECTION'
    clients = [process for process in group['processes'] if chat_socket_peer(process, connections[0])]
    assert len(clients) == 1, 'SOURCE_CHAT_SOCKET_NOT_IN_SENDER_CGROUP'
    auth = observed['authentication']
    assert [auth['peer'], str(auth['port'])] == connections[0][:2], 'SOURCE_CHAT_AUTH_SOCKET_MISMATCH'
    return dict(observed, client=clients[0], connection=connections[0], observed_at=time.time())


def enroll_chat_session(root, operation, observed, clock_anchor, budget):
    target = observed['target']
    plan = dict(schema=ssh.ENROLLMENT_SCHEMA, operation=operation, participant='NL1',
        source_sha256=sha(ssh.__file__), receiver_schema=ssh.MAILBOX_SCHEMA, target=target,
        principal='root', authorized_key=key_binding('chat'),
        journal='/var/log/journal/'+cohort.MACHINE.read_text().strip()+'/system.journal',
        sshd={name: observed['session_binary'][name] for name in ('path', 'sha256')},
        clock_anchor=clock_anchor, native=pin(capture_mailbox.ROOT/'accept_membership.py'),
        python=pin(PYTHON), expires_at=min(int(budget.expires_at), int(time.time())+15))
    directory = root/('chat-session-'+target['session'])
    ssh.enroll(directory, plan)
    binding = pin(directory/'enrolled.json')
    ssh.enrollment_read(binding, operation)
    budget.remaining()
    return binding


def stage_chat_sender(root, operation):
    root = guarded(root)
    assert isinstance(operation, str) and 8 <= len(operation) <= 100 and \
        all(character in 'abcdefghijklmnopqrstuvwxyz0123456789-' for character in operation), 'CHAT_OPERATION_REQUIRED'
    assert read(root/'readiness.json')['operation'] == operation, 'CHAT_PREPARATION_OPERATION'
    assert not any((root/name).exists() for name in ('chat-sender-intent.json', 'chat-sender-staged.json', 'chat-sender-unknown.json', 'build-intent.json')), 'SOURCE_CHAT_ONCE_ONLY_RETAIN_UNKNOWN'
    preflight = held_pam_preflight(root)
    budget = http.Budget(time.time()+20)
    lock = manual_chat_lock(root)
    baseline = sessions_read()
    assert baseline and len(baseline['chat']) == 1, 'CHAT_BASELINE_PAM_CENSUS'
    before = chat_source_state(budget)
    assert before['unit']['ActiveState'] in ('inactive', 'failed') and before['unit']['MainPID'] == '0' and not before['group']['populated'] and not before['group']['processes'], 'CHAT_SOURCE_ALREADY_RUNNING'
    timer = sender.unit_read(sender.TIMERS[0], budget)
    assert timer['ActiveState'] == 'inactive', 'CHAT_TIMER_MUST_BE_INACTIVE'
    save(root/'chat-sender-intent.json', dict(operation=operation, source_sha256=sha(__file__), started_at=time.time(),
        expires_at=budget.expires_at, baseline=baseline, before=before, held_lock=lock, timer=timer,
        preflight=preflight))
    observations, accepted, candidates = [], {}, []
    invocation = None
    try:
        manual_chat_lock(root, lock)
        http.command('/usr/bin/systemctl', 'start', '--no-block', sender.SERVICES[0], budget=budget)
        while True:
            budget.remaining()
            held = manual_chat_lock(root, lock)
            current = chat_source_state(budget)
            assert current['runtime'] == before['runtime'] and sender.profile(current['unit']) == sender.profile(before['unit']), 'CHAT_SOURCE_RUNTIME_CHANGED'
            assert current['sequence'] in (before['sequence'], before['sequence']+1), 'CHAT_SOURCE_SEQUENCE_NOT_ONCE'
            identifier = current['unit']['InvocationID']
            if identifier and identifier != before['unit']['InvocationID']:
                assert invocation in (None, identifier), 'CHAT_SOURCE_RESTARTED'
                invocation = identifier
            sessions = sessions_read()
            assert sessions is not None, 'CHAT_MANUAL_PAM_CENSUS_LOST'
            observations.append(dict(observed_at=time.time(), held_lock=held, verification='NOT_VERIFIED',
                state={key: value for key, value in current.items() if key != 'runtime'}, sessions=sessions))
            fresh = [target for target in sessions['chat'] if target['session'] != baseline['chat'][0]['session']]
            assert len(fresh) <= 1, 'CHAT_UNATTRIBUTED_NEW_PAM_SESSIONS'
            for target in fresh:
                if target['session'] not in accepted:
                    observed = chat_sender_session(target, current['group'], budget,
                        diagnostics=candidates, clock_anchor=preflight['clock_anchor'])
                    enrolled = enroll_chat_session(root, operation, observed, preflight['clock_anchor'], budget)
                    accepted[target['session']] = dict(observed, enrollment=enrolled)
            assert len(observations) <= 200, 'CHAT_SOURCE_OBSERVATION_BOUND'
            if invocation and current['unit']['ActiveState'] in ('inactive', 'failed') and not current['group']['populated'] and not current['group']['processes']:
                assert current['sequence'] == before['sequence']+1 and len(accepted) == 1, 'CHAT_ATTEMPT_NOT_OBSERVED'
                assert all(current['outcome'][key] == value for key, value in
                    dict(Result='exit-code', ExecMainCode='1', ExecMainStatus='1', NRestarts='0').items()), 'CHAT_BLOCKED_NATIVE_OUTCOME_UNEXPECTED'
                break
            time.sleep(min(.05, budget.remaining()))
        held = manual_chat_lock(root, lock)
        result = dict(result='SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS', operation=operation,
            enrollments={name: observed['enrollment'] for name, observed in accepted.items()}, source_sha256=sha(__file__),
            source_sequence=current['sequence'], source_invocation=invocation, held_lock_owner=held['owner'],
            held_lock=held, before=before, final=current, sender_sessions=list(accepted.values()), observations=observations,
            candidates=candidates,
            intent=pin(root/'chat-sender-intent.json'), observed_at=time.time(), publication='UNKNOWN_NOT_ACKNOWLEDGED',
            downstream_jobs='BLOCKED_BY_LIVE_NATIVE_FLOCK_UNTIL_MANUAL_INPUT_RELEASE', activation_permitted=False)
        save(root/'chat-sender-staged.json', result)
        return dict(result, receipt=pin(root/'chat-sender-staged.json'))
    except Exception as error:
        save(root/'chat-sender-unknown.json', dict(result='UNKNOWN', error=type(error).__name__+':'+str(error),
            observed_at=time.time(), observations=observations, sender_sessions=list(accepted.values()),
            candidates=candidates, source_invocation=invocation, activation_permitted=False))
        raise


def staged_chat_read(root, manual_sequence, budget):
    staged = read(root/'chat-sender-staged.json')
    assert staged['result'] == 'SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS' and staged['source_sha256'] == sha(__file__), 'CHAT_STAGED_RECEIPT_BINDING'
    assert staged['intent'] == pin(root/'chat-sender-intent.json') and not (root/'chat-sender-unknown.json').exists(), 'CHAT_STAGED_INTENT_BINDING'
    assert type(manual_sequence) is int and manual_sequence > staged['source_sequence'], 'CHAT_MANUAL_SNAPSHOT_MUST_SUPERSEDE_SOURCE'
    held = manual_chat_lock(root, staged['held_lock'])
    current = chat_source_state(budget)
    assert current['sequence'] == manual_sequence and current['runtime'] == staged['final']['runtime'], 'CHAT_STAGED_SEQUENCE_OR_RUNTIME_CHANGED'
    assert sender.profile(current['unit']) == sender.profile(staged['final']['unit']) and all(
        current['unit'][key] == staged['final']['unit'][key] for key in ('InvocationID', 'ActiveState', 'SubState', 'MainPID')), 'CHAT_STAGED_SENDER_RESTARTED'
    assert not current['group']['populated'] and not current['group']['processes'] and current['outcome'] == staged['final']['outcome'], 'CHAT_STAGED_SENDER_RESTARTED'
    return dict(receipt=pin(root/'chat-sender-staged.json'), held_lock=held, state=current,
                source_invocation=staged['source_invocation'])


def paid_source_state(budget):
    name = sender.SERVICES[1]
    with closure.component_runtime(dict(kind='sender', runtime_contract=pin(ROOT/'sender-runtime-contract.json'))):
        runtime = dict(imports=sender.runtime_read(), sources=sender.source_read())
    properties = sender.unit_read(name, budget)
    assert properties['ExecStart'][:2] == [sender.launch_arguments()[name][0], sender.launch_arguments()[name]], 'PAID_INSTALLED_EXECSTART'
    raw = http.command('/usr/bin/systemctl', 'show', name, '-p',
        'Result,ExecMainPID,ExecMainCode,ExecMainStatus,NRestarts', budget=budget)
    return dict(unit=properties, group=sender.group_read(name, budget), runtime=runtime,
                outcome=dict(line.split('=', 1) for line in raw.splitlines()))


def paid_chat_guard(root, budget):
    staged = read(root/'chat-sender-staged.json')
    assert staged['source_sha256'] == sha(__file__) and staged['result'] == 'SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS', 'PAID_CHAT_STAGE_BINDING'
    assert staged['intent'] == pin(root/'chat-sender-intent.json') and not (root/'chat-sender-unknown.json').exists(), 'PAID_CHAT_INTENT_BINDING'
    held = manual_chat_lock(root, staged['held_lock'])
    current = chat_source_state(budget)
    final = staged['final']
    assert current['sequence'] == staged['source_sequence'] and current['runtime'] == final['runtime'] and \
        sender.profile(current['unit']) == sender.profile(final['unit']) and current['outcome'] == final['outcome'] and \
        all(current['unit'][key] == final['unit'][key] for key in ('InvocationID', 'ActiveState', 'SubState', 'MainPID')) and \
        not current['group']['populated'] and not current['group']['processes'], 'PAID_CHAT_CHANGED_BEFORE_MANUAL_SNAPSHOT'
    return dict(receipt=pin(root/'chat-sender-staged.json'), held_lock=held, operation=staged['operation'])


def paid_node_observations(readiness, budget):
    result = {}
    for role in native.NODES:
        with view(readiness['namespaces'][role]):
            units = {name: receiver.unit_read(native.names(role)[name], budget) for name in ('awg', 'tcp', 'watch')}
            assert all(value['ActiveState'] == 'active' and int(value['MainPID']) > 0 for value in units.values()), 'PAID_NATIVE_ENGINES_OR_WATCH_INACTIVE'
            processes = {name: receiver.process_read(int(value['MainPID'])) for name, value in units.items()}
            binaries = {name: file_pin(path) for name, path in
                (('awg', native.CANONICAL/'awg'), ('xray', static.BASE/'friends-tcp/xray'))}
            raw = http.command(binaries['awg']['path'], 'show', 'fcopen31', 'allowed-ips', budget=budget)
            peers = {}
            for line in raw.splitlines():
                fields = line.split()
                assert len(fields) == 2 and fields[0] not in peers, 'PAID_BASELINE_AWG_READBACK'
                peers[fields[0]] = fields[1]
            raw = http.command(binaries['xray']['path'], 'api', 'inbounduser', '--server=127.0.0.1:18085', '-tag=friends', budget=budget)
            parsed = json.loads(raw, object_pairs_hook=cohort.unique)
            assert set(parsed) <= {'users'} and isinstance(parsed.get('users', []), list), 'PAID_BASELINE_XRAY_READBACK'
            users, identities = {}, set()
            for user in parsed.get('users', []):
                email, identity = user['email'], user['account']['id']
                assert email and identity and email not in users and identity not in identities, 'PAID_BASELINE_XRAY_DUPLICATE'
                users[email] = user
                identities.add(identity)
            state = read(native.CANONICAL/'transport-state.json')
            path = native.CANONICAL/'peers.db'
            identity = inode(path)
            database = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=min(1, budget.remaining()))
            try:
                database.execute('PRAGMA query_only=ON')
                allocator = dict(rows=database.execute('SELECT id,public FROM peers ORDER BY id').fetchall(),
                    sequence=database.execute("SELECT seq FROM sqlite_sequence WHERE name='peers'").fetchall())
            finally:
                database.close()
            assert inode(path) == identity, 'PAID_ALLOCATOR_REPLACED'
            for name, process in processes.items():
                receiver.process_matches(receiver.process_read(int(units[name]['MainPID'])), process)
            assert all(file_pin(value['path']) == value for value in binaries.values()), 'PAID_ENGINE_BINARY_CHANGED'
            result[role] = dict(state=state, engines=dict(awg=peers, xray=users), processes=processes,
                binaries=binaries, allocator=allocator, allocator_identity=identity)
    budget.remaining()
    return result


def paid_acknowledgements(state, budget):
    invocation = state['unit']['InvocationID']
    raw = http.command('/usr/bin/journalctl', '--no-pager', '-o', 'json', '-n', '128',
        '_SYSTEMD_UNIT='+sender.SERVICES[1], '_SYSTEMD_INVOCATION_ID='+invocation,
        '_BOOT_ID='+cohort.BOOT.read_text().strip().replace('-', ''), budget=budget)
    assert len(raw) <= 2*1024*1024, 'PAID_SOURCE_JOURNAL_BOUND'
    expected = {value[0]: 'applied' for value in native.NODES.values()}
    records = []
    for line in raw.splitlines():
        record = json.loads(line)
        try:
            message = json.loads(record.get('MESSAGE', ''))
        except (ValueError, TypeError):
            continue
        if not isinstance(message, dict) or set(message) != set(expected):
            continue
        assert message == expected, 'PAID_ALL_NATIVE_ACKS_REQUIRED'
        assert record.get('_SYSTEMD_INVOCATION_ID') == invocation and record.get('_SYSTEMD_UNIT') == sender.SERVICES[1] and \
            record.get('_BOOT_ID') == cohort.BOOT.read_text().strip().replace('-', '') and record.get('_UID') == '0' and \
            record.get('_PID') == state['outcome']['ExecMainPID'] and \
            record.get('_EXE') == str(Path(sender.launch_arguments()[sender.SERVICES[1]][0]).resolve()), 'PAID_SOURCE_ACK_IDENTITY'
        records.append(dict(record_sha256=http.digest(line.encode()), cursor=record['__CURSOR'], record=record))
    assert len(records) == 1, 'PAID_UNIQUE_SOURCE_ACK_REQUIRED'
    return dict(acknowledgements=expected, journal=records[0])


def paid_terminal_read(intent, observations, budget):
    assert intent['terminal_verifier'] == pin(paid_terminal.__file__), 'PAID_TERMINAL_VERIFIER_CHANGED'
    http.read(paid_terminal.__file__)
    return paid_terminal.read_terminal(SimpleNamespace(http=http, receiver=receiver,
        sender=sender, file_pin=file_pin), intent, observations, budget)


def paid_terminal_state(current, invocation):
    outcome = current['outcome']
    if current['unit']['ActiveState'] != 'inactive' or current['unit']['MainPID'] != '0' or \
            current['group']['populated'] or current['group']['processes']:
        return False
    if any(outcome[name] != value for name, value in
           dict(Result='success', ExecMainStatus='0', NRestarts='0').items()):
        return False
    if current['unit']['InvocationID'] == '':
        return outcome['ExecMainPID'] == '0' and outcome['ExecMainCode'] == '0'
    return current['unit']['InvocationID'] == invocation and outcome['ExecMainCode'] == '1' and \
        outcome['ExecMainPID'].isdecimal() and int(outcome['ExecMainPID']) > 0


def paid_sessions_drained(current, baseline):
    if current is None or set(current) != set(baseline):
        return False
    known = {(role, target['session']): target['receiver'] for role, targets in baseline.items() for target in targets}
    for role, targets in current.items():
        for target in targets:
            identity = known.get((role, target['session']))
            if identity is None:
                return False
            receiver.process_matches(target['receiver'], identity)
    return True


def paid_pam_census(budget):
    def identifiers():
        raw = http.command('/usr/bin/loginctl', 'list-sessions', '--json=short', budget=budget)
        return sorted(str(value['session']) for value in json.loads(raw))
    before = identifiers()
    result = {}
    for identifier in before:
        try:
            raw = http.command('/usr/bin/loginctl', 'show-session', identifier, '--all', budget=budget)
        except subprocess.CalledProcessError:
            if identifier not in identifiers():
                return None
            raise
        values = dict(line.split('=', 1) for line in raw.splitlines())
        if values.get('Service') != 'sshd':
            continue
        assert all(name in values for name in ssh.SESSION_FIELDS) and values['Id'] == identifier and \
            values['Remote'] == 'yes', 'PAID_PAM_CENSUS_PROPERTIES'
        result[identifier] = {name: values[name] for name in ssh.SESSION_FIELDS}
    budget.remaining()
    return result if identifiers() == before else None


def paid_pam_drained(current, baseline):
    return current is not None and set(current) <= set(baseline) and all(
        value == baseline[identifier] for identifier, value in current.items())


def paid_witnesses_read(staged, budget):
    for role, binding in staged['witnesses'].items():
        config = dict(role=role, witness=binding)
        observed = closure.witness_ready(staged, config, budget)
        assert observed['ready_sha256'] == staged['witness_ready'][role]['sha256'], 'PAID_WITNESS_READY_CHANGED'
    assert set(staged['witnesses']) == set(native.NODES), 'PAID_WITNESS_COHORT'


def stage_paid_sender(root, operation, manifest_sha256, expires_at):
    root = guarded(root)
    readiness = read(root/'readiness.json')
    assert readiness['source_sha256'] == sha(__file__), 'PAID_FRESH_PREPARATION_SOURCE'
    assert readiness['operation'] == operation, 'PAID_PREPARATION_OPERATION'
    assert not any((root/name).exists() for name in ('paid-sender-intent.json', 'paid-sender-staged.json',
        'paid-sender-unknown.json', 'late-inputs.json', 'build-intent.json')), 'PAID_ONCE_ONLY_PREMANUAL_PHASE'
    assert type(expires_at) is int and 0 < expires_at-time.time() <= 600, 'PAID_COMMON_DEADLINE'
    budget = http.Budget(min(expires_at, time.time()+60))
    chat = paid_chat_guard(root, budget)
    assert chat['operation'] == operation, 'PAID_CHAT_OPERATION_CHANGED'
    baseline = sessions_read()
    assert baseline is not None, 'PAID_BASELINE_PAM_REQUIRED'
    pam_baseline = paid_pam_census(budget)
    assert pam_baseline is not None, 'PAID_BASELINE_FULL_PAM_REQUIRED'
    before = paid_source_state(budget)
    assert before['unit']['ActiveState'] in ('inactive', 'failed') and before['unit']['MainPID'] == '0' and \
        not before['group']['populated'] and not before['group']['processes'], 'PAID_SOURCE_ALREADY_RUNNING'
    assert sender.unit_read(sender.TIMERS[1], budget)['ActiveState'] == 'inactive', 'PAID_TIMER_MUST_BE_INACTIVE'
    node_before = paid_node_observations(readiness, budget)
    context = dict(operation=operation, manifest_sha256=manifest_sha256, expires_at=expires_at,
        source_sha256=sha(__file__), readiness=pin(root/'readiness.json'))
    save(root/'paid-sender-intent.json', dict(context, before=before, baseline=baseline, pam_baseline=pam_baseline, node_before=node_before,
        chat=chat, terminal_verifier=pin(paid_terminal.__file__), started_at=time.time(), stage_expires_at=budget.expires_at))
    witnesses, continuity, observations = {}, [], []
    observation_bytes = 0
    try:
        for role in native.NODES:
            continuity.append(paid_chat_guard(root, budget))
            witnesses[role] = witness(root, role, operation, manifest_sha256, expires_at)
            continuity.append(paid_chat_guard(root, budget))
            budget.remaining()
        ready = {role: pin(Path(value['root'])/'ready.json') for role, value in witnesses.items()}
        witnessed = dict(context, witnesses=witnesses, witness_ready=ready)
        paid_witnesses_read(witnessed, budget)
        save(root/'paid-witnesses-ready.json', dict(witnessed, continuity=continuity, observed_at=time.time()))
        http.command('/usr/bin/systemctl', 'start', '--no-block', sender.SERVICES[1], budget=budget)
        invocation = None
        while True:
            budget.remaining()
            try:
                paid_chat_guard(root, budget)
                sessions = sessions_read()
            except RuntimeError as error:
                if not str(error).startswith('PAM_SESSION_DISAPPEARED_DURING_CENSUS:'):
                    raise
                observations.append(dict(observed_at=time.time(), census='NOT_VERIFIED', error=str(error)))
                time.sleep(min(.05, budget.remaining()))
                continue
            current = paid_source_state(budget)
            pam = paid_pam_census(budget)
            assert current['runtime'] == before['runtime'] and sender.profile(current['unit']) == sender.profile(before['unit']), 'PAID_SOURCE_RUNTIME_CHANGED'
            identifier = current['unit']['InvocationID']
            if identifier and identifier != before['unit']['InvocationID']:
                assert invocation in (None, identifier), 'PAID_SOURCE_RESTARTED'
                invocation = identifier
            observations.append(dict(observed_at=time.time(), state={key: value for key, value in current.items() if key != 'runtime'}, sessions=sessions, pam=pam))
            observation_bytes += len(cohort.canonical(observations[-1]))
            assert observation_bytes <= 768*1024, 'PAID_OBSERVATION_BYTES_BOUND'
            assert len(observations) <= 1200, 'PAID_OBSERVATION_BOUND'
            if invocation and current['unit']['ActiveState'] in ('inactive', 'failed') and not current['group']['populated'] and not current['group']['processes']:
                assert paid_terminal_state(current, invocation), 'PAID_SOURCE_CYCLE_NOT_SUCCESSFUL'
                if paid_sessions_drained(sessions, baseline) and paid_pam_drained(pam, pam_baseline):
                    break
            time.sleep(min(.05, budget.remaining()))
        terminal = paid_terminal_read(read(root/'paid-sender-intent.json'), observations, budget)
        assert terminal['invocation'] == invocation, 'PAID_TERMINAL_INVOCATION_CHANGED'
        node_after = paid_node_observations(readiness, budget)
        assert all(all(node_after[role][key] == node_before[role][key] for key in
            ('engines', 'allocator', 'allocator_identity')) for role in native.NODES), 'PAID_PREMANUAL_ENGINE_BASELINE_CHANGED'
        paid_chat_guard(root, budget)
        paid_witnesses_read(witnessed, budget)
        result = dict(witnessed, result='SOURCE_PAID_CYCLE_APPLIED_NOT_CLOSURE', intent=pin(root/'paid-sender-intent.json'),
            witnesses_receipt=pin(root/'paid-witnesses-ready.json'), source_invocation=invocation,
            before=before, final=current, observations=observations, baseline=baseline, sessions=sessions,
            pam_baseline=pam_baseline, pam=pam,
            node_before=node_before, node_after=node_after, node_states={role: value['state'] for role, value in node_after.items()},
            terminal_verifier=pin(paid_terminal.__file__), terminal=terminal,
            acknowledgements=terminal['acknowledgements'], journal=terminal['journal'],
            observed_at=time.time(), activation_permitted=False)
        budget.remaining()
        assert len(cohort.canonical(result)) <= 2*1024*1024, 'PAID_STAGED_RECEIPT_BOUND'
        save(root/'paid-sender-staged.json', result)
        return dict(result, receipt=pin(root/'paid-sender-staged.json'))
    except Exception as error:
        save(root/'paid-sender-unknown.json', dict(context, result='UNKNOWN', observations=observations,
            witnesses=witnesses, error=type(error).__name__+':'+str(error), observed_at=time.time(), activation_permitted=False))
        raise


def staged_paid_read(root, operation, manifest_sha256, expires_at, *, late=None, budget=None):
    budget = budget or http.Budget(expires_at)
    staged = read(root/'paid-sender-staged.json')
    assert all(staged[name] == value for name, value in dict(operation=operation, manifest_sha256=manifest_sha256,
        expires_at=expires_at, source_sha256=sha(__file__), result='SOURCE_PAID_CYCLE_APPLIED_NOT_CLOSURE').items()), 'PAID_STAGE_BINDING'
    assert staged['intent'] == pin(root/'paid-sender-intent.json') and staged['witnesses_receipt'] == pin(root/'paid-witnesses-ready.json') and \
        not (root/'paid-sender-unknown.json').exists(), 'PAID_STAGE_INTENT_BINDING'
    current = paid_source_state(budget)
    final = staged['final']
    assert current['runtime'] == final['runtime'] and sender.profile(current['unit']) == sender.profile(final['unit']) and \
        paid_terminal_state(current, staged['source_invocation']), 'PAID_STAGED_SENDER_CHANGED'
    assert staged['terminal_verifier'] == pin(paid_terminal.__file__), 'PAID_TERMINAL_VERIFIER_CHANGED'
    terminal = paid_terminal_read(read(root/'paid-sender-intent.json'), staged['observations'], budget)
    assert terminal['records_sha256'] == staged['terminal']['records_sha256'] and \
        terminal['invocation'] == staged['source_invocation'], 'PAID_STAGED_TERMINAL_CHANGED'
    assert sender.unit_read(sender.TIMERS[1], budget)['ActiveState'] == 'inactive', 'PAID_TIMER_MUST_BE_INACTIVE'
    assert paid_sessions_drained(sessions_read(), staged['baseline']), 'PAID_NEW_PAM_REMAINS'
    assert paid_pam_drained(paid_pam_census(budget), staged['pam_baseline']), 'PAID_NEW_FULL_PAM_REMAINS'
    paid_witnesses_read(staged, budget)
    for role in native.NODES:
        state = read(ROOT/role/'awg/transport-state.json')
        assert {key: value['decision'] for key, value in state['records'].items()} == \
            {key: value['decision'] for key, value in staged['node_states'][role]['records'].items()}, 'PAID_ACCEPTED_DECISIONS_CHANGED'
        if late is not None:
            request = late['requests'][role]
            decision = state['records'][request['device']]['decision']
            assert request['paid']['observed_at'] > decision['observed_at'], 'MANUAL_PAID_MUST_FOLLOW_SOURCE'
    budget.remaining()
    return staged


def wait_for_no_login_sessions(seconds=10):
    assert 0 < seconds <= 10, 'LOGIN_SESSION_DRAIN_BOUND'
    started = time.monotonic()
    deadline = started+seconds
    attempts = 0
    while True:
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            raise RuntimeError('LIVE_SSH_SESSIONS_REFUSE_RESTART')
        completed = subprocess.run(['loginctl', 'list-sessions', '--json=short'], check=True,
                                   capture_output=True, timeout=remaining)
        attempts += 1
        sessions = json.loads(completed.stdout)
        assert type(sessions) is list, 'LOGIN_SESSION_CENSUS_INVALID'
        observed = time.monotonic()
        if observed >= deadline:
            raise RuntimeError('LIVE_SSH_SESSIONS_REFUSE_RESTART')
        if not sessions:
            return dict(observed_at=time.time(), attempts=attempts, waited_seconds=observed-started, sessions=[])
        time.sleep(min(.1, deadline-observed))


def stage_successor(root, retirement_root):
    root = guarded(Path(root))
    assert not root.exists(), 'SUCCESSOR_RECEIVER_STAGE_CREATE_ONLY'
    assert not Path(retirement_root).exists(), 'SUCCESSOR_KEYS_MUST_PRECEDE_OLD_PINNING'
    drained = wait_for_no_login_sessions()
    root.mkdir(mode=0o700)
    save(root/'stage-intent.json', dict(source_sha256=sha(__file__), old_retirement_root=str(retirement_root),
                                      login_sessions=drained))
    for name in ('register-key', 'chat-key'):
        native.call('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(root/name))
    entries, lines = {}, {}
    for role in (*native.NODES, 'chat'):
        directory = root/role
        directory.mkdir(mode=0o700)
        physical = ROOT/role/'awg/awg-gateway.py' if role != 'chat' else capture_mailbox.ROOT/'accept_membership.py'
        original = directory/'native.py'
        native.write(original, http.read(physical))
        paid = None
        if role != 'chat':
            native.write(directory/'paid.pyz', http.read(ROOT/role/'awg/paid-transport.pyz'))
            paid = pin(directory/'paid.pyz')
        gate = directory/'gate'
        binding = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=str(gate), native=pin(original),
            python=pin(PYTHON), imports=[dict(path=str(capture_mailbox.ROOT/'app'/name), sha256=checksum)
                                       for name, checksum in capture_mailbox.IMPORTS]) if role == 'chat' else dict(
            schema=1, kind='awg-register', capture_gate=str(gate), entry_path=str(original),
            entry_sha256=sha(original), libraries=[paid])
        save(directory/'binding.json', binding)
        save(directory/'policy.json', dict(schema=1, generation='successor-'+role.lower(), capture_gate=str(gate)))
        key = root/('chat-key' if role == 'chat' else 'register-key')
        public = key.with_suffix('.pub').read_text().split()
        assert public[0] == 'ssh-ed25519'
        target = directory/'entry.py'
        line = 'restrict,command="'+str(PYTHON)+' -I -B '+str(target)+'" '+' '.join(public)
        lines[role] = line
        participant = 'NL1' if role == 'chat' else role
        old = capture_mailbox.ROOT/'accept_membership.py' if role == 'chat' else native.CANONICAL/'awg-gateway.py'
        entries[role] = dict(kind='chat-sync' if role == 'chat' else 'awg-register', entrypoint=str(target),
            native=pin(original), paid=paid, binding=pin(directory/'binding.json'), policy=pin(directory/'policy.json'),
            gate=str(gate), old_gate=str(Path(retirement_root)/('entry-'+role)/'gate'), old_entrypoint=str(old),
            key=None, view=None, route=dict(host='10.254.93.'+str(native.NODES[participant][1]), port=22,
                user='root', identity=pin(key), known_hosts=pin(ROOT/'known_hosts'),
                command='chat-sync' if role == 'chat' else 'register'))
    for participant in native.NODES:
        path = ROOT/participant/'authorized_keys'
        original = http.read(path)
        native.write(root/(participant+'-authorized-keys.before'), original)
        additions = [lines[participant]]+([lines['chat']] if participant == 'NL1' else [])
        assert all(line.encode() not in original for line in additions)
        with path.open('ab') as stream:
            stream.write(('\n'.join(additions)+'\n').encode())
            stream.flush()
            os.fsync(stream.fileno())
        ssh_unit = native.names(participant)['ssh']
        dropin = Path('/etc/systemd/system')/(ssh_unit+'.d')
        dropin.mkdir(mode=0o755, exist_ok=True)
        native.write(dropin/'successor-receivers.conf', '[Service]\nReadWritePaths='+str(root)+'\n', 0o644)
    native.call('systemctl', 'daemon-reload')
    for participant in native.NODES:
        native.call('systemctl', 'restart', native.names(participant)['ssh'])
    for role, item in entries.items():
        participant = 'NL1' if role == 'chat' else role
        key_bytes = base64.b64decode(lines[role].split(' ssh-ed25519 ', 1)[1].split()[0])
        item['key'] = dict(pin(ROOT/participant/'authorized_keys'), line_sha256=http.digest(lines[role].encode()),
            fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(key_bytes).digest()).decode().rstrip('='))
        item['view'] = successor.namespace_pin(int(native.process(native.names(participant)['ssh'])['MainPID']))
    plan = dict(schema=successor.SCHEMA, root=str(root), source_sha256=sha(successor.__file__),
        machine_id=cohort.MACHINE.read_text().strip(), boot_id=cohort.BOOT.read_text().strip(),
        python=pin(PYTHON), dependencies=successor.dependencies(), endpoints=entries)
    return finish_successor(root, plan)


def finish_successor(root, plan):
    entries = plan['endpoints']
    path = root/'plan.json'
    checksum = save(path, plan)
    observed = successor.prepare(path, checksum)
    assert observed['result'] == 'INACTIVE'
    commands = {}
    for role in native.NODES:
        route = entries[role]['route']
        commands[native.NODES[role][0]] = successor.route_command(route)
    save(root/'paid-commands.json', commands)
    save(root/'chat-node.json', read(static.BASE/'friends-access/chat-node.json'))
    result = dict(successor_receiver=dict(script=pin(successor.__file__), plan=pin(path)),
        api_bindings=dict(registration_entry=pin(entries['NL1']['entrypoint']),
            registration_key=pin(root/'register-key'), registration_hosts=pin(ROOT/'known_hosts')),
        paid_commands=pin(root/'paid-commands.json'),
        chat_bindings={'chat-node.json': pin(root/'chat-node.json'), 'chat-sync-key': pin(root/'chat-key'),
                       'chat-known-hosts': pin(ROOT/'known_hosts')},
        endpoints=entries, prepared=observed)
    save(root/'staged.json', result)
    return result


def successor_partial_unit(root, participant, budget):
    name = native.names(participant)['ssh']
    properties = ('ActiveState', 'SubState', 'MainPID', 'InvocationID', 'ControlGroup', 'NeedDaemonReload',
                  'DropInPaths', 'ReadWritePaths', 'FragmentPath', 'ExecStart', 'User', 'Group', 'Job')
    raw = http.command('/usr/bin/systemctl', 'show', name, '-p', ','.join(properties), budget=budget)
    observed = dict(line.split('=', 1) for line in raw.splitlines())
    assert set(observed) == set(properties), 'SUCCESSOR_PARTIAL_UNIT_PROPERTIES'
    assert observed['ActiveState'] == 'active' and observed['SubState'] == 'running', 'SUCCESSOR_PARTIAL_SSH_INACTIVE'
    assert observed['NeedDaemonReload'] == 'no' and observed['Job'] == '', 'SUCCESSOR_PARTIAL_UNIT_PENDING'
    assert observed['User'] in ('', '0', 'root') and observed['Group'] in ('', '0', 'root'), 'SUCCESSOR_PARTIAL_UNIT_IDENTITY'
    assert len(observed['InvocationID']) == 32 and int(observed['InvocationID'], 16) > 0, 'SUCCESSOR_PARTIAL_INVOCATION'
    dropin = Path('/etc/systemd/system')/(name+'.d/successor-receivers.conf')
    assert http.read(dropin) == ('[Service]\nReadWritePaths='+str(root)+'\n').encode(), 'SUCCESSOR_PARTIAL_DROPIN'
    assert str(dropin) in observed['DropInPaths'].split() and str(root) in observed['ReadWritePaths'].split(), 'SUCCESSOR_PARTIAL_EFFECTIVE_RW'
    assert '/usr/sbin/sshd -D -f '+str(ROOT/participant/'sshd.conf')+' ;' in observed['ExecStart'], 'SUCCESSOR_PARTIAL_EXECUTION'
    process = receiver.process_read(int(observed['MainPID']))
    assert process['pid'] > 1 and process['uid'] == ['0']*4 and process['gid'] == ['0']*4, 'SUCCESSOR_PARTIAL_PROCESS_IDENTITY'
    assert process['executable'] == '/usr/sbin/sshd' and process['cgroup'] == '0::'+observed['ControlGroup'] and \
        observed['ControlGroup'] == '/system.slice/'+name, 'SUCCESSOR_PARTIAL_PROCESS_SCOPE'
    namespace_binding = successor.namespace_pin(process['pid'])
    with successor.entered(namespace_binding):
        for basename in ('awg-gateway.py', 'paid-transport.pyz'):
            assert http.digest(http.read(native.CANONICAL/basename)) == sha(ROOT/participant/'awg'/basename), 'SUCCESSOR_PARTIAL_NATIVE_VIEW'
        assert http.read(ROOT/participant/'authorized_keys') == http.read(root/(participant+'-authorized-keys.before')) + \
            successor_partial_additions(root, participant), 'SUCCESSOR_PARTIAL_AUTHORIZED_VIEW'
    receiver.process_matches(receiver.process_read(process['pid']), process)
    assert successor.namespace_pin(process['pid']) == namespace_binding, 'SUCCESSOR_PARTIAL_NAMESPACE_CHANGED'
    process.pop('state')
    files = [observed['FragmentPath'], *observed['DropInPaths'].split(), str(ROOT/participant/'sshd.conf')]
    return dict(unit=observed, process=process, namespace=namespace_binding,
                files={path: file_pin(Path(path)) for path in files})


def successor_partial_line(root, role):
    key = root/('chat-key' if role == 'chat' else 'register-key')
    public = http.read(key.with_suffix('.pub')).decode().split()
    assert len(public) in (2, 3) and public[0] == 'ssh-ed25519', 'SUCCESSOR_PARTIAL_PUBLIC_KEY'
    base64.b64decode(public[1], validate=True)
    return 'restrict,command="'+str(PYTHON)+' -I -B '+str(root/role/'entry.py')+'" '+' '.join(public)


def successor_partial_additions(root, participant):
    roles = [participant]+(['chat'] if participant == 'NL1' else [])
    return ('\n'.join(successor_partial_line(root, role) for role in roles)+'\n').encode()


def successor_partial_read(root, retirement_root, stage_source, budget):
    assert not retirement_root.exists(), 'SUCCESSOR_KEYS_MUST_PRECEDE_OLD_PINNING'
    expected_names = {'stage-intent.json', 'register-key', 'register-key.pub', 'chat-key', 'chat-key.pub',
                      *native.NODES, 'chat', *(role+'-authorized-keys.before' for role in native.NODES)}
    assert {path.name for path in root.iterdir()} == expected_names, 'SUCCESSOR_PARTIAL_EXACT_PREPLAN_STATE'
    assert stage_source['sha256'] == SUCCESSOR_PREPLAN_SOURCE, 'SUCCESSOR_PARTIAL_SOURCE_GENERATION'
    successor.pinned(stage_source)
    intent = read(root/'stage-intent.json')
    assert set(intent) == {'source_sha256', 'old_retirement_root', 'login_sessions'} and \
        intent['source_sha256'] == stage_source['sha256'] and intent['old_retirement_root'] == str(retirement_root), 'SUCCESSOR_PARTIAL_INTENT'
    drained = intent['login_sessions']
    assert set(drained) == {'observed_at', 'attempts', 'waited_seconds', 'sessions'} and drained['sessions'] == [] and \
        type(drained['attempts']) is int and drained['attempts'] > 0 and \
        0 <= drained['waited_seconds'] < 10 and 0 < drained['observed_at'] <= time.time(), 'SUCCESSOR_PARTIAL_DRAIN_INTENT'
    files = {}
    for path in root.iterdir():
        if path.name not in (*native.NODES, 'chat'):
            files[str(path)] = file_pin(path)
    for name in ('register-key', 'chat-key'):
        key = root/name
        assert key.stat().st_mode & 0o777 == 0o600, 'SUCCESSOR_PARTIAL_PRIVATE_KEY_MODE'
        public = http.command('/usr/bin/ssh-keygen', '-y', '-P', '', '-f', str(key), budget=budget).split()
        assert len(public) >= 2 and public[0] == 'ssh-ed25519' and \
            public[:2] == http.read(key.with_suffix('.pub')).decode().split()[:2], 'SUCCESSOR_PARTIAL_PRIVATE_PUBLIC_PAIR'
    for participant in native.NODES:
        original = http.read(root/(participant+'-authorized-keys.before'))
        additions = successor_partial_additions(root, participant)
        assert all(line not in original.splitlines() for line in additions.splitlines()), 'SUCCESSOR_PARTIAL_BASELINE_ALREADY_APPENDED'
        assert http.read(ROOT/participant/'authorized_keys') == original+additions, 'SUCCESSOR_PARTIAL_AUTHORIZED_KEYS_CHANGED'
    entries = {}
    for role in (*native.NODES, 'chat'):
        directory = cohort.secure_directory(root/role)
        assert {path.name for path in directory.iterdir()} == {'native.py', 'binding.json', 'policy.json'} | \
            (set() if role == 'chat' else {'paid.pyz'}), 'SUCCESSOR_PARTIAL_ENDPOINT_STATE'
        files.update({str(path): file_pin(path) for path in directory.iterdir()})
        source = pin(directory/'native.py')
        paid = None if role == 'chat' else pin(directory/'paid.pyz')
        physical = capture_mailbox.ROOT/'accept_membership.py' if role == 'chat' else ROOT/role/'awg/awg-gateway.py'
        assert http.digest(http.read(physical)) == source['sha256'], 'SUCCESSOR_PARTIAL_ORIGINAL_CHANGED'
        if role == 'chat':
            assert source['sha256'] == capture_mailbox.NATIVE, 'SUCCESSOR_PARTIAL_NATIVE_GENERATION'
        else:
            assert (source['sha256'], paid['sha256']) == successor.RECEIVERS[role] and \
                http.digest(http.read(ROOT/role/'awg/paid-transport.pyz')) == paid['sha256'], 'SUCCESSOR_PARTIAL_NATIVE_GENERATION'
        participant = 'NL1' if role == 'chat' else role
        line = successor_partial_line(root, role)
        public = base64.b64decode(line.split(' ssh-ed25519 ', 1)[1].split()[0], validate=True)
        entries[role] = dict(kind='chat-sync' if role == 'chat' else 'awg-register', entrypoint=str(directory/'entry.py'),
            native=source, paid=paid, binding=pin(directory/'binding.json'), policy=pin(directory/'policy.json'),
            gate=str(directory/'gate'), old_gate=str(retirement_root/('entry-'+role)/'gate'),
            old_entrypoint=str(capture_mailbox.ROOT/'accept_membership.py' if role == 'chat' else native.CANONICAL/'awg-gateway.py'),
            key=dict(pin(ROOT/participant/'authorized_keys'), line_sha256=http.digest(line.encode()),
                fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(public).digest()).decode().rstrip('=')), view=None,
            route=dict(host='10.254.93.'+str(native.NODES[participant][1]), port=22, user='root',
                identity=pin(root/('chat-key' if role == 'chat' else 'register-key')), known_hosts=pin(ROOT/'known_hosts'),
                command='chat-sync' if role == 'chat' else 'register'))
    units = {role: successor_partial_unit(root, role, budget) for role in native.NODES}
    for role, item in entries.items():
        item['view'] = units['NL1' if role == 'chat' else role]['namespace']
    plan = dict(schema=successor.SCHEMA, root=str(root), source_sha256=sha(successor.__file__),
        machine_id=cohort.MACHINE.read_text().strip(), boot_id=cohort.BOOT.read_text().strip(),
        python=pin(PYTHON), dependencies=successor.dependencies(), endpoints=entries)
    assert file_pin(Path(successor.__file__))['sha256'] == plan['source_sha256'], 'SUCCESSOR_PARTIAL_PRODUCER_SOURCE'
    successor.pinned(plan['python'])
    for role, item in entries.items():
        with successor.entered(item['view']):
            successor.endpoint_read(plan, role, installed=False)
    budget.remaining()
    return dict(plan=plan, stage_source=stage_source, original_intent=pin(root/'stage-intent.json'), files=files, units=units)


def resume_successor(root, retirement_root, *, stage_source):
    root = guarded(Path(root))
    retirement_root = Path(retirement_root)
    budget = http.Budget(time.time()+30)
    before = successor_partial_read(root, retirement_root, stage_source, budget)
    drained = wait_for_no_login_sessions(seconds=min(10, budget.remaining()))
    after = successor_partial_read(root, retirement_root, stage_source, budget)
    assert before == after, 'SUCCESSOR_PARTIAL_CHANGED_DURING_RECOVERY'
    budget.remaining()
    save(root/'preplan-recovery-intent.json', dict(source_sha256=sha(__file__), preserved=before, login_sessions=drained,
        scope='EXACT_PREPLAN_METADATA_REFUSAL_NO_KEY_OR_UNIT_REPLAY'))
    budget.remaining()
    result = finish_successor(root, before['plan'])
    budget.remaining()
    save(root/'preplan-recovery-result.json', dict(result='INACTIVE', prepared=pin(root/'prepared.json'),
        staged=pin(root/'staged.json'), intent=pin(root/'preplan-recovery-intent.json')))
    budget.remaining()
    return result


def common(operation, manifest, expires, source, step, config):
    identity = dict(machine_id=cohort.MACHINE.read_text().strip(), boot_id=cohort.BOOT.read_text().strip())
    return dict(schema=cohort.SCHEMA, operation=operation, manifest_sha256=manifest, expires_at=expires,
        source_sha256=sha(source), participants={role: dict(identity) for role in ('OWNER', 'RU', 'NL1', 'NL2')},
        steps={step: dict(config, source_sha256=sha(source))})


def component(root, kind, value, *, unprepared=False, **extra):
    target = root/kind
    path = root/(kind+'-plan.json') if unprepared else target/'plan.json'
    if not unprepared:
        target.mkdir(mode=0o700)
    expected = save(path, value)
    result = dict(kind=kind, root=str(target), plan_sha256=expected, **extra)
    if unprepared:
        result['plan_path'] = str(path)
    return result


def static_plan(root, readiness, operation, manifest, expires):
    files, parents = {}, {}
    for name, checksum in (static.SOURCES | static.ALTERNATE_SOURCES).items():
        path = static.BASE/name
        before = static.metadata(path.lstat())
        files[name] = dict(path=str(path), sha256=checksum, before=before,
            after=static.CLOSED_METADATA if static.legacy_metadata(name) else before)
        for parent in path.parents:
            info = parent.lstat()
            parents[str(parent)] = dict(before=static.metadata(info), after=dict(uid=0, gid=1000, mode=0o755)
                if parent == static.BASE else static.metadata(info), device=info.st_dev, inode=info.st_ino)
    value = dict(schema='fc-mesh-static-close-plan-v3', operation=operation, participant='RU',
        manifest_sha256=manifest, source_sha256=sha(static.__file__), expires_at=expires, files=files, parents=parents,
        http_retirement=dict(readiness['http'], source_sha256=sha(http.__file__)))
    path = root/'static-plan.json'
    checksum = save(path, value)
    static.prepare(root/'static', path, checksum)
    return dict(kind='static', root=str(root/'static'), plan_sha256=checksum)


def cohort_plan(root, readiness, operation, manifest, expires):
    extra = readiness['extra']
    files = [dict(file_pin(path), kind='python' if path.endswith('.py') else 'config') for path in extra['files']]
    units = {name: cohort.unit_read(name, http.Budget(expires)) for name in sorted(cohort.UNIT_NAMES)}
    runtime = [file_pin(path) for path in extra['runtime']]
    for unit_value in units.values():
        runtime.extend(file_pin(path) for path in [unit_value['FragmentPath'], *unit_value['DropInPaths'].split()])
    state = Path(extra['state'])
    config = dict(participant='RU', files=files, runtime=runtime, units=units, processes=[],
        renewal=[dict(config=str(RENEWAL/'node-fleet.json'), config_sha256=sha(RENEWAL/'node-fleet.json'),
            state=str(state), pins={'.': inode(state), 'operation.lock': inode(state/'operation.lock')})])
    config['processes'] = cohort.census(config, http.Budget(expires))
    probe = read(extra['serialized_probe']['path'])
    assert sha(extra['serialized_probe']['path']) == extra['serialized_probe']['sha256']
    holder = receiver.process_read(read(root/'holder-ready.json')['pid'])
    expected_processes = {item['pid']: item for item in (probe['process'], holder)}
    if any(item['pid'] == os.getpid() for item in config['processes']):
        expected_processes[os.getpid()] = receiver.process_read(os.getpid())
    assert {item['pid'] for item in config['processes']} == set(expected_processes), 'EXPLICIT_FIXTURE_PROCESSES_ONLY'
    for process in config['processes']:
        receiver.process_matches(process, expected_processes[process['pid']])
    value = common(operation, manifest, expires, cohort.__file__, 'cohort', config)
    return component(root, 'cohort', value)


def key_binding(role):
    mailbox = role == 'chat'
    path = ROOT/('NL1' if mailbox else role)/'authorized_keys'
    lines = path.read_text().splitlines()
    command = ('/usr/bin/python3 -B '+str(capture_mailbox.ROOT/'accept_membership.py') if mailbox else
               '/usr/bin/python3 '+str(native.CANONICAL/'awg-gateway.py')+' register')
    public = (ROOT/('chat-client.pub' if mailbox else 'client.pub')).read_text().split()[:2]
    assert len(public) == 2 and public[0] == 'ssh-ed25519'
    selected = [line for line in lines if line.startswith('restrict,command="'+command+'" ssh-ed25519 ') and
                line.split(' ssh-ed25519 ', 1)[1].split()[0] == public[1]]
    assert len(selected) == 1, 'FIXTURE_EXPLICIT_FORCED_KEY'
    line = selected[0]
    encoded = line.split(' ssh-ed25519 ', 1)[1].split()[0]
    fingerprint = 'SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(encoded)).digest()).decode().rstrip('=')
    return dict(pin(path), line_sha256=http.digest(line.encode()), fingerprint=fingerprint)


def receiver_plans(root, readiness, entries, sessions, operation, manifest, expires):
    results = {}
    for role in (*native.NODES, 'chat'):
        directory = root/role
        directory.mkdir(mode=0o700)
        binding = readiness['namespaces']['NL1' if role == 'chat' else role]
        with view(binding):
            selected = []
            if role != 'chat':
                name = readiness['legacy'][role]
                properties = receiver.unit_read(name, http.Budget(expires))
                group = receiver.group_read(properties['ControlGroup'], http.Budget(expires))
                value = dict(schema='fc-mesh-legacy-local-plan-v1', operation=operation, participant=role,
                    manifest_sha256=manifest, source_sha256=sha(receiver.__file__), entrypoint_plan=entries[role],
                    unit=name, processes=group['processes'], expires_at=expires, term_after=expires,
                    termination='wait-only')
                selected.append(component(directory, 'receiver', value, unprepared=True))
            value = dict(schema=ssh.MAILBOX_SCHEMA if role == 'chat' else 'fc-mesh-ssh-retirement-plan-v1',
                operation=operation, participant='NL1' if role == 'chat' else role, manifest_sha256=manifest,
                source_sha256=sha(ssh.__file__), entrypoint_plan=entries[role], expires_at=expires,
                principal='root', authorized_key=key_binding(role),
                clock_anchor=readiness['clock_anchor'],
                journal='/var/log/journal/'+cohort.MACHINE.read_text().strip()+'/system.journal',
                sshd={key: file_pin(SSH_SESSION_EXECUTABLE)[key] for key in ('path', 'sha256')}, sessions=sessions[role])
            selected.append(component(directory, 'mailbox' if role == 'chat' else 'ssh', value, unprepared=True))
            results[role] = selected
    return results


def witness(root, role, operation, manifest, expires):
    directory = root/('jobs-'+role)
    units = [native.names(role)[name] for name in ('awg', 'tcp')]
    arguments = [str(PYTHON), '-B', '-m', 'scripts.mesh_receiver_jobs', '--root', str(directory),
        '--operation', operation, '--manifest-sha256', manifest, '--expires-at', str(expires)]
    for name in units:
        arguments += ['--unit', name]
    service = 'fc-mesh-transfer-jobs-'+role.lower()+'.service'
    assert all(not any(character.isspace() for character in argument) for argument in arguments)
    unit(service, '[Service]\nType=exec\nExecStart='+' '.join(arguments)+'\nWorkingDirectory='+str(REPO)+
        '\nRestart=no\nNoNewPrivileges=yes\nProtectControlGroups=yes\n')
    native.call('systemctl', 'daemon-reload')
    native.call('systemctl', 'start', service)
    wait(lambda: (directory/'ready.json').exists())
    process = receiver.process_read(int(native.process(service)['MainPID']))
    return dict(root=str(directory), units=units, process=process,
        runtime=[file_pin(PYTHON), file_pin(jobs.__file__), file_pin(Path('/etc/systemd/system')/service)])


def gate_binding(entry, operation, manifest):
    value = read(entry['path'])
    policy = read(value['policy']['path'])
    gate = Gate(policy['capture_gate'])
    marker = dict(schema=1, generation=policy['generation'], operation=operation,
        manifest_sha256=manifest, policy_sha256=value['policy']['sha256'])
    expected = http.digest(json.dumps(marker, sort_keys=True).encode()+b'\n')
    return dict(path=str(gate.directory), pins={name: list(value) for name, value in gate.pins.items()},
                closed_sha256=expected)


def readback_bindings(role, expected, expires):
    units = native.names(role)
    result = {}
    for name, unit_name in (('awg', units['awg']), ('xray', units['tcp'])):
        properties = receiver.unit_read(unit_name, http.Budget(expires))
        executable = native.CANONICAL/'awg' if name == 'awg' else static.BASE/'friends-tcp/xray'
        runtime = [file_pin(path) for path in (PYTHON, native.CANONICAL/'awg-gateway.py',
            native.CANONICAL/'fc-mesh-retained-awg-gateway.py', native.CANONICAL/'paid-transport.pyz',
            native.CANONICAL/'transport-enforcement.json', ROOT/role/'systemctl', Path(properties['FragmentPath']))]
        result[name] = dict(unit=unit_name, properties=properties,
            process=receiver.process_read(int(properties['MainPID'])), executable=file_pin(executable),
            expected_sha256=http.digest(cohort.canonical(expected[name])),
            witnessed_restart=dict(profile=closure.engine_profile(unit_name, http.Budget(expires)), files=runtime))
        if name == 'awg':
            result[name]['interface'] = 'fcopen31'
    return result


def watch_binding(role, expires):
    name = native.names(role)['watch']
    properties = receiver.unit_read(name, http.Budget(expires))
    health = dict(line.split('=', 1) for line in http.command('/usr/bin/systemctl', 'show', name,
        '-p', 'Result,ExecMainStatus,NRestarts', budget=http.Budget(expires)).splitlines())
    return dict(unit=name, properties=properties, process=receiver.process_read(int(properties['MainPID'])),
        health=health, runtime=[file_pin(PYTHON), file_pin(native.CANONICAL/'awg-gateway.py'),
        file_pin(native.CANONICAL/'fc-mesh-retained-awg-gateway.py'), file_pin(native.CANONICAL/'paid-transport.pyz'),
        file_pin(Path(properties['FragmentPath']))])


def proof_plan(root, role, config, operation, manifest, expires):
    config['source_sha256'] = sha(closure.__file__)
    config['effective_bindings_sha256'] = http.digest(cohort.canonical(config))
    value = common(operation, manifest, expires, closure.__file__, 'closure', config)
    directory = root/('proof-'+role)
    directory.mkdir(mode=0o700)
    checksum = save(directory/'plan.json', value)
    binding = dict(path=str(directory/'proof.json'), sha256=None, source_sha256=sha(closure.__file__),
        schema='fc-mesh-retirement-closure-v1', fence_id=config['fence_id'],
        effective_bindings_sha256=config['effective_bindings_sha256'])
    return dict(root=str(directory), plan_sha256=checksum), binding


def validate_late_inputs(root):
    value = read(root/'late-inputs.json')
    assert set(value) == {'requests', 'expected', 'required_successful_units'}
    assert set(value['requests']) == set(value['expected']) == {*native.NODES, 'chat'}
    for role in native.NODES:
        request = value['requests'][role]
        assert set(request) == {'device', 'public_key', 'tcp_id', 'paid'}
        assert request['paid']['node'] == native.NODES[role][0]
        assert request['public_key'] in value['expected'][role]['awg']
        assert request['device']+'@family.test' in value['expected'][role]['xray']
        assert len(value['required_successful_units'][role]) > 0
        assert set(value['required_successful_units'][role]) <= {native.names(role)[name] for name in ('awg', 'tcp')}
    assert value['expected']['chat']['members.json'] == value['requests']['chat']
    for name in ('settings.json', 'bootstrap.json'):
        assert value['expected']['chat'][name] == read(capture_mailbox.ROOT/name)
    return value


def build(root, operation, manifest_sha256, expires_at):
    root = guarded(root)
    readiness = read(root/'readiness.json')
    assert readiness['source_sha256'] == sha(__file__)
    assert readiness['operation'] == operation, 'BUILD_PREPARATION_OPERATION'
    http.Budget(expires_at).remaining()
    assert not (root/'build-intent.json').exists(), 'RETAIN_PARTIAL_BUILD_DO_NOT_RELAUNCH_SENDERS'
    late = validate_late_inputs(root)
    chat_attempt = staged_chat_read(root, late['requests']['chat']['sequence'], http.Budget(expires_at))
    paid_attempt = staged_paid_read(root, operation, manifest_sha256, expires_at, late=late)
    save(root/'build-intent.json', dict(operation=operation, manifest_sha256=manifest_sha256,
        expires_at=expires_at, inputs_sha256=sha(root/'late-inputs.json'), chat_attempt=chat_attempt,
        paid_attempt=pin(root/'paid-sender-staged.json')))
    witnesses = paid_attempt['witnesses']
    continuity = read(root/'paid-witnesses-ready.json')['continuity']
    save(root/'chat-witness-continuity.json', dict(chat_attempt=chat_attempt, observations=continuity,
        witnesses={role: pin(Path(value['root'])/'ready.json') for role, value in witnesses.items()},
        source=paid_attempt['witnesses_receipt'],
        result='LIVE_NATIVE_MANUAL_LOCK_HELD_THROUGH_JOB_WITNESS_START', observed_at=time.time()))
    sessions = wait(sessions_read)
    manual_chat_lock(root, chat_attempt['held_lock'])
    chat_staged = read(root/'chat-sender-staged.json')
    assert chat_staged['operation'] == operation, 'CHAT_RETIREMENT_OPERATION_CHANGED'
    for observation in chat_staged['sender_sessions']:
        target = observation['target']
        binding = chat_staged['enrollments'][target['session']]
        assert binding == observation['enrollment'], 'CHAT_ENROLLMENT_RECEIPT_CHANGED'
        observed = ssh.enrollment_current(binding, operation, http.Budget(expires_at))
        selected = [index for index, item in enumerate(sessions['chat'])
                    if item['session'] == target['session'] and item['receiver']['pid'] == target['receiver']['pid']]
        assert len(selected) == 1, 'LIVE_SOURCE_CHAT_PAM_OMITTED'
        receiver.process_matches(sessions['chat'][selected[0]]['receiver'], observed['receiver'])
        sessions['chat'][selected[0]] = dict(target, enrollment=binding)
    entries = {role: stage_entry(root, role, readiness['namespaces']['NL1' if role == 'chat' else role], operation)
               for role in (*native.NODES, 'chat')}
    components = receiver_plans(root, readiness, entries, sessions, operation, manifest_sha256, expires_at)
    sender_item = dict(kind='sender', root=str(root/'sender'), runtime_contract=pin(ROOT/'sender-runtime-contract.json'))
    with closure.component_runtime(sender_item):
        sender_item['plan_sha256'] = sender.prepare(root/'sender', operation, manifest_sha256, expires_at)['plan_sha256']
    static_item = static_plan(root, readiness, operation, manifest_sha256, expires_at)
    cohort_item = cohort_plan(root, readiness, operation, manifest_sha256, expires_at)
    live = {'http': dict(readiness['http'], retirement_sha256=sha(http.__file__),
                        static_close={key: static_item[key] for key in ('root', 'plan_sha256')})}
    bindings = {'http': dict(path=str(root/'http-proof.json'), sha256=None,
        source_sha256=sha(http_proof.__file__), schema='fc-mesh-http-retirement-proof-v1',
        retirement_plan_sha256=readiness['http']['plan_sha256'], unit=HTTP_UNIT)}
    for role in (*native.NODES, 'chat'):
        namespace_binding = readiness['namespaces']['NL1' if role == 'chat' else role]
        with view(namespace_binding):
            if role == 'chat':
                effects = dict(mailbox=dict(root=str(capture_mailbox.ROOT), lock=inode(capture_mailbox.ROOT/'.members.lock'),
                    expected_sha256=http.digest(cohort.canonical(late['expected'][role]))))
                watcher, paid = None, None
            else:
                effects = readback_bindings(role, late['expected'][role], expires_at)
                watcher = dict(witnesses[role], required_successful_units=late['required_successful_units'][role])
                paid = watch_binding(role, expires_at)
            configuration = dict(role=role, fence_id=operation+':'+role, components=components[role],
                gates=[gate_binding(entries[role], operation, manifest_sha256)], witness=watcher,
                readbacks=effects, paid_watch=paid)
            live[role], bindings[role] = proof_plan(root, role, configuration, operation, manifest_sha256, expires_at)
            live[role]['namespace'] = namespace_binding
    downstream = {role: dict(bindings[role], producer=live[role]) for role in (*native.NODES, 'chat')}
    configuration = dict(role='cohort', fence_id=operation+':cohort', components=[static_item, sender_item, cohort_item],
        gates=[], witness=None, readbacks={}, paid_watch=None, downstream=downstream)
    live['cohort'], bindings['cohort'] = proof_plan(root, 'cohort', configuration, operation, manifest_sha256, expires_at)
    sequence = [dict(kind='proof', action='prepare', **live[role]) for role in ('cohort', *native.NODES, 'chat')]
    sequence += [dict(cohort_item, action='prepare'), dict(cohort_item, action='fence'), dict(sender_item, action='fence'),
                 dict(kind='http', action='retire', **readiness['http']), dict(static_item, action='close')]
    prepared = []
    for role in (*native.NODES, 'chat'):
        namespace_binding = readiness['namespaces']['NL1' if role == 'chat' else role]
        sequence.append(dict(components[role][0], action='fence', namespace=namespace_binding))
        for item in components[role]:
            sequence.append(dict(item, action='prepare', namespace=namespace_binding))
            prepared.append(str(Path(item['root'])/'prepared.json'))
    for role in (*native.NODES, 'chat'):
        namespace_binding = readiness['namespaces']['NL1' if role == 'chat' else role]
        sequence += [dict(item, action='retire', namespace=namespace_binding) for item in components[role]]
    sequence += [dict(sender_item, action='settle'), dict(cohort_item, action='settle')]
    sequence += [dict(kind='proof', action='attest', **live[role]) for role in (*native.NODES, 'chat', 'cohort')]
    save(root/'release.json', dict(operation=operation, manifest_sha256=manifest_sha256, expires_at=expires_at,
        prepared=prepared, inputs_sha256=sha(root/'late-inputs.json')))
    value = common(operation, manifest_sha256, expires_at, closure.__file__, 'finalize', {})
    result = {key: value[key] for key in ('operation', 'manifest_sha256', 'expires_at', 'source_sha256', 'participants')}
    result.update(root=str(root), proof_bindings=bindings, live=live, sequence=sequence,
        paid_attempt=pin(root/'paid-sender-staged.json'),
        retained_configs={path: str(Path(cohort_item['root'])/'originals'/http.digest(path.encode()))
                          for path in readiness['extra']['files'] if path.endswith('.json')},
        result='COMPONENT_PLANS_BUILT_NOT_CLOSED')
    save(root/'build.json', result)
    return result


def bind_capture(result, template, output):
    root = guarded(Path(result['root']))
    assert read(root/'build.json') == result
    template = Path(template['path'] if isinstance(template, dict) else template)
    candidate = read(template)
    assert candidate['proofs'] == result['proof_bindings']
    assert all(candidate[key] == result[key] for key in ('operation', 'manifest_sha256', 'expires_at'))
    directory = root/'finalizer'
    directory.mkdir(mode=0o700)
    configuration = dict(participant='RU', template=pin(template), output=str(output),
        proofs={role: dict(path=binding['path']) for role, binding in result['proof_bindings'].items()},
        live=result['live'], sequence=result['sequence'])
    value = common(result['operation'], result['manifest_sha256'], result['expires_at'], closure.__file__,
                   'finalize', configuration)
    path = directory/'plan.json'
    checksum = save(path, value)
    arguments = ['--root', str(directory), '--plan', str(path), '--plan-sha256', checksum]
    prefix = [str(PYTHON), '-I', str(Path(closure.__file__).resolve())]
    return dict(path=str(path), sha256=checksum, root=str(directory),
        run=prefix+['run']+arguments, status=prefix+['status']+arguments, live_status=prefix+['live-status']+arguments)


def test_native_only_guard_and_explicit_release_protocol():
    import pytest
    assert REPO == Path(__file__).resolve().parents[2]
    assert HTTP_UNIT == 'fc-mesh-http-retirement-installed.service'
    with pytest.raises(AssertionError):
        guarded(Path('/var/lib/not-the-qualified-fixture'))


def holder_test_inputs(tmp_path, monkeypatch, child_source):
    monkeypatch.setitem(globals(), 'guarded', lambda root: root)
    monkeypatch.setitem(globals(), 'ssh_argv', lambda role: [sys.executable, '-c', child_source])
    for name in ['legacy-'+role for role in native.NODES]+['ssh-'+role for role in (*native.NODES, 'chat')]:
        os.mkfifo(tmp_path/(name+'.fifo'), 0o600)
    return tmp_path


def test_holder_fifo_delivers_valid_json_after_explicit_release(tmp_path, monkeypatch):
    root = holder_test_inputs(tmp_path, monkeypatch,
        'import sys,json;value=json.load(sys.stdin);print(json.dumps(value,sort_keys=True))')
    requests = {role: dict(role=role, value='actual-fifo-bytes') for role in (*native.NODES, 'chat')}
    save(root/'late-inputs.json', dict(requests=requests))
    release = dict(operation='fifo-real-input-test', manifest_sha256='a'*64, expires_at=time.time()+30,
                   prepared=[], inputs_sha256=sha(root/'late-inputs.json'))
    save(root/'release.json', release)
    save(root/'release-authorized.json', dict(operation=release['operation'], manifest_sha256='a'*64,
        release_sha256=sha(root/'release.json')))
    hold(root)
    assert not (root/'holder-refused.json').exists()
    receipt = read(root/'input-release-result.json')
    assert receipt['result'] == 'OWNED_STDIN_EOF'
    assert all(value == 0 for value in receipt['returncodes'].values())
    for role, value in requests.items():
        assert json.loads((root/('ssh-'+role+'.out')).read_bytes()) == value


def test_holder_records_child_exit_before_refusing(tmp_path, monkeypatch):
    import pytest
    root = holder_test_inputs(tmp_path, monkeypatch, 'raise SystemExit(23)')
    with pytest.raises(RuntimeError, match='HELD_NATIVE_SSH_EXITED'):
        hold(root)
    receipt = read(root/'holder-refused.json')
    assert receipt['released'] is False
    assert any(value['returncode'] == 23 for value in receipt['children'].values())
    assert all(value['holder_stdin']['inode'] > 0 for value in receipt['children'].values())


def test_old_key_selection_excludes_new_successor_and_maintenance(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), 'ROOT', tmp_path)
    public = base64.b64encode(b'old-client-fixture').decode()
    native.write(tmp_path/'client.pub', 'ssh-ed25519 '+public+'\n')
    path = tmp_path/'RU/authorized_keys'
    command = '/usr/bin/python3 '+str(native.CANONICAL/'awg-gateway.py')+' register'
    line = 'restrict,command="'+command+'" ssh-ed25519 '+public
    native.write(path, line+'\nrestrict,command="/new/entry.py" ssh-ed25519 '+public+'\n'+
                 'restrict,command="/new/maintenance.py" ssh-ed25519 '+public+'\n')
    result = key_binding('RU')
    assert result['line_sha256'] == http.digest(line.encode())
    assert result['sha256'] == sha(path)


def test_successor_waits_for_actual_empty_login_census(monkeypatch):
    clock = [0.0]
    responses = [[dict(session='c1', state='closing')], [dict(session='c1', state='online')], []]
    calls = []
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(time, 'sleep', lambda delay: clock.__setitem__(0, clock[0]+delay))
    def run(arguments, **options):
        calls.append((arguments, options))
        return subprocess.CompletedProcess(arguments, 0, json.dumps(responses.pop(0)).encode(), b'')
    monkeypatch.setattr(subprocess, 'run', run)
    observed = wait_for_no_login_sessions()
    assert observed['attempts'] == 3 and observed['sessions'] == []
    assert observed['waited_seconds'] == .2
    assert all(arguments == ['loginctl', 'list-sessions', '--json=short'] and options['check'] is True
               and 0 < options['timeout'] <= 10 for arguments, options in calls)


def test_successor_live_sessions_timeout_before_first_mutation(tmp_path, monkeypatch):
    import pytest
    root = tmp_path/'successor'
    clock = [0.0]
    monkeypatch.setitem(globals(), 'guarded', lambda path: path)
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(time, 'sleep', lambda delay: clock.__setitem__(0, clock[0]+delay))
    monkeypatch.setattr(subprocess, 'run', lambda arguments, **options:
        subprocess.CompletedProcess(arguments, 0, b'[{"session":"c1","state":"closing"}]', b''))
    with pytest.raises(RuntimeError, match='LIVE_SSH_SESSIONS_REFUSE_RESTART'):
        stage_successor(root, tmp_path/'retirement')
    assert clock[0] == 10 and not root.exists()


def test_successor_rejects_late_empty_login_census(monkeypatch):
    import pytest
    clock = [0.0]
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    def run(arguments, **options):
        clock[0] += options['timeout']
        return subprocess.CompletedProcess(arguments, 0, b'[]', b'')
    monkeypatch.setattr(subprocess, 'run', run)
    with pytest.raises(RuntimeError, match='LIVE_SSH_SESSIONS_REFUSE_RESTART'):
        wait_for_no_login_sessions()


def test_successor_rejects_unknown_login_census(monkeypatch):
    import pytest
    for raw in (b'{}', b'null', b'false', b'""'):
        monkeypatch.setattr(subprocess, 'run', lambda arguments, **options:
            subprocess.CompletedProcess(arguments, 0, raw, b''))
        with pytest.raises(AssertionError, match='LOGIN_SESSION_CENSUS_INVALID'):
            wait_for_no_login_sessions()


def test_successor_propagates_login_census_failure(monkeypatch):
    import pytest
    for error in (subprocess.TimeoutExpired('loginctl', 10), subprocess.CalledProcessError(1, 'loginctl')):
        def run(arguments, **options):
            raise error
        monkeypatch.setattr(subprocess, 'run', run)
        with pytest.raises(type(error)):
            wait_for_no_login_sessions()


def successor_partial_test_inputs(tmp_path, monkeypatch):
    from contextlib import nullcontext
    root = tmp_path/'successor'
    root.mkdir(mode=0o700)
    retirement_root = tmp_path/'retirement'
    native_root = tmp_path/'native'
    native_root.mkdir(mode=0o700)
    mailbox = tmp_path/'mailbox'
    mailbox.mkdir(mode=0o700)
    source = tmp_path/'original-builder.py'
    native.write(source, 'retained original fixture bytes')
    stage_source = pin(source)
    native.write(tmp_path/'machine-id', 'a'*32)
    monkeypatch.setattr(cohort, 'MACHINE', tmp_path/'machine-id')
    monkeypatch.setattr(successor, 'MACHINE', tmp_path/'machine-id')
    monkeypatch.setitem(globals(), 'SUCCESSOR_PREPLAN_SOURCE', stage_source['sha256'])
    monkeypatch.setitem(globals(), 'ROOT', native_root)
    monkeypatch.setitem(globals(), 'PYTHON', Path(sys.executable).resolve())
    monkeypatch.setitem(globals(), 'guarded', lambda path: cohort.secure_directory(path))
    monkeypatch.setattr(capture_mailbox, 'ROOT', mailbox)
    monkeypatch.setattr(capture_mailbox, 'IMPORTS', ())
    monkeypatch.setattr(successor, 'dependencies', lambda: [])
    monkeypatch.setattr(successor, 'entered', lambda binding: nullcontext())
    monkeypatch.setattr(static, 'BASE', tmp_path/'apps')
    native.write(static.BASE/'friends-access/chat-node.json', dict(host='10.254.93.12'))
    save(root/'stage-intent.json', dict(source_sha256=stage_source['sha256'], old_retirement_root=str(retirement_root),
        login_sessions=dict(observed_at=time.time(), attempts=1, waited_seconds=0, sessions=[])))
    native.write(native_root/'known_hosts', 'synthetic strict host binding\n')
    public = 'ssh-ed25519 '+base64.b64encode(b'fixture-public-key').decode()
    for name in ('register-key', 'chat-key'):
        native.write(root/name, 'synthetic private key for '+name)
        native.write(root/(name+'.pub'), public+' fixture\n', 0o644)
    originals = {}
    for role in (*native.NODES, 'chat'):
        directory = root/role
        directory.mkdir(mode=0o700)
        raw = ('fixture native '+role).encode()
        native.write(directory/'native.py', raw)
        if role == 'chat':
            native.write(mailbox/'accept_membership.py', raw)
            monkeypatch.setattr(capture_mailbox, 'NATIVE', sha(directory/'native.py'))
            binding = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=str(directory/'gate'),
                native=pin(directory/'native.py'), python=pin(PYTHON), imports=[])
        else:
            native.write(native_root/role/'awg/awg-gateway.py', raw)
            native.write(directory/'paid.pyz', 'fixture paid '+role)
            native.write(native_root/role/'awg/paid-transport.pyz', (directory/'paid.pyz').read_bytes())
            originals[role] = (sha(directory/'native.py'), sha(directory/'paid.pyz'))
            binding = dict(schema=1, kind='awg-register', capture_gate=str(directory/'gate'),
                entry_path=str(directory/'native.py'), entry_sha256=sha(directory/'native.py'),
                libraries=[pin(directory/'paid.pyz')])
        save(directory/'binding.json', binding)
        save(directory/'policy.json', dict(schema=1, generation='successor-'+role.lower(), capture_gate=str(directory/'gate')))
    monkeypatch.setattr(successor, 'RECEIVERS', originals)
    for role in native.NODES:
        native.write(root/(role+'-authorized-keys.before'), 'retained old and maintenance keys\n')
        native.write(native_root/role/'authorized_keys', (root/(role+'-authorized-keys.before')).read_bytes()+
                     successor_partial_additions(root, role))
    def command(*arguments, **options):
        assert arguments[:4] == ('/usr/bin/ssh-keygen', '-y', '-P', '')
        return public+'\n'
    monkeypatch.setattr(http, 'command', command)
    monkeypatch.setitem(globals(), 'successor_partial_unit', lambda root, participant, budget:
                        dict(unit=dict(MainPID='123'), process=dict(pid=123), namespace=None, files={}))
    monkeypatch.setitem(globals(), 'wait_for_no_login_sessions', lambda **options:
                        dict(observed_at=time.time(), attempts=1, waited_seconds=0, sessions=[]))
    return root, retirement_root, stage_source


def test_successor_exact_partial_recovery_only_prepares_inactive(tmp_path, monkeypatch):
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    retained = {str(path): path.read_bytes() for path in root.rglob('*') if path.is_file()}
    keys = {role: (ROOT/role/'authorized_keys').read_bytes() for role in native.NODES}
    def refuse(*arguments, **options):
        raise AssertionError('NO_NATIVE_KEY_OR_UNIT_COMMAND_REPLAY')
    monkeypatch.setattr(native, 'call', refuse)
    result = resume_successor(root, retirement_root, stage_source=stage_source)
    assert result['prepared']['result'] == 'INACTIVE'
    assert read(root/'preplan-recovery-result.json')['result'] == 'INACTIVE'
    assert all(Path(path).read_bytes() == raw for path, raw in retained.items())
    assert all((ROOT/role/'authorized_keys').read_bytes() == raw for role, raw in keys.items())
    assert not (root/'active.json').exists() and not retirement_root.exists()


def test_successor_partial_recovery_rejects_any_prepare_or_unknown_artifact(tmp_path, monkeypatch):
    import pytest
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    for name in ('plan.json', 'prepare-intent.json', 'preplan-recovery-intent.json', 'active.json', 'unexpected'):
        path = root/name
        native.write(path, '{}')
        with pytest.raises(AssertionError, match='SUCCESSOR_PARTIAL_EXACT_PREPLAN_STATE'):
            resume_successor(root, retirement_root, stage_source=stage_source)
        path.unlink()
    (root/'RU/gate').mkdir()
    with pytest.raises(AssertionError, match='SUCCESSOR_PARTIAL_ENDPOINT_STATE'):
        resume_successor(root, retirement_root, stage_source=stage_source)
    assert not (root/'preplan-recovery-intent.json').exists()


def test_successor_partial_recovery_rejects_changed_authorized_keys(tmp_path, monkeypatch):
    import pytest
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    with (ROOT/'NL1/authorized_keys').open('ab') as stream:
        stream.write(b'unrelated extra forced command\n')
    with pytest.raises(AssertionError, match='SUCCESSOR_PARTIAL_AUTHORIZED_KEYS_CHANGED'):
        resume_successor(root, retirement_root, stage_source=stage_source)
    assert not (root/'preplan-recovery-intent.json').exists()


def test_successor_partial_recovery_rejects_changed_native(tmp_path, monkeypatch):
    import pytest
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    (root/'RU/native.py').write_bytes(b'changed original')
    with pytest.raises(AssertionError, match='SUCCESSOR_PARTIAL_ORIGINAL_CHANGED'):
        resume_successor(root, retirement_root, stage_source=stage_source)
    assert not (root/'preplan-recovery-intent.json').exists()


def test_successor_partial_recovery_rejects_private_public_mismatch(tmp_path, monkeypatch):
    import pytest
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    monkeypatch.setattr(http, 'command', lambda *arguments, **options: 'ssh-ed25519 different\n')
    with pytest.raises(AssertionError, match='SUCCESSOR_PARTIAL_PRIVATE_PUBLIC_PAIR'):
        resume_successor(root, retirement_root, stage_source=stage_source)
    assert not (root/'preplan-recovery-intent.json').exists()


def test_successor_partial_recovery_real_ed25519_comments(tmp_path, monkeypatch):
    actual_command = http.command
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    monkeypatch.setattr(http, 'command', actual_command)
    for name in ('register-key', 'chat-key'):
        key = root/name
        key.unlink()
        key.with_suffix('.pub').unlink()
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'actual-comment-fixture',
                        '-f', str(key)], check=True, capture_output=True, timeout=5)
        public = actual_command('/usr/bin/ssh-keygen', '-y', '-P', '', '-f', str(key)).split()
        assert public[2:] == ['actual-comment-fixture']
        assert public[:2] == http.read(key.with_suffix('.pub')).decode().split()[:2]
    for role in native.NODES:
        (ROOT/role/'authorized_keys').write_bytes(http.read(root/(role+'-authorized-keys.before'))+
                                                successor_partial_additions(root, role))
    observed = resume_successor(root, retirement_root, stage_source=stage_source)
    assert observed['prepared']['result'] == 'INACTIVE'


def test_successor_partial_recovery_rejects_changed_source(tmp_path, monkeypatch):
    import pytest
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    Path(stage_source['path']).write_bytes(b'not retained source')
    with pytest.raises(Exception):
        resume_successor(root, retirement_root, stage_source=stage_source)
    assert not (root/'preplan-recovery-intent.json').exists()


def test_successor_partial_recovery_rejects_second_readback_change(tmp_path, monkeypatch):
    import pytest
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    observed = [0]
    def changing_unit(root, participant, budget):
        observed[0] += 1
        return dict(unit=dict(MainPID=str(observed[0])), namespace=None)
    monkeypatch.setitem(globals(), 'successor_partial_unit', changing_unit)
    with pytest.raises(AssertionError, match='SUCCESSOR_PARTIAL_CHANGED_DURING_RECOVERY'):
        resume_successor(root, retirement_root, stage_source=stage_source)
    assert not (root/'preplan-recovery-intent.json').exists()


def test_successor_partial_unit_requires_effective_live_binding(tmp_path, monkeypatch):
    import pytest
    implementation = successor_partial_unit
    root, retirement_root, stage_source = successor_partial_test_inputs(tmp_path, monkeypatch)
    name = native.names('RU')['ssh']
    dropin = '/etc/systemd/system/'+name+'.d/successor-receivers.conf'
    fragment = '/etc/systemd/system/'+name
    properties = dict(ActiveState='active', SubState='running', MainPID='123', InvocationID='a'*32,
        ControlGroup='/system.slice/'+name, NeedDaemonReload='no', DropInPaths=dropin, ReadWritePaths=str(root),
        FragmentPath=fragment, ExecStart='{ path=/usr/sbin/sshd ; argv[]=/usr/sbin/sshd -D -f '+
        str(ROOT/'RU/sshd.conf')+' ; ignore_errors=no ; }', User='root', Group='root', Job='')
    native.write(ROOT/'RU/sshd.conf', 'isolated sshd config')
    monkeypatch.setattr(native, 'CANONICAL', ROOT/'RU/awg')
    original_read = http.read
    monkeypatch.setattr(http, 'read', lambda path: ('[Service]\nReadWritePaths='+str(root)+'\n').encode()
        if str(path) == dropin else original_read(path))
    monkeypatch.setattr(http, 'command', lambda *arguments, **options:
        '\n'.join(key+'='+value for key, value in properties.items()))
    original_file_pin = file_pin
    monkeypatch.setitem(globals(), 'file_pin', lambda path: dict(path=str(path), sha256='a'*64)
        if str(path) in (fragment, dropin) else original_file_pin(path))
    process = dict(pid=123, start='45', boot='testboot', ppid=1, session=1, state='S', uid=['0']*4, gid=['0']*4,
        argv_sha256='a'*64, executable='/usr/sbin/sshd', cgroup='0::/system.slice/'+name)
    monkeypatch.setattr(receiver, 'process_read', lambda pid: dict(process))
    namespace_binding = dict(pid=123, start='45', boot='testboot', mnt=[1, 2], net=[3, 4])
    monkeypatch.setattr(successor, 'namespace_pin', lambda pid: dict(namespace_binding))
    assert implementation(root, 'RU', http.Budget(time.time()+30))['namespace'] == namespace_binding
    assert 'state' not in implementation(root, 'RU', http.Budget(time.time()+30))['process']
    for key, bad in (('ReadWritePaths', ''), ('NeedDaemonReload', 'yes'), ('Job', 'pending'),
                     ('ActiveState', 'failed'), ('User', '996'), ('ControlGroup', '/other'),
                     ('ExecStart', '/other command')):
        original = properties[key]
        properties[key] = bad
        with pytest.raises(AssertionError):
            implementation(root, 'RU', http.Budget(time.time()+30))
        properties[key] = original


def test_serializer_callback_requires_real_fence_observer_not_marker(tmp_path, monkeypatch):
    import pytest
    plan_root = tmp_path/'cohort'
    plan_root.mkdir(mode=0o700)
    release = dict(operation='serializer-real-fence-test', manifest_sha256='a'*64, expires_at=int(time.time())+60)
    save(tmp_path/'release.json', release)
    save(tmp_path/'input-release-intent.json', release)
    save(tmp_path/'release-authorized.json', dict(operation=release['operation'], manifest_sha256='a'*64,
        release_sha256=sha(tmp_path/'release.json')))
    save(plan_root/'plan.json', dict(release, steps=dict(cohort=dict(processes=[receiver.process_read(os.getpid())]))))
    save(plan_root/'permanent.json', dict(operation=release['operation'], manifest_sha256='a'*64))
    def refuse(*arguments):
        raise ValueError('COHORT_EFFECTIVE_FENCE_CHANGED')
    monkeypatch.setattr(cohort, 'observe', refuse)
    with pytest.raises(ValueError, match='COHORT_EFFECTIVE_FENCE_CHANGED'):
        serialized_release_readback(tmp_path)


def test_chat_flock_actual_owner_and_release(tmp_path):
    import pytest
    path = tmp_path/'members.lock'
    process = subprocess.Popen([sys.executable, '-c',
        'import fcntl,os,sys; descriptor=os.open(sys.argv[1],os.O_CREAT|os.O_RDWR,0o600); '
        'fcntl.flock(descriptor,fcntl.LOCK_EX); print("locked",flush=True); '
        'sys.stdin.readline(); fcntl.flock(descriptor,fcntl.LOCK_UN); '
        'print("unlocked",flush=True); sys.stdin.readline()', str(path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert process.stdout.readline() == 'locked\n'
        owner = receiver.process_read(process.pid)
        actual = flock_owner(path, owner)
        assert actual['identity'] == inode(path) and actual['owner'] == owner
        with pytest.raises(AssertionError, match='CHAT_MANUAL_FLOCK_OWNER'):
            flock_owner(path, dict(owner, pid=os.getpid()))
        process.stdin.write('unlock\n')
        process.stdin.flush()
        assert process.stdout.readline() == 'unlocked\n'
        with pytest.raises(AssertionError, match='CHAT_MANUAL_FLOCK_OWNER'):
            flock_owner(path, owner)
    finally:
        process.communicate('\n', timeout=3)


def test_chat_sequence_readonly_actual_sqlite(tmp_path, monkeypatch):
    path = tmp_path/'friends-access'
    path.mkdir()
    with sqlite3.connect(path/'access.db') as database:
        database.execute('CREATE TABLE chat_sequence(id INTEGER PRIMARY KEY, value INTEGER)')
        database.execute('INSERT INTO chat_sequence VALUES(1,7)')
    monkeypatch.setattr(static, 'BASE', tmp_path)
    before = sha(path/'access.db')
    assert chat_sequence() == 7
    assert sha(path/'access.db') == before


def chat_sender_test_inputs(tmp_path, monkeypatch):
    root = tmp_path/'chat-staging'
    root.mkdir()
    save(root/'readiness.json', dict(operation='fixture-chat'))
    manual = dict(session='manual', receiver=dict(pid=10))
    fresh = dict(session='source', receiver=dict(pid=11))
    lock = dict(owner=manual['receiver'], identity=[1, 2], descriptor='3')
    empty = dict(populated=False, processes=[])
    before = dict(unit=dict(ActiveState='inactive', SubState='dead', MainPID='0', InvocationID='old'),
                  group=empty, runtime={'pin': 'runtime'}, outcome={}, sequence=2)
    active = dict(before, unit=dict(ActiveState='active', SubState='running', MainPID='12', InvocationID='new'),
                  group=dict(populated=True, processes=[dict(pid=12)]), sequence=3)
    final = dict(before, unit=dict(ActiveState='failed', SubState='failed', MainPID='0', InvocationID='new'),
                 sequence=3, outcome=dict(Result='exit-code', ExecMainCode='1', ExecMainStatus='1', NRestarts='0'))
    states = [before, active, final]
    events = []
    monkeypatch.setitem(globals(), 'guarded', lambda value: value)
    monkeypatch.setitem(globals(), 'held_pam_preflight', lambda value: dict(result='TEST_PREFLIGHT', clock_anchor={'test': 'clock'}))
    def held(value, expected=None):
        assert value == root and expected in (None, lock)
        events.append('lock')
        return lock
    monkeypatch.setitem(globals(), 'manual_chat_lock', held)
    monkeypatch.setitem(globals(), 'chat_source_state', lambda budget: states.pop(0))
    def sessions():
        return dict(chat=[manual] if not (root/'chat-sender-intent.json').exists() else [manual, fresh])
    monkeypatch.setitem(globals(), 'sessions_read', sessions)
    monkeypatch.setattr(sender, 'unit_read', lambda name, budget: dict(ActiveState='inactive'))
    monkeypatch.setattr(time, 'sleep', lambda delay: None)
    def start(*arguments, **options):
        assert read(root/'chat-sender-intent.json')['before'] == before
        events.append(arguments)
    monkeypatch.setattr(http, 'command', start)
    def session(target, group, budget, *, diagnostics=None, clock_anchor=None):
        assert target == fresh and group == active['group']
        events.append('pam-and-socket')
        return dict(target=fresh, scope=group)
    monkeypatch.setitem(globals(), 'chat_sender_session', session)
    def enroll(value, operation, observed, clock_anchor, budget):
        assert value == root and operation == 'fixture-chat' and observed['target'] == fresh
        events.append('durable-live-enrollment')
        return dict(path=str(root/'chat-session-source/enrolled.json'), sha256='e'*64)
    monkeypatch.setitem(globals(), 'enroll_chat_session', enroll)
    return root, states, events, lock


def test_chat_source_once_only_and_no_publication_claim(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    result = stage_chat_sender(root, 'fixture-chat')
    assert result['result'] == 'SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS'
    assert result['source_sequence'] == 3 and result['source_invocation'] == 'new'
    assert result['publication'] == 'UNKNOWN_NOT_ACKNOWLEDGED' and result['held_lock_owner'] == lock['owner']
    assert result['receipt'] == pin(root/'chat-sender-staged.json')
    assert result['operation'] == read(root/'chat-sender-intent.json')['operation'] == 'fixture-chat'
    assert result['enrollments'] == {'source': result['sender_sessions'][0]['enrollment']}
    assert result['sender_sessions'][0]['target'] == dict(session='source', receiver=dict(pid=11))
    assert [event for event in events if type(event) is tuple] == [('/usr/bin/systemctl', 'start', '--no-block', sender.SERVICES[0])]
    assert 0 < events.index('pam-and-socket') < events.index('durable-live-enrollment') and not states
    assert all('runtime' not in observation['state'] for observation in result['observations'])
    with pytest.raises(AssertionError, match='SOURCE_CHAT_ONCE_ONLY'):
        stage_chat_sender(root, 'fixture-chat')


def test_chat_operation_required_before_any_launch(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    with pytest.raises(AssertionError, match='CHAT_OPERATION_REQUIRED'):
        stage_chat_sender(root, None)
    assert not events and len(states) == 3 and list(root.iterdir()) == [root/'readiness.json']


def test_chat_enrollment_refusal_retains_unknown_never_relaunches(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    def refused(*args):
        assert events[-1] == 'pam-and-socket' and len(states) == 1
        raise ValueError('ENROLLMENT_LIVE_LEADER_REQUIRED')
    monkeypatch.setitem(globals(), 'enroll_chat_session', refused)
    with pytest.raises(ValueError, match='ENROLLMENT_LIVE_LEADER_REQUIRED'):
        stage_chat_sender(root, 'fixture-chat')
    unknown = read(root/'chat-sender-unknown.json')
    assert unknown['result'] == 'UNKNOWN' and unknown['sender_sessions'] == []
    assert unknown['observations'][-1]['verification'] == 'NOT_VERIFIED'
    assert not (root/'chat-sender-staged.json').exists()
    with pytest.raises(AssertionError, match='SOURCE_CHAT_ONCE_ONLY'):
        stage_chat_sender(root, 'fixture-chat')
    assert len([event for event in events if type(event) is tuple]) == 1


def test_chat_source_lock_loss_retains_unknown_no_retry(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    original = manual_chat_lock
    def held(value, expected=None):
        if any(type(event) is tuple for event in events):
            raise RuntimeError('CHAT_MANUAL_FLOCK_OWNER')
        return original(value, expected)
    monkeypatch.setitem(globals(), 'manual_chat_lock', held)
    with pytest.raises(RuntimeError, match='CHAT_MANUAL_FLOCK_OWNER'):
        stage_chat_sender(root, 'fixture-chat')
    assert read(root/'chat-sender-unknown.json')['result'] == 'UNKNOWN'
    assert not (root/'chat-sender-staged.json').exists()
    with pytest.raises(AssertionError, match='SOURCE_CHAT_ONCE_ONLY'):
        stage_chat_sender(root, 'fixture-chat')


def test_chat_source_requires_real_new_pam_not_initial_manual(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    monkeypatch.setitem(globals(), 'sessions_read', lambda: dict(chat=[dict(session='manual', receiver=dict(pid=10))]))
    with pytest.raises(AssertionError, match='CHAT_ATTEMPT_NOT_OBSERVED'):
        stage_chat_sender(root, 'fixture-chat')
    assert read(root/'chat-sender-unknown.json')['sender_sessions'] == []


def test_chat_source_rejects_repeated_snapshot_and_success_ack(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    states[1]['sequence'] = 4
    with pytest.raises(AssertionError, match='CHAT_SOURCE_SEQUENCE_NOT_ONCE'):
        stage_chat_sender(root, 'fixture-chat')
    assert not (root/'chat-sender-staged.json').exists()


def test_chat_source_rejects_success_while_native_lock_held(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    states[-1]['outcome']['ExecMainStatus'] = '0'
    with pytest.raises(AssertionError, match='CHAT_BLOCKED_NATIVE_OUTCOME_UNEXPECTED'):
        stage_chat_sender(root, 'fixture-chat')


def test_chat_staged_requires_newer_manual_and_unchanged_invocation(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    result = stage_chat_sender(root, 'fixture-chat')
    final = dict(result['final'], sequence=4)
    monkeypatch.setitem(globals(), 'chat_source_state', lambda budget: final)
    with pytest.raises(AssertionError, match='CHAT_MANUAL_SNAPSHOT_MUST_SUPERSEDE_SOURCE'):
        staged_chat_read(root, 3, http.Budget(time.time()+5))
    observed = staged_chat_read(root, 4, http.Budget(time.time()+5))
    assert observed['receipt'] == result['receipt']
    final['unit'] = dict(final['unit'], InvocationID='different')
    with pytest.raises(AssertionError, match='CHAT_STAGED_SENDER_RESTARTED'):
        staged_chat_read(root, 4, http.Budget(time.time()+5))


def held_session_test_inputs(tmp_path, monkeypatch):
    actual_path = Path
    process_root = tmp_path/'proc'
    helper = tmp_path/'sshd-session'
    native.write(helper, b'accepted session executable', 0o755)
    canonical = tmp_path/'canonical'
    physical = tmp_path/'native/RU/awg/awg-gateway.py'
    native.write(physical, b'accepted receiver source', 0o644)
    source = canonical/'awg-gateway.py'
    process = dict(pid=102, ppid=101, start='23', boot='boot', session=101, state='S',
        uid=['0']*4, gid=['0']*4, executable=str(PYTHON), argv_sha256='argv', cgroup='0::/session')
    leader = dict(process, pid=101, ppid=1, executable=str(helper))
    target = dict(session='c1', receiver=process)
    properties = dict(Id='c1', Leader='101', Name='root', User='0', RemoteHost='10.1.1.1')
    scope = dict(empty=False, processes=[leader, process])
    native.write(process_root/'101/exe', helper.read_bytes(), 0o755)
    native.write(process_root/'102/cmdline', b'/usr/bin/python3\0'+str(source).encode()+b'\0register\0')
    visible = process_root/'102/root'/str(source).lstrip('/')
    visible.parent.mkdir(parents=True)
    visible.symlink_to(physical)
    def selected_path(*parts):
        if parts and parts[0] == '/proc':
            return process_root.joinpath(*parts[1:])
        return actual_path(*parts)
    monkeypatch.setitem(globals(), 'Path', selected_path)
    monkeypatch.setitem(globals(), 'ROOT', tmp_path/'native')
    monkeypatch.setitem(globals(), 'SSH_SESSION_EXECUTABLE', helper)
    monkeypatch.setattr(native, 'CANONICAL', canonical)
    monkeypatch.setattr(native, 'RECEIVERS', {'RU': (sha(physical), 'paid')})
    monkeypatch.setattr(ssh, 'session_read', lambda session, budget: properties)
    monkeypatch.setattr(ssh, 'scope_read', lambda session, budget: scope)
    monkeypatch.setattr(receiver, 'process_read', lambda identifier: process if identifier == 102 else leader)
    monkeypatch.setitem(globals(), 'key_binding', lambda role: dict(fingerprint='expected-key'))
    monkeypatch.setattr(ssh, 'authentication_read', lambda plan, session, leader, budget: dict(peer='10.1.1.1', port=50001))
    machine = tmp_path/'machine-id'
    native.write(machine, 'a'*32)
    monkeypatch.setattr(cohort, 'MACHINE', machine)
    return target, scope, helper


def test_held_pam_exact_session_helper_not_listener(tmp_path, monkeypatch):
    import pytest
    target, scope, helper = held_session_test_inputs(tmp_path, monkeypatch)
    observed = held_session_read('RU', target, http.Budget(time.time()+5))
    assert observed['session_binary'] == file_pin(helper)
    scope['processes'][0]['executable'] = '/usr/sbin/sshd'
    diagnostics = []
    with pytest.raises(AssertionError, match='HELD_SSH_SESSION_HELPER_IDENTITY'):
        held_session_read('RU', target, http.Budget(time.time()+5), diagnostics=diagnostics)
    assert diagnostics[0]['verification'] == 'NOT_VERIFIED'
    assert diagnostics[0]['scope']['processes'][0]['executable'] == '/usr/sbin/sshd'
    assert diagnostics[0]['argv']['102'][-1] == 'register'


def test_chat_candidate_failure_retains_current_not_attested(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    def rejected(target, group, budget, *, diagnostics=None, clock_anchor=None):
        diagnostics.append(dict(verification='NOT_VERIFIED', target=target, leader=dict(executable='unexpected')))
        raise AssertionError('EXACT_CANDIDATE_REFUSED')
    monkeypatch.setitem(globals(), 'chat_sender_session', rejected)
    with pytest.raises(AssertionError, match='EXACT_CANDIDATE_REFUSED'):
        stage_chat_sender(root, 'fixture-chat')
    unknown = read(root/'chat-sender-unknown.json')
    assert unknown['sender_sessions'] == [] and unknown['result'] == 'UNKNOWN'
    assert unknown['observations'][-1]['state']['sequence'] == 3
    assert unknown['observations'][-1]['verification'] == unknown['candidates'][0]['verification'] == 'NOT_VERIFIED'
    assert not (root/'chat-sender-staged.json').exists()


def test_held_pam_rejects_replaced_loaded_helper(tmp_path, monkeypatch):
    import pytest
    target, scope, helper = held_session_test_inputs(tmp_path, monkeypatch)
    helper.write_bytes(b'different helper')
    with pytest.raises(AssertionError, match='HELD_LOADED_SESSION_BINARY'):
        held_session_read('RU', target, http.Budget(time.time()+5))


def test_held_pam_rejects_foreign_ancestor(tmp_path, monkeypatch):
    import pytest
    target, scope, helper = held_session_test_inputs(tmp_path, monkeypatch)
    target['receiver']['ppid'] = 103
    scope['processes'].append(dict(scope['processes'][0], pid=103, ppid=101, executable='/usr/sbin/sshd'))
    with pytest.raises(ValueError, match='UNBOUND_SSH_ANCESTOR'):
        held_session_read('RU', target, http.Budget(time.time()+5))


def test_chat_preflight_refusal_happens_before_intent_or_source_launch(tmp_path, monkeypatch):
    import pytest
    root, states, events, lock = chat_sender_test_inputs(tmp_path, monkeypatch)
    def refused(value):
        raise ValueError('HELD_SSH_SESSION_HELPER_IDENTITY')
    monkeypatch.setitem(globals(), 'held_pam_preflight', refused)
    with pytest.raises(ValueError, match='HELD_SSH_SESSION_HELPER_IDENTITY'):
        stage_chat_sender(root, 'fixture-chat')
    assert list(root.iterdir()) == [root/'readiness.json'] and events == [] and len(states) == 3


def test_held_pam_preflight_readonly_and_retained_source_binding(tmp_path, monkeypatch):
    import pytest
    root = tmp_path/'retirement'
    root.mkdir()
    source = tmp_path/'retained-f2a8.py'
    native.write(source, b'retained original generation')
    targets = {role: [dict(session=role, receiver=dict(pid=number))]
               for number, role in enumerate((*native.NODES, 'chat'), 10)}
    save(root/'ssh-clock-anchor.json', {'test': 'clock'})
    save(root/'readiness.json', dict(source_sha256=sha(source), sessions=targets,
        clock_anchor=pin(root/'ssh-clock-anchor.json')))
    helper = tmp_path/'sshd-session'
    native.write(helper, b'actual helper', 0o755)
    calls = []
    monkeypatch.setitem(globals(), 'guarded', lambda path: path)
    monkeypatch.setitem(globals(), 'sessions_read', lambda: targets)
    monkeypatch.setitem(globals(), 'SSH_SESSION_EXECUTABLE', helper)
    monkeypatch.setattr(receiver, 'process_matches', lambda actual, expected: actual == expected)
    def session(role, target, budget, *, clock_anchor=None):
        calls.append(role)
        return dict(target=target, session_binary=file_pin(helper))
    monkeypatch.setitem(globals(), 'held_session_read', session)
    monkeypatch.setattr(ssh, 'clock_anchor_read', lambda binding: read(binding['path']))
    monkeypatch.setitem(globals(), 'flock_owner', lambda path, process: dict(owner=process))
    monkeypatch.setitem(globals(), 'chat_source_state', lambda budget:
        dict(unit=dict(ActiveState='failed', MainPID='0'), group=dict(populated=False, processes=[])))
    monkeypatch.setattr(sender, 'unit_read', lambda name, budget: dict(ActiveState='inactive'))
    before = pin(root/'readiness.json')
    observed = held_pam_preflight(root, stage_source=pin(source))
    assert set(calls) == {*native.NODES, 'chat'}
    assert observed['historical_source_attempt'] == 'NOT_RECONCILED'
    assert observed['preparation_source'] == pin(source) and observed['readiness'] == before
    assert set(root.iterdir()) == {root/'readiness.json', root/'ssh-clock-anchor.json'} and pin(root/'readiness.json') == before
    with pytest.raises(AssertionError, match='HELD_PREFLIGHT_PREPARATION_SOURCE'):
        held_pam_preflight(root, stage_source=dict(path=str(source), sha256='0'*64))


def test_prepare_pins_clock_epoch_before_any_held_launch(tmp_path, monkeypatch):
    root = tmp_path/'retirement'
    events = []
    sample = {'test': 'prebirth-clock'}
    monkeypatch.setitem(globals(), 'guarded', lambda path: path)
    monkeypatch.setitem(globals(), 'stage_views', lambda: events.append('views'))
    monkeypatch.setattr(ssh, 'clock_sample', lambda budget: events.append('clock') or sample)
    def held(value):
        assert read(value/'ssh-clock-anchor.json') == sample
        events.append('held')
        return []
    monkeypatch.setitem(globals(), 'stage_held', held)
    monkeypatch.setitem(globals(), 'wait', lambda operation: {})
    monkeypatch.setitem(globals(), 'stage_http', lambda value: {})
    monkeypatch.setitem(globals(), 'stage_extra', lambda source, value: {})
    result = prepare(root, operation='prepare-clock-test')
    assert events == ['views', 'clock', 'held']
    assert result['clock_anchor'] == pin(root/'ssh-clock-anchor.json')
    assert result['operation'] == 'prepare-clock-test'


def test_prepare_clock_refusal_never_launches_held_processes(tmp_path, monkeypatch):
    import pytest
    root = tmp_path/'retirement'
    monkeypatch.setitem(globals(), 'guarded', lambda path: path)
    monkeypatch.setitem(globals(), 'stage_views', lambda: {})
    def refused(budget):
        raise ValueError('AUTHENTICATION_CLOCK_NAMESPACE_MISMATCH')
    monkeypatch.setattr(ssh, 'clock_sample', refused)
    monkeypatch.setitem(globals(), 'stage_held', lambda value: pytest.fail('held launch before valid epoch'))
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_NAMESPACE_MISMATCH'):
        prepare(root, operation='prepare-clock-test')
    assert list(root.iterdir()) == []


def test_prepare_requires_operation_before_any_staging(tmp_path, monkeypatch):
    import pytest
    root = tmp_path/'retirement'
    monkeypatch.setitem(globals(), 'stage_views', lambda: pytest.fail('staged without operation'))
    for operation in (None, '', 'bad operation', 'short'):
        with pytest.raises(AssertionError, match='PREPARE_OPERATION_REQUIRED'):
            prepare(root, operation=operation)
    assert not root.exists()


def test_all_entry_plans_use_exact_common_operation(tmp_path, monkeypatch):
    from contextlib import nullcontext
    root = tmp_path/'retirement'
    root.mkdir()
    python = tmp_path/'python'
    native.write(python, b'isolated interpreter binding\n')
    monkeypatch.setitem(globals(), 'PYTHON', python)
    monkeypatch.setitem(globals(), 'view', lambda binding: nullcontext())
    monkeypatch.setitem(globals(), 'package_mailbox', lambda path: native.write(path, b'mailbox launcher\n'))
    monkeypatch.setitem(globals(), 'package_receiver', lambda path: native.write(path, b'receiver launcher\n'))
    installed = []
    def install(path, expected):
        value = read(path)
        assert sha(path) == expected and value['operation'] == 'common-entry-operation'
        installed.append(value)
    monkeypatch.setattr(mailbox_entrypoint, 'install', install)
    monkeypatch.setattr(entrypoint, 'install', install)
    for role in (*native.NODES, 'chat'):
        directory = tmp_path/role
        directory.mkdir()
        monkeypatch.setattr(native, 'CANONICAL', directory)
        monkeypatch.setattr(capture_mailbox, 'ROOT', directory)
        target = directory/('accept_membership.py' if role == 'chat' else 'awg-gateway.py')
        native.write(target, b'isolated original\n')
        native.write(directory/'paid-transport.pyz', b'isolated paid\n')
        binding = stage_entry(root, role, {}, 'common-entry-operation')
        assert binding == pin(root/('entry-'+role)/'plan.json')
    assert [value['participant'] for value in installed] == [*native.NODES, 'NL1']


def test_wrong_operation_refuses_chat_paid_and_build_before_side_effects(tmp_path, monkeypatch):
    import pytest
    root = tmp_path/'retirement'
    root.mkdir()
    save(root/'readiness.json', dict(operation='original-operation', source_sha256=sha(__file__)))
    monkeypatch.setitem(globals(), 'guarded', lambda path: path)
    monkeypatch.setitem(globals(), 'held_pam_preflight', lambda *args: pytest.fail('chat preflight on foreign operation'))
    monkeypatch.setitem(globals(), 'paid_chat_guard', lambda *args: pytest.fail('paid on foreign operation'))
    monkeypatch.setitem(globals(), 'validate_late_inputs', lambda *args: pytest.fail('build on foreign operation'))
    with pytest.raises(AssertionError, match='CHAT_PREPARATION_OPERATION'):
        stage_chat_sender(root, 'different-operation')
    with pytest.raises(AssertionError, match='PAID_PREPARATION_OPERATION'):
        stage_paid_sender(root, 'different-operation', 'a'*64, int(time.time())+60)
    with pytest.raises(AssertionError, match='BUILD_PREPARATION_OPERATION'):
        build(root, 'different-operation', 'a'*64, int(time.time())+60)
    assert list(root.iterdir()) == [root/'readiness.json']


def paid_sender_test_inputs(tmp_path, monkeypatch):
    import copy
    root = tmp_path/'retirement'
    root.mkdir()
    expires = int(time.time())+120
    save(root/'readiness.json', dict(operation='paid-ordering-test', source_sha256=sha(__file__)))
    events = []
    before = dict(unit=dict(InvocationID='old', ActiveState='inactive', MainPID='0'),
        group=dict(populated=False, processes=[]), runtime={'installed': 'pinned'},
        outcome=dict(Result='success', ExecMainPID='12', ExecMainCode='1', ExecMainStatus='0', NRestarts='0'))
    final = copy.deepcopy(before)
    final['unit']['InvocationID'] = 'new'
    states = [before, final]
    baseline = {role: [dict(session=role, receiver=dict(pid=number))]
                for number, role in enumerate((*native.NODES, 'chat'), 10)}
    nodes = {role: dict(state=dict(records={'new-device': dict(decision=dict(observed_at=100))}),
        engines=dict(awg={'old-key': '10.0.0.2/32'}, xray={'old@family.test': {'account': {'id': 'old'}}}),
        allocator=dict(rows=[[1, 'old-key']], sequence=[[1]]), allocator_identity=[1, 2]) for role in native.NODES}
    def witness_fixture(value, role, operation, manifest, deadline):
        events.append('witness-'+role)
        directory = value/('jobs-'+role)
        directory.mkdir()
        save(directory/'ready.json', dict(operation=operation, manifest_sha256=manifest, expires_at=deadline))
        return dict(root=str(directory))
    def command(*args, **kwargs):
        assert args == ('/usr/bin/systemctl', 'start', '--no-block', sender.SERVICES[1])
        events.append('paid-dispatch')
        return ''
    monkeypatch.setitem(globals(), 'guarded', lambda value: value)
    monkeypatch.setitem(globals(), 'paid_chat_guard', lambda *args: dict(receipt={'chat': 'pin'}, held_lock={'owner': 10}, operation='paid-ordering-test'))
    monkeypatch.setitem(globals(), 'sessions_read', lambda: copy.deepcopy(baseline))
    monkeypatch.setitem(globals(), 'paid_pam_census', lambda budget: {'held-pam': {'Leader': '10'}})
    monkeypatch.setitem(globals(), 'paid_source_state', lambda budget: copy.deepcopy(states.pop(0) if states else final))
    monkeypatch.setitem(globals(), 'paid_node_observations', lambda *args: copy.deepcopy(nodes))
    monkeypatch.setitem(globals(), 'paid_acknowledgements', lambda *args: dict(
        acknowledgements={value[0]: 'applied' for value in native.NODES.values()}, journal={'verified': 'fixture'}))
    monkeypatch.setitem(globals(), 'paid_terminal_read', lambda *args: dict(invocation='new', records_sha256='e'*64,
        acknowledgements={value[0]: 'applied' for value in native.NODES.values()}, journal={'verified': 'fixture'}))
    monkeypatch.setitem(globals(), 'witness', witness_fixture)
    monkeypatch.setitem(globals(), 'paid_witnesses_read', lambda *args: events.append('witness-read'))
    monkeypatch.setattr(sender, 'unit_read', lambda *args: dict(ActiveState='inactive'))
    monkeypatch.setattr(http, 'command', command)
    monkeypatch.setattr(receiver, 'process_matches', lambda actual, expected: http.require(actual == expected, 'PROCESS_CHANGED'))
    return root, expires, states, final, baseline, nodes, events


def test_paid_once_after_all_witnesses_before_manual_inputs(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    result = stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert result['result'] == 'SOURCE_PAID_CYCLE_APPLIED_NOT_CLOSURE'
    assert result['source_invocation'] == 'new' and result['expires_at'] == expires
    assert result['node_states'] == {role: value['state'] for role, value in nodes.items()}
    assert events[:4] == ['witness-'+role for role in native.NODES]+['witness-read']
    assert events.count('paid-dispatch') == 1 and events.index('paid-dispatch') > events.index('witness-read')
    assert not (root/'late-inputs.json').exists() and not (root/'paid-sender-unknown.json').exists()
    with pytest.raises(AssertionError, match='PAID_ONCE_ONLY_PREMANUAL_PHASE'):
        stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert events.count('paid-dispatch') == 1


def test_paid_witness_failure_never_dispatches_source(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    def refused(*args):
        raise ValueError('WITNESS_NOT_READY')
    monkeypatch.setitem(globals(), 'paid_witnesses_read', refused)
    with pytest.raises(ValueError, match='WITNESS_NOT_READY'):
        stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert 'paid-dispatch' not in events
    assert read(root/'paid-sender-unknown.json')['result'] == 'UNKNOWN'


def test_paid_failure_retains_unknown_and_cannot_replay(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    final['outcome']['ExecMainStatus'] = '1'
    with pytest.raises(AssertionError, match='PAID_SOURCE_CYCLE_NOT_SUCCESSFUL'):
        stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert read(root/'paid-sender-unknown.json')['observations']
    assert not (root/'paid-sender-staged.json').exists()
    with pytest.raises(AssertionError, match='PAID_ONCE_ONLY_PREMANUAL_PHASE'):
        stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert events.count('paid-dispatch') == 1


def test_paid_stage_rejects_new_engine_or_allocator_effects(tmp_path, monkeypatch):
    import copy
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    changed = copy.deepcopy(nodes)
    changed['RU']['allocator']['rows'].append([2, 'new-key'])
    observations = iter([nodes, changed])
    monkeypatch.setitem(globals(), 'paid_node_observations', lambda *args: next(observations))
    with pytest.raises(AssertionError, match='PAID_PREMANUAL_ENGINE_BASELINE_CHANGED'):
        stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert not (root/'paid-sender-staged.json').exists()


def test_paid_readonly_stage_requires_newer_manual_and_unchanged_source(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    result = stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    node_root = tmp_path/'nodes'
    monkeypatch.setitem(globals(), 'ROOT', node_root)
    for role, value in nodes.items():
        directory = node_root/role/'awg'
        directory.mkdir(parents=True)
        save(directory/'transport-state.json', value['state'])
    before = {str(path): path.read_bytes() for path in root.rglob('*') if path.is_file()}
    assert staged_paid_read(root, 'paid-ordering-test', 'a'*64, expires)['intent'] == result['intent']
    late = dict(requests={role: dict(device='new-device', paid=dict(observed_at=101)) for role in native.NODES})
    staged_paid_read(root, 'paid-ordering-test', 'a'*64, expires, late=late)
    late['requests']['RU']['paid']['observed_at'] = 100
    with pytest.raises(AssertionError, match='MANUAL_PAID_MUST_FOLLOW_SOURCE'):
        staged_paid_read(root, 'paid-ordering-test', 'a'*64, expires, late=late)
    final['unit']['InvocationID'] = 'restarted'
    with pytest.raises(AssertionError, match='PAID_STAGED_SENDER_CHANGED'):
        staged_paid_read(root, 'paid-ordering-test', 'a'*64, expires)
    assert before == {str(path): path.read_bytes() for path in root.rglob('*') if path.is_file()}


def test_paid_gc_terminal_requires_retained_invocation_and_stable_journal(tmp_path, monkeypatch):
    import copy
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    running = copy.deepcopy(final)
    running['unit'].update(ActiveState='activating', MainPID='12')
    running['group'] = dict(populated=True, processes=[dict(pid=12)])
    states.insert(1, running)
    final['unit']['InvocationID'] = ''
    final['outcome'].update(ExecMainPID='0', ExecMainCode='0')
    result = stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert result['source_invocation'] == 'new' and result['final']['unit']['InvocationID'] == ''
    assert result['terminal']['records_sha256'] == 'e'*64 and events.count('paid-dispatch') == 1
    node_root = tmp_path/'nodes'
    monkeypatch.setitem(globals(), 'ROOT', node_root)
    for role, value in nodes.items():
        directory = node_root/role/'awg'
        directory.mkdir(parents=True)
        save(directory/'transport-state.json', value['state'])
    staged_paid_read(root, 'paid-ordering-test', 'a'*64, expires)
    monkeypatch.setitem(globals(), 'paid_terminal_read', lambda *args: dict(invocation='new', records_sha256='f'*64))
    with pytest.raises(AssertionError, match='PAID_STAGED_TERMINAL_CHANGED'):
        staged_paid_read(root, 'paid-ordering-test', 'a'*64, expires)
    assert events.count('paid-dispatch') == 1


def test_paid_gc_without_success_journal_stays_unknown(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    def reject(*args):
        raise ValueError('TERMINAL_JOB_NOT_SUCCESSFUL')
    monkeypatch.setitem(globals(), 'paid_terminal_read', reject)
    with pytest.raises(ValueError, match='TERMINAL_JOB_NOT_SUCCESSFUL'):
        stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    assert read(root/'paid-sender-unknown.json')['result'] == 'UNKNOWN'
    assert not (root/'paid-sender-staged.json').exists() and events.count('paid-dispatch') == 1


def test_paid_pam_drain_never_ignores_a_new_session(tmp_path, monkeypatch):
    import copy
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    assert paid_sessions_drained(baseline, baseline)
    current = copy.deepcopy(baseline)
    current['RU'].append(dict(session='new-paid', receiver=dict(pid=99)))
    assert not paid_sessions_drained(current, baseline)
    assert not paid_sessions_drained(None, baseline)
    assert paid_pam_drained({'held': {'Leader': '10'}}, {'held': {'Leader': '10'}})
    assert not paid_pam_drained({'held': {'Leader': '10'}, 'new-sshd-only': {'Leader': '20'}}, {'held': {'Leader': '10'}})
    assert not paid_pam_drained({'held': {'Leader': '11'}}, {'held': {'Leader': '10'}})
    assert not paid_pam_drained(None, {'held': {'Leader': '10'}})


def test_paid_full_pam_census_includes_sessions_without_receiver_process(tmp_path, monkeypatch):
    sessions = ['held', 'new-without-receiver', 'user-manager']
    def command(*args, **kwargs):
        if args[1] == 'list-sessions':
            return json.dumps([dict(session=value) for value in sessions])
        identifier = args[2]
        values = dict(Id=identifier, Leader='42', Name='root', User='0', RemoteHost='10.0.0.1',
            Service='systemd-user' if identifier == 'user-manager' else 'sshd', Scope='session-'+identifier+'.scope', Remote='yes')
        return '\n'.join(name+'='+value for name, value in values.items())
    monkeypatch.setattr(http, 'command', command)
    result = paid_pam_census(http.Budget(time.time()+5))
    assert set(result) == {'held', 'new-without-receiver'}
    assert not paid_pam_drained(result, {'held': result['held']})


def test_paid_acknowledgements_are_actual_invocation_and_all_three_nodes(tmp_path, monkeypatch):
    import pytest
    boot = tmp_path/'boot'
    boot.write_text('a'*32)
    monkeypatch.setattr(cohort, 'BOOT', boot)
    expected = {value[0]: 'applied' for value in native.NODES.values()}
    state = dict(unit=dict(InvocationID='b'*32), outcome=dict(ExecMainPID='42'))
    record = dict(_SYSTEMD_UNIT=sender.SERVICES[1], _SYSTEMD_INVOCATION_ID='b'*32,
        _BOOT_ID='a'*32, _UID='0', _PID='42', __CURSOR='fixture',
        _EXE=str(Path('/usr/bin/python3').resolve()), MESSAGE=json.dumps(expected))
    monkeypatch.setattr(sender, 'launch_arguments', lambda: {sender.SERVICES[1]: ['/usr/bin/python3']})
    monkeypatch.setattr(http, 'command', lambda *args, **kwargs: json.dumps(record))
    assert paid_acknowledgements(state, http.Budget(time.time()+5))['acknowledgements'] == expected
    for field in ('_UID', '_PID', '_EXE', '_BOOT_ID', '_SYSTEMD_UNIT', '_SYSTEMD_INVOCATION_ID'):
        original = record[field]
        record[field] = 'foreign'
        with pytest.raises(AssertionError, match='PAID_SOURCE_ACK_IDENTITY'):
            paid_acknowledgements(state, http.Budget(time.time()+5))
        record[field] = original
    expected[next(iter(expected))] = 'unavailable'
    record['MESSAGE'] = json.dumps(expected)
    with pytest.raises(AssertionError, match='PAID_ALL_NATIVE_ACKS_REQUIRED'):
        paid_acknowledgements(state, http.Budget(time.time()+5))


def test_build_consumes_paid_stage_without_restarting_any_sender(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    result = stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    save(root/'late-inputs.json', dict(requests={'chat': {'sequence': 2}}))
    save(root/'chat-sender-staged.json', dict(sender_sessions=[], operation='paid-ordering-test'))
    monkeypatch.setitem(globals(), 'validate_late_inputs', lambda value: read(value/'late-inputs.json'))
    monkeypatch.setitem(globals(), 'staged_chat_read', lambda *args: dict(receipt={'chat': 'pin'}, held_lock={}))
    monkeypatch.setitem(globals(), 'staged_paid_read', lambda *args, **kwargs: result)
    monkeypatch.setitem(globals(), 'manual_chat_lock', lambda *args: {})
    monkeypatch.setitem(globals(), 'witness', lambda *args: pytest.fail('duplicate witness'))
    monkeypatch.setattr(native, 'call', lambda *args: pytest.fail('duplicate native launch'))
    monkeypatch.setattr(http, 'command', lambda *args, **kwargs: pytest.fail('duplicate paid launch'))
    monkeypatch.setitem(globals(), 'stage_entry', lambda *args: pytest.fail('reached tail'))
    readiness = read(root/'readiness.json')
    readiness['namespaces'] = {role: {} for role in native.NODES}
    (root/'readiness.json').write_bytes(cohort.canonical(readiness))
    with pytest.raises(pytest.fail.Exception, match='reached tail'):
        build(root, 'paid-ordering-test', 'a'*64, expires)
    assert read(root/'build-intent.json')['paid_attempt'] == result['receipt']
    assert events.count('paid-dispatch') == 1


def test_build_preserves_enrolled_target_instead_of_rebinding_orphan_parent(tmp_path, monkeypatch):
    import pytest
    root, expires, states, final, baseline, nodes, events = paid_sender_test_inputs(tmp_path, monkeypatch)
    paid = stage_paid_sender(root, 'paid-ordering-test', 'a'*64, expires)
    original = dict(pid=20, start=30, boot='boot', uid=['0']*4, gid=['0']*4, argv_sha256='argv',
                    executable='/usr/bin/python3', cgroup='0::/session-c1.scope', session=20, ppid=19)
    target = dict(session='c1', receiver=original)
    current = dict(original, ppid=1)
    census = dict(chat=[dict(session='c1', receiver=current)])
    binding = dict(path=str(root/'chat-session-c1/enrolled.json'), sha256='e'*64)
    save(root/'late-inputs.json', dict(requests={'chat': {'sequence': 2}}))
    save(root/'chat-sender-staged.json', dict(operation='paid-ordering-test', enrollments={'c1': binding},
        sender_sessions=[dict(target=target, enrollment=binding)]))
    monkeypatch.setitem(globals(), 'validate_late_inputs', lambda value: read(value/'late-inputs.json'))
    monkeypatch.setitem(globals(), 'staged_chat_read', lambda *args: dict(receipt={'chat': 'pin'}, held_lock={}))
    monkeypatch.setitem(globals(), 'staged_paid_read', lambda *args, **kwargs: paid)
    monkeypatch.setitem(globals(), 'manual_chat_lock', lambda *args: {})
    monkeypatch.setitem(globals(), 'sessions_read', lambda: census)
    def enrolled(pin_value, operation, budget):
        assert pin_value == binding and operation == 'paid-ordering-test' and budget.expires_at == expires
        return dict(receiver=current)
    monkeypatch.setattr(ssh, 'enrollment_current', enrolled)
    def tail(*args):
        assert census['chat'] == [dict(target, enrollment=binding)]
        raise RuntimeError('TEST_TAIL_BOUNDARY')
    monkeypatch.setitem(globals(), 'stage_entry', tail)
    monkeypatch.setattr(http, 'command', lambda *args, **kwargs: pytest.fail('sender replay'))
    readiness = read(root/'readiness.json')
    readiness['namespaces'] = {role: {} for role in native.NODES}
    (root/'readiness.json').write_bytes(cohort.canonical(readiness))
    with pytest.raises(RuntimeError, match='TEST_TAIL_BOUNDARY'):
        build(root, 'paid-ordering-test', 'a'*64, expires)
    assert events.count('paid-dispatch') == 1 and current['ppid'] == 1 and original['ppid'] == 19


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'preflight-pam', 'stage-chat', 'build', 'bind', 'hold'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--runtime-source', type=Path)
    parser.add_argument('--stage-source', type=Path)
    parser.add_argument('--stage-source-sha256')
    parser.add_argument('--operation')
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--expires-at', type=int)
    parser.add_argument('--template', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.action == 'prepare':
        result = prepare(args.root, args.runtime_source, operation=args.operation)
    elif args.action == 'preflight-pam':
        assert (args.stage_source is None) == (args.stage_source_sha256 is None)
        selected = dict(path=str(args.stage_source), sha256=args.stage_source_sha256) if args.stage_source else None
        result = held_pam_preflight(args.root, stage_source=selected)
    elif args.action == 'stage-chat':
        result = stage_chat_sender(args.root, args.operation)
    elif args.action == 'hold':
        hold(args.root)
        return
    elif args.action == 'build':
        result = build(args.root, args.operation, args.manifest_sha256, args.expires_at)
    else:
        result = bind_capture(read(args.root/'build.json'), args.template, args.output)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
