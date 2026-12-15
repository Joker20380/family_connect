import json
import base64
import copy
import os
import hashlib
import re
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_execution as execution


@pytest.mark.parametrize('reader_uid,source_uid', [(1000, 1000), (0, 993), (0, 1000), (1000, 993)])
def test_executor_source_manifest_keeps_the_existing_owner_check(monkeypatch, reader_uid, source_uid):
    from scripts import owner_week_production_backend as backend
    manifest = {'owner_week_production_backend.py': 'a' * 64}
    capsule = {'scripts/owner_week_production_backend.py': 'a' * 64}
    binding = dict(uid=source_uid, gid=source_uid, mode=0o644, sha256='a' * 64)
    checked, children = [], []
    monkeypatch.setattr(runtime.os, 'geteuid', lambda: reader_uid)
    monkeypatch.setattr(issuance.core, 'binding', lambda location: dict(binding))
    monkeypatch.setattr(backend, 'source_manifest', lambda: manifest)
    monkeypatch.setattr(runtime, 'verify_capsule', lambda source, value: checked.append(value))
    def run(arguments, **options):
        assert arguments[1:4] == ['-I', '-B', '-c']
        assert options['user'] == options['group'] == source_uid
        assert options['extra_groups'] == () and 'SSH_AUTH_SOCK' not in options['env']
        assert 'backend.source_manifest()' in arguments[4]
        children.append(arguments)
        return SimpleNamespace(returncode=0, stdout=json.dumps(manifest).encode())
    monkeypatch.setattr(runtime.subprocess, 'run', run)
    if reader_uid not in (0, source_uid):
        with pytest.raises(Exception, match='ISSUANCE_SOURCE_READER_IDENTITY'):
            runtime.executor_source_manifest(capsule)
        assert not checked and not children
    else:
        assert runtime.executor_source_manifest(capsule) == manifest
        assert len(children) == int(reader_uid != source_uid)
        assert len(checked) == 2 * len(children)


@pytest.mark.parametrize('defect,reason', [('child', 'FAILED'), ('manifest', 'MANIFEST'), ('changed', 'CHANGED')])
def test_executor_source_manifest_rejects_unconfirmed_child(monkeypatch, defect, reason):
    binding = dict(uid=993, gid=993, mode=0o644, sha256='a' * 64)
    reads = []
    def observe(location):
        reads.append(location)
        return dict(binding, sha256='b' * 64 if defect == 'changed' and len(reads) > 1 else 'a' * 64)
    monkeypatch.setattr(runtime.os, 'geteuid', lambda: 0)
    monkeypatch.setattr(issuance.core, 'binding', observe)
    monkeypatch.setattr(runtime, 'verify_capsule', lambda *args: None)
    manifest = {'owner_week_production_backend.py': 'b' * 64 if defect == 'manifest' else 'a' * 64}
    monkeypatch.setattr(runtime.subprocess, 'run', lambda *args, **kwargs:
        SimpleNamespace(returncode=1 if defect == 'child' else 0, stdout=json.dumps(manifest).encode()))
    with pytest.raises(Exception, match='ISSUANCE_SOURCE_READER_' + reason):
        runtime.executor_source_manifest({'scripts/owner_week_production_backend.py': 'a' * 64})


@pytest.mark.parametrize('defect', [None, 'old', 'future', 'boot', 'missing', 'authority', 'directory', 'transaction',
    'ru-old', 'ru-boot', 'ru-confirmation-future', 'noninteger'])
def test_native_material_freshness_uses_each_guest_monotonic_clock(monkeypatch, defect):
    reports = {role: dict(role=role, boot_id='offline-' + role, observed_at=100 + index,
        observed_monotonic_ns=(10 + index) * 1_000_000_000) for index, role in enumerate(issuance.ROLES)}
    reports['RU'].update(authority=dict(crl='offline'), directories={}, transaction=dict(state='COMMITTED'))
    current = copy.deepcopy(reports['RU'])
    current['observed_monotonic_ns'] += 2_000_000_000
    clocks = {role: dict(role=role, boot_id=value['boot_id'], monotonic_ns=value['observed_monotonic_ns'] + 1_000_000_000)
              for role, value in reports.items()}
    monkeypatch.setattr(execution.time, 'time', lambda: 100.5)
    monkeypatch.setattr(execution.time, 'monotonic_ns', lambda: 13_000_000_000)
    if defect == 'old':
        clocks['NL1']['monotonic_ns'] += 15_000_000_000
    elif defect == 'future':
        clocks['NL1']['monotonic_ns'] = reports['NL1']['observed_monotonic_ns'] - 1
    elif defect == 'boot':
        clocks['NL1']['boot_id'] = 'another-boot'
    elif defect == 'missing':
        del clocks['NL1']
    elif defect == 'authority':
        current['authority'] = {}
    elif defect == 'directory':
        current['directories'] = dict(changed=True)
    elif defect == 'transaction':
        current['transaction'] = dict(state='PARTIAL')
    elif defect == 'ru-old':
        monkeypatch.setattr(execution.time, 'monotonic_ns', lambda: 25_000_000_000)
    elif defect == 'ru-boot':
        current['boot_id'] = 'another-boot'
    elif defect == 'ru-confirmation-future':
        clocks['RU']['monotonic_ns'] = current['observed_monotonic_ns'] + 1
    elif defect == 'noninteger':
        clocks['NL1']['monotonic_ns'] = 1.0
    if defect:
        with pytest.raises(Exception, match='ISSUANCE_NATIVE_MATERIAL'):
            execution.validate_native_material_readback(reports, clocks, current)
    else:
        execution.validate_native_material_readback(reports, clocks, current)


@pytest.mark.parametrize('role', issuance.ROLES)
def test_native_verifier_inputs_are_role_local_and_never_copy_ru_authority(role):
    configurations = runtime.verifier_configuration_sources(role)
    assert configurations['node-fleet.json'] == runtime.ROOT / role / (
        'node.json' if role == 'RU' else 'private/node.json')
    if role != 'RU':
        assert set(configurations) == {'node-fleet.json'}
        assert '/RU/' not in str(configurations)


