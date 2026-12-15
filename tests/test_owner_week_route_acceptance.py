"""Offline route readback fixtures, not a physical route qualification."""

import ast
import base64
import copy
from dataclasses import asdict, replace
import datetime
import json
import os
import re
import shlex

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_adapter as adapter
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_native_plan as native
from scripts import owner_week_production_contract as contract
from scripts import owner_week_production_backend as backend
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


@pytest.fixture
def route_observation(prepared_route, forwarded_route):
    original, _, _, _ = prepared_route
    verifier = copy.copy(original)
    plan = verifier.plan
    started = plan['created_at']
    dependencies = {}
    snapshots = {}
    route_intent = dict(forwarded_route[0].stage_intent, stage='STAGE_NEW_ROUTE')
    for stage, fixtures in (('PREPARE_NEW_GENERATION', []),
                            ('STAGE_NEW_ROUTE', [prepared_route, forwarded_route])):
        dependencies[stage] = dict(stage_intent=route_intent, terminal_sha256='5' * 64, commands=[])
        snapshots[stage] = dict(terminal_sha256='5' * 64, commands=[])
        for reader, command, intent, envelope in fixtures:
            intent = dict(intent, stage_intent_sha256=contract.sha(route_intent))
            reader = copy.copy(reader)
            reader.stage_intent = route_intent
            reader.stage_intent_sha256 = contract.sha(route_intent)
            envelope = reader.envelope(command, intent, envelope['observation'])
            dependencies[stage]['commands'].append(dict(command=command, intent=intent))
            snapshots[stage]['commands'].append(dict(intent=intent, evidence=envelope))
    stage = 'PREPARE_NEW_GENERATION'
    grant_intent = dict(route_intent, stage=stage, runtime_units={}, resource_expectations={})
    dependencies[stage]['stage_intent'] = grant_intent
    grant_reader = copy.copy(verifier)
    grant_reader.stage_intent = grant_intent
    grant_reader.stage_intent_sha256 = contract.sha(grant_intent)
    audit = plan['paths']['grants_audit']
    base = plan['paths']['grant_expiry_base']
    for node in ('NL1', 'NL2'):
        command = primitives.Command(stage, 'grants-' + node, node, 'PINNED_SCOPED_STDIN_PROGRAM', (), (),
                                     True, '2' * 64, plan['_sha256'])
        intent = dict(operation=plan['operation'], recorded_at=started, admission_sha256='3' * 64,
            stage_intent_sha256=grant_reader.stage_intent_sha256, command=asdict(command))
        files, entries = {}, []
        for index, (path, spec) in enumerate(acceptance.expected_grants(plan, node).items()):
            before = {key: spec['before'][key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
            entries.append(dict(before, index=index, after_sha256=spec['after_sha256'], added_sha256=spec['added_sha256']))
            files[path] = dict(current=dict(before, sha256=spec['after_sha256']), line_hashes=spec['line_hashes'],
                metadata=dict(uid=before['uid'], gid=before['gid'], mode=before['mode'], inode=index + 10,
                              regular=True, nlink=1),
                before=dict(path=audit + '/' + str(index) + '-before', sha256=before['sha256'], uid=0, gid=0, mode=0o600),
                after=dict(path=audit + '/' + str(index) + '-after', sha256=spec['after_sha256'], uid=0, gid=0, mode=0o600))
        record = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], expires_at=plan['expires_at'], entries=entries)
        units = {suffix: dict(Id=base + suffix, LoadState='loaded',
            FragmentPath='/run/systemd/transient/' + base + suffix, MainPID='0',
            InvocationID='a' * 32 if suffix == '.timer' else '') for suffix in ('.timer', '.service')}
        calendar = datetime.datetime.fromtimestamp(plan['expires_at'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        units['.timer'].update(ActiveState='active', SubState='waiting', Triggers=base + '.service',
                              TimersCalendar='{ OnCalendar=' + calendar + ' ; next_elapse=0 }')
        units['.service'].update(ActiveState='inactive', ExecStart='path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I ' +
                                audit + '/grant_cleanup.py ' + audit + ' ; ignore_errors=no')
        observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], node=node, read_only=True,
            observed_at=started + 1, monotonic_ns=1000000000, boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            audit=dict(directory=True, uid=0, gid=0, mode=0o700, inode=1), intent=record, files=files, units=units,
            intent_binding=dict(path=audit + '/grant-intent.json', sha256=contract.sha(record), uid=0, gid=0, mode=0o600),
            cleanup=dict(path=audit + '/grant_cleanup.py', sha256=verifier.cleanup_sha256, uid=0, gid=0, mode=0o600),
            unit_files={suffix: dict(binding=dict(path=unit['FragmentPath'], uid=0, gid=0, mode=0o644, sha256='6' * 64),
                metadata=dict(regular=True, nlink=1, inode=4, uid=0, gid=0, mode=0o644)) for suffix, unit in units.items()})
        dependencies[stage]['commands'].append(dict(command=command, intent=intent))
        snapshots[stage]['commands'].append(dict(intent=intent, evidence=grant_reader.envelope(command, intent, observed)))
    verifier.dependencies = dependencies
    verifier.stage_intent = dict(stage='VERIFY_NEW_ROUTE')
    verifier.stage_intent_sha256 = contract.sha(verifier.stage_intent)
    command = primitives.Command('VERIFY_NEW_ROUTE', 'route-readback', 'OWNER+RU+NL1+NL2',
        'INDEPENDENT_NATIVE_ROUTE_OBSERVATIONS', (), (), False, verifier.source_sha256, plan['_sha256'])
    intent = dict(operation=plan['operation'], recorded_at=started, admission_sha256='3' * 64,
        stage_intent_sha256=verifier.stage_intent_sha256, command=asdict(command))
    observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
        observed_at=started + 2, observations_started_at=started, monotonic_ns=1000000000,
        boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', dependencies=snapshots)
    return verifier, command, intent, verifier.envelope(command, intent, observed)


