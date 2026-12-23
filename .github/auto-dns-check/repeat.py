"""Temporary, never merged: the test of the waiting DNS questions many times on one emulator."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
TEMP = Path(os.environ['RUNNER_TEMP'])
ADB = ['adb', '-s', 'emulator-5554']
API, TIMES = sys.argv[1], int(sys.argv[2])
PILOT = 'com.familyconnect.app.pilot'
METHOD = 'namesAskedBeforeTheTunnelAreAnsweredByIt'
spec = importlib.util.spec_from_file_location('routing', ROOT/'pilot/android-app-vpn/run.py')
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


def ask(*query, timeout=60):
    return subprocess.run(ADB+list(query), capture_output=True, text=True, errors='replace', timeout=timeout).stdout


# The first time also installs the applications.
first = subprocess.run([sys.executable, '-u', str(ROOT/'pilot/android-app-vpn/run.py'), '--serial', 'emulator-5554', '--out', str(TEMP/'names'), '--method', METHOD])
print('NAMES', API, 0, 'passed' if first.returncode == 0 else 'failed', flush=True)
print('Network of the phone:', routing.leave_one_network(ADB, int(API)), flush=True)
output = TEMP/'names-fixture'
native = ROOT/'clients/android/awg-generated'
fixture = subprocess.Popen([sys.executable, str(ROOT/'pilot/android-app-vpn/fixture.py'), '--out', str(output),
                            '--awg-peer', str(native/'app-vpn-peer'), '--xray', str(native/'xray-peer')])
deadline = time.monotonic()+30
while not (output/'ready.json').exists():
    assert fixture.poll() is None and time.monotonic() < deadline, 'Isolated fixture not ready'
    time.sleep(.2)
passed = int(first.returncode == 0)
for number in range(1, TIMES):
    ask('logcat', '-c')
    done = ask('shell', 'am', 'instrument', '-w', '-r', '-e', 'class', 'com.familyconnect.app.AppVpnRuntimeTest#'+METHOD, '-e', 'fc_app_vpn', 'true',
               PILOT+'.test/androidx.test.runner.AndroidJUnitRunner', timeout=300)
    good = 'OK (1 test)' in done
    passed += good
    try:
        rows = json.loads(ask('shell', 'run-as', PILOT, 'cat', 'files/app-vpn-waiting-dns.json'))
    except ValueError:
        rows = []
    print('NAMES', API, number, 'passed' if good else 'failed', *['%s:%s+%s:%d' % (row['start'].replace(' ', '-'), row['tunnel_after_ms'], row['answer_after_tunnel_ms'], row['answer'].count('/'))
                                                                  for row in rows if 'tunnel_after_ms' in row], flush=True)
    if not good:
        print(done[-1500:], flush=True)
        for line in ask('logcat', '-d', '-v', 'time').splitlines()[-400:]:
            if routing.FAILURE_LOG.search(line) and not routing.NOISE.search(line):
                print('  LOG', line[:230], flush=True)
fixture.terminate()
fixture.wait(timeout=30)
print('NAMES', API, 'TOTAL', passed, 'of', TIMES, flush=True)
