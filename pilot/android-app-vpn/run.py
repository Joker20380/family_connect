"""Run real distinct-UID routing only on one explicitly selected emulator."""
import argparse
import collections
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
INSTALL_TIMEOUT = 90
NETWORK_TIMEOUT = 40
# The two networks of an emulator: the name svc has for each, and its line in dumpsys connectivity.
# Android 12 and 15 print ni{WIFI CONNECTED ..., Android 8.1 and 9 print ni{[type: WIFI[], state: CONNECTED...
NETWORKS = {'Wi-Fi': ('wifi', re.compile(r'NetworkAgentInfo\{.*\bni\{(\[type: )?WIFI\b')),
            'mobile': ('data', re.compile(r'NetworkAgentInfo\{.*\bni\{(\[type: )?MOBILE\b'))}
# The runner's own timeline, crashes, and the network decisions of Android around them, down to its Wi-Fi.
FAILURE_LOG = re.compile(r'TestRunner|AndroidRuntime|libc |DEBUG|ConnectivityService|NetworkMonitor|Vpn|'
                         r'wpa_supplicant|IpClient|IpReachability|DhcpClient|DataNetwork')
# What every process repeats all the time; it pushes the network decisions out of the report.
NOISE = re.compile(r'Access denied finding property|requestNetwork for uid')
# A test that can run on its own, and the receipt it leaves.
METHODS = {'rejection': 'rejection', 'rejectedIncludeRecoversThroughScreenServiceAndTraffic': 'ui-recovery',
           'catalogMatchesCurrentProfileLaunchersNotSystemFlag': 'catalog', 'independentUidsUseRealBuildersAndTraffic': 'routing',
           'awgConnectsWithItsFirstHandshake': 'awg-handshake', 'awgRefusesOldConnectionsAtOnce': 'awg-refusal',
           'namesAskedBeforeTheTunnelAreAnsweredByIt': 'waiting-dns', 'quickReplacementsKeepThePhoneInTheVpn': 'replacements'}


def ask(adb, query):
    """One bounded question to the emulator: adb itself may be what is stuck."""
    try:
        result = subprocess.run(adb+query, capture_output=True, text=True, errors='replace', timeout=20)
    except subprocess.TimeoutExpired:
        return 'no answer'
    return (result.stdout+result.stderr).strip()


def only_network(adb, kept, dropped):
    """Leave the emulator one of its two networks and wait until that one is the default."""
    ask(adb, ['shell', 'svc', NETWORKS[kept][0], 'enable'])
    deadline = time.monotonic()+NETWORK_TIMEOUT
    while True:
        # Every time, not once: a command given right after the boot can be lost.
        ask(adb, ['shell', 'svc', NETWORKS[dropped][0], 'disable'])
        state = ask(adb, ['shell', 'dumpsys', 'connectivity'])
        if (re.search(r'Active default network: \d', state) and NETWORKS[kept][1].search(state)
                and not NETWORKS[dropped][1].search(state)):
            return True
        if time.monotonic() > deadline:
            seen = [line.strip()[:200] for line in state.splitlines() if re.match(r'\s*(Active default network|NetworkAgentInfo)', line)]
            print(f'Not on the {kept} network alone in {NETWORK_TIMEOUT} s:', *seen[:8], sep='\n', flush=True)
            return False
        time.sleep(1)


def leave_one_network(adb, api):
    """Leave the emulator one network under the VPN, and return its name.

    After a VPN change Google Play services can report the network as bad, and its next check can fail. With two
    networks Android then moves to the other one for a second. Android 15 also closes its mobile network and opens
    it again, and some of its emulators have none at all, so there Wi-Fi is the one to keep. Either way a running
    probe loses its connection, which looks like a wrong route.
    """
    order = ('Wi-Fi', 'mobile') if api >= 35 else ('mobile', 'Wi-Fi')
    for kept, dropped in (order, order[::-1]):
        if only_network(adb, kept, dropped):
            return kept
    raise RuntimeError('The emulator has neither a mobile network nor Wi-Fi')


def report_device(adb):
    """Print what a hung installation left behind."""
    for query in (['shell', 'getprop', 'sys.boot_completed'], ['shell', 'dumpsys', 'package', 'installs'],
                  ['logcat', '-d', 'PackageManager:V', 'PackageInstaller:V', 'DefContainer:V', 'installd:V',
                   'dex2oat:V', 'ActivityManager:I', 'Watchdog:V', '*:S']):
        print(' '.join(['adb', *query[:4]])+':\n'+ask(adb, query)[-6000:], flush=True)


