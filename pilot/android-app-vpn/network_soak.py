"""Temporary measurement, removed before merge: how long the emulator needs to reach its mobile network after the switches of consolidated_ci.py."""
import re
import subprocess
import sys
import time

from run import WIFI_NETWORK

ROUNDS, OFF, GAP = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
LOG = re.compile(r'(?i)\b(DNC|DN|DSMGR|DRM|DPM|DSRM|DPR|ANM|LBE|PhoneSwitcher|TNF|SST|WifiActiveModeWarden|WifiService|WifiClientModeImpl|'
                 r'ConnectivityService|NetworkMonitor|goldfish|libril|RILJ|rild)[-/ :\[(]')


def adb(*query, timeout=30):
    try:
        done = subprocess.run(['adb', *query], capture_output=True, text=True, errors='replace', timeout=timeout)
        return (done.stdout+done.stderr).strip()
    except subprocess.TimeoutExpired:
        return 'no answer'


def networks(state):
    return [line.strip()[:260] for line in state.splitlines()
            if re.search(r'^\s*NetworkAgentInfo ?\{|Active default network', line)]


def switched(limit):
    """Seconds until only the mobile network is left, or None."""
    started, trail, before = time.monotonic(), [], None
    while time.monotonic()-started < limit:
        state = adb('shell', 'dumpsys', 'connectivity')
        default = re.search(r'Active default network: (\w+)', state)
        now = (default and default.group(1), bool(WIFI_NETWORK.search(state)), 'MOBILE' in ' '.join(networks(state)))
        if now != before:
            trail.append(f'{time.monotonic()-started:.1f}s default={now[0]} wifi={now[1]} mobile={now[2]}')
            before = now
        if re.search(r'Active default network: \d', state) and not WIFI_NETWORK.search(state):
            return time.monotonic()-started, trail
        time.sleep(1)
    return None, trail


def main():
    print(adb('shell', 'getprop', 'ro.build.fingerprint'), adb('logcat', '-b', 'all', '-G', '16M'), flush=True)
    print('FIRST LOOK', *networks(adb('shell', 'dumpsys', 'connectivity')), 'always_on', adb('shell', 'settings', 'get', 'global', 'mobile_data_always_on'), sep='\n', flush=True)
    print('after boot', switched_after('boot'), flush=True)
    results = []
    for number in range(1, ROUNDS+1):
        adb('shell', 'svc', 'wifi', 'disable')
        adb('shell', 'svc', 'data', 'disable')
        time.sleep(OFF)
        adb('logcat', '-b', 'all', '-c')
        adb('shell', 'svc', 'wifi', 'enable')
        adb('shell', 'svc', 'data', 'enable')
        time.sleep(GAP)
        adb('shell', 'svc', 'wifi', 'disable')
        seconds, trail = switched(60)
        results.append(seconds)
        print(f'ROUND {number} seconds={seconds if seconds is None else round(seconds, 1)} {trail}', flush=True)
        if seconds is None:
            state = adb('shell', 'dumpsys', 'connectivity')
            print('NETWORKS', *networks(state), sep='\n')
            print('wifi_on', adb('shell', 'settings', 'get', 'global', 'wifi_on'), 'mobile_data', adb('shell', 'settings', 'get', 'global', 'mobile_data'),
                  'airplane', adb('shell', 'settings', 'get', 'global', 'airplane_mode_on'))
            print('WIFI', *[line.strip()[:200] for line in adb('shell', 'dumpsys', 'wifi').splitlines() if re.search(r'Wi-Fi is|mWifiState|curState|current state|mNetworkInfo', line)][:12], sep='\n')
            print('PHONE', *[line.strip()[:300] for line in adb('shell', 'dumpsys', 'telephony.registry').splitlines()
                             if re.search(r'mServiceState|mDataConnectionState|mDataActivity|mUserMobileDataState|mPreciseDataConnectionStates', line)][:12], sep='\n')
            log = [line[:330] for line in adb('logcat', '-b', 'all', '-d', '-v', 'time').splitlines() if LOG.search(line)]
            print('LOG', *log[:260], sep='\n')
            print('LONGER', *switched(180), flush=True)
            for name, commands in (('data again', (('data', 'disable'), ('data', 'enable'))), ('wifi again', (('wifi', 'enable'), ('wifi', 'disable')))):
                for command in commands:
                    adb('shell', 'svc', *command)
                    time.sleep(1)
                print('AFTER', name, *switched(60), flush=True)
    good = sorted(value for value in results if value is not None)
    print(f'NETWORK RESULT off={OFF} gap={GAP} rounds={len(results)} missed={results.count(None)} median={good[len(good)//2] if good else None} slowest={good[-3:]}', flush=True)


def switched_after(name):
    adb('shell', 'svc', 'wifi', 'disable')
    return switched(120)


main()
