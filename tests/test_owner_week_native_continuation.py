"""Real disposable process death; filesystem semantics, not native-systemd PASS."""

from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


class FileAcceptance:
    source_sha256 = core.digest(Path(__file__).read_bytes())

    def verify(self, command, intent, evidence, now):
        core.require(evidence['scope'] == 'OFFLINE_DISPOSABLE_FILES_ONLY' and
                     evidence['intent_sha256'] == contract.sha(intent) and
                     evidence['path'] == command.paths[0] and evidence['regular'] is True and
                     evidence['uid'] == os.geteuid() and evidence['mode'] == 0o600 and
                     evidence['links'] == 1 and evidence['inode'] > 0 and
                     evidence['sha256'] == core.digest(core.canonical(dict(operation=intent['operation'],
                         index=intent['index'], command_sha256=contract.sha(asdict(command))))) and
                     intent['recorded_at'] <= evidence['observed_at'] <= now, 'FILE_SEMANTICS_UNKNOWN')
        return evidence


def store(root, *, commands_count=2):
    candidate = contract.FrozenDocument.freeze(dict(operation='native-continuation-offline-fixture'))
    admission = contract.FrozenDocument.freeze(dict(scope=contract.SCOPE, expires_at=220))
    commands = [primitives.Command('STAGE_NEW_ROUTE', 'effect-' + str(index), 'LOCAL_DISPOSABLE',
        'filesystem-fixture', (), (str(root.parent / ('effect-' + str(index))),), True, '1' * 64)
        for index in range(commands_count)]
    intent = dict(operation=candidate.value['operation'], plan_sha256=candidate.sha256,
        admission_sha256=admission.sha256, stage='STAGE_NEW_ROUTE', recorded_at=100)
    return backend.DurableDispatch(root, candidate, admission, commands,
                                   acceptance=FileAcceptance(), stage_intent=intent)


def effect(dispatch, index):
    command = dispatch.commands[index]
    path = Path(command.paths[0])
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(core.canonical(dict(operation=dispatch.operation, index=index,
                                        command_sha256=contract.sha(asdict(command)))))
        stream.flush()
        os.fsync(stream.fileno())
    return {'transport_ack': True}


def observe(dispatch, index, now=101):
    path = Path(dispatch.commands[index].paths[0])
    metadata = path.lstat()
    return dict(scope='OFFLINE_DISPOSABLE_FILES_ONLY',
        intent_sha256=contract.sha(dispatch.inspect()['intents'][index]), path=str(path),
        regular=path.is_file() and not path.is_symlink(), uid=metadata.st_uid, mode=metadata.st_mode & 0o777,
        links=metadata.st_nlink, inode=metadata.st_ino, sha256=core.digest(path.read_bytes()), observed_at=now)


def boundary(index, now):
    core.require(100 <= now < 220, 'ORIGINAL_DEADLINE_EXPIRED')


def resume(dispatch, now=101):
    return dispatch.continue_commands(
        [lambda index=index: effect(dispatch, index) for index in range(len(dispatch.commands))],
        lambda index: observe(dispatch, index, now), boundary, lambda: now)


@pytest.fixture
def dispatch(tmp_path):
    root = tmp_path / 'ledger'
    root.mkdir(mode=0o700)
    return store(root)


CHILD = r'''
import os, sys
from pathlib import Path
sys.path[:0] = [sys.argv[1], str(Path(sys.argv[1])/'tests')]
from test_owner_week_native_continuation import store, effect, observe, boundary
from scripts import owner_week_successor as core
sys.addaudithook(core.no_external_effects)
dispatch = store(Path(sys.argv[2]))
mode = sys.argv[3]
if mode == 'accepted-callback':
    dispatch.continue_commands([lambda index=index: effect(dispatch,index) for index in range(2)],
        lambda index: observe(dispatch,index), boundary, lambda:101, accepted=lambda index:os._exit(43))
with dispatch.executing():
    intent = dispatch.begin(0, 100)
    if mode == 'intent': os._exit(37)
    response = effect(dispatch, 0)
    if mode == 'effect-before-ack': os._exit(38)
    dispatch.finish(intent, response, observe(dispatch, 0))
    if mode == 'command-before-acceptance': os._exit(39)
    dispatch.resolve_locked(0, observe(dispatch, 0), 101)
    if mode == 'first-subcommand': os._exit(40)
    dispatch.invoke_locked(1, lambda: effect(dispatch, 1), lambda: observe(dispatch, 1), 101)
    dispatch.resolve_locked(1, observe(dispatch, 1), 101)
    os._exit(41)
'''


