"""Offline native consumer observations, not physical systemd qualification."""

import copy
import base64
import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_native_plan as native
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package


@pytest.fixture
def consumers(native_package):
    composition = native.composition(**native_package)
    candidate, plan = native_package['candidate'], composition['plan']
    manifest = composition['recovery'].manifest
    reader = acceptance.NativeCommandAcceptance(candidate, plan, composition['route'].GRANT_CLEANUP,
        consumer_manifest=manifest, consumer_provenance=composition['recovery'].provenance)
    paths = plan['paths']
    audit = paths['audit'] + '/consumers'
    def file_entry(path, entry):
        bound = {key: entry[key] for key in ('sha256', 'uid', 'gid', 'mode')}
        return dict(binding=dict(bound, path=path), metadata=dict(path=path, uid=bound['uid'], gid=bound['gid'],
            mode=bound['mode'], regular=True, directory=False, nlink=1, inode=123, device=456))
    files = {path: file_entry(path, entry) for path, entry in manifest['files'].items()}
    nested = str(Path(manifest['load_view']) / Path(manifest['roots']['load']).name)
    view = {str(Path(nested) / Path(path).name): file_entry(str(Path(nested) / Path(path).name), entry)
            for path, entry in manifest['files'].items() if Path(path).parent == Path(manifest['roots']['load'])}
    directories = {path: dict(metadata=dict(path=path, uid=0, gid=0, mode=0o755, inode=1, directory=True),
        children=([Path(nested).name] if path == manifest['load_view'] else
                  sorted(Path(name).name for name in {**files, **view} if str(Path(name).parent) == path)))
        for path in [*manifest['roots'].values(), manifest['load_view'], nested]}
    before = {unit: dict(state=copy.deepcopy(entry['before']), cat='offline unit text')
              for unit, entry in candidate.value['consumer_transition']['units'].items()}
    units = {unit: dict(entry['state'], LoadState='loaded', NeedDaemonReload='no') for unit, entry in before.items()}
    timers = {adapter.UNITS[role].replace('.service', '.timer'): dict(ActiveState='active',
        UnitFileState='enabled', LoadState='loaded') for role in ('renewal', 'directory')}
    bound = dict(path='/offline/controller.json', sha256='6' * 64, uid=0, gid=0, mode=0o600)
    stage = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], manifest_sha256=contract.sha(manifest),
        pre=before, timers=timers, mounts={unit: entry['mounts'] for unit, entry in
        candidate.value['consumer_transition']['units'].items()}, controller_binding=bound, application_binding=bound,
        load_view_files=[entry['binding'] for entry in view.values()])
    records = {'manifest': manifest, 'staged': stage, 'stage-intent': {key: stage[key]
        for key in ('operation', 'plan_sha256', 'manifest_sha256')},
        'consumer-prestate.private': before, 'timer-prestate.private': timers}
    observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
        observed_at=plan['created_at'] + 1, monotonic_ns=1000000000,
        boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', records=records,
        record_bindings={name: dict(path=audit + '/' + name + '.json', sha256=contract.sha(value),
                                   uid=0, gid=0, mode=0o600) for name, value in records.items()},
        directories=directories, original_directories={role: dict(path=path, uid=0, gid=0, mode=0o755)
            for role, path in dict(plan['carriers']['roots'], load_view=plan['predecessor']['load_view']).items()},
        files=files, view_files=view, units=units, live={}, dropins={}, controller_binding=bound,
        application_binding=bound, timers=timers)
    command = primitives.Command('STAGE_CONSUMERS', 'stage_consumers', 'RU', 'PINNED_SCOPED_STDIN_PROGRAM',
        (), tuple(manifest['roots'].values()), True, '2' * 64, plan['_sha256'])
    intent = dict(operation=plan['operation'], recorded_at=plan['created_at'], admission_sha256='3' * 64,
                  stage_intent_sha256='4' * 64, command=asdict(command))
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_consumer_stage_uses_actual_files_and_unchanged_units(consumers):
    reader, command, intent, evidence = consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert len(facts['resources']) == 4
    assert all(value['mode'] == 0o755 for value in facts['resources'].values())
    assert not facts['installed']
    compile(acceptance.CONSUMERS_READBACK, '<native-consumer-readback>', 'exec')


