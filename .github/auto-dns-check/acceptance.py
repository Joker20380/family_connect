"""Temporary, never merged: the per-app checks on one more version of Android, and three VPN interfaces that follow at once."""
import importlib.util
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
TEMP = Path(os.environ['RUNNER_TEMP'])
ADB = ['adb', '-s', 'emulator-5554']
API = sys.argv[1]
PORT = 18099
TROUBLE = re.compile(r'Exception (adding|removing) interface|Exception in updateUids|Exception destroying network')
spec = importlib.util.spec_from_file_location('fixture_run', ROOT/'pilot/android-app-vpn/run.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
results = []


def suite(number):
    output = TEMP/f'app-vpn-{number}'
    subprocess.run(ADB+['wait-for-device'], timeout=120, check=False)
    subprocess.run(ADB+['logcat', '-b', 'crash', '-c'], timeout=30, check=False)
    done = subprocess.run([sys.executable, '-u', str(ROOT/'pilot/android-app-vpn/run.py'), '--serial', 'emulator-5554', '--out', str(output)])
    log = output/'instrumentation.log'
    passed = log.exists() and 'OK (14 tests)' in log.read_text()
    results.append(not passed)
    for name in ('waiting-dns', 'replacements'):
        receipt = output/(name+'.json')
        if receipt.exists():
            print('RECEIPT', API, number, name, ' '.join(receipt.read_text().split()), flush=True)
    crash = subprocess.run(ADB+['logcat', '-b', 'crash', '-d', '-v', 'time'], timeout=60, capture_output=True, text=True, errors='replace').stdout
    for line in crash.splitlines()[:160]:
        print('CRASH', API, number, line[:300], flush=True)
    print('ACCEPTANCE', API, number, 'tests passed' if passed else 'tests failed', 'exit', done.returncode, flush=True)


def stress(variant, gaps, rounds):
    subprocess.run(ADB+['logcat', '-c'], timeout=30, check=False)
    done = subprocess.run(ADB+['shell', 'am', 'instrument', '-w', '-r', '-e', 'class', 'com.familyconnect.app.ReplacementStressTest',
                               '-e', 'variant', variant, '-e', 'gaps', gaps, '-e', 'rounds', str(rounds), '-e', 'port', str(PORT),
                               'com.familyconnect.app.pilot.test/androidx.test.runner.AndroidJUnitRunner'],
                          capture_output=True, text=True, timeout=900).stdout
    print('STRESS', API, variant, 'OK' if 'OK (1 test)' in done else done[-1500:], flush=True)
    log = subprocess.run(ADB+['logcat', '-d', '-v', 'time'], timeout=60, capture_output=True, text=True, errors='replace').stdout
    shown = 0
    for line in log.splitlines():
        if 'FcStress' in line and ('TOTAL' in line or shown < 40):
            shown += 1
            print('STRESS', API, line[line.index('FcStress'):][:260], flush=True)
    counts = {}
    for found in TROUBLE.finditer(log):
        counts[found.group(0)] = counts.get(found.group(0), 0)+1
    print('STRESS', API, variant, 'in the log of Android:', counts, flush=True)
    if variant == 'kept':
        results.append('OK (1 test)' not in done or re.search(r'TOTAL kept .*traffic_past_the_vpn=[1-9]', log) is not None)


def listen():
    server = socket.create_server(('0.0.0.0', PORT))
    while True:
        server.accept()[0].close()


threading.Thread(target=listen, daemon=True).start()
suite(0)
print('Network of the phone:', fixture.leave_one_network(ADB, int(API)), flush=True)
stress('kept', '0_50', 30)
suite(1)
print('Network of the phone:', fixture.leave_one_network(ADB, int(API)), flush=True)
stress('reused', '0_50_100_200', 15)
sys.exit(any(results))
