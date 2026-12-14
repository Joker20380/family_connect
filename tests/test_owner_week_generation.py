import copy
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess

import pytest

from scripts import owner_week_generation as generation
from scripts import owner_week_successor as core
from scripts import owner_week_production_contract as contract


@pytest.fixture
def emergency(tmp_path, monkeypatch):
    location = os.environ.get('FC_EMERGENCY_PREDECESSOR')
    bundle = os.environ.get('FC_EMERGENCY_BUNDLE')
    tools = os.environ.get('FC_WEEK_SUCCESSOR_TOOLS')
    if not all((location, bundle, tools)):
        pytest.skip('Retained finite-generation evidence required')
    root = Path(location)
    login = Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    manifest = generation.scoped_manifest(root, [],
        plan_sha256=(root / 'plan.sha256').read_text().strip(), login_source=login)
    def forbidden(*args, **kwargs):
        pytest.fail('EXTERNAL_EFFECT')
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(socket, 'socket', forbidden)
    previous = generation.load_emergency(root, manifest, tools, Path(bundle) / 'fc_week_services.py',
                                         json.loads((root / 'plan.json').read_text())['created_at'] + 100)
    return dict(root=root, manifest=manifest, tools=tools, bundle=Path(bundle), previous=previous)


def test_actual_emergency_and_week_to_week_preserve_parent(emergency):
    previous = emergency['previous']
    before = core.canonical(previous)
    now = previous['created_at'] + 100
    first = core.prepare_generation(previous, now, 'recovery-20261214-160000-01234567',
        dict(nl1=53212, nl2=53196))
    second = core.prepare_generation(first, now + 100, 'recovery-20261214-160200-01234568',
        dict(nl1=54212, nl2=54196))
    assert before == core.canonical(previous)
    assert previous['acceptance_scope'] == 'FINITE_EMERGENCY_CHANNEL'
    assert first['simulation_only'] is True and first['production_apply_allowed'] is False
    assert all(value['expires_at'] - value['created_at'] == core.WEEK for value in (first, second))
    assert first['runtime'] == second['runtime'] == previous['runtime']
    assert first['approved_helpers'] == second['approved_helpers']
    assert first['grant_specs'] == second['grant_specs'] == previous['grant_specs']
    for role in ('root', 'load', 'http'):
        assert first['carriers']['configs'][role]['routes'] == previous['carriers']['configs'][role]['routes']
        assert second['carriers']['configs'][role]['routes'] == previous['carriers']['configs'][role]['routes']
    assert first['carriers']['configs']['http']['stop_dispatch_at'] == first['expires_at'] - 30


def test_scoped_contract_issues_exact_four_consumers_without_authorization(emergency):
    now = emergency['previous']['created_at'] + 100
    previous = contract.load_scoped_predecessor(emergency['root'], emergency['tools'], emergency['manifest'],
        contract.sha(emergency['manifest']), emergency['bundle'] / 'fc_week_services.py', now)
    location = os.environ.get('FC_EMERGENCY_BINDINGS')
    if not location:
        pytest.skip('Retained current-generation binding readback required')
    template = json.loads(Path(location).read_text())['units']
    candidate = contract.issue_candidate(previous, now, 'recovery-20261214-160000-01234567',
        dict(nl1=53212, nl2=53196), template, emergency['tools'], emergency['root'])
    assert len(candidate.value['consumer_transition']['units']) == 4
    contract.validate_candidate(candidate, previous, emergency['tools'], emergency['root'])
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        contract.authorize_production(previous)


@pytest.mark.parametrize('change', ['digest', 'receipt', 'owner', 'runtime', 'missing', 'intent', 'scope'])
def test_evidence_tampering_rejected(emergency, tmp_path, change):
    root = tmp_path / 'predecessor'
    root.mkdir(mode=0o700)
    manifest = copy.deepcopy(emergency['manifest'])
    for name in manifest['files']:
        destination = root / name
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(emergency['root'] / name, destination)
        destination.chmod(0o600)
    plan = json.loads((root / 'plan.json').read_text())
    plan['local']['root'] = str(root)
    (root / 'plan.json').write_bytes(core.canonical(plan))
    manifest['root'] = str(root)
    manifest['plan_sha256'] = core.digest((root / 'plan.json').read_bytes())
    (root / 'plan.sha256').write_text(manifest['plan_sha256'])
    for name in manifest['files']:
        if name.startswith(('receipts/', 'journal/')):
            record = json.loads((root / name).read_text())
            record['plan_sha256'] = manifest['plan_sha256']
            if isinstance(record.get('result'), dict) and 'plan_sha256' in record['result']:
                record['result']['plan_sha256'] = manifest['plan_sha256']
            (root / name).write_bytes(core.canonical(record))
        manifest['files'][name] = core.binding(root / name)
    if change == 'scope':
        manifest['acceptance_scope'] = 'GENERAL_2B1_PASS'
    elif change == 'digest':
        manifest['plan_sha256'] = '0' * 64
    elif change == 'missing':
        (root / 'receipts/consumers-rebound.json').unlink()
    elif change == 'runtime':
        (root / 'owner-package/continuity_transport.py').write_text('pass\n')
    elif change == 'owner':
        (root / 'owner-package/owner.json').write_text('{}')
    elif change == 'receipt':
        target = root / 'receipts/consumers-rebound.json'
        record = json.loads(target.read_text())
        record['operation'] = 'foreign'
        target.write_bytes(core.canonical(record))
        manifest['files']['receipts/consumers-rebound.json'] = core.binding(target)
    else:
        (root / 'journal/unknown.intent.json').write_text('{}')
    with pytest.raises((core.Rejected, OSError)):
        generation.load_emergency(root, manifest, emergency['tools'], emergency['bundle'] / 'fc_week_services.py',
                                  plan['created_at'] + 100)


@pytest.mark.parametrize('remaining', [1799, 0, -1])
def test_expired_or_low_headroom_never_admitted(emergency, remaining):
    previous = emergency['previous']
    with pytest.raises(core.Rejected):
        core.prepare_generation(previous, previous['forward_expires_at'] - remaining,
            'recovery-20261214-160000-01234567', dict(nl1=53212, nl2=53196))


def test_inventory_ports_are_distinct_and_not_fixed(emergency):
    previous = emergency['previous']
    inventory = dict(read_only=True, listening_ports=dict(RU=[48000, 48001], OWNER=[48002]))
    assert generation.select_ports(previous, inventory) == dict(nl1=48003, nl2=48004)
    assert generation.select_ports(previous, inventory, first=51000, last=51005) == dict(nl1=51000, nl2=51001)
    inventory['listening_ports']['RU'] = [True]
    with pytest.raises(core.Rejected, match='PORT_INVENTORY_VALUES'):
        generation.select_ports(previous, inventory)
