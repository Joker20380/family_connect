"""Temporary, never merged: the per-app checks of the pull request on one more version of Android, the new one three times."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TEMP = Path(os.environ['RUNNER_TEMP'])
NEW = 'namesAskedBeforeTheTunnelAreAnsweredByIt'
results = []
for number, extra in enumerate(([], ['--method', NEW], ['--method', NEW])):
    output = TEMP/f'app-vpn-{number}'
    done = subprocess.run([sys.executable, '-u', str(ROOT/'pilot/android-app-vpn/run.py'), '--serial', 'emulator-5554', '--out', str(output), *extra])
    results.append(done.returncode)
    for receipt in sorted(output.glob('waiting-dns.json')):
        print('RECEIPT', sys.argv[1], number, ' '.join(receipt.read_text().split()), flush=True)
    print('ACCEPTANCE', sys.argv[1], number, 'all' if not extra else NEW, done.returncode, flush=True)
sys.exit(any(results))
