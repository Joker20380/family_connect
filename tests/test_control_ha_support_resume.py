import json
import hashlib
import os
from pathlib import Path
import secrets

import pytest

from control.capture_gate import Gate, GateError
from scripts import control_ha_mailbox_generation as generation
from scripts import control_ha_mailbox_startup as startup
from scripts import control_ha_support_resume as resume
from scripts import control_ha_support_replace as replace
from scripts import control_ha_support_observe as observer
from scripts import control_ha_support_stopped as stopped_support
from test_control_ha_support_handoff import paired, run, notice_snapshot, chat_runtime
from test_control_ha_support_replace import service
from test_control_ha_legacy_support import installed, wait_for, read, install_collector_sources


class Channel:
    def __init__(self, mailbox):
        self.mailbox = mailbox
        self.lose_response = False

    def call(self, action, payload=None):
        if action != 'resume':
            return self.mailbox.call(action, payload)
        request = self.mailbox.root / (secrets.token_hex(16) + '.json')
        self.mailbox.write(request, payload)
        observed = generation.consume(self.mailbox.startup, request)
        if self.lose_response:
            self.lose_response = False
            raise TimeoutError('synthetic response loss')
        return dict(observed=observed, controller_uid=os.getuid(), unit_verified=True, restart_guard_verified=True)


def prepared(paired, monkeypatch, installed_collectors=False, before_stage=None, empty_markers=0):
    manager, plan, root, data, mailbox = paired
    assert run(root, mailbox) == 'HANDOFF_OPEN_CAPTURE_DENIED'
    before = notice_snapshot(data, int(manager.state()['MainPID']), seed=True)
    authority = Path(plan['start_authority']).read_bytes()
    history = {name: (root / name).read_bytes() for name in ('accepted.json', 'handoff-reserved.json', 'handoff-open.json')}
    mailbox.call('reclose', dict(action='RECLOSE', ticket=mailbox.startup.ticket()))
    reclosure = mailbox.call('observe')
    manager.call('kill', '--signal=SIGTERM', '--kill-whom=main', manager.unit)
    wait_for(lambda: manager.state()['MainPID'] == '0', seconds=15)
    stopped = manager.state()
    assert stopped['ExecMainCode'] == '1' and stopped['ExecMainStatus'] == '0', {
        name: stopped[name] for name in ('ActiveState', 'SubState', 'MainPID', 'ExecMainCode', 'ExecMainStatus')}
    newer = root.with_name(root.name + '-resume')
    if installed_collectors:
        install_collector_sources(Path(plan['baseline']))
        with pytest.raises(ValueError, match='SOURCE_CLOSURE'):
            resume.absence(replace.Replacement(root))
    if before_stage is not None:
        before_stage(root, newer, data / 'resume')
    stage_generation(root, newer, data / 'resume', mailbox, reclosure, monkeypatch,
                     installed_collectors=installed_collectors, empty_markers=empty_markers)
    return newer, Channel(mailbox), before, authority, history


