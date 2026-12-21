"""Network-none system-manager qualification of byte relay, not fleet admission."""

import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, '/code')
from scripts import server_relay_service as relay

ROOT = Path('/opt/fc-relay-fixture')
EVIDENCE = Path('/evidence')
UNIT = 'fc-server-relay-fixture.service'


def run(arguments, **kwargs):
    return subprocess.run(arguments, check=True, capture_output=True, timeout=20, **kwargs)


def control(*arguments):
    return run(['systemctl', *arguments]).stdout.decode()


def write(path, raw, mode=0o644, gid=0):
    path = Path(path)
    path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
    path.chmod(mode)
    os.chown(path, 0, gid)


def binding(path, mode=0o644, gid=0):
    path = Path(path)
    return dict(path=str(path), sha256=relay.digest(path.read_bytes()), uid=0, gid=gid, mode=mode)


def save(name, value):
    path = EVIDENCE/(name+'.json')
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())


def state():
    fields = ('ActiveState', 'SubState', 'MainPID', 'InvocationID', 'NRestarts', 'ExecMainStatus',
              'Result', 'User', 'Group', 'ExecStart', 'ProtectSystem', 'ProtectHome',
              'NoNewPrivileges', 'KillMode', 'UnitFileState', 'NeedDaemonReload')
    return dict(line.split('=', 1) for line in control('show', UNIT, '-p', ','.join(fields)).splitlines())


def wait(predicate, seconds=15):
    deadline = time.monotonic()+seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError('FIXTURE_WAIT_EXPIRED')


def connected(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=0.3) as connection:
            connection.settimeout(0.3)
            response = connection.recv(256)
            return response.startswith(b'SSH-2.0-')
    except OSError:
        return False


def listener_absent():
    for port in (44012, 44096):
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.2):
                return False
        except OSError:
            pass
    return True


def install(config):
    raw = json.dumps(config, sort_keys=True).encode()
    write(ROOT/'config.json', raw)
    write('/etc/systemd/system/'+UNIT, relay.unit(config, str(ROOT/'config.json'), relay.digest(raw)))
    control('daemon-reload')


def config(seconds=90):
    now = int(time.time())
    return dict(schema=relay.SCHEMA, operation='server-relay-fixture-20261221',
        issued_at=now, expires_at=now+seconds, uid=61020, gid=61020,
        ru=dict(address='127.0.0.1', port=2222, account='fc-relay-test'),
        routes={role: dict(address='127.0.0.1', port=2222, listen_port=port)
                for role, port in (('NL1', 44012), ('NL2', 44096))},
        lifecycle=dict(rotation_owner='fixture-operator', alert_route='fixture-independent',
                       alert_at=now+seconds-7*86400, overlap_seconds=0),
        files=dict(ssh=binding('/usr/bin/ssh', 0o755), python=binding(sys.executable, 0o755),
            launcher=binding(ROOT/'launcher.py'), key=binding(ROOT/'key', 0o440, 61020),
            known_hosts=binding(ROOT/'known_hosts')))


def setup():
    ROOT.mkdir(mode=0o755)
    ROOT.chmod(0o755)
    run(['groupadd', '-g', '61020', 'fc-relay-source'])
    run(['useradd', '-M', '-u', '61020', '-g', '61020', '-s', '/usr/sbin/nologin', 'fc-relay-source'])
    run(['useradd', '-M', '-u', '61021', '-U', '-s', '/usr/sbin/nologin', 'fc-relay-test'])
    for name in ('host', 'key', 'wrong-key'):
        run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/name)])
    write(ROOT/'key', (ROOT/'key').read_bytes(), 0o440, 61020)
    write(ROOT/'wrong-key', (ROOT/'wrong-key').read_bytes(), 0o440, 61020)
    write(ROOT/'known_hosts', '[127.0.0.1]:2222 '+(ROOT/'host.pub').read_text())
    write(ROOT/'launcher.py', Path('/code/scripts/server_relay_service.py').read_bytes())
    policy_config = config(600)
    public = ' '.join((ROOT/'key.pub').read_text().split()[:2])
    policy = relay.ru_policy(policy_config, '127.0.0.1', public, str(ROOT/'authorized_keys'))
    write(ROOT/'authorized_keys', policy['authorized_key'])
    write(ROOT/'sshd_config', '\n'.join([
        'ListenAddress 127.0.0.1', 'Port 2222', 'HostKey '+str(ROOT/'host'),
        'PidFile /run/fc-relay-fixture-sshd.pid', 'AuthorizedKeysFile '+str(ROOT/'authorized_keys'),
        'StrictModes yes', 'UsePAM yes', 'PasswordAuthentication no', 'KbdInteractiveAuthentication no',
        'AllowUsers fc-relay-test', policy['sshd_match'], '']))
    Path('/run/sshd').mkdir(exist_ok=True)
    run(['/usr/sbin/sshd', '-t', '-f', str(ROOT/'sshd_config')])
    effective = run(['/usr/sbin/sshd', '-T', '-f', str(ROOT/'sshd_config'),
                     '-C', 'user=fc-relay-test,host=localhost,addr=127.0.0.1']).stdout.decode()
    for required in ('maxsessions 0', 'allowtcpforwarding remote', 'allowagentforwarding no',
                     'gatewayports no', 'permitopen none', 'allowusers fc-relay-test@127.0.0.1'):
        assert required in effective
    foreign = run(['/usr/sbin/sshd', '-T', '-f', str(ROOT/'sshd_config'),
                     '-C', 'user=fc-relay-test,host=localhost,addr=127.0.0.2']).stdout.decode()
    assert 'allowusers fc-relay-test@127.0.0.1' in foreign
    write('/etc/systemd/system/fc-relay-fixture-sshd.service', '\n'.join([
        '[Service]', 'Type=exec', 'RuntimeDirectory=sshd',
        'ExecStart=/usr/sbin/sshd -D -e -f '+str(ROOT/'sshd_config'),
        '[Install]', 'WantedBy=multi-user.target', '']))
    control('daemon-reload')
    control('enable', '--now', 'fc-relay-fixture-sshd.service')
    save('setup', dict(systemd=run(['/usr/lib/systemd/systemd', '--version']).stdout.decode().splitlines()[0],
        sshd_effective=effective, launcher_sha256=relay.digest((ROOT/'launcher.py').read_bytes()),
        policy_sha256=relay.digest(policy['sshd_match'].encode()), grant_expiry=policy_config['expires_at'],
        production_connections=0, credentials='fresh fixture only', authority=False,
        limitations=['one container/shared host kernel', 'loopback SSH, not NL1 network',
                     'two logical destinations share fixture sshd', 'not credential issuance']))