def test_offline_route_observation_revalidates_route_facts_not_producer_result(route_observation):
    verifier, command, intent, evidence = route_observation
    result = verifier.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert result['resources'] == {}
    assert result['observation_kind'] == 'READ_ONLY_ROUTE_RESOURCES'
    assert len(result['dependencies']['STAGE_NEW_ROUTE']['commands']) == 2


@pytest.mark.parametrize('changed', ['missing_stage', 'missing_command', 'terminal', 'intent',
                                  'stale', 'foreign_listener', 'producer_only', 'effect'])
def test_offline_route_observation_rejects_partial_or_stale_dependency(route_observation, changed):
    verifier, command, intent, evidence = route_observation
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    route = observed['dependencies']['STAGE_NEW_ROUTE']
    if changed == 'missing_stage':
        observed['dependencies'].pop('PREPARE_NEW_GENERATION')
    elif changed == 'missing_command':
        route['commands'].pop()
    elif changed == 'terminal':
        route['terminal_sha256'] = '9' * 64
    elif changed == 'intent':
        route['commands'][0]['intent']['recorded_at'] -= 1
    elif changed == 'stale':
        observed['observations_started_at'] = observed['observed_at']
    elif changed == 'foreign_listener':
        route['commands'][1]['evidence']['observation']['RU']['listeners'][0]['port'] += 1
    elif changed == 'producer_only':
        route['commands'][1]['evidence']['observation'] = dict(result='PASS')
    else:
        command = replace(command, modifying=True)
        intent = dict(intent, command=asdict(command))
        evidence = verifier.envelope(command, intent, observed)
    with pytest.raises((core.Rejected, KeyError)):
        verifier.verify(command, intent, evidence, observed['observed_at'])


def test_read_only_terminal_has_observation_not_invented_effect():
    terminal = dict(stage='VERIFY_NEW_ROUTE', event_kind='READ_ONLY_OBSERVATION',
                    observation_sequence=42, observation_at=101)
    assert transition.terminal_event(terminal) == (42, 101)
    for change in (dict(effect_at=101), dict(effect_sequence=42), dict(stage='SWITCH_CONSUMERS')):
        with pytest.raises(core.Rejected):
            transition.terminal_event(dict(terminal, **change))


def test_offline_boundary_keeps_controller_distinct_from_remote_session(forwarded_route, monkeypatch):
    reader, command, intent, evidence = forwarded_route
    resources = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])['resources']
    catalog = {identity: spec for identity, spec in transition.resource_catalog(reader.candidate.value['generation']).items()
               if spec['category'] == 'ports'}
    resources = {identity: resources[identity] for identity in catalog}
    stage_intent = dict(reader.stage_intent, resource_expectations=catalog)
    terminal = dict(intent=stage_intent, resources=resources, terminal_sha256='5' * 64, intent_sha256='6' * 64)
    monkeypatch.setattr(transition, 'resource_catalog', lambda generation: catalog)
    monkeypatch.setattr(transition, 'verify_journal', lambda *args: {'STAGE_NEW_ROUTE': terminal})
    now = evidence['observation']['observed_at']
    current = dict(resources={identity: dict(present=True, observed_at=now,
        operation=reader.plan['operation'], plan_sha256=reader.candidate.sha256, facts=value,
        terminal_sha256='5' * 64, intent_sha256='6' * 64) for identity, value in resources.items()},
        occupied=dict(ports=sorted(spec['name'] for spec in catalog.values()), units=[], sockets=[], directories=[]))
    result = transition.verify_resources(reader.candidate, None, 'VERIFY_NEW_ROUTE', current, [{}] * 4, now)
    assert set(result.values()) == {'VERIFIED_OWN_STAGED'}


