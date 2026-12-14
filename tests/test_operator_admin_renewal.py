import base64
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from scripts import operator_admin_renewal as core
from scripts import operator_admin_broker as broker


OPERATION = 'operator-admin-disposable-20261214-0001'


@pytest.fixture
def plan():
    return dict(schema=1, purpose='OPERATOR_ADMIN_RENEWAL', operation=OPERATION,
                not_before=int(time.time()) - 1, expires=int(time.time()) + 800,
                source_sha256=core.SOURCE, serializer_sha256=core.SERIALIZER,
                nodes={slot: {} for slot in core.SLOTS})


@pytest.fixture
def journal(tmp_path):
    return core.Journal(tmp_path / 'journal', OPERATION, 'a' * 64)


def test_effect_is_durable_and_cannot_repeat(journal):
    calls = []
    def effect():
        assert (journal.path / 'change.intent.json').exists()
        calls.append(True)
        return {'result': 'APPLIED'}
    assert journal.effect('change', {}, effect) == {'result': 'APPLIED'}
    with pytest.raises(core.Refused, match='ALREADY_ATTEMPTED'):
        journal.effect('change', {}, effect)
    assert calls == [True]


@pytest.mark.parametrize('point', ['intent', 'effect'])
def test_real_process_death_latches_no_replay(tmp_path, point):
    root = tmp_path / 'crash'
    code = """
import os, sys
from pathlib import Path
from scripts.operator_admin_renewal import Journal
journal = Journal(sys.argv[1], sys.argv[2], 'a'*64)
def effect():
    if sys.argv[3] == 'effect':
        Path(sys.argv[1], 'native-effect').write_text('applied')
    os._exit(37)
journal.effect('once', {}, effect)
"""
    process = subprocess.run([sys.executable, '-B', '-c', code, str(root), OPERATION, point], timeout=10)
    assert process.returncode == 37
    fresh = core.Journal(root, OPERATION, 'a' * 64)
    with pytest.raises(core.Refused, match='UNFINISHED_INTENT'):
        fresh.effect('next', {}, lambda: pytest.fail('effect repeated'))
    assert (root / 'native-effect').exists() == (point == 'effect')


def test_lost_ack_records_unknown_and_readback_does_not_unlock(journal):
    effects = []
    def lost():
        effects.append('applied')
        raise TimeoutError()
    with pytest.raises(TimeoutError):
        journal.effect('first', {}, lost)
    assert effects == ['applied']
    assert core.read_json(journal.path / 'unknown.json')['cause'] == 'TimeoutError'
    with pytest.raises(core.Refused, match='NO_REPLAY'):
        journal.effect('second', {}, lambda: None)


@pytest.mark.parametrize('field,value', [('operation', 'foreign'), ('target', 'RU'), ('source', 'b' * 64),
                                       ('contract', 'SHELL')])
def test_wire_rejects_foreign_bindings(plan, field, value):
    request = core.envelope(plan, 'NL', 'inspect')
    request[field] = value
    with pytest.raises(core.Refused):
        core.validate_request(plan, request, 'NL')


@pytest.mark.parametrize('action', ['recover', 'rollback', 'restore', 'fence', 'authority-request', 'exec'])
def test_forbidden_actions(plan, action):
    with pytest.raises(core.Refused, match='FORBIDDEN'):
        core.validate_request(plan, core.envelope(plan, 'NL', action), 'NL')


def test_stale_write_and_malformed_read(plan):
    plan['expires'] = 1
    with pytest.raises(core.Refused, match='STALE'):
        core.validate_request(plan, core.envelope(plan, 'NL', 'acquire', {}), 'NL')
    assert core.validate_request(plan, core.envelope(plan, 'NL', 'inspect'), 'NL') == 'inspect'
    with pytest.raises(core.Refused, match='PAYLOAD'):
        core.validate_request(plan, core.envelope(plan, 'NL', 'inspect', {'command': 'sh'}), 'NL')


def test_broker_exact_contract_and_single_dispatch(plan, journal):
    calls = []
    def runner(argv, raw):
        calls.append((argv, json.loads(raw)))
        return {'state': 'ACQUIRED'}
    service = broker.Broker(plan, 'a' * 64, journal, runner=runner,
                           commands=lambda *args: ['fixed-node', args[1]])
    request = core.envelope(plan, 'NL', 'acquire', {'files': {}})
    frame = dict(type='request', sequence=1, body=request)
    result = service.handle(frame)
    assert result['ok'] is True and result['request_sha256'] == core.sha(core.canonical(request))
    assert calls == [(['fixed-node', 'NL'], request)]
    with pytest.raises(core.Refused, match='SEQUENCE'):
        service.handle(frame)
    frame['sequence'] = 2
    with pytest.raises(core.Refused, match='ALREADY_ATTEMPTED'):
        service.handle(frame)