def test_native_verifier_unknown_role_refused():
    with pytest.raises(Exception, match='ISSUANCE_VERIFIER_ROLE'):
        runtime.verifier_configuration_sources('../RU')


@pytest.mark.parametrize('role', issuance.ROLES)
def test_offline_native_configuration_only_ru_requires_serialized_launcher(tmp_path, monkeypatch, role):
    root = tmp_path / 'fixture'
    base = tmp_path / 'base'
    interpreter = tmp_path / 'interpreter/bin/python'
    launcher = tmp_path / 'serialized-controller.py'
    monkeypatch.setattr(issuance, 'fixture_boundary', lambda: None)
    monkeypatch.setattr(runtime, 'ROOT', root)
    monkeypatch.setattr(runtime.native, 'BASE', str(base))
    monkeypatch.setattr(issuance, 'LAUNCHER', str(launcher))
    def local_path(value):
        return interpreter if str(value) == '/opt/apps/family_connect/friends-access/venv/bin/python' else Path(value)
    monkeypatch.setattr(runtime, 'Path', local_path)
    for source in runtime.verifier_configuration_sources(role).values():
        issuance.write(source, dict(role=role, scope='OFFLINE_ONLY'))
    if role == 'RU':
        with pytest.raises(FileNotFoundError):
            runtime.install_config_paths(role)
        launcher.write_bytes(b'wrong-source')
        with pytest.raises(Exception, match='ISSUANCE_SERIALIZED_PIN'):
            runtime.install_config_paths(role)
    else:
        observed = runtime.install_config_paths(role)
        assert set(observed) == {str(base / 'node-fleet.json')}
        assert issuance.read(base / 'node-fleet.json')['role'] == role
        assert not launcher.exists() and not (base / 'controller-fleet.json').exists()


def test_native_runtime_binding_requires_actual_fixture_before_reading_configs(monkeypatch):
    def refuse():
        raise RuntimeError('NOT_AN_ACTUAL_FIXTURE')
    monkeypatch.setattr(issuance, 'fixture_boundary', refuse)
    with pytest.raises(RuntimeError, match='NOT_AN_ACTUAL_FIXTURE'):
        runtime.native_runtime_binding('RU')


def test_native_initial_files_preserve_raw_bytes_and_exclusive_readonly_mode(tmp_path):
    raw = b'from pathlib import Path\nprint("test-only")\n'
    path = tmp_path / 'cleanup.py'
    with pytest.raises(Exception, match='RECEIPT_MODE'):
        execution.sandbox.save(path, raw, mode=0o400)
    assert not path.exists()
    execution.native_initial_file(path, raw, 0o400)
    assert path.read_bytes() == raw and path.stat().st_mode & 0o777 == 0o400
    with pytest.raises(FileExistsError):
        execution.native_initial_file(path, b'changed')
    assert path.read_bytes() == raw
    document = tmp_path / 'document.json'
    execution.native_initial_file(document, dict(scope='OFFLINE_TEST_ONLY'), 0o600)
    assert json.loads(document.read_bytes()) == dict(scope='OFFLINE_TEST_ONLY')


def test_native_initial_expiry_refuses_without_actual_guest_before_writing(monkeypatch):
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', lambda: (_ for _ in ()).throw(RuntimeError('NO_GUEST')))
    with pytest.raises(RuntimeError, match='NO_GUEST'):
        execution.prepare_native_initial_expiry({}, '0' * 64)


def test_units_use_actual_argv_and_not_callback():
    audit = dict(exec_argv={name: ['/test/python', '-I', '/test/' + name + '.py', '--config',
        '/test/config.json'] for name in ('renewal', 'directory')})
    properties = {name: dict(ProtectHome='yes', ProtectSystem='strict', NoNewPrivileges='yes',
        ReadWritePaths='/production', EnvironmentFiles=None, SystemCallFilter='~') for name in audit['exec_argv']}
    units = runtime.renewal_units(audit, properties)
    for name in ('family-connect-credential-renewal.service', 'family-connect-restricted-directory-sync.service'):
        assert 'ExecStart=/test/python -I /test/' in units[name]
        assert 'ProtectHome=yes' in units[name] and 'ProtectSystem=strict' in units[name]
        assert '/production' not in units[name] and 'owner_week_timer_sandbox' not in units[name]
    assert 'OnActiveSec=3s' in units['family-connect-credential-renewal.timer']
    assert 'OnUnitInactiveSec' not in units['family-connect-credential-renewal.timer']
    native = runtime.renewal_units(audit, properties, native_mode=True)
    assert 'OnUnitInactiveSec=30s\n' in native['family-connect-credential-renewal.timer']
    for name in units:
        if not name.endswith('credential-renewal.timer'):
            assert native[name] == units[name]


@pytest.mark.parametrize('operation,active,expected', [
    ('scheduled-old', False, 'WAITING_FOR_NATURAL_ISSUANCE'),
    ('scheduled-new', True, 'WAITING_FOR_NATURAL_ISSUANCE'),
    ('scheduled-new', False, 'COMMITTED_NEW_TRANSACTION')])
