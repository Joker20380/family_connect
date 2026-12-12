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
    assert sandbox.preserve_unknown_images(dict(potential_guest_effects=True, diagnostic_errors={}))


def test_unknown_mandatory_flush_retains_images():
    result = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN',
                  potential_guest_effects=True, diagnostic_errors={}, process_cleanup=True,
                  flush=dict(RU=dict(result='PASS', acknowledged=True),
                             NL1=dict(result='UNKNOWN'), NL2=dict(result='PASS', acknowledged=True)))
    assert sandbox.preserve_unknown_images(result)


def test_initial_eof_then_hello(monkeypatch):
    monkeypatch.setattr(sandbox.os, 'umask', lambda unused: 0o022)
    class Channel:
        reads = iter([b'', b'{"action":"hello"}\n'])
        responses = []

        def __enter__(self):
            return self

        def __exit__(self, *unused):
            return False

        def readline(self, unused):
            try:
                return next(self.reads)
            except StopIteration:
                raise InterruptedError('TEST_COMPLETE')

        def write(self, raw):
            self.responses.append(json.loads(raw))

    channel = Channel()
    monkeypatch.setattr('builtins.open', lambda *args, **kwargs: channel)
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(sandbox, 'control_device', lambda: Path('/dev/vport0p1'), raising=False)
    with pytest.raises(InterruptedError, match='TEST_COMPLETE'):
        sandbox.guest_agent()
    assert channel.responses == [dict(ok=True, result=dict(role='RU'))]


def test_generation_echo_does_not_prove_new_forwarding(retained, monkeypatch):
    unused_previous, unused_old, new, overrides = retained
    spec = sandbox.fixture_spec(new, overrides)
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(Path, 'read_bytes', lambda path: core.canonical(spec))
    monkeypatch.setattr(Path, 'stat', lambda path: SimpleNamespace(st_mode=0o140660, st_uid=0, st_gid=982))
    def external(arguments, **kwargs):
        if arguments[0] == 'ssh':
            node = next(node for node in core.NODES if sandbox.GATEWAYS[node] in arguments[-2])
            return SimpleNamespace(returncode=0, stdout=json.dumps(dict(node=node.upper(),
                generation='new', action='fixture-read-only')).encode(), stderr=b'')
        return SimpleNamespace(returncode=0, stdout=b'ExecStart=OLD_FORWARDING\n', stderr=b'')
    monkeypatch.setattr(sandbox, 'run', external)
    with pytest.raises(ValueError):
        sandbox.guest_verify('new')


@pytest.mark.parametrize('scenario', ['late', 'absent', 'ambiguous', 'not-ready'])
def test_control_device_bounded_discovery(tmp_path, monkeypatch, scenario):
    clock = [0.0]
    monkeypatch.setattr(sandbox.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(sandbox, 'run', lambda *args, **kwargs: None)
    original_exists = Path.exists
    monkeypatch.setattr(Path, 'exists', lambda path: scenario != 'not-ready' if str(path).startswith('/dev/vport')
                        else original_exists(path))
    def create(name):
        directory = tmp_path / name
        directory.mkdir(exist_ok=True)
        (directory / 'name').write_text('fc.fixture\n')
    def advance(duration):
        clock[0] += duration
        if scenario == 'late' and clock[0] >= .2:
            create('vport0p1')
    monkeypatch.setattr(sandbox.time, 'sleep', advance)
    if scenario == 'ambiguous':
        create('vport0p1')
        create('vport1p1')
    if scenario == 'not-ready':
        create('vport0p1')
    if scenario == 'late':
        assert sandbox.control_device(root=tmp_path, timeout=1) == Path('/dev/vport0p1')
        assert clock[0] >= .2
    else:
        with pytest.raises(ValueError, match='CONTROL_DEVICE_' + ('AMBIGUOUS' if scenario == 'ambiguous' else 'TIMEOUT')):
            sandbox.control_device(root=tmp_path, timeout=1)
        assert clock[0] < 1.2


@pytest.mark.parametrize('missing', ['RU', 'NL1', 'NL2'])
def test_transport_success_requires_all_flush_acknowledgements(missing):
    result = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN', process_cleanup=True,
                  potential_guest_effects=True, diagnostic_errors={}, diagnostic_roles=list(sandbox.ROLES),
                  flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'PASS'
    assert sandbox.acceptance(result)['overall_2b1_acceptance'] == 'NOT_ACCEPTED'
    result['flush'][missing] = dict(result='UNKNOWN')
    assert sandbox.acceptance(result)['transport_qualification'] == 'PASS'
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'NOT_ACCEPTED'
    assert sandbox.preserve_unknown_images(result)


@pytest.mark.parametrize('missing', ['diagnostic_roles', 'process_cleanup', 'status'])
def test_missing_acceptance_evidence_preserves_private_disks(missing):
    result = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN', process_cleanup=True,
                  potential_guest_effects=True, diagnostic_errors={}, diagnostic_roles=list(sandbox.ROLES),
                  flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    del result[missing]
    assert sandbox.preserve_unknown_images(result)
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'NOT_ACCEPTED'


@pytest.mark.parametrize('bad', ['container_absent', 'sockets_removed', 'authority_removed', 'flush', 'inside'])
def test_host_exit_does_not_hide_unconfirmed_cleanup(bad):
    outcome = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN', process_cleanup=True,
                   diagnostic_roles=list(sandbox.ROLES),
                   flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=True)
    assert sandbox.host_exit_code(0, outcome, cleanup) == 0
    code = 0
    if bad == 'flush':
        outcome['flush']['NL1'] = dict(result='UNKNOWN')
    elif bad == 'inside':
        code = 1
    else:
        cleanup[bad] = False
    assert sandbox.host_exit_code(code, outcome, cleanup) == 1