def stage_generation(previous, newer, participant, mailbox, reclosure, monkeypatch, installed_collectors=False,
                     baseline_variant=None, empty_markers=0):
    next_plan = resume.prepare(previous, newer, participant, installed_collectors=installed_collectors,
                              baseline_variant=baseline_variant, empty_markers=empty_markers)
    interpreter = os.environ['FC_TEST_SUPPORT_PYTHON']
    wrapper = Path(__file__).parent / 'fixtures/support_ptracer.py'
    raw = (newer / 'support.conf').read_bytes().replace(('ExecStart=' + interpreter).encode(),
        ('ExecStart=' + interpreter + ' -I -B ' + str(wrapper) + ' ' + interpreter).encode())
    (newer / 'support.conf').write_bytes(raw)
    next_plan['dropin_sha256'] = hashlib.sha256(raw).hexdigest()
    (newer / 'plan.json').write_text(json.dumps(next_plan))
    replace.admission.write(newer / 'predecessor-reclosure.json', reclosure)
    manifest = dict(mailbox.startup.manifest, generation=secrets.token_hex(32),
                    owner_binding_sha256=generation.digest(next_plan['old_binding']),
                    replacement_plan_sha256=replace.digest(newer / 'plan.json'))
    manifest_path = mailbox.root / (newer.name + '.json')
    mailbox.write(manifest_path, manifest)
    request = mailbox.root / ('advance-' + newer.name + '.json')
    mailbox.write(request, dict(action='ADVANCE_CLOSED_GENERATION', ticket=mailbox.startup.ticket(),
                  manifest=str(manifest_path), manifest_sha256=replace.digest(manifest_path)))
    monkeypatch.setattr(startup, 'ACTIVE', mailbox.startup)
    generation.advance(mailbox.startup, request)
    mailbox.startup = startup.ACTIVE


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('lost', [False, True])
@pytest.mark.parametrize('installed_collectors', [False, True])
def test_forward_resume_new_process_retains_nonempty_queue_and_old_authority(paired, monkeypatch, lost, installed_collectors):
    manager, plan, root, data, mailbox = paired
    newer, channel, before, authority, history = prepared(paired, monkeypatch, installed_collectors)
    channel.lose_response = lost
    controller = resume.Resume(newer, channel)
    if lost:
        with pytest.raises(TimeoutError):
            controller.run()
        assert not (newer / 'handoff-open.json').exists()
    assert controller.run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    accepted = read(newer / 'accepted.json')
    assert accepted['binding'] != read(root / 'accepted.json')['binding']
    assert Path(plan['start_authority']).read_bytes() == authority
    assert {name: (root / name).read_bytes() for name in history} == history
    assert notice_snapshot(data, int(manager.state()['MainPID'])) == before
    assert controller.run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    assert read(newer / 'accepted.json') == accepted
    assert all((Path(plan['gate']) / 'pending' / name).exists() for name in plan['pending'])


@pytest.mark.parametrize('service', [True], indirect=True)
def test_invalid_predecessor_reclosure_never_starts_writer(paired, monkeypatch):
    manager, plan, root, data, mailbox = paired
    newer, channel, before, authority, history = prepared(paired, monkeypatch)
    proof = read(newer / 'predecessor-reclosure.json')
    proof['observed']['fence']['accepted_target_work'] = 1
    (newer / 'predecessor-reclosure.json').write_text(json.dumps(proof))
    with pytest.raises(ValueError, match='PREDECESSOR_RECLOSURE_REQUIRED'):
        resume.Resume(newer, channel).run()
    assert manager.state()['MainPID'] == '0'
    assert not Path(read(newer / 'plan.json')['start_authority']).exists()
    assert not (newer / 'candidate-start-intent.json').exists()


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('changed', ['boot', 'ticket'])
def test_stale_boot_or_ticket_refuses_same_resume_operation(paired, monkeypatch, changed):
    manager, plan, root, data, mailbox = paired
    newer, channel, before, authority, history = prepared(paired, monkeypatch)
    controller = resume.Resume(newer, channel)
    if changed == 'boot':
        controller.predecessor['absence']['boot'] = 'previous-boot'
        reason = 'RESUME_BOOT_CHANGED'
    else:
        assert controller.run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
        mailbox.startup.challenge = secrets.token_hex(32)
        reason = 'RESUME_TICKET_CHANGED'
    with pytest.raises(ValueError, match=reason):
        controller.run()
    refused = read(next(newer.glob('resume-refusal-*.json')))
    assert refused['reason'] == reason and refused['closure']['confirmed']
    assert mailbox.startup.observe()['fence']['opening_invalidated']


