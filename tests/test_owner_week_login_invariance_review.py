import ast
from copy import deepcopy
import json
import os
from pathlib import Path
import select
import subprocess
import sys

import pytest

from scripts import owner_week_login_invariance_review as review
from scripts import owner_week_login_systemd_probe as probe


@pytest.fixture
def captured():
    return json.loads((Path(__file__).parent / 'fixtures/owner_login_systemd_259.json').read_text())['input']


def rebound(value):
    value['observed_digests'] = [review.digest(value[name]) for name in ('before', 'after')]
    return value


def test_actual_raw_reset_with_typed_command_and_lifetime_preserved(captured):
    before, after = [captured[name]['observation'] for name in ('before', 'after')]
    assert before['unit']['ExecStart'] != after['unit']['ExecStart']
    assert before['typed_extended']['data'][0][:3] == after['typed_extended']['data'][0][:3]
    assert after['typed_extended']['data'][0][3:] == [0] * 7
    result = review.review_invariance(**captured)
    assert result == dict(verdict='REVIEW_ONLY_OWNER_INVARIANT', runtime_accounting_reset=True,
                          full_r2_acceptance=False, production_admission=False)


@pytest.mark.parametrize('field', ['executable', 'argv', 'flags'])
def test_real_command_changes_refused_even_with_new_readback_digest(captured, field):
    value = captured['after']['observation']
    legacy, extended = value['typed_start']['data'][0], value['typed_extended']['data'][0]
    if field == 'executable':
        legacy[0] = extended[0] = '/usr/bin/foreign'
    elif field == 'argv':
        legacy[1].append('--foreign')
        extended[1].append('--foreign')
    else:
        extended[2].append('ignore-failure')
        legacy[2] = True
    value['typed_confirm'] = deepcopy(value['typed_extended'])
    with pytest.raises(RuntimeError, match='EFFECTIVE_COMMAND_CHANGED'):
        review.review_invariance(**rebound(captured))


@pytest.mark.parametrize('file', ['source', 'config', 'unit'])
@pytest.mark.parametrize('field', ['sha256', 'inode', 'mode'])
def test_resource_changes_refused(captured, file, field):
    captured['after']['observation']['files'][file][field] = 'foreign'
    with pytest.raises(RuntimeError, match='SOURCE_CONFIG_UNIT_CHANGED'):
        review.review_invariance(**rebound(captured))


@pytest.mark.parametrize('field', ['InvocationID', 'MainPID', 'FragmentPath', 'DropInPaths',
                                 'ExecMainStartTimestampMonotonic'])
def test_unit_identity_changes_refused(captured, field):
    value = captured['after']['observation']
    value['unit'][field] = value['unit_confirm'][field] = 'foreign'
    with pytest.raises(RuntimeError, match='UNIT_OR_INVOCATION_CHANGED'):
        review.review_invariance(**rebound(captured))


@pytest.mark.parametrize('field', ['pid', 'starttime', 'cgroup', 'executable', 'executable_sha256', 'uid'])
def test_process_changes_refused(captured, field):
    captured['after']['observation']['process'][field] = 'foreign'
    with pytest.raises(RuntimeError, match='PROCESS_IDENTITY_CHANGED'):
        review.review_invariance(**rebound(captured))


@pytest.mark.parametrize('field', ['operation', 'plan_sha256', 'target', 'config_sha256', 'expires_at'])
def test_foreign_scope_refused(captured, field):
    captured['after']['binding'][field] = 'foreign'
    with pytest.raises(RuntimeError, match='OPERATION_PLAN_TARGET'):
        review.review_invariance(**rebound(captured))


@pytest.mark.parametrize('fault', ['missing', 'stale', 'raw', 'typed', 'changed-during-read',
                                 'causal', 'digest', 'runtime-pid', 'dead', 'reader'])
