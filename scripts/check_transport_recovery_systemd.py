"""AWG/TCP recovery on a real systemd: own units, stand-in programs, disposable containers without a network.

    python -m scripts.check_transport_recovery_systemd [ubuntu:24.04 ubuntu:26.04]

Replays the outage of 24 December 2026: the watcher freezes, its watchdog stops AWG and TCP, and systemd returns
only the watcher. A process that survives SIGKILL cannot be imitated here; tests/test_transport_recovery.py covers it.
"""
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WATCH, AWG, TCP = UNITS = ('family-connect-paid-watch.service', 'family-connect-friends-awg.service',
                           'family-connect-friends-tcp.service')
BASE = '/opt/apps/family_connect'
GATEWAY = BASE + '/friends-awg/awg-gateway.py'
STAND_IN = r'''
import os, socket, subprocess, sys, time
UNITS = ('family-connect-friends-awg.service', 'family-connect-friends-tcp.service')
def log(text):
    with open('/run/order', 'a') as out: out.write(text + '\n')
def notify(text):
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
        channel.connect(os.environ['NOTIFY_SOCKET']); channel.send(text.encode())
if sys.argv[1] == 'run':
    log('engine'); time.sleep(100000)
if os.path.exists('/run/refuse'):
    sys.exit(1)
log('ready'); notify('READY=1'); missing = 0
while True:
    running = all(subprocess.run(['systemctl', 'is-active', '--quiet', unit]).returncode == 0 for unit in UNITS)
    missing = 0 if running else missing + 1
    if missing > 15: sys.exit(1)
    notify('WATCHDOG=1'); time.sleep(2)
'''
ENGINE = f'[Service]\nExecStart=/usr/bin/python3 {GATEWAY} run\nRestart=on-failure\nRestartSec=3\n[Install]\nWantedBy=multi-user.target\n'


def call(*arguments, check=True, timeout=300):
    return subprocess.run(arguments, check=check, capture_output=True, text=True, timeout=timeout).stdout.strip()


class Node:
    def __init__(self, image, name):
        self.name = name
        with tempfile.TemporaryDirectory() as folder:
            context = Path(folder)
            recovery, paid = ROOT/'deploy/friends/recovery', ROOT/'deploy/friends/paid-transport'
            for path in (*recovery.iterdir(), paid/WATCH, paid/'paid-dependency.conf'):
                (context/path.name).write_bytes(path.read_bytes())
            (context/'gateway.py').write_text(STAND_IN)
            (context/'engine.service').write_text(ENGINE)
            system = '/etc/systemd/system/'
            (context/'Dockerfile').write_text('\n'.join((
                'FROM ' + image,
                'RUN apt-get update -qq && apt-get install -qq -y --no-install-recommends systemd python3 >/dev/null',
                'COPY gateway.py ' + GATEWAY,
                f'COPY transport-recovery.py {BASE}/recovery/transport-recovery.py',
                f'COPY {WATCH} family-connect-transport-recovery.service family-connect-transport-recovery.timer {system}',
                *(f'COPY engine.service {system}{unit}\nCOPY paid-dependency.conf {system}{unit}.d/90-paid.conf'
                  for unit in (AWG, TCP)),
                f'RUN echo \'{{"node": "nl-amsterdam-1"}}\' > {BASE}/friends-awg/transport-enforcement.json '
                f'&& systemctl enable {" ".join(UNITS)} family-connect-transport-recovery.timer')) + '\n')
            call('docker', 'build', '-q', '-t', name, folder, timeout=600)
        call('docker', 'run', '-d', '--name', name, '--network', 'none', '--cgroupns', 'private', '--memory', '256m',
             '--pids-limit', '128', '--cap-add', 'SYS_ADMIN', '--security-opt', 'seccomp=unconfined',
             '--security-opt', 'apparmor=unconfined', '--tmpfs', '/run:mode=755', '--tmpfs', '/run/lock',
             '--tmpfs', '/tmp:mode=1777', name, '/bin/sh', '-c',
             'umount /sys/fs/cgroup && mount -t cgroup2 none /sys/fs/cgroup && exec /lib/systemd/systemd --system')

    def sh(self, text, check=True):
        return call('docker', 'exec', self.name, 'sh', '-c', text, check=check)

    def show(self, unit, name):
        return self.sh(f'systemctl show {unit} -p {name} --value', check=False)  # empty until systemd is up

    def states(self):
        return [self.show(unit, 'ActiveState') for unit in UNITS]

    def wait(self, wanted, seconds, what):
        began = time.monotonic()
        while time.monotonic() - began < seconds:
            if wanted():
                return round(time.monotonic() - began, 1)
            time.sleep(1)
        raise AssertionError(what + ': ' + str(self.states()) + '\n' + self.sh('journalctl -n 60 --no-pager', check=False))

    def running(self):
        return self.states() == ['active'] * 3

    def engines_down(self):
        return not {'active', 'activating', 'deactivating'} & set(self.states()[1:])

    def freeze(self):
        self.sh('kill -STOP ' + self.show(WATCH, 'MainPID'))
        return self.wait(self.engines_down, 40, 'the watchdog did not stop the engines')

    def attempts(self):
        journal = self.sh('journalctl -u family-connect-transport-recovery.service -o cat --no-pager')
        return sum('"event": "restart' in line for line in journal.splitlines())

    def stays_down(self, seconds, what):
        for second in range(0, seconds, 3):
            assert self.engines_down(), what
            time.sleep(3)


