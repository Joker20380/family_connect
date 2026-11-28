import json
import fcntl
from pathlib import Path

import pytest

from control import docker_boot as coordinator
from control import docker_cold as cold


FIRST = '10000000-0000-0000-0000-000000000001'
SECOND = '20000000-0000-0000-0000-000000000002'
THIRD = '30000000-0000-0000-0000-000000000003'


@pytest.fixture
def blueprint(tmp_path, monkeypatch):
    root = tmp_path / 'coordinator'
    root.mkdir(mode=0o700)
    engine, source = tmp_path / 'engine', tmp_path / 'source'
    engine.write_bytes(b'pinned engine')
    source.write_bytes(b'pinned source')
    cold.publish(root / 'blueprint.json', dict(schema=1, mode='fresh-root-every-boot', armed_boot=FIRST,
        engine=str(engine), engine_sha256=cold.digest(engine), legacy_root=str(tmp_path / 'old'),
        sources={str(source): cold.digest(source)}, forbidden_runtime_sockets=[str(tmp_path / 'old.sock')],
        parent='test.slice', socket=str(tmp_path / 'new.sock'), pidfile=str(tmp_path / 'pid'),
        protected=[str(tmp_path / 'protected')], configuration={
            'live-restore': False, 'exec-opts': ['native.cgroupdriver=systemd']}))
    monkeypatch.setattr(coordinator, 'boot', lambda: SECOND)
    monkeypatch.setattr(cold, 'boot', lambda: SECOND)
    return root


def test_each_boot_has_fresh_root_no_lease_and_same_boot_is_idempotent(blueprint, monkeypatch):
    previous = coordinator.prepare(blueprint)
    evidence = {path.name: path.read_bytes() for path in previous.glob('*.json')}
    assert coordinator.prepare(blueprint) == previous
    assert evidence == {path.name: path.read_bytes() for path in previous.glob('*.json')}
    (previous / 'data').mkdir()
    (previous / 'data/legacy-task').write_bytes(b'never reopen')
    monkeypatch.setattr(coordinator, 'boot', lambda: THIRD)
    monkeypatch.setattr(cold, 'boot', lambda: THIRD)
    selected = coordinator.prepare(blueprint)
    plan = json.loads((selected / 'plan.json').read_bytes())
    assert selected != previous and plan['new_root'] == str(selected / 'data')
    assert not Path(plan['new_root']).exists()
    assert json.loads((selected / 'kernel.json').read_bytes())['capture_lease'] is None
    assert evidence == {path.name: path.read_bytes() for path in previous.glob('*.json')}


@pytest.mark.parametrize('boundary', ['intent.json', 'daemon.json', 'plan.json', 'prepared.json'])
def test_replacement_reconciles_interrupted_publication_without_new_identity(blueprint, monkeypatch, boundary):
    original = coordinator.publish
    def fail_after(path, value):
        original(path, value)
        if path.name == boundary:
            raise TimeoutError('lost publication response')
    monkeypatch.setattr(coordinator, 'publish', fail_after)
    with pytest.raises(TimeoutError):
        coordinator.prepare(blueprint)
    intent = (blueprint / 'boots' / SECOND / 'intent.json').read_bytes()
    monkeypatch.setattr(coordinator, 'publish', original)
    selected = coordinator.prepare(blueprint)
    assert (selected / 'intent.json').read_bytes() == intent


def test_missing_plan_never_accepts_existing_unattributed_runtime_data(blueprint, monkeypatch):
    original = coordinator.publish
    def interrupt(path, value):
        original(path, value)
        if path.name == 'intent.json':
            (path.parent / 'data').mkdir()
            raise TimeoutError()
    monkeypatch.setattr(coordinator, 'publish', interrupt)
    with pytest.raises(TimeoutError):
        coordinator.prepare(blueprint)
    monkeypatch.setattr(coordinator, 'publish', original)
    with pytest.raises(ValueError, match='BOOT_UNPLANNED_RUNTIME_DATA'):
        coordinator.prepare(blueprint)


def test_terminal_operation_is_not_rearmed_by_replacement(blueprint):
    selected = coordinator.prepare(blueprint)
    with pytest.raises(ValueError, match='COLD_EFFECT_OUTCOME_UNKNOWN'):
        cold.Transition(selected).refuse('COLD_EFFECT_OUTCOME_UNKNOWN')
    before = (selected / 'failed.json').read_bytes()
    with pytest.raises(ValueError, match='COLD_EFFECT_OUTCOME_UNKNOWN'):
        coordinator.prepare(blueprint)
    assert (selected / 'failed.json').read_bytes() == before


def test_runtime_and_policy_read_prepared_operation_without_competing_writer_lock(blueprint):
    expected = coordinator.prepare(blueprint)
    with (blueprint / 'controller.lock').open('rb') as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert coordinator.selected(blueprint) == expected
        assert coordinator.selected(blueprint) == expected


def test_runtime_never_implicitly_prepares_missing_boot(blueprint):
    (blueprint / 'boots').mkdir(mode=0o700)
    with pytest.raises(FileNotFoundError):
        coordinator.selected(blueprint)
    assert not list(blueprint.glob('boots/*/plan.json'))


@pytest.mark.parametrize('damage', ['source', 'legacy-socket', 'armed-boot', 'symlink'])
def test_binding_refusals_precede_runtime(blueprint, monkeypatch, damage):
    if damage == 'source':
        (blueprint.parent / 'source').write_bytes(b'changed')
        reason = 'BOOT_SOURCE_CHANGED'
    elif damage == 'legacy-socket':
        (blueprint.parent / 'old.sock').touch()
        reason = 'BOOT_LEGACY_RUNTIME_OPEN'
    elif damage == 'armed-boot':
        monkeypatch.setattr(coordinator, 'boot', lambda: FIRST)
        reason = 'BOOT_ARMED_KERNEL_REFUSED'
    else:
        target = blueprint.parent / 'other'
        target.mkdir(mode=0o700)
        (blueprint / 'boots').symlink_to(target, target_is_directory=True)
        reason = 'BOOT_DIRECTORY_IDENTITY'
    with pytest.raises(ValueError, match=reason):
        coordinator.prepare(blueprint)
    assert not list(blueprint.glob('boots/*/prepared.json'))


def test_explicit_bridge_pair_is_bound_into_new_plan(blueprint):
    from test_capture_docker_network import specifications
    path = blueprint / 'blueprint.json'
    value = json.loads(path.read_bytes())
    value['bridges'] = specifications()
    path.write_text(json.dumps(value))
    selected = coordinator.prepare(blueprint)
    assert json.loads((selected / 'plan.json').read_bytes())['bridges'] == value['bridges']


def test_unpinned_network_driver_cannot_open_runtime(blueprint):
    from test_capture_docker_network import specifications
    path = blueprint / 'blueprint.json'
    value = json.loads(path.read_bytes())
    value['bridges'] = specifications()
    value['bridges'][0]['Driver'] = 'overlay'
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match='DOCKER_BRIDGE_SPECIFICATION'):
        coordinator.prepare(blueprint)
    assert not list(blueprint.glob('boots/*/prepared.json'))
