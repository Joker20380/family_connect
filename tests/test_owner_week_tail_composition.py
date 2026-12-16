"""Offline native composition contracts; no physical or production acceptance."""

import ast
import copy
import datetime
import inspect
import io
import json
import os
from pathlib import Path
import stat
import subprocess
from contextlib import redirect_stdout
from types import SimpleNamespace
from dataclasses import replace

import pytest

from scripts import owner_week_tail_component as tail
from scripts import owner_week_native_plan as native
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_successor as core
from scripts import owner_week_preflight as preflight
from scripts import owner_week_generation as generation
from test_owner_week_generation import emergency
from test_owner_week_native_plan import native_package as retained_native_package
from test_owner_week_route_acceptance import prepared_route
from test_owner_week_consumer_acceptance import consumers, qualified_consumers
from test_owner_week_timer_acceptance import restored
from owner_week_login_child_fixture import LoginChildOS

HOST_POPEN = subprocess.Popen


@pytest.fixture
def login_children(tmp_path, monkeypatch):
    child = LoginChildOS(tmp_path/'login-home', monkeypatch)
    try:
        yield child
    finally:
        child.close()


@pytest.fixture
def native_package(retained_native_package, emergency):
    package = dict(retained_native_package)
    directory = package['directory'].with_name('native-plan')
    observations = json.loads(Path(os.environ['FC_SCOPED_NATIVE_OBSERVATIONS']).read_bytes())
    plan = native.issue(package['previous'], package['candidate'], json.loads((emergency['root']/'plan.json').read_bytes()),
        observations, directory, package['sources'])
    directory.mkdir(mode=0o700)
    for name in ('journal', 'receipts', 'evidence'):
        (directory/name).mkdir(mode=0o700)
    tail.save(directory/'plan.json', plan)
    (directory/'plan.sha256').write_text(core.digest(core.canonical(plan))+'\n')
    (directory/'plan.sha256').chmod(0o600)
    package['directory'] = directory
    return package