def check(image):
    name = 'fc-recovery-check-' + secrets.token_hex(4)
    hold = '/run/family-connect-transport-recovery.hold'
    try:
        node = Node(image, name)
        node.wait(node.running, 60, 'first start')
        print(image, node.sh('systemctl --version | head -1'), flush=True)
        node.wait(lambda: node.show('family-connect-transport-recovery.service', 'ExecMainExitTimestamp') != '', 120, 'first look')
        before = [node.show(unit, 'InvocationID') for unit in UNITS]
        time.sleep(25)
        assert before == [node.show(unit, 'InvocationID') for unit in UNITS] and node.attempts() == 0
        print('  healthy node: not touched', flush=True)

        node.sh('touch ' + hold)
        node.freeze()
        node.stays_down(45, 'the outage was not reproduced')
        print('  without the recovery: AWG and TCP stay down (the outage of 24 December)', flush=True)
        node.sh('rm ' + hold + '; : > /run/order')
        print('  hold removed: working again after', node.wait(node.running, 60, 'recovery'), 's', flush=True)

        node.sh(': > /run/order')
        node.freeze()
        print('  frozen watcher: working again after', node.wait(node.running, 60, 'recovery'), 's', flush=True)
        order = node.sh('cat /run/order').split()
        assert order[-3:] == ['ready', 'engine', 'engine'], order
        print('  AWG and TCP started only after the watcher was ready', flush=True)

        # A stop within the script's own attempt counts as its failure: operators set the hold file first.
        node.wait(lambda: '"unfinished": false' in node.sh('cat /var/lib/family-connect-transport-recovery/state.json'),
                  30, 'the attempt did not finish')
        node.sh('systemctl stop ' + WATCH)
        node.stays_down(30, 'an operator stop was not respected')
        print('  operator stop: respected', flush=True)

        node.sh(f'systemctl start {" ".join(UNITS)}')
        node.sh(f'echo \'{{"node": "gateway-ru"}}\' > {BASE}/friends-awg/transport-enforcement.json')
        tried = node.attempts()
        node.freeze()
        node.stays_down(45, 'the Russian node was started')
        assert node.attempts() == tried
        print('  Russian node: AWG and TCP not started', flush=True)

        node.sh(f'echo \'{{"node": "nl-amsterdam-2"}}\' > {BASE}/friends-awg/transport-enforcement.json')
        node.sh('touch /run/refuse; : > /run/order; rm -f /var/lib/family-connect-transport-recovery/state.json')
        node.sh('systemctl kill -s KILL ' + WATCH, check=False)
        node.wait(lambda: node.attempts() == tried + 3, 240, 'three attempts')
        node.stays_down(40, 'an engine ran without the access check')
        assert node.attempts() == tried + 3 and 'engine' not in node.sh('cat /run/order')
        print('  watcher refuses: three attempts, AWG and TCP never started', flush=True)
    finally:
        call('docker', 'rm', '-f', name, check=False)
        call('docker', 'rmi', '-f', name, check=False)


if __name__ == '__main__':
    for image in sys.argv[1:] or ('ubuntu:24.04', 'ubuntu:26.04'):
        check(image)
    print('PASS')