def child_command(dispatch, mode):
    return [sys.executable, '-I', '-B', '-c', CHILD, str(Path(__file__).resolve().parents[1]),
            str(dispatch.store.root), mode]


def child_environment():
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    environment.pop('SSH_AUTH_SOCK', None)
    return environment


@pytest.mark.parametrize('point,code', [('effect-before-ack', 38), ('command-before-acceptance', 39),
                                      ('first-subcommand', 40), ('all-before-stage-terminal', 41),
                                      ('accepted-callback', 43)])
def test_real_process_recovery_never_replays_applied_command(dispatch, point, code):
    result = subprocess.run(child_command(dispatch, point), env=child_environment(), capture_output=True, timeout=15)
    assert result.returncode == code, result.stderr.decode()
    originals = {path.name: path.read_bytes() for path in dispatch.store.root.glob('*.json')}
    restarted = store(dispatch.store.root)
    outcome = resume(restarted)
    assert outcome['substantive_acceptance'] is True
    assert outcome['dispatch']['effective'] == ['APPLIED', 'APPLIED']
    assert len(outcome['dispatch']['intents']) == 2
    assert all((dispatch.store.root / name).read_bytes() == raw for name, raw in originals.items())
    before = {path.name: path.read_bytes() for path in dispatch.store.root.glob('*.json')}
    assert resume(store(dispatch.store.root))['substantive_acceptance'] is True
    assert before == {path.name: path.read_bytes() for path in dispatch.store.root.glob('*.json')}


def test_missing_effect_after_process_death_is_unknown_not_replayed(dispatch):
    result = subprocess.run(child_command(dispatch, 'intent'), env=child_environment(), timeout=15)
    assert result.returncode == 37
    outcome = resume(store(dispatch.store.root))
    assert outcome['dispatch']['effective'] == ['UNKNOWN']
    assert outcome['substantive_acceptance'] is False
    assert not list(dispatch.store.root.parent.glob('effect-*'))
    assert outcome['rollback'] is False


def test_original_unknown_result_is_immutable_after_resolution(dispatch):
    intent = dispatch.begin(0, 100)
    effect(dispatch, 0)
    original = dispatch.finish(intent, None, None, dict(reason='LOST_ACK'))
    path = dispatch.store.root / dispatch.record_name(0, 'result')
    raw = path.read_bytes()
    accepted = dispatch.resolve(0, observe(dispatch, 0), 101)
    assert accepted['evaluation']['outcome'] == 'APPLIED'
    assert original['effect_outcome'] == 'UNKNOWN' and original['outcome'] == 'UNKNOWN'
    assert path.read_bytes() == raw
    assert dispatch.inspect()['effective'] == ['APPLIED']


def test_late_resolution_does_not_extend_original_deadline(dispatch):
    dispatch.begin(0, 100)
    effect(dispatch, 0)
    with pytest.raises(core.Rejected, match='ORIGINAL_DEADLINE_EXPIRED'):
        resume(store(dispatch.store.root), now=221)
    state = dispatch.inspect()
    assert state['effective'] == ['APPLIED']
    assert len(state['intents']) == 1
    assert not Path(dispatch.commands[1].paths[0]).exists()


def test_confirmed_last_command_after_deadline_is_readback_only(dispatch):
    result = subprocess.run(child_command(dispatch, 'all-before-stage-terminal'),
                            env=child_environment(), timeout=15)
    assert result.returncode == 41
    assert resume(store(dispatch.store.root), now=221)['substantive_acceptance'] is True