class ControllerInterrupted(BaseException):
    pass


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('previous_boot', [False, True])
def test_mandatory_transition_observer_stopped_capture_and_forward_recovery(paired, monkeypatch, tmp_path, previous_boot):
    manager, plan, root, data, mailbox = paired
    current, channel, before, old_authority, old_history = prepared(paired, monkeypatch, installed_collectors=True)
    assert resume.Resume(current, channel).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    current_plan = read(current / 'plan.json')
    binding = read(current / 'accepted.json')['binding']
    authority_path = Path(current_plan['start_authority'])
    authority = authority_path.read_bytes()
    history = {str(path.relative_to(current)): (path.read_bytes(), path.stat().st_mtime_ns)
               for path in current.rglob('*') if path.is_file()}
    install_collector_sources(Path(plan['baseline']), mandatory=True)
    variant = replace.admission.MANDATORY_COLLECTOR_BASELINE
    with pytest.raises(ValueError, match='SOURCE_PIN'):
        replace.Replacement(current).validate()

    actions = []
    original_call = channel.call

    def read_only_call(action, payload=None):
        actions.append(action)
        assert action == 'observe' and payload is None
        return original_call(action, payload)

    def mutation_forbidden(*args, **kwargs):
        pytest.fail('read-only observer attempted a write-capable recovery operation')

    with monkeypatch.context() as readonly:
        readonly.setattr(channel, 'call', read_only_call)
        readonly.setattr(resume.Resume, 'run', mutation_forbidden)
        for name in ('record', 'attest', 'terminal_failure'):
            readonly.setattr(replace.Replacement, name, mutation_forbidden)
        for repetition in range(2):
            observed = observer.observe(current, channel, baseline_variant=variant)
            assert observed['result'] == 'ACCEPTED_SUPPORT_READ_ONLY_NORMAL'
            assert observed['binding'] == binding
        assert actions == ['observe', 'observe']
        actions.clear()
        readonly.setattr(observer.socket, 'socket', mutation_forbidden)
        with pytest.raises(ValueError, match='BASELINE_VARIANT'):
            observer.observe(current, channel, baseline_variant='unknown')
        target = Path(plan['baseline']) / 'provisioning/owner_capture.py'
        raw = target.read_bytes()
        for damage in ('changed', 'missing', 'extra'):
            extra = target.parent / 'unreviewed.py'
            if damage == 'changed':
                target.write_bytes(raw + b'\n')
            elif damage == 'missing':
                target.unlink()
            else:
                extra.write_text('unreviewed = True\n')
            with pytest.raises(ValueError, match='SOURCE_'):
                observer.observe(current, channel, baseline_variant=variant)
            target.write_bytes(raw)
            extra.unlink(missing_ok=True)
        assert actions == []
    assert authority_path.read_bytes() == authority
    assert {str(path.relative_to(current)): (path.read_bytes(), path.stat().st_mtime_ns)
            for path in current.rglob('*') if path.is_file()} == history
    assert notice_snapshot(data, binding['pid']) == before
    with pytest.raises(ValueError, match='SERVICE_NOT_EMPTY'):
        resume.prepare(current, tmp_path / 'forbidden-live', data / 'forbidden-live', baseline_variant=variant)
    assert not (tmp_path / 'forbidden-live').exists()

    controller = stopped_support.StoppedSupport(current, tmp_path / 'mandatory-stopped', channel,
                                                baseline_variant=variant)
    assert controller.stop() == 'SUPPORT_STOPPED_HISTORY_UNSETTLED'
    with pytest.raises(GateError, match='UNSETTLED_OPERATION'):
        with Gate(plan['gate']).drain(.1):
            pytest.fail('mandatory baseline must not settle historical markers')
    receipt = controller.capture()
    assert receipt['reader']['result'] == 'SUPPORT_COMPONENT_BYTES_VERIFIED_NOT_FLEET_BACKUP'
    assert controller.capture() == receipt
    with pytest.raises(ValueError, match='STOPPED_OPERATION_BINDING'):
        stopped_support.StoppedSupport(current, controller.root, channel)
    assert authority_path.read_bytes() == authority
    assert all((current / name).read_bytes() == value[0] for name, value in history.items())
    if previous_boot:
        accepted = read(current / 'accepted.json')
        accepted['binding']['boot'] = '11111111-1111-1111-1111-111111111111'
        (current / 'accepted.json').write_text(json.dumps(accepted))
        opened = read(current / 'handoff-open.json')
        opened['candidate_binding'] = accepted['binding']
        (current / 'handoff-open.json').write_text(json.dumps(opened))
        value = read(authority_path)
        value['binding'] = accepted['binding']
        authority_path.write_text(json.dumps(value))
    retained = {name: (current / name).read_bytes() for name in history}
    authority = authority_path.read_bytes()
    pending = {path.name: path.read_bytes() for path in (Path(plan['gate']) / 'pending').iterdir()}
    newer = tmp_path / 'mandatory-forward'
    stage_generation(current, newer, data / 'mandatory-forward', mailbox, channel.call('observe'), monkeypatch,
                     baseline_variant=variant)
    proof = read(newer / 'predecessor.json')['absence']
    assert proof['reason'] == ('BOOT_CHANGED' if previous_boot else 'CLEAN_UNIT_EXIT')
    assert proof['baseline_transition']['variant'] == variant
    assert resume.Resume(newer, channel).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    assert observer.observe(newer, channel)['baseline_variant'] == variant
    assert notice_snapshot(data, int(manager.state()['MainPID'])) == before
    assert authority_path.read_bytes() == authority
    assert all((current / name).read_bytes() == value for name, value in retained.items())
    assert all((Path(plan['gate']) / 'pending' / name).read_bytes() == raw for name, raw in pending.items())
    assert Path(plan['start_authority']).read_bytes() == old_authority
    assert all((root / name).read_bytes() == value for name, value in old_history.items())


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('boundary', ['install-intent', 'candidate-binding-intent', 'accepted', 'resume-request'])
def test_interrupted_controller_resumes_the_same_operation(paired, monkeypatch, boundary):
    manager, plan, root, data, mailbox = paired
    newer, channel, before, authority, history = prepared(paired, monkeypatch)
    record = replace.Replacement.record

    def interrupted(self, name, **values):
        record(self, name, **values)
        if self.root == newer and name == boundary:
            raise ControllerInterrupted()

    with monkeypatch.context() as fault:
        fault.setattr(replace.Replacement, 'record', interrupted)
        with pytest.raises(ControllerInterrupted):
            resume.Resume(newer, channel).run()
    assert resume.Resume(newer, channel).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    assert notice_snapshot(data, int(manager.state()['MainPID'])) == before
    assert Path(plan['start_authority']).read_bytes() == authority


