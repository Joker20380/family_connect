"""Offline native process-chain fixtures; not physical qualification evidence."""

import copy
from pathlib import Path
import shlex

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_operator_approval as approval
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_timer_acceptance import restored, scheduled
from test_owner_week_consumer_acceptance import consumers
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package
from test_owner_week_process_evidence import enriched


@pytest.fixture
def native_issuance(scheduled, monkeypatch):
    reader, command, intent, envelope = scheduled
    observed = envelope['observation']
    report = enriched(monkeypatch)
    report['sandbox_operation'] = reader.plan['operation']
    from test_owner_week_lifecycle import issuance_document
    packed = issuance_document(*report['runtime_processes'][:2],
        report['initial_snapshots']['RU']['boot_id'], reader.plan['operation'])
    report['process_lifecycle'] = packed
    report['timer_observation']['process_lifecycle'] = packed
    boot = report['initial_snapshots']['RU']['boot_id']
    restore = reader.dependencies['RESTORE_OWN_TIMERS']
    restore['stage_intent']['material_baseline'] = dict(operation_id='scheduled-offline-before')
    report['timer_observation']['baseline_transaction'] = dict(operation_id='scheduled-offline-before',
        state='COMMITTED', commit_decided=True)
    observed['timers']['record_contents']['timers-restore-intent'].update(monotonic_ns=6_000_000_000, boot_id=boot)
    observed['timers']['boot_id'] = observed['scheduled']['boot_id'] = boot
    renewal = adapter.UNITS['renewal']
    observed['scheduled']['units'][renewal]['InvocationID'] = report['runtime_processes'][0]['invocation_id']
    observed['material'] = dict(operation_id=report['operation'])
    value = reader.candidate.value
    value['consumer_transition']['units'][renewal]['before']['ExecStart'] = shlex.join(report['runtime_processes'][0]['argv'])
    reader.candidate = contract.FrozenDocument.freeze(value)
    generation = reader.candidate.value['generation']
    wrapper = generation['carriers']['files'][generation['carriers']['roots']['root'] + '/ssh']
    sockets = {node: dict(source=source, target='/run/fc-mesh-owner-control-20261202/' + node + '.sock',
        actual=dict(st_dev=1, st_ino=index + 10, st_uid=0, st_gid=0),
        host=dict(st_dev=1, st_ino=index + 10, st_uid=0, st_gid=0))
        for index, (node, source) in enumerate(generation['paths']['sockets'].items())}
    for row in report['runtime_processes']:
        row['native_consumer'] = dict(operation=reader.plan['operation'], candidate_sha256=reader.candidate.sha256,
            native_plan_sha256=reader.plan['_sha256'], mount_namespace='mnt:[12345]', wrapper=copy.deepcopy(wrapper),
            sockets=copy.deepcopy(sockets))
    reader.dependencies['STAGE_NEW_ROUTE'] = dict(terminal=dict(resources={node: dict(category='sockets',
        path=entry['source'], inode=entry['host']['st_ino'], uid=0, gid=0) for node, entry in sockets.items()}))
    executor = object.__new__(backend.StageExecutor)
    executor.authorization = object.__new__(approval.DisposableApprovalRequest)
    executor.admission = contract.FrozenDocument.freeze(dict(scope='OFFLINE_TEST'))
    reader.initial_context = dict(executor=executor)
    record = dict(schema='fc-native-scheduled-process-evidence-v1', scope=approval.DISPOSABLE_SCOPE,
        operation=reader.plan['operation'], candidate_sha256=reader.candidate.sha256,
        native_plan_sha256=reader.plan['_sha256'], admission_sha256=executor.admission.sha256,
        restore_intent_sha256=contract.sha(restore['stage_intent']), report=report,
        sources={Path(module.__file__).name: core.digest(Path(module.__file__).read_bytes())
                 for module in (acceptance.processes, acceptance.lifecycle_reader)})
    binding = dict(path=reader.plan['paths']['audit'] + '/consumers/native-issuance-evidence.json',
        sha256=contract.sha(record), uid=0, gid=0, mode=0o600)
    observed['issuance'] = dict(record=record, before=binding, after=copy.deepcopy(binding))
    return reader, observed, restore