@pytest.fixture
def prepared_route(native_package):
    composition = native.composition(**native_package)
    candidate, plan = native_package['candidate'], composition['plan']
    verifier = acceptance.NativeCommandAcceptance(candidate, plan, composition['route'].GRANT_CLEANUP,
        route_cleanup_source=composition['route'].ROUTE_CLEANUP)
    paths = plan['paths']
    catalog = {identity: spec for identity, spec in transition.resource_catalog(candidate.value['generation']).items()
               if spec['stage'] == 'STAGE_NEW_ROUTE' and spec['host'] == 'RU' and spec['category'] != 'ports'}
    bindings = {path: dict(path=path, sha256=value['sha256'], uid=0, gid=0, mode=value['mode'])
                for spec in catalog.values() for path, value in spec.get('approved_files', {}).items()}
    names = [name for node in ('nl1', 'nl2') for name in (paths['socket_units'][node], paths['proxy_units'][node])]
    operation = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], paths=paths, expires_at=plan['expires_at'])
    installation = dict(operation=plan['operation'], plan_sha256=plan['_sha256'],
        unit_files=[bindings['/run/systemd/system/' + name] for name in names], units=names,
        forward_expires_at=plan['forward_expires_at'])
    for name, digest in (('route-operation-intent.json', contract.sha(operation)),
                         ('route-install-intent.json', contract.sha(installation)),
                         ('route_cleanup.py', verifier.route_cleanup_sha256)):
        path = paths['audit'] + '/' + name
        bindings[path] = dict(path=path, sha256=digest, uid=0, gid=0, mode=0o600)

    def metadata(mode, kind='regular', gid=0):
        return dict(uid=0, gid=gid, mode=mode, inode=123, device=456, nlink=1,
                    regular=kind == 'regular', directory=kind == 'directory', socket=kind == 'socket')

    units, unit_files = {}, {}
    for spec in catalog.values():
        if spec['category'] != 'units':
            continue
        name = spec['name']
        units[name] = dict(Id=name, LoadState='loaded', ActiveState='inactive', SubState='dead',
            FragmentPath=spec['path'], MainPID='0', InvocationID='', NeedDaemonReload='no', ExecStart='')
        unit_files[name] = dict(binding=copy.deepcopy(bindings.get(spec['path'], dict(path=spec['path'],
            sha256='6' * 64, uid=0, gid=0, mode=0o644))), metadata=metadata(0o644))
    base = paths['expiry_base']
    calendar = datetime.datetime.fromtimestamp(plan['forward_expires_at'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    units[base + '.timer'].update(ActiveState='active', SubState='waiting', InvocationID='a' * 32,
        Triggers=base + '.service', TimersCalendar='{ OnCalendar=' + calendar + ' ; next_elapse=0 }')
    interpreter = plan['runtime']['interpreter']
    units[base + '.service']['ExecStart'] = 'path=' + interpreter + ' ; argv[]=' + interpreter + ' -I ' + \
        paths['audit'] + '/route_cleanup.py ' + paths['audit'] + ' ; ignore_errors=no'
    for node in ('nl1', 'nl2'):
        units[paths['socket_units'][node]].update(ActiveState='active', SubState='listening', InvocationID='b' * 32,
                                               Listen=paths['sockets'][node] + ' (Stream)')
        units[paths['proxy_units'][node]]['ExecStart'] = \
            'path=/usr/lib/systemd/systemd-socket-proxyd ; argv[]=/usr/lib/systemd/systemd-socket-proxyd 127.0.0.1:' + \
            str(candidate.value['generation']['ports'][node]) + ' ; ignore_errors=no'
    observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
        observed_at=plan['created_at'] + 1, monotonic_ns=1000000000, boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        operation_intent=operation, install_intent=installation,
        files={path: dict(binding=value, metadata=metadata(value['mode'])) for path, value in bindings.items()},
        units=units, unit_files=unit_files,
        sockets={node: metadata(0o660, 'socket', 982) for node in ('nl1', 'nl2')},
        directories={path: metadata(0o755 if path == paths['guard_package'] else 0o700, 'directory')
                     for path in (paths['audit'], paths['audit'] + '/sessions', paths['guard_package'])})
    command = primitives.Command('STAGE_NEW_ROUTE', 'prepare', 'RU', 'PINNED_SCOPED_STDIN_PROGRAM', (),
        (paths['audit'], paths['guard_package'], *paths['sockets'].values()), True,
        core.digest((composition['route'].REMOTE_COMMON + composition['route'].PREPARE_ROUTE).encode()), plan['_sha256'])
    intent = dict(operation=plan['operation'], recorded_at=plan['created_at'], admission_sha256='3' * 64,
                  stage_intent_sha256='4' * 64, command=asdict(command))
    return verifier, command, intent, verifier.envelope(command, intent, observed)


@pytest.mark.parametrize('node', ('nl1', 'nl2'))
def test_offline_prepared_route_acceptance_allows_activated_socket(prepared_route, node):
    verifier, command, intent, evidence = prepared_route
    observed = evidence['observation']
    paths = verifier.plan['paths']
    observed['units'][paths['socket_units'][node]]['SubState'] = 'running'
    observed['units'][paths['proxy_units'][node]].update(ActiveState='active', SubState='running',
        MainPID='8496', InvocationID='c' * 32)
    evidence = verifier.envelope(command, intent, observed)
    result = verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)
    assert len(result['resources']) == 10


