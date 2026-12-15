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


CHILD = r'''
import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
sys.addaudithook(core.no_external_effects)
root, mode = Path(sys.argv[2]), sys.argv[3]
candidate = contract.FrozenDocument.freeze(dict(operation='source-only-process'))
admission = contract.FrozenDocument.freeze(dict(scope=contract.SCOPE))
commands = [primitives.Command('STAGE_NEW_ROUTE', 'fixture-write', 'LOCAL_DISPOSABLE', 'filesystem-fixture', (), (), True, '1'*64)]
dispatch = backend.DurableDispatch(root, candidate, admission, commands)
intent = dispatch.begin(0, 100)
if mode == 'after_intent':
    os._exit(37)
with open(root.parent/'effect', 'xb') as stream:
    stream.write(b'own fixture effect')
    stream.flush()
    os.fsync(stream.fileno())
if mode == 'after_effect':
    os._exit(38)
if mode == 'during_terminal':
    original = dispatch.store.write
    def die(directory, name, value):
        marker = os.open(name+'.pending', os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600, dir_fd=directory)
        os.fsync(marker)
        os.fsync(directory)
        os._exit(39)
    dispatch.store.write = die
dispatch.finish(intent, {'ack': True}, {'applied': True})
'''


def store(root):
    candidate = contract.FrozenDocument.freeze(dict(operation='source-only-process'))
    admission = contract.FrozenDocument.freeze(dict(scope=contract.SCOPE))
    commands = [primitives.Command('STAGE_NEW_ROUTE', 'fixture-write', 'LOCAL_DISPOSABLE', 'filesystem-fixture', (), (), True, '1' * 64)]
    return backend.DurableDispatch(root, candidate, admission, commands)


@pytest.mark.parametrize('point,code,applied', [('after_intent', 37, False),
    ('after_effect', 38, True), ('during_terminal', 39, True), ('completed', 0, True)])
def test_real_process_exit_intent_effect_and_terminal(tmp_path, point, code, applied):
    root = tmp_path / 'ledger'
    root.mkdir(mode=0o700)
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    environment.pop('SSH_AUTH_SOCK', None)
    result = subprocess.run([sys.executable, '-I', '-B', '-c', CHILD,
        str(Path(__file__).resolve().parents[1]), str(root), point],
        env=environment, capture_output=True, timeout=15)
    assert result.returncode == code, result.stderr.decode()
    assert (tmp_path / 'effect').exists() is applied
    dispatch = store(root)
    state = dispatch.recovery()
    assert state['state'] == 'RECONCILIATION_REQUIRED'
    assert state['automatic_replay'] is False
    with pytest.raises(core.Rejected):
        dispatch.begin(0, 101)
    assert all(entry.stat().st_mode & 0o777 == 0o600 for entry in root.iterdir())


def test_competing_process_cannot_duplicate_effect(tmp_path):
    root = tmp_path / 'ledger'
    root.mkdir(mode=0o700)
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    environment.pop('SSH_AUTH_SOCK', None)
    command = [sys.executable, '-I', '-B', '-c', CHILD,
               str(Path(__file__).resolve().parents[1]), str(root), 'completed']
    running = [subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
               for _ in range(2)]
    try:
        for process in running:
            process.communicate(timeout=15)
    finally:
        for process in running:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=5)
    assert sorted(process.returncode for process in running) == [0, 1]
    assert (tmp_path / 'effect').read_bytes() == b'own fixture effect'
    assert len(store(root).inspect()['results']) == 1


@pytest.mark.parametrize('field', ['response', 'readback'])
def test_changed_saved_observation_cannot_continue(tmp_path, field):
    tmp_path.chmod(0o700)
    dispatch = store(tmp_path)
    dispatch.invoke(0, lambda: {'applied': True}, lambda: {'applied': True}, 100)
    target = tmp_path / dispatch.record_name(0, 'result')
    saved = json.loads(target.read_bytes())
    saved[field]['applied'] = False
    target.write_bytes(core.canonical(saved))
    assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'


def test_metadata_only_observation_is_never_service_acceptance(tmp_path):
    tmp_path.chmod(0o700)
    dispatch = store(tmp_path)
    result = dispatch.invoke(0, lambda: {'ack': True}, lambda: {'applied': False}, 100)
    assert result['substantive_acceptance'] is False
    assert dispatch.recovery()['substantive_acceptance'] is False


def test_observed_ack_cannot_authorize_the_next_native_effect(tmp_path):
    tmp_path.chmod(0o700)
    first = store(tmp_path)
    dispatch = backend.DurableDispatch(tmp_path, first.candidate, first.admission,
        [first.commands[0], replace(first.commands[0], name='second-effect')])
    calls = []
    dispatch.invoke(0, lambda: calls.append('first') or {'ack': True}, lambda: {'applied': True}, 100)
    with pytest.raises(core.Rejected, match='PRIOR_EFFECT_NOT_INDEPENDENTLY_ACCEPTED'):
        dispatch.invoke(1, lambda: calls.append('second') or {'ack': True}, lambda: {'applied': True}, 101)
    assert calls == ['first']


