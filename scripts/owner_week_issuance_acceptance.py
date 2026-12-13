"""Fail-closed launcher receipt classification, not a physical evidence producer."""

import re

from scripts import owner_week_issuance_sandbox as issuance

GATES = ('INITIAL_MATERIAL_VALID', 'NATURAL_DUE', 'REAL_TIMER_TRIGGER', 'NEW_OWNER_NL1', 'NEW_OWNER_NL2',
    'SERIALIZED_SERVICE', 'FRESH_SCHEDULED_OPERATION', 'COMMITTED', 'CLEANED3/3', 'OWNERS_ABSENT',
    'CRL_ADVANCED', 'BOTH_FLOORS_ADVANCED', 'BOTH_LEAVES_RENEWED', 'TRUST_AND_SIGNATURES',
    'GATEWAY_IDENTITIES_PRESERVED', 'DIRECTORY_TIMER_RESTORED', 'DIRECTORY_CURRENT',
    'PREDECESSOR_PRESERVED', 'UNKNOWN_NO_REPLAY', 'FLUSH3/3', 'RUNTIME_AND_AUTHORITY_CLEANUP')


def report_digest(report):
    return issuance.core.digest(issuance.core.canonical({name: value for name, value in report.items()
                                                        if name != 'validator'}))


def execution_outcome(report):
    """Observed facts, not an independent acceptance verdict or replay permission."""
    snapshots = report.get('final_snapshots', {})
    transaction = snapshots.get('RU', {}).get('transaction', report.get('observed_transaction', {}))
    operation = report.get('operation')
    committed = bool(operation and transaction.get('operation_id') == operation and
                     transaction.get('state') == 'COMMITTED' and transaction.get('commit_decided') is True)
    dispatched = (report.get('renewal_dispatch_attempted') is True or report.get('renewal_dispatch_unknown') is True or
                  len(report.get('activations', [])) >= 2)
    cleaned = committed and set(snapshots) == set(issuance.ROLES) and all(
        snapshots[role].get('terminal', {}).get('operation_id') == operation and
        snapshots[role].get('terminal', {}).get('result') == 'CLEANED' for role in issuance.ROLES)
    return dict(transaction_observation='COMMITTED' if committed else 'UNKNOWN' if dispatched else 'NOT_RUN',
                transaction_cleanup='CLEANED3/3' if cleaned else 'UNCONFIRMED',
                process_evidence=report.get('process_evidence', 'UNKNOWN'), replay='FORBIDDEN')


