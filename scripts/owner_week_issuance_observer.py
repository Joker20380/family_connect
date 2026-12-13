"""Passive RU forwarding observation; never dispatches, releases or retries RPC."""

import json
import os
from pathlib import Path
import socket
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_issuance_sandbox as issuance

TEST = Path('/opt/fc-test')
CHAIN_FIELDS = ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client')
EFFECTS = frozenset(('acquire', 'quiesce', 'stage', 'promote', 'commit-decision', 'resume', 'cleanup'))


def sample_flows(chains):
    descriptors = {}
    for node, chain in chains.items():
        owner = chain['owner_client']
        sandbox.require(sandbox.process_start(owner['pid']) == owner['starttime'], 'ISSUANCE_OWNER_REUSED')
        descriptors[node] = sandbox.process_fds(owner['pid'])
    flows = []
    for fields in (line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:]):
        remote_address, remote_port = fields[2].split(':')
        remote_address = socket.inet_ntoa(struct.pack('<I', int(remote_address, 16)))
        if fields[3] != '01' or remote_address not in sandbox.GATEWAYS.values() or int(remote_port, 16) != 22:
            continue
        node = next(name for name, address in sandbox.GATEWAYS.items() if address == remote_address)
        sandbox.require('socket:[' + fields[9] + ']' in descriptors[node], 'ISSUANCE_OLD_OR_DIRECT_FLOW')
        local_address, local_port = fields[1].split(':')
        connection = ' '.join((socket.inet_ntoa(struct.pack('<I', int(local_address, 16))),
                               str(int(local_port, 16)), remote_address, '22'))
        flows.append(dict(connection=connection, inode=fields[9], node=node, owner_client=chains[node]['owner_client']))
    return flows


def collect(operation, *, timeout=300):
    sandbox.require(sandbox.guest_boundary() == 'RU', 'ISSUANCE_OBSERVER_RU')
    spec = issuance.read(TEST / 'new.json')
    sandbox.require(spec['operation'] == operation + '-new', 'ISSUANCE_OBSERVER_OPERATION')
    before = {node: sandbox.route_chain(spec, node, 'new') for node in sandbox.GATEWAYS}
    old_spec = issuance.read(TEST / 'old.json')
    predecessor = {node: sandbox.route_chain(old_spec, node, 'old') for node in sandbox.GATEWAYS}
    identity = dict(pid=os.getpid(), starttime=sandbox.process_start(os.getpid()),
        boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), operation=operation,
        network_namespace=os.stat('/proc/self/ns/net').st_ino)
    report = dict(identity=identity, before=before, predecessor=predecessor, flows=[], status='UNKNOWN', started_at=time.time())
    first = sample_flows(before)
    sandbox.require(not first, 'ISSUANCE_DISPATCH_BEFORE_OBSERVER_READY')
    report['ready_monotonic_ns'] = time.monotonic_ns()
    report['first_sample'] = dict(monotonic_ns=report['ready_monotonic_ns'], flows=first)
    sandbox.save(TEST / 'issuance-observer.ready.json', report)
    deadline = time.monotonic() + timeout
    observed = {}
    try:
        while not (TEST / 'issuance-observer.stop.json').exists():
            sandbox.require(time.monotonic() < deadline, 'ISSUANCE_OBSERVER_TIMEOUT')
            for flow in sample_flows(before):
                key = (flow['node'], flow['connection'], flow['inode'])
                if key not in observed:
                    observed[key] = dict(flow, first_seen=time.time(), last_seen=time.time())
                else:
                    observed[key]['last_seen'] = time.time()
            time.sleep(.005)
        stop = issuance.read(TEST / 'issuance-observer.stop.json')
        sandbox.require(stop['identity'] == identity, 'ISSUANCE_OBSERVER_STOP_BINDING')
        report['after'] = {node: sandbox.route_chain(spec, node, 'new') for node in sandbox.GATEWAYS}
        report['predecessor_after'] = {node: sandbox.route_chain(old_spec, node, 'old') for node in sandbox.GATEWAYS}
        for node in before:
            sandbox.require(all(before[node][name] == report['after'][node][name] for name in CHAIN_FIELDS),
                            'ISSUANCE_ROUTE_CHANGED')
        report.update(status='PASS', stopped_at=time.time(), stopped_monotonic_ns=time.monotonic_ns())
    except Exception as error:
        report.update(status='UNKNOWN', failure=str(error), stopped_at=time.time())
        raise
    finally:
        report['flows'] = list(observed.values())
        sandbox.save(TEST / 'issuance-observer.result.json', report)