@pytest.fixture
def installed_consumers(consumers):
    reader, command, intent, evidence = consumers
    observed = copy.deepcopy(evidence['observation'])
    stage = observed['records']['staged']
    stage['dropins'] = {}
    stage['dropin_bindings'] = {}
    stage['sockets'] = {node: dict(path=path, dev=1, inode=10 + index, uid=0, gid=982, mode=0o660)
                        for index, (node, path) in enumerate(reader.plan['paths']['sockets'].items())}
    for unit, expected in reader.candidate.value['consumer_transition']['units'].items():
        path = '/etc/systemd/system/' + unit + '.d/' + 'z' * 24 + '-fc-' + reader.plan['operation'] + '.conf'
        stage['dropins'][unit] = path
        stage['dropin_bindings'][unit] = dict(path=path, sha256=expected['sha256'], uid=0, gid=0, mode=0o644)
        observed['units'][unit].update(expected['mounts'])
    observed['dropins'] = copy.deepcopy(stage['dropin_bindings'])
    for role in ('load', 'http'):
        unit = adapter.UNITS[role]
        stage['pre'][unit]['state'].setdefault('InvocationID', 'a' * 32)
        observed['units'][unit].update(ActiveState='active', MainPID='111', InvocationID='b' * 32)
        observed['live'][unit] = dict(state=observed['units'][unit], sockets={node: {key: value[key]
            for key in ('dev', 'inode', 'uid', 'gid', 'mode')} for node, value in stage['sockets'].items()})
    for name in observed['records']:
        observed['record_bindings'][name]['sha256'] = contract.sha(observed['records'][name])
    command = replace(command, stage='VERIFY_BINDINGS', name='verify_bindings', modifying=False)
    intent = dict(intent, command=asdict(command))
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_bindings_observe_all_four_units_and_live_consumers(installed_consumers):
    reader, command, intent, evidence = installed_consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert facts['resources'] == {}
    assert facts['installed']
    assert set(facts['live']) == {adapter.UNITS['load'], adapter.UNITS['http']}


@pytest.mark.parametrize('changed', ['foreign_dropin', 'dropin_hash', 'old_invocation', 'pid_zero',
                                    'foreign_socket', 'missing_consumer', 'changed_mount', 'daemon_reload'])
def test_offline_bindings_reject_changed_native_resources(installed_consumers, changed):
    reader, command, intent, evidence = installed_consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    unit = adapter.UNITS['http']
    if changed == 'foreign_dropin':
        observed['dropins'][unit]['path'] = '/etc/systemd/system/foreign.conf'
    elif changed == 'dropin_hash':
        observed['dropins'][unit]['sha256'] = '9' * 64
    elif changed == 'old_invocation':
        observed['live'][unit]['state']['InvocationID'] = observed['records']['staged']['pre'][unit]['state']['InvocationID']
    elif changed == 'pid_zero':
        observed['live'][unit]['state']['MainPID'] = '0'
    elif changed == 'foreign_socket':
        observed['live'][unit]['sockets']['nl1']['inode'] += 1
    elif changed == 'missing_consumer':
        observed['live'].pop(unit)
    elif changed == 'changed_mount':
        observed['units'][unit]['BindReadOnlyPaths'] = '/foreign:/usr/bin/ssh'
    else:
        observed['units'][unit]['NeedDaemonReload'] = 'yes'
    with pytest.raises(core.Rejected):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.fixture