def validate_pre_cleanup_scope(report):
    require = issuance.core.require
    require(report['selected_native_consumer'] == 'actual-issuance' and report['status'] == 'SUBSTANTIVE_PASS' and
        report['actual_scheduled_issuance'] == 'PASS' and report['process_evidence'] == 'PASS' and
        report['native_consumers'] == dict(renewal='PASS', directory='PASS'), 'ISSUANCE_PRE_CLEANUP_EXECUTION_SCOPE')
    require(all(type(report[name]) is int and report[name] == 0 for name in ('production_connections', 'production_mutations')) and
        type(report['physical_attempts']) is int and report['physical_attempts'] == 1, 'ISSUANCE_PRE_CLEANUP_SCOPE')
    require(re.fullmatch(r'scheduled-[0-9]+-[a-f0-9]{16}', report['operation']), 'ISSUANCE_SCHEDULED_OPERATION')
    require(report['runtime'] == dict(modules=14, source_sha256=issuance.native.SOURCE_SHA,
        launcher_sha256=issuance.LAUNCHER_SHA, ttl=14400), 'ISSUANCE_RUNTIME_DRIFT')
    require(set(report['guests']) == set(issuance.ROLES), 'ISSUANCE_PHYSICAL_ROLES')
    boots = []
    for role, guest in report['guests'].items():
        require(guest['role'] == role and guest['pid1'] == 'systemd' and guest['acceleration'] == 'kvm' and
            guest['boot_id'] == report['initial_snapshots'][role]['boot_id'] == report['final_snapshots'][role]['boot_id'] and
            re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', guest['boot_id']), 'ISSUANCE_PHYSICAL_GUEST')
        boots.append(guest['boot_id'])
    require(len(set(boots)) == 3, 'ISSUANCE_DISTINCT_GUESTS')


def classify(inside_code, report, cleanup):
    outcome = execution_outcome(report) if type(report) is dict else dict(transaction_observation='UNKNOWN')
    try:
        require = issuance.core.require
        require(type(inside_code) is int and inside_code == 0 and type(report) is dict and type(cleanup) is dict,
                'ISSUANCE_PROCESS_FAILED')
        require(report['selected_native_consumer'] == 'actual-issuance' and report['status'] == 'PASS' and
            report['actual_scheduled_issuance'] == 'PASS', 'ISSUANCE_NOT_EXECUTED')
        require(report['native_consumers'] == dict(renewal='PASS', directory='PASS'), 'ISSUANCE_CONSUMER_INCOMPLETE')
        require(report['production_connections'] == report['production_mutations'] == 0 and
            report['physical_attempts'] == 1 and report['process_cleanup'] is True, 'ISSUANCE_SCOPE')
        require(re.fullmatch(r'scheduled-[0-9]+-[a-f0-9]{16}', report['operation']), 'ISSUANCE_SCHEDULED_OPERATION')
        require(report['runtime'] == dict(modules=14, source_sha256=issuance.native.SOURCE_SHA,
            launcher_sha256=issuance.LAUNCHER_SHA, ttl=14400), 'ISSUANCE_RUNTIME_DRIFT')
        require(set(report['guests']) == set(issuance.ROLES), 'ISSUANCE_PHYSICAL_ROLES')
        boots = []
        for role, guest in report['guests'].items():
            require(guest['role'] == role and guest['pid1'] == 'systemd' and guest['acceleration'] == 'kvm',
                    'ISSUANCE_PHYSICAL_GUEST')
            require(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', guest['boot_id']), 'ISSUANCE_BOOT_ID')
            boots.append(guest['boot_id'])
        require(len(set(boots)) == 3, 'ISSUANCE_DISTINCT_GUESTS')
        require(set(report['flush']) == set(issuance.ROLES) and all(type(value) is dict and
            set(value) == {'result', 'acknowledged'} and value['result'] == 'PASS' and value['acknowledged'] is True
            for value in report['flush'].values()), 'ISSUANCE_FLUSH_UNCONFIRMED')
        validator = report['validator']
        require(validator['kind'] == 'independent-three-vm' and validator['complete'] is True and
            validator['report_sha256'] == report_digest(report), 'ISSUANCE_VALIDATOR_UNBOUND')
        require(set(validator['gates']) == set(GATES) and all(validator['gates'][name] == 'PASS' for name in GATES),
                'ISSUANCE_VALIDATOR_INCOMPLETE')
        require(all(cleanup.get(name) is True for name in ('container_absent', 'sockets_removed', 'authority_removed',
            'disks_removed', 'runtime_removed')) and cleanup.get('unknown_images_retained') is False,
            'ISSUANCE_CLEANUP_INCOMPLETE')
        from scripts import owner_week_issuance_validator as physical
        require(physical.validate_physical(report) == validator['gates'] and report['cleanup'] == cleanup,
                'ISSUANCE_INDEPENDENT_VALIDATION_FAILED')
        return dict(outcome, launcher_exit_code=0, overall_acceptance='PASS', reason='PASS', process_evidence='PASS')
    except Exception as error:
        code = str(error)
        return dict(outcome, launcher_exit_code=1, overall_acceptance='NOT_ACCEPTED', reason=type(error).__name__,
                    failure_code=code if re.fullmatch('[A-Z0-9_]{1,160}', code) else type(error).__name__)