@pytest.fixture
def composed(native_package, prepared_route, monkeypatch):
    package = native_package
    observed = copy.deepcopy(prepared_route[3]['observation'])
    clock = SimpleNamespace(time=lambda: observed['observed_at'], time_ns=lambda: clock.monotonic_ns(),
        monotonic_ns=lambda: next(ticks), monotonic=lambda: clock.monotonic_ns()/1e9,
        sleep=lambda seconds: pytest.fail('Unexpected offline polling wait'))
    ticks = iter(range(1000000000, 1000000000000, 1000))
    monkeypatch.setattr(tail, 'time', clock)
    observations = []

    def resolve(route, plan, phase, *, fresh):
        assert phase == 'prepare' and fresh is True
        return tail.resolve_prepared_route(route, plan, package['candidate'], package['directory'])

    composition = native.composition(**package, receipt_resolver=resolve)
    route, plan = composition['route'], composition['plan']
    monkeypatch.setattr(route, 'time', clock)
    monkeypatch.setattr(composition['services'], 'time', clock)
    receipt = prepared_route[0].route_prepare(prepared_route[1], observed)['native_receipt']
    effects = []
    remote_calls = []
    state = SimpleNamespace(observed=observed, receipt=receipt, observations=observations,
        effects=effects, calls=remote_calls, composition=composition, package=package, clock=clock,
        corrupt=None, switched=False, restored=False)

    class RemotePath:
        def __init__(self, path):
            self.path = str(path)

        def __truediv__(self, child):
            return RemotePath(self.path+'/'+str(child))

        def lstat(self):
            for entry in receipt['sockets'].values():
                if self.path == entry['path']:
                    return SimpleNamespace(st_mode=stat.S_IFSOCK|entry['mode'], st_dev=entry['dev'],
                        st_ino=entry['inode'], st_uid=entry['uid'], st_gid=entry['gid'])
            raise AssertionError(self.path)

        def stat(self):
            assert self.path == '/proc/123'
            return SimpleNamespace(st_uid=0)

        def glob(self, pattern):
            assert self.path == plan['paths']['audit']+'/sessions' and pattern == '*-attached.json'
            return [RemotePath(self.path+'/123-attached.json')]

        def iterdir(self):
            assert self.path == '/proc/123/fd'
            return [RemotePath(self.path+'/10'), RemotePath(self.path+'/11')]

        def read_text(self):
            if self.path == '/proc/net/tcp':
                return 'header\n'+'\n'.join('0: 0100007F:%04X 00000000:0000 0A 0 0 0 0 0 %s' %
                    (port, inode) for port, inode in zip(plan['r1']['ports'].values(), ('10', '11')))
            assert self.path == '/proc/123/stat'
            return '(sshd) '+' '.join(['0']*19+['42'])

        def read_bytes(self):
            assert self.path == '/proc/123/cmdline'
            return b'sshd: test\0'

    def verify_program(payload):
        namespace = dict(P=payload, Path=RemotePath, time=clock, json=json, stat=stat, require=core.require,
            binding=lambda path: observed['files'][path]['binding'],
            unit_state=lambda name: observed['units'][name],
            secure_read=lambda path: core.canonical(dict(pid=123, start='42', expires_at=plan['forward_expires_at'],
                descriptors=['socket:[10]', 'socket:[11]'])),
            os=SimpleNamespace(readlink=lambda path: 'socket:['+path.path.rsplit('/',1)[1]+']'))
        output = io.StringIO()
        with redirect_stdout(output):
            exec(compile(route.VERIFY_RU, 'actual-generated-VERIFY_RU', 'exec'), namespace)
        return json.loads(output.getvalue())

    def remote(program, payload, node):
        remote_calls.append((node, program, copy.deepcopy(payload)))
        if program.startswith('try:\n') and 'FORWARD_LISTENER_MISSING' in program:
            return verify_program(payload)
        if program.startswith('try:\n') and 'GRANT_RECEIPT' in program:
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], verified=True)
        if program == route.VERIFY_RU:
            return verify_program(payload)
        if program == acceptance.ROUTE_PREPARE_READBACK:
            assert node == 'RU' and payload == dict(plan=plan,
                files=acceptance.route_prepare_files(package['candidate'], plan))
            result = copy.deepcopy(observed)
            result.update(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                monotonic_ns=clock.monotonic_ns())
            if state.corrupt:
                state.corrupt(result, len(observations))
            observations.append(result)
            return result
        if 'native_tail_prerequisites' in program:
            assert payload == dict(role=node)
            return dict(role=node, read_only=True)
        if program == route.APPLY_GRANTS:
            assert payload['plan'] == plan and payload['node'] == node and payload['cleanup_source'] == route.GRANT_CLEANUP
            effects.append('grant-'+node)
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'])
        if program == route.VERIFY_GRANTS:
            assert payload == dict(plan=plan)
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], verified=True)
        if program == route.PREPARE_ROUTE:
            assert payload == dict(plan=plan, cleanup_source=route.ROUTE_CLEANUP)
            effects.append('prepare')
            return receipt
        if program == route.STATUS_REMOTE:
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'])
        if "'PREPARED_READBACK_SCOPE'" in program:
            assert payload['stage'] == receipt
            return dict(operation=plan['operation'])
        return state.remaining_transport(program, payload, node)

    def command(argv, **keywords):
        if argv[0].endswith('ssh'):
            node = next(role for role in ('RU', 'NL1', 'NL2') if argv == route._ssh_argv(plan, role)+[argv[-1]])
            assert ' -E -s -B -' in argv[-1]
            text = keywords['input'].decode()
            prefix = route.REMOTE_COMMON+'\nP=json.loads('
            assert text.startswith(prefix)
            assignment, program = text[len(route.REMOTE_COMMON)+1:].split('\n', 1)
            payload = json.loads(ast.literal_eval(ast.parse(assignment).body[0].value.args[0]))
            output = remote(program, payload, node)
        elif argv[:3] == ['systemctl', '--user', 'show']:
            config = package['directory']/'owner-package/owner.json'
            if not config.exists():
                return subprocess.CompletedProcess(argv, 0, b'ActiveState=inactive\nMainPID=0\n', b'')
            return subprocess.CompletedProcess(argv, 0, ('ActiveState=active\nMainPID=123\nExecStart='+
                core.digest(config.read_bytes())+'\n').encode(), b'')
        elif argv[0] in ('systemd-run', '/usr/bin/systemd-run'):
            effects.append('forward')
            output = {}
        else:
            raise AssertionError(argv)
        return subprocess.CompletedProcess(argv, 0, core.canonical(output), b'')

    monkeypatch.setattr(route, 'subprocess', SimpleNamespace(run=command, PIPE=subprocess.PIPE,
        TimeoutExpired=subprocess.TimeoutExpired))
    state.transport = remote
    state.verify_program = verify_program
    return state