@pytest.mark.parametrize('proxy_state', ('inactive', 'failed', 'activating'))
def test_offline_running_route_socket_requires_active_proxy(prepared_route, proxy_state):
    verifier, command, intent, evidence = prepared_route
    observed = evidence['observation']
    paths = verifier.plan['paths']
    observed['units'][paths['socket_units']['nl1']]['SubState'] = 'running'
    observed['units'][paths['proxy_units']['nl1']]['ActiveState'] = proxy_state
    evidence = verifier.envelope(command, intent, observed)
    with pytest.raises(core.Rejected, match='ROUTE_SOCKET_BINDING'):
        verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)


def test_offline_prepared_route_acceptance_derives_ten_resources_without_ack(prepared_route):
    verifier, command, intent, evidence = prepared_route
    result = verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)
    assert result['target'] == 'RU'
    assert len(result['resources']) == 10
    assert result['native_receipt']['config'] == verifier.candidate.value['generation']['watchdog']
    assert len(result['native_receipt']['files']) == 6
    assert 'route-prepared.json' not in acceptance.ROUTE_PREPARE_READBACK
    compile(acceptance.ROUTE_PREPARE_READBACK, '<independent-route-readback>', 'exec')


@pytest.mark.parametrize('changed', ['intent', 'installation', 'file', 'file-owner', 'file-mode', 'file-link',
    'file-missing', 'extra-file', 'directory', 'directory-owner', 'directory-missing', 'socket', 'socket-group',
    'socket-missing', 'socket-unit', 'listen', 'proxy', 'unit-file', 'reload', 'fragment', 'unit-missing',
    'timer', 'calendar', 'cleanup', 'cleanup-source', 'expiry', 'foreign-target', 'json-verdict',
    'socket-device', 'unit-file-link'])
def test_prepared_route_refuses_incomplete_or_conflicting_readback(prepared_route, changed):
    verifier, command, intent, evidence = prepared_route
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    paths = verifier.plan['paths']
    first = next(iter(observed['files']))
    socket = paths['socket_units']['nl1']
    if changed == 'intent': observed['operation_intent']['operation'] = 'foreign'
    elif changed == 'installation': observed['install_intent']['units'].reverse()
    elif changed == 'file': observed['files'][first]['binding']['sha256'] = '0' * 64
    elif changed == 'file-owner': observed['files'][first]['metadata']['uid'] = 1
    elif changed == 'file-mode': observed['files'][first]['metadata']['mode'] = 0o666
    elif changed == 'file-link': observed['files'][first]['metadata']['nlink'] = 2
    elif changed == 'file-missing': del observed['files'][first]
    elif changed == 'extra-file': observed['files']['/foreign'] = observed['files'][first]
    elif changed == 'directory': observed['directories'][paths['audit']]['directory'] = False
    elif changed == 'directory-owner': observed['directories'][paths['audit']]['uid'] = True
    elif changed == 'directory-missing': del observed['directories'][paths['guard_package']]
    elif changed == 'socket': observed['sockets']['nl1']['socket'] = False
    elif changed == 'socket-group': observed['sockets']['nl1']['gid'] = 0
    elif changed == 'socket-device': observed['sockets']['nl1']['device'] = True
    elif changed == 'socket-missing': del observed['sockets']['nl1']
    elif changed == 'socket-unit': observed['units'][socket]['ActiveState'] = 'inactive'
    elif changed == 'listen': observed['units'][socket]['Listen'] = '/foreign (Stream)'
    elif changed == 'proxy': observed['units'][paths['proxy_units']['nl1']]['ExecStart'] = 'foreign'
    elif changed == 'unit-file': observed['unit_files'][socket]['binding']['sha256'] = '0' * 64
    elif changed == 'unit-file-link': observed['unit_files'][socket]['metadata']['nlink'] = True
    elif changed == 'reload': observed['units'][socket]['NeedDaemonReload'] = 'yes'
    elif changed == 'fragment': observed['units'][socket]['FragmentPath'] = '/foreign'
    elif changed == 'unit-missing': del observed['units'][socket]
    elif changed == 'timer': observed['units'][paths['expiry_base'] + '.timer']['ActiveState'] = 'inactive'
    elif changed == 'calendar': observed['units'][paths['expiry_base'] + '.timer']['TimersCalendar'] = 'foreign'
    elif changed == 'cleanup': observed['units'][paths['expiry_base'] + '.service']['ExecStart'] = 'foreign'
    elif changed == 'cleanup-source': verifier.route_cleanup_sha256 = None
    elif changed == 'expiry': observed['observed_at'] = verifier.plan['forward_expires_at']
    elif changed == 'foreign-target': observed['plan_sha256'] = '0' * 64
    else: observed['units'] = dict(result='PASS')
    with pytest.raises((core.Rejected, KeyError)):
        verifier.verify(command, intent, evidence, max(observed['observed_at'], intent['recorded_at'] + 2))


