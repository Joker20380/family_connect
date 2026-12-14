"""Offline route readback fixtures, not a physical route qualification."""

import copy
from dataclasses import asdict
import datetime

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_native_plan as native
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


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
    with pytest.raises(core.Rejected, match='NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED'):
        verifier.verify(command, intent, evidence, intent['recorded_at'] + 2)
