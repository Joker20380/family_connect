"""Disposable fork-to-exec race; no credentials, network or renewal."""

import os
from pathlib import Path
import sys
import time

root = Path(sys.argv[sys.argv.index('--config') + 1]).parent
child = os.fork()
if child == 0:
    deadline = time.monotonic() + 4
    while not (root / 'go').exists() and time.monotonic() < deadline:
        time.sleep(.002)
    os.execv('/bin/sleep', ['/bin/sleep', '0.2'])
(root / 'child').write_text(str(child))
os.waitpid(child, 0)
