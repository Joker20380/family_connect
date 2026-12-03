import json
from pathlib import Path

import pytest

from scripts import mesh_http_retirement as retirement


@pytest.fixture
def completed(tmp_path, monkeypatch):
    monkeypatch.setattr(retirement.os, 'geteuid', lambda: 0)
    monkeypatch.setattr(retirement, 'read', lambda path: Path(path).read_bytes())
    monkeypatch.setattr(retirement, 'SYSTEMD_ROOT', tmp_path / 'systemd')
    monkeypatch.setattr(retirement, 'CGROUP_ROOT', tmp_path / 'cgroup')
    monkeypatch.setattr(retirement, 'PROC_ROOT', tmp_path / 'proc')
    retirement.SYSTEMD_ROOT.mkdir()
    retirement.CGROUP_ROOT.mkdir()
    retirement.PROC_ROOT.mkdir()
    root = tmp_path / 'operation'
    root.mkdir()
    archive = tmp_path / 'friends-http.pyz'
    archive.write_bytes(b'pinned synthetic source')
    fragment = tmp_path / 'writer.service'
    fragment.write_bytes(b'pinned synthetic unit')
    gate = tmp_path / 'gate'
    (gate / 'pending').mkdir(parents=True)
    (gate / 'pending' / 'unknown-old-operation').write_bytes(b'opaque pending history')
    before = dict.fromkeys(retirement.PROPERTIES, '')
    before.update(MainPID='37', InvocationID='a' * 32, ActiveState='active', ControlGroup='/writer.service')
    plan = dict(activation_permitted=False, unit='writer.service', before=before,
                archive=str(archive), archive_sha256=retirement.digest(archive.read_bytes()),
                files={str(fragment): retirement.digest(fragment.read_bytes())}, gate=str(gate))
    retirement.save(root / 'plan.json', plan)
    pin = retirement.digest((root / 'plan.json').read_bytes())
    retirement.save(root / 'unit-fence.json', dict(plan=pin))
    dropin = retirement.SYSTEMD_ROOT / 'writer.service.d' / '99-mesh-retirement-operation.conf'
    dropin.parent.mkdir()
    dropin.write_text('[Unit]\nConditionPathExists=!' + str(root / 'unit-fence.json') + '\n')
    current = dict(before, MainPID='0', ActiveState='inactive', DropInPaths=str(dropin), NeedDaemonReload='no')
    monkeypatch.setattr(retirement, 'observed', lambda unit, budget=None: current.copy())
    commands = []
    monkeypatch.setattr(retirement, 'command', lambda *args, budget=None: commands.append(args))
    retirement.save(root / 'pending-inventory.json', retirement.pending_inventory(plan))
    result = dict(activation_permitted=False, downstream_effects='NOT_ATTESTED', result='LOCAL_RETIRED',
                  plan=pin, pending_count=1, historical_pending='PRESERVED_NOT_SETTLED', whole_writer_cohort='NOT_ATTESTED',
                  pending_inventory_sha256=retirement.digest((root / 'pending-inventory.json').read_bytes()))
    retirement.save(root / 'local-retired.json', result)
    return root, pin, plan, current, commands, result


def test_completed_repeat_is_read_only_not_transfer_acceptance(completed):
    root, pin, plan, current, commands, result = completed
    assert retirement.retire(root, pin, 1) == result
    assert not commands
    assert list((Path(plan['gate']) / 'pending').iterdir())
    assert result['activation_permitted'] is False
    assert result['downstream_effects'] == 'NOT_ATTESTED'


@pytest.mark.parametrize('missing', ['marker', 'dropin'])
def test_completed_repeat_cannot_recreate_missing_fence(completed, missing):
    root, pin, plan, current, commands, result = completed
    path = root / 'unit-fence.json' if missing == 'marker' else Path(current['DropInPaths'])
    path.unlink()
    with pytest.raises(ValueError, match='COMPLETED_FENCE_MISSING'):
        retirement.retire(root, pin, 1)
    assert not path.exists() and not commands