def test_partial_prepared_route_is_not_the_forward_command(prepared_route):
    from dataclasses import replace
    verifier, command, intent, evidence = prepared_route
    command = replace(command, name='forward', target='OWNER+RU')
    intent = dict(intent, command=asdict(command))
    evidence = verifier.envelope(command, intent, evidence['observation'])
    with pytest.raises(core.Rejected, match='FORWARD_CONTROLLER_INTENT_REQUIRED'):
        verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.fixture
def forwarded_route(prepared_route):
    from dataclasses import replace
    verifier, command, intent, _ = prepared_route
    candidate, plan = verifier.candidate, verifier.plan
    generation, paths = candidate.value['generation'], plan['paths']
    catalog = {identity: spec for identity, spec in transition.resource_catalog(generation).items()
               if spec['stage'] == 'STAGE_NEW_ROUTE'}
    stage_intent = dict(resource_expectations=catalog, runtime_unit_binding='OWNER_SESSION_CHAIN_V1',
        runtime_units={identity: paths['owner_unit'] for identity, spec in catalog.items() if spec['category'] == 'ports'})
    verifier.stage_intent = stage_intent
    verifier.stage_intent_sha256 = contract.sha(stage_intent)
    package = plan['local']['root'] + '/owner-package'
    command = replace(command, name='forward', target='OWNER+RU', paths=(package,))
    intent = dict(intent, command=asdict(command), stage_intent_sha256=verifier.stage_intent_sha256)
    timestamp = plan['created_at'] + 1
    token = 'b' * 32
    config_sha256 = contract.sha(generation['owner'])
    owner_argv = ['/usr/bin/python3', '-I', package + '/continuity_transport.py', '--config',
                  package + '/owner.json', '--sha256', config_sha256]
    source = base64.b64decode(generation['runtime']['source_b64'])
    function = next(node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == 'owner_command')
    scope = dict(re=re, shlex=shlex, require=core.require, checked=lambda value: value['path'])
    exec(compile(ast.Module(body=[function], type_ignores=[]), '<offline-owner-arguments>', 'exec'), scope)
    group = '/offline.slice/' + paths['owner_unit']
    state = dict(Id=paths['owner_unit'], LoadState='loaded', ActiveState='active', SubState='running',
        MainPID='111', InvocationID='a' * 32, NeedDaemonReload='no', ControlGroup=group,
        FragmentPath='/run/user/' + str(os.geteuid()) + '/systemd/transient/' + paths['owner_unit'],
        ExecStart='path=/usr/bin/python3 ; argv[]=' + ' '.join(owner_argv) + ' ; ignore_errors=no')
    owner = dict(pid=111, start_ticks=1111, parent_pid=1, cgroup='0::' + group, argv=owner_argv)
    child = dict(pid=112, start_ticks=1112, parent_pid=111, cgroup='0::' + group,
                 argv=scope['owner_command'](generation['owner'], token))
    local = dict(observed_at=timestamp, monotonic_ns=1000000000, read_only=True,
        boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', state=state, process=owner, child=child, session_token=token)
    for name, path, digest, mode in (('runtime', package + '/continuity_transport.py', plan['runtime']['sha256'], 0o400),
        ('config', package + '/owner.json', config_sha256, 0o400), ('unit_file', state['FragmentPath'], 'd' * 64, 0o644)):
        local[name] = dict(path=path, uid=os.geteuid(), gid=os.getegid(), mode=mode, sha256=digest, inode=123)
    session_group = '/user.slice/user-0.slice/session-123.scope'
    session = dict(pid=222, start_ticks=2222, parent_pid=1, uid=0, cgroup='0::' + session_group, argv=['sshd-session: root'])
    guard_argv = [plan['runtime']['interpreter'], '-I', '-S', paths['guard_package'] + '/continuity_transport.py',
        '--config', paths['guard_package'] + '/watchdog.json', '--sha256', contract.sha(generation['watchdog']), '--token', token]
    guard = dict(pid=223, start_ticks=2223, parent_pid=222, uid=0, cgroup='0::' + session_group, argv=guard_argv)
    listeners = [dict(port=port, address='0100007F', table='tcp', inode=300 + index,
        descriptors=['/proc/222/fd/' + str(index + 4)]) for index, port in enumerate(generation['ports'].values())]
    record = dict(at=float(timestamp), pid=222, start='2222', expires_at=plan['forward_expires_at'],
                  descriptors=sorted('socket:[' + str(value['inode']) + ']' for value in listeners))
    remote = dict(observed_at=timestamp, observed_wall_ns=timestamp * 1000000000 + 900000000,
        monotonic_ns=1000000000, read_only=True,
        boot_id='bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', session_token=token, session=session, guard=guard,
        lineage=[session, guard],
        unit=dict(Id='session-123.scope', LoadState='loaded', ActiveState='active', SubState='running',
                  ControlGroup=session_group, InvocationID='c' * 32), record=record, listeners=listeners,
        record_binding=dict(path=paths['audit'] + '/sessions/' + token + '-attached.json',
            sha256=core.digest(json.dumps(record, sort_keys=True).encode()), uid=0, gid=0, mode=0o600))
    for name, path, digest, mode in (('runtime', guard_argv[3], plan['runtime']['sha256'], 0o644),
                                   ('config', guard_argv[5], guard_argv[7], 0o600)):
        remote[name] = dict(path=path, uid=0, gid=0, mode=mode, sha256=digest)
    observation = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
        observed_at=timestamp, monotonic_ns=1000000000, boot_id=local['boot_id'], OWNER=local, RU=remote)
    return verifier, command, intent, verifier.envelope(command, intent, observation)


