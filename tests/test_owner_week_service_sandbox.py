import base64
import copy
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core


@pytest.fixture(scope='module')
def retained():
    names = ('FC_WEEK_SUCCESSOR_TRUST', 'FC_WEEK_SUCCESSOR_TOOLS', 'FC_WEEK_SUCCESSOR_INVENTORY')
    if not all(os.environ.get(name) for name in names):
        pytest.skip('Retained accepted inputs required')
    trust = json.loads(Path(os.environ[names[0]]).read_bytes())
    inventory = json.loads(Path(os.environ[names[2]]).read_bytes())
    now = inventory['finished_at']
    previous = core.load_predecessor(trust['root'], os.environ[names[1]], trust, now)
    old = core.prepare_generation(previous, now, 'preview-sandbox-old', dict(nl2=51196, nl1=51212))
    new = core.prepare_generation(old, now + 1, 'preview-sandbox-new', dict(nl2=52196, nl1=52212))
    transition = adapter.prepare_consumer_transition(previous, new, inventory, os.environ[names[1]], trust['root'])
    overrides = {name: {key: entry[key] for key in ('override_b64', 'sha256')}
                 for name, entry in transition['units'].items()}
    return previous, old, new, overrides


def test_real_retained_generation_capsule_has_no_production_authority(retained):
    previous, old, new, overrides = retained
    original = core.canonical(previous)
    capsule = sandbox.fixture_spec(new, overrides)
    sandbox.validate_spec(capsule)
    assert capsule['native_consumer_acceptance'] == 'NOT_RUN'
    assert capsule['production_apply_allowed'] is False
    assert 'owner' not in capsule and 'key' not in capsule and 'receipts' not in capsule
    assert capsule['source_preview_sha256'] == core.digest(core.canonical(new))
    assert core.canonical(previous) == original
    assert all(not core.resources(old)[category] & core.resources(new)[category]
               for category in core.resources(old))
    for entry in capsule['components'].values():
        assert entry['sha256'] == core.digest(base64.b64decode(entry['bytes_b64']))
    assert len(capsule['consumer_overrides']) == 4
    for entry in capsule['consumer_overrides'].values():
        assert entry['sha256'] == core.digest(base64.b64decode(entry['override_b64']))


@pytest.mark.parametrize('change', ['production', 'ttl', 'forward', 'duplicate', 'low-port', 'high-port',
                                  'bool-port', 'path', 'component', 'authority', 'operation'])
def test_capsule_rejects_contract_changes(retained, change):
    unused_previous, unused_old, new, overrides = retained
    spec = sandbox.fixture_spec(new, overrides)
    if change == 'production':
        spec['production_apply_allowed'] = True
    elif change == 'ttl':
        spec['expires_at'] += 1
    elif change == 'forward':
        spec['forward_expires_at'] += 1
    elif change == 'duplicate':
        spec['ports'] = dict(nl1=51212, nl2=51212)
    elif change in ('low-port', 'high-port', 'bool-port'):
        spec['ports'] = dict(nl1={'low-port': 22, 'high-port': 65536, 'bool-port': True}[change], nl2=51212)
    elif change == 'path':
        spec['paths'] = dict(spec['paths'], audit='/root/foreign')
    elif change == 'component':
        spec['components'] = copy.deepcopy(spec['components'])
        next(iter(spec['components'].values()))['bytes_b64'] = base64.b64encode(b'tampered').decode()
    elif change == 'authority':
        spec['authority'] = 'PRODUCTION'
    else:
        spec['operation'] = 'production-successor'
    with pytest.raises(ValueError):
        sandbox.validate_spec(spec)


def test_preview_is_not_promoted(retained):
    unused_previous, unused_old, new, overrides = retained
    changed = copy.deepcopy(new)
    changed['simulation_only'] = False
    with pytest.raises(ValueError, match='PREVIEW_REQUIRED_NOT_PRODUCTION'):
        sandbox.fixture_spec(changed, overrides)
    assert new['simulation_only'] is True


def test_durable_intent_refuses_replay(tmp_path):
    target = tmp_path / 'intent.json'
    sandbox.save(target, dict(outcome='UNKNOWN'))
    original = target.read_bytes()
    with pytest.raises(FileExistsError):
        sandbox.save(target, dict(outcome='APPLIED'))
    assert target.read_bytes() == original
    assert target.stat().st_mode & 0o777 == 0o600


def test_host_cannot_execute_guest_effect(monkeypatch):
    monkeypatch.setattr(os, 'geteuid', lambda: 1000)
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kwargs: pytest.fail('Host effect'))
    with pytest.raises(ValueError, match='SYSTEMD_PID1'):
        sandbox.guest_stage('new')


def test_no_switch_or_login_execution_surface():
    assert sandbox.TRANSPORT_STAGES == adapter.STAGES[3:5]
    assert not hasattr(sandbox, 'switch_consumers')
    assert not hasattr(sandbox, 'prepare_login_launcher')


def test_fixture_mutation_does_not_change_preview(retained):
    unused_previous, unused_old, new, overrides = retained
    original = core.canonical(new)
    spec = sandbox.fixture_spec(new, overrides)
    spec['ports']['nl1'] = 1
    spec['paths']['audit'] = '/foreign'
    assert core.canonical(new) == original


def test_existing_rehearsal_cannot_be_replayed(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kwargs: pytest.fail('Replayed effect'))
    with pytest.raises(ValueError, match='NEW_PRIVATE_ROOT_REQUIRED'):
        sandbox.launch(tmp_path, '', '', '')


@pytest.mark.parametrize('available', [0, 8 * 1024**3, 12 * 1024**3])
def test_original_three_kernel_disk_gate_not_reduced(monkeypatch, available):
    from scripts import test_mesh_successor_kernel as existing
    original_exists = Path.exists
    monkeypatch.setattr(Path, 'exists', lambda path: True if str(path) == '/dev/kvm' else original_exists(path))
    monkeypatch.setattr(existing, 'host_capacity', lambda: {})
    monkeypatch.setattr(os.path, 'ismount', lambda path: True)
    monkeypatch.setattr(sandbox.shutil, 'disk_usage', lambda path: SimpleNamespace(free=available))
    with pytest.raises(ValueError, match='ISOLATED_DISK_HEADROOM_12_GIB'):
        sandbox.resource_admission(Path('/mnt/data/family-connect-work/unused-sandbox-fixture'))


def test_missing_runner_binary_fails_before_intent_or_image_creation(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, 'run', lambda *args, **kwargs: SimpleNamespace(stdout=b''))
    monkeypatch.setattr(sandbox.shutil, 'which', lambda name: None)
    with pytest.raises(ValueError, match='RUNNER_EXECUTABLE_MISSING:qemu-system-x86_64'):
        sandbox.inside(tmp_path)
    assert not list(tmp_path.iterdir())


def test_unknown_evidence_is_not_deleted():
    assert sandbox.preserve_unknown_images(None)
    assert sandbox.preserve_unknown_images(dict(potential_guest_effects=True, diagnostic_errors=dict(RU='TimeoutError')))
    assert not sandbox.preserve_unknown_images(dict(potential_guest_effects=False))
    assert not sandbox.preserve_unknown_images(dict(potential_guest_effects=True, diagnostic_errors={}))