def test_http_proof_reads_actual_completed_retirement_without_effects(completed, monkeypatch):
    from scripts import mesh_http_proof
    root, pin, plan, current, commands, result = completed
    monkeypatch.setattr(retirement, 'ARCHIVE_SHA256', plan['archive_sha256'])
    expiry = int(retirement.time.time()) + 30
    dependency = retirement.digest(Path(retirement.__file__).read_bytes())
    before = {path: path.read_bytes() for path in root.iterdir()}
    for repeat in range(2):
        proof = mesh_http_proof.attest(root, pin, 'relocation-fixture', 'a' * 64, expiry, dependency)
        assert proof['retirement_plan_sha256'] == pin and proof['pending_count'] == 1
        assert proof['activation_permitted'] is False
        assert proof['whole_writer_cohort'] == proof['downstream_effects'] == 'NOT_ATTESTED'
    assert not commands and before == {path: path.read_bytes() for path in root.iterdir()}


def test_read_only_proof_cannot_fall_back_to_retirement_after_terminal_loss(completed):
    root, pin, plan, current, commands, result = completed
    terminal = root / 'local-retired.json'
    terminal.unlink()
    before = {path: path.read_bytes() for path in root.iterdir()}
    with pytest.raises(ValueError, match='COMPLETED_RETIREMENT_REQUIRED'):
        retirement.retire_bounded(root, pin, plan, terminal, retirement.Budget(retirement.time.time() + 1), read_only=True)
    assert not commands and before == {path: path.read_bytes() for path in root.iterdir()}


@pytest.mark.parametrize('change', ['pending', 'terminal', 'dependency', 'late'])
def test_http_proof_refuses_without_starting_retirement(completed, monkeypatch, change):
    from scripts import mesh_http_proof
    root, pin, plan, current, commands, result = completed
    monkeypatch.setattr(retirement, 'ARCHIVE_SHA256', plan['archive_sha256'])
    dependency = retirement.digest(Path(retirement.__file__).read_bytes())
    expiry = int(retirement.time.time()) + 30
    if change == 'pending':
        (Path(plan['gate']) / 'pending/new').write_bytes(b'unknown')
    elif change == 'terminal':
        (root / 'local-retired.json').unlink()
    elif change == 'dependency':
        dependency = '0' * 64
    else:
        def late_readback(unit, budget=None):
            monkeypatch.setattr(retirement.time, 'time', lambda: expiry + 1)
            return current.copy()
        monkeypatch.setattr(retirement, 'observed', late_readback)
    before = {path: path.read_bytes() for path in root.iterdir()}
    with pytest.raises(ValueError):
        mesh_http_proof.attest(root, pin, 'relocation-fixture', 'a' * 64, expiry, dependency)
    assert not commands and before == {path: path.read_bytes() for path in root.iterdir()}


@pytest.mark.parametrize('change', ['pending', 'fragment', 'archive', 'dropin', 'owner', 'active', 'cgroup', 'detached'])
def test_completed_repeat_revalidates_fence_and_local_workload(completed, change):
    root, pin, plan, current, commands, result = completed
    if change == 'pending':
        (Path(plan['gate']) / 'pending' / 'new-unknown').write_bytes(b'late effect')
    elif change == 'fragment':
        Path(next(iter(plan['files']))).write_bytes(b'changed')
    elif change == 'archive':
        Path(plan['archive']).write_bytes(b'changed')
    elif change == 'dropin':
        current['DropInPaths'] += ' /foreign.conf'
    elif change == 'owner':
        (root / 'unit-fence.json').write_text(json.dumps(dict(plan='foreign')))
    elif change == 'active':
        current.update(ActiveState='active', MainPID='38')
    elif change == 'cgroup':
        path = retirement.CGROUP_ROOT / 'writer.service'
        path.mkdir()
        (path / 'cgroup.events').write_text('populated 1\n')
    else:
        path = retirement.PROC_ROOT / '38'
        path.mkdir()
        (path / 'cmdline').write_bytes(b'python\0-I\0' + plan['archive'].encode() + b'\0')
    with pytest.raises(ValueError):
        retirement.retire(root, pin, 1)
    assert not commands


