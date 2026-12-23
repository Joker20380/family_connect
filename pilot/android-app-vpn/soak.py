"""Temporary measurement, removed before merge: repeat the routing test on one network and follow every direct connection to its end."""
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
TEST = [] if MODE == 'full' else ['--method', 'independentUidsUseRealBuildersAndTraffic']
# Only the emulator's own networks: the VPN networks of the test change all the time.
NETWORK = re.compile(r'networkSetDefault|reportNetworkConnectivity\(10[0-9],|\[\d+ (WIFI|CELLULAR|MOBILE)[^|\]]*\] (validation|disconnected|EVENT)|'
                     r'NetworkAgentInfo \[(WIFI|MOBILE)[^\]]*\] (validation|disconnected|EVENT)|CTRL-EVENT-(DIS)?CONNECTED')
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
    with path.open(errors='replace') as stream:
        stream.seek(start)
        return stream.read().splitlines()


def flows(lines):
    """Connections of the direct route: when each SYN left, when the answer came, when the phone closed it."""
    found, current = [], {}
    for line in lines:
        packet = PACKET.match(line)
        if not packet:
            continue
        at, source, source_port, target, target_port, flags = packet.groups()
        at = float(at)
        if source.startswith('10.0.2.') and target_port == '51904':
            key = (source, source_port)
            if flags == 'S':
                if key not in current or current[key]['answer']:
                    current[key] = dict(key=key, syn=[], answer=None, closed=None)
                    found.append(current[key])
                current[key]['syn'].append(at)
            elif key in current and ('F' in flags or 'R' in flags):
                current[key]['closed'] = current[key]['closed'] or at
        elif flags == 'S.' and (target, target_port) in current:
            flow = current[target, target_port]
            flow['answer'] = flow['answer'] or at
    return found


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return []


def main():
    OUTPUT.mkdir(parents=True)
    print(adb('shell', 'getprop', 'ro.build.fingerprint'), adb('logcat', '-b', 'all', '-G', '16M'), 'MODE', MODE, flush=True)
    guest = capture('guest.txt', ADB+['shell', 'su', '0', 'tcpdump', '-i', 'any', '-nn', '-tt', '-s', '96', '-l', 'tcp', 'port', '51904'])
    failures, used, total = 0, {}, collections.Counter()
    for number in range(1, COUNT+1):
        adb('logcat', '-b', 'all', '-c')
        offset, started = guest.stat().st_size, time.monotonic()
        run = subprocess.run(RUN+['--serial', ADB[2], '--out', str(OUTPUT/str(number)), *TEST], capture_output=True, text=True)
        log = adb('logcat', '-b', 'all', '-d', '-v', 'threadtime', timeout=120).splitlines()
        time.sleep(2)
        direct = flows(packets(guest, offset))
        probes = [probe for probe in load(OUTPUT/str(number)/'routing.json') if 'package' in probe]
        networks = collections.Counter(re.sub(r' ?\d+$', '', probe.get('network') or 'none') for probe in probes)
        left = [flow['key'][1] for flow in direct if flow['answer'] and not flow['closed']]
        open_for = [flow['closed']-flow['answer'] for flow in direct if flow['answer'] and flow['closed']]
        reused = [(flow['key'][1], round(flow['syn'][0]-used[flow['key']][0]), 'closed' if used[flow['key']][1] else 'left open',
                   'answered' if flow['answer'] else 'NO ANSWER', len(flow['syn'])) for flow in direct if flow['key'] in used]
        for flow in direct:
            used[flow['key']] = (flow['syn'][-1], flow['closed'])
        chosen = re.search(r'Network under the VPN: (.*)', run.stdout)
        total.update(direct=len(direct), left=len(left), reused=len(reused), unanswered=sum(not flow['answer'] for flow in direct))
        print(f'SOAK run={number} exit={run.returncode} seconds={time.monotonic()-started:.0f} network={chosen and chosen.group(1)} probes={dict(networks)} '
              f'moved={sum(probe.get("network") != probe.get("network_after") for probe in probes)} direct={len(direct)} '
              f'unanswered={sum(not flow["answer"] for flow in direct)} repeated_syn={sum(len(flow["syn"]) > 1 for flow in direct)} '
              f'left_open={left} longest_open={max(open_for, default=0):.2f} reused={reused}', flush=True)
        for line in run.stdout.splitlines():
            if line.startswith('Not on the') or line.startswith('NetworkAgentInfo') or line.startswith('Active default'):
                print('  '+line[:220])
        failed_checks = [line[:200] for line in log if re.search(r'validation failed|disconnected, was', line) and re.search(r'WIFI|CELLULAR|MOBILE', line) and 'VPN' not in line]
        print('  bad network checks:', len(failed_checks), *failed_checks[:4], sep='\n  ')
        if run.returncode:
            failures += 1
            verdict = run.stdout[max(run.stdout.rfind('INSTRUMENTATION_RESULT:'), 0):]
            print('FAILED\n'+verdict[:9000]+run.stderr[-1500:])
            for probe in probes[-3:]:
                print('  probe '+json.dumps(probe)[:1800])
            for flow in direct:
                if len(flow['syn']) > 1 or not flow['answer']:
                    print('  syn', flow, 'used before', used.get(flow['key']))
            print('NETWORK\n'+'\n'.join(line[:220] for line in log if NETWORK.search(line))[-9000:], flush=True)
    print(f'SOAK RESULT: {failures} of {COUNT} runs failed {dict(total)}', flush=True)


main()
