from copy import deepcopy
import json
from pathlib import Path

import pytest

from scripts import owner_week_login_contract as contract
from scripts import owner_week_login_contract_adapter as adapter
from scripts import owner_week_login_invariance_review as old


@pytest.fixture
def captured():
    value = json.loads((Path(__file__).parent / 'fixtures/owner_login_systemd_259.json').read_text())['input']
    return value


def arguments(captured, duration=8):
    before = deepcopy(captured['before']['observation'])
    after = deepcopy(captured['after']['observation'])
    for value in (before, after):
        value['unit'].update(contract.SEMANTICS)
        value['unit_confirm'] = deepcopy(value['unit'])
        value['command_executable'] = dict(path=value['process']['executable'], sha256=value['process']['executable_sha256'])
        value['command_executable_confirm'] = deepcopy(value['command_executable'])
    action = before['finished_monotonic_ns'] + 1000
    after['started_monotonic_ns'] = action + duration * 1_000_000_000
    after['finished_monotonic_ns'] = after['started_monotonic_ns'] + 1000
    after['observed_at'] = before['observed_at'] + duration
    expected = dict(schema=contract.SCHEMA, binding=captured['expected']['binding'], boot_id=before['boot_id'],
        action_wall=before['observed_at'] + 0.001, unit=deepcopy(before['unit']),
        command_executable=deepcopy(before['command_executable']),
        process=deepcopy(before['process']), files=deepcopy(before['files']), command=old.command_record(before)[0])
    return dict(expected=expected, before=before, current=after, action_ns=action,
        collect_ns=before['started_monotonic_ns'] - 1000, now_ns=after['finished_monotonic_ns'] + 1000,
        now_wall=after['observed_at'] + 0.001)


@pytest.mark.parametrize('field,value', [('Restart', 'always'), ('UMask', '0000')])
def test_red_original_review_accepted_semantic_change(captured, field, value):
    captured['after']['observation']['unit'][field] = value
    captured['after']['observation']['unit_confirm'][field] = value
    captured['observed_digests'] = [old.digest(captured[name]) for name in ('before', 'after')]
    assert old.review_invariance(**captured)['verdict'] == 'REVIEW_ONLY_OWNER_INVARIANT'


def test_red_original_review_rejects_long_unchanged_lifetime(captured):
    captured['now'] += 8
    with pytest.raises(RuntimeError, match='STALE_OBSERVATION'):
        old.review_invariance(**captured)


def test_baseline_fresh_at_action_not_at_install_end(captured):
    result = contract.validate(**arguments(captured, 8))
    assert result['accounting_reset'] and result['production_admission'] is False


@pytest.mark.parametrize('field', list(contract.SEMANTICS))
def test_exact_effective_semantics_and_no_dropins(captured, field):
    values = arguments(captured)
    values['current']['unit'][field] = 'foreign'
    values['current']['unit_confirm'][field] = 'foreign'
    with pytest.raises(RuntimeError, match='EFFECTIVE_UNIT_SEMANTICS'):
        contract.validate(**values)


@pytest.mark.parametrize('category,field', [('process', name) for name in contract.IDENTITY] +
                         [('unit', name) for name in ('InvocationID', 'MainPID', 'FragmentPath')])
def test_identity_changes(captured, category, field):
    values = arguments(captured)
    values['current'][category][field] = 'foreign'
    if category == 'unit':
        values['current']['unit_confirm'][field] = 'foreign'
    with pytest.raises((RuntimeError, ValueError)):
        contract.validate(**values)


@pytest.mark.parametrize('name', ['source', 'config', 'unit'])
@pytest.mark.parametrize('field', ['path', 'sha256', 'mode', 'inode'])
def test_file_bindings(captured, name, field):
    values = arguments(captured)
    values['current']['files'][name][field] = 'foreign'
    with pytest.raises(RuntimeError, match='FILES_CHANGED'):
        contract.validate(**values)


@pytest.mark.parametrize('field', [0, 1, 2, 7, 8, 9])
def test_typed_command_flags_or_contradictory_accounting(captured, field):
    values = arguments(captured)
    current = values['current']
    for name in ('typed_start', 'typed_extended', 'typed_confirm'):
        current[name]['data'][0][field] = '/foreign' if field == 0 else ['foreign'] if field in (1, 2) else 123
    with pytest.raises(RuntimeError):
        contract.validate(**values)


@pytest.mark.parametrize('fault', ['old-baseline', 'future-baseline', 'old-final', 'future-final',
                                 'deadline', 'expiry', 'boot', 'dead', 'lost-confirmation'])