def test_offline_forward_acceptance_binds_realistic_dynamic_session_chain(forwarded_route):
    verifier, command, intent, evidence = forwarded_route
    result = verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)
    assert len(result['resources']) == 3
    for facts in result['resources'].values():
        if facts['category'] == 'ports':
            assert facts['bound_unit'] == 'session-123.scope'
            assert facts['controller']['unit'] == verifier.plan['paths']['owner_unit']
            assert facts['runtime']['session_token'] == facts['controller']['session_token']
    compile(acceptance.OWNER_FORWARD_READBACK, '<independent-owner-readback>', 'exec')
    compile(acceptance.ROUTE_FORWARD_READBACK, '<independent-session-readback>', 'exec')


def test_forward_fractional_attachment_precedes_precise_same_second_readback(forwarded_route):
    verifier, command, intent, evidence = forwarded_route
    remote = evidence['observation']['RU']
    remote['record']['at'] = remote['observed_at'] + 0.7251751
    remote['record_binding']['sha256'] = core.digest(json.dumps(remote['record'], sort_keys=True).encode())
    result = verifier.verify(command, intent, evidence, remote['observed_at'])
    assert len(result['resources']) == 3


@pytest.mark.parametrize('changed', ['missing', 'boolean', 'float', 'different-second', 'after-observation'])
def test_forward_requires_precise_causal_remote_attachment_time(forwarded_route, changed):
    verifier, command, intent, evidence = forwarded_route
    remote = evidence['observation']['RU']
    if changed == 'missing': del remote['observed_wall_ns']
    elif changed == 'boolean': remote['observed_wall_ns'] = True
    elif changed == 'float': remote['observed_wall_ns'] = float(remote['observed_wall_ns'])
    elif changed == 'different-second': remote['observed_wall_ns'] += 1000000000
    else:
        remote['record']['at'] = remote['observed_at'] + 0.95
        remote['record_binding']['sha256'] = core.digest(json.dumps(remote['record'], sort_keys=True).encode())
    with pytest.raises(core.Rejected, match='FORWARD_RU_(OBSERVATION_TIME|SESSION_IDENTITY)'):
        verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.mark.parametrize('changed', ['intent-kind', 'intent-unit', 'token', 'owner-pid', 'owner-argv', 'ssh-argv',
    'ssh-parent', 'ssh-group', 'local-file', 'owner-unit', 'fragment', 'session-pid', 'session-start', 'session-uid',
    'session-unit', 'session-group', 'session-invocation', 'guard-argv', 'guard-group', 'guard-file', 'record',
    'record-hash', 'port', 'duplicate', 'ipv6', 'wildcard', 'inode', 'descriptor', 'missing', 'json-verdict',
    'lineage', 'guard-parent', 'session-before-intent', 'guard-uid-type'])
