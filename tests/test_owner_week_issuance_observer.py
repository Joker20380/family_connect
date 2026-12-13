import copy
from pathlib import Path

import pytest

from scripts import owner_week_issuance_observer as observer
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance


def evidence():
    report = dict(status='PASS', started_at=10, stopped_at=20, identity=dict(boot='RU-boot'), before={}, after={},
                  predecessor={}, predecessor_after={}, flows=[], receiver_windows={})
    records = {}
    operation = 'scheduled-1797160000-' + '2' * 16
    for role in ('NL1', 'NL2'):
        node = role.lower()
        chain = {name: name for name in observer.CHAIN_FIELDS}
        chain.update(owner_client=dict(pid=20, starttime='30'), forward=dict(generation='new'))
        report['before'][node] = chain
        report['after'][node] = copy.deepcopy(chain)
        old = copy.deepcopy(chain)
        old.update(owner_client=dict(pid=10, starttime='20'), listener_inode='old', forward=dict(generation='old'))
        report['predecessor'][node] = old
        report['predecessor_after'][node] = copy.deepcopy(old)
        records[role] = {}
        report['receiver_windows'][role] = dict(role=role, initial_record_count=0, started_at=100,
                                               stopped_at=104, boot_id=role + '-boot')
        actions = sorted(observer.EFFECTS) + ['public-gateway', 'public-gateway', 'READ_ONLY_SECURITY_SNAPSHOT']
        for index, action in enumerate(actions):
            connection = '10.87.1.1 ' + str(4000 + index) + ' ' + observer.sandbox.GATEWAYS[node] + ' 22'
            receipt = dict(stage='ACK', outcome='PASS', returncode=0, role=role, action=action, operation=operation,
                at=102, request_sha256='a' * 64, response_sha256='b' * 64, connection=connection, generation='old')
            process = dict(pid=100 + index, starttime='11', uid=['991'] * 4, gid=['991'] * 4, boot_id=role + '-boot',
                receiver_sha256=issuance.core.digest(Path(runtime.__file__).read_bytes()), executable='/usr/bin/python3.14')
            before = dict(at=101, process=process, context=dict(connection=connection), request_sha256='a' * 64)
            after = dict(at=103, process=process, context=dict(connection=connection), response_sha256='b' * 64)
            records[role]['readback-' + str(index)] = receipt
            records[role]['process-' + str(index) + '.before.json'] = before
            records[role]['process-' + str(index) + '.after.json'] = after
            report['flows'].append(dict(node=node, connection=connection, inode=str(200 + index),
                first_seen=11, last_seen=12, owner_client=chain['owner_client']))
    return report, records, operation


def test_actual_chain_not_static_receiver_generation_and_read_only_repeats():
    report, records, operation = evidence()
    result = observer.correlate(report, records, operation)
    assert all(value['effects'] == 7 and value['rpc'] == 10 for value in result.values())


@pytest.mark.parametrize('defect', ['old', 'direct', 'duplicate-flow', 'reused-process', 'missing-process',
    'missing-effect', 'foreign-operation', 'changed-response', 'unknown', 'predecessor', 'same-boot', 'uid',
    'source', 'receiver-role', 'foreign-flow', 'time-order', 'preexisting-records', 'outside-window'])
def test_independent_route_evidence_mutations_are_rejected(defect):
    report, records, operation = evidence()
    receipt = records['NL1']['readback-0']
    before = records['NL1']['process-0.before.json']
    if defect == 'old':
        report['before']['nl1']['forward']['generation'] = 'old'
    elif defect == 'direct':
        report['flows'][0]['owner_client'] = dict(pid=999, starttime='30')
    elif defect == 'duplicate-flow':
        report['flows'].append(copy.deepcopy(report['flows'][0]))
    elif defect == 'reused-process':
        records['NL1']['process-0.after.json']['process'] = dict(before['process'], starttime='other')
    elif defect == 'missing-process':
        del records['NL1']['process-0.before.json']
    elif defect == 'missing-effect':
        receipt['action'] = 'inspect'
    elif defect == 'foreign-operation':
        receipt['operation'] = operation + '-other'
    elif defect == 'changed-response':
        receipt['response_sha256'] = 'c' * 64
    elif defect == 'unknown':
        receipt['stage'] = 'UNKNOWN'
    elif defect == 'predecessor':
        report['predecessor_after']['nl1']['listener_inode'] = 'changed'
    elif defect == 'same-boot':
        for name, value in records['NL2'].items():
            if name.startswith('process-'):
                value['process']['boot_id'] = 'NL1-boot'
    elif defect == 'uid':
        before['process']['uid'] = ['0'] * 4
    elif defect == 'source':
        before['process']['receiver_sha256'] = 'c' * 64
    elif defect == 'receiver-role':
        receipt['role'] = 'NL2'
    elif defect == 'foreign-flow':
        report['flows'].append(dict(report['flows'][0], connection='1.1.1.1 22 2.2.2.2 22'))
    elif defect == 'time-order':
        before['at'] = 999
    elif defect == 'preexisting-records':
        report['receiver_windows']['NL1']['initial_record_count'] = 1
    elif defect == 'outside-window':
        report['receiver_windows']['NL1']['started_at'] = 102
    with pytest.raises(Exception):
        observer.correlate(report, records, operation)