def test_time_lifetime_and_confirmation(captured, fault):
    values = arguments(captured)
    if fault == 'old-baseline': values['action_ns'] += 6_000_000_000
    elif fault == 'future-baseline': values['before']['observed_at'] += 6
    elif fault == 'old-final': values['current']['observed_at'] -= 6
    elif fault == 'future-final': values['current']['observed_at'] += 6
    elif fault == 'deadline': values['collect_ns'] -= contract.DEADLINE_NS
    elif fault == 'expiry': values['now_wall'] = values['expected']['binding']['expires_at']
    elif fault == 'boot': values['current']['boot_id'] = 'foreign'
    elif fault == 'dead': values['current']['pidfd_alive_after'] = False
    else: values['current']['typed_confirm'] = {}
    with pytest.raises((RuntimeError, KeyError)):
        contract.validate(**values)


def test_derived_sources_keep_outer_guards_and_have_own_provenance(captured):
    from scripts import owner_week_successor as core
    source = Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    plan = dict(operation='recovery-20261216-180000-00000001', created_at=100, expires_at=100+core.WEEK,
        forward_expires_at=99+core.WEEK, _sha256='1'*64, local=dict(root='/offline/fixture'),
        paths=dict(owner_unit='fixture.service'), r1=dict(ports=dict(nl1=53212, nl2=53196)))
    rendered = adapter.render(source.read_bytes(), plan, '2'*64)
    assert core.digest(rendered) != core.digest(source.read_bytes())
    for guard in ('ACCEPTED_PLAN_CHANGED', 'OWNER_PACKAGE_CHANGED', 'LOGIN_CATALOG_LINGER_CHANGED',
                  'AUTOSTART_PARTIAL_OR_EXISTING_USE_STATUS', 'LIFETIME_ACK_UNKNOWN_NO_REPLAY'):
        assert guard.encode() in rendered
    assert "('MainPID', 'InvocationID', 'ExecStart')".encode() not in rendered
    assert "('MainPID','InvocationID','ExecStart')".encode() not in rendered
    assert b'R3_PROVENANCE' in rendered and contract.SCHEMA.encode() in rendered
    compile(rendered, '<derived-test>', 'exec')


def test_production_paths_do_not_import_candidate():
    root = Path(__file__).parents[1] / 'scripts'
    for name in ('owner_week_production_backend.py', 'owner_week_backend_primitives.py',
                 'owner_week_command_acceptance.py', 'owner_week_login_adapter.py'):
        assert 'owner_week_login_contract' not in (root / name).read_text()


def test_actual_reader_request_keys(tmp_path):
    import ast
    path = tmp_path / 'reader-source.py'
    path.write_text('retained bytes')
    request = adapter.readback_request(path)
    keys = {node.slice.value for node in ast.walk(ast.parse(adapter.LOGIN_READBACK))
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and
            node.value.id == 'request' and isinstance(node.slice, ast.Constant)}
    assert keys == set(request) == {'script', 'source_sha256'}


def test_disk_executable_replacement_without_process_restart(captured):
    values = arguments(captured)
    values['current']['command_executable']['sha256'] = '0'*64
    values['current']['command_executable_confirm']['sha256'] = '0'*64
    with pytest.raises(RuntimeError, match='EXECUTABLE_BINDING_CHANGED'):
        contract.validate(**values)


def test_json_boolean_digest_or_review_verdict_is_not_a_controller():
    for fake in (True, {'pidfd_held_continuously': True}, {'verdict': 'REVIEW_ONLY_OWNER_INVARIANT'}, 'a'*64):
        with pytest.raises(RuntimeError, match='TRUSTED_LIFETIME_CONTROLLER_REQUIRED'):
            adapter.SourceOfflineAcceptance(login_contract=fake)


def test_derived_acceptance_has_own_source_identity():
    import hashlib
    import inspect
    import textwrap
    original = textwrap.dedent(inspect.getsource(adapter.native.NativeCommandAcceptance.login))
    changed = original.replace("all(owner[key] == original['owner'][key] for key in ('MainPID', 'InvocationID', 'ExecStart'))",
                               'self.login_contract.verify_readback(command, observed)')
    assert adapter.SourceOfflineAcceptance.login.source_sha256 == hashlib.sha256(changed.encode()).hexdigest()
    assert adapter.SourceOfflineAcceptance.login.source_sha256 != hashlib.sha256(original.encode()).hexdigest()


def test_child_entry_cannot_bypass_container_guard():
    import ast
    from types import SimpleNamespace
    source = (Path(__file__).parent/'fixtures/owner_week_sandbox/login_contract_runtime.py').read_text()
    node = next(node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == 'main')
    calls = []
    namespace = dict(Path=lambda name: SimpleNamespace(exists=lambda: False),
        sys=SimpleNamespace(argv=['runtime', '--child', 'installer', '/forbidden', 'positive']),
        child=lambda *args: calls.append(args))
    exec(compile(ast.Module(body=[node], type_ignores=[]), '<actual-child-entry>', 'exec'), namespace)
    with pytest.raises(RuntimeError, match='PRIVATE_CONTAINER_REQUIRED'):
        namespace['main']()
    assert calls == []
