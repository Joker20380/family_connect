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
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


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
    inventory = contract.bind_collector_inventory(collector, reader.candidate, previous)
    token = preflight.LiveInventory(collector, contract.SOURCE_HASHES['owner_week_preflight.py'],
        time.monotonic_ns(), preflight._LIVE_COLLECTION_TOKEN)
    admission = contract.issue_offline_admission(reader.candidate, inventory, previous, token, now,
        reader.initial_context['tools'], reader.initial_context['root'])
    reader.initial_context.update(live_inventory=token, admission=admission)
    reader.inventory = inventory
    command = replace(command, stage='LIVE_PREFLIGHT', name='preflight')
    intent.update(command=asdict(command), admission_sha256=admission.sha256, recorded_at=now)
    observed = dict(evidence['observation'], observed_at=now, inventory=inventory)
    return reader, command, intent, reader.envelope(command, intent, observed)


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
