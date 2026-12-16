import base64
import copy
import json
import os
from pathlib import Path
import time

import pytest

from scripts import emergency_owner_recovery as emergency
from scripts import emergency_owner_qualification as qualification


@pytest.fixture
def prepared():
    location = os.environ.get('FC_EMERGENCY_REVIEW_ROOT')
    if not location:
        pytest.skip('Requires the private emergency review inputs')
    root = Path(location)
    services = qualification.module(root / 'bundle-03/fc_week_services.py')
    return services, services.Recovery(root / 'plan-03', route_script=root / 'bundle-03/fc_week_route.py')


def test_exact_pinned_sources():
    if not emergency.FROZEN.exists():
        pytest.skip('Requires retained accepted helper sources')
    tools, frozen, hashes = emergency.checked_sources()
    assert set(tools) == set(emergency.TOOL_HASHES)
    assert all(emergency.digest(frozen[name]) == expected for name, expected in hashes.items())


def test_actual_carrier_bytes_unchanged(prepared):
    services, recovery = prepared
    output = services.build_carriers(recovery.plan)
    assert len(output['files']) == 11
    for path, entry in recovery.plan['carriers']['files'].items():
        if path.endswith(('.py', '.pyz')):
            target = output['mapping'][str(Path(path).parent)] + '/' + Path(path).name
            assert output['files'][target]['bytes_b64'] == entry['bytes_b64']
    for role, config in output['configs'].items():
        assert config['expires_at'] == recovery.plan['expires_at']
        assert config['issued_at'] == recovery.plan['created_at']
        if role == 'http':
            assert config['stop_dispatch_at'] == config['expires_at'] - 30


def test_renderer_preserves_non_mount_properties(prepared):
    services, recovery = prepared
    result = qualification.transition(services, recovery, recovery.manifest, recovery.plan['paths'])
    assert len(result) == 4
    for entry in result.values():
        text = base64.b64decode(entry['override_b64']).decode()
        assert '[Service]' in text
        assert 'ExecStart' not in text
        assert 'Environment' not in text
        assert '/usr/bin/ssh' in text


@pytest.mark.parametrize('change', ['operation', 'ports', 'too_long', 'expired', 'schema'])
def test_emergency_scope_rejects_changes(prepared, change):
    unused, recovery = prepared
    plan = copy.deepcopy(recovery.plan)
    if change == 'operation':
        plan['predecessor']['operation'] = 'foreign'
    elif change == 'ports':
        plan['emergency']['ports']['nl1'] = 1
    elif change == 'too_long':
        plan['expires_at'] = plan['created_at'] + 86401
        plan['forward_expires_at'] = plan['expires_at'] - 1
    elif change == 'expired':
        plan['created_at'] = int(time.time()) - 90000
        plan['expires_at'] = plan['created_at'] + 86400
        plan['forward_expires_at'] = plan['expires_at'] - 1
    else:
        plan['schema'] = 'fc-active-week-route-plan-v1'
    scope = dict(require=emergency.require, os=type('Identity', (), {'geteuid': lambda: 0}), time=time)
    exec(emergency.EMERGENCY_GUARD, scope)
    with pytest.raises(RuntimeError):
        scope['emergency_transport_guard'](plan, 'RU')


def test_unknown_never_replays(prepared, tmp_path):
    unused, recovery = prepared
    plan = copy.deepcopy(recovery.plan)
    plan['local']['root'] = str(tmp_path)
    for name in ('journal', 'receipts'):
        (tmp_path / name).mkdir(mode=0o700)
    count = []

    def effect():
        count.append(True)
        raise TimeoutError('ACK_LOST')

    with pytest.raises(TimeoutError):
        recovery.route._once(plan, 'prepare', effect)
    with pytest.raises(RuntimeError):
        recovery.route._once(plan, 'prepare', effect)
    assert count == [True]
    assert (tmp_path / 'journal/prepare.intent.json').exists()


def test_receipted_effect_not_repeated(prepared, tmp_path):
    unused, recovery = prepared
    plan = copy.deepcopy(recovery.plan)
    plan['local']['root'] = str(tmp_path)
    for name in ('journal', 'receipts'):
        (tmp_path / name).mkdir(mode=0o700)
    count = []

    def effect():
        count.append(True)
        return {'observed': True}

    first = recovery.route._once(plan, 'prepare', effect)
    second = recovery.route._once(plan, 'prepare', effect)
    assert first == second
    assert count == [True]


def test_expired_predecessor_cannot_be_rollback(prepared):
    unused, recovery = prepared
    with pytest.raises(RuntimeError, match='EXPIRED_PREDECESSOR_NOT_A_ROLLBACK_TARGET'):
        recovery.successor.verify_predecessor(recovery.plan)


def test_real_entrypoint_sources_compile(prepared):
    unused, recovery = prepared
    recovery._check_sources()
    for name in ('PREPARE_ROUTE', 'APPLY_GRANTS', 'VERIFY_RU', 'STATUS_REMOTE'):
        compile(recovery.route.REMOTE_COMMON + '\nP={}\n' + getattr(recovery.route, name), name, 'exec')
    assert str(recovery.plan['emergency']['ports']['nl1']) in recovery.route.PREPARE_ROUTE
    assert str(recovery.plan['emergency']['ports']['nl2']) in recovery.route.PREPARE_ROUTE
    assert '49212' not in recovery.route.PREPARE_ROUTE
