"""Disposable admission primitives: offline network fixtures and real test signatures."""

import copy
import json
import os
from dataclasses import replace
from pathlib import Path
import subprocess

import pytest

from scripts import owner_week_operator_approval as approval
from scripts import owner_week_production_backend as backend
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_generation as generation
from test_owner_week_operator_approval import signed


@pytest.mark.parametrize('origin', ['DISPOSABLE_BASELINE', 'DISPOSABLE_ACCEPTED_GENERATION', 'OFFLINE_ACCEPTED_GENERATION'])
def test_production_entrypoint_refuses_disposable_or_offline_predecessor_before_signature(origin, monkeypatch):
    monkeypatch.setattr(approval, 'verify_existing_operator', lambda *args: pytest.fail('must not inspect a production key'))
    candidate = contract.FrozenDocument.freeze(dict(predecessor=dict(origin=origin)))
    with pytest.raises(core.Rejected, match='PRODUCTION_REQUIRES_PRODUCTION_PREDECESSOR'):
        contract.authorize_production(None, candidate)


@pytest.mark.parametrize('scope,production', [('FINITE_EMERGENCY_CHANNEL', False), (generation.DISPOSABLE_BASELINE, True)])
def test_disposable_baseline_is_not_selected_by_a_production_manifest(scope, production, tmp_path):
    with pytest.raises(core.Rejected, match='DISPOSABLE_BASELINE_SCOPE'):
        generation.disposable_composition(tmp_path, dict(acceptance_scope=scope, production_authorization=production), tmp_path)


def test_disposable_baseline_requires_its_bound_rendering_context_not_a_flag(tmp_path):
    with pytest.raises(core.Rejected, match='PREDECESSOR_FILE_SCOPE'):
        generation.disposable_composition(tmp_path,
            dict(acceptance_scope=generation.DISPOSABLE_BASELINE, production_authorization=False, files={}), tmp_path)


def test_native_runner_rejects_production_input_before_network_or_signing(tmp_path, monkeypatch):
    from scripts import owner_week_issuance_execution as execution
    filename = tmp_path / 'request.json'
    filename.write_text(json.dumps(dict(scope='PRODUCTION', production_effects=True)))
    filename.chmod(0o600)
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(execution.subprocess, 'run', lambda *args, **kwargs: pytest.fail('must not inspect or dispatch'))
    with pytest.raises(core.Rejected, match='NATIVE_RUNNER_DISPOSABLE_ONLY'):
        execution.native_executor_request(filename)


def test_final_issuance_capsule_contains_the_same_native_executor_sources(tmp_path):
    from scripts import owner_week_issuance_runtime as runtime
    manifest = runtime.stage_capsule(tmp_path / 'capsule')
    native = backend.source_manifest()
    assert {name: manifest['scripts/' + name] for name in native} == native
    assert runtime.verify_capsule(tmp_path / 'capsule', manifest) == manifest


