"""Temporary, never merged: run AutoDnsSoakTest of two builds on one emulator and print what became of the names."""
# Eight Android versions, two passes of each build. Fifth run: the final code alone.
import collections
import importlib.util
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
API, BUILDS, OUTPUT = int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
ROUNDS, PASSES = sys.argv[4], int(sys.argv[5])
VARIANTS = sys.argv[6].split(',') if len(sys.argv) > 6 else ('before', 'after')
MODES = sys.argv[7] if len(sys.argv) > 7 else 'auto-awg,auto-tcp,mesh,manual-awg'
ADB = ['adb', '-s', 'emulator-5554']
PILOT = 'com.familyconnect.app.pilot'
PARTS = ('early', 'blocked')

spec = importlib.util.spec_from_file_location('routing', ROOT/'pilot/android-app-vpn/run.py')
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


def adb(*query, timeout=60):
    try:
        done = subprocess.run(ADB+list(query), capture_output=True, text=True, errors='replace', timeout=timeout)
        return (done.stdout+done.stderr).strip()
    except subprocess.TimeoutExpired:
        return 'no answer'


def capture(name, command):
    path = OUTPUT/name
    subprocess.Popen(command, stdout=path.open('w'), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return path


def tail(path, start):
    with path.open(errors='replace') as stream:
        stream.seek(start)
        return stream.read().splitlines()


def report(log, packets, variant, table):
    """Print the starts of one instrumentation run and add them to the table."""
    shown = 0
    network, hung = [], False
    for line in log:
        if 'FCSOAK' not in line:
            # What Android does with its networks during a start, shown only when a question was lost in it.
            if re.search(r'(Adding|Removing) iface|DNS servers|Dnses|Established by|networkCreate|networkDestroy|networkAddUidRanges|networkRemoveUidRanges|networkAddInterface|networkAddRoute|setResolverConfiguration|resolv_set_nameservers', line):
                network.append(line[:230])
            continue
        if 'START ' in line:
            network, hung = [line[:120]], False
        if 'RESULT ' in line and hung and variant == 'after':
            print(*['  NET '+item for item in network[:40]], sep='\n', flush=True)
        if 'HUNG ' in line:
            hung = True
            print(f'HUNG api={API} variant={variant} '+line.split('HUNG ', 1)[1][:260], flush=True)
            name = re.search(r'name=(\S+)', line)
            if name and shown < 12:
                shown += 1
                print(*['    '+packet[:170] for packet in packets if name.group(1) in packet][:6], sep='\n', flush=True)
        elif 'RESULT ' in line:
            text = line.split('RESULT ', 1)[1]
            print(f'RESULT api={API} variant={variant} '+text[:1600], flush=True)
            fields = dict(item.split('=', 1) for item in text.split() if '=' in item)
            table[fields.get('mode', '?'), variant].append(fields)


def summary(table):
    for (mode, variant), rows in sorted(table.items()):
        good = [row for row in rows if 'error' not in row]
        text = f'SUMMARY api={API} mode={mode} variant={variant} starts={len(rows)} errors={len(rows)-len(good)} not_connected={sum(row.get("connected") != "true" for row in good)}'
        text += f' up_ms={sorted(int(row["up_ms"]) for row in good)}'
        for part in PARTS:
            for suffix in ('', '_hung', '_failed', '_vpn'):
                text += f' {part}{suffix}={sum(int(row.get(part+suffix, 0)) for row in good)}'
            took = sorted(int(value) for row in good for value in row.get(part+'_ms', '[]').strip('[]').split(',') if value)
            text += f' {part}_longest={took[-3:]}'
        later = sorted(int(value) for row in good for value in row.get('later_ms', '[]').strip('[]').split(',') if value)
        text += f' later={len(later)} later_over_1000={sum(value > 1000 for value in later)} later_longest={later[-5:]}'
        text += f' starts_with_hung={sum(any(int(row.get(part+"_hung", 0)) for part in PARTS) for row in good)}'
        for name in ('fresh', 'repeated'):
            text += f' {name}={[row.get(name) for row in good]}'
        print(text, flush=True)


def main():
    OUTPUT.mkdir(parents=True)
    print('PHONE', adb('shell', 'getprop', 'ro.build.fingerprint'), 'private_dns_mode', adb('shell', 'settings', 'get', 'global', 'private_dns_mode'), flush=True)
    adb('logcat', '-b', 'all', '-G', '16M')
    print('NETWORK', routing.leave_one_network(ADB, API), flush=True)
    fixture = subprocess.Popen([sys.executable, str(ROOT/'pilot/android-app-vpn/fixture.py'), '--out', str(OUTPUT/'fixture'),
                                '--awg-peer', str(BUILDS/'apk-after/app-vpn-peer'), '--xray', str(BUILDS/'apk-after/xray-peer')])
    deadline = time.monotonic()+30
    while not (OUTPUT/'fixture/ready.json').exists():
        assert fixture.poll() is None and time.monotonic() < deadline, 'Isolated fixture not ready'
        time.sleep(.2)
    logcat = capture('logcat.txt', ADB+['logcat', '-b', 'all', '-v', 'threadtime'])
    wire = capture('wire.txt', ADB+['shell', 'su', '0', 'tcpdump', '-i', 'any', '-nn', '-tt', '-l', '-s', '160', 'port', '53'])
    table = collections.defaultdict(list)
    for number in range(PASSES):
        for variant in VARIANTS:
            for package in (PILOT+'.test', PILOT):
                adb('uninstall', package)
            for apk in ('app-debug.apk', 'app-debug-androidTest.apk'):
                routing.install(ADB, BUILDS/f'apk-{variant}'/apk, ['-r'])
            log_start, wire_start = logcat.stat().st_size, wire.stat().st_size
            try:
                done = subprocess.run(ADB+['shell', 'am', 'instrument', '-w', '-r', '-e', 'class', 'com.familyconnect.app.AutoDnsSoakTest', '-e', 'fc_rounds', ROUNDS, '-e', 'fc_modes', MODES,
                                           PILOT+'.test/androidx.test.runner.AndroidJUnitRunner'], capture_output=True, text=True, timeout=1200)
                verdict = 'OK' if 'OK (1 test)' in done.stdout else done.stdout[-2500:]
            except subprocess.TimeoutExpired:
                verdict = 'TIMEOUT'
            time.sleep(1)
            log = tail(logcat, log_start)
            print(f'PASS {number+1} variant={variant} {verdict}', flush=True)
            report(log, tail(wire, wire_start), variant, table)
            if verdict != 'OK':
                print('CRASH', *[line[:260] for line in log if re.search(r'AndroidRuntime|FATAL|DEBUG +:|libc +: Fatal', line)][:60], sep='\n  ', flush=True)
    summary(table)
    fixture.terminate()


if __name__ == '__main__':
    main()