def test_untrusted_or_contradictory_evidence_refused(captured, fault):
    value = captured['after']['observation']
    if fault == 'missing':
        del value['typed_extended']
    elif fault == 'stale':
        value['observed_at'] -= 60
    elif fault == 'raw':
        value['raw'] += '\nforeign'
    elif fault == 'typed':
        value['typed_start']['data'][0][2] = True
    elif fault == 'changed-during-read':
        value['typed_confirm']['data'][0][0] = '/foreign'
    elif fault == 'causal':
        value['started_monotonic_ns'] = 1
    elif fault == 'digest':
        captured['observed_digests'][1] = '0' * 64
    elif fault == 'runtime-pid':
        for key in ('typed_start', 'typed_extended', 'typed_confirm'):
            value[key]['data'][0][7] = 9999
    elif fault == 'dead':
        value['pidfd_alive_after'] = False
    elif fault == 'reader':
        value['reader_pid'] += 1
    if fault != 'digest':
        rebound(captured)
    with pytest.raises(RuntimeError, match='REVIEW_REFUSED'):
        review.review_invariance(**captured)


def test_expiry_not_replaced_by_monotonic_or_runtime_reset(captured):
    captured['now'] = captured['expected']['binding']['expires_at']
    with pytest.raises(RuntimeError, match='SCOPE_OR_EXPIRY'):
        review.review_invariance(**captured)


def test_contradictory_cgroup_even_in_expected_context(captured):
    captured['expected']['unit']['ControlGroup'] = '/foreign'
    for envelope in ('before', 'after'):
        for field in ('unit', 'unit_confirm'):
            captured[envelope]['observation'][field]['ControlGroup'] = '/foreign'
    with pytest.raises(RuntimeError, match='CGROUP_CONTRADICTION'):
        review.review_invariance(**rebound(captured))


@pytest.mark.parametrize('file', ['source', 'config'])
def test_resource_must_belong_to_effective_command(captured, file):
    captured['expected']['files'][file]['path'] = '/unrelated'
    for envelope in ('before', 'after'):
        captured[envelope]['observation']['files'][file]['path'] = '/unrelated'
    with pytest.raises(RuntimeError, match='COMMAND_FILE_BINDING'):
        review.review_invariance(**rebound(captured))


def test_real_pidfd_death_is_not_a_liveness_boolean(captured):
    process = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(20)'])
    descriptor = os.pidfd_open(process.pid)
    try:
        poller = select.poll()
        poller.register(descriptor, select.POLLIN)
        assert not poller.poll(0)
        process.terminate()
        process.wait(timeout=5)
        captured['lifetime']['readable'] = bool(poller.poll(1000))
        assert captured['lifetime']['readable']
        with pytest.raises(RuntimeError, match='PROCESS_LIFETIME'):
            review.review_invariance(**captured)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        os.close(descriptor)


def test_no_production_admission_or_runtime_entry(captured, tmp_path, monkeypatch):
    captured['expected']['scope'] = 'PRODUCTION'
    with pytest.raises(RuntimeError, match='NOT_PRODUCTION_ADMISSION'):
        review.review_invariance(**captured)
    monkeypatch.delenv('FC_LOGIN_SYSTEMD_DISPOSABLE', raising=False)
    with pytest.raises(RuntimeError, match='DISPOSABLE_CONTAINER_REQUIRED'):
        probe.run(tmp_path, tmp_path / 'not-a-helper')


def test_frozen_tuple_has_digest_gate(tmp_path):
    source = tmp_path / 'changed.py'
    source.write_text('def install(): pass\n')
    with pytest.raises(RuntimeError, match='FROZEN_INSTALLER_SOURCE_CHANGED'):
        probe.installer_commands(source, 'test.service')


def test_review_candidate_not_imported_by_execution_paths():
    root = Path(__file__).parents[1] / 'scripts'
    names = ('owner_week_login_adapter.py', 'owner_week_command_acceptance.py',
             'owner_week_backend_primitives.py', 'owner_week_production_backend.py')
    for name in names:
        source = (root / name).read_text()
        ast.parse(source)
        assert 'owner_week_login_invariance_review' not in source
        assert 'owner_week_login_systemd_probe' not in source