def test_offline_native_observer_waits_for_new_completed_transaction(tmp_path, monkeypatch, operation, active, expected):
    root = tmp_path / 'observation'
    root.mkdir()
    configuration = dict(operation='offline-only')
    identity = dict(pid=1234, starttime=5678, boot='offline-boot')
    issuance.write(root / 'configuration.json', configuration)
    issuance.write(root / 'ready.json', dict(monitor=dict(identity=identity), ready_monotonic_ns=1000000000))
    issuance.write(root / 'issuance-monitor.ready.json', dict(baseline_operation='scheduled-old'))
    (tmp_path / 'coordinator').mkdir()
    issuance.write(tmp_path / 'coordinator/transaction.json', dict(operation_id=operation, state='COMMITTED', commit_decided=True))
    monkeypatch.setattr(execution, 'native_observation_binding', lambda value: None)
    monkeypatch.setattr(execution, 'native_observation_root', lambda value: root)
    monkeypatch.setattr(execution, 'boot', lambda: 'offline-boot')
    monkeypatch.setattr(execution.sandbox, 'process_start', lambda pid: 5678)
    monkeypatch.setattr(execution.time, 'monotonic_ns', lambda: 2000000000)
    monkeypatch.setattr(runtime, 'ROOT', tmp_path)
    monkeypatch.setattr(execution, 'unit_snapshot', lambda: dict(units={execution.RENEWAL:
        dict(ActiveState='active' if active else 'inactive', MainPID='44' if active else '0', Result='success')}))
    observed = execution.inspect_native_observation(configuration)
    assert observed['read_only'] and observed['state'] == expected
    assert observed['remaining_seconds'] == execution.LIMIT - 1
    monkeypatch.setattr(execution.time, 'monotonic_ns', lambda: (execution.LIMIT + 2) * 1000000000)
    with pytest.raises(ValueError, match='ISSUANCE_NATIVE_OBSERVATION_WINDOW_EXPIRED'):
        execution.inspect_native_observation(configuration)


def test_publisher_contract_uses_actual_binary_not_inspect_receiver():
    for role in ('NL1', 'NL2'):
        units = runtime.gateway_units(role)
        assert 'receiver.pyz' not in str(units)
        assert '-directory-export /opt/fc-issuance/' + role + '/live/directory.json' in units['fc-test-gateway.service']
        assert '-family-config /opt/fc-issuance/' + role + '/canonical/profile.json' in units['fc-test-gateway.service']
        assert 'User=family-restricted' in units['fc-test-gateway.service']


def test_publisher_lifetime_covers_full_native_host_deadline():
    for role in ('NL1', 'NL2'):
        unit = runtime.gateway_units(role)['fc-test-gateway.service']
        assert '-duration 22600s ' in unit
        assert 'Restart=no' in unit
    assert runtime.NATIVE_EXECUTION_TIMEOUT == 22000


def test_canonical_receiver_source_is_unchanged():
    root = Path(__file__).resolve().parents[1]
    assert issuance.core.digest((root / 'control/friends/profile_snapshot.py').read_bytes()) == issuance.SNAPSHOT_SOURCE_SHA
    assert issuance.core.digest((root / 'scripts/run_serialized_renewal.py').read_bytes()) == issuance.LAUNCHER_SHA