def stop():
    control('stop', UNIT)
    wait(listener_absent)
    assert state()['MainPID'] == '0'


def start(config_value):
    install(config_value)
    control('reset-failed', UNIT)
    control('start', UNIT)


def positive_and_failures():
    baseline = config(100)
    install(baseline)
    control('set-environment', 'SSH_AUTH_SOCK=/definitely/absent/agent', 'HOME=/nonexistent')
    startup = time.monotonic()
    control('enable', '--now', UNIT)
    wait(lambda: connected(44012) and connected(44096))
    initial = state()
    children = Path('/proc/'+initial['MainPID']+'/task/'+initial['MainPID']+'/children').read_text().split()
    assert len(children) == 1
    environment = Path('/proc/'+children[0]+'/environ').read_bytes().split(b'\0')
    assert b'SSH_AUTH_SOCK=/definitely/absent/agent' not in environment
    assert sorted(item for item in environment if item) == [b'HOME=/nonexistent', b'LC_ALL=C', b'PATH=/usr/bin:/bin']
    assert initial['UnitFileState'] == 'enabled' and initial['NeedDaemonReload'] == 'no'
    assert initial['ProtectSystem'] == 'strict' and initial['NoNewPrivileges'] == 'yes'
    save('positive', dict(state=initial, child=int(children[0]), environment_clean=True,
        listener_banners=2, original_expiry=baseline['expires_at'], ready_elapsed=time.monotonic()-startup))
    commands = relay.command(baseline)
    bare = commands[:commands.index('-R')]
    bare[bare.index('-NT')] = '-T'
    denied = subprocess.run(['setpriv', '--reuid=61020', '--regid=61020', '--clear-groups',
        *bare, commands[-1], 'true'], env={'PATH': '/usr/bin:/bin'}, capture_output=True, timeout=10)
    assert denied.returncode != 0
    local_forward = subprocess.run(['setpriv', '--reuid=61020', '--regid=61020', '--clear-groups',
        *bare, '-W', '127.0.0.1:2222', commands[-1]], env={'PATH': '/usr/bin:/bin'},
        capture_output=True, timeout=10)
    assert local_forward.returncode != 0
    foreign_source = subprocess.run(['setpriv', '--reuid=61020', '--regid=61020', '--clear-groups',
        *bare, '-b', '127.0.0.2', commands[-1], 'true'], env={'PATH': '/usr/bin:/bin'},
        capture_output=True, timeout=10)
    assert foreign_source.returncode != 0 and b'Permission denied' in foreign_source.stderr
    save('least-privilege', dict(session_exit=denied.returncode, local_forward_exit=local_forward.returncode,
        foreign_source_exit=foreign_source.returncode))
    disconnected_at = time.monotonic()
    os.kill(int(children[0]), signal.SIGKILL)
    restarted = wait(lambda: state() if state()['NRestarts'] == '1' and
        connected(44012) and connected(44096) else None, 18)
    assert restarted['InvocationID'] != initial['InvocationID']
    assert json.loads((ROOT/'config.json').read_bytes())['expires_at'] == baseline['expires_at']
    save('transport-reconnect', dict(state=restarted, original_expiry=baseline['expires_at'],
        elapsed=time.monotonic()-disconnected_at, rpc_submissions=0, old_child_absent=not Path('/proc/'+children[0]).exists()))
    supervisor_children = Path('/proc/'+restarted['MainPID']+'/task/'+restarted['MainPID']+'/children').read_text().split()
    assert len(supervisor_children) == 1
    os.kill(int(restarted['MainPID']), signal.SIGKILL)
    supervisor_restarted = wait(lambda: state() if state()['NRestarts'] == '2' and
        connected(44012) and connected(44096) else None, 18)
    assert supervisor_restarted['InvocationID'] != restarted['InvocationID']
    assert not Path('/proc/'+supervisor_children[0]).exists()
    save('supervisor-death', dict(state=supervisor_restarted, old_child_absent=True,
        original_expiry=baseline['expires_at'], rpc_submissions=0))
    stop()
    assert not Path('/proc/'+children[0]).exists()
    save('stop', dict(state=state(), listeners_absent=True, child_absent=True))

    for name in ('bad-key', 'bad-pin', 'changed-config', 'changed-source', 'port-collision',
                 'foreign-target', 'key-custody', 'parent-custody', 'config-symlink'):
        current = config(20)
        original_source = (ROOT/'launcher.py').read_bytes()
        socket_blocker = None
        if name == 'bad-key':
            current['files']['key'] = binding(ROOT/'wrong-key', 0o440, 61020)
        if name == 'bad-pin':
            write(ROOT/'wrong-pins', '[127.0.0.1]:2222 '+(ROOT/'wrong-key.pub').read_text())
            current['files']['known_hosts'] = binding(ROOT/'wrong-pins')
        if name == 'foreign-target':
            current['ru']['address'] = '127.0.0.2'
        install(current)
        if name == 'changed-config':
            write(ROOT/'config.json', (ROOT/'config.json').read_bytes()+b' ')
        if name == 'changed-source':
            write(ROOT/'launcher.py', original_source+b'\n')
        if name == 'port-collision':
            socket_blocker = socket.socket()
            socket_blocker.bind(('127.0.0.1', 44012))
            socket_blocker.listen()
        if name == 'key-custody':
            (ROOT/'key').chmod(0o644)
        if name == 'parent-custody':
            ROOT.chmod(0o777)
        if name == 'config-symlink':
            (ROOT/'config.json').rename(ROOT/'real-config.json')
            (ROOT/'config.json').symlink_to(ROOT/'real-config.json')
        control('reset-failed', UNIT)
        control('start', UNIT)
        result = wait(lambda: state() if state()['ExecMainStatus'] in ('78', '255') else None)
        control('stop', UNIT)
        if socket_blocker:
            socket_blocker.close()
        if name == 'key-custody':
            (ROOT/'key').chmod(0o440)
        if name == 'parent-custody':
            ROOT.chmod(0o755)
        if name == 'config-symlink':
            (ROOT/'config.json').unlink()
            (ROOT/'real-config.json').rename(ROOT/'config.json')
        wait(listener_absent)
        if name not in ('port-collision', 'foreign-target'):
            assert result['ExecMainStatus'] == '78' and result['NRestarts'] == '0'
        write(ROOT/'launcher.py', original_source)
        save(name, dict(state=result, listener_cleanup=True))

    expiring = config(4)
    start(expiring)
    wait(lambda: connected(44012))
    expired = wait(lambda: state() if state()['ExecMainStatus'] == '78' else None)
    wait(listener_absent)
    observed_at = time.time()
    assert observed_at < expiring['expires_at']+2
    save('expiry', dict(state=expired, absolute_expiry=expiring['expires_at'],
        observed_at=observed_at, listeners_absent=True))
    start(expiring)
    rejected = wait(lambda: state() if state()['ExecMainStatus'] == '78' else None)
    assert listener_absent()
    save('expired-restart', dict(state=rejected, absolute_expiry=expiring['expires_at']))
    stop()
    reboot = config(180)
    install(reboot)
    control('reset-failed', UNIT)
    save('reboot-prepared', dict(config_sha256=relay.digest((ROOT/'config.json').read_bytes()),
        config=reboot, unit=Path('/etc/systemd/system',UNIT).read_text(),
        expires_at=reboot['expires_at'], enabled=state()['UnitFileState']))


def after_boot():
    wait(lambda: connected(44012) and connected(44096), 25)
    prepared = json.loads((EVIDENCE/'reboot-prepared.json').read_bytes())
    assert relay.digest((ROOT/'config.json').read_bytes()) == prepared['config_sha256']
    result = state()
    assert result['UnitFileState'] == 'enabled' and result['User'] == '61020'
    save('after-container-restart', dict(state=result, unchanged_config=True,
        original_expiry=prepared['expires_at'], no_user_login=True,
        limitation='fresh system-manager PID1, same host boot/kernel; not physical host reboot'))
    stop()
    save('final-cleanup', dict(state=state(), listeners_absent=True,
        journal=control('status', 'fc-relay-fixture-sshd.service').splitlines()[0]))


if __name__ == '__main__':
    os.umask(0o077)
    assert Path('/.dockerenv').exists() and Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert set(os.listdir('/sys/class/net')) == {'lo'} and os.geteuid() == 0
    if sys.argv[1] == 'setup':
        setup()
        positive_and_failures()
    elif sys.argv[1] == 'after-boot':
        after_boot()
    else:
        raise ValueError('FIXTURE_ACTION')