@pytest.mark.parametrize('authorized', [False, True])
@pytest.mark.parametrize('full_binding', [False, True])
def test_technical_dispatch_stops_after_timer_restore_without_wait_or_acceptance(monkeypatch, authorized, full_binding):
    from types import SimpleNamespace
    from scripts import owner_week_backend_primitives as primitives
    executor = object.__new__(backend.StageExecutor)
    executor.native = object.__new__(primitives.PinnedPrimitives)
    executor.native.scoped = {}
    calls = []
    cleanup = dict(cleanup_confirmed=True, os_exit=0)
    if full_binding:
        executor.native._full_login_binding = backend.full_login.SCHEMA
    monkeypatch.setattr(backend.full_login, 'close', lambda instance: calls.append(instance) or cleanup)
    executor.authorization = object.__new__(approval.DisposableApprovalRequest) if authorized else None
    if authorized:
        object.__setattr__(executor.authorization, 'configuration', contract.FrozenDocument.freeze(
            dict(technical_pre_switch=True)))
    executor.candidate = contract.FrozenDocument.freeze(dict(operation='offline-only'))
    executor.admission = None
    count = contract.adapter.STAGES.index('OBSERVE_SCHEDULED_SERVICES')
    state = dict(unknown=[], reservation={'scope': 'OFFLINE_ONLY'}, intents=[{} for unused in range(count)],
        effective_terminals=[dict(outcome='APPLIED') for unused in range(count)])
    executor.store = SimpleNamespace(inspect_operation=lambda operation: state)
    monkeypatch.setattr(backend.transition, 'verify_journal', lambda *args: None)
    monkeypatch.setattr(executor, 'execute_native_stage', lambda *args: pytest.fail('must not dispatch beyond technical bound'))
    if authorized:
        result = executor.continue_native_execution(technical=True)
        assert result == dict(state=state, technical_complete=True, physical_qualification=False,
            login_cleanup=cleanup if full_binding else None)
        assert calls == ([executor] if full_binding else [])
        if full_binding:
            for refused in (None, {}, dict(cleanup_confirmed=False, os_exit=0),
                    dict(cleanup_confirmed=True, os_exit=1), dict(cleanup_confirmed=True, os_exit=False)):
                cleanup = refused
                with pytest.raises(core.Rejected, match='NATIVE_TECHNICAL_LOGIN_CLEANUP_UNKNOWN'):
                    executor.continue_native_execution(technical=True)
            def late_failure(instance):
                raise RuntimeError('late cleanup publication failure')
            monkeypatch.setattr(backend.full_login, 'close', late_failure)
            with pytest.raises(RuntimeError, match='late cleanup publication failure'):
                executor.continue_native_execution(technical=True)
    else:
        with pytest.raises(core.Rejected, match='NATIVE_TECHNICAL_DISPOSABLE_ONLY'):
            executor.continue_native_execution(technical=True)


def test_offline_post_switch_material_wait_does_not_dispatch_or_refresh_admission(monkeypatch):
    from scripts import owner_week_backend_primitives as primitives
    native = object.__new__(primitives.PinnedPrimitives)
    native.authorization = object.__new__(approval.DisposableApprovalRequest)
    native.scoped = dict(candidate=contract.FrozenDocument.freeze(dict(operation='offline-only')))
    observations = iter(['WAITING_FOR_NATURAL_ISSUANCE', 'COMMITTED_NEW_TRANSACTION'])
    calls = []
    def observe(action):
        calls.append(action)
        return dict(read_only=True, operation='offline-only', state=next(observations), remaining_seconds=100) if action == 'inspect' else {}
    monkeypatch.setattr(native, 'native_issuance_observer', observe)
    monkeypatch.setattr(native, 'readback', lambda stage: dict(stage=stage, scope='OFFLINE_ONLY'))
    monkeypatch.setattr(primitives.time, 'sleep', lambda seconds: None)
    result = native.observe_native_current_material()
    assert calls == ['inspect', 'inspect', 'finish']
    assert result == dict(stage='VERIFY_CURRENT_MATERIAL', scope='OFFLINE_ONLY')


@pytest.fixture
def network():
    expected = dict(role='NL1', boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', host_public_sha256='1' * 64,
        links={'52:54:00:87:01:02': dict(address='185.10.158.212', peer='10.87.1.1')})
    observed = dict(role='NL1', boot_id=expected['boot_id'], marker='NO_PRODUCTION_AUTHORITY', pid1='systemd',
        virtio=['vport1p1'], devices=['vport1p1'], authority_sha256='2' * 64, host_public_sha256='1' * 64,
        observed_at=100, read_only=True, routes6=[], links=[dict(ifname='lo', link_type='loopback'),
        dict(ifname='eth0', link_type='ether', address='52:54:00:87:01:02', flags=['UP', 'LOWER_UP'],
        addr_info=[dict(family='inet', local='185.10.158.212', prefixlen=32)])],
        routes=[dict(dst='10.87.1.1', dev='eth0', prefsrc='185.10.158.212'),
        dict(dst='185.10.158.212', dev='eth0', type='local', table='local')])
    return observed, expected