def test_snapshot_has_no_private_key_and_original_wire(plan, journal, tmp_path):
    state = tmp_path / 'state'
    state.mkdir(mode=0o700)
    node = SimpleNamespace(state=state, public_gateway=lambda: {'profile_sha256': 'x', 'certificate': 'public'},
                           read_directory=lambda: (b'{"version":1}', None))
    endpoint = core.Endpoint(node, 'NL', plan, journal, lambda *args: pytest.fail('native effect'))
    value = endpoint.receive(core.snapshot_envelope(plan, 'NL'))
    assert value == dict(schema=1, profile={'certificate': 'public'}, directory=base64.b64encode(b'{"version":1}').decode())
    assert list(journal.path.glob('*.intent.json')) == []


class Timers:
    def __init__(self):
        self.active = {unit: 'active' for unit in core.TIMERS}
        self.calls = []

    def state(self, unit, control):
        return dict(LoadState='loaded', ActiveState=self.active.get(unit, 'inactive'), MainPID='0')

    def control(self, action, unit):
        self.calls.append((action, unit))
        self.active[unit] = 'inactive' if action == 'stop' else 'active'
        return ''


def test_own_holds_exact_restore(journal):
    timers = Timers()
    timers.active[core.TIMERS[1]] = 'inactive'
    holds = core.TimerHolds(journal, timers.control, timers.state)
    holds.acquire()
    holds.restore()
    assert timers.active == {core.TIMERS[0]: 'active', core.TIMERS[1]: 'inactive'}
    assert ('start', core.TIMERS[1]) not in timers.calls


def test_unknown_does_not_restore_holds(journal):
    timers = Timers()
    holds = core.TimerHolds(journal, timers.control, timers.state)
    holds.acquire()
    journal.unknown('LOST_ACK')
    with pytest.raises(core.Refused, match='NO_REPLAY'):
        holds.restore()
    assert not any(action == 'start' for action, _ in timers.calls)


def test_foreign_hold_and_active_writer_rejected(journal):
    timers = Timers()
    timers.active[core.SERVICES[0]] = 'active'
    holds = core.TimerHolds(journal, timers.control, timers.state)
    with pytest.raises(core.Refused, match='WRITER_ACTIVE'):
        holds.acquire()
    assert timers.calls == []


def test_pending_recovery_rejected_before_native_calls(plan, tmp_path):
    core.durable(tmp_path / 'transaction.json', dict(state='RU_PROMOTED', commit_decided=False, operation_id='old'))
    controller = SimpleNamespace(root=tmp_path)
    plan['predecessor'] = 'old'
    with pytest.raises(core.Refused, match='PENDING'):
        core.terminal_admission(controller, plan, {'RU': object()})


def test_terminal_requires_actual_completed_ledger():
    state = dict(owner=False, active=[], completed={OPERATION: {'result': 'CLEANED', 'manifest_sha256': core.sha(b'{}')}},
                 archive_proofs={OPERATION: dict(manifest={}, observed={})})
    core.verify_terminal(state, OPERATION)
    with pytest.raises(core.Refused, match='UNCONFIRMED'):
        core.verify_terminal(state, 'other')


@pytest.fixture
def actual_fleet(tmp_path, plan):
    from test_multi_gateway_renewal import make_fleet
    fleet = make_fleet(tmp_path, now=int(time.time()) - 24000)
    fleet.now += 12000
    assert fleet.scheduled('predecessor')['result'] == 'COMMITTED'
    fleet.now += 12000
    plan['predecessor'] = 'test-renewal-operation-predecessor'
    plan['before_crl'] = 2
    config = tmp_path / 'controller.json'
    core.durable(config, dict(schema=2, coordinator_state=str(fleet.controller.root), node_config='test-node-config'))
    plan.update(controller_config=str(config), controller_sha256=core.sha(config.read_bytes()))
    plan['nodes']['RU']['config'] = 'test-node-config'
    return fleet


def exchange_for(fleet, plan, tmp_path):
    from node import dispatch
    endpoints = {slot: core.Endpoint(fleet.nodes[slot], slot, plan,
        core.Journal(tmp_path / ('endpoint-' + slot), OPERATION, 'a' * 64), dispatch) for slot in ('NL', 'NL2')}
    def exchange(request):
        return endpoints[request['target']].receive(request)
    return exchange, endpoints


