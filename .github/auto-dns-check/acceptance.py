"""Temporary, never merged: the per-app checks of the pull request on one more version of Android, the new one more often."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TEMP = Path(os.environ['RUNNER_TEMP'])
NEW = 'namesAskedBeforeTheTunnelAreAnsweredByIt'
ADB = ['adb', '-s', 'emulator-5554']
results = []
for number, extra in enumerate(([], ['--method', NEW], ['--method', NEW], ['--method', NEW], [])):
    output = TEMP/f'app-vpn-{number}'
    subprocess.run(ADB+['wait-for-device'], timeout=120, check=False)
    subprocess.run(ADB+['logcat', '-b', 'crash', '-c'], timeout=30, check=False)
    done = subprocess.run([sys.executable, '-u', str(ROOT/'pilot/android-app-vpn/run.py'), '--serial', 'emulator-5554', '--out', str(output), *extra])
    results.append(done.returncode)
    for receipt in sorted(output.glob('waiting-dns.json')):
        print('RECEIPT', sys.argv[1], number, ' '.join(receipt.read_text().split()), flush=True)
    crash = subprocess.run(ADB+['logcat', '-b', 'crash', '-d', '-v', 'time'], timeout=60, capture_output=True, text=True, errors='replace').stdout
    for line in crash.splitlines()[:160]:
        print('CRASH', sys.argv[1], number, line[:300], flush=True)
    print('ACCEPTANCE', sys.argv[1], number, 'all' if not extra else NEW, done.returncode, flush=True)
sys.exit(any(results))
