"""Disposable PID1/PAM/native-engine substrate; this fixture never declares closure."""
import argparse
import base64
import hashlib
import json
import os
import pwd
import grp
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.mesh_whole_state import RECEIVERS
from scripts import mesh_sender_retirement as sender

ROOT = Path('/var/lib/fc-mesh-transfer-native')
CANONICAL = Path('/opt/apps/family_connect/friends-awg')
ENGINE_PINS = dict(awg='906d6795af1dd4adee7b11bf1e7fa133d4795c8a8d6e2099b34a026f810a3278',
                   **{'amneziawg-go': 'e7f00e47d6df853ade5dcd2fe79240f01ff897d75088c768316a444c27c87e0f'},
                   xray='4f7a4436f86798bbb5c875014e352021a1673710a45e170ccc507c5f59341940')
NODES = dict(RU=('gateway-ru', 11), NL1=('nl-amsterdam-1', 12), NL2=('nl-amsterdam-2', 13))


def call(*arguments, check=True, **options):
    result = subprocess.run(arguments, check=False, capture_output=True, timeout=20, **options)
    if check and result.returncode:
        raise RuntimeError('FIXTURE_COMMAND_REFUSED: '+repr(arguments)+': '+result.stderr.decode(errors='replace'))
    return result


def write(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (value if isinstance(value, str) else json.dumps(value, sort_keys=True)).encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(mode)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure(path, value, mode=0o600):
    raw = value if isinstance(value, bytes) else (value if isinstance(value, str) else json.dumps(value, sort_keys=True)).encode()
    if path.exists():
        assert path.read_bytes() == raw and path.stat().st_mode & 0o777 == mode
    else:
        write(path, raw, mode)


def guard():
    assert os.geteuid() == 0 and Path('/.dockerenv').exists()
    assert Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert Path('/run/systemd/container').read_text().strip() == 'docker'
    assert not any(line.split()[1] == '00000000' for line in Path('/proc/net/route').read_text().splitlines()[1:])
    assert shutil.disk_usage('/var/lib').free > 512 * 1024 * 1024
    assert call('systemctl', 'is-active', 'dbus', 'systemd-logind', 'systemd-journald').returncode == 0


def extract_member(archive, relative, destination, expected):
    with tarfile.open(archive, 'r:*') as source:
        item = source.getmember(relative)
        assert item.isfile() and item.size <= 64 * 1024 * 1024
        raw = source.extractfile(item).read()
    assert hashlib.sha256(raw).hexdigest() == expected
    write(destination, raw, 0o755 if destination.name in ENGINE_PINS else 0o600)


def unit(name, definition):
    assert name.startswith('fc-mesh-') and name.endswith('.service')
    write(Path('/etc/systemd/system') / name, definition, 0o644)


def names(participant):
    suffix = participant.lower()
    return dict(network='fc-mesh-transfer-net-'+suffix+'.service',
                awg='fc-mesh-downstream-awg-'+suffix+'.service',
                tcp='fc-mesh-downstream-tcp-'+suffix+'.service',
                ssh='fc-mesh-transfer-ssh-'+suffix+'.service',
                watch='fc-mesh-transfer-paid-'+suffix+'.service')


def process(unit_name):
    raw = call('systemctl', 'show', unit_name, '-p', 'MainPID,InvocationID,ActiveState,ControlGroup').stdout.decode()
    return dict(line.split('=', 1) for line in raw.splitlines())


def configure(participant, nl_archive, ru_archive):
    node, address = NODES[participant]
    root = ROOT / participant
    root.mkdir(mode=0o755)
    awg, tcp = root/'awg', root/'tcp'
    awg.mkdir(mode=0o755)
    tcp.mkdir(mode=0o755)
    (root/'uapi').mkdir(mode=0o755)
    native, paid = RECEIVERS[participant]
    archive = ru_archive if participant == 'RU' else nl_archive
    extract_member(archive, str(CANONICAL/'awg-gateway.py').lstrip('/'), awg/'awg-gateway.py', native)
    extract_member(archive, str(CANONICAL/'paid-transport.pyz').lstrip('/'), awg/'paid-transport.pyz', paid)
    for binary, expected in ENGINE_PINS.items():
        relative = CANONICAL.parent/'friends-tcp/xray' if binary == 'xray' else CANONICAL/binary
        extract_member(nl_archive, str(relative).lstrip('/'), (tcp if binary == 'xray' else awg)/binary, expected)
    private = call(str(awg/'awg'), 'genkey').stdout.decode().strip()
    write(awg/'server.conf', '[Interface]\nPrivateKey = '+private+'\nListenPort = 51820\n')
    del private
    write(awg/'settings.json', dict(network='10.254.90.0/24', address='10.254.90.1/24', external='lo'))
    write(awg/'transport-enforcement.json', dict(schema=1, profile='paid-transports-v2', node=node, enabled=True))
    write(awg/'transport-state.json', dict(schema=1, node=node, records={}, observed_at=int(time.time())))
    with sqlite3.connect(awg/'peers.db') as database:
        database.execute('CREATE TABLE peers(id INTEGER PRIMARY KEY AUTOINCREMENT,public TEXT UNIQUE NOT NULL)')
    call('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(tcp/'tls.key'),
         '-out', str(tcp/'tls.pem'), '-subj', '/CN=isolated.invalid', '-days', '1')
    os.chown(tcp/'tls.key', 0, 981)
    (tcp/'tls.key').chmod(0o640)
    configuration = dict(log=dict(loglevel='warning'), api=dict(tag='api', services=['HandlerService']),
        inbounds=[dict(tag='friends', listen='127.0.0.1', port=24443, protocol='vless',
            settings=dict(clients=[], decryption='none'), streamSettings=dict(network='tcp', security='tls',
            tlsSettings=dict(certificates=[dict(certificateFile=str(CANONICAL.parent/'friends-tcp/tls.pem'),
                                               keyFile=str(CANONICAL.parent/'friends-tcp/tls.key'))]))),
            dict(tag='api', listen='127.0.0.1', port=18085, protocol='dokodemo-door', settings=dict(address='127.0.0.1'))],
        outbounds=[dict(protocol='freedom', tag='direct')],
        routing=dict(rules=[dict(type='field', inboundTag=['api'], outboundTag='api')]))
    write(tcp/'server.json', configuration, 0o644)
    units = names(participant)
    shutil.copyfile('/usr/bin/systemctl', root/'systemctl-real')
    (root/'systemctl-real').chmod(0o755)
    mapping = {'family-connect-friends-tcp.service': units['tcp'], 'family-connect-friends-awg.service': units['awg']}
    wrapper = '#!/usr/bin/python3\nimport os,sys\n'
    wrapper += 'mapping='+repr(mapping)+'\narguments=sys.argv[1:]\n'
    wrapper += 'assert arguments[:1]==["restart"] or arguments[:2] in (["--no-block","stop"],["is-active","--quiet"])\n'
    wrapper += 'assert all(name in mapping for name in arguments[1 if arguments[0]=="restart" else 2:])\n'
    wrapper += 'os.execv('+repr(str(root/'systemctl-real'))+',['+repr(str(root/'systemctl-real'))+']+[mapping.get(name,name) for name in arguments])\n'
    write(root/'systemctl', wrapper, 0o755)
    common = f'''PrivateNetwork=yes
ProtectSystem=strict
ProtectControlGroups=yes
NoNewPrivileges=yes
ReadWritePaths={root} {CANONICAL} {CANONICAL.parent}/friends-tcp /run/amneziawg /run/sshd
BindPaths={awg}:{CANONICAL} {tcp}:{CANONICAL.parent}/friends-tcp {root}/uapi:/run/amneziawg
BindReadOnlyPaths={root}/systemctl:/usr/bin/systemctl
Environment=GOMAXPROCS=1
Restart=no
SendSIGKILL=no
TimeoutStopSec=10
MemoryMax=128M
TasksMax=48
StandardOutput=journal
StandardError=journal
'''
    unit(units['network'], '[Service]\nType=exec\nExecStart=/usr/bin/sleep infinity\n'+common)
    for name, start, user in [('awg', f'/usr/bin/python3 {CANONICAL}/awg-gateway.py run', ''),
                              ('tcp', f'{CANONICAL.parent}/friends-tcp/xray run -config {CANONICAL.parent}/friends-tcp/server.json',
                               'User=fc-friends\nGroup=fc-friends\n')]:
        definition = f'[Unit]\nJoinsNamespaceOf={units["network"]}\n[Service]\nType=simple\nExecStart={start}\n'+common+user
        if name == 'tcp':
            definition += f'ExecStartPre=+/usr/bin/python3 {CANONICAL}/awg-gateway.py paid-preflight\n'
        unit(units[name], definition)
    unit(units['watch'], f'[Unit]\nJoinsNamespaceOf={units["network"]}\n[Service]\nType=notify\nNotifyAccess=main\nExecStart=/usr/bin/python3 {CANONICAL}/awg-gateway.py paid-watch\n'+common)
    call('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(root/'host'))
    write(root/'authorized_keys', 'restrict,command="/usr/bin/python3 '+str(CANONICAL)+'/awg-gateway.py register" '+(ROOT/'client.pub').read_text())
    write(root/'sshd.conf', f'''Port 22
ListenAddress 10.254.93.{address}
HostKey {root}/host
PidFile {root}/sshd.pid
AuthorizedKeysFile {root}/authorized_keys
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
UsePAM yes
StrictModes yes
LogLevel VERBOSE
''')
    unit(units['ssh'], f'[Unit]\nJoinsNamespaceOf={units["network"]}\n[Service]\nType=exec\nExecStart=/usr/sbin/sshd -D -f {root}/sshd.conf\n'+common)
    return dict(participant=participant, node=node, address='10.254.93.'+str(address), units=units,
                receiver_sha256=native, paid_sha256=paid, host_key=(root/'host.pub').read_text().split()[:2])


def setup(nl_archive, ru_archive):
    guard()
    assert not ROOT.exists()
    ROOT.mkdir(mode=0o755)
    for directory in (CANONICAL, CANONICAL.parent/'friends-tcp', Path('/run/amneziawg'), Path('/run/sshd')):
        directory.mkdir(parents=True, exist_ok=True)
    call('groupadd', '-g', '981', 'fc-friends')
    call('useradd', '--system', '-u', '994', '-g', '981', '--home-dir', '/nonexistent', '--shell', '/usr/sbin/nologin', 'fc-friends')
    call('usermod', '-p', '*', 'root')
    call('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/'client'))
    nodes = {participant: configure(participant, nl_archive, ru_archive) for participant in NODES}
    call('ip', 'link', 'add', 'fc-rig', 'type', 'bridge')
    call('ip', 'address', 'add', '10.254.93.1/24', 'dev', 'fc-rig')
    call('ip', 'link', 'set', 'fc-rig', 'up')
    call('systemctl', 'daemon-reload')
    for participant, details in nodes.items():
        units = details['units']
        call('systemctl', 'start', units['network'])
        pid = process(units['network'])['MainPID']
        outside, inside = 'fc-'+participant.lower(), 'peer-'+participant.lower()
        call('ip', 'link', 'add', outside, 'type', 'veth', 'peer', 'name', inside)
        call('ip', 'link', 'set', outside, 'master', 'fc-rig')
        call('ip', 'link', 'set', outside, 'up')
        call('ip', 'link', 'set', inside, 'netns', pid)
        call('nsenter', '-t', pid, '-n', 'ip', 'address', 'add', details['address']+'/24', 'dev', inside)
        call('nsenter', '-t', pid, '-n', 'ip', 'link', 'set', inside, 'up')
        call('nsenter', '-t', pid, '-n', 'sysctl', '-w', 'net.ipv4.ip_forward=1')
        for name in ('awg', 'tcp', 'ssh'):
            call('systemctl', 'start', units[name])
    write(ROOT/'known_hosts', ''.join(item['address']+' '+' '.join(item['host_key'])+'\n' for item in nodes.values()))
    write(ROOT/'substrate.json', dict(nodes=nodes, engine_pins=ENGINE_PINS, closure='NOT_ATTESTED',
        operation=None, source_sha256=sha(Path(__file__)), machine_id=Path('/etc/machine-id').read_text().strip(),
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip()))
    print(json.dumps(dict(result='NATIVE_SUBSTRATE_STARTED', closure='NOT_ATTESTED', participants=list(nodes))))


def readback():
    guard()
    result = {}
    for participant in NODES:
        units = names(participant)
        observations = {name: process(unit_name) for name, unit_name in units.items()}
        awg_pid = observations['awg']['MainPID']
        network_pid = observations['network']['MainPID']
        result[participant] = dict(units=observations,
            awg=call('nsenter', '-t', awg_pid, '-m', '-n', str(CANONICAL/'awg'), 'show', 'fcopen31', 'allowed-ips').stdout.decode(),
            tcp=json.loads(call('nsenter', '-t', network_pid, '-n', str(ROOT/participant/'tcp/xray'),
                           'api', 'inbounduser', '--server=127.0.0.1:18085', '-tag=friends').stdout))
    print(json.dumps(dict(result='ENGINE_READBACK_ONLY_NOT_CLOSURE', nodes=result)))


def stage_senders(sources_path, runtime_path, units_path):
    guard()
    sources = json.loads(sources_path.read_bytes())
    runtime = json.loads(runtime_path.read_bytes())
    assert runtime['read_only'] and not runtime['publication_called'] and len(runtime['modules']) == 256
    bindings = sources['files'] | {entry['path']: entry for entry in runtime['modules'].values()}
    for spelling, binding in bindings.items():
        raw = base64.b64decode(binding['source'])
        assert hashlib.sha256(raw).hexdigest() == binding['sha256']
        location = Path(spelling)
        assert spelling.startswith(('/opt/apps/family_connect/', '/usr/lib/python3.14/')) or spelling == '/etc/python3.14/sitecustomize.py'
        if location.exists():
            assert sha(location) == binding['sha256']
        else:
            write(location, raw, binding['mode'])
            os.chown(location, binding['uid'], binding['gid'])
    for spelling, binding in sources['parents'].items():
        location = Path(spelling)
        if location == sender.static.BASE or sender.static.BASE in location.parents:
            os.chown(location, binding['uid'], binding['gid'])
            location.chmod(binding['mode'])
    access = sender.static.BASE/'friends-access'
    python = access/'venv/bin/python'
    python.parent.mkdir(parents=True, exist_ok=True)
    if not python.exists():
        python.symlink_to('/usr/bin/python3.14')
    assert python.is_symlink() and python.resolve() == Path('/usr/bin/python3.14')
    configuration = 'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n'
    if not (access/'venv/pyvenv.cfg').exists():
        write(access/'venv/pyvenv.cfg', configuration)
    assert (access/'venv/pyvenv.cfg').read_text() == configuration
    assert sha(Path('/usr/bin/python3.14')) == '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
    units = json.loads(units_path.read_bytes())['units']
    for name in sender.SERVICES:
        entry = units[str(sender.SYSTEMD_ROOT/name)]
        assert hashlib.sha256(entry['source'].encode()).hexdigest() == entry['binding']['sha256']
        write(sender.SYSTEMD_ROOT/name, entry['source'], 0o644)
    for timer, name in zip(sender.TIMERS, sender.SERVICES):
        write(sender.SYSTEMD_ROOT/timer, '[Timer]\nOnActiveSec=300\nUnit='+name+'\n', 0o644)
    nodes = json.loads((ROOT/'substrate.json').read_bytes())['nodes']
    write(access/'chat-sync-key', (ROOT/'client').read_bytes())
    write(access/'chat-known-hosts', (ROOT/'known_hosts').read_bytes())
    commands = {entry['node']: ['/usr/bin/ssh', '-i', str(ROOT/'client'), '-o', 'IdentitiesOnly=yes',
        '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile='+str(ROOT/'known_hosts'),
        'root@'+entry['address'], 'register'] for entry in nodes.values()}
    commands_path = sender.static.BASE/'private-paid-transport-v2/commands.private.json'
    write(commands_path, commands)
    contract = json.loads(sender.INPUT_CONTRACT.read_bytes())
    contract['commands'] = dict(path=str(commands_path), sha256=sha(commands_path), uid=0, gid=0, mode=0o600)
    contract['imports'] = {name: {key: entry[key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
                           for name, entry in runtime['modules'].items()}
    write(ROOT/'sender-runtime-contract.json', contract)
    call(str(python), '-I', '-B', '-c', '''import sys
sys.path.insert(0,'/opt/apps/family_connect/friends-access/app')
from control.friends.access import Access
from control.friends.chat import ChatAccess
access=Access('/opt/apps/family_connect/friends-access/access.db');access.initialize();ChatAccess(access).initialize()
''')
    call(str(python), '-I', '-B', '-c', '''import sys
sys.path.insert(0,'/opt/apps/family_connect/private-paid-transport-v2/paid-reconcile.pyz')
from control.friends.paid_beta import migrate
import sqlite3
with sqlite3.connect('/opt/apps/family_connect/friends-access/access.db') as database:
 database.execute('BEGIN IMMEDIATE');migrate(database)
''')
    call('systemctl', 'daemon-reload')
    print(json.dumps(dict(result='INSTALLED_SENDERS_STAGED_INACTIVE', runtime_bindings=256, closure='NOT_ATTESTED')))


def probe_pam():
    guard()
    nodes = json.loads((ROOT/'substrate.json').read_bytes())['nodes']
    processes = {}
    for participant, details in nodes.items():
        arguments = ['/usr/bin/ssh', '-F', '/dev/null', '-i', str(ROOT/'client'), '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=3',
            '-o', 'UserKnownHostsFile='+str(ROOT/'known_hosts'), 'root@'+details['address'], 'register']
        processes[participant] = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    observations = []
    deadline = time.monotonic()+12
    while time.monotonic() < deadline:
        sessions = json.loads(call('loginctl', 'list-sessions', '--json=short').stdout)
        observations = [dict(session=entry, properties=call('loginctl', 'show-session', str(entry['session']),
            '--all').stdout.decode()) for entry in sessions]
        observations = [entry for entry in observations if 'Remote=yes' in entry['properties'] and 'Service=sshd' in entry['properties']]
        if len(observations) == 3:
            break
        assert all(process.poll() is None for process in processes.values()), 'SSH_EXIT_BEFORE_ACCEPTED_INPUT'
        time.sleep(.1)
    attempt = str(time.time_ns())
    write(ROOT/('pam-infrastructure-'+attempt+'.private.json'), observations)
    assert len(observations) == 3, 'THREE_ACTUAL_PAM_SCOPES_REQUIRED'
    replies = {}
    for participant, process_handle in processes.items():
        now = int(time.time())
        public = base64.b64encode(b'c'*32).decode()
        device = 'b'*32
        tcpid = '00000000-0000-0000-0000-000000000001'
        decision = dict(device=device, public_key=public, tcp_id=tcpid, cohort=False, revision=0,
            state='noncohort', identity_allowed=True, allowed=True, paid_until=None, grace_until=None,
            observed_at=now, valid_until=now+120)
        request = dict(device=device, public_key=public, tcp_id=tcpid,
            paid=dict(schema=1, profile='paid-transports-v2', node=nodes[participant]['node'],
                      observed_at=now, decisions=[decision]))
        output, error = process_handle.communicate(json.dumps(request).encode(), timeout=20)
        replies[participant] = dict(returncode=process_handle.returncode, stdout=output.decode(), stderr=error.decode())
    write(ROOT/'registration-infrastructure.private.json', replies)
    assert all(value['returncode'] == 0 for value in replies.values()), 'ACTUAL_NATIVE_REGISTRATION_REFUSED'
    print(json.dumps(dict(result='PAM_NATIVE_REGISTRATION_COMPONENT_PASS', closure='NOT_ATTESTED', sessions=3)))


def stage_mailbox(code_archive, native_archive):
    guard()
    from control.capture_mailbox import IMPORTS, NATIVE
    mailbox = CANONICAL.parent/'mailbox-pilot'
    mailbox.mkdir(mode=0o755, exist_ok=True)
    assert not (mailbox/'node.identity').exists(), 'PARTIAL_MAILBOX_IDENTITY_RETAINED'
    app = mailbox/'app'
    app.mkdir(mode=0o755, exist_ok=True)
    selected = ['__init__.py', 'chat.py', 'codec.py', 'mailbox.py', 'membership.py', 'relay.py', 'server.py', 'store.py', 'requirements.lock']
    installed = {}
    with tarfile.open(code_archive) as source:
        for name in selected:
            member = source.getmember('opt/apps/family_connect/mailbox-pilot/app/messenger/'+name)
            assert member.isfile() and member.size < 256*1024
            raw = source.extractfile(member).read()
            location = app/'messenger'/name
            if location.exists():
                assert location.read_bytes() == raw
            else:
                write(location, raw, 0o644)
            installed[name] = sha(location)
    (app/'messenger').chmod(0o755)
    for name, checksum in IMPORTS:
        assert sha(app/name) == checksum
    if not (mailbox/'accept_membership.py').exists():
        extract_member(native_archive, 'opt/apps/family_connect/mailbox-pilot/accept_membership.py', mailbox/'accept_membership.py', NATIVE)
    assert sha(mailbox/'accept_membership.py') == NATIVE
    try:
        assert grp.getgrnam('fc-mailbox').gr_gid == 982
    except KeyError:
        call('groupadd', '-g', '982', 'fc-mailbox')
    try:
        conflict = pwd.getpwuid(996)
        assert conflict.pw_name in ('sshd', 'fc-mailbox')
        if conflict.pw_name == 'sshd':
            assert not call('pgrep', '-u', '996', check=False).stdout
            call('usermod', '-u', '60000', 'sshd')
    except KeyError:
        pass
    try:
        account = pwd.getpwnam('fc-mailbox')
        assert (account.pw_uid, account.pw_gid) == (996, 982)
    except KeyError:
        call('useradd', '--system', '-u', '996', '-g', '982', '--home-dir', '/nonexistent', '--shell', '/usr/sbin/nologin', 'fc-mailbox')
    state = mailbox/'state'
    state.mkdir(mode=0o750, exist_ok=True)
    if not os.path.ismount(state):
        call('mount', '-t', 'tmpfs', '-o', 'size=32m,mode=0750,uid=996,gid=982', 'fc-mesh-fixture-mailbox', str(state))
    ensure(state/'.volume-id', '1'*32+'\n', 0o644)
    (state/'rns').mkdir(mode=0o750, exist_ok=True)
    os.chown(state/'rns', 996, 982)
    ensure(state/'rns/config', '[reticulum]\n  enable_transport = No\n  share_instance = No\n[interfaces]\n  [[TCP Server Interface]]\n    type = TCPServerInterface\n    enabled = Yes\n    listen_ip = 127.0.0.1\n    listen_port = 4242\n', 0o644)
    python = mailbox/'venv/bin/python'
    assert python.is_symlink() and python.resolve() == Path('/usr/bin/python3.14')
    call(str(python), '-I', '-B', '-c', '''import json,os,sys,RNS
from pathlib import Path
root=Path(sys.argv[1]);node=RNS.Identity();diagnostic=RNS.Identity()
(root/'node.identity').write_bytes(node.get_private_key());os.chown(root/'node.identity',0,982);(root/'node.identity').chmod(0o640)
settings=dict(volume_id='1'*32,public_key=node.get_public_key().hex(),allowed_public=[diagnostic.get_public_key().hex()])
(root/'settings.json').write_text(json.dumps(settings));(root/'settings.json').chmod(0o644)
(root/'bootstrap.json').write_text(json.dumps(dict(server='10.254.93.12',port=4242,public_key=settings['public_key'])));(root/'bootstrap.json').chmod(0o600)
''', str(mailbox))
    write(mailbox/'fixture-start.py', 'import sys,runpy\nsys.path.insert(0,'+repr(str(app))+')\nrunpy.run_module("messenger.server",run_name="__main__")\n', 0o644)
    definition = f'''[Unit]
JoinsNamespaceOf={names('NL1')['network']}
[Service]
Type=simple
User=fc-mailbox
Group=fc-mailbox
ExecStart={python} -I -B {mailbox}/fixture-start.py --settings {mailbox}/settings.json
PrivateNetwork=yes
ProtectSystem=strict
ReadWritePaths={state}
NoNewPrivileges=yes
MemoryMax=128M
TasksMax=48
Restart=no
'''
    write(Path('/etc/systemd/system/family-connect-mailbox.service'), definition, 0o644)
    call('systemctl', 'daemon-reload')
    call('systemctl', 'start', 'family-connect-mailbox.service')
    deadline = time.monotonic()+10
    while True:
        observed = process('family-connect-mailbox.service')
        assert observed['ActiveState'] in ('active', 'activating'), 'MAILBOX_START_FAILED'
        raw = call('journalctl', '--no-pager', '-o', 'cat', '-n', '8', '_SYSTEMD_INVOCATION_ID='+observed['InvocationID']).stdout
        if b'"event": "ready"' in raw:
            break
        assert time.monotonic() < deadline, 'MAILBOX_READINESS_DEADLINE'
        time.sleep(.1)
    call('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/'chat-client'))
    keys = ROOT/'NL1/authorized_keys'
    retained = keys.read_bytes()
    write(ROOT/'NL1/authorized_keys.before-mailbox', retained)
    keys.write_bytes(retained+('restrict,command="/usr/bin/python3 -B '+str(mailbox)+'/accept_membership.py" '+(ROOT/'chat-client.pub').read_text()).encode())
    ssh_unit = names('NL1')['ssh']
    dropin = Path('/etc/systemd/system')/(ssh_unit+'.d')
    dropin.mkdir(mode=0o755)
    write(dropin/'mailbox.conf', '[Service]\nReadWritePaths='+str(mailbox)+'\n', 0o644)
    call('systemctl', 'daemon-reload')
    call('systemctl', 'restart', ssh_unit)
    access = sender.static.BASE/'friends-access'
    old_key = access/'chat-sync-key'
    write(ROOT/'chat-sync-key.before-mailbox', old_key.read_bytes())
    old_key.write_bytes((ROOT/'chat-client').read_bytes())
    bootstrap = json.loads((mailbox/'bootstrap.json').read_bytes())
    write(access/'chat-node.json', dict(host=bootstrap['server'], port=bootstrap['port'], public_key=bootstrap['public_key']))
    write(ROOT/'mailbox-runtime.json', dict(files=installed, native=NATIVE, user=dict(uid=996, gid=982),
        service='family-connect-mailbox.service', production_support_wrapper='NOT_EXECUTED_ISOLATED_APPLICATION_SCOPE'))
    print(json.dumps(dict(result='ACTUAL_MAILBOX_APPLICATION_STAGED', closure='NOT_ATTESTED')))


def additional_runtime(archive_path, pin):
    guard()
    assert sha(archive_path) == pin
    prefix = 'opt/apps/family_connect/friends-access/venv/lib/python3.14/site-packages/cryptography/'
    records = {}
    with tarfile.open(archive_path) as archive:
        members = archive.getmembers()
        assert len(members) <= 256
        for item in members:
            assert item.name.rstrip('/')+'/' == prefix or item.name.startswith(prefix)
            assert '..' not in Path(item.name).parts and item.uid == 0 and item.gid == 0 and not item.mode & 0o022
            if item.isdir():
                continue
            assert item.isfile() and item.size <= 32*1024*1024
            raw = archive.extractfile(item).read()
            destination = Path('/')/item.name
            if destination.exists():
                assert destination.read_bytes() == raw
            else:
                write(destination, raw, item.mode)
            records[str(destination)] = dict(sha256=sha(destination), uid=0, gid=0, mode=item.mode)
    write(ROOT/'additional-crypto-bindings.json', dict(archive_sha256=pin, files=records,
        reason='Actual installed RNS identity creation lazily imports cryptography.hazmat.backends'))
    print(json.dumps(dict(result='ADDITIONAL_INSTALLED_RUNTIME_BOUND', files=len(records))))


def mailbox_runtime(archive_path, pin):
    guard()
    assert sha(archive_path) == pin
    mailbox = CANONICAL.parent/'mailbox-pilot'
    runtime = mailbox/'venv'
    site = runtime/'lib/python3.14/site-packages'
    site.mkdir(parents=True, mode=0o755)
    records = {}
    with tarfile.open(archive_path) as archive:
        members = archive.getmembers()
        assert len(members) <= 512
        for item in members:
            assert item.name.split('/')[0] in ('RNS', 'LXMF', 'cryptography', '_cffi_backend.cpython-314-x86_64-linux-gnu.so')
            assert '..' not in Path(item.name).parts and item.uid == 0 and item.gid == 0 and not item.mode & 0o022
            if item.isdir():
                continue
            assert item.isfile() and item.size <= 32*1024*1024
            raw = archive.extractfile(item).read()
            destination = site/item.name
            write(destination, raw, item.mode)
            records[str(destination)] = dict(sha256=sha(destination), uid=0, gid=0, mode=item.mode)
    for folder in site.rglob('*'):
        if folder.is_dir():
            folder.chmod(0o755)
    for folder in (runtime, runtime/'lib', runtime/'lib/python3.14', site):
        folder.chmod(0o755)
    (runtime/'bin').mkdir(mode=0o755)
    (runtime/'bin/python').symlink_to('/usr/bin/python3.14')
    write(runtime/'pyvenv.cfg', 'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n', 0o644)
    write(ROOT/'mailbox-runtime-bindings.json', dict(archive_sha256=pin, files=records))
    print(json.dumps(dict(result='INSTALLED_MAILBOX_RUNTIME_STAGED', files=len(records))))


def stage_mesh_core(binary, expected):
    guard()
    assert sha(binary) == expected and binary.stat().st_uid == 0
    installed = ROOT/'mesh-core-publisher'
    write(installed, binary.read_bytes(), 0o755)
    readiness = ROOT/'mesh-relay-ready.py'
    write(readiness, Path(__file__).with_name('mesh_transfer_relay_ready.py').read_bytes(), 0o644)
    consumers = {}
    for participant in ('NL1', 'NL2'):
        root = ROOT/participant
        profile_parent, publisher_parent = root/'mesh-profile', root/'mesh'
        profile_parent.mkdir(mode=0o750)
        os.chown(profile_parent, 0, 981)
        publisher_parent.mkdir(mode=0o1770)
        os.chown(publisher_parent, 0, 981)
        publisher_parent.chmod(0o1770)
        profile, directory = profile_parent/'profile.json', publisher_parent/'directory.json'
        suffix = participant.lower()
        relay = 'fc-mesh-transfer-relay-'+suffix+'.service'
        consumer = 'fc-mesh-transfer-mesh-'+suffix+'.service'
        network = names(participant)['network']
        network_settings = 'JoinsNamespaceOf='+network+'\n'
        unit(relay, '[Unit]\nRequires='+network+'\nAfter='+network+'\n'+network_settings+
             '[Service]\nUser=fc-friends\nGroup=fc-friends\nPrivateNetwork=yes\n'+
             'ExecStart='+str(installed)+' -mode relay -listen 127.0.0.1:19090\n'+
             'Environment=FC_LOCAL_CORE=1\nNoNewPrivileges=yes\nUMask=0077\nRestart=no\n')
        unit(consumer, '[Unit]\nRequires='+relay+'\nAfter='+relay+'\n'+network_settings+
             '[Service]\nUser=fc-friends\nGroup=fc-friends\nPrivateNetwork=yes\n'+
             'ExecStartPre=/usr/bin/python3.14 -I -B '+str(readiness)+'\n'+
             'ExecStart='+str(installed)+' -mode gateway -listen 127.0.0.1:18444'+
             ' -relay 127.0.0.1:19090 -family-config '+str(profile)+
             ' -directory-export '+str(directory)+' -duration 1h'+
             ' -echo 127.0.0.1:4242 -https 127.0.0.1:8443\nEnvironment=FC_LOCAL_CORE=1\n'+
             'NoNewPrivileges=yes\nUMask=0077\nRestart=no\n')
        contracts = []
        for path in (installed, readiness, Path('/etc/systemd/system')/consumer, Path('/etc/systemd/system')/relay):
            metadata = path.stat()
            contracts.append(dict(path=str(path), sha256=sha(path), uid=metadata.st_uid,
                                  gid=metadata.st_gid, mode=metadata.st_mode & 0o7777))
        consumers[participant] = dict(profile=str(profile), reader_gid=981, directory=str(directory),
                                     service_units=[consumer], publisher_contract=contracts)
    call('systemctl', 'daemon-reload')
    write(ROOT/'mesh-core-consumers.json', consumers)
    write(ROOT/'mesh-core-scope.json', dict(binary_sha256=expected,
        scope='actual-gatewayruntime-seedmanager-familytls-isolated-packet-provider',
        production_telemost='NOT_ATTESTED', consumers_sha256=sha(ROOT/'mesh-core-consumers.json')))
    print(json.dumps(dict(result='NATIVE_CORE_CONSUMERS_STAGED_INACTIVE', closure='NOT_ATTESTED')))


def stage_load():
    guard()
    assert not (ROOT/'load').exists()
    try:
        account = pwd.getpwnam('fc-load')
        assert (account.pw_uid, account.pw_gid) == (993, 980)
    except KeyError:
        call('groupadd', '-g', '980', 'fc-load')
        call('useradd', '--system', '-u', '993', '-g', '980', '--home-dir', '/nonexistent',
             '--shell', '/usr/sbin/nologin', 'fc-load')
    root = ROOT/'load'
    root.mkdir(mode=0o755)
    state, public = root/'inputs', root/'public'
    state.mkdir(mode=0o750)
    os.chown(state, 0, 980)
    public.mkdir(mode=0o755)
    os.chown(public, 993, 980)
    key, known = state/'read-only.key', state/'known_hosts'
    call('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key))
    key.chmod(0o640)
    os.chown(key, 0, 980)
    write(known, (ROOT/'known_hosts').read_bytes(), 0o640)
    os.chown(known, 0, 980)
    sampler = root/'sample.py'
    write(sampler, '''import importlib.util,json,os,sys,time
assert os.environ.get('SSH_ORIGINAL_COMMAND')=='load'
spec=importlib.util.spec_from_file_location('monitor',sys.argv[1])
monitor=importlib.util.module_from_spec(spec);spec.loader.exec_module(monitor)
before=monitor.sample(sys.argv[2]);time.sleep(.25);after=monitor.sample(sys.argv[2])
value=monitor.utilization(before,after,sys.argv[3],None,time.time())
if sys.argv[4]!='ru':value['gateway_id']=sys.argv[4]
print(json.dumps(value))
''', 0o644)
    monitor = root/'monitor.py'
    source = Path(__file__).resolve().parents[2]/'deploy/server-load/monitor.py'
    write(monitor, source.read_bytes(), 0o644)
    nodes = {}
    substrate = json.loads((ROOT/'substrate.json').read_bytes())

    def binding(path):
        info = path.stat()
        return dict(path=str(path), sha256=sha(path), uid=info.st_uid, gid=info.st_gid, mode=info.st_mode & 0o777)

    for role, identifier in (('RU', 'ru'), ('NL1', 'nl-amsterdam-1'), ('NL2', 'nl-amsterdam-2')):
        country = 'ru' if role == 'RU' else 'nl'
        arguments = f'/usr/bin/python3 -I -B {sampler} {monitor} peer-{role.lower()} {country} {identifier}'
        keys = ROOT/role/'authorized_keys'
        before = keys.read_bytes()
        write(root/(role+'-authorized.before'), before)
        with keys.open('ab') as stream:
            stream.write(('restrict,command="'+arguments+'" '+key.with_suffix('.key.pub').read_text()).encode())
            stream.flush()
            os.fsync(stream.fileno())
        nodes[identifier] = dict(host=substrate['nodes'][role]['address'], key=binding(key),
                                known_hosts=binding(known), country=country, gateway_id=identifier)
    config = root/'config.json'
    write(config, dict(schema='fc-mesh-successor-load-plan-v1', identity=dict(uid=993, gid=980),
                      output=str(public/'snapshot.json'), ssh=binding(Path('/usr/bin/ssh')), nodes=nodes), 0o640)
    os.chown(config, 0, 980)
    publisher = Path(__file__).resolve().parents[2]/'scripts/mesh_successor_load.py'
    write(root/'target-binding.json', dict(script=dict(path=str(publisher), sha256=sha(publisher)),
        config=dict(path=str(config), sha256=sha(config)), identity=dict(name='fc-load', uid=993, gid=980),
        output=str(public/'snapshot.json')))
    print(json.dumps(dict(result='DERIVED_LOAD_PREPARED_NO_CURRENT_SAMPLE', contract=str(root/'target-binding.json'))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['setup', 'readback', 'stage-senders', 'probe-pam', 'stage-mailbox', 'additional-runtime', 'mailbox-runtime', 'stage-mesh-core', 'stage-load'])
    parser.add_argument('--nl-archive', type=Path)
    parser.add_argument('--ru-archive', type=Path)
    parser.add_argument('--sources', type=Path)
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--units', type=Path)
    parser.add_argument('--mailbox-code', type=Path)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--archive-sha256')
    parser.add_argument('--binary', type=Path)
    parser.add_argument('--binary-sha256')
    arguments = parser.parse_args()
    if arguments.action == 'setup':
        setup(arguments.nl_archive, arguments.ru_archive)
    elif arguments.action == 'stage-senders':
        stage_senders(arguments.sources, arguments.runtime, arguments.units)
    elif arguments.action == 'probe-pam':
        probe_pam()
    elif arguments.action == 'stage-mailbox':
        stage_mailbox(arguments.mailbox_code, arguments.nl_archive)
    elif arguments.action == 'additional-runtime':
        additional_runtime(arguments.archive, arguments.archive_sha256)
    elif arguments.action == 'mailbox-runtime':
        mailbox_runtime(arguments.archive, arguments.archive_sha256)
    elif arguments.action == 'stage-mesh-core':
        stage_mesh_core(arguments.binary, arguments.binary_sha256)
    elif arguments.action == 'stage-load':
        stage_load()
    else:
        readback()