def correlate(report, receiver_records, operation):
    from scripts import owner_week_issuance_runtime as runtime
    sandbox.require(report['status'] == 'PASS' and set(receiver_records) == {'NL1', 'NL2'},
                    'ISSUANCE_OBSERVATION_INCOMPLETE')
    sandbox.require(report['started_at'] < report['stopped_at'], 'ISSUANCE_OBSERVATION_WINDOW')
    for node in sandbox.GATEWAYS:
        sandbox.require(all(report['before'][node][name] == report['after'][node][name] for name in CHAIN_FIELDS),
                        'ISSUANCE_ROUTE_CHANGED')
        sandbox.require(report['before'][node]['forward']['generation'] == 'new', 'ISSUANCE_NOT_NEW_SESSION')
        sandbox.require(report['predecessor'][node]['forward']['generation'] == 'old' and
            report['predecessor'][node]['owner_client'] != report['before'][node]['owner_client'] and
            report['predecessor'][node]['listener_inode'] != report['before'][node]['listener_inode'] and
            all(report['predecessor'][node][name] == report['predecessor_after'][node][name] for name in CHAIN_FIELDS),
            'ISSUANCE_PREDECESSOR_NOT_PRESERVED')
    result = {}
    boots = set()
    for role, records in receiver_records.items():
        node = role.lower()
        window = report['receiver_windows'][role]
        baseline = window.get('initial_records', {})
        sandbox.require(window['role'] == role and window['initial_record_count'] == len(baseline) and
            window['started_at'] < window['stopped_at'], 'ISSUANCE_RECEIVER_WINDOW')
        sandbox.require(all(name in records and issuance.core.digest(issuance.core.canonical(records[name])) == digest
            for name, digest in baseline.items()), 'ISSUANCE_BASELINE_CHANGED')
        records = {name: value for name, value in records.items() if name not in baseline}
        for name, intent in records.items():
            if name.endswith('.intent.json'):
                acknowledged = records.get(name.replace('.intent.json', '.ack.json'), {})
                sandbox.require(acknowledged.get('outcome') == 'PASS' and acknowledged.get('stage') == 'ACK',
                                'ISSUANCE_UNKNOWN_NO_REPLAY')
        receipts = {name: value for name, value in records.items() if name.startswith(('readback-', 'snapshot-'))}
        processes = {name: value for name, value in records.items() if name.startswith('process-') and name.endswith('.before.json')}
        sandbox.require(receipts and len(receipts) == len(processes), 'ISSUANCE_RECEIVER_RECORD_COUNT')
        effects, matched, seen_processes = set(), [], set()
        for name, receipt in receipts.items():
            sandbox.require(receipt['stage'] == 'ACK' and receipt['outcome'] == 'PASS' and receipt['returncode'] == 0,
                            'ISSUANCE_UNKNOWN_NO_REPLAY')
            sandbox.require(receipt['role'] == role, 'ISSUANCE_RECEIVER_ROLE_BINDING')
            matches = [(key, value) for key, value in processes.items() if
                value['context']['connection'] == receipt['connection'] and
                value['request_sha256'] == receipt['request_sha256']]
            sandbox.require(len(matches) == 1, 'ISSUANCE_RECEIVER_PROCESS_AMBIGUOUS')
            key, before = matches[0]
            after = records[key.replace('.before.json', '.after.json')]
            sandbox.require(key not in seen_processes and before['process'] == after['process'] and
                before['context'] == after['context'] and after['response_sha256'] == receipt['response_sha256'],
                'ISSUANCE_RECEIVER_PROCESS_BINDING')
            seen_processes.add(key)
            process = before['process']
            sandbox.require(process['uid'] == process['gid'] == ['991'] * 4 and
                process['receiver_sha256'] == issuance.core.digest(Path(runtime.__file__).read_bytes()) and
                process['executable'] == '/usr/bin/python3.14', 'ISSUANCE_RECEIVER_IDENTITY')
            sandbox.require(before['at'] <= receipt['at'] <= after['at'], 'ISSUANCE_RECEIVER_TIME_ORDER')
            sandbox.require(window['started_at'] <= before['at'] <= after['at'] <= window['stopped_at'] and
                window['boot_id'] == process['boot_id'], 'ISSUANCE_RECEIVER_OUTSIDE_WINDOW')
            if 'started_monotonic_ns' in window:
                sandbox.require(window['started_monotonic_ns'] <= before['monotonic_ns'] <=
                    after['monotonic_ns'] <= window['stopped_monotonic_ns'], 'ISSUANCE_RECEIVER_MONOTONIC_WINDOW')
            boots.add((role, process['boot_id']))
            flows = [flow for flow in report['flows'] if flow['node'] == node and flow['connection'] == receipt['connection']]
            sandbox.require(len(flows) == 1 and flows[0]['owner_client'] == report['before'][node]['owner_client'] and
                report['started_at'] <= flows[0]['first_seen'] <= flows[0]['last_seen'] <= report['stopped_at'],
                'ISSUANCE_CONNECTION_NOT_UNIQUE_NEW')
            if receipt['action'] in issuance.WRITE_ACTIONS:
                sandbox.require(receipt['operation'] == operation and receipt['action'] not in effects,
                                'ISSUANCE_DUPLICATE_OR_FOREIGN_EFFECT')
                effects.add(receipt['action'])
            matched.append(dict(action=receipt['action'], request_sha256=receipt['request_sha256'],
                response_sha256=receipt['response_sha256'], connection=receipt['connection'],
                connection_inode=flows[0]['inode'], owner_client=flows[0]['owner_client'],
                receiver_process=before['process'], operation=receipt.get('operation')))
        sandbox.require(effects == EFFECTS, 'ISSUANCE_EFFECT_CONTRACT_INCOMPLETE')
        connections = {entry['connection'] for entry in matched}
        sandbox.require({flow['connection'] for flow in report['flows'] if flow['node'] == node} == connections,
                        'ISSUANCE_UNASSIGNED_FLOW')
        result[role] = dict(status='PASS', effects=len(effects), rpc=len(matched), matched=matched)
    sandbox.require(len(boots) == 2 and len({boot for role, boot in boots}) == 2 and
                    report['identity']['boot'] not in {boot for role, boot in boots}, 'ISSUANCE_DISTRIBUTED_BOOTS')
    return result


if __name__ == '__main__':
    sandbox.require(len(sys.argv) == 2, 'ISSUANCE_OBSERVER_ARGUMENTS')
    collect(sys.argv[1])
