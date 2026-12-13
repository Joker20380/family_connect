import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance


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