def test_actual_native_controller_renewal_and_standalone_directory(actual_fleet, plan, journal, tmp_path):
    from scripts import run_serialized_renewal as serializer
    exchange, endpoints = exchange_for(actual_fleet, plan, tmp_path)
    timers = Timers()
    adapter = SimpleNamespace(systemctl=timers.control, state=timers.state,
                              run_serialized=lambda callback: serializer.run_serialized(callback,
                                control=lambda *args: '\n'.join(key + '=' + value for key, value in
                                  timers.state(args[1], None).items()) if args[0] == 'show' else timers.control(*args)))
    before = actual_fleet.nodes['NL'].public_gateway()
    def confirm(expected):
        exports = {slot: core.export_readback(node, plan, slot) for slot, node in actual_fleet.nodes.items()}
        return broker.verify_exports(plan, exports, expected)
    result = core.execute_ru(plan, 'a' * 64, actual_fleet.nodes['RU'], journal, exchange, adapter, confirm, lambda value: None)
    assert result['result'] == 'COMMITTED'
    assert actual_fleet.nodes['NL'].public_gateway()['minimum_crl'] == before['minimum_crl'] + 1
    assert actual_fleet.nodes['NL2'].public_gateway()['minimum_crl'] == before['minimum_crl'] + 1
    assert (journal.path / 'complete.json').exists()
    for node in actual_fleet.nodes.values():
        core.verify_terminal(core.node_state(node, (OPERATION,)), OPERATION)
    assert all(value == 'active' for value in timers.active.values())


def test_actual_local_effect_failure_suppresses_native_recovery(actual_fleet, plan, journal, tmp_path):
    exchange, _ = exchange_for(actual_fleet, plan, tmp_path)
    timers = Timers()
    adapter = SimpleNamespace(systemctl=timers.control, state=timers.state, run_serialized=lambda callback: callback())
    def fail(stage):
        if stage == 'after-sqlite-commit':
            raise RuntimeError('INJECTED_AFTER_LOCAL_EFFECT')
    actual_fleet.nodes['RU'].fault = fail
    with pytest.raises(core.Refused, match='NO_RECOVERY'):
        core.execute_ru(plan, 'a' * 64, actual_fleet.nodes['RU'], journal, exchange, adapter,
                        lambda value: pytest.fail('verification after failure'), lambda value: None)
    assert (journal.path / 'unknown.json').exists()
    assert not list(journal.path.glob('*rollback*'))
    assert all(value == 'inactive' for value in timers.active.values())


def test_missing_independent_acceptance_keeps_committed_but_holds(actual_fleet, plan, journal, tmp_path):
    exchange, _ = exchange_for(actual_fleet, plan, tmp_path)
    timers = Timers()
    adapter = SimpleNamespace(systemctl=timers.control, state=timers.state, run_serialized=lambda callback: callback())
    with pytest.raises(core.Refused, match='INDEPENDENT_ACCEPTANCE'):
        core.execute_ru(plan, 'a' * 64, actual_fleet.nodes['RU'], journal, exchange, adapter,
                        lambda value: {'verified': 1}, lambda value: None)
    record = core.read_json(actual_fleet.controller.root / 'transaction.json')
    assert record['state'] == 'COMMITTED'
    assert all(value == 'inactive' for value in timers.active.values())
    assert (journal.path / 'unknown.json').exists()


def test_broker_loss_before_local_effect_is_durable_unknown(journal):
    effects = []
    journal.before_effect = lambda value: (_ for _ in ()).throw(EOFError())
    with pytest.raises(EOFError):
        journal.effect('RU.prepare', {}, lambda: effects.append('native'))
    assert not effects
    assert (journal.path / 'RU.prepare.intent.json').exists()
    with pytest.raises(core.Refused, match='NO_REPLAY'):
        journal.effect('RU.stage', {}, lambda: effects.append('next'))


def test_corrupt_terminal_does_not_unlock(journal):
    journal.effect('first', {}, lambda: {})
    (journal.path / 'first.terminal.json').write_text('{}')
    with pytest.raises(core.Refused, match='TERMINAL_RECEIPT_INVALID'):
        journal.effect('next', {}, lambda: pytest.fail('native'))


def test_foreign_hold_receipt_refused_before_stop(journal):
    timers = Timers()
    core.durable(journal.path / 'holds.json', {'foreign': True})
    holds = core.TimerHolds(journal, timers.control, timers.state)
    with pytest.raises(FileExistsError):
        holds.acquire()
    assert not timers.calls


