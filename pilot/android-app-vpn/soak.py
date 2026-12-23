"""Temporary measurement, removed before merge: repeat the long routing test and show exactly what a failure lost."""
import collections
import json
from pathlib import Path
import re
import subprocess
import sys
import time

COUNT, OUTPUT, MODE = int(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
ADB = ['adb', '-s', 'emulator-5554']
RUN = [sys.executable, '-u', 'pilot/android-app-vpn/run.py']
if MODE == 'wifi':  # The harness as it was: Wi-Fi stays next to the mobile network.
    RUN = [sys.executable, '-u', '-c', 'import sys; sys.path.insert(0, "pilot/android-app-vpn"); import run; '
           'run.leave_mobile_network = lambda adb: None; run.main()']
TEST = [] if MODE == 'full' else ['--method', 'independentUidsUseRealBuildersAndTraffic']
# Only the emulator's own networks: the VPN networks of the test change all the time.
NETWORK = re.compile(r'networkSetDefault|reportNetworkConnectivity\(10[0-9],|\[\d+ (WIFI|CELLULAR|MOBILE)[^|\]]*\] (validation|disconnected|EVENT)|'
                     r'NetworkAgentInfo \[(WIFI|MOBILE)[^\]]*\] (validation|disconnected|EVENT)|NetReassign.* 10[0-9] → 10[0-9]|CTRL-EVENT-(DIS)?CONNECTED')
PACKET = re.compile(r'^(\d+\.\d+) .*?IP (\d+\.\d+\.\d+\.\d+)\.(\d+) > (\d+\.\d+\.\d+\.\d+)\.(\d+): Flags \[([^\]]+)\]')


def adb(*query, timeout=60):
    try:
        return subprocess.run(ADB+list(query), capture_output=True, text=True, errors='replace', timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return 'no answer'


def capture(name, command):
    path = OUTPUT/name
    subprocess.Popen(command, stdout=path.open('w'), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return path


def packets(path, start):
    """Lines the capture added since the given offset."""
    with path.open(errors='replace') as stream:
        stream.seek(start)
        return stream.read().splitlines()


def flows(lines):
    """Connections of the direct route: when each SYN left and when the answer came."""
    found = collections.OrderedDict()
    for line in lines:
        packet = PACKET.match(line)
        if not packet:
            continue
        at, source, source_port, target, target_port, flags = packet.groups()
        if flags == 'S' and source.startswith('10.0.2.') and target_port == '51904':
            found.setdefault((source, source_port), dict(syn=[], answer=None))['syn'].append(float(at))
        elif flags == 'S.' and (target, target_port) in found:
            flow = found[target, target_port]
            flow['answer'] = flow['answer'] or float(at)
    return found


def host_counters():
    text = subprocess.run(['nstat', '-az', 'TcpExtListenOverflows', 'TcpExtListenDrops', 'TcpExtTCPSynRetrans', 'TcpExtTCPTimeouts'],
                          capture_output=True, text=True).stdout
    return {line.split()[0]: int(line.split()[1]) for line in text.splitlines() if line.startswith('Tcp')}


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return []


def main():
    OUTPUT.mkdir(parents=True)
    print(adb('shell', 'getprop', 'ro.build.fingerprint'), adb('logcat', '-b', 'all', '-G', '16M'), 'MODE', MODE, flush=True)
    print('\n'.join(line.strip()[:200] for line in adb('shell', 'dumpsys', 'connectivity').splitlines()
                    if re.search(r'NetworkAgentInfo ?\{|Active default network', line))[:3000], flush=True)
    print('tcpdump:', adb('shell', 'su', '0', 'which', 'tcpdump').strip() or 'missing in the image', flush=True)
    guest = capture('guest.txt', ADB+['shell', 'su', '0', 'tcpdump', '-i', 'any', '-nn', '-tt', '-s', '96', '-l', 'tcp', 'port', '51904'])
    host = capture('host.txt', ['sudo', 'tcpdump', '-i', 'lo', '-nn', '-tt', '-s', '96', '-l', 'tcp', 'port', '51904'])
    failures = 0
    for number in range(1, COUNT+1):
        adb('logcat', '-b', 'all', '-c')
        offsets, before, started = (guest.stat().st_size, host.stat().st_size), host_counters(), time.monotonic()
        run = subprocess.run(RUN+['--serial', ADB[2], '--out', str(OUTPUT/str(number)), *TEST], capture_output=True, text=True)
        log = adb('logcat', '-b', 'all', '-d', '-v', 'threadtime', timeout=120).splitlines()
        guest_lines, host_lines = packets(guest, offsets[0]), packets(host, offsets[1])
        direct = flows(guest_lines)
        answered = [flow['answer']-flow['syn'][0] for flow in direct.values() if flow['answer']]
        probes = [probe for probe in load(OUTPUT/str(number)/'routing.json') if 'package' in probe]
        networks = collections.Counter(re.sub(r' ?\d+$', '', probe.get('network') or 'none') for probe in probes)
        moved = sum(probe.get('network') != probe.get('network_after') for probe in probes)
        print(f'SOAK run={number} exit={run.returncode} seconds={time.monotonic()-started:.0f} probes={dict(networks)} moved={moved} '
              f'direct={len(direct)} unanswered={sum(not flow["answer"] for flow in direct.values())} '
              f'repeated_syn={sum(len(flow["syn"]) > 1 for flow in direct.values())} slowest={max(answered, default=0):.3f} '
              f'host={ {key: value-before.get(key, 0) for key, value in host_counters().items()} }', flush=True)
        for key, flow in direct.items():
            if len(flow['syn']) > 1 or not flow['answer']:
                print('  syn', key, [f'{at:.3f}' for at in flow['syn']], 'answer', flow['answer'])
        if run.returncode:
            failures += 1
            verdict = run.stdout[max(run.stdout.rfind('INSTRUMENTATION_RESULT:'), 0):]
            print('FAILED\n'+(verdict[:5000] if TEST else run.stdout[-6000:])+run.stderr[-1500:])
            served = {record['path'].strip('/'): record for record in load(OUTPUT/str(number)/'fixture/traffic.json')}
            for probe in probes[-3:]:
                print('  probe '+json.dumps(probe)[:1800]+'\n  served '+str(served.get(probe.get('nonce'))))
            error = re.search(r'from /[\d.]+ \(port (\d+)\)', json.dumps(probes[-1:]))
            port = error.group(1) if error else None
            chosen = [line for line in guest_lines if port and f'.{port} ' in line.replace(':', ' ')] or guest_lines[-60:]
            print('PACKETS IN THE EMULATOR', port, '\n'+'\n'.join(line[:200] for line in chosen[:80]))
            first = PACKET.match(chosen[0]) if chosen else None
            if first:
                at = float(first.group(1))
                near = [line for line in host_lines if (packet := PACKET.match(line)) and at-1.5 < float(packet.group(1)) < at+6]
                print('PACKETS ON THE RUNNER\n'+'\n'.join(line[:200] for line in near[:120]))
            print('NETWORK\n'+'\n'.join(line[:220] for line in log if NETWORK.search(line))[-9000:], flush=True)
    print(f'SOAK RESULT: {failures} of {COUNT} runs failed', flush=True)


main()