def test_unknown_stop_response_does_not_repeat_sigterm(completed, monkeypatch):
    root, pin, plan, current, commands, result = completed
    (root / 'local-retired.json').unlink()
    retirement.save(root / 'stop-intent.json', dict(plan=pin, invocation='a' * 32))
    current.update(ActiveState='deactivating', MainPID='37')
    clock = [0.0]
    monkeypatch.setattr(retirement.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(retirement.time, 'sleep', lambda delay: clock.__setitem__(0, clock[0] + 2))
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        retirement.retire(root, pin, 1)
    assert commands == [('/usr/bin/systemctl', 'daemon-reload')]
    refusal = json.loads(next(root.glob('refusal-*.json')).read_text())
    assert not refusal['stop_repeated'] and not refusal['forced_kill'] and refusal['fence_retained']


def test_stop_intent_without_delivery_is_not_completion_or_replayed(completed):
    root, pin, plan, current, commands, result = completed
    (root / 'local-retired.json').unlink()
    retirement.save(root / 'stop-intent.json', dict(plan=pin, invocation='a' * 32))
    current.update(ActiveState='active', MainPID='37')
    with pytest.raises(ValueError, match='STOP_DELIVERY_UNKNOWN_READBACK_REQUIRED'):
        retirement.retire(root, pin, 1)
    assert commands == [('/usr/bin/systemctl', 'daemon-reload')]
    assert not (root / 'local-retired.json').exists()
    assert not (root / 'stop-accepted.json').exists()
    refusal = json.loads(next(root.glob('refusal-*.json')).read_text())
    assert refusal['cause'] == 'STOP_DELIVERY_UNKNOWN_READBACK_REQUIRED'
    current.update(ActiveState='inactive', MainPID='0')
    assert retirement.retire(root, pin, 1)['result'] == 'LOCAL_RETIRED'
    assert all('stop' not in command for command in commands)


def test_late_stopped_readback_cannot_publish_terminal_receipt(completed, monkeypatch):
    root, pin, plan, current, commands, result = completed
    (root / 'local-retired.json').unlink()
    retirement.save(root / 'stop-intent.json', dict(plan=pin, invocation='a' * 32))
    clock = [0.0]
    monkeypatch.setattr(retirement.time, 'monotonic', lambda: clock[0])
    def observe(unit, budget=None):
        clock[0] += .6
        return current.copy()
    monkeypatch.setattr(retirement, 'observed', observe)
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        retirement.retire(root, pin, 1)
    assert not (root / 'local-retired.json').exists()
    assert commands == [('/usr/bin/systemctl', 'daemon-reload')]


def test_controller_restart_does_not_extend_absolute_deadline(completed, monkeypatch):
    root, pin, plan, current, commands, result = completed
    (root / 'local-retired.json').unlink()
    retirement.save(root / 'deadline.json', dict(plan=pin, expires_at=100))
    monkeypatch.setattr(retirement.time, 'time', lambda: 101)
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        retirement.retire(root, pin, 120)
    assert not commands and not (root / 'local-retired.json').exists()


def test_command_uses_remaining_budget_and_rejects_late_return(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(retirement.time, 'time', lambda: clock[0])
    monkeypatch.setattr(retirement.time, 'monotonic', lambda: clock[0])
    budget = retirement.Budget(10.25)
    def subprocess_call(args, *, timeout, text, stderr):
        assert timeout == .25 and text and stderr == retirement.subprocess.PIPE
        clock[0] = 10.3
        return 'ActiveState=inactive\n'
    monkeypatch.setattr(retirement.subprocess, 'check_output', subprocess_call)
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        retirement.command('/usr/bin/systemctl', 'show', budget=budget)


def test_controller_loss_after_history_before_terminal_resumes_without_stop(completed):
    root, pin, plan, current, commands, result = completed
    (root / 'local-retired.json').unlink()
    retirement.save(root / 'stop-intent.json', dict(plan=pin, invocation='a' * 32))
    history = (root / 'pending-inventory.json').read_bytes()
    resumed = retirement.retire(root, pin, 1)
    assert resumed['result'] == 'LOCAL_RETIRED'
    assert resumed['pending_count'] == 1
    assert not resumed['activation_permitted']
    assert (root / 'pending-inventory.json').read_bytes() == history
    assert commands == [('/usr/bin/systemctl', 'daemon-reload')]
    assert retirement.retire(root, pin, 1) == resumed
    assert commands == [('/usr/bin/systemctl', 'daemon-reload')]


def test_changed_history_after_controller_loss_refuses_without_overwrite(completed):
    root, pin, plan, current, commands, result = completed
    (root / 'local-retired.json').unlink()
    retirement.save(root / 'stop-intent.json', dict(plan=pin, invocation='a' * 32))
    history = (root / 'pending-inventory.json').read_bytes()
    (Path(plan['gate']) / 'pending' / 'late-unknown').write_bytes(b'late opaque history')
    with pytest.raises(ValueError, match='HISTORY_CHANGED_AFTER_RETIREMENT'):
        retirement.retire(root, pin, 1)
    assert (root / 'pending-inventory.json').read_bytes() == history
    assert not (root / 'local-retired.json').exists()
    assert commands == [('/usr/bin/systemctl', 'daemon-reload')]
