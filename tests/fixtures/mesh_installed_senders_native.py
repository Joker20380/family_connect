"""Private installed-code capsule qualification; SSH peers are test doubles, not closure proofs."""
import base64
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import mesh_sender_retirement as sender
from scripts import mesh_http_retirement as http
from scripts import mesh_http_proof
from scripts import mesh_whole_state

ROOT = Path('/var/lib/fc-mesh-installed-senders')
BASE = sender.static.BASE
ACCESS = BASE/'friends-access'
PYTHON = ACCESS/'venv/bin/python'
OPERATION = ROOT/'operation'


def call(*arguments, check=True, **options):
    return subprocess.run(arguments, check=check, capture_output=True, text=True, timeout=30, **options)


def write(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(value.encode() if isinstance(value, str) else value)
    path.chmod(mode)


def wait(path):
    deadline = time.monotonic()+8
    while not path.exists():
        assert time.monotonic() < deadline, str(path)
        time.sleep(.025)


def guard():
    assert Path('/.dockerenv').exists()
    assert Path('/run/systemd/container').read_text().strip() == 'docker'
    assert os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert not any(line.split()[1] == '00000000' for line in Path('/proc/net/route').read_text().splitlines()[1:])


def configure():
    guard()
    sender.INPUT_CONTRACT = ROOT/'runtime-contract.json'
    sender.INPUT_CONTRACT_SHA256 = sender.digest(sender.INPUT_CONTRACT.read_bytes())


def controller(action):
    configure()
    if action.startswith('static-'):
        root = ROOT/'static-operation'
        pin = sender.digest(sender.read(root/'plan.json'))
        if action == 'static-replace-kill':
            original = os.replace
            def replace(source, target):
                original(source, target)
                os.kill(os.getpid(), signal.SIGKILL)
            sender.static.os.replace = replace
        if action == 'static-terminal-kill':
            original = sender.static.save
            def save(path, value):
                original(path, value)
                if path.name == 'closed.json':
                    os.kill(os.getpid(), signal.SIGKILL)
            sender.static.save = save
        print(json.dumps(sender.static.close(root, pin), sort_keys=True))
        return
    if action == 'prepare':
        value = sender.prepare(OPERATION, 'installed-senders-native', sender.digest((ROOT/'inputs.json').read_bytes()),
                               json.loads((ROOT/'deadline.json').read_bytes())['expires_at'])
    else:
        pin = sender.digest(sender.read(OPERATION/'plan.json'))
        if action == 'settle-kill':
            original = sender.save
            def save(path, value):
                original(path, value)
                if path.name == 'quiescent.json':
                    os.kill(os.getpid(), signal.SIGKILL)
            sender.save = save
            value = sender.settle(OPERATION, pin)
        else:
            value = getattr(sender, action)(OPERATION, pin)
    print(json.dumps(value, sort_keys=True))


def install(sources_path, runtime_path, units_path):
    guard()
    assert not ROOT.exists() and not BASE.exists()
    ROOT.mkdir(mode=0o700)
    source = json.loads(sources_path.read_bytes())
    runtime = json.loads(runtime_path.read_bytes())
    assert runtime['read_only'] and not runtime['publication_called'] and runtime['result'] == 'IMPORTS_RESOLVED'
    assert len(runtime['modules']) >= 86
    bindings = source['files'] | {entry['path']: entry for entry in runtime['modules'].values()}
    for spelling, binding in bindings.items():
        raw = base64.b64decode(binding['source'])
        assert hashlib.sha256(raw).hexdigest() == binding['sha256']
        path = Path(spelling)
        assert str(path).startswith(('/opt/apps/family_connect/', '/usr/lib/python3.14/')) or path == Path('/etc/python3.14/sitecustomize.py')
        if path.exists():
            assert sender.digest(path.read_bytes()) == binding['sha256']
        else:
            write(path, raw, binding['mode'])
            os.chown(path, binding['uid'], binding['gid'])
    for spelling, binding in source['parents'].items():
        path = Path(spelling)
        if path == BASE or BASE in path.parents:
            os.chown(path, binding['uid'], binding['gid'])
            path.chmod(binding['mode'])
    PYTHON.parent.mkdir(parents=True, exist_ok=True)
    PYTHON.symlink_to('/usr/bin/python3.14')
    write(ACCESS/'venv/pyvenv.cfg', 'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n')
    assert sender.digest(Path('/usr/bin/python3.14').read_bytes()) == '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
    units = json.loads(units_path.read_bytes())['units']
    for unit in sender.SERVICES:
        entry = units[str(sender.SYSTEMD_ROOT/unit)]
        assert sender.digest(entry['source'].encode()) == entry['binding']['sha256']
        write(sender.SYSTEMD_ROOT/unit, entry['source'], 0o644)
    for timer, unit in zip(sender.TIMERS, sender.SERVICES):
        write(sender.SYSTEMD_ROOT/timer, '[Timer]\nOnActiveSec=300\nUnit='+unit+'\n', 0o644)
    contract = json.loads(sender.INPUT_CONTRACT.read_bytes())
    contract['imports'] = {name: {key: entry[key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
                           for name, entry in runtime['modules'].items()}
    write(ROOT/'inputs.json', json.dumps(dict(sources=sender.digest(sources_path.read_bytes()),
        runtime=sender.digest(runtime_path.read_bytes()), units=sender.digest(units_path.read_bytes()),
        launchers={name: bindings[str(BASE/name)]['sha256'] for name in sender.LAUNCHERS},
        test_substitutions=['business data', 'credentials', 'peer commands', 'timer schedule'],
        downstream='SSH_TEST_DOUBLES_NOT_PRODUCTION_RECEIVERS')))
    return contract


def setup_peers():
    call('/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ACCESS/'chat-sync-key'))
    call('/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/'host-key'))
    host = (ROOT/'host-key.pub').read_text().split()
    write(ACCESS/'chat-known-hosts', '127.0.0.1 '+host[0]+' '+host[1]+'\n')
    write(ACCESS/'chat-node.json', json.dumps(dict(host='127.0.0.1', name='isolated-mailbox')))
    write(ROOT/'authorized_keys', (ACCESS/'chat-sync-key.pub').read_bytes())
    write(ROOT/'peer.py', '''import json,os,sys,time
from pathlib import Path
root=Path('/var/lib/fc-mesh-installed-senders')
name=os.environ['SSH_ORIGINAL_COMMAND']
value=json.load(sys.stdin)
with (root/(name+'.received')).open('x') as stream:
 json.dump(value,stream);stream.flush();os.fsync(stream.fileno())
if name=='chat-sync':
 sys.exit(1)
if name=='gateway-ru':
 sys.exit(1)
if name=='nl-amsterdam-1':
 while not (root/'release').exists():time.sleep(.02)
with (root/(name+'.effect')).open('x') as stream:
 json.dump(value,stream);stream.flush();os.fsync(stream.fileno())
print(json.dumps(dict(schema=1,node=name,result='applied')),flush=True)
''')
    write(ROOT/'sshd.conf', f'Port 22\nListenAddress 127.0.0.1\nHostKey {ROOT}/host-key\n'
          f'PidFile {ROOT}/sshd.pid\nAuthorizedKeysFile {ROOT}/authorized_keys\n'
          'PermitRootLogin yes\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nUsePAM no\n'
          f'ForceCommand /usr/bin/python3.14 -I -B {ROOT}/peer.py\n')
    Path('/run/sshd').mkdir(exist_ok=True)
    if call('/usr/bin/getent', 'passwd', 'sshd', check=False).returncode:
        call('/usr/sbin/useradd', '--system', '--home-dir', '/run/sshd', '--shell', '/usr/sbin/nologin', 'sshd')
    call('/usr/sbin/usermod', '-p', '*', 'root')
    call('/test-ssh/sshd', '-f', str(ROOT/'sshd.conf'), '-E', str(ROOT/'sshd.log'))
    commands = {node: ['/usr/bin/ssh', '-i', str(ACCESS/'chat-sync-key'), '-o', 'IdentitiesOnly=yes',
        '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
        '-o', 'UserKnownHostsFile='+str(ACCESS/'chat-known-hosts'), 'root@127.0.0.1', node]
        for node in ('gateway-ru', 'nl-amsterdam-1', 'nl-amsterdam-2')}
    command_path = BASE/'private-paid-transport-v2/commands.private.json'
    write(command_path, json.dumps(commands))
    return dict(path=str(command_path), sha256=sender.digest(command_path.read_bytes()), uid=0, gid=0, mode=0o600)


def prepare_http():
    archive = BASE/next(iter(sender.static.SOURCES))
    state = ROOT/'http-state'
    state.mkdir()
    gate = ROOT/'http-gate'
    call(str(PYTHON), '-I', '-c', 'import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
        'from control.capture_gate import initialize,MARKER;gate=initialize(sys.argv[2]);'
        '(gate.directory/"pending"/"historical-unknown").write_bytes(MARKER)', str(archive), str(gate))
    unit = 'fc-mesh-http-retirement-installed.service'
    write(sender.SYSTEMD_ROOT/unit, f'[Service]\nType=simple\nExecStart={PYTHON} -I {archive} '
          f'--root {state} --port 18219 --capture-gate {gate}\nRestart=no\n'
          'KillMode=mixed\nKillSignal=SIGTERM\nSendSIGKILL=no\nTimeoutStopSec=infinity\n', 0o644)
    call('systemctl', 'daemon-reload')
    call('systemctl', 'start', unit)
    deadline = time.monotonic()+8
    while not call('/usr/bin/ss', '-ltnH', 'sport = :18219').stdout:
        assert time.monotonic() < deadline
        time.sleep(.025)
    return http.prepare(ROOT/'http-operation', unit, archive)


def prepare_static(http_pin):
    metadata = sender.static.metadata
    sources = sender.static.SOURCES | sender.static.ALTERNATE_SOURCES
    parents = {}
    files = {}
    for name, pin in sources.items():
        path = BASE/name
        before = metadata(path.lstat())
        files[name] = dict(path=str(path), sha256=pin, before=before,
                          after=sender.static.CLOSED_METADATA if sender.static.legacy_metadata(name) else before)
        for parent in path.parents:
            info = parent.lstat()
            parents[str(parent)] = dict(before=metadata(info), after=dict(uid=0, gid=1000, mode=0o755)
                if parent == BASE else metadata(info), device=info.st_dev, inode=info.st_ino)
    plan = dict(schema='fc-mesh-static-close-plan-v3', operation='installed-senders-native', participant='RU',
        manifest_sha256=sender.digest((ROOT/'inputs.json').read_bytes()),
        source_sha256=sender.digest(Path(sender.static.__file__).read_bytes()),
        expires_at=json.loads((ROOT/'deadline.json').read_bytes())['expires_at'], files=files, parents=parents,
        http_retirement=dict(root=str(ROOT/'http-operation'), plan_sha256=http_pin,
                             source_sha256=sender.digest(Path(http.__file__).read_bytes())))
    write(ROOT/'static-plan.json', json.dumps(plan))
    pin = sender.digest((ROOT/'static-plan.json').read_bytes())
    sender.static.prepare(ROOT/'static-operation', ROOT/'static-plan.json', pin)
    return plan, pin


def main():
    if len(sys.argv) == 2:
        controller(sys.argv[1])
        return
    assert len(sys.argv) == 4
    contract = install(*(Path(value) for value in sys.argv[1:]))
    contract['commands'] = setup_peers()
    write(ROOT/'runtime-contract.json', json.dumps(contract))
    configure()
    sender.runtime_read()
    call(str(PYTHON), '-I', '-B', '-c', '''import sys
sys.path.insert(0,'/opt/apps/family_connect/friends-access/app')
from control.friends.access import Access
from control.friends.chat import ChatAccess
access=Access('/opt/apps/family_connect/friends-access/access.db');access.initialize();ChatAccess(access).initialize()
''')
    call(str(PYTHON), '-I', '-B', '-c', '''import sqlite3,sys
sys.path.insert(0,'/opt/apps/family_connect/private-paid-transport-v2/paid-reconcile.pyz')
from control.friends.paid_beta import migrate
with sqlite3.connect('/opt/apps/family_connect/friends-access/access.db') as database:
 database.execute('BEGIN IMMEDIATE');migrate(database)
''')
    with sqlite3.connect(ACCESS/'access.db') as database:
        for index, revoked in enumerate((0, 1)):
            device = str(index+1)*32
            database.execute('INSERT INTO devices VALUES (?,?,?,?,?)', (device, 'test-public-'+str(index),
                base64.b64encode(bytes([index+1])*32).decode(), '00000000-0000-4000-8000-'+str(index+1)*12, revoked))
            database.execute('INSERT INTO invites VALUES (?,?,?)', ('test-invite-'+str(index), device, revoked))
    write(ROOT/'deadline.json', json.dumps(dict(expires_at=int(time.time())+120)))
    http_pin = prepare_http()
    static_plan, static_pin = prepare_static(http_pin)
    call('systemctl', 'daemon-reload')
    for unit in sender.UNITS:
        call('systemctl', 'start', '--no-block', unit)
    wait(ROOT/'chat-sync.received')
    wait(ROOT/'nl-amsterdam-1.received')
    cli = [sys.executable, '-I', '-B', __file__]
    call(*cli, 'prepare')
    call(*cli, 'fence')
    pin = sender.digest(sender.read(OPERATION/'plan.json'))
    assert sender.observe(OPERATION, pin)['result'] == 'RETIRING'
    assert not (ROOT/'nl-amsterdam-2.received').exists()
    http.save(ROOT/'http-operation/deadline.json', dict(plan=http_pin, expires_at=static_plan['expires_at']))
    http.retire(ROOT/'http-operation', http_pin, 120)
    for action in ('static-replace-kill', 'static-terminal-kill'):
        crash = call(*cli, action, check=False)
        assert crash.returncode == -signal.SIGKILL, crash.stderr
    call(*cli, 'static-close')
    write(ROOT/'release', b'')
    crash = call(*cli, 'settle-kill', check=False)
    assert crash.returncode == -signal.SIGKILL, crash.stderr
    first = call(*cli, 'settle').stdout
    received = {path.name: path.read_bytes() for path in ROOT.glob('*.received')}
    assert set(received) == {'chat-sync.received', 'gateway-ru.received', 'nl-amsterdam-1.received', 'nl-amsterdam-2.received'}
    assert (ROOT/'nl-amsterdam-1.effect').exists() and (ROOT/'nl-amsterdam-2.effect').exists()
    for node in ('gateway-ru', 'nl-amsterdam-1', 'nl-amsterdam-2'):
        decisions = json.loads(received[node+'.received'])['paid']['decisions']
        assert [entry['allowed'] for entry in decisions] == [True, False]
        assert all(entry['observed_at'] < entry['valid_until'] <= entry['observed_at']+120 for entry in decisions)
    with sqlite3.connect(ACCESS/'access.db') as database:
        assert database.execute('SELECT value FROM chat_sequence WHERE id=1').fetchone()[0] == 1
    assert call(*cli, 'settle').stdout == first
    assert {path.name: path.read_bytes() for path in ROOT.glob('*.received')} == received
    for unit in sender.SERVICES:
        assert call('systemctl', 'start', unit, check=False).returncode != 0
    for name in sender.static.SOURCES | sender.static.ALTERNATE_SOURCES:
        closed = call(str(PYTHON), '-I', '-B', str(BASE/name), check=False)
        assert closed.returncode == 75 and closed.stderr == 'MESH_OLD_OWNER_CLOSED\n'
    http_proof = mesh_http_proof.attest(ROOT/'http-operation', http_pin, static_plan['operation'],
        static_plan['manifest_sha256'], static_plan['expires_at'], static_plan['http_retirement']['source_sha256'],
        static_close=(ROOT/'static-operation', static_pin))
    assert http_proof['pending_count'] == 1 and http_proof['history'] == 'PRESERVED_NOT_SETTLED'
    write(ROOT/'http-proof.json', json.dumps(http_proof))
    try:
        mesh_whole_state.inventory({'access': str(ACCESS)}, http.Budget(static_plan['expires_at']))
    except ValueError as error:
        assert str(error) == 'UNSAFE_STATE_ENTRY'
        assert (ACCESS/'venv/bin/python').is_symlink()
        write(ROOT/'capture-layout-refusal.json', json.dumps(dict(operation=static_plan['operation'],
            manifest_sha256=static_plan['manifest_sha256'], expires_at=static_plan['expires_at'],
            cause=str(error), capture_created=False, admission_permitted=False)))
    else:
        raise AssertionError('Installed runtime symlink must not pass the state-only inventory contract')
    print(json.dumps(dict(result='INSTALLED_SENDERS_LOCAL_PASS', closure='NOT_ATTESTED',
        runtime_bindings=len(contract['imports']), sequence=1, late_paid_dispatch=True,
        lost_chat_ack_not_replayed=True, replacement_controller=True, terminal_repeat=True,
        static_paths=15, http_history='PRESERVED_NOT_SETTLED', capture_preflight='UNSAFE_STATE_ENTRY')))


if __name__ == '__main__':
    main()