@pytest.mark.parametrize('bad', ['source', 'role', 'payload'])
def test_nested_rpc_binding_rejects(plan, bad):
    request = core.envelope(plan, 'NL', 'inspect')
    field, value = {'source': ('expected_source_sha256', 'x'), 'role': ('role', 'RU'),
                    'payload': ('payload', {'command': 'sh'})}[bad]
    request['request'][field] = value
    with pytest.raises(core.Refused):
        core.validate_request(plan, request, 'NL')


def test_prestate_sequence_changed_has_no_effects(actual_fleet, plan, journal, tmp_path):
    exchange, _ = exchange_for(actual_fleet, plan, tmp_path)
    plan['before_crl'] = 999
    timers = Timers()
    adapter = SimpleNamespace(systemctl=timers.control, state=timers.state, run_serialized=lambda callback: callback())
    with pytest.raises(core.Refused, match='MATERIAL_PRESTATE_CHANGED'):
        core.execute_ru(plan, 'a' * 64, actual_fleet.nodes['RU'], journal, exchange, adapter,
                        lambda value: {}, lambda value: None)
    assert not timers.calls and not list(journal.path.glob('*.intent.json'))


def test_previous_operator_latch_blocks_fresh_id(actual_fleet, plan, journal, tmp_path):
    exchange, _ = exchange_for(actual_fleet, plan, tmp_path)
    core.durable(actual_fleet.controller.root / 'operator-admin-current.json', {'operation': 'foreign'})
    with pytest.raises(core.Refused, match='PREVIOUS_OPERATOR_REQUIRES_RECONCILIATION'):
        core.execute_ru(plan, 'a' * 64, actual_fleet.nodes['RU'], journal, exchange, None,
                        lambda value: {}, lambda value: None)
    assert not list(journal.path.glob('*.intent.json'))


def test_real_cli_help_never_contacts_nodes():
    for path in ('scripts/operator_admin_renewal.py', 'scripts/operator_admin_broker.py', 'scripts/operator_admin_package.py'):
        result = subprocess.run([sys.executable, '-B', path, '--help'], capture_output=True, timeout=10)
        assert result.returncode == 0


@pytest.mark.parametrize('code,version,cause', [(127, b'', 'UNAVAILABLE_BEFORE_VM'),
                                               (0, b'not-ssh', 'IDENTITY_UNKNOWN')])
def test_runner_dependency_refused_before_vm(monkeypatch, code, version, cause):
    from tests.fixtures import operator_admin_physical as physical
    calls = []
    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=code, stdout=b'', stderr=version)
    monkeypatch.setattr(physical.subprocess, 'run', run)
    with pytest.raises(RuntimeError, match=cause):
        physical.runner_transport_preflight('sha256:sealed-runner')
    assert calls == [['docker', 'run', '--rm', '--network', 'none', '--read-only',
                      '--entrypoint', '/usr/bin/ssh', 'sha256:sealed-runner', '-V']]


def test_runner_dependency_records_actual_binary(monkeypatch):
    from tests.fixtures import operator_admin_physical as physical
    monkeypatch.setattr(physical.subprocess, 'run', lambda *args, **kwargs:
                        SimpleNamespace(returncode=0, stdout=b'', stderr=b'OpenSSH_9.2p1 test'))
    assert physical.runner_transport_preflight('sha256:sealed-runner') == dict(
        runner='sha256:sealed-runner', executable='/usr/bin/ssh', version='OpenSSH_9.2p1 test')


@pytest.mark.parametrize('scope,expected', [('PRODUCTION_REVIEW', core.API), ('FRESH_TEST_ONLY', core.FIXTURE_API)])
def test_api_scope_never_substitutes_test_archive_for_production(scope, expected):
    root = '/var/lib/fc-operator-admin/' + OPERATION
    value = dict(scope=scope, api_sha256=expected, operation=OPERATION,
                 remote_wrapper=root + '/operator_admin_renewal.py', remote_plan=root + '/plan.json', nodes={},
                 controller_config='/var/lib/fc-profile-control/mesh2-fcb3116414571654/controller-fleet.json',
                 serializer='/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py')
    for slot in core.SLOTS:
        package = '/var/lib/fc-profile-control/' + ('mesh2-eb0b5e68e49d' if slot == 'NL2' else 'mesh2-fcb3116414571654')
        interpreter = 'friends-restricted-runtime' if slot == 'NL2' and scope == 'PRODUCTION_REVIEW' else 'friends-access'
        value['nodes'][slot] = dict(python='/opt/apps/family_connect/' + interpreter + '/venv/bin/python',
                                   runtime=package + '/renewal', config=package + '/node-fleet.json', journal=root + '/' + slot)
    core.verify_api_binding(value, expected)
    core.validate_layout(value)
    other = core.FIXTURE_API if expected == core.API else core.API
    with pytest.raises(core.Refused, match='API_SOURCE_CHANGED'):
        core.verify_api_binding(value, other)
    value['api_sha256'] = other
    with pytest.raises(core.Refused, match='API_SOURCE_CHANGED'):
        core.verify_api_binding(value, other)
    with pytest.raises(core.Refused, match='API_SOURCE_CHANGED'):
        core.validate_layout(value)


