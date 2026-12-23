"""Temporary, never merged: run AwgSoakTest of two builds on one emulator and print what the phone's DNS did."""
import calendar
import collections
import importlib.util
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
API, BUILDS, OUTPUT = int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
ROUNDS, PASSES = sys.argv[4], int(sys.argv[5])
ADB = ['adb', '-s', 'emulator-5554']
PILOT = 'com.familyconnect.app.pilot'
PACKET = re.compile(r'^(\d+\.\d+) .*?IP6? (\S+)\.(\d+) > (\S+)\.(\d+): (.*)$')
RESOLVER = re.compile(r'validat|TCP Handshake|TLS Handshake|No usable|Socket failed|1\.1\.1\.1')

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


def clock(line):
    """The time of a logcat line; the emulator runs in UTC."""
    found = re.match(r'(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)\.(\d+)', line)
    if not found:
        return 0
    month, day, hour, minute, second, part = map(int, found.groups())
    return calendar.timegm((time.gmtime().tm_year, month, day, hour, minute, second))+part/1000


def outside(address):
    return address.startswith('10.0.2.') or address.startswith('fec0:') or address.startswith('192.168.')


def explain(log, wire):
    """One line for a session: where DNS and DNS over TLS went after it began."""
    count = collections.Counter()
    for line in wire:
        packet = PACKET.match(line)
        if packet and packet.group(4) == '1.1.1.1':
            count[('ordinary' if outside(packet.group(2)) else 'tunnel')+packet.group(5)] += 1
        # Nobody but the new layer resets a connection of the ordinary address: the real 1.1.1.1 answers there.
        if packet and packet.group(2) == '1.1.1.1' and packet.group(3) == '853' and outside(packet.group(4)) and 'R' in packet.group(6).split(']')[0]:
            count['resets853'] += 1
    validated = any(re.search(r'validateDnsTlsServer returned 1 for 1\.1\.1\.1|Validation success', line) for line in log)
    return f'wire={dict(count)} validated_outside={validated}'


def main():
    OUTPUT.mkdir(parents=True)
    print('PHONE', adb('shell', 'getprop', 'ro.build.fingerprint'), 'private_dns_mode', adb('shell', 'settings', 'get', 'global', 'private_dns_mode'), flush=True)
    adb('logcat', '-b', 'all', '-G', '16M')
    adb('shell', 'setprop', 'persist.log.tag.resolv', 'VERBOSE')
    print('NETWORK', routing.leave_one_network(ADB, API), flush=True)
    fixture = subprocess.Popen([sys.executable, str(ROOT/'pilot/android-app-vpn/fixture.py'), '--out', str(OUTPUT/'fixture'),
                                '--awg-peer', str(BUILDS/'apk-after/app-vpn-peer'), '--xray', str(BUILDS/'apk-after/xray-peer')])
    deadline = time.monotonic()+30
    while not (OUTPUT/'fixture/ready.json').exists():
        assert fixture.poll() is None and time.monotonic() < deadline, 'Isolated fixture not ready'
        time.sleep(.2)
    logcat = capture('logcat.txt', ADB+['logcat', '-b', 'all', '-v', 'threadtime'])
    wire = capture('wire.txt', ADB+['shell', 'su', '0', 'tcpdump', '-i', 'any', '-nn', '-tt', '-l', '-s', '120', 'port', '853', 'or', 'port', '53'])
    table, shown = collections.defaultdict(list), 0
    for number in range(PASSES):
        for variant in ('after', 'refuse'):
            for package in (PILOT+'.test', PILOT):
                adb('uninstall', package)
            for apk in ('app-debug.apk', 'app-debug-androidTest.apk'):
                routing.install(ADB, BUILDS/f'apk-{variant}'/apk, ['-r'])
            log_start, wire_start = logcat.stat().st_size, wire.stat().st_size
            try:
                done = subprocess.run(ADB+['shell', 'am', 'instrument', '-w', '-r', '-e', 'class', 'com.familyconnect.app.AwgSoakTest', '-e', 'fc_rounds', ROUNDS,
                                           PILOT+'.test/androidx.test.runner.AndroidJUnitRunner'], capture_output=True, text=True, timeout=1500)
                verdict = 'OK' if 'OK (1 test)' in done.stdout else done.stdout[-1500:]
            except subprocess.TimeoutExpired:
                verdict = 'TIMEOUT'
            time.sleep(1)
            print(f'PASS {number+1} variant={variant} {verdict}', flush=True)
            log, packets = tail(logcat, log_start), tail(wire, wire_start)
            starts = [index for index, line in enumerate(log) if 'FCSOAK' in line and 'START ' in line]+[len(log)]
            for begin, end in zip(starts, starts[1:]):
                part = log[begin:end]
                results = [line for line in part if 'FCSOAK' in line and 'RESULT ' in line]
                if not results:
                    continue
                since, until = clock(part[0]), clock(results[0])
                seen = [line for line in packets if PACKET.match(line) and since <= float(line.split(' ', 1)[0]) <= until]
                fields = dict(item.split('=', 1) for item in results[0].split('RESULT ', 1)[1].split() if '=' in item)
                print(f'RESULT api={API} variant={variant} '+results[0].split('RESULT ', 1)[1]+' '+explain(part, seen), flush=True)
                key = (fields.get('mode'), fields.get('load'), variant)
                table[key].append(fields)
                if fields.get('resolver', '').startswith('silent') and shown < 3:
                    shown += 1
                    print('SILENT SESSION, the phone\'s own log', *[line[:230] for line in part if RESOLVER.search(line) or re.search(r'FCSOAK +: (START|SILENT|RESULT)|Adding iface|Removing iface|Setting DNS servers', line)][:90], sep='\n  ')
                    print('SILENT SESSION, port 853', *[line[:170] for line in seen if '1.1.1.1.853' in line][:70], sep='\n  ')
                    print('SILENT SESSION, port 53', *[line[:150] for line in seen if '1.1.1.1.53:' in line][:40], sep='\n  ')
                    print('SILENT SESSION, resolver state', *[line.split('DUMP ', 1)[1][:200] for line in part if 'DUMP ' in line][:140], sep='\n  ', flush=True)
    for (mode, load, variant), rows in sorted(table.items(), key=str):
        handshakes = [int(row['handshake_ms']) for row in rows if 'handshake_ms' in row]
        silent = [int(row['silent_ms']) for row in rows if row.get('resolver', '').startswith('silent')]
        if mode.endswith('-start'):
            print(f'SUMMARY api={API} mode={mode} variant={variant} starts={len(rows)} errors={sum("error" in row for row in rows)} connected_ms={sorted(handshakes)} '
                  + ' '.join(f'{name}={[row.get(name) for row in rows]}' for name in ('during', 'hung', 'failed', 'longest_ms', 'fresh', 'repeated')), flush=True)
            continue
        print(f'SUMMARY api={API} mode={mode} load={load} variant={variant} sessions={len(rows)} errors={sum("error" in row for row in rows)} '
              f'handshake_ms median={statistics.median(handshakes) if handshakes else None} max={max(handshakes, default=None)} '
              f'dns_silent={len(silent)} silent_ms={silent}', flush=True)
    fixture.terminate()


main()
