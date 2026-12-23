"""Temporary measurement, removed before merge: repeat the long routing test and show what Android's own network did."""
import json
from pathlib import Path
import re
import subprocess
import sys
import time

COUNT, OUTPUT = int(sys.argv[1]), Path(sys.argv[2])
ADB = ['adb', '-s', 'emulator-5554']
TEST = 'independentUidsUseRealBuildersAndTraffic'
# What takes the emulator's own Wi-Fi or mobile network away. The test's VPN networks are left out.
PHYSICAL = re.compile(r'CTRL-EVENT-(?!SCAN|REGDOM)|IpReachability|onReachability|onProvisioningFailure|NUD_FAILED|'
                      r'\[\d+ (WIFI|CELLULAR|MOBILE)[^\]]*\] |[Ss]witching to new default network|DataNetwork|DhcpClient')
EVERYTHING = re.compile(r'ConnectivityService|NetworkMonitor|Vpn|netd|resolv|wpa_supplicant|[Ww]ifi|IpClient|IpReachability|DhcpClient|'
                        r'DataNetwork|DCT|DNC|NetworkAgent|InetDiag|TestRunner|FamilyConnect|appprobe|ActivityManager')


def adb(*query, timeout=60):
    try:
        return subprocess.run(ADB+list(query), capture_output=True, text=True, errors='replace', timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return 'no answer'


def unsettled(receipt):
    """Probes that saw the phone without a network, or on another one at the end than at the start."""
    try:
        probes = json.loads(receipt.read_text())
    except (OSError, ValueError):
        return ['no receipt']
    return [json.dumps({key: value for key, value in probe.items() if key not in ('nonce', 'uid', 'api', 'dns')}) for probe in probes
            if 'package' in probe and (probe.get('network') in (None, 'none') or probe['network'] != probe.get('network_after'))]


def host_wifi():
    """The program that carries the emulator's Wi-Fi runs on the runner and writes its own log there."""
    for path in sorted(Path('/tmp').rglob('*netsim*.log')):
        yield f'{path}: {path.stat().st_size} bytes\n'+path.read_text(errors='replace')[-2500:]


def main():
    OUTPUT.mkdir(parents=True)
    print(adb('shell', 'getprop', 'ro.build.fingerprint'), adb('logcat', '-b', 'all', '-G', '16M'), adb('logcat', '-b', 'all', '-g'), flush=True)
    print('NETWORKS AT START\n'+'\n'.join(line.strip()[:400] for line in adb('shell', 'dumpsys', 'connectivity').splitlines()
                                          if re.search(r'NetworkAgentInfo ?\{|Active default network', line))[:4000], flush=True)
    failures = 0
    for number in range(1, COUNT+1):
        adb('logcat', '-b', 'all', '-c')
        started = time.monotonic()
        run = subprocess.run([sys.executable, '-u', 'pilot/android-app-vpn/run.py', '--serial', ADB[2],
                              '--out', str(OUTPUT/str(number)), '--method', TEST], capture_output=True, text=True)
        log = adb('logcat', '-b', 'all', '-d', '-v', 'threadtime', timeout=120).splitlines()
        (OUTPUT/f'logcat-{number}.txt').write_text('\n'.join(log))
        physical = [line for line in log if PHYSICAL.search(line)]
        print(f'SOAK run={number} exit={run.returncode} seconds={time.monotonic()-started:.0f} '
              f'log_lines={len(log)} physical_events={len(physical)}', flush=True)
        for line in physical[-40:]:
            print('  net '+line[:230])
        for line in unsettled(OUTPUT/str(number)/'routing.json'):
            print('  probe '+line[:900])
        if run.returncode:
            failures += 1
            end = next((index for index, line in enumerate(log) if 'TestRunner' in line and 'failed:' in line), len(log))
            print('FAILED\n'+run.stdout[-9000:]+run.stderr[-1500:])
            print('EMULATOR LOG BEFORE THE FAILURE')
            print('\n'.join([line[:300] for line in log[:end+1] if EVERYTHING.search(line)][-450:]))
            print('\n'.join(host_wifi()), flush=True)
    print(f'SOAK RESULT: {failures} of {COUNT} runs failed', flush=True)


main()
