"""Disposable child process fixture. No network, systemd, credentials or renewal."""

import os
from pathlib import Path
import sys
import time

root = Path(sys.argv[1])


def await_stop():
    deadline = time.monotonic() + 8
    while not (root / 'stop').exists() and time.monotonic() < deadline:
        time.sleep(.005)


if os.environ.get('LOCAL_EXEC_PHASE') == 'after':
    (root / 'executed').touch()
    await_stop()
else:
    children = []
    for index in range(3):
        pid = os.fork()
        if pid == 0:
            deadline = time.monotonic() + 8
            while not (root / 'go').exists() and time.monotonic() < deadline:
                time.sleep(.005)
            if index == 0:
                os.environ['LOCAL_EXEC_PHASE'] = 'after'
                os.execv(sys.executable, [sys.executable, '-u', __file__, str(root)])
            await_stop()
            os._exit(0)
        children.append(pid)
    (root / 'ready.tmp').write_text(' '.join(map(str, [os.getpid(), *children])))
    (root / 'ready.tmp').replace(root / 'ready')
    for pid in children:
        os.waitpid(pid, 0)
