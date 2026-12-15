import json
import base64
import copy
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_execution as execution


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


def test_publisher_contract_uses_actual_binary_not_inspect_receiver():
    for role in ('NL1', 'NL2'):
        units = runtime.gateway_units(role)
        assert 'receiver.pyz' not in str(units)
        assert '-directory-export /opt/fc-issuance/' + role + '/live/directory.json' in units['fc-test-gateway.service']
        assert '-family-config /opt/fc-issuance/' + role + '/canonical/profile.json' in units['fc-test-gateway.service']
        assert 'User=family-restricted' in units['fc-test-gateway.service']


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
        installed_metadata=dict(environment_files_dbus=dict(type='a(sb)', data=[])))
    return load, http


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