def report_failure(adb, result, since):
    """Print which test failed and why; instrumentation.log itself is only in the uploaded receipts.

    since is the emulator's clock before the tests: its log also holds the test runs before this one.
    """
    verdict = result[max(result.rfind('INSTRUMENTATION_RESULT:'), 0):]
    recent = collections.deque(maxlen=120)
    for line in ask(adb, ['logcat', '-d', '-b', 'main', '-b', 'system', '-b', 'crash', '-v', 'time', '-T', since]).splitlines():
        if FAILURE_LOG.search(line) and not NOISE.search(line):
            recent.append(line[:300])
            if re.search(r'TestRunner.*: failed:', line):
                break
    text = verdict[:12000]+'\nEmulator log before the first failure:\n'+'\n'.join(recent)
    # Longer than any test name, so only an encoded payload can match.
    print(re.sub(r'[A-Za-z0-9+/=_-]{64,}', '[redacted]', text), flush=True)


def install(adb, apk, flags):
    """Install one fixture APK. A refusal fails at once; only an attempt without any answer is repeated, once."""
    for _ in range(2):
        try:
            answer = subprocess.check_output(adb+['install', *flags, str(apk)], text=True, timeout=INSTALL_TIMEOUT)
        except subprocess.TimeoutExpired:
            print(f'adb install {apk.name}: no answer in {INSTALL_TIMEOUT} s', flush=True)
            report_device(adb)
            continue
        if 'Success' not in answer:
            raise RuntimeError('Fixture installation failed')
        return
    raise RuntimeError('Fixture installation hung twice; see the device state above')