def qualified_consumers(consumers):
    reader, command, intent, evidence = consumers
    observed = copy.deepcopy(evidence['observation'])
    stage = observed['records']['staged']
    stage['unit_uids'], stage['probe_routes_by_unit'], stage['source_by_host'] = {}, {}, {}
    manifest = reader.consumer_manifest
    audit = reader.plan['paths']['audit'] + '/consumers'
    now = observed['observed_at']
    results, attempts = {}, []
    for kind, role, unit in (('root', 'root', adapter.UNITS['renewal']), ('root-directory', 'root', adapter.UNITS['directory']),
                             ('load', 'load', adapter.UNITS['load']), ('http', 'http', adapter.UNITS['http'])):
        routes = manifest['configs'][role]['routes']
        uid = routes[0].get('uid', 0)
        routes = [route for route in routes if route.get('uid', 0) == uid]
        stage['probe_routes_by_unit'][unit] = routes
        stage['unit_uids'][unit] = uid
        answers = []
        for route in routes:
            target = route['argv'][-2]
            stage['source_by_host'][target] = '7' * 64
            request, stdout, stderr = b'', b'load output', b''
            if role == 'root':
                question = dict(schema=1, role='NL', action='inspect', operation_id=reader.plan['operation'] + '-inspect',
                                expected_source_sha256='7' * 64, payload=None)
                request = core.canonical(dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=question))
                stdout = core.canonical(dict(schema=1, role='NL', action='inspect',
                    operation_id=question['operation_id'], source_sha256='7' * 64, result='PASS', payload={}))
            elif role == 'http':
                stdout, stderr = b'', b'Open AWG service unavailable\n'
            for attempt in range(3 if role == 'load' else 1):
                answers.append(dict(argv=route['argv'], target=target, action=route['argv'][-1], attempt=attempt + 1,
                    request_b64=base64.b64encode(request).decode(), stdout_b64=base64.b64encode(stdout).decode(),
                    stderr_b64=base64.b64encode(stderr).decode(), stdout_bytes=len(stdout), stderr_bytes=len(stderr),
                    stdout_sha256=core.digest(stdout), stderr_sha256=core.digest(stderr),
                    exit=1 if role == 'http' else 0, elapsed_seconds=0.1))
        probe = dict(kind=role, uid=uid, results=answers, read_only=True, identity=dict(pid=123,
            start_ticks=456, cgroup='0::/system.slice/fc-qual-' + reader.plan['operation'] + '-' + kind + '-successor.service',
            mount_namespace='mnt:[123]', wrapper_sha256=manifest['files'][manifest['roots'][role] + '/ssh']['sha256']))
        stdout, stderr = core.canonical(probe), b''
        summary = dict(exit=0, elapsed_seconds=0.5, stdout_sha256=core.digest(stdout), stderr_sha256=core.digest(stderr))
        prefix = 'qualification-' + kind + '-123'
        record = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now,
            result='PROBE_EXIT_RECORDED', kind=kind, evidence_prefix=prefix, probe_attempt=1, **summary)
        attempts.append(dict(record=record, stdout_b64=base64.b64encode(stdout).decode(), stderr_b64='',
            record_binding=dict(path=audit + '/' + prefix + '.json', sha256=contract.sha(record), uid=0, gid=0, mode=0o600),
            stdout_binding=dict(path=audit + '/' + prefix + '.stdout', sha256=core.digest(stdout), uid=0, gid=0, mode=0o600),
            stderr_binding=dict(path=audit + '/' + prefix + '.stderr', sha256=core.digest(stderr), uid=0, gid=0, mode=0o600)))
        results[kind] = dict(summary, probe=probe, retry=None)
    sources = {node: dict(node=node, read_only=True, observed_at=now, register_parse_before_effects=True,
        exact_eof_handler=True, source_binding=dict(path='/offline/gateway.py', uid=0, gid=0, mode=0o755,
        sha256=reader.consumer_provenance['gateway_sha256'])) for node in ('NL1', 'NL2')}
    pending = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now,
        result='PROBES_COMPLETE_SOURCE_RECHECK_PENDING', manifest_sha256=contract.sha(manifest),
        results=results, provenance=reader.consumer_provenance)
    final = dict(pending, result='READ_ONLY_QUALIFIED', source_before=sources, source_after=sources)
    qualification_intent = dict(operation=reader.plan['operation'], plan_sha256=reader.plan['_sha256'], at=now)
    observed['gateway_sources'] = copy.deepcopy(sources)
    observed['unit_uids'] = copy.deepcopy(stage['unit_uids'])
    observed['qualification'] = dict(final=final, pending=pending, intent=qualification_intent, attempts=attempts,
        bindings={name: dict(path=audit + '/' + name + '.json', sha256=contract.sha(value), uid=0, gid=0, mode=0o600)
            for name, value in (('qualification', final), ('qualification-successor-pending', pending),
                                 ('qualification-successor-intent', qualification_intent))},
        units={'fc-qual-' + reader.plan['operation'] + '-' + kind + '.service':
            dict(ActiveState='inactive', MainPID='0', cgroup_pids=[]) for kind in
            ('root-successor', 'root-directory-successor', 'load-successor', 'http-successor', 'load-successor-loadretry')})
    observed['record_bindings']['staged']['sha256'] = contract.sha(stage)
    command = replace(command, stage='QUALIFY_CONSUMERS', name='qualify_consumers')
    intent = dict(intent, command=asdict(command))
    return reader, command, intent, reader.envelope(command, intent, observed)


