"""Historical offline initial-stage regression; no synthetic physical terminals."""

from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import time

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_native_plan as native
from scripts import owner_week_preflight as preflight
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


def test_offline_native_acceptance_cannot_be_a_json_producer_verdict(initial):
    reader, command, intent, evidence = initial
    command = replace(command, stage='ACCEPT_NEW_GENERATION', name='accept-native-generation', modifying=True)
    intent = dict(intent, command=asdict(command))
    observed = dict(evidence['observation'], receipt=dict(result='PASS', accepted_generation=True))
    reader.initial_context['executor'] = dict(result='PASS')
    with pytest.raises(core.Rejected, match='NATIVE_GENERATION_EXECUTOR_REQUIRED'):
        reader.verify(command, intent, reader.envelope(command, intent, observed), observed['observed_at'])


def test_offline_standalone_reader_reconstructs_context_but_not_effect_permission(live, native_package, emergency, tmp_path):
    reader, _, intent, _ = live
    previous = reader.initial_context['previous']
    native = primitives.PinnedPrimitives(emergency['tools'], emergency['root'], native_package['directory'],
        emergency['manifest']['login_source']['path'],
        scoped=dict(candidate=reader.candidate, previous=previous, sources=native_package['sources']),
        live_inventory=reader.initial_context['live_inventory'])
    request = backend.operator_approval.ProductionApprovalRequest(tmp_path / 'not-signed', tmp_path / 'no-signature',
        reader.candidate, previous, {stage: [asdict(command) for command in commands]
            for stage, commands in native.commands(reader.candidate).items()}, tmp_path)
    native.authorization = request
    root = tmp_path / 'standalone-reader-ledger'
    root.mkdir(mode=0o700)
    executor = backend.StageExecutor(native, reader.candidate, previous, reader.inventory,
        reader.initial_context['admission'], root, authorization=request)
    executor.reserve(intent['recorded_at'])
    restarted = backend.StageExecutor.from_native_context(root, reader.candidate.value['operation'])
    assert restarted.native_context() == executor.native_context()
    assert restarted.native.live_inventory._started_monotonic_ns == native.live_inventory._started_monotonic_ns
    with pytest.raises((core.Rejected, FileNotFoundError)):
        restarted.authorize()


@pytest.fixture
def initial(native_package, emergency):
    composition = native.composition(**native_package)
    previous = native_package['previous']
    now = composition['plan']['created_at'] + 1
    context = dict(previous=previous, root=emergency['root'], tools=emergency['tools'], live_inventory=None,
        admission=None)
    reader = acceptance.NativeCommandAcceptance(native_package['candidate'], composition['plan'],
        composition['route'].GRANT_CLEANUP, initial_context=context)
    command = primitives.Command('VALIDATE_PREDECESSOR', 'validate', 'OWNER+RU+NL1+NL2', 'native', (), (), False,
        core.digest(Path(acceptance.__file__).read_bytes()), composition['plan']['_sha256'])
    intent = dict(command=asdict(command), admission_sha256='1' * 64, stage_intent_sha256='2' * 64, recorded_at=now)
    observed = dict(operation=composition['plan']['operation'], plan_sha256=composition['plan']['_sha256'],
        read_only=True, observed_at=now, monotonic_ns=1_000_000_000, boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        predecessor=previous.descriptor.value, predecessor_manifest=emergency['manifest'])
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_initial_reads_retained_native_predecessor_chain(initial):
    reader, command, intent, evidence = initial
    result = reader.verify(command, intent, evidence, intent['recorded_at'])
    assert result['resources'] == {}
    assert result['source'] == 'SCOPED_FINITE_EMERGENCY'
    assert result['accepted_evidence_sha256'] == reader.initial_context['previous'].evidence_sha256


@pytest.mark.parametrize('change', ['manifest', 'predecessor', 'absent_manifest', 'origin', 'modifying'])
def test_offline_initial_cannot_substitute_predecessor_verdict(initial, change):
    reader, command, intent, evidence = initial
    if change == 'manifest':
        evidence['observation']['predecessor_manifest']['execution_authorization'] = 'PASS'
    elif change == 'predecessor':
        evidence['observation']['predecessor']['operation'] = 'foreign'
    elif change == 'absent_manifest':
        evidence['observation'].pop('predecessor_manifest')
    elif change == 'origin':
        reader.initial_context['previous'] = replace(reader.initial_context['previous'], origin='OFFLINE_ACCEPTED_GENERATION')
    else:
        command = replace(command, modifying=True)
        intent['command'] = asdict(command)
        evidence = reader.envelope(command, intent, evidence['observation'])
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'])


