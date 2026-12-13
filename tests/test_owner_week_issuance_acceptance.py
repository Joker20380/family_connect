import uuid

import pytest

from scripts import owner_week_issuance_acceptance as acceptance
from scripts import owner_week_service_sandbox as sandbox


def evidence():
    report = dict(selected_native_consumer='actual-issuance', status='PASS', actual_scheduled_issuance='PASS',
        native_consumers=dict(renewal='PASS', directory='PASS'), production_connections=0, production_mutations=0,
        physical_attempts=1, process_cleanup=True, operation='scheduled-1797160000-' + '2' * 16,
        runtime=dict(modules=14, source_sha256=acceptance.issuance.native.SOURCE_SHA,
            launcher_sha256=acceptance.issuance.LAUNCHER_SHA, ttl=14400),
        guests={role: dict(role=role, pid1='systemd', acceleration='kvm', boot_id=str(uuid.uuid4()))
            for role in acceptance.issuance.ROLES},
        flush={role: dict(result='PASS', acknowledged=True) for role in acceptance.issuance.ROLES})
    report['validator'] = dict(kind='independent-three-vm', complete=True,
        report_sha256=acceptance.report_digest(report), gates=dict.fromkeys(acceptance.GATES, 'PASS'))
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=True, disks_removed=True,
                   runtime_removed=True, unknown_images_retained=False)
    return report, cleanup


def test_positive_synthetic_receipt_is_not_a_physical_test(monkeypatch):
    from scripts import owner_week_issuance_validator as validator
    report, cleanup = evidence()
    report['cleanup'] = cleanup
    report['validator']['report_sha256'] = acceptance.report_digest(report)
    monkeypatch.setattr(validator, 'validate_physical', lambda value: value['validator']['gates'])
    assert sandbox.host_exit_code(0, report, cleanup, actual_issuance=True) == 0
    assert sandbox.final_classification(0, report, cleanup, actual_issuance=True)['overall_acceptance'] == 'PASS'


def test_self_declared_pass_without_independent_raw_evidence_is_rejected():
    report, cleanup = evidence()
    assert sandbox.host_exit_code(0, report, cleanup, actual_issuance=True) == 1


@pytest.mark.parametrize('gate', acceptance.GATES)
@pytest.mark.parametrize('status', ['NOT_RUN', 'UNKNOWN', 'NOT_ACCEPTED', None])
def test_every_missing_or_unaccepted_gate_refuses_success(gate, status):
    report, cleanup = evidence()
    if status is None:
        del report['validator']['gates'][gate]
    else:
        report['validator']['gates'][gate] = status
    assert sandbox.host_exit_code(0, report, cleanup) == 1


@pytest.mark.parametrize('defect', ['consumer', 'directory', 'validator', 'incomplete', 'digest', 'missing-role',
    'same-boot', 'pid1', 'tcg', 'modules', 'launcher', 'ttl', 'operation', 'flush', 'cleanup', 'unknown', 'not-run', 'exit'])
def test_synthetic_physical_report_substitutions(defect):
    report, cleanup = evidence()
    code = 0
    if defect == 'consumer':
        report['selected_native_consumer'] = 'root'
    elif defect == 'directory':
        report['native_consumers']['directory'] = 'NOT_RUN'
    elif defect == 'validator':
        del report['validator']
    elif defect == 'incomplete':
        report['validator']['complete'] = False
    elif defect == 'digest':
        report['validator']['report_sha256'] = '0' * 64
    elif defect == 'missing-role':
        del report['guests']['NL2']
    elif defect == 'same-boot':
        report['guests']['NL2']['boot_id'] = report['guests']['NL1']['boot_id']
    elif defect in ('pid1', 'tcg'):
        report['guests']['RU']['pid1' if defect == 'pid1' else 'acceleration'] = 'other'
    elif defect in ('modules', 'ttl'):
        report['runtime'][defect] += 1
    elif defect == 'launcher':
        report['runtime']['launcher_sha256'] = 'a' * 64
    elif defect == 'operation':
        report['operation'] = 'manual-operation'
    elif defect == 'flush':
        report['flush']['NL1']['acknowledged'] = False
    elif defect == 'cleanup':
        cleanup['authority_removed'] = False
    elif defect == 'unknown':
        cleanup['unknown_images_retained'] = True
    elif defect == 'not-run':
        report['actual_scheduled_issuance'] = 'NOT_RUN'
    elif defect == 'exit':
        code = 1
    if defect != 'digest' and 'validator' in report:
        report['validator']['report_sha256'] = acceptance.report_digest(report)
    assert sandbox.host_exit_code(code, report, cleanup, actual_issuance=True) == 1


def test_absent_report_does_not_inherit_transport_not_run_exception():
    assert sandbox.host_exit_code(0, None, {}, actual_issuance=True) == 1