def test_single_main_dispatch_and_no_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, 'JOURNAL', tmp_path)
    monkeypatch.setattr(runtime, 'snapshot_module', lambda: SimpleNamespace(
        SNAPSHOT_REQUEST=dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')))
    context = dict(role='NL1', sandbox_operation='preview-sandbox-' + '1' * 16,
                   generation='new', connection='127.0.0.1 3333 127.0.0.1 22')
    request = dict(schema=1, role='NL', action='acquire', operation_id='scheduled-1797160000-' + '2' * 16,
                   expected_source_sha256=runtime.native.SOURCE_SHA, payload={})
    wire = issuance.core.canonical(dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=request))
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        assert kwargs['input'] == wire and 'snapshot_module().main([])' in command[-1]
        return SimpleNamespace(returncode=0, stdout=issuance.core.canonical(dict(schema=1, role='NL',
            action='acquire', operation_id=request['operation_id'], source_sha256=runtime.native.SOURCE_SHA,
            result='PASS', payload={})))
    assert runtime.dispatch(wire, context, run=run)[0] == 0
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        runtime.dispatch(wire, context, run=run)
    assert len(calls) == 1
    for path in tmp_path.glob('*.json'):
        assert not {'payload', 'stderr', 'private_key', 'request'} & set(json.loads(path.read_bytes()))


def test_capsule_contains_both_receiver_layers(tmp_path):
    result = runtime.stage_capsule(tmp_path)
    assert result['control/friends/profile_snapshot.py'] == issuance.SNAPSHOT_SOURCE_SHA
    assert {'scripts/owner_week_issuance_runtime.py', 'scripts/owner_week_issuance_sandbox.py'} <= set(result)


def initial_consumer_specifications():
    raw = b'[Service]\nBindReadOnlyPaths=/fixture/ssh:/usr/bin/ssh\n'
    transition = dict(override_b64=base64.b64encode(raw).decode(), sha256=issuance.core.digest(raw))
    load = dict(properties=dict(User='fc-load', Group='fc-load', ProtectSystem='strict',
        PrivateTmp='yes', EnvironmentFiles='', SystemCallFilter='~'), transition=transition)
    http = dict(properties=dict(User='root', Group='', ProtectSystem='strict', EnvironmentFiles='',
        SystemCallFilter='~'), transition=transition,
        installed_metadata=dict(environment_files_dbus=dict(type='a(sb)', data=[]),
            identity=dict(Uid=[0, 0, 0, 0], Gid=[0, 0, 0, 0], Groups=[])))
    return load, http


def test_historical_native_configuration_renders_default_root_without_changing_identity():
    from scripts import owner_week_adapter as adapter
    blueprint = os.environ.get('FC_NATIVE_RETAINED_BLUEPRINT')
    if not blueprint:
        pytest.skip('Retained native configuration required; historical format only')
    root = Path(blueprint).parent
    load, http = (json.loads((root / (name + '.json')).read_bytes()) for name in ('load', 'http'))
    assert http['properties']['User'] == '' and http['installed_metadata']['identity']['Uid'] == [0, 0, 0, 0]
    units = execution.native_consumer_units(load, http)
    assert '\nUser=\n' in units[adapter.UNITS['http']]['definition']
    http['installed_metadata']['identity']['Uid'] = [991] * 4
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL_CONSUMER_IDENTITY'):
        execution.native_consumer_units(load, http)


def test_native_initial_consumers_use_actual_daemons_not_generation_pinned_fixture_clients():
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_http_sandbox as http
    units = execution.native_consumer_units(*initial_consumer_specifications())
    assert set(units) == {adapter.UNITS['load'], adapter.UNITS['http']}
    assert 'ExecStart=/usr/bin/python3.14 -I -B ' + load.MONITOR + ' ' + load.CONFIG in units[adapter.UNITS['load']]['definition']
    assert str(http.ARCHIVE) + ' --port 18086 --capture-gate ' in units[adapter.UNITS['http']]['definition']
    assert 'KillMode=mixed\nKillSignal=SIGTERM\nSendSIGKILL=no\nTimeoutStopSec=infinity' in units[adapter.UNITS['http']]['definition']
    assert '--client' not in str(units) and 'qualification' not in str(units)
    configuration = load.native_monitor_configuration()
    assert configuration['nodes'] == {'nl-amsterdam-1': '185.10.158.212', 'nl-amsterdam-2': '185.10.158.196'}
    assert configuration['capacity_basis'] == 'isolated-loopback-test'
    for role in ('NL1', 'NL2'):
        snapshot = load.native_snapshot_configuration(role)
        assert snapshot['gateway_id'] == 'nl-amsterdam-' + role[-1]
        assert snapshot['country'] == 'nl' and snapshot['snapshot'].endswith('/snapshot/snapshot.json')
        assert 'nodes' not in snapshot and 'remote_host' not in snapshot and 'key' not in snapshot
    with pytest.raises(Exception, match='LOAD_NATIVE_SNAPSHOT_ROLE'):
        load.native_snapshot_configuration('RU')


@pytest.mark.parametrize('defect', ['user', 'entrypoint', 'properties', 'override', 'environment-files'])
def test_native_initial_consumer_rendering_refuses_unbound_configuration(defect):
    load, http = copy.deepcopy(initial_consumer_specifications())
    if defect == 'user':
        load['properties']['User'] = 'root'
    elif defect == 'entrypoint':
        http['properties']['ExecStart'] = '/foreign'
    elif defect == 'properties':
        load['properties']['EnvironmentFiles'] = '/foreign'
    elif defect == 'override':
        http['transition']['sha256'] = '0' * 64
    else:
        http['installed_metadata']['environment_files_dbus']['data'] = [['/foreign', False]]
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL_CONSUMER|HTTP_ENVIRONMENT_FILES'):
        execution.native_consumer_units(load, http)


@pytest.fixture
def historical_native_carriers():
    from scripts import owner_week_issuance_images as images
    blueprint = os.environ.get('FC_NATIVE_RETAINED_BLUEPRINT')
    filesystem = os.environ.get('FC_NATIVE_RETAINED_CARRIERS')
    if not blueprint or not filesystem:
        pytest.skip('Historical image public carrier extraction not supplied; not physical acceptance')
    template = images.native_initial_template(issuance.read(blueprint))
    return template, Path(filesystem)


def test_historical_native_initial_carriers_are_real_files_not_generation_acceptance(historical_native_carriers):
    template, filesystem = historical_native_carriers
    observed = execution.read_native_initial_carriers(template, filesystem=filesystem)
    assert observed['read_only'] and observed['accepted_generation'] is False
    assert len(observed['carriers']['files']) == 11 and len(observed['load_view_files']) == 4
    assert all(record['uid'] == record['gid'] == 0 for record in observed['carriers']['files'].values())
    assert not {'owner', 'grant_specs', 'parent_plan', 'local', 'agent_module_b64'} & template.keys()
    assert execution.read_native_initial_carriers(template, filesystem=filesystem) == observed


@pytest.fixture
def offline_initial_unit_states(historical_native_carriers):
    from scripts import owner_week_adapter as adapter
    template, filesystem = historical_native_carriers
    previous = dict(paths=template['paths'], carriers=execution.read_native_initial_carriers(
        template, filesystem=filesystem)['carriers'])
    states = {}
    for role, name in adapter.UNITS.items():
        carrier = 'root' if role in ('renewal', 'directory') else role
        bindings = [(previous['carriers']['roots'][carrier] + '/ssh', '/usr/bin/ssh')]
        bindings += [(template['paths']['sockets'][node], '/run/fc-mesh-owner-control-20261202/' + node + '.sock')
                     for node in issuance.core.NODES]
        states[name] = dict(Id=name, LoadState='loaded', BindPaths='',
            BindReadOnlyPaths=' '.join(':'.join(entry) for entry in bindings),
            ActiveState='inactive' if carrier == 'root' else 'active',
            SubState='dead' if carrier == 'root' else 'running', MainPID='0' if carrier == 'root' else '100')
    for service in (execution.RENEWAL, execution.DIRECTORY):
        name = service.replace('.service', '.timer')
        states[name] = dict(Id=name, LoadState='loaded', ActiveState='inactive', SubState='dead')
    for name in template['paths']['proxy_units'].values():
        states[name] = dict(Id=name, LoadState='loaded', ActiveState='active', SubState='running', MainPID='101')
    return previous, states


def test_initial_catalog_requires_unscheduled_timers_without_relaxing_live_preflight(offline_initial_unit_states):
    from scripts import owner_week_preflight as preflight
    previous, states = offline_initial_unit_states
    execution.validate_native_initial_units(previous, states)
    with pytest.raises(Exception, match='MAINTENANCE_OR_PROXY_NOT_ACTIVE'):
        preflight.validate_bindings(previous, states)


@pytest.mark.parametrize('defect', ['timer-active', 'timer-failed', 'timer-pid', 'writer-active',
    'writer-pid', 'proxy-inactive', 'foreign-binding', 'missing-timer', 'foreign-timer'])
def test_initial_catalog_refuses_started_schedule_or_changed_resources(offline_initial_unit_states, defect):
    previous, states = offline_initial_unit_states
    timer = execution.RENEWAL.replace('.service', '.timer')
    if defect == 'timer-active':
        states[timer].update(ActiveState='active', SubState='waiting')
    elif defect == 'timer-failed':
        states[timer]['ActiveState'] = 'failed'
    elif defect == 'timer-pid':
        states[timer]['MainPID'] = '99'
    elif defect == 'writer-active':
        states[execution.RENEWAL]['ActiveState'] = 'activating'
    elif defect == 'writer-pid':
        states[execution.RENEWAL]['MainPID'] = '99'
    elif defect == 'proxy-inactive':
        states[next(iter(previous['paths']['proxy_units'].values()))]['ActiveState'] = 'inactive'
    elif defect == 'foreign-binding':
        states[execution.RENEWAL]['BindReadOnlyPaths'] = '/foreign:/usr/bin/ssh'
    elif defect == 'missing-timer':
        del states[timer]
    else:
        states['foreign.timer'] = dict(states[timer], Id='foreign.timer')
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL|MAINTENANCE_OR_PROXY_NOT_ACTIVE|CONSUMER_BINDING_CHANGED'):
        execution.validate_native_initial_units(previous, states)


@pytest.mark.parametrize('defect', [None, 'inactive', 'destination', 'socket', 'private', 'schema'])
def test_offline_initial_readonly_route_probe_requires_actual_proxy_readback(monkeypatch, tmp_path, defect):
    nodes = issuance.core.NODES
    old = dict(operation='offline-only', expires_at=12345, ports=dict(nl1=53212, nl2=53196), paths=dict(
        sockets={node: '/run/offline/' + node + '.sock' for node in nodes},
        socket_units={node: node + '.socket' for node in nodes},
        proxy_units={node: node + '.service' for node in nodes}))
    monkeypatch.setattr(execution, 'native_fixture_guard', lambda: ('RU', dict(scope='OFFLINE_ONLY')))
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    monkeypatch.setattr(issuance, 'read', lambda filename: copy.deepcopy(old))
    monkeypatch.setattr(runtime.native, 'imports', lambda: None)
    monkeypatch.setitem(sys.modules, 'production_transport', SimpleNamespace(
        snapshot_command=lambda route: ['/usr/bin/ssh', route['target'], 'restricted-sync']))
    monkeypatch.setattr(execution, 'boot', lambda: 'offline-boot')
    calls = []
    def run(command, *, timeout, data):
        calls.append(command)
        assert timeout == 20 and json.loads(data) == dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')
        assert command[0] == '/usr/bin/ssh' and command[-1] == 'restricted-sync'
        assert command[1] == '-o' and command[2].startswith('ProxyCommand=/usr/bin/python3.14 -I -B ')
        value = dict(schema=1, profile=dict(gateway='offline-public'), directory={})
        if defect == 'private':
            value['profile']['private_key'] = 'OFFLINE_FORBIDDEN_FIELD'
        if defect == 'schema':
            value = dict(status='PASS')
        return SimpleNamespace(stdout=issuance.core.canonical(value))
    def state(name):
        node = name.split('.')[0]
        if name.endswith('.socket'):
            return dict(ActiveState='active', Listen=old['paths']['sockets'][node] + ' (Stream)',
                Triggers='foreign.service' if defect == 'socket' else node + '.service')
        return dict(ActiveState='inactive' if defect == 'inactive' else 'active', MainPID='42',
            InvocationID='offline-invocation', ExecStart='systemd-socket-proxyd 127.0.0.1:' +
            str(22 if defect == 'destination' else old['ports'][node]))
    monkeypatch.setattr(execution.sandbox, 'run', run)
    monkeypatch.setattr(execution.sandbox, 'unit_state', state)
    if defect:
        with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL_ROUTE'):
            execution.native_initial_routes()
        assert not (tmp_path / 'issuance-native-initial-routes.result.json').exists()
    else:
        observed = execution.native_initial_routes()
        assert set(observed['observations']) == set(nodes) and len(calls) == 2
        assert observed['scope'] == 'OFFLINE_ONLY' and observed['scheduled_issuance'] is False
        assert observed['accepted_generation'] is False and observed['production_authorization'] is False
        with pytest.raises(FileExistsError):
            execution.native_initial_routes()
        assert len(calls) == 2


@pytest.mark.parametrize('defect', ['scope', 'production', 'accepted', 'helper', 'window', 'path', 'load-view', 'uid', 'missing'])
def test_historical_initial_carrier_mutations_are_offline_refusals(historical_native_carriers, monkeypatch, tmp_path, defect):
    template, filesystem = historical_native_carriers
    template = copy.deepcopy(template)
    if defect == 'scope':
        template['scope'] = 'PRODUCTION'
    elif defect == 'production':
        template['production_credentials'] = ['forbidden']
    elif defect == 'accepted':
        template['accepted_generation'] = True
    elif defect == 'helper':
        template['approved_helpers']['root/owner_control_ssh.py'] = '0' * 64
    elif defect == 'window':
        template['expires_at'] += 1
    elif defect == 'path':
        template['carrier_roots']['root'] = '/foreign'
    elif defect == 'load-view':
        template['load_view'] = '/foreign'
    elif defect == 'missing':
        filesystem = tmp_path
    else:
        original = issuance.core.binding
        monkeypatch.setattr(issuance.core, 'binding', lambda path: dict(original(path), uid=991))
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL_'):
        execution.read_native_initial_carriers(template, filesystem=filesystem)


@pytest.fixture
def offline_initial_seed(historical_native_carriers, tmp_path):
    from scripts import owner_week_login_sandbox as login
    template, filesystem = historical_native_carriers
    template = copy.deepcopy(template)
    root = Path(os.environ['FC_NATIVE_RETAINED_BLUEPRINT']).parent
    blueprint = issuance.read(root / 'native-rendering-blueprint.json')
    template['helper_bundle'] = blueprint['parent_plan']['successor']['bundle']
    observation = execution.read_native_initial_carriers(template, filesystem=filesystem)
    public = issuance.read(root / 'native-consumer-public-keys.json')
    login_source = os.environ.get('FC_NATIVE_LOGIN_SOURCE')
    if not login_source:
        pytest.skip('Pinned login source required for offline rendering test')
    seed = tmp_path / 'offline-rendering-seed'
    seed.mkdir(mode=0o700)
    package = seed / 'owner-package'
    package.mkdir(mode=0o700)
    identity = seed / 'identity.pub'
    identity.write_bytes((root / 'fresh-ssh/native-admin.pub').read_bytes())
    identity.chmod(0o600)
    pins = seed / 'known-hosts'
    pins.write_text('offline-public-rendering-only\n')
    pins.chmod(0o600)
    owner = dict(schema=1, role='owner', issued_at=template['created_at'], expires_at=template['forward_expires_at'],
        ports=[template['ports'][node] for node in issuance.core.NODES],
        ssh=dict(path='/usr/bin/ssh', **issuance.core.binding('/usr/bin/ssh')),
        key=dict(path=str(identity), **issuance.core.binding(identity)),
        pins=dict(path=str(pins), **issuance.core.binding(pins)), host='root@185.251.89.19', ssh_port=22,
        targets=['185.10.158.212:22', '185.10.158.196:22'],
        guard=template['paths']['guard_package'] + '/continuity_transport.py',
        guard_config=template['paths']['guard_package'] + '/watchdog.json', guard_sha256='0' * 64,
        interpreter='/usr/bin/python3.14')
    issuance.write(package / 'owner.json', owner)
    issuance.write(package / 'continuity_transport.py', base64.b64decode(template['runtime']['source_b64']))
    local = dict(root=str(seed), owner_config_input=dict(path=str(package / 'owner.json'),
        **issuance.core.binding(package / 'owner.json')),
        ssh_binding=owner['ssh'], pins_binding=owner['pins'], public_identity_binding=owner['key'],
        nl_admin_identity=str(identity), agent_socket=login.AGENT)
    documents = execution.native_initial_seed_documents(template, observation, public, owner, local, Path(login_source).read_bytes())
    issuance.write(seed / 'plan.json', documents['plan'])
    issuance.write(seed / 'plan.sha256', documents['rendering_seed']['plan_sha256'].encode())
    return documents, template, seed, blueprint


def test_offline_initial_seed_is_rendering_not_accepted_history(offline_initial_seed):
    documents, template, seed, unused_blueprint = offline_initial_seed
    assert documents['scope'] == 'OFFLINE_RENDERING_SEED_ONLY'
    assert documents['production_authorization'] is documents['accepted_generation'] is False
    previous = documents['rendering_seed']['descriptor']
    assert previous['rendering_only'] and previous['accepted_generation'] is False
    assert previous['operation'] == template['operation'] and previous['simulation_only']
    assert not (seed / 'bootstrap-manifest.json').exists()
    for specifications in previous['grant_specs'].values():
        assert len(specifications) == 3 and len({entry['fingerprint'] for entry in specifications}) == 3


@pytest.fixture
def offline_initial_installation(offline_initial_seed):
    from scripts import owner_week_generation as generation
    from scripts import owner_week_issuance_images as images
    from test_owner_week_native_plan import offline_runtime_profile
    documents, template, seed, blueprint = offline_initial_seed
    old = documents['rendering_seed']['descriptor']
    profile = offline_runtime_profile()
    watchdog = dict(schema=1, role='watchdog', issued_at=template['created_at'],
        expires_at=template['forward_expires_at'], ports=[template['ports'][name] for name in issuance.core.NODES],
        audit=template['paths']['audit'] + '/sessions')
    owner = dict(old['owner'], guard_sha256=issuance.core.digest(issuance.core.canonical(watchdog)))
    issuance.write(seed / 'owner-package/owner.json', owner)
    local = dict(documents['plan']['local'], owner_config_input=dict(path=str(seed / 'owner-package/owner.json'),
        **issuance.core.binding(seed / 'owner-package/owner.json')))
    public = issuance.read(Path(os.environ['FC_NATIVE_RETAINED_BLUEPRINT']).parent / 'native-consumer-public-keys.json')
    documents = execution.native_initial_seed_documents(template, dict(read_only=True, accepted_generation=False,
        carriers=old['carriers'], runtime_bindings=profile), public, owner, local,
        Path(os.environ['FC_NATIVE_LOGIN_SOURCE']).read_bytes())
    plan = documents['plan']
    issuance.write(seed / 'plan.json', plan)
    issuance.write(seed / 'plan.sha256', documents['rendering_seed']['plan_sha256'].encode())
    issuance.write(seed / 'rendering-seed.json', documents)
    route, unused_services, unused_verifier = issuance.core.legacy_components(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    frozen, unused_consumer, unused_renewal, unused_root = route.load_components(plan['successor']['bundle'])
    for role in ('RU', 'NL1', 'NL2'):
        stamp = dict(operation=plan['operation'], plan_sha256=documents['rendering_seed']['plan_sha256'],
            expires_at=plan['expires_at'], scope='DISPOSABLE_INITIAL_INSTALLATION_ONLY', accepted_generation=False,
            boot_id=profile[role]['boot_id'], observed_monotonic_ns=1)
        audit = plan['paths']['audit'] if role == 'RU' else plan['paths']['grants_audit']
        if role == 'RU':
            rendered = issuance.core.render_components(dict(documents['rendering_seed']['descriptor'],
                watchdog=watchdog, login_launcher={}))
            files = [dict(path=value['path'], sha256=value['sha256'], uid=0, gid=0, mode=value['mode'])
                     for name, value in rendered.items() if name.startswith('RU:')]
            record = dict(stamp, result='INITIAL_ROUTE_OBSERVED', files=files, config=watchdog,
                config_sha256=issuance.core.digest(issuance.core.canonical(watchdog)),
                source_sha256=plan['runtime']['sha256'], sockets={name: dict(path=path, dev=1, inode=index + 1,
                    uid=0, gid=982, mode=0o660) for index, (name, path) in enumerate(plan['paths']['sockets'].items())})
        else:
            entries = []
            for path, rows in images.native_initial_authorized_lines(public, plan['expires_at']).items():
                raw = ('\n'.join(rows) + '\n').encode()
                entries.append(dict(path=path, uid=0, gid=979 if path.startswith('/var') else 0,
                    mode=0o640 if path.startswith('/var') else 0o600, bytes_b64=base64.b64encode(raw).decode(),
                    baseline_sha256=issuance.core.digest(raw),
                    added_sha256=[issuance.core.digest(row.encode()) for row in rows if row.startswith('expiry-time=')]))
            record = dict(stamp, result='INITIAL_GRANTS_OBSERVED', entries=entries)
        name = 'initial-route.json' if role == 'RU' else 'initial-grants.json'
        primitive = frozen.ROUTE_CLEANUP if role == 'RU' else frozen.GRANT_CLEANUP
        unit = plan['paths']['expiry_base'] if role == 'RU' else plan['paths']['grant_expiry_base']
        value = dict(stamp, record=record, cleanup_sha256=issuance.core.digest(primitive.encode()),
            timer=dict(expires_at=plan['forward_expires_at'] if role == 'RU' else plan['expires_at'],
                state=dict(Id=unit + '.timer', ActiveState='active')),
            resource_binding=dict(path=audit + '/' + name, sha256=issuance.core.digest(issuance.core.canonical(record)),
                uid=0, gid=0, mode=0o600))
        issuance.write(seed / ('initial-expiry-' + role + '.json'), value)
    previous, manifest = generation.seal_disposable_initial(seed, os.environ['FC_WEEK_SUCCESSOR_TOOLS'],
        os.environ['FC_NATIVE_LOGIN_SOURCE'], template['created_at'] + 100)
    return previous, manifest, seed, template


def test_offline_initial_baseline_reader_uses_distinct_initial_evidence_not_helper_terminals(offline_initial_installation):
    from scripts import owner_week_generation as generation
    from scripts import owner_week_production_contract as contract
    previous, manifest, root, template = offline_initial_installation
    assert previous['initial_installation'] and not previous['rendering_only']
    assert previous['accepted_generation'] is previous['disposable_baseline']['accepted_generation'] is False
    assert manifest['kind'] == generation.INITIAL_INSTALLATION
    assert not (root / 'receipts').exists() and not (root / 'accepted-native.json').exists()
    checked = contract.load_disposable_predecessor(root, os.environ['FC_WEEK_SUCCESSOR_TOOLS'], manifest,
        issuance.core.digest(issuance.core.canonical(manifest)), template['created_at'] + 100)
    assert checked.origin == 'DISPOSABLE_BASELINE'
    bridge, unused_services, verifier = generation.predecessor_modules(previous, os.environ['FC_WEEK_SUCCESSOR_TOOLS'], root)
    plan = bridge.load_plan(root)
    route = bridge.get_route(plan)
    for source in (route.VERIFY_RU, route.VERIFY_GRANTS):
        assert 'INITIAL_EXPIRY_EXECUTABLE_CHANGED' in source and 'INITIAL_EXPIRY_UNIT_OWNERSHIP' in source
        assert 'INITIAL_EXPIRY_INTENT_CHANGED' in source
        compile(route.REMOTE_COMMON + '\nP={}\n' + source, '<offline-initial-readback>', 'exec')
    assert 'initial-route.json' in route.VERIFY_RU and 'initial-grants.json' in route.VERIFY_GRANTS
    reference = verifier._reference(plan)
    program = reference.strict_program(bridge.load_components(plan['successor']['bundle'])[2])
    assert 'CURRENT_NOT_COMMITTED' in program and 'NATIVE_RUNTIME_BOOT_CHANGED' in program
    assert 'CURRENT_ARCHIVE_CHANGED_DURING_VERIFY' in program and 'leaf_sha256=' in program
    assert not (root / 'accepted-native.json').exists()


@pytest.mark.parametrize('defect', ['foreign-grant', 'partial-route', 'accepted-label', 'boot', 'expiry'])
def test_offline_initial_baseline_refuses_mutated_catalog_even_after_rehash(offline_initial_installation, defect):
    from scripts import owner_week_generation as generation
    previous, manifest, root, template = offline_initial_installation
    role = 'NL1' if defect == 'foreign-grant' else 'RU'
    name = 'initial-expiry-' + role + '.json'
    value = issuance.read(root / name)
    if defect == 'foreign-grant':
        entry = value['record']['entries'][0]
        raw = base64.b64decode(entry['bytes_b64'])
        entry['added_sha256'] = [issuance.core.digest(raw.splitlines()[0])]
    elif defect == 'partial-route':
        value['record']['files'].pop()
    elif defect == 'accepted-label':
        value['record']['result'] = 'APPLIED'
    elif defect == 'boot':
        value['boot_id'] = '0' * 36
    else:
        value['timer']['expires_at'] += 1
    value['resource_binding']['sha256'] = issuance.core.digest(issuance.core.canonical(value['record']))
    issuance.write(root / name, value)
    manifest['files'][name] = issuance.core.binding(root / name)
    with pytest.raises(Exception):
        generation.load_disposable_initial(root, manifest, os.environ['FC_WEEK_SUCCESSOR_TOOLS'], template['created_at'] + 100)


def test_offline_initial_seed_renders_existing_native_composition(offline_initial_seed, tmp_path):
    from scripts import owner_week_production_contract as contract
    from scripts import owner_week_production_backend as backend
    from scripts import owner_week_native_plan as native
    documents, template, seed, blueprint = offline_initial_seed
    reference = documents['rendering_seed']
    previous = contract.Predecessor(contract.FrozenDocument.freeze(reference['descriptor']), reference['plan_sha256'],
        reference['evidence_sha256'], tuple(reference['lineage']), reference['origin'])
    inventory = issuance.read(os.environ['FC_WEEK_SUCCESSOR_INVENTORY'])
    units = json.loads(json.dumps(inventory['RU']['units']).replace(blueprint['parent_plan']['operation'], template['operation']))
    tools = Path(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    candidate = contract.issue_candidate(previous, template['created_at'] + 1, 'recovery-20261215-003000-aabbccdd',
        dict(nl1=53212, nl2=53196), units, tools, seed)
    observations = dict(RU=dict(predecessor=dict(operation=template['operation'], plan_sha256=previous.plan_sha256),
        carriers=dict(files=previous.descriptor.value['carriers']['files']),
        prestate=dict(units=units, transaction=dict(state='COMMITTED', commit_decided=True))),
        **{role: dict(owner_absent=True, authorized_keys={entry['path']: {} for entry in previous.descriptor.value['grant_specs'][role]})
           for role in ('NL1', 'NL2')})
    directory = tmp_path / 'offline-native-plan'
    sources = backend.source_manifest()
    plan = native.issue(previous, candidate, documents['plan'], observations, directory, sources)
    directory.mkdir(mode=0o700)
    issuance.write(directory / 'plan.json', plan)
    issuance.write(directory / 'plan.sha256', issuance.core.digest(issuance.core.canonical(plan)).encode())
    composition = native.composition(directory, previous, candidate, tools, sources)
    assert composition['recovery'].manifest['operation'] == candidate.value['operation']
    assert composition['plan']['execution_admission'] == 'NOT_GRANTED_BY_ISSUING_PLAN'
    assert not (directory / 'receipts').exists()


def test_offline_initial_readback_uses_distinct_initial_records_and_actual_definitions(offline_initial_seed):
    documents, unused_template, unused_seed, unused_blueprint = offline_initial_seed
    route, unused_services, unused_verifier = issuance.core.legacy_components(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    frozen, unused_consumers, unused_renewal, unused_root = route.load_components(documents['plan']['successor']['bundle'])
    source = execution.native_initial_readback_source(frozen.READ_RU, dict(nl1=53212, nl2=53196))
    compile(frozen.REMOTE_COMMON + source, '<offline-initial-readback>', 'exec')
    assert 'INITIAL_CARRIERS_OBSERVED' in source and 'INITIAL_BINDINGS_OBSERVED' in source
    assert 'CONSUMERS_REBOUND' not in source and 'APPLIED' not in source
    assert "unit_state(unit,['DropInPaths'])" in source and 'import shlex' in source
    assert '53212' in source and '53196' in source and '48212' not in source and '48196' not in source


@pytest.mark.parametrize('action', [execution.prepare_native_initial_seed, execution.observe_native_initial_consumers])
def test_initial_preparation_refuses_before_writing_without_actual_guest_boundary(monkeypatch, action):
    def refused():
        raise RuntimeError('TEST_NO_ACTUAL_GUEST')
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', refused)
    with pytest.raises(RuntimeError, match='TEST_NO_ACTUAL_GUEST'):
        action({}) if action is execution.prepare_native_initial_seed else action()


def test_native_initial_owner_uses_existing_test_user_bus_and_agent():
    from scripts import owner_week_login_sandbox as login
    command = execution.native_initial_user_command(['systemctl', '--user', 'show', 'sample.service'])
    assert command[:4] == ['runuser', '-u', login.USER, '--']
    assert 'XDG_RUNTIME_DIR=/run/user/' + str(login.UID) in command
    assert 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/' + str(login.UID) + '/bus' in command
    assert 'SSH_AUTH_SOCK=' + login.AGENT in command
    assert command[-4:] == ['systemctl', '--user', 'show', 'sample.service']


def test_native_initial_owner_refuses_non_guest_before_creating_package(monkeypatch):
    def refused():
        raise RuntimeError('TEST_NO_ACTUAL_GUEST')
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', refused)
    with pytest.raises(RuntimeError, match='TEST_NO_ACTUAL_GUEST'):
        execution.start_native_initial_owner({}, {})


@pytest.mark.parametrize('defect', [None, 'finite-only', 'fingerprint', 'source-address'])
def test_offline_initial_grants_pass_the_unchanged_pinned_native_selector(offline_initial_seed, defect):
    from scripts import owner_week_issuance_images as images
    documents, template, unused_seed, unused_blueprint = offline_initial_seed
    root = Path(os.environ['FC_NATIVE_RETAINED_BLUEPRINT']).parent
    public = issuance.read(root / 'native-consumer-public-keys.json')
    rows = images.native_initial_authorized_lines(public, template['expires_at'])
    route, unused_services, unused_verifier = issuance.core.legacy_components(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    frozen, unused_consumers, unused_renewal, unused_root = route.load_components(documents['plan']['successor']['bundle'])
    program = frozen.APPLY_GRANTS
    selector = textwrap.dedent(' ' + program[program.index('additions=[]'):program.index(' after=before+')])
    for path, lines in rows.items():
        plan = copy.deepcopy(documents['plan'])
        if defect == 'finite-only':
            lines = [line for line in lines if line.startswith('expiry-time=')]
        elif defect == 'source-address':
            lines = [line.replace('from="185.251.89.19"', 'from="127.0.0.1"') for line in lines]
        elif defect == 'fingerprint':
            for entry in plan['grant_specs']['NL1']:
                entry['fingerprint'] = 'SHA256:' + base64.b64encode(bytes.fromhex(entry['fingerprint'])).decode().rstrip('=')
        namespace = dict(plan=plan, node='NL1', path=path, before=('\n'.join(lines) + '\n').encode(),
            expiry='20261223000000Z', re=re, hashlib=hashlib, base64=base64, require=issuance.core.require)
        if defect:
            with pytest.raises(Exception, match='PERMANENT_GRANT_SCOPE' if defect == 'source-address' else 'PERMANENT_GRANT_NOT_UNIQUE'):
                exec(compile(selector, '<offline-pinned-grant-selector>', 'exec'), namespace)
            continue
        exec(compile(selector, '<offline-pinned-grant-selector>', 'exec'), namespace)
        added = namespace['additions']
        assert len(added) == (2 if path == '/root/.ssh/authorized_keys' else 1)
        assert all(line.count('expiry-time=') == 1 and 'from=' not in line for line in added)
        assert all(re.fullmatch('[a-f0-9]{64}', entry['fingerprint']) for entry in documents['plan']['grant_specs']['NL1'])
