"""Disposable Docker PID1/cgroup qualification; synthetic sender, never a production closure proof."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path('/var/lib/fc-mesh-sender-native')
SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE))
from scripts import mesh_sender_retirement as sender


def call(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True, timeout=15)


def configure():
    assert Path('/.dockerenv').exists() and Path('/run/systemd/container').read_text().strip() == 'docker'
    assert os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd'
    sender.SERVICES = ('fc-mesh-sender-native-chat.service', 'fc-mesh-sender-native-paid.service')
    sender.TIMERS = tuple(unit.removesuffix('.service')+'.timer' for unit in sender.SERVICES)
    sender.UNITS = sender.SERVICES + sender.TIMERS
    sender.static.BASE = ROOT/'installed'
    sender.static.SOURCES = {name: sender.digest((sender.static.BASE/name).read_bytes()) for name in sender.LAUNCHERS}
    sender.launch_arguments = lambda: {unit: [sys.executable, '-I', str(sender.static.BASE/name),
        str(ROOT), role] for unit, name, role in zip(sender.SERVICES, sender.LAUNCHERS, ('chat', 'paid'))}
    sender.runtime_read = lambda: dict(scope='synthetic runtime, not installed generation acceptance')


def controller(action):
    configure()
    operation = ROOT/'operation'
    if action == 'prepare':
        value = sender.prepare(operation, 'native-sender-units', 'a'*64, int(time.time())+120)
    else:
        pin = sender.digest(sender.read(operation/'plan.json'))
        if action == 'fence-kill':
            original = sender.command
            def command(*args, **options):
                result = original(*args, **options)
                if 'stop' in args:
                    os.kill(os.getpid(), signal.SIGKILL)
                return result
            sender.command = command
            value = sender.fence(operation, pin)
        elif action == 'fence':
            value = sender.fence(operation, pin)
        elif action == 'settle-kill':
            original = sender.save
            def save(path, value):
                original(path, value)
                if path.name == 'quiescent.json':
                    os.kill(os.getpid(), signal.SIGKILL)
            sender.save = save
            value = sender.settle(operation, pin)
        else:
            value = sender.settle(operation, pin)
    print(json.dumps(value, sort_keys=True))


def wait(path):
    deadline = time.monotonic()+15
    while not path.exists():
        assert time.monotonic() < deadline, str(path)
        time.sleep(.05)


def main():
    if len(sys.argv) > 1:
        controller(sys.argv[1])
        return
    assert not ROOT.exists()
    ROOT.mkdir(mode=0o700)
    script = '''import os,subprocess,sys,time
from pathlib import Path
root=Path(sys.argv[1]); role=sys.argv[2]
first=subprocess.run([sys.executable,'-I','-c','raise SystemExit(1)'])
assert first.returncode==1
(root/(role+'-first-exited')).touch()
while not (root/'release').exists():time.sleep(.05)
child="from pathlib import Path;import sys,time;root=Path(sys.argv[1]);(root/(sys.argv[2]+'-late-effect')).touch();time.sleep(.8)"
subprocess.run([sys.executable,'-I','-c',child,str(root),role],check=True)
'''
    base = ROOT/'installed'
    for name in sender.LAUNCHERS:
        path = base/name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name.endswith('.pyz'):
            import zipfile
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('__main__.py', script)
            os.chown(path, 1000, 1000)
            path.chmod(0o664)
        else:
            path.write_text(script)
            path.chmod(0o644)
    configure()
    for unit, name, role in zip(sender.SERVICES, sender.LAUNCHERS, ('chat', 'paid')):
        (sender.SYSTEMD_ROOT/unit).write_text('[Unit]\nDescription=Disposable synthetic sender\n[Service]\n'
            f'Type=oneshot\nExecStart={sys.executable} -I {base/name} {ROOT} {role}\n'
            'KillMode=control-group\nTimeoutStartSec=90\nPrivateNetwork=yes\nRestart=no\n')
    for timer, unit in zip(sender.TIMERS, sender.SERVICES):
        (sender.SYSTEMD_ROOT/timer).write_text('[Unit]\nDescription=Disposable timer\n[Timer]\n'
            f'OnActiveSec=90\nUnit={unit}\n')
    call('systemctl', 'daemon-reload')
    for unit in sender.UNITS:
        call('systemctl', 'start', '--no-block', unit)
    for role in ('chat', 'paid'):
        wait(ROOT/(role+'-first-exited'))
    cli = [sys.executable, '-I', '-B', __file__]
    call(*cli, 'prepare')
    crash = call(*cli, 'fence-kill', check=False)
    assert crash.returncode == -signal.SIGKILL, crash.stderr
    assert (ROOT/'operation/closed.json').exists()
    call(*cli, 'fence')
    pin = sender.digest(sender.read(ROOT/'operation/plan.json'))
    partial = sender.observe(ROOT/'operation', pin)
    assert partial['result'] == 'RETIRING' and set(partial['outstanding_units']) == set(sender.SERVICES)
    for unit in sender.UNITS:
        assert call('systemctl', 'start', unit, check=False).returncode != 0
    (ROOT/'release').touch()
    for role in ('chat', 'paid'):
        wait(ROOT/(role+'-late-effect'))
    assert sender.observe(ROOT/'operation', pin)['result'] == 'RETIRING'
    crash = call(*cli, 'settle-kill', check=False)
    assert crash.returncode == -signal.SIGKILL, crash.stderr
    before = {path: (path.read_bytes(), path.stat().st_ino) for path in (ROOT/'operation').iterdir()}
    completed = json.loads(call(*cli, 'settle').stdout)
    assert completed['result'] == 'SENDER_UNITS_QUIESCENT'
    assert before == {path: (path.read_bytes(), path.stat().st_ino) for path in (ROOT/'operation').iterdir()}
    plan = json.loads(sender.read(ROOT/'operation/plan.json'))
    sender.fence_path(sender.SERVICES[0], plan).unlink()
    call('systemctl', 'daemon-reload')
    assert call(*cli, 'settle', check=False).returncode != 0
    print(json.dumps(dict(result='PASS', scope='synthetic PID1 sender lifetime',
        late_effect=True, replacement_controller=True, lost_terminal_response=True,
        completed_repeat=True, fence_removal_refused=True, production_closed=False)))


if __name__ == '__main__':
    main()