def required_payload(program):
    return {entry.slice.value for entry in ast.walk(ast.parse(program))
        if isinstance(entry, ast.Subscript) and isinstance(entry.value, ast.Name) and
        entry.value.id == 'P' and isinstance(entry.slice, ast.Constant)}


@pytest.fixture
def setup_composition(composed, qualified_consumers):
    state = composed
    composition = state.composition
    route, recovery, services, plan = (composition[key] for key in ('route', 'recovery', 'services', 'plan'))
    observation = copy.deepcopy(qualified_consumers[3]['observation'])
    qualification = observation['qualification']
    sources = observation['gateway_sources']

    def transport(program, payload, node):
        specific = program.removeprefix(recovery.remote_source)
        assert not required_payload(specific)-payload.keys(), ('MISSING_PAYLOAD', required_payload(specific)-payload.keys())
        if program == services.SOURCE_PROOF:
            assert payload == dict(node=node)
            return sources[node]
        if specific == services.PREDECESSOR_GUARD+recovery.stage_source:
            assert payload['manifest'] == recovery.manifest and payload['route']['RU']['session']['pid'] == 123
            state.effects.append('carriers')
            return observation['records']['staged']
        if specific == recovery.status_source:
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], staged=observation['records']['staged'])
        if specific == acceptance.CONSUMERS_READBACK+acceptance.QUALIFICATION_READBACK+'\nprint(json.dumps(observation))':
            assert payload['installed'] is False
            return observation
        if specific.endswith(recovery.qualify_source):
            assert payload['probe'] == recovery.probe_source
            assert payload['intent']['operation'] == plan['operation']
            state.effects.append('qualify')
            return qualification['pending']
        if specific == services.PUBLISH_QUALIFICATION:
            assert payload['pending'] == qualification['pending']
            assert payload['sources_before'] == payload['sources_after'] == sources
            assert payload['gateway_sha256'] == services.GATEWAY_SHA256
            state.effects.append('qualification-publish')
            return qualification['final']
        raise AssertionError('Unmodelled external command: '+specific[-160:])

    state.remaining_transport = transport
    return state


def test_real_component_setup_composition_through_qualification(setup_composition):
    state = setup_composition
    composition = state.composition
    spans = []
    def effect(name, action, readback):
        return tail.measured(state.package['directory'], 'setup-'+name,
            lambda: dict(producer=action(), independent=readback()), spans)
    tail.setup_effects(composition['route'], composition['recovery'], composition['plan'],
        state.package['directory'], effect)
    assert state.effects == ['grant-NL1', 'grant-NL2', 'prepare', 'forward', 'carriers', 'qualify', 'qualification-publish']
    assert [entry['name'] for entry in spans] == ['setup-grant-NL1', 'setup-grant-NL2', 'setup-route',
        'setup-owner', 'setup-carriers', 'setup-qualification']