def test_forward_forged_or_partial_chain_stays_unknown(forwarded_route, changed):
    verifier, command, intent, evidence = forwarded_route
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    local, remote = observed['OWNER'], observed['RU']
    if changed == 'intent-kind': verifier.stage_intent['runtime_unit_binding'] = 'future-unknown'
    elif changed == 'intent-unit': verifier.stage_intent['runtime_units'] = {key: 'ssh.service' for key in verifier.stage_intent['runtime_units']}
    elif changed == 'token': remote['session_token'] = '0' * 32
    elif changed == 'owner-pid': local['process']['pid'] = True
    elif changed == 'owner-argv': local['process']['argv'].append('foreign')
    elif changed == 'ssh-argv': local['child']['argv'].append('foreign')
    elif changed == 'ssh-parent': local['child']['parent_pid'] = 1
    elif changed == 'ssh-group': local['child']['cgroup'] = '0::/foreign'
    elif changed == 'local-file': local['runtime']['sha256'] = '0' * 64
    elif changed == 'owner-unit': local['state']['ExecStart'] = 'foreign'
    elif changed == 'fragment': local['unit_file']['path'] = '/foreign'
    elif changed == 'session-pid': remote['session']['pid'] = True
    elif changed == 'session-start': remote['session']['start_ticks'] += 1
    elif changed == 'session-uid': remote['session']['uid'] = 1
    elif changed == 'session-unit': remote['unit']['Id'] = 'ssh.service'
    elif changed == 'session-group': remote['session']['cgroup'] = '0::/foreign'
    elif changed == 'session-invocation': remote['unit']['InvocationID'] = ''
    elif changed == 'guard-argv': remote['guard']['argv'].append('foreign')
    elif changed == 'guard-group': remote['guard']['cgroup'] = '0::/foreign'
    elif changed == 'guard-parent': remote['guard']['parent_pid'] = 1
    elif changed == 'guard-uid-type': remote['guard']['uid'] = False
    elif changed == 'lineage': remote['lineage'] = []
    elif changed == 'session-before-intent': remote['observed_at'] = intent['recorded_at'] - 1
    elif changed == 'guard-file': remote['config']['sha256'] = '0' * 64
    elif changed == 'record': remote['record']['expires_at'] += 1
    elif changed == 'record-hash': remote['record_binding']['sha256'] = '0' * 64
    elif changed == 'port': remote['listeners'][0]['port'] += 1
    elif changed == 'duplicate': remote['listeners'].append(remote['listeners'][0])
    elif changed == 'ipv6': remote['listeners'][0]['table'] = 'tcp6'
    elif changed == 'wildcard': remote['listeners'][0]['address'] = '00000000'
    elif changed == 'inode': remote['listeners'][0]['inode'] += 2
    elif changed == 'descriptor': remote['listeners'][0]['descriptors'] = ['/proc/1/fd/4']
    elif changed == 'missing': del observed['RU']
    else: observed['RU'] = dict(result='PASS')
    with pytest.raises((core.Rejected, KeyError)):
        verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.mark.parametrize('original_outcome', [None, 'UNKNOWN', 'PARTIAL'])
