"""Offline report-format contracts; synthetic records are never physical evidence."""

import copy
import json

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_issuance_launch as launch
from scripts import owner_week_operator_approval as approval
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from test_owner_week_production_contract import scenario, admission, journal_for


@pytest.fixture
def offline_report(tmp_path, scenario, monkeypatch):
    now = scenario['now'] + 100
    monkeypatch.setattr(launch.time, 'time', lambda: now)
    capsule = {'scripts/owner_week_issuance_execution.py': launch.sha(launch.execution.__file__)}
    monkeypatch.setattr(launch.runtime, 'verify_capsule', lambda *args: None)
    config = dict(operation=scenario['plan'].value['operation'], source_capsule=capsule,
        interruptions=[dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK'),
            dict(stage='PREPARE_NEW_GENERATION', index=1, boundary='COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL'),
            dict(stage='STAGE_NEW_ROUTE', index=0, boundary='COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL'),
            dict(stage='SWITCH_CONSUMERS', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK')])
    switch = dict(collected_monotonic_ns=20, completed_monotonic_ns=40, expires_monotonic_ns=120000000000,
        collect_to_switch_ns=20)
    commands = {}
    for stage in adapter.STAGES[:-1]:
        intent = dict(index=0, command=dict(stage=stage))
        result = dict(outcome='UNKNOWN', index=0)
        evidence = dict(scope='OFFLINE_ONLY')
        resolution = dict(index=0, command=dict(stage=stage), result_sha256=contract.sha(result),
            intent_sha256=contract.sha(intent), previous_resolution_sha256=None, resolution_sequence=0,
            evidence=evidence, evidence_sha256=contract.sha(evidence), evaluation=dict(outcome='APPLIED'))
        commands[stage] = dict(unknown=[], intents=[intent], results=[result], resolutions=[resolution], effective=['APPLIED'])
    receipt = dict(scope=approval.DISPOSABLE_SCOPE, operation=config['operation'], source_manifest=backend.source_manifest())
    receipt_sha = contract.sha(receipt)
    context = dict(candidate=scenario['plan'].value, admission=admission(scenario).value,
        inventory=dict(collector=dict(local_clock=dict(boot_id='offline-boot', started_monotonic_ns=10))),
        authorization=dict(configuration=config))
    reader = dict(scope=approval.DISPOSABLE_SCOPE, operation=config['operation'], read_only=True,
        production_authorization=False, proof=dict(accepted_generation=True, receipt_sha256=receipt_sha,
            current_material=dict(material=dict(operation_id='scheduled-offline-first'))),
        observation=dict(receipt=receipt), context=context, switch=switch,
        reader=dict(boot_id='offline-boot', source_sha256=capsule['scripts/owner_week_issuance_execution.py']),
        stage_ledger=dict(unknown=[], intents=[dict(scope='OFFLINE_ONLY') for stage in adapter.STAGES],
            effective_terminals=journal_for(scenario, scenario['now'] + 10)), command_ledgers=commands)
    report = dict(status='NATIVE_EXECUTION_COMPLETE_UNVALIDATED', native_scope=approval.DISPOSABLE_SCOPE,
        sandbox_operation='offline-fixture', physical_attempts=1, production_connections=0, production_mutations=0,
        process_cleanup=True, flush={role: dict(result='PASS', acknowledged=True) for role in launch.issuance.ROLES},
        shutdown={role: 'GRACEFUL_POWEROFF' for role in launch.issuance.ROLES}, packet_evidence=dict(scope='OFFLINE_ONLY'),
        native_configuration=config)
    for label, field in (('accepted', 'native_generation_readback'), ('relogin', 'native_relogin_readback'),
                         ('next-week', 'native_next_week_readback')):
        current = copy.deepcopy(reader)
        if label == 'next-week':
            current['proof']['current_material']['material']['operation_id'] = 'scheduled-offline-next'
            current['next_week'] = dict(effects_executed=False, production_authorization=False,
                creation_health_operation='scheduled-offline-first', fresh_health_operation='scheduled-offline-next',
                inventory=dict(collector=dict(health=dict(operation_id='scheduled-offline-next'))), predecessor_receipt_sha256=receipt_sha)
        exports = {}
        for kind, document in (('reader', current), ('receipt', receipt)):
            path = tmp_path / 'native-evidence' / label / (kind + '.json')
            path.parent.mkdir(parents=True, exist_ok=True)
            launch.sandbox.save(path, document)
            exports[kind] = dict(path=str(path.relative_to(tmp_path)), sha256=launch.sha(path), bytes=path.stat().st_size)
        report[field] = dict(scope=approval.DISPOSABLE_SCOPE, operation=config['operation'], accepted_generation=True,
            receipt_sha256=receipt_sha, exports=exports, artifacts=copy.deepcopy(exports))
    attempts = []
    for index in range(5):
        attempts.append(dict(identity=dict(pid=index + 100), running=False,
            result=None if index < 4 else dict(status='NATIVE_CHAIN_ACCEPTED'),
            interruptions=[dict(record=dict(point=point), process_exited=True) for point in config['interruptions'][:index + 1]]))
    report['native_executor_attempts'] = attempts
    report['native_concurrent_probe'] = dict(before={'intent.json': '1' * 64}, after={'intent.json': '1' * 64},
        contender=dict(result='CONTENDER_REFUSED_EXECUTION_LOCK'), production_effects=False)
    before, after = {}, {}
    for label in ('old', 'new'):
        original = dict(operation=label, expires_at=now + 10000, ports={}, plan_sha256='1' * 64, boot_id='offline-boot',
            command_sha256='2' * 64, pid=10, starttime=20, matching_processes=[10], unit=dict(InvocationID='first'))
        before[label] = original
        after[label] = dict(original, pid=11, starttime=21, matching_processes=[11], unit=dict(InvocationID='second'))
    closed = dict(status='PAM_LOGOUT_AND_BOTH_OWNERS_EXITED', listeners_absent=True,
        pidfd_exited=dict(old=True, new=True), pam=dict(linger=False))
    report['native_login_lifecycle'] = dict(before=dict(owners=before), after=dict(owners=after), closed=closed)
    report['native_final_logout'] = copy.deepcopy(closed)
    material = dict(nodes={role: dict(gateway=role, anchor_sha256='1' * 64, normal_ttl=14400, crl_sequence=10,
        minimum_crl=10, minimum_revision=4, crl_sha256='old', leaf_sha256='old', leaf_expires_at=100,
        crl_expires_at=100) for role in ('NL1', 'NL2')})
    advanced = copy.deepcopy(material)
    for node in advanced['nodes'].values():
        node.update(crl_sequence=11, minimum_crl=11, minimum_revision=5, crl_sha256='new', leaf_sha256='new',
            leaf_expires_at=200, crl_expires_at=200)
    report['native_accepted_material'] = dict(material=material)
    report['native_post_renewal_material'] = dict(material=advanced)
    (tmp_path / 'source').mkdir()
    launch.sandbox.save(tmp_path / 'source/issuance-sources.json', capsule)
    launch.sandbox.save(tmp_path / 'launch.intent.json', dict(operation='offline-fixture', source_capsule=capsule,
        source_sha='OFFLINE_ONLY', runner='OFFLINE_ONLY'))
    return tmp_path, report


def write_offline_report(root, report):
    launch.sandbox.save(root / 'result.json', report)
    target = root / 'native-host-input.json'
    launch.sandbox.save(target, dict(producer_sha256=launch.sha(root / 'result.json'), inside_exit_code=0,
        shutdown=dict(container_absent=True, runner_exited=True, errors=[]), preservation=dict(unchanged=True, pins=42)))
    return target


def test_offline_native_report_format_reaches_all_final_gates(offline_report):
    root, report = offline_report
    verdict = launch.validate_native_file(write_offline_report(root, report))
    assert verdict['source_commit'] == verdict['runner_image'] == 'OFFLINE_ONLY'
    assert verdict['collect_to_switch_ns'] == 30
    assert verdict['production'] == 'NOT_APPLIED' and verdict['production_authorization'] is False


def test_offline_report_cannot_be_promoted_to_production_qualification(offline_report):
    root, report = offline_report
    verdict = launch.validate_native_file(write_offline_report(root, report))
    launch.sandbox.save(root / 'acceptance.json', verdict)
    (root / 'source/issuance-sources.json').chmod(0o644)
    reference = dict(root=str(root), files={name: launch.sha(root / name) for name in
        ('native-host-input.json', 'result.json', 'acceptance.json', 'launch.intent.json', 'source/issuance-sources.json')})
    with pytest.raises(Exception, match='QUALIFICATION_NOT_PHYSICAL'):
        launch.read_native_qualification(reference)
    reference['files']['result.json'] = '0' * 64
    with pytest.raises(Exception, match='FILE_HASH'):
        launch.read_native_qualification(reference)


def test_offline_qualification_reader_requires_full_current_capsule(offline_report, monkeypatch):
    root, report = offline_report
    verdict = launch.validate_native_file(write_offline_report(root, report))
    verdict.update(source_commit='1' * 40, runner_image='sha256:' + '2' * 64)
    launch.sandbox.save(root / 'acceptance.json', verdict)
    (root / 'source/issuance-sources.json').chmod(0o644)
    reference = dict(root=str(root), files={name: launch.sha(root / name) for name in
        ('native-host-input.json', 'result.json', 'acceptance.json', 'launch.intent.json', 'source/issuance-sources.json')})
    monkeypatch.setattr(launch, 'validate_native_file', lambda path: verdict)
    with pytest.raises(Exception, match='QUALIFICATION_EXECUTABLE_SOURCE_CHANGED'):
        launch.read_native_qualification(reference)


def test_offline_reader_composition_preserves_non_authorizing_scope(offline_report, monkeypatch):
    root, report = offline_report
    verdict = launch.validate_native_file(write_offline_report(root, report))
    source = launch.Path(launch.__file__).resolve().parents[1]
    capsule = {name: launch.sha(source / name) for name in (*launch.sandbox.FILES, *launch.runtime.SOURCE_FILES)}
    verdict.update(source_commit='1' * 40, runner_image='sha256:' + '2' * 64, source_capsule=capsule)
    launch.sandbox.save(root / 'acceptance.json', verdict)
    (root / 'source/issuance-sources.json').chmod(0o644)
    reference = dict(root=str(root), files={name: launch.sha(root / name) for name in
        ('native-host-input.json', 'result.json', 'acceptance.json', 'launch.intent.json', 'source/issuance-sources.json')})
    monkeypatch.setattr(launch, 'validate_native_file', lambda path: verdict)
    result = launch.read_native_qualification(reference)
    assert result['scope'] == approval.DISPOSABLE_SCOPE and result['production_authorization'] is False
    assert result['reference_sha256'] == contract.sha(reference)


@pytest.mark.parametrize('defect', ['vm_logout', 'pid_alive', 'duplicate', 'expiry_changed', 'concurrent_write',
    'missing_restart', 'no_material_change', 'forced_shutdown', 'unconfirmed_flush', 'source_changed'])
def test_offline_native_report_rejects_missing_physical_obligation(offline_report, defect):
    root, report = offline_report
    if defect == 'vm_logout':
        report['native_final_logout']['status'] = 'VM_POWEROFF'
    elif defect == 'pid_alive':
        report['native_final_logout']['pidfd_exited']['old'] = False
    elif defect == 'duplicate':
        report['native_login_lifecycle']['after']['owners']['new']['matching_processes'].append(99)
    elif defect == 'expiry_changed':
        report['native_login_lifecycle']['after']['owners']['new']['expires_at'] += 1
    elif defect == 'concurrent_write':
        report['native_concurrent_probe']['after']['intent.json'] = '2' * 64
    elif defect == 'missing_restart':
        report['native_executor_attempts'].pop()
    elif defect == 'no_material_change':
        report['native_post_renewal_material'] = report['native_accepted_material']
    elif defect == 'forced_shutdown':
        report['shutdown']['RU'] = 'BOUNDED_FORCED_STOP'
    elif defect == 'unconfirmed_flush':
        report['flush']['RU']['acknowledged'] = False
    elif defect == 'source_changed':
        report['native_configuration']['source_capsule'] = {}
    with pytest.raises(Exception):
        launch.validate_native_file(write_offline_report(root, report))


def test_offline_native_report_detects_rewritten_primary(offline_report):
    root, report = offline_report
    artifact = root / report['native_generation_readback']['exports']['reader']['path']
    document = json.loads(artifact.read_bytes())
    document['command_ledgers']['SWITCH_CONSUMERS']['results'][0]['outcome'] = 'OBSERVED'
    artifact.write_bytes(launch.issuance.core.canonical(document))
    with pytest.raises(Exception, match='NATIVE_PHYSICAL_EXPORT_HASH'):
        launch.validate_native_file(write_offline_report(root, report))