def test_offline_network_requires_actual_guest_interfaces_routes_and_identity(network):
    observed, expected = network
    result = approval.verify_disposable_network(observed, expected, '2' * 64, 101)
    assert result['evidence_sha256'] == contract.sha(observed)
    compile(approval.DISPOSABLE_READBACK, '<disposable-readback>', 'exec')


@pytest.mark.parametrize('field,value,reason', [('devices', [], 'devices'), ('pid1', 'other', 'pid1'),
    ('read_only', False, 'read_only'), ('observed_at', 102, 'freshness'), ('observed_at', 71, 'freshness')])
def test_identity_refusal_identifies_role_and_failed_guard_without_weakening_it(network, field, value, reason):
    observed, expected = network
    observed[field] = value
    with pytest.raises(core.Rejected, match='DISPOSABLE_TARGET_IDENTITY:NL1:' + reason + ':observed_at='):
        approval.verify_disposable_network(observed, expected, '2' * 64, 101)


@pytest.mark.parametrize('elapsed', [0, 29_999_999_999, -1, 30_000_000_000, True])
def test_authenticated_boundary_freshness_uses_measured_round_trip(network, elapsed):
    observed, expected = network
    observed['observed_at'] = 102
    if type(elapsed) is int and 0 <= elapsed < 30_000_000_000:
        approval.verify_disposable_network(observed, expected, '2' * 64, 101, authenticated_elapsed_ns=elapsed)
    else:
        with pytest.raises(core.Rejected, match='freshness'):
            approval.verify_disposable_network(observed, expected, '2' * 64, 101, authenticated_elapsed_ns=elapsed)


@pytest.mark.parametrize('bad_role', ['RU', 'NL1', 'NL2'])
@pytest.mark.parametrize('fault', [None, 'foreign', 'missing', 'incomplete', 'late'])
def test_parallel_disposable_targets_require_every_authenticated_response(network, monkeypatch, bad_role, fault):
    import copy
    import threading
    from types import SimpleNamespace
    observed, expected = network
    barrier = threading.Barrier(3)
    config = dict(authority_sha256='2' * 64, targets={
        role: dict(expected, role=role) for role in ('RU', 'NL1', 'NL2')})
    clock = threading.local()
    def monotonic_ns():
        clock.calls = getattr(clock, 'calls', 0) + 1
        return 30_000_000_001 if getattr(clock, 'late', False) and clock.calls > 1 else clock.calls
    def remote_json(plan, role, program, payload, timeout):
        assert program == approval.DISPOSABLE_READBACK and timeout == 15
        barrier.wait(timeout=3)
        result = dict(copy.deepcopy(observed), role=role)
        if role == bad_role:
            if fault == 'foreign':
                result['boot_id'] = '0' * 36
            elif fault == 'missing':
                raise TimeoutError('missing authenticated response')
            elif fault == 'incomplete':
                del result['authority_sha256']
            elif fault == 'late':
                clock.late = True
        return result
    monkeypatch.setattr(approval.time, 'monotonic_ns', monotonic_ns)
    route = SimpleNamespace(remote_json=remote_json)
    if fault:
        with pytest.raises((core.Rejected, TimeoutError, KeyError)):
            approval.read_disposable_targets(route, {}, config)
    else:
        result = approval.read_disposable_targets(route, {}, config)
        assert set(result) == {'RU', 'NL1', 'NL2'}
        assert all(result[role]['role'] == role for role in result)