def collect_receipts(adb, output, names):
    failures = []
    for name in names:
        result = subprocess.run(adb+['shell', 'run-as', 'com.familyconnect.app.pilot', 'cat', 'files/app-vpn-'+name+'.json'],
                                capture_output=True, text=True, timeout=30)
        try:
            if result.returncode:
                raise ValueError('Missing receipt')
            parsed = json.loads(result.stdout)
        except ValueError:
            failures.append(name)
        else:
            (output/(name+'.json')).write_text(json.dumps(parsed, indent=2))
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--gradle', default='gradle')
    parser.add_argument('--visual-only', action='store_true')
    parser.add_argument('--method', choices=METHODS)
    parser.add_argument('--baseline-apk', type=Path)
    args = parser.parse_args()
    if not args.serial.startswith('emulator-') or not args.serial[9:].isdigit():
        raise SystemExit('An emulator serial is required')
    os.umask(0o077)
    output = args.out.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    adb = ['adb', '-s', args.serial]

    def run(command, **kwargs):
        return subprocess.check_output(command, text=True, timeout=kwargs.pop('timeout', 30), **kwargs)

    if run(adb+['shell', 'getprop', 'ro.kernel.qemu']).strip() != '1':
        raise SystemExit('Disposable emulator required')
    wifi = ask(adb, ['shell', 'settings', 'get', 'global', 'wifi_on'])
    native = ROOT/'clients/android/awg-generated'
    log = (output/'fixture.log').open('w')
    fixture = subprocess.Popen([sys.executable, str(ROOT/'pilot/android-app-vpn/fixture.py'),
                                '--out', str(output/'fixture'), '--awg-peer', str(native/'app-vpn-peer'),
                                '--xray', str(native/'xray-peer')], stdout=log, stderr=subprocess.STDOUT)
    try:
        api = int(run(adb+['shell', 'getprop', 'ro.build.version.sdk']))
        print('Network under the VPN:', leave_one_network(adb, api), flush=True)
        deadline = time.monotonic()+30
        while not (output/'fixture/ready.json').exists():
            if fixture.poll() is not None or time.monotonic()>deadline:
                raise RuntimeError('Isolated fixture not ready')
            time.sleep(.2)
        subprocess.run([args.gradle, '--no-daemon', '--max-workers=2', '-p', str(ROOT/'pilot/android-app-vpn/probes'),
                        '-PfcProbeAssets='+str(output/'fixture/probe-assets'), 'assembleDebug'], check=True, timeout=300)
        app = ROOT/'clients/android/app/build/outputs/apk'
        probes = ROOT/'pilot/android-app-vpn/probes/app/build/outputs/apk'
        apks = [app/'debug/app-debug.apk', app/'androidTest/debug/app-debug-androidTest.apk',
                probes/'alpha/debug/app-alpha-debug.apk', probes/'beta/debug/app-beta-debug.apk']
        if args.baseline_apk:
            apks[0] = args.baseline_apk.resolve(strict=True)
        for index, apk in enumerate(apks):
            flags = ['-r', '-d'] if args.baseline_apk and index == 0 else ['-r']
            install(adb, apk, flags)
        run(adb+['push', str(apks[2]), '/data/local/tmp/fc-app-probe-alpha.apk'])
        selection = 'com.familyconnect.app.AppVpnRuntimeTest'+('#'+args.method if args.method else '#screenSavesRealRoutingAndPendingSelection' if args.visual_only else '')
        if args.method == 'rejection':
            selection = 'com.familyconnect.app.AppVpnRejectedPolicyTest'
        elif not args.method and not args.visual_only:
            selection += ',com.familyconnect.app.AppVpnRejectedPolicyTest'
        since = run(adb+['shell', "date '+%m-%d %H:%M:%S.000'"]).strip()
        completed = subprocess.run(adb+['shell', 'am', 'instrument', '-w', '-r', '-e', 'class', selection,
                         '-e', 'fc_app_vpn', 'true', 'com.familyconnect.app.pilot.test/androidx.test.runner.AndroidJUnitRunner'],
                         capture_output=True, text=True, timeout=600)
        result = completed.stdout
        (output/'instrumentation.log').write_text(result+completed.stderr)
        if args.method:
            names = (METHODS[args.method],)
        else:
            names = ('screen',) if args.visual_only else ('routing', 'automatic', 'screen', 'owner-health', 'package-removal', 'service', 'catalog', 'ui-recovery', 'rejection', 'awg-handshake', 'awg-refusal', 'waiting-dns', 'replacements')
        missing = collect_receipts(adb, output, names)
        failed = ('OK (1 test)' if args.visual_only or args.method else 'OK (14 tests)') not in result or any(value in result for value in ('FAILURES!!!', 'INSTRUMENTATION_FAILED', 'INSTRUMENTATION_STATUS_CODE: -3', 'INSTRUMENTATION_STATUS_CODE: -4'))
        if completed.returncode or failed:
            report_failure(adb, result+completed.stderr, since)
        if completed.returncode:
            raise RuntimeError('Instrumentation command failed; see instrumentation.log')
        if failed:
            raise RuntimeError('Per-app routing acceptance failed; see instrumentation.log')
        if missing:
            raise RuntimeError('Missing routing receipts: '+', '.join(missing))
        if args.method:
            return
        visuals = output/'visuals'
        visuals.mkdir()
        remote_visuals = '/sdcard/Android/data/com.familyconnect.app.pilot/files/app-vpn-visual/'
        subprocess.run(adb+['pull', remote_visuals, str(visuals/'en')], check=True, timeout=30)
        scale = run(adb+['shell', 'settings', 'get', 'system', 'font_scale']).strip()
        try:
            run(adb+['shell', 'settings', 'put', 'system', 'font_scale', '1.5'])
            result = run(adb+['shell', 'am', 'instrument', '-w', '-r', '-e', 'class',
                             'com.familyconnect.app.AppVpnRuntimeTest#screenSavesRealRoutingAndPendingSelection',
                             '-e', 'fc_app_vpn', 'true', '-e', 'app_vpn_language', 'ru',
                             'com.familyconnect.app.pilot.test/androidx.test.runner.AndroidJUnitRunner'], timeout=90)
            (output/'visual-ru-large.log').write_text(result)
            subprocess.run(adb+['pull', remote_visuals, str(visuals/'ru-large')], check=True, timeout=30)
            if 'OK (1 test)' not in result:
                raise RuntimeError('Large-font visual/runtime fixture failed; see visual-ru-large.log')
        finally:
            run(adb+['shell', 'settings', 'put', 'system', 'font_scale', scale if scale != 'null' else '1.0'])
        print(json.dumps(dict(api=str(api), result='PASS',
                              scope='screen/TCP only' if args.visual_only else 'real AWG/TCP/Auto; MESH owned TUN with REALITY substitute carrier')))
    finally:
        ask(adb, ['shell', 'svc', 'data', 'enable'])
        if wifi != '0':
            ask(adb, ['shell', 'svc', 'wifi', 'enable'])
        if fixture.poll() is None:
            fixture.terminate()
            try:
                fixture.wait(timeout=10)
            except subprocess.TimeoutExpired:
                fixture.kill(); fixture.wait(timeout=5)
        log.close()


if __name__ == '__main__':
    main()