def test_offline_route_stage_resolves_both_commands_without_replay(prepared_route, forwarded_route,
                                                                  tmp_path, monkeypatch, original_outcome):
    original, first_command, _, prepared_evidence = prepared_route
    _, second_command, _, forward_evidence = forwarded_route
    candidate, plan = original.candidate, original.plan
    started = plan['created_at']
    clock = [started + 2]
    admission = contract.FrozenDocument.freeze(dict(admitted_at=started, expires_at=started + 120))
    root = tmp_path / 'ledger'
    root.mkdir(mode=0o700)
    stage = 'STAGE_NEW_ROUTE'
    commands = (first_command, second_command)
    native_primitives = object.__new__(primitives.PinnedPrimitives)
    native_primitives.scoped = dict(candidate=candidate)
    monkeypatch.setattr(native_primitives, 'commands', lambda selected: {stage: list(commands)})
    controller = backend.StageExecutor(native_primitives, candidate, None, {}, admission, root)
    controller.store.reserve_operation_id(plan['operation'], candidate.sha256, admission.sha256)
    catalog = transition.resource_catalog(candidate.value['generation'])
    stage_intent = dict(operation=plan['operation'], plan_sha256=candidate.sha256, admission_sha256=admission.sha256,
        stage=stage, ledger_id=admission.sha256, sequence=31, recorded_at=started + 1,
        preserve_sha256=contract.sha(candidate.value['cleanup']['preserve']), runtime_unit_binding='OWNER_SESSION_CHAIN_V1',
        resource_expectations={identity: spec for identity, spec in catalog.items() if spec['stage'] == stage},
        runtime_units={identity: plan['paths']['owner_unit'] for identity, spec in catalog.items() if spec['category'] == 'ports'})
    for index, preceding in enumerate(adapter.STAGES[:3]):
        previous = {identity: spec for identity, spec in catalog.items() if spec['stage'] == preceding}
        intent = {key: value for key, value in stage_intent.items() if key != 'runtime_unit_binding'}
        intent.update(stage=preceding, sequence=index * 10 + 1, recorded_at=started,
                      resource_expectations=previous, runtime_units={})
        controller.store.persist_intent(intent)
        terminal = dict(operation=plan['operation'], plan_sha256=candidate.sha256, admission_sha256=admission.sha256,
            stage=preceding, ledger_id=admission.sha256, intent=intent, intent_sha256=contract.sha(intent),
            outcome='APPLIED', independent_readback=True, effect_sequence=intent['sequence'] + 1,
            terminal_sequence=intent['sequence'] + 2, effect_at=started, terminal_at=started, observed_at=started,
            resources={identity: dict(offline_fixture=True) for identity in previous})
        terminal['terminal_sha256'] = contract.sha(terminal)
        terminal['read_at'] = started
        controller.store.persist_terminal(terminal)
    controller.store.persist_intent(stage_intent)
    if original_outcome:
        controller.store.persist_terminal(dict(stage_intent, intent_sha256=contract.sha(stage_intent), outcome=original_outcome))
    verifier = copy.copy(original)
    verifier.stage_intent = stage_intent
    verifier.stage_intent_sha256 = contract.sha(stage_intent)
    monkeypatch.setattr(native_primitives, 'command_acceptance', lambda selected: verifier)
    directory = root / '03-dispatch'
    directory.mkdir(mode=0o700)
    dispatch = backend.DurableDispatch(directory, candidate, admission, commands, acceptance=verifier, stage_intent=stage_intent)
    def observe(command, intent, *, stage_intent):
        assert stage_intent == verifier.stage_intent
        value = copy.deepcopy(prepared_evidence['observation'] if command.name == 'prepare' else forward_evidence['observation'])
        value['observed_at'] = clock[0]
        if command.name == 'forward':
            value['OWNER']['observed_at'] = value['RU']['observed_at'] = clock[0]
            value['RU']['observed_wall_ns'] = clock[0] * 1000000000 + 900000000
        return verifier.envelope(command, intent, value)
    monkeypatch.setattr(native_primitives, 'read_command', observe)
    monkeypatch.setattr(backend.time, 'time', lambda: clock[0])
    def forbidden(*args, **kwargs):
        pytest.fail('OFFLINE_ROUTE_EFFECT_OR_AUTHORIZATION_FORBIDDEN')
    monkeypatch.setattr(controller, 'authorize', forbidden)
    monkeypatch.setattr(native_primitives, 'install_ru_route', forbidden)
    monkeypatch.setattr(native_primitives, 'start_parallel_owner', forbidden)
    first = dispatch.begin(0, started + 1)
    dispatch.finish(first, None, None, dict(reason='OFFLINE_LOST_ACK_FIXTURE'))
    dispatch.resolve(0, observe(first_command, first, stage_intent=stage_intent), clock[0])
    with dispatch.executing():
        receipt = native_primitives.resolved_native_receipt(plan, 'prepare')
        assert receipt['plan_sha256'] == plan['_sha256']
    with pytest.raises(core.Rejected, match='NATIVE_RECEIPT_STAGE_UNRESOLVED'):
        native_primitives.resolved_native_receipt(plan, 'forward')
    assert not dispatch.recovery()['substantive_acceptance']
    second = dispatch.begin(1, started + 1)
    dispatch.finish(second, None, None, dict(reason='OFFLINE_LOST_ACK_FIXTURE'))
    dispatch.resolve(1, observe(second_command, second, stage_intent=stage_intent), clock[0])
    originals = {path: path.read_bytes() for path in directory.glob('*-result.json')}
    result = controller.accept_command_stage(dispatch)
    assert result['substantive_acceptance'] is True
    assert len(result['terminal']['resources']) == 13
    assert originals == {path: path.read_bytes() for path in directory.glob('*-result.json')}
    assert controller.accept_command_stage(dispatch)['phase'] == 'STAGE_ALREADY_APPLIED'
    assert native_primitives.resolved_native_receipt(plan, 'forward')['owner_unit'] == plan['paths']['owner_unit']
    assert not list(directory.glob('prepare.json'))