@pytest.mark.parametrize('change', [None, 'scope', 'old_socket', 'wrapper', 'trigger', 'baseline', 'operation', 'binding'])
def test_offline_native_process_proof_needs_raw_correlated_resources(native_issuance, change):
    reader, observed, restore = native_issuance
    record = observed['issuance']['record']
    if change == 'scope':
        record['scope'] = 'PRODUCTION_NATIVE_GENERATION'
    elif change == 'old_socket':
        record['report']['runtime_processes'][0]['native_consumer']['sockets']['nl1']['host']['st_ino'] += 1
    elif change == 'wrapper':
        record['report']['runtime_processes'][0]['native_consumer']['wrapper']['sha256'] = '0' * 64
    elif change == 'trigger':
        renewal = adapter.UNITS['renewal']
        record['report']['timer_observation']['samples'][-1]['units'][renewal.replace('.service', '.timer')]['LastTriggerUSecMonotonic'] = '1'
    elif change == 'baseline':
        record['report']['timer_observation']['baseline_transaction']['operation_id'] = 'foreign'
    elif change == 'operation':
        record['report']['operation'] = 'scheduled-foreign'
    elif change == 'binding':
        observed['issuance']['after']['uid'] = 1
    for side in ('before', 'after'):
        observed['issuance'][side]['sha256'] = contract.sha(record)
    if change is not None:
        with pytest.raises((core.Rejected, ValueError)):
            reader.scheduled_processes(observed, restore, observed['observed_at'])
    else:
        result = reader.scheduled_processes(observed, restore, observed['observed_at'])
        assert result['operation'] == record['report']['operation']
        assert result['scope'] == approval.DISPOSABLE_SCOPE


@pytest.mark.parametrize('change', [None, 'unchanged', 'regressed', 'old_leaf', 'no_issuance'])
def test_offline_generation_health_uses_current_renewal_not_creation_crl(change):
    material = dict(operation_id='scheduled-original', nodes={node: dict(material=dict(leaf_sha256='1' * 64,
        crl_sha256='2' * 64, leaf_expires_at=100, crl_expires_at=100, minimum_crl=10, minimum_revision=1,
        crl_sequence=10), directory=dict(sha256='3' * 64)) for node in ('NL1', 'NL2')})
    accepted = dict(issuance_proven=True, material_advancement={'NL1': {}, 'NL2': {}}, material=material, crl_sequence=10)
    current = copy.deepcopy(accepted)
    current['issuance_proven'] = False
    current['material']['operation_id'] = 'scheduled-intermediate'
    current['crl_sequence'] = 11
    for node in ('NL1', 'NL2'):
        current['material']['nodes'][node]['material'].update(leaf_sha256='4' * 64, crl_sha256='5' * 64,
            leaf_expires_at=200, crl_expires_at=200, minimum_crl=11, crl_sequence=11)
        current['material']['nodes'][node]['directory']['sha256'] = '6' * 64
    if change == 'unchanged':
        current = copy.deepcopy(accepted)
    elif change == 'regressed':
        current['crl_sequence'] = 9
    elif change == 'old_leaf':
        current['material']['nodes']['NL2']['material']['leaf_sha256'] = '1' * 64
    elif change == 'no_issuance':
        accepted['issuance_proven'] = False
    if change in ('regressed', 'old_leaf', 'no_issuance'):
        with pytest.raises(core.Rejected):
            backend.StageExecutor.verify_generation_health(accepted, current)
    else:
        backend.StageExecutor.verify_generation_health(accepted, current)
        assert accepted['crl_sequence'] == 10