@pytest.mark.parametrize('change', ['hash', 'target', 'intent', 'admission', 'source', 'time', 'missing', 'foreign'])
def test_invalid_resolution_never_opens_next_command(dispatch, change):
    dispatch.begin(0, 100)
    effect(dispatch, 0)
    dispatch.resolve(0, observe(dispatch, 0), 101)
    path = dispatch.store.root / dispatch.resolution_name(0, 0)
    record = json.loads(path.read_bytes())
    if change == 'hash': record['evidence_sha256'] = 'f' * 64
    elif change == 'target': record['command']['target'] = 'PRODUCTION'
    elif change == 'intent': record['intent_sha256'] = 'f' * 64
    elif change == 'admission': record['admission_sha256'] = 'f' * 64
    elif change == 'source': record['acceptance_source_sha256'] = 'f' * 64
    elif change == 'time': record['recorded_at'] = 99
    elif change == 'missing': del record['evidence']['inode']
    elif change == 'foreign': record['evidence']['uid'] = os.geteuid() + 1
    path.write_bytes(core.canonical(record))
    with pytest.raises(core.Rejected, match='COMMAND_CHAIN_UNKNOWN_NO_REPLAY'):
        resume(store(dispatch.store.root))
    assert not Path(dispatch.commands[1].paths[0]).exists()


def test_contradictory_later_observation_remains_unknown(dispatch):
    dispatch.begin(0, 100)
    effect(dispatch, 0)
    dispatch.resolve(0, observe(dispatch, 0), 101)
    first = (dispatch.store.root / dispatch.resolution_name(0, 0)).read_bytes()
    Path(dispatch.commands[0].paths[0]).write_bytes(b'foreign')
    result = dispatch.resolve(0, observe(dispatch, 0, 102), 102)
    assert result['evaluation']['outcome'] == 'UNKNOWN'
    assert dispatch.inspect()['effective'] == ['UNKNOWN']
    assert (dispatch.store.root / dispatch.resolution_name(0, 0)).read_bytes() == first
    assert resume(dispatch, now=103)['substantive_acceptance'] is False


def test_execution_lock_excludes_competing_process_and_resolution(dispatch):
    with dispatch.executing():
        result = subprocess.run(child_command(dispatch, 'effect-before-ack'),
                                env=child_environment(), capture_output=True, timeout=15)
        assert result.returncode != 0
        assert not dispatch.inspect()['intents']
        with pytest.raises(BlockingIOError):
            store(dispatch.store.root).resolve(0, {}, 101)
    assert resume(dispatch)['substantive_acceptance'] is True


def test_changed_stage_binding_cannot_adopt_existing_commands(dispatch):
    resume(dispatch)
    other = store(dispatch.store.root)
    other.stage_intent = dict(other.stage_intent, recorded_at=99)
    assert other.inspect()['unknown']
    assert not other.recovery()['substantive_acceptance']


def test_changed_validator_source_requires_new_qualification(dispatch):
    resume(dispatch)
    other = store(dispatch.store.root)
    other.acceptance.source_sha256 = 'f' * 64
    assert other.inspect()['unknown']
    assert not other.recovery()['substantive_acceptance']


@pytest.mark.parametrize('with_result', [False, True])
def test_original_dispatch_format_can_be_resolved_without_rewriting_history(dispatch, with_result):
    original = backend.DurableDispatch(dispatch.store.root, dispatch.candidate, dispatch.admission, dispatch.commands)
    intent = original.begin(0, 100)
    effect(original, 0)
    if with_result:
        original.finish(intent, None, None, dict(reason='LOST_ACK'))
    retained = {path.name: path.read_bytes() for path in dispatch.store.root.glob('*.json')}
    result = resume(dispatch)
    assert result['substantive_acceptance'] is True
    assert all((dispatch.store.root / name).read_bytes() == raw for name, raw in retained.items())
    assert result['dispatch']['resolutions'][0]['intent_sha256'] == contract.sha(intent)
    assert result['dispatch']['resolutions'][0]['stage_intent_sha256'] == contract.sha(dispatch.stage_intent)


def test_original_command_before_current_stage_intent_cannot_be_adopted(dispatch):
    original = backend.DurableDispatch(dispatch.store.root, dispatch.candidate, dispatch.admission, dispatch.commands)
    original.begin(0, 99)
    effect(original, 0)
    assert dispatch.inspect()['unknown']
    with pytest.raises(core.Rejected, match='COMMAND_CHAIN_UNKNOWN_NO_REPLAY'):
        resume(dispatch)