def test_image_preflight_does_not_create_operation(tmp_path, monkeypatch):
    calls = []
    def command(arguments):
        calls.append(arguments)
        raise RuntimeError('MISSING_GUEST_DEPENDENCY')
    monkeypatch.setattr(sandbox, 'command', command)
    with pytest.raises(RuntimeError, match='MISSING_GUEST_DEPENDENCY'):
        sandbox.image_preflight('sha256:guest', 'sha256:runner')
    assert not list(tmp_path.iterdir())
    assert '--network' in calls[0] and 'none' in calls[0]
    assert all('/mnt/' not in argument and 'SSH_AUTH_SOCK' not in argument for argument in calls[0])


@pytest.mark.parametrize('bad_route', ['old-forwarding', 'swapped-gateway', 'wrong-port', 'missing-listener'])
def test_independent_chain_rejects_misrouting_before_ssh(retained, monkeypatch, bad_route):
    unused_previous, old, new, overrides = retained
    spec = sandbox.fixture_spec(new, overrides)
    port = {'old-forwarding': old['ports']['nl1'], 'swapped-gateway': new['ports']['nl2'],
            'wrong-port': 53999, 'missing-listener': new['ports']['nl1']}[bad_route]
    socket_unit = spec['paths']['socket_units']['nl1']
    proxy_unit = spec['paths']['proxy_units']['nl1']
    def state(name):
        return dict(ActiveState='active', Listen=spec['paths']['sockets']['nl1'] + ' (Stream)',
                    Triggers=proxy_unit, ExecStart='127.0.0.1:' + str(port),
                    FragmentPath='/run/systemd/system/' + name)
    monkeypatch.setattr(sandbox, 'unit_state', state)
    monkeypatch.setattr(sandbox, 'binding', lambda path: dict(next(entry for entry in spec['components'].values()
                                                                if entry['path'] == path), uid=0, gid=0))
    monkeypatch.setattr(Path, 'read_text', lambda path: 'header\n')
    monkeypatch.setattr(sandbox, 'run', lambda *args, **kwargs: pytest.fail('Silent fallback/SSH'))
    reason = 'LISTENER_MISSING_OR_AMBIGUOUS' if bad_route == 'missing-listener' else 'PROXY_DESTINATION_BINDING'
    with pytest.raises(ValueError, match=reason):
        sandbox.route_chain(spec, 'nl1', 'new')


def test_permanent_initial_eof_has_deadline(monkeypatch):
    monkeypatch.setattr(sandbox.os, 'umask', lambda unused: 0o022)
    clock = [0.0]
    monkeypatch.setattr(sandbox.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(sandbox.time, 'sleep', lambda delay: clock.__setitem__(0, clock[0] + delay))
    monkeypatch.setattr(sandbox, 'control_device', lambda: Path('/dev/vport0p1'))
    class ClosedChannel:
        def __enter__(self):
            return self
        def __exit__(self, *unused):
            return False
        def readline(self, unused):
            return b''
    monkeypatch.setattr('builtins.open', lambda *args, **kwargs: ClosedChannel())
    with pytest.raises(ValueError, match='CONTROL_INITIAL_EOF_TIMEOUT'):
        sandbox.guest_agent()
    assert 120 <= clock[0] < 120.2