def test_create_only_review_package_has_bound_commands(tmp_path, monkeypatch):
    from scripts import operator_admin_package as package
    base = tmp_path / 'base'
    baseline = tmp_path / 'baseline'
    baseline.mkdir(mode=0o700)
    runtime = tmp_path / 'runtime'
    runtime.mkdir()
    runtime_files = {}
    for index in range(14):
        candidate = runtime / ('module' + str(index) + '.py')
        candidate.write_text('value = 1\n')
        runtime_files[candidate.name] = core.sha(candidate.read_bytes())
    core.durable(baseline / 'runtime14-manifest.private.json', dict(path=str(runtime), files=runtime_files))
    for slot in core.SLOTS:
        installed = '/var/lib/fc-profile-control/' + ('mesh2-eb0b5e68e49d' if slot == 'NL2' else 'mesh2-fcb3116414571654')
        core.durable(baseline / (('NL1' if slot == 'NL' else slot) + '-runtime.private.json'), dict(
            source_sha256=core.SOURCE, runtime=runtime_files, transaction=dict(operation_id='predecessor', state='COMMITTED'),
            package=installed, controller_sha256='a'*64, node_config_sha256='b'*64, utc=1,
            serializer={'/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py': core.SERIALIZER}))
    archive = base / 'owner-home/.local/share/family-connect/control-ha/20261124-external-01/offline-RU/runtime/api.pyz'
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b'package-only-api-not-executed')
    monkeypatch.setattr(core, 'API', core.sha(archive.read_bytes()))
    dependencies = base / 'week-successor-2b1-native-root-20261212'
    dependencies.mkdir()
    (dependencies / 'dependencies.private.json').write_text('{}')
    pins = tmp_path / 'known_hosts'
    pins.write_text('test-only-pin')
    ru_identity = tmp_path / 'administrative-public-key'
    ru_identity.write_text('test-only-public')
    nl_identity = tmp_path / 'id_ed25519'
    Path(str(nl_identity) + '.pub').write_text('test-only-public')
    monkeypatch.setattr(package, 'BASE', base)
    monkeypatch.setattr(package, 'PIN_FILE', str(pins))
    monkeypatch.setattr(package, 'RU_IDENTITY', str(ru_identity))
    monkeypatch.setattr(package, 'NL_IDENTITY', str(nl_identity))
    monkeypatch.setattr(package.broker, 'command', lambda plan, slot, digest, mode: ['/usr/bin/ssh', slot, mode])
    def git_only(argv, **kwargs):
        if argv == ['git', 'status', '--porcelain']:
            return b''
        assert argv == ['git', 'rev-parse', 'HEAD']
        return 'c'*40 + '\n'
    monkeypatch.setattr(package.subprocess, 'check_output', git_only)
    output = tmp_path / 'review'
    result = package.build(output, baseline, 1800000000, predecessor='predecessor', before_crl=27581)
    assert result['production_effects_executed'] == 0
    manifest = json.loads((output / 'MANIFEST.json').read_bytes())
    assert all(core.sha((output / name).read_bytes()) == digest for name, digest in manifest.items())
    assert all(path.stat().st_mode & 0o777 == 0o400 for path in output.iterdir())
    assert (output / 'RUN.review.sh').read_text().count('--mode execute-reviewed') == 1
    assert 'SSH_AUTH_SOCK=/run/user/1000/gcr/ssh' in (output / 'INSTALL.review.sh').read_text()
    assert json.loads((output / 'REVIEW.private.json').read_bytes())['authorization'] == 'NOT_GRANTED_BY_THIS_PACKAGE'
    with pytest.raises(core.Refused, match='PACKAGE_CREATE_ONLY'):
        package.build(output, baseline, 1800000000, predecessor='predecessor', before_crl=27581)
    output.chmod(0o700)
    monkeypatch.setattr(package.subprocess, 'check_output', lambda *args, **kwargs: b' M source.py\n')
    with pytest.raises(core.Refused, match='SOURCE_CHECKPOINT_REQUIRED'):
        package.build(tmp_path / 'dirty', baseline, 1800000000, predecessor='predecessor', before_crl=27581)
    assert not (tmp_path / 'dirty').exists()
