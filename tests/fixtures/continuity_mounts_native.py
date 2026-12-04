"""Isolated root/PID1 fixture; writable output survives a readonly-list reset."""
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/repo')
from scripts.continuity_mounts import override


def run(*arguments):
    return subprocess.check_output(arguments, text=True, stderr=subprocess.STDOUT, timeout=12).strip()


root = Path('/run/continuity-mounts-native')
root.mkdir(mode=0o755)
source = root / 'published'
source.mkdir(mode=0o750)
os.chown(source, 994, 982)
unit = 'continuity-mounts-native.service'
Path('/run/systemd/system/' + unit).write_text(
    '[Service]\nUser=994\nGroup=982\nExecStart=/bin/sleep 120\n'
    'BindPaths=' + str(source) + ':/run/continuity-public\n')
dropins = Path('/run/systemd/system/' + unit + '.d')
dropins.mkdir()
writable = str(source) + ':/run/continuity-public:rbind'
(dropins / 'override.conf').write_text(override('/usr/bin/true:/run/continuity-ro', writable))
run('systemctl', 'daemon-reload')
run('systemctl', 'start', unit)
pid = run('systemctl', 'show', unit, '-p', 'MainPID', '--value')
for unused in range(50):
    target = Path('/proc/' + pid + '/root/run/continuity-public')
    if target.exists() and target.stat().st_ino == source.stat().st_ino:
        break
    time.sleep(.1)
else:
    raise AssertionError('namespace mount not established')
assert run('systemctl', 'show', unit, '-p', 'BindPaths', '--value') == writable
run('nsenter', '-t', pid, '-m', '--setgid=982', '--setuid=994', '/usr/bin/python3', '-c',
    'from pathlib import Path; Path("/run/continuity-public/proof").write_text("published")')
assert (source / 'proof').read_text() == 'published'
run('systemctl', 'stop', unit)
print('PASS: UID994 writable publication and readonly bind both preserved')