def test_offline_qualification_requires_raw_native_probe_evidence(qualified_consumers):
    reader, command, intent, evidence = qualified_consumers
    facts = reader.verify(command, intent, evidence, evidence['observation']['observed_at'])
    assert set(facts['qualification']) == {'root', 'root-directory', 'load', 'http'}
    assert facts['issuance_proven'] is facts['http_registration_proven'] is False
    compile(acceptance.CONSUMERS_READBACK + acceptance.QUALIFICATION_READBACK + '\nprint(json.dumps(observation))',
            '<qualification-readback>', 'exec')


@pytest.mark.parametrize('changed', ['missing_attempt', 'duplicate_attempt', 'raw_hash', 'foreign_gateway',
                                    'remaining_process', 'missing_unit', 'uid', 'producer_only'])
def test_offline_qualification_does_not_accept_summary_or_stale_resource(qualified_consumers, changed):
    reader, command, intent, evidence = qualified_consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    proof = observed['qualification']
    if changed == 'missing_attempt':
        proof['attempts'].pop()
    elif changed == 'duplicate_attempt':
        proof['attempts'].append(copy.deepcopy(proof['attempts'][0]))
    elif changed == 'raw_hash':
        proof['attempts'][0]['stdout_b64'] = base64.b64encode(b'{"result":"PASS"}').decode()
    elif changed == 'foreign_gateway':
        observed['gateway_sources']['NL1']['source_binding']['sha256'] = '8' * 64
    elif changed == 'remaining_process':
        next(iter(proof['units'].values()))['cgroup_pids'] = ['123']
    elif changed == 'missing_unit':
        proof['units'].pop(next(iter(proof['units'])))
    elif changed == 'uid':
        observed['unit_uids'][adapter.UNITS['load']] += 1
    else:
        observed['qualification'] = dict(result='PASS')
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)


@pytest.mark.parametrize('changed', ['file_hash', 'hardlink', 'missing_file', 'foreign_child', 'directory_mode',
    'view_hash', 'missing_view', 'prestate', 'foreign_intent', 'manifest', 'unit_mount', 'unit_exec',
    'unit_missing', 'timer_enablement', 'timer_stopped', 'record_hash', 'producer_only'])
def test_offline_consumer_stage_rejects_conflicting_or_partial_observations(consumers, changed):
    reader, command, intent, evidence = consumers
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    first = next(iter(observed['files']))
    view = next(iter(observed['view_files']))
    directory = next(iter(observed['directories']))
    unit = adapter.UNITS['load']
    timer = adapter.UNITS['renewal'].replace('.service', '.timer')
    if changed == 'file_hash':
        observed['files'][first]['binding']['sha256'] = '9' * 64
    elif changed == 'hardlink':
        observed['files'][first]['metadata']['nlink'] = 2
    elif changed == 'missing_file':
        observed['files'].pop(first)
    elif changed == 'foreign_child':
        observed['directories'][directory]['children'].append('foreign')
    elif changed == 'directory_mode':
        observed['directories'][directory]['metadata']['mode'] = 0o700
    elif changed == 'view_hash':
        observed['view_files'][view]['binding']['sha256'] = '9' * 64
    elif changed == 'missing_view':
        observed['view_files'].pop(view)
    elif changed == 'prestate':
        observed['records']['consumer-prestate.private'][unit]['state']['ExecStart'] = 'foreign'
    elif changed == 'foreign_intent':
        observed['records']['stage-intent']['operation'] = 'foreign'
    elif changed == 'manifest':
        observed['records']['manifest']['operation'] = 'foreign'
    elif changed == 'unit_mount':
        observed['units'][unit]['BindReadOnlyPaths'] = '/foreign:/usr/bin/ssh'
    elif changed == 'unit_exec':
        observed['units'][unit]['ExecStart'] = 'foreign'
    elif changed == 'unit_missing':
        observed['units'].pop(unit)
    elif changed == 'timer_enablement':
        observed['timers'][timer]['UnitFileState'] = 'disabled'
    elif changed == 'timer_stopped':
        observed['timers'][timer]['ActiveState'] = 'inactive'
    elif changed == 'record_hash':
        observed['record_bindings']['staged']['sha256'] = '9' * 64
    else:
        observed = dict(result='PASS')
    evidence = reader.envelope(command, intent, observed)
    with pytest.raises((core.Rejected, KeyError)):
        reader.verify(command, intent, evidence, intent['recorded_at'] + 2)