def test_actual_iproute_family_and_disposable_tun_are_checked_in_isolated_namespace():
    image = os.environ.get('FC_TEST_PUBLICATION_IMAGE')
    if not image:
        pytest.skip('Pinned isolated publication image required')
    program = r'''
import json,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,'/source')
from scripts import owner_week_operator_approval as approval
def checked(*arguments):
 return subprocess.run(arguments,capture_output=True,check=True,timeout=10).stdout
checked('/usr/sbin/ip','link','add','eth0','type','dummy')
checked('/usr/sbin/ip','link','set','eth0','address','52:54:00:87:01:02')
checked('/usr/sbin/ip','link','set','eth0','up')
checked('/usr/sbin/ip','address','add','185.10.158.212/32','dev','eth0')
checked('/usr/sbin/ip','route','add','185.251.89.19/32','dev','eth0','src','185.10.158.212')
checked('/usr/sbin/ip','tuntap','add','dev','fcopen31','mode','tun')
checked('/usr/sbin/ip','link','set','fcopen31','up')
checked('/usr/sbin/ip','-6','address','add','fe80::1234/64','dev','fcopen31')
for name,value in [('fc-fixture-role','NL1'),('fc-owner-kvm-test','NO_PRODUCTION_AUTHORITY'),
                   ('fc-native-authority.pem','offline authority'),('fc-native-host.pub','offline host')]:
 Path('/etc',name).write_text(value)
observed=json.loads(checked(sys.executable,'-I','-B','-c',approval.DISPOSABLE_READBACK))
assert all(':' not in item['dst'] for item in observed['routes']),observed['routes']
assert any(item.get('dev')=='fcopen31' for item in observed['routes6']),observed['routes6']
observed.update(pid1='systemd',virtio=['vport1p1'],devices=['vport1p1'])
expected=dict(role='NL1',boot_id=observed['boot_id'],host_public_sha256=observed['host_public_sha256'],
 links={'52:54:00:87:01:02':dict(address='185.10.158.212',peer='185.251.89.19')})
approval.verify_disposable_network(observed,expected,observed['authority_sha256'],int(time.time()))
print(json.dumps(dict(scope='OFFLINE_IDENTITY_WITH_REAL_ISOLATED_NETWORK',physical_acceptance=False,
 production_authorization=False,ipv4_routes=len(observed['routes']),ipv6_routes=len(observed['routes6']))))
'''
    command = ['docker', 'run', '--rm', '--network', 'none', '--read-only', '--cap-add', 'NET_ADMIN',
        '--device', '/dev/net/tun', '--tmpfs', '/etc:rw,noexec,nosuid,size=8m',
        '--tmpfs', '/tmp:rw,noexec,nosuid,size=32m', '--cpus', '1', '--memory', '256m', '--pids-limit', '64',
        '-v', str(Path(approval.__file__).resolve().parents[1]) + ':/source:ro',
        '--entrypoint', '/usr/bin/python3.14', image, '-I', '-B', '-c', program]
    result = subprocess.run(command, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr.decode()
    assert json.loads(result.stdout)['physical_acceptance'] is False


@pytest.mark.parametrize('defect', [None, 'foreign-tun', 'external-ipv6', 'default-ipv6', 'tun-ipv4', 'tun-global-ipv6'])
def test_disposable_tun_allows_only_its_observed_link_local_network(network, defect):
    observed, expected = network
    tunnel = dict(ifname='fcopen31', link_type='none', linkinfo=dict(info_kind='tun', info_data=dict(type='tun')),
        addr_info=[dict(family='inet6', local='fe80::1234', prefixlen=64, scope='link')])
    observed['links'].append(tunnel)
    observed['routes6'] = [dict(dst='fe80::/64', dev='fcopen31'),
        dict(dst='ff00::/8', dev='fcopen31', table='local', type='multicast')]
    if defect == 'foreign-tun':
        observed['routes6'][0]['dev'] = 'foreign0'
    elif defect == 'external-ipv6':
        observed['routes6'][0]['dst'] = '2001:db8::/32'
    elif defect == 'default-ipv6':
        observed['routes6'][0]['dst'] = 'default'
    elif defect == 'tun-ipv4':
        tunnel['addr_info'] = [dict(family='inet', local='192.0.2.1', prefixlen=24, scope='global')]
    elif defect == 'tun-global-ipv6':
        tunnel['addr_info'][0].update(local='2001:db8::1', scope='global')
    if defect is None:
        approval.verify_disposable_network(observed, expected, '2' * 64, 101)
    else:
        with pytest.raises(core.Rejected):
            approval.verify_disposable_network(observed, expected, '2' * 64, 101)


@pytest.mark.parametrize('change', ['default4', 'default6', 'external6', 'gateway', 'extra_route', 'extra_interface',
    'address', 'source', 'mac', 'boot', 'hostkey', 'authority', 'marker', 'virtual', 'old', 'role'])
def test_offline_network_isolation_refuses_unproven_or_external_paths(network, change):
    observed, expected = network
    if change == 'default4':
        observed['routes'].append(dict(dst='default', dev='eth0'))
    elif change == 'default6':
        observed['routes6'].append(dict(dst='default', dev='eth0'))
    elif change == 'external6':
        observed['routes6'].append(dict(dst='2001:db8::/32', dev='eth0'))
    elif change == 'gateway':
        observed['routes'][0]['gateway'] = '10.87.1.254'
    elif change == 'extra_route':
        observed['routes'].append(dict(dst='185.251.89.19', dev='eth0'))
    elif change == 'extra_interface':
        observed['links'].append(dict(ifname='wlan0', link_type='ether', address='00:00:00:00:00:01'))
    elif change == 'address':
        observed['links'][1]['addr_info'][0]['local'] = '192.168.1.2'
    elif change == 'source':
        observed['routes'][0]['prefsrc'] = '192.168.1.2'
    elif change == 'mac':
        observed['links'][1]['address'] = '00:00:00:00:00:01'
    elif change == 'boot':
        observed['boot_id'] = 'b' * 36
    elif change == 'hostkey':
        observed['host_public_sha256'] = 'a' * 64
    elif change == 'authority':
        observed['authority_sha256'] = 'a' * 64
    elif change == 'marker':
        observed['marker'] = 'PRODUCTION'
    elif change == 'virtual':
        observed['virtio'] = []
    elif change == 'old':
        observed['observed_at'] = 1
    else:
        observed['role'] = 'RU'
    with pytest.raises(core.Rejected):
        approval.verify_disposable_network(observed, expected, '2' * 64, 101)


@pytest.fixture
def disposable(signed, network):
    commands = {stage: [dict(stage=stage, scope='OFFLINE_SIGNATURE_TEST')] for stage in contract.adapter.STAGES}
    targets = {role: dict(network[1], role=role, boot_id=str(index) * 8 + '-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
               for index, role in enumerate(('RU', 'NL1', 'NL2'), 1)}
    config = contract.FrozenDocument.freeze(dict(scope=approval.DISPOSABLE_SCOPE,
        operation=signed['candidate'].value['operation'], targets=targets, production_credentials=[],
        network_mode='QEMU_DIRECT_LINKS_NO_DEFAULT_ROUTE'))
    path = signed['scratch'] / 'disposable-statement'
    request = approval.DisposableApprovalRequest(path, path.with_suffix('.sig'),
        signed['previous'].descriptor.value['owner']['key'], signed['candidate'], signed['previous'], commands,
        backend.source_manifest(), '4' * 64, config, signed['scratch'])
    path.write_bytes(core.canonical(approval.disposable_statement(request, 100, 500)))
    path.chmod(0o600)
    subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', str(signed['scratch'] / 'disposable-key'),
        '-n', approval.DISPOSABLE_NAMESPACE, str(path)], check=True, capture_output=True, timeout=10)
    request.signature_path.chmod(0o600)
    return request