@pytest.fixture
def post_setup_composition(setup_composition, emergency, monkeypatch):
    state = setup_composition
    composition = state.composition
    tail.setup_effects(composition['route'], composition['recovery'], composition['plan'],
        state.package['directory'], lambda name, action, readback: (action(), readback()))
    previous, candidate = state.package['previous'], state.package['candidate']
    descriptor = previous.descriptor.value
    modules = generation.predecessor_modules(descriptor, state.package['tools'], emergency['root'])
    parent, unused_services, verifier = modules
    plan = parent.load_plan(emergency['root'])
    actual_route = parent.get_route(plan)
    operation = 'scheduled-offline-component-collection'
    clock = state.clock
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    units = {unit: dict(value['before']) for unit, value in candidate.value['consumer_transition']['units'].items()}
    directory = dict(current_validation='PASS', sha256='d'*64, expires_unix=int(clock.time())+3600)
    tx = dict(operation_id=operation, sha256='e'*64, state='COMMITTED', commit_decided=True)
    strict = dict(owner=None, observed_at=int(clock.time()), operation_id=operation, transaction=tx,
        transaction_binding=dict(sha256='e'*64), verified_inputs_sha256='f'*64,
        terminal=dict(verified=True, result='CLEANED'), directory=directory,
        directories={node: directory for node in ('NL', 'NL2')},
        bootstrap=dict(ActiveState='active', MainPID='123', NRestarts='0'),
        material=dict(trust_anchor_verified=True, crl_sha256='c'*64, crl_sequence=10,
            authority_expires_at=int(clock.time())+3600, leaf_expires_at=int(clock.time())+3600,
            crl_expires_at=int(clock.time())+3600))
    catalog = primitives.transition.resource_catalog(candidate.value['generation'])
    seen = []

    def external_read(current, node, program, payload, **keywords):
        assert current == plan
        seen.append((node, program, copy.deepcopy(payload)))
        if program.startswith("print(json.dumps(dict(boot_id="):
            return dict(boot_id=boot, monotonic_ns=clock.monotonic_ns())
        if 'expected_current_operation' in payload:
            assert payload['expected_current_operation'] in (None, operation)
            assert payload['expected_transaction_sha256'] in (None, tx['sha256'])
            return copy.deepcopy(strict)
        if program == verifier._reference(plan).REMOTE:
            return dict(owner=None, owner_after=None, coordinator=dict(transaction=tx),
                archive=dict(verified=True, operation=operation), readback_unchanged=True)
        if program == actual_route.VERIFY_RU:
            assert payload == dict(plan=plan)
            return dict(operation=descriptor['operation'], verified=True)
        if program == actual_route.VERIFY_GRANTS:
            assert payload == dict(plan=plan)
            return dict(operation=descriptor['operation'], verified=True, expires_at=descriptor['expires_at'])
        if program == verifier.SCHEDULED_READ:
            assert payload['operation'] == plan['operation']
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], remote_mutations=False)
        assert program == preflight.REMOTE_INVENTORY
        occupied = {category: sorted(item['name'] for item in catalog.values() if item['host'] == node and
            item['category'] == category and item['stage'] in
            ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE', 'STAGE_CONSUMERS')) for category in payload['resources']}
        if getattr(state, 'foreign_resource', False) and node == 'RU':
            occupied['directories'].append('/offline/foreign-resource')
        return dict(occupied=occupied, units=copy.deepcopy(units) if node == 'RU' else {},
            files={path: dict(value) for path, value in descriptor['carriers']['files'].items()} if node == 'RU' else {})

    monkeypatch.setattr(parent, 'remote_json', external_read)
    monkeypatch.setattr(generation, 'predecessor_modules', lambda *args: modules)
    monkeypatch.setattr(verifier, 'time', clock)
    monkeypatch.setattr(preflight, 'time', clock)
    monkeypatch.setattr(preflight, 'unit_state', lambda name: dict(LoadState='loaded' if
        name == candidate.value['generation']['paths']['owner_unit'] else 'not-found'))
    monkeypatch.setattr(preflight, 'owner_observation', lambda *args: dict(owner=dict(ActiveState='active',
        MainPID='123', InvocationID='a'*32), runtime_sha256=descriptor['runtime']['sha256'],
        agent=dict(public_key_sha256=descriptor['owner']['key']['sha256'], uid=os.geteuid())))
    monkeypatch.setattr(tail, 'network', lambda *args: {})
    root = state.package['directory'].parent
    (root/'preflight').mkdir()
    value = dict(configuration={}, tools=state.package['tools'], predecessor_root=emergency['root'],
        login_source=emergency['manifest']['login_source']['path'])
    state.value, state.strict, state.root = value, strict, root
    return state


def test_original_post_setup_collector_refuses_its_occupied_resources(post_setup_composition):
    state = post_setup_composition
    previous, candidate = state.package['previous'], state.package['candidate']
    root, value = state.root, state.value
    before = list(state.effects)
    with pytest.raises(core.Rejected, match='^RESOURCE_CONFLICT$'):
        preflight.collect_authenticated(previous.descriptor.value, candidate.value['generation'], value['tools'],
            value['predecessor_root'], value['login_source'], root/'preflight')
    assert state.effects == before
    inventory = json.loads((root/'preflight/readback.private.json').read_bytes())
    assert inventory['health']['result'] == 'COMMITTED_CLEANED_CURRENT'
    assert all(value['owner'] is None for value in inventory['health']['nodes'].values())
    assert inventory['occupied']['ports'] == sorted(candidate.value['generation']['ports'].values())
    assert set(inventory['occupied']['sockets']) == set(candidate.value['generation']['paths']['sockets'].values())
    assert not (root/'component.authorization.json').exists()
    assert not (root/'login-install.intent.json').exists()
    assert not (root/'switch-dispatch.intent.json').exists()


def grant_readback(route, plan, node):
    expected = acceptance.expected_grants(plan, node)
    audit, base = plan['paths']['grants_audit'], plan['paths']['grant_expiry_base']
    entries, files = [], {}
    for index, (path, spec) in enumerate(expected.items()):
        before = {key: spec['before'][key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
        entries.append(dict(before, index=index, added_sha256=spec['added_sha256'], after_sha256=spec['after_sha256']))
        files[path] = dict(current=dict(before, sha256=spec['after_sha256']),
            metadata=dict(regular=True, nlink=1, inode=index+3, uid=before['uid'], gid=before['gid'], mode=before['mode']),
            line_hashes=spec['line_hashes'], before=dict(path=audit+'/'+str(index)+'-before',
                sha256=before['sha256'], uid=0, gid=0, mode=0o600),
            after=dict(path=audit+'/'+str(index)+'-after', sha256=spec['after_sha256'], uid=0, gid=0, mode=0o600))
    intent = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], expires_at=plan['expires_at'], entries=entries)
    units = {suffix: dict(Id=base+suffix, LoadState='loaded', InvocationID='a'*32 if suffix == '.timer' else '',
        FragmentPath='/run/systemd/transient/'+base+suffix) for suffix in ('.timer', '.service')}
    calendar = datetime.datetime.fromtimestamp(plan['expires_at'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    units['.timer'].update(ActiveState='active', SubState='waiting', Triggers=base+'.service',
        TimersCalendar='{ OnCalendar='+calendar+' ; next_elapse=0 }')
    units['.service'].update(ActiveState='inactive', MainPID='0', ExecStart='path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I '+
        audit+'/grant_cleanup.py '+audit+' ; ignore_errors=no')
    return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], node=node, observed_at=plan['created_at']+1,
        boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', monotonic_ns=1000000000, read_only=True,
        audit=dict(directory=True, uid=0, gid=0, mode=0o700, inode=1), intent=intent,
        intent_binding=dict(path=audit+'/grant-intent.json', sha256=core.digest(core.canonical(intent)), uid=0, gid=0, mode=0o600),
        cleanup=dict(path=audit+'/grant_cleanup.py', sha256=core.digest(route.GRANT_CLEANUP.encode()), uid=0, gid=0, mode=0o600),
        units=units, unit_files={suffix: dict(binding=dict(path=units[suffix]['FragmentPath'], uid=0, gid=0, mode=0o644,
            sha256='6'*64), metadata=dict(regular=True, nlink=1, inode=4, uid=0, gid=0, mode=0o644))
            for suffix in units}, files=files)


@pytest.mark.parametrize('defect', [None, 'foreign-resource', 'authority', 'unknown-qualification', 'login-enable'])
def test_complete_component_composition_offline(post_setup_composition, restored, monkeypatch, defect, login_children):
    state = post_setup_composition
    composition, root, value = state.composition, state.root, state.value
    route, recovery, services, plan = (composition[key] for key in ('route', 'recovery', 'services', 'plan'))
    previous = replace(state.package['previous'], origin='DISPOSABLE_BASELINE')
    candidate = state.package['candidate']
    original_transport = state.remaining_transport
    state.foreign_resource = defect == 'foreign-resource'
    timers = restored[3]['observation']
    live = {primitives.adapter.UNITS[name]: dict(state=dict(InvocationID=('b' if name == 'http' else 'c')*32,
        MainPID='222' if name == 'http' else '333'), verified=True) for name in ('http', 'load')}
    rebound = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], result='CONSUMERS_REBOUND', live=live)

    def transport(program, payload, node):
        specific = program.removeprefix(recovery.remote_source)
        if program == acceptance.GRANTS_READBACK:
            assert payload == dict(plan=plan, node=node)
            return grant_readback(route, plan, node)
        if 'expected_current_operation' in payload:
            return copy.deepcopy(state.strict)
        if program == services.QUIET_CURRENT:
            return dict(result='CURRENT_QUIET', operation_id=state.strict['operation_id'], transaction_sha256='e'*64)
        if program.startswith(services.NO_ISSUANCE_GUARD):
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True)
        assert not required_payload(specific)-payload.keys(), ('MISSING_PAYLOAD', required_payload(specific)-payload.keys())
        if specific == services.PREDECESSOR_GUARD+services.HOLD_TIMERS:
            state.effects.append('hold')
            return timers['records']['timers-held']
        if specific == services.PREDECESSOR_GUARD+recovery.rebind_start_source:
            worker = payload['worker_source']
            assert recovery.rebind_worker_source in worker and native.SWITCH_GUARD in worker
            worker_payload = ast.parse(worker[len(route.REMOTE_COMMON)+1:]).body[0].value.args[0]
            decoded = json.loads(ast.literal_eval(worker_payload))
            assert decoded['switch_admission'] == payload['switch_admission']
            compile(worker, '<actual-composed-switch-worker>', 'exec')
            state.effects.append('switch')
            state.switched = True
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'])
        if specific == recovery.status_source and state.switched:
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], rebound=rebound)
        if specific == tail.WORKER_READBACK:
            return dict(records={name:dict(mtime_ns=stamp) for name,stamp in (
                ('rebind-launch-intent',100), ('rebind-worker-entered',110), ('http-stop-intent',120),
                ('http-old-stopped',130), ('consumers-rebound',150))})
        if specific == primitives.BINDING_READBACK:
            return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], remote_mutations=False,
                manifest_sha256=recovery.manifest_sha256, units={unit:{} for unit in primitives.adapter.UNITS.values()}, live=live)
        if specific == primitives.TIMER_READBACK:
            result = copy.deepcopy(timers)
            if not state.restored:
                for name in ('timers-restore-intent', 'timers-restored'):
                    result['records'].pop(name)
                    result['record_bindings'].pop(name)
                for timer in result['timers'].values(): timer['ActiveState'] = 'inactive'
            return result
        if specific == services.NO_ISSUANCE_FINISH+recovery.finish_source:
            assert payload['current_acceptance']['result'] == 'CURRENT_TERMINAL_MATERIAL_VERIFIED'
            assert set(payload['fresh_renewal']) == {'RU', 'NL1', 'NL2'}
            state.effects.append('restore')
            state.restored = True
            return timers['records']['timers-restored']
        result = original_transport(program, payload, node)
        if defect == 'unknown-qualification' and 'qualification' in result:
            result = copy.deepcopy(result)
            result['qualification']['final']['result'] = 'UNKNOWN'
            final = result['qualification']['final']
            result['qualification']['bindings']['qualification']['sha256'] = core.digest(core.canonical(final))
        return result

    state.remaining_transport = transport
    monkeypatch.setattr(composition['verifier'], 'time', state.clock)
    key = root/'test-key'
    process = HOST_POPEN(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-f',str(key)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.communicate(timeout=10) == (b'',b'') and process.returncode == 0
    original_binding, original_read = core.binding, core.read_bound
    anchor, public = Path('/etc/fc-tail-component.pub'), key.with_suffix('.pub')
    monkeypatch.setattr(core, 'binding', lambda path: dict(original_binding(public), uid=0, mode=0o644)
        if Path(path) == anchor else original_binding(path))
    monkeypatch.setattr(core, 'read_bound', lambda path, binding: public.read_bytes()
        if Path(path) == anchor else original_read(path, binding))

    def signing(argv, **keywords):
        assert argv[:3] in (['/usr/bin/ssh-keygen','-Y','sign'], ['/usr/bin/ssh-keygen','-Y','verify'])
        process = HOST_POPEN(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate(keywords.get('input'), timeout=10)
        assert process.returncode == 0, stderr.decode()
        return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)

    monkeypatch.setattr(tail, 'subprocess', SimpleNamespace(run=signing, PIPE=subprocess.PIPE))
    setup_auth = tail.signed_authorization(root, 'setup', dict(operation=plan['operation'],
        native_plan_sha256='0'*64 if defect == 'authority' else plan['_sha256'], candidate_sha256=candidate.sha256,
        not_before=int(state.clock.time()), not_after=int(state.clock.time())+600), key)
    tail.save(root/'setup-complete.json', dict(scope=tail.SCOPE, authorization=setup_auth))
    value['test_signing_key'] = str(key)

    def login_command(argv, **keywords):
        if argv[-1] == '--install':
            assert argv[:2] == ['/usr/bin/python3','-I']
            assert Path(argv[2]) == state.package['directory']/'owner-package/scoped-login.py'
            state.effects.append('login')
        return login_children.run(argv, **keywords)

    monkeypatch.setattr(primitives, 'subprocess', SimpleNamespace(run=login_command, DEVNULL=subprocess.DEVNULL,
        TimeoutExpired=subprocess.TimeoutExpired, CompletedProcess=subprocess.CompletedProcess))
    if defect == 'login-enable':
        login_children.defect = 'enable'
        with pytest.raises(core.Rejected, match='^LOGIN_INSTALL_UNKNOWN_USE_READBACK$'):
            tail.component_tail(value, root, previous, candidate, composition, setup_auth, 1, 2)
        assert state.effects == ['grant-NL1','grant-NL2','prepare','forward','carriers','qualify',
            'qualification-publish','login']
        diagnostic = json.loads((state.package['directory']/'evidence/login-install.independent.json').read_bytes())
        assert diagnostic['outcome'] == 'UNKNOWN' and diagnostic['failure'] == 'LOGIN_READBACK_INCOMPLETE'
        assert (root/'login-install.failure.json').exists()
        assert not (root/'login-install.component-receipt.json').exists()
        return
    if defect:
        reason = {'foreign-resource':'TAIL_POST_SETUP_RESOURCE_SCOPE', 'authority':'TAIL_POST_SETUP_SCOPE',
            'unknown-qualification':'QUALIFICATION_INCOMPLETE'}[defect]
        with pytest.raises(core.Rejected, match=reason):
            tail.component_tail(value, root, previous, candidate, composition, setup_auth, 1, 2)
        assert 'login' not in state.effects and 'hold' not in state.effects
        assert not (root/'component.authorization.json').exists()
        return
    result = tail.component_tail(value, root, previous, candidate, composition, setup_auth, 1, 2)
    assert state.effects == ['grant-NL1','grant-NL2','prepare','forward','carriers','qualify','qualification-publish',
        'login','hold','switch','restore']
    assert result['status'] == 'EXACT_TAIL_COMPONENT_OBSERVED' and result['full_r2_acceptance'] is False
    assert result['component_switch_admission']['full_r2_admission'] is False


def prepare_and_forward(state):
    route, plan = state.composition['route'], state.composition['plan']
    directory = state.package['directory']
    tail.setup_grants(route, plan, directory, lambda name, action, read: (action(), read()))
    route._once(plan, 'prepare', lambda: route.remote_json(plan, 'RU', route.PREPARE_ROUTE,
        dict(plan=plan, cleanup_source=route.ROUTE_CLEANUP)))
    route._once(plan, 'forward', lambda: route.start_owner(plan))


def test_original_composition_defect_is_exact_missing_verified_stage(composed):
    prepare_and_forward(composed)
    route = composed.composition['route']
    route.remote_json = inspect.getclosurevars(route.remote_json).nonlocals['transport']
    with pytest.raises(KeyError, match='verified_stage'):
        route.verify_route(composed.composition['plan'])
    assert not (composed.package['directory']/'receipts/route-verified.json').exists()


def test_all_saved_callbacks_use_independent_prepare_resolver(composed):
    prepare_and_forward(composed)
    composition = composed.composition
    route, plan, recovery = composition['route'], composition['plan'], composition['recovery']
    assert composition['bridge'].remote_json is route.remote_json
    assert recovery.successor is composition['bridge'] and recovery.route is route
    result = route.verify_route(plan)
    assert result['RU']['session']['pid'] == 123
    assert len(composed.observations) == 2
    recovery.fresh(quiet=False)
    composition['bridge'].remote_json(plan, 'RU', route.VERIFY_RU, dict(plan=plan))
    assert len(composed.observations) == 6
    assert list(composed.package['directory'].glob('prepare-independent-*.json'))


@pytest.mark.parametrize('defect', ['no-readback', 'operation', 'plan', 'stale', 'substitution',
    'resources', 'producer', 'unknown', 'candidate', 'target', 'missing-resolver'])
def test_prepare_refusal_precedes_next_modifying_call(composed, defect):
    prepare_and_forward(composed)
    route, plan, recovery = composed.composition['route'], composed.composition['plan'], composed.composition['recovery']
    receipt = composed.package['directory']/'receipts/prepare.json'
    if defect == 'unknown':
        receipt.unlink()
    elif defect == 'producer':
        value = json.loads(receipt.read_bytes())
        value['result']['source_sha256'] = '0'*64
        receipt.write_bytes(core.canonical(value))
    elif defect == 'candidate':
        composed.package['candidate'] = SimpleNamespace(sha256='0'*64, value=composed.package['candidate'].value)
    elif defect == 'missing-resolver':
        route.remote_json = native.prepare_readback_transport(route, None)
    elif defect == 'target':
        with pytest.raises(core.Rejected, match='NATIVE_ROUTE_VERIFY_PAYLOAD'):
            route.remote_json(plan, 'NL1', route.VERIFY_RU, dict(plan=plan))
        return
    else:
        def corrupt(value, index):
            if defect == 'no-readback':
                raise RuntimeError('independent transport unavailable')
            if defect == 'operation': value['operation'] = 'foreign'
            if defect == 'plan': value['plan_sha256'] = '0'*64
            if defect == 'stale': value['observed_at'] -= 121
            if defect == 'substitution': value['monotonic_ns'] = 1
            if defect == 'resources' and index == 1:
                value['directories'][plan['paths']['audit']]['inode'] += 1
        composed.corrupt = corrupt
    effects_before = list(composed.effects)
    with pytest.raises((core.Rejected, RuntimeError, FileNotFoundError)):
        recovery.stage()
    assert composed.effects == effects_before
    assert not (composed.package['directory']/'journal/successor-services-stage.intent.json').exists()