def test_metadata_ack_and_conflicting_readback_are_unknown(tmp_path):
    tmp_path.chmod(0o700)
    dispatch = store(tmp_path)
    result = dispatch.invoke(0, lambda: {'ack': True}, lambda: {'applied': False}, 100)
    assert result['effect_outcome'] == 'UNKNOWN'
    assert dispatch.recovery()['state'] == 'RECONCILIATION_REQUIRED'


def test_non_boolean_effect_classification_is_rejected(tmp_path):
    tmp_path.chmod(0o700)
    fixture = store(tmp_path)
    with pytest.raises(core.Rejected, match='COMMAND_BOOLEAN'):
        backend.DurableDispatch(tmp_path, fixture.candidate, fixture.admission,
                                [replace(fixture.commands[0], modifying=1)])


def test_dispatch_failure_remains_private_and_no_exception_payload(tmp_path):
    tmp_path.chmod(0o700)
    dispatch = store(tmp_path)
    def fail():
        raise RuntimeError('private user payload is not a structured reason')
    result = dispatch.invoke(0, fail, lambda: {'applied': False}, 100)
    assert result['failure']['reason'] == 'RuntimeError'
    assert b'private user payload' not in (tmp_path / dispatch.record_name(0, 'result')).read_bytes()


def test_worktree_snapshot_does_not_weaken_executable_metadata_guard(tmp_path):
    source = tmp_path / 'worktree.py'
    source.write_bytes(b'pass\n')
    source.chmod(0o664)
    assert backend.snapshot_source(source) == b'pass\n'
    with pytest.raises(core.Rejected, match='FILE_METADATA'):
        core.read_bound(source, core.binding(source))


@pytest.mark.parametrize('kind', ['symlink', 'hardlink', 'directory', 'oversize'])
def test_source_snapshot_rejects_nonregular_or_aliased_input(tmp_path, kind):
    source = tmp_path / 'source.py'
    original = tmp_path / 'original'
    original.write_bytes(b'pass\n')
    if kind == 'symlink':
        source.symlink_to(original)
    elif kind == 'hardlink':
        os.link(original, source)
    elif kind == 'directory':
        source.mkdir()
    else:
        with source.open('wb') as stream:
            stream.truncate((2 << 20) + 1)
    with pytest.raises((core.Rejected, OSError)):
        backend.snapshot_source(source)


@pytest.mark.parametrize('kind', ['review', 'wrong_trust', 'apply_flag', 'public_root'])
def test_real_cli_is_offline_only(tmp_path, kind):
    keys = ('FC_WEEK_SUCCESSOR_TRUST', 'FC_WEEK_SUCCESSOR_TOOLS', 'FC_WEEK_SUCCESSOR_INVENTORY')
    if not all(os.environ.get(key) for key in keys):
        pytest.skip('Retained private source inputs required')
    login = Path(os.environ.get('FC_WEEK_SUCCESSOR_LOGIN_SOURCE',
        str(Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py')))
    if not login.is_file():
        pytest.skip('Retained accepted login source required')
    root = tmp_path / 'review'
    root.mkdir(mode=0o700 if kind != 'public_root' else 0o755)
    if kind == 'public_root':
        root.chmod(0o755)
    trust = json.loads(Path(os.environ[keys[0]]).read_bytes())
    command = [sys.executable, '-B', '-m', 'scripts.owner_week_production_backend',
        '--trust', os.environ[keys[0]], '--trust-sha256', '1' * 64 if kind == 'wrong_trust' else contract.sha(trust),
        '--inventory', os.environ[keys[2]], '--tools', os.environ[keys[1]], '--login-source', str(login),
        '--output', str(root), '--operation', 'source-backend-command-review-test', '--nl1-port', '50212', '--nl2-port', '50196']
    if kind == 'apply_flag':
        command.append('--apply')
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    environment.pop('SSH_AUTH_SOCK', None)
    result = subprocess.run(command, env=environment, capture_output=True, timeout=20,
                            cwd=Path(__file__).resolve().parents[1])
    assert result.returncode == (0 if kind == 'review' else 2 if kind == 'apply_flag' else 1), result.stderr.decode()
    if kind == 'review':
        summary = json.loads(result.stdout)
        assert summary['status'] == 'NOT_READY'
        assert summary['production_connections'] == summary['production_mutations'] == 0
        saved = json.loads((root / 'review.json').read_bytes())
        assert saved['execution_authorization'] == 'NONE'
        assert saved['fresh_live_inventory'] is False
        assert saved['command_status'] == 'DIAGNOSTIC_RECIPES_NOT_AN_APPLICABLE_PLAN'
        assert saved['sources'] == backend.source_manifest()
        assert 'owner_week_command_acceptance.py' in saved['sources']
        assert 'owner_week_generation.py' in saved['sources']
        assert saved['source_custody'] == 'WORKTREE_SNAPSHOT_NOT_EXECUTION_AUTHORIZATION'
        before = (root / 'review.json').read_bytes()
        repeated = subprocess.run(command, env=environment, capture_output=True, timeout=20,
                                  cwd=Path(__file__).resolve().parents[1])
        assert repeated.returncode == 1
        assert json.loads(repeated.stdout)['reason'] == 'REVIEW_ALREADY_ATTEMPTED'
        assert (root / 'review.json').read_bytes() == before
    else:
        assert not list(root.iterdir())
from dataclasses import replace