@pytest.mark.parametrize('defect', ['stage', 'index', 'duplicate', 'boundary', 'probe'])
def test_offline_test_interruption_cannot_select_an_unbounded_or_foreign_point(disposable, defect):
    point = dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK')
    config = disposable.configuration.value
    config.update(interruptions=[point], concurrency_probe=dict(point))
    if defect == 'stage':
        point['stage'] = 'ACCEPT_NEW_GENERATION'
    elif defect == 'index':
        point['index'] = 999
    elif defect == 'duplicate':
        config['interruptions'].append(dict(point))
    elif defect == 'boundary':
        point['boundary'] = 'BEFORE_AUTHORIZATION'
    else:
        config['concurrency_probe']['index'] = 1
    request = replace(disposable, configuration=contract.FrozenDocument.freeze(config))
    with pytest.raises(core.Rejected, match='DISPOSABLE_(INTERRUPTION|CONCURRENCY)'):
        approval.disposable_statement(request, 100, 500)


def test_offline_test_interruption_plan_is_bound_by_signature(disposable):
    point = dict(stage='PREPARE_NEW_GENERATION', index=0, boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK')
    config = disposable.configuration.value
    config.update(interruptions=[point], concurrency_probe=dict(point))
    request = replace(disposable, configuration=contract.FrozenDocument.freeze(config))
    value = approval.disposable_statement(request, 100, 500)
    assert value['configuration_sha256'] == request.configuration.sha256
    assert value['qualification'] == 'NOT_YET_PROVEN' and value['production_effects_authorized'] is False
    with pytest.raises(core.Rejected, match='DISPOSABLE_STATEMENT_OR_WINDOW'):
        approval.verify_disposable_signature(request, 101)


def test_no_production_interruption_hook(monkeypatch):
    controller = object.__new__(backend.StageExecutor)
    controller.authorization = None
    monkeypatch.setattr(backend.os, 'kill', lambda *args: pytest.fail('must never signal production'))
    assert controller.disposable_interruption('SWITCH_CONSUMERS', 0, 'AFTER_EFFECT_BEFORE_DURABLE_ACK', {}) is None


def test_test_signature_is_not_production_permission_or_physical_qualification(disposable):
    result = approval.verify_disposable_signature(disposable, 200)
    assert result['production_effects_authorized'] is False
    assert result['qualification'] == 'NOT_YET_PROVEN'
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        approval.verify_existing_operator(disposable, 200)
    production = approval.ProductionApprovalRequest(disposable.statement_path, disposable.signature_path,
        disposable.candidate, disposable.previous, disposable.commands, disposable.scratch)
    with pytest.raises(core.Rejected, match='OPERATOR_KEY_NOT_PINNED'):
        approval.verify_existing_operator(production, 200)


@pytest.mark.parametrize('change', ['runner', 'config', 'capsule', 'command', 'production_key', 'incomplete', 'expiry'])
def test_test_admission_binds_exact_source_runner_configuration_and_window(disposable, change):
    now = 200
    if change == 'runner':
        disposable = replace(disposable, runner_sha256='5' * 64)
    elif change == 'config':
        config = disposable.configuration.value
        config['targets']['RU']['boot_id'] = 'b' * 36
        disposable = replace(disposable, configuration=contract.FrozenDocument.freeze(config))
    elif change == 'capsule':
        disposable = replace(disposable, capsule={})
    elif change == 'command':
        commands = copy.deepcopy(disposable.commands)
        commands['SWITCH_CONSUMERS'][0]['scope'] = 'FOREIGN'
        disposable = replace(disposable, commands=commands)
    elif change == 'production_key':
        disposable = replace(disposable, test_public_key=dict(disposable.test_public_key,
            sha256=approval.OPERATOR_PUBLIC_KEY_SHA256))
    elif change == 'incomplete':
        commands = dict(disposable.commands, ACCEPT_NEW_GENERATION=[])
        disposable = replace(disposable, commands=commands)
    else:
        now = 500
    with pytest.raises(core.Rejected):
        approval.verify_disposable_signature(disposable, now)
