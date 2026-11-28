"""Run real distinct-UID routing only on one explicitly selected emulator."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


class GuestDNS:
    def __init__(self, adb, output):
        self.adb, self.output = adb, output
        self.previous = None
        self.chain = False
        self.rules = []

    def command(self, *arguments):
        return subprocess.check_output(self.adb + ['shell', shlex.join(arguments)], text=True, timeout=15).strip()

    def start(self):
        if self.command('getprop', 'ro.kernel.qemu') != '1':
            raise RuntimeError('DNS_DISPOSABLE_EMULATOR_REQUIRED')
        subprocess.run(self.adb + ['root'], check=True, capture_output=True, timeout=15)
        subprocess.run(self.adb + ['wait-for-device'], check=True, timeout=20)
        if self.command('id', '-u') != '0':
            raise RuntimeError('DNS_EMULATOR_ROOT_REQUIRED')
        self.previous = self.command('settings', 'get', 'global', 'private_dns_mode')
        (self.output / 'dns-prestate.json').write_text(json.dumps(dict(private_dns_mode=self.previous)))
        self.command('iptables', '-w', '3', '-t', 'nat', '-N', 'FC_ROUTING_DNS')
        self.chain = True
        self.command('iptables', '-w', '3', '-t', 'nat', '-A', 'FC_ROUTING_DNS', '-p', 'udp',
                     '-j', 'DNAT', '--to-destination', '10.0.2.2:51907')
        rule = ['OUTPUT', '-d', '10.0.2.3', '-p', 'udp', '--dport', '53',
                '-m', 'string', '--algo', 'bm', '--hex-string', '|07726f7574696e67047465737400|',
                '-j', 'FC_ROUTING_DNS']
        self.command('iptables', '-w', '3', '-t', 'nat', '-A', *rule)
        self.rules.append(rule)
        self.command('settings', 'put', 'global', 'private_dns_mode', 'off')
        if self.command('settings', 'get', 'global', 'private_dns_mode') != 'off':
            raise RuntimeError('DNS_FIXTURE_POLICY_REFUSED')

    def close(self):
        failures = []
        commands = []
        if self.chain:
            try:
                value = self.command('iptables', '-w', '3', '-t', 'nat', '-nvxL', 'FC_ROUTING_DNS')
                (self.output / 'dns-rule-counters.txt').write_text(value)
            except Exception as error:
                failures.append(type(error).__name__)
        commands += [['iptables', '-w', '3', '-t', 'nat', '-D', *rule] for rule in reversed(self.rules)]
        if self.chain:
            commands += [['iptables', '-w', '3', '-t', 'nat', action, 'FC_ROUTING_DNS'] for action in ('-F', '-X')]
        if self.previous is not None:
            commands.append(['settings', 'delete', 'global', 'private_dns_mode'] if self.previous == 'null' else
                            ['settings', 'put', 'global', 'private_dns_mode', self.previous])
        for command in commands:
            try:
                self.command(*command)
            except Exception as error:
                failures.append(type(error).__name__)
        if self.previous is not None:
            try:
                if self.command('settings', 'get', 'global', 'private_dns_mode') != self.previous:
                    failures.append('DNS_POLICY_NOT_RESTORED')
            except Exception as error:
                failures.append(type(error).__name__)
        (self.output / 'dns-cleanup.json').write_text(json.dumps(dict(failures=failures)))
        if failures:
            raise RuntimeError('DNS_FIXTURE_CLEANUP_FAILED')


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


def failure_diagnostics(adb, output):
    results = []
    for name, arguments in (
        ('lastanr', ['shell', 'dumpsys', 'activity', 'lastanr']),
        ('activities', ['shell', 'dumpsys', 'activity', 'activities']),
        ('input', ['shell', 'dumpsys', 'input']),
        ('connectivity', ['shell', 'dumpsys', 'connectivity']),
        ('interfaces', ['shell', 'ip', 'address', 'show']),
        ('rules', ['shell', 'ip', 'rule', 'show']),
        ('routes', ['shell', 'ip', 'route', 'show', 'table', 'all']),
        ('logcat', ['logcat', '-d', '-v', 'threadtime', '-t', '4000', '-b', 'main', '-b', 'system', '-b', 'crash'])):
        try:
            value = subprocess.run(adb + arguments, capture_output=True, timeout=12)
            raw = value.stdout + value.stderr
            (output / ('failure-' + name + '.log')).write_bytes(raw[:1048576])
            results.append(dict(name=name, status=value.returncode, truncated=len(raw) > 1048576))
        except subprocess.TimeoutExpired:
            results.append(dict(name=name, category='DIAGNOSTIC_TIMEOUT'))
    (output / 'failure-diagnostics.json').write_text(json.dumps(results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--gradle', default='gradle')
    parser.add_argument('--visual-only', action='store_true')
    parser.add_argument('--method', choices=['rejection', 'serviceConnectPendingAndResumeUseDifferentSnapshots', 'rejectedIncludeRecoversThroughScreenServiceAndTraffic', 'catalogMatchesCurrentProfileLaunchersNotSystemFlag'])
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
    native = ROOT/'clients/android/awg-generated'
    log = (output/'fixture.log').open('w')
    fixture = subprocess.Popen([sys.executable, str(ROOT/'pilot/android-app-vpn/fixture.py'),
                                '--out', str(output/'fixture'), '--awg-peer', str(native/'app-vpn-peer'),
                                '--xray', str(native/'xray-peer')], stdout=log, stderr=subprocess.STDOUT)
    dns = GuestDNS(adb, output)
    try:
        deadline = time.monotonic()+30
        while not (output/'fixture/ready.json').exists():
            if fixture.poll() is not None or time.monotonic()>deadline:
                raise RuntimeError('Isolated fixture not ready')
            time.sleep(.2)
        dns.start()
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
            if 'Success' not in run(adb+['install', *flags, str(apk)], timeout=90):
                raise RuntimeError('Fixture installation failed')
        run(adb+['push', str(apks[2]), '/data/local/tmp/fc-app-probe-alpha.apk'])
        selection = 'com.familyconnect.app.AppVpnRuntimeTest'+('#'+args.method if args.method else '#screenSavesRealRoutingAndPendingSelection' if args.visual_only else '')
        if args.method == 'rejection':
            selection = 'com.familyconnect.app.AppVpnRejectedPolicyTest'
        elif not args.method and not args.visual_only:
            selection += ',com.familyconnect.app.AppVpnRejectedPolicyTest'
        completed = subprocess.run(adb+['shell', 'am', 'instrument', '-w', '-r', '-e', 'class', selection,
                         '-e', 'fc_app_vpn', 'true', 'com.familyconnect.app.pilot.test/androidx.test.runner.AndroidJUnitRunner'],
                         capture_output=True, text=True, timeout=600)
        result = completed.stdout
        (output/'instrumentation.log').write_text(result+completed.stderr)
        if args.method:
            name = ('rejection' if args.method == 'rejection' else 'ui-recovery' if args.method.startswith('rejected')
                    else 'service' if args.method.startswith('serviceConnect') else 'catalog')
            names = (name,)
        else:
            names = ('screen',) if args.visual_only else ('routing', 'automatic', 'screen', 'owner-health', 'package-removal', 'service', 'catalog', 'ui-recovery', 'rejection')
        missing = collect_receipts(adb, output, names)
        if completed.returncode:
            raise RuntimeError('Instrumentation command failed; see instrumentation.log')
        if ('OK (1 test)' if args.visual_only or args.method else 'OK (10 tests)') not in result or any(value in result for value in ('FAILURES!!!', 'INSTRUMENTATION_FAILED', 'INSTRUMENTATION_STATUS_CODE: -3', 'INSTRUMENTATION_STATUS_CODE: -4')):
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
        result = dict(api=run(adb+['shell','getprop','ro.build.version.sdk']).strip(), result='PASS',
                      scope='screen/TCP only' if args.visual_only else 'real AWG/TCP/Auto; MESH owned TUN with REALITY substitute carrier')
    finally:
        original = sys.exc_info()[1]
        cleanup_failure = None
        if original is not None:
            try:
                failure_diagnostics(adb, output)
            except Exception as error:
                original.add_note('ROUTING_DIAGNOSTIC_' + type(error).__name__)
        try:
            dns.close()
        except Exception as error:
            if original is not None:
                original.add_note('DNS_CLEANUP_' + type(error).__name__)
            else:
                cleanup_failure = error
        if fixture.poll() is None:
            fixture.terminate()
            try:
                fixture.wait(timeout=10)
            except subprocess.TimeoutExpired:
                fixture.kill(); fixture.wait(timeout=5)
        log.close()
        if cleanup_failure is not None:
            raise cleanup_failure
    print(json.dumps(result))


if __name__ == '__main__':
    main()
