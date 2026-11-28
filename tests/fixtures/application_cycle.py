"""Same-boot enrolled Docker boundary and pinned application restart, not a fleet capture."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

sys.path.insert(0, '/opt/fc-application-source')
sys.path.insert(0, '/opt/fc-application')
from control.capture_docker_domain import DomainClient, ExecutorBoundary
from control.capture_domain import LaunchLock
from control.docker_boot import selected
from control.docker_cold import publish
from application_runtime import API, SOCKET, phase


def main():
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    root = selected('/var/lib/fc-boot2-vm')
    assert (root / 'application-complete.json').exists()
    plan = json.loads((root / 'plan.json').read_bytes())
    deployment = json.loads(Path('/opt/fc-application/deployment.json').read_bytes())
    lock = root / 'application-executor-cycle.lock'
    lock.touch(mode=0o600, exist_ok=False)
    info = lock.stat()
    api = API(SOCKET)
    client = DomainClient(plan['plugin_socket'], 'fccold.slice')
    begun = time.monotonic()
    with LaunchLock(lock, [info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode)]) as launch:
        boundary = ExecutorBoundary(client, launch, Path('/sys/fs/cgroup/fccold.slice'), root / 'application-executor-cycle')
        boundary.acquire()
        try:
            lease = boundary.check()
            for component in ('postgres', 'console', 'publisher'):
                container = deployment['containers'][component]['name']
                assert not api.json('GET', '/containers/' + container + '/json')['State']['Running']
                assert api.call('POST', '/containers/' + container + '/start')[0] == 403
            time.sleep(.5)
            assert boundary.check() == lease
        finally:
            released = boundary.release()
            assert boundary.release() == released
    for component in ('postgres', 'console', 'publisher'):
        assert phase('apply', component, root)
    result = subprocess.run(['/usr/bin/python3', '/opt/application_readback.py'], capture_output=True, timeout=60)
    assert result.returncode == 0, 'APPLICATION_CYCLE_READBACK'
    publish(root / 'application-executor-cycle-result.json', dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        lease=lease, elapsed=time.monotonic()-begun, whole_application_resumed=True,
        independent=json.loads(result.stdout), fleet_capture=False, support_stopped_capture=False))
    print('SAME_BOOT_EXECUTOR_CYCLE_AND_APPLICATION_RESUME_PASS; NOT_COMMON_CAPTURE')


if __name__ == '__main__':
    main()