@pytest.mark.parametrize('service', [True], indirect=True)
def test_expired_unadmitted_start_is_not_silently_restarted(paired, monkeypatch):
    manager, plan, root, data, mailbox = paired
    newer, channel, before, authority, history = prepared(paired, monkeypatch)
    record = replace.Replacement.record

    def interrupted(self, name, **values):
        record(self, name, **values)
        if self.root == newer and name == 'candidate-binding-intent':
            raise ControllerInterrupted()

    with monkeypatch.context() as fault:
        fault.setattr(replace.Replacement, 'record', interrupted)
        with pytest.raises(ControllerInterrupted):
            resume.Resume(newer, channel).run()
    wait_for(lambda: manager.state()['MainPID'] == '0', seconds=10)
    diagnostic = read(next((data / 'resume/refusals').iterdir()))
    assert diagnostic['phase'] == 'authority' and diagnostic['reason'] == 'START_AUTHORITY_MISSING'
    with pytest.raises(ValueError, match='RESUME_ATTEMPT_ENDED'):
        resume.Resume(newer, channel).run()
    assert manager.state()['MainPID'] == '0'
    assert mailbox.startup.observe()['fence']['opening_invalidated']
    saved = next((data / 'resume/refusals').iterdir()).read_bytes()
    next_root = newer.with_name(newer.name + '-retry')
    stage_generation(newer, next_root, data / 'retry', mailbox, channel.call('observe'), monkeypatch)
    assert resume.Resume(next_root, Channel(mailbox)).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    assert notice_snapshot(data, int(manager.state()['MainPID'])) == before
    assert next((data / 'resume/refusals').iterdir()).read_bytes() == saved
    assert Path(plan['start_authority']).read_bytes() == authority