@pytest.fixture
def live(initial):
    location = os.environ.get('FC_SCOPED_HISTORICAL_INVENTORY')
    if not location:
        pytest.skip('Retained historical authenticated inventory required')
    reader, command, intent, evidence = initial
    collector = json.loads(Path(location).read_bytes())['collector']
    collector['candidate_sha256'] = contract.sha(reader.candidate.value['generation'])
    collector['predecessor_sha256'] = reader.initial_context['previous'].descriptor.sha256
    now = collector['finished_at']
    previous = reader.initial_context['previous']
    started = time.monotonic_ns()
    collector['local_clock'] = dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                                   started_monotonic_ns=started)
    inventory = contract.bind_collector_inventory(collector, reader.candidate, previous)
    token = preflight.LiveInventory(collector, contract.SOURCE_HASHES['owner_week_preflight.py'],
        started, preflight._LIVE_COLLECTION_TOKEN)
    admission = contract.issue_offline_admission(reader.candidate, inventory, previous, token, now,
        reader.initial_context['tools'], reader.initial_context['root'])
    reader.initial_context.update(live_inventory=token, admission=admission)
    reader.inventory = inventory
    command = replace(command, stage='LIVE_PREFLIGHT', name='preflight')
    intent.update(command=asdict(command), admission_sha256=admission.sha256, recorded_at=now)
    observed = dict(evidence['observation'], observed_at=now, inventory=inventory)
    return reader, command, intent, reader.envelope(command, intent, observed)


@pytest.mark.parametrize('change', [None, 'clock', 'source', 'reservation', 'missing'])
def test_offline_restart_restores_exact_inventory_not_a_new_deadline(
        live, native_package, emergency, tmp_path, monkeypatch, change):
    reader, _, intent, _ = live
    previous = reader.initial_context['previous']
    root = tmp_path / 'restart-ledger'
    root.mkdir(mode=0o700)
    login = emergency['manifest']['login_source']['path']
    scoped = dict(candidate=reader.candidate, previous=previous, sources=native_package['sources'])
    original = primitives.PinnedPrimitives(emergency['tools'], emergency['root'], native_package['directory'],
        login, scoped=scoped, live_inventory=reader.initial_context['live_inventory'])
    admission = reader.initial_context['admission']
    executor = backend.StageExecutor(original, reader.candidate, previous, reader.inventory, admission, root)
    executor.reserve(intent['recorded_at'])
    context_file = root / ('native-context--' + reader.candidate.value['operation'] + '.json')
    retained = context_file.read_bytes()
    if change in ('clock', 'source'):
        context = json.loads(retained)
        if change == 'clock':
            context['inventory']['collector']['local_clock']['started_monotonic_ns'] += 1
        else:
            context['sources']['owner_week_preflight.py'] = '0' * 64
        context_file.write_bytes(core.canonical(context))
    elif change == 'reservation':
        (root / (reader.candidate.value['operation'] + '.reservation.json')).unlink()
    elif change == 'missing':
        context_file.unlink()
    restarted = primitives.PinnedPrimitives(emergency['tools'], emergency['root'], native_package['directory'],
        login, scoped=scoped)
    if change in ('clock', 'source', 'reservation'):
        with pytest.raises(core.Rejected, match='NATIVE_CONTEXT_'):
            backend.StageExecutor(restarted, reader.candidate, previous, reader.inventory, admission, root)
        assert restarted.live_inventory is None
    else:
        controller = backend.StageExecutor(restarted, reader.candidate, previous, reader.inventory, admission, root)
        if change == 'missing':
            assert restarted.live_inventory is None
            with pytest.raises(FileNotFoundError):
                controller.restore_live_inventory()
        else:
            assert restarted.live_inventory.value == original.live_inventory.value
            assert restarted.live_inventory._started_monotonic_ns == original.live_inventory._started_monotonic_ns
            assert controller.admission.raw == admission.raw
            assert context_file.read_bytes() == retained
            assert controller.store.inspect_operation(reader.candidate.value['operation'])['intents'] == []
            original_clock = original.live_inventory._started_monotonic_ns
            monkeypatch.setattr(preflight.time, 'monotonic_ns', lambda: original_clock + 121_000_000_000)
            with pytest.raises(core.Rejected, match='LIVE_SWITCH_COLLECTION_EXPIRED'):
                restarted.live_inventory.switch_admission(reader.candidate, previous,
                    native.load_bound_plan(native_package['directory'], reader.candidate, previous, native_package['sources']))


def test_offline_initial_preflight_requires_authenticated_inventory_not_json(live):
    reader, command, intent, evidence = live
    result = reader.verify(command, intent, evidence, intent['recorded_at'])
    assert result['inventory_sha256'] == contract.sha(reader.inventory)
    assert result['original_expires_at'] == reader.initial_context['admission'].value['expires_at']
    reader.initial_context['live_inventory'] = reader.inventory['collector']
    with pytest.raises(core.Rejected, match='DIRECT_LIVE_COLLECTION_REQUIRED'):
        reader.verify(command, intent, evidence, intent['recorded_at'])


def test_offline_initial_preflight_keeps_original_deadline(live):
    reader, command, intent, evidence = live
    now = reader.initial_context['admission'].value['expires_at']
    evidence['observation']['observed_at'] = now
    with pytest.raises(core.Rejected):
        reader.verify(command, intent, evidence, now)