@pytest.mark.parametrize('service', [True], indirect=True)
def test_terminal_predecessor_is_never_retried_or_rewritten(paired, monkeypatch):
    manager, plan, root, data, mailbox = paired
    newer, channel, before, authority, history = prepared(paired, monkeypatch)
    terminal = newer / 'terminal-failure.json'
    replace.admission.write(terminal, dict(reason='SYNTHETIC_TERMINAL', capture_permitted=False))
    retained = terminal.read_bytes()
    for _attempt in range(2):
        with pytest.raises(ValueError, match='RESUME_TERMINAL_FAILURE'):
            resume.Resume(newer, channel).run()
        assert terminal.read_bytes() == retained and manager.state()['MainPID'] == '0'
        assert not (newer / 'candidate-start-intent.json').exists()
    assert mailbox.startup.observe()['fence']['opening_invalidated']


@pytest.mark.parametrize('service', [True], indirect=True)
def test_declared_empty_markers_are_retained_and_never_block_recovery(paired, monkeypatch):
    manager, plan, root, data, mailbox = paired
    pending = Path(plan['gate']) / 'pending'
    names = [secrets.token_hex(16) for _ in range(2)]
    # The same volume of ordinary markers as the installed gate that needed this recovery.
    ordinary = [secrets.token_hex(16) for _ in range(2400)]

    def interrupted_gate(previous, newer, participant):
        for name in ordinary:
            (pending / name).write_bytes(replace.MARKER)
            (pending / name).chmod(0o600)
        for name in names:
            (pending / name).touch(mode=0o600)
        for declared in (0, 1, 3):
            with pytest.raises(ValueError, match='EMPTY_MARKERS_UNDECLARED'):
                resume.prepare(previous, newer, participant, empty_markers=declared)
        assert not newer.exists() and not participant.exists()

    newer, channel, before, authority, history = prepared(paired, monkeypatch, before_stage=interrupted_gate, empty_markers=2)
    recorded = read(newer / 'plan.json')
    assert set(recorded['empty_pending']) == set(names) and set(names + ordinary) <= set(recorded['pending'])
    assert resume.Resume(newer, channel).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    assert notice_snapshot(data, int(manager.state()['MainPID'])) == before
    assert all((pending / name).stat().st_size == 0 for name in names)
    assert all((pending / name).read_bytes() == replace.MARKER for name in ordinary)
    current = replace.Replacement(newer)
    current.validate()
    # A retained empty marker may not be filled in, replaced or removed later.
    path, info = pending / names[0], (pending / names[0]).stat()
    path.write_bytes(replace.MARKER)
    with pytest.raises(ValueError, match='EMPTY_MARKER_SHAPE'):
        current.validate()
    path.write_bytes(b'')
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
    current.validate()
    other = path.with_name(secrets.token_hex(16))
    other.touch(mode=0o600)
    os.utime(other, ns=(info.st_atime_ns, info.st_mtime_ns))
    other.replace(path)
    with pytest.raises(ValueError, match='LEGACY_UNCERTAINTY_LOST'):
        current.validate()
    path.unlink()
    with pytest.raises(FileNotFoundError):
        current.validate()


def test_marker_with_foreign_content_is_refused_before_any_effect(tmp_path):
    pending = tmp_path / 'pending'
    pending.mkdir()
    (pending / ('a' * 32)).write_bytes(b'partial')
    previous = type('Previous', (), {'plan': dict(gate=str(tmp_path), uid=os.getuid())})()
    with pytest.raises(ValueError, match='MARKER_CONTENT'):
        resume.retained_markers(previous, 0)
