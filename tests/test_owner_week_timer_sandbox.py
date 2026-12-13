import copy
import json
from pathlib import Path

import pytest

from scripts import owner_week_timer_sandbox as timers


class Backend:
    def __init__(self):
        self.owners, self.effects = {}, []
        self.generation, self.binding_identity = 'old', 'pinned'
        self.fail_stop, self.fail_start, self.immediate = None, None, False
        self.states = {}
        for name in timers.TIMERS:
            timer = dict(Id=timers.TIMERS[name], Unit=timers.SERVICES[name], LoadState='loaded',
                         ActiveState='active', SubState='waiting', UnitFileState='enabled',
                         InvocationID='timer-' + name, Job='', Persistent='no', AccuracyUSec='100ms',
                         RandomizedDelayUSec='0', FragmentPath='/run/' + timers.TIMERS[name],
                         DropInPaths='', NeedDaemonReload='no', definition_sha256='original',
                         LastTriggerUSecMonotonic='100')
            service = dict(LoadState='loaded', Type='oneshot', NeedDaemonReload='no',
                           ActiveState='inactive', SubState='dead', MainPID='0', Job='',
                           Result='success', ExecMainStatus='0', InvocationID='service-' + name,
                           definition_sha256='old')
            self.states[name] = dict(timer=timer, service=service)

    def boot(self):
        return 'boot'

    def identity(self):
        return self.binding_identity

    def observe(self, name):
        return copy.deepcopy(self.states[name])

    def hold_owner(self, name):
        return self.owners.get(name)

    def claim(self, name, operation):
        assert name not in self.owners
        self.owners[name] = operation

    def stop(self, name):
        self.effects.append(('stop', name))
        self.states[name]['timer'].update(ActiveState='inactive', SubState='dead')
        if self.fail_stop == name:
            raise TimeoutError('lost stop ACK')

    def start(self, name):
        self.effects.append(('start', name))
        self.states[name]['timer'].update(ActiveState='active', SubState='running', InvocationID='restored-' + name)
        if self.immediate:
            self.states[name]['service'].update(ActiveState='activating', SubState='start', MainPID='999')
        if self.fail_start == name:
            raise TimeoutError('lost restore ACK')

    def verify_binding(self, name, generation, state):
        if state['service']['definition_sha256'] != generation:
            raise ValueError('TIMER_EFFECTIVE_BINDING')

    def verify_new(self):
        for name in timers.TIMERS:
            self.verify_binding(name, 'new', self.states[name])

    def switch(self):
        self.effects.append(('switch',))
        self.generation = 'new'
        for state in self.states.values():
            state['service']['definition_sha256'] = 'new'
        return dict(verified=True)


@pytest.fixture
def context(tmp_path):
    backend = Backend()
    controller = timers.Controller(tmp_path / 'journal', backend, 'preview-sandbox-test', 'new', clock=lambda: 100)
    return controller, backend


def advance(controller):
    controller.capture()
    controller.hold()
    controller.drain()
    controller.switch()


@pytest.mark.parametrize('enabled,active', [('enabled', 'inactive'), ('disabled', 'inactive'),
                                         ('disabled', 'active'), ('enabled', 'active')])
def test_initial_state_ownership_and_no_enable_changes(context, enabled, active):
    controller, backend = context
    backend.states['directory']['timer'].update(UnitFileState=enabled, ActiveState=active)
    advance(controller)
    result = controller.restore()
    assert backend.states['directory']['timer']['UnitFileState'] == enabled
    assert result['directory']['restored'] is (active == 'active')
    assert ('start', 'directory') in backend.effects if active == 'active' else ('start', 'directory') not in backend.effects
    assert backend.hold_owner('directory') == (controller.operation if active == 'active' else None)


def test_running_oneshot_must_finish_naturally(context):
    controller, backend = context
    backend.states['renewal']['service'].update(ActiveState='activating', SubState='start', MainPID='123')
    controller.capture()
    controller.hold()
    with pytest.raises(ValueError, match='WRITER_UNSETTLED'):
        controller.drain()
    assert backend.states['renewal']['service']['MainPID'] == '123'
    backend.states['renewal']['service'].update(ActiveState='inactive', SubState='dead', MainPID='0')
    controller.drain()
    controller.switch()
    assert backend.effects == [('stop', 'renewal'), ('stop', 'directory'), ('switch',)]


@pytest.mark.parametrize('phase,name', [('stop', 'renewal'), ('stop', 'directory'),
                                     ('start', 'renewal'), ('start', 'directory')])
def test_unknown_never_replayed_even_after_controller_recovery(context, phase, name):
    controller, backend = context
    if phase == 'stop':
        backend.fail_stop = name
        controller.capture()
        execute = controller.hold
    else:
        advance(controller)
        backend.fail_start = name
        execute = controller.restore
    with pytest.raises(TimeoutError):
        execute()
    effects = copy.deepcopy(backend.effects)
    recovered = timers.Controller(controller.directory, backend, controller.operation, 'new', clock=lambda: 100)
    assert recovered.reconcile()['unknown']
    for method in (recovered.hold, recovered.drain, recovered.restore):
        with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
            method()
    assert backend.effects == effects
    assert backend.hold_owner('renewal') == controller.operation


def test_confirmed_holds_survive_controller_death_and_completed_restore_is_readonly(context):
    controller, backend = context
    controller.capture()
    controller.hold()
    recovered = timers.Controller(controller.directory, backend, controller.operation, 'new', clock=lambda: 101)
    recovered.hold()
    recovered.drain()
    recovered.switch()
    first = recovered.restore()
    effects = copy.deepcopy(backend.effects)
    assert recovered.restore() == first
    assert backend.effects == effects


@pytest.mark.parametrize('mutation', ['timer-definition', 'binding', 'foreign-hold', 'trigger', 'writer', 'generation'])
def test_foreign_change_refuses_switch(context, mutation):
    controller, backend = context
    controller.capture()
    controller.hold()
    controller.drain()
    if mutation == 'timer-definition':
        backend.states['renewal']['timer']['definition_sha256'] = 'foreign'
    elif mutation == 'binding':
        backend.states['renewal']['service']['definition_sha256'] = 'foreign'
    elif mutation == 'foreign-hold':
        backend.owners['renewal'] = 'foreign'
    elif mutation == 'trigger':
        backend.states['renewal']['timer']['LastTriggerUSecMonotonic'] = '200'
    elif mutation == 'writer':
        backend.states['renewal']['service']['InvocationID'] = 'foreign'
    else:
        backend.binding_identity = 'foreign'
    with pytest.raises(ValueError):
        controller.switch()
    assert ('switch',) not in backend.effects


@pytest.mark.parametrize('defect', ['foreign', 'incomplete', 'expiry', 'generation', 'inactive-without-receipt'])
def test_restore_gate(context, defect):
    controller, backend = context
    advance(controller)
    if defect == 'foreign':
        backend.owners['renewal'] = 'foreign'
    elif defect == 'incomplete':
        controller.path('switch', 'ack').unlink()
    elif defect == 'expiry':
        controller.clock = lambda: 221
    elif defect == 'generation':
        controller.generation = 'foreign'
    else:
        controller.path('hold-renewal', 'ack').unlink()
    with pytest.raises(ValueError):
        controller.restore()
    assert not any(effect[0] == 'start' for effect in backend.effects)


def test_foreign_hold_on_inactive_timer_not_adopted(context):
    controller, backend = context
    backend.states['renewal']['timer']['ActiveState'] = 'inactive'
    backend.owners['renewal'] = 'foreign'
    with pytest.raises(ValueError, match='FOREIGN_HOLD'):
        controller.capture()
    assert backend.effects == []


def test_persistent_missed_calendar_immediate_start_only_after_all_new_bindings(context):
    controller, backend = context
    backend.states['renewal']['timer']['Persistent'] = 'yes'
    backend.immediate = True
    advance(controller)
    backend.states['directory']['service']['definition_sha256'] = 'old'
    with pytest.raises(ValueError, match='EFFECTIVE_BINDING'):
        controller.restore()
    assert not any(effect[0] == 'start' for effect in backend.effects)
    backend.states['directory']['service']['definition_sha256'] = 'new'
    controller.restore()
    effects = copy.deepcopy(backend.effects)
    controller.restore()
    assert backend.effects == effects
    assert backend.states['renewal']['service']['MainPID'] == '999'


@pytest.mark.parametrize('result,code,job', [('failed', '1', ''), ('success', '0', '17')])
def test_inactive_alone_does_not_prove_writer_settled(context, result, code, job):
    controller, backend = context
    controller.capture()
    controller.hold()
    backend.states['renewal']['service'].update(Result=result, ExecMainStatus=code, Job=job)
    with pytest.raises(ValueError, match='WRITER_UNSETTLED'):
        controller.drain()


def test_intent_durable_before_stop_and_restore(context, monkeypatch):
    controller, backend = context
    original_stop, original_start = backend.stop, backend.start
    def stop(name):
        assert json.loads(controller.path('hold-' + name, 'intent').read_bytes())['outcome'] == 'UNKNOWN'
        original_stop(name)
    def start(name):
        assert controller.path('restore-' + name, 'intent').exists()
        original_start(name)
    monkeypatch.setattr(backend, 'stop', stop)
    monkeypatch.setattr(backend, 'start', start)
    advance(controller)
    controller.restore()


def test_real_backend_refuses_host_before_any_systemctl(monkeypatch):
    calls = []
    monkeypatch.setattr(timers.sandbox, 'guest_boundary', lambda: 'NL1')
    monkeypatch.setattr(timers.sandbox, 'run', lambda *args: calls.append(args))
    with pytest.raises(ValueError, match='RU_SANDBOX_ONLY'):
        timers.SystemdBackend()
    assert calls == []


def test_real_backend_queries_independent_units_with_repeated_properties(monkeypatch):
    backend = object.__new__(timers.SystemdBackend)
    backend.manifest = dict(operation='operation')
    monkeypatch.setattr(timers.observer, 'request', lambda: dict(identity=dict(operation='operation'), referenced=list(timers.observer.UNITS)))
    calls = []
    def run(arguments):
        from types import SimpleNamespace
        calls.append(arguments)
        if arguments[0] == 'busctl':
            return SimpleNamespace(stdout=b'{"data":["/unit"]}' if 'call' in arguments else b'{"data":[0]}')
        return SimpleNamespace(stdout=b'Id=unit\nControlGroup=\n' if 'show' in arguments else b'[Unit]\n')
    monkeypatch.setattr(timers.sandbox, 'run', run)
    backend.observe('renewal')
    assert [call[2] for call in calls if 'show' in call] == [timers.TIMERS['renewal'], timers.SERVICES['renewal']]
    assert all(',' not in argument for call in calls for argument in call)


def test_empty_physical_evidence_cannot_pass():
    assert timers.acceptance({}) == 'NOT_ACCEPTED'
    assert timers.acceptance(dict(status='PASS', final=dict(unknown=[]), generations={})) == 'NOT_ACCEPTED'


def test_real_controller_process_exit_leaves_unknown_not_permission_to_replay(context):
    import os
    controller, backend = context
    controller.capture()
    process = os.fork()
    if process == 0:
        controller.effect('hold-renewal', lambda: os._exit(7))
        os._exit(8)
    unused_pid, status = os.waitpid(process, 0)
    assert os.waitstatus_to_exitcode(status) == 7
    recovered = timers.Controller(controller.directory, backend, controller.operation, 'new', clock=lambda: 100)
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        recovered.hold()
    assert backend.effects == []


def test_rendered_oneshot_uses_accepted_properties_and_explicit_substitute(tmp_path, monkeypatch):
    import base64
    monkeypatch.setattr(timers, 'TEST', tmp_path)
    spec = dict(consumers={name: dict(properties=dict(User='root', ProtectSystem='strict', EnvironmentFiles=None,
        SystemCallFilter='~'), transition=dict(override_b64=base64.b64encode(b'[Service]\nBindPaths=\n').decode()))
        for name in timers.TIMERS})
    (tmp_path / 'root-new.json').write_text(json.dumps(spec))
    for name in timers.TIMERS:
        definition, override = timers.service_bytes(name, 'new')
        assert b'Type=oneshot\n' in definition and b'Restart=no\n' in definition
        assert b'ProtectSystem=strict\n' in definition
        assert ('--client ' + name + ' new').encode() in definition
        assert override == b'[Service]\nBindPaths=\n'


def test_timer_effects_never_target_services_or_nl_expiry(monkeypatch):
    backend = object.__new__(timers.SystemdBackend)
    calls = []
    monkeypatch.setattr(timers.sandbox, 'run', lambda arguments: calls.append(arguments))
    for name in timers.TIMERS:
        backend.stop(name)
        backend.start(name)
    assert calls == [['systemctl', verb, timers.TIMERS[name]] for name in timers.TIMERS for verb in ('stop', 'start')]
    with pytest.raises(ValueError, match='ALLOWLIST'):
        backend.stop('grant-expiry')


def test_timer_failed_acceptance_preserves_images_and_reports_not_accepted():
    result = dict(selected_native_consumer='timer-lifecycle', status='TRANSPORT_QUALIFIED_TIMER_LIFECYCLE_PASS',
                  timer_lifecycle=dict(status='PASS'))
    assert timers.sandbox.native_acceptance(result) == 'NOT_ACCEPTED'
    assert timers.sandbox.preserve_unknown_images(result)


@pytest.fixture
def physical_report(monkeypatch):
    from scripts import owner_week_http_lifecycle_sandbox as lifecycle
    monkeypatch.setattr(lifecycle, 'verify_dispatch', lambda *arguments: None)
    backend = Backend()
    operation = 'preview-sandbox-test'
    report = dict(status='PASS', initial=dict(operation=operation, generation='new', boot='boot',
        states=copy.deepcopy(backend.states)), final=dict(unknown=[], boot='boot', states=copy.deepcopy(backend.states),
        owners={name: operation for name in timers.TIMERS}), generations={}, holds={}, drained={}, restore={},
        held_active=dict(states={}, owners={name: operation for name in timers.TIMERS}),
        held_quiet=True, recovery_no_effect=True, switch={node: {} for node in timers.core.NODES},
        old_readbacks={node: dict(inspect={}, snapshot={}) for node in timers.core.NODES})
    report['readbacks'] = copy.deepcopy(report['old_readbacks'])
    reference = dict(status='PASS', identity=dict(operation=operation, boot='boot', connection=':1.9'), referenced=list(timers.observer.UNITS))
    report['setup'] = dict(observer=reference)
    report['observer_release'] = dict(status='PASS', identity=reference['identity'], referenced=[], released=list(timers.observer.UNITS), exited=True)
    report['switch'] = {node: {field: field for field in
        ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client')} for node in timers.core.NODES}
    actions = ['timer-setup', 'timer-capture', 'timer-hold', 'timer-release', 'timer-switch', 'timer-restore', 'timer-cleanup', 'timer-observer-release']
    report['rpc_attempts'] = {action+'---': dict(dispatched=True, acknowledged=True, outcome='ACKNOWLEDGED') for action in actions}
    for generation, pid in [('old', 7), ('new', 8)]:
        observed = report['generations'][generation] = dict(states=copy.deepcopy(backend.states), results={},
            bindings={}, processes={}, records={node: [] for node in timers.core.NODES}, boot='boot',
            parent_mount_namespace='controller', monotonic_usec=500)
        for name in timers.TIMERS:
            state = observed['states'][name]
            state['observer'] = copy.deepcopy(reference)
            state['service'].update(MainPID=str(pid), InvocationID=generation+'-'+name, ActiveState='activating',
                                    SubState='start', ControlGroup='/unit/'+name, start_monotonic_usec=200 if generation=='old' else 400,
                                    ExecMainPID=str(pid), ExecMainCode='1', exit_monotonic_usec=450)
            state['timer'].update(InvocationID=generation+'-timer-'+name, trigger_monotonic_usec=190 if generation=='old' else 390,
                                  active_monotonic_usec=100 if generation=='old' else 300)
            expected = observed['bindings'][name] = dict(wrapper_sha256='wrapper', sockets={}, operation=generation,
                                                        chains=copy.deepcopy(report['switch']))
            process = observed['processes'][name] = dict(pid=pid, starttime=str(pid), wrapper_sha256='wrapper',
                sockets={}, mount_namespace='consumer', uid=0, gid=0, groups=[0], cgroup='/unit/'+name,
                invocation=state['service']['InvocationID'])
            result = dict(invocation=state['service']['InvocationID'], pid=pid, operation=generation,
                wrapper_sha256='wrapper', sockets={}, mount_namespace='consumer', results={node: {} for node in timers.core.NODES},
                dispatches={node: dict(status='PASS', scope=dict(operation=operation, generation=generation, consumer=name,
                    node=node, invocation=state['service']['InvocationID'])) for node in timers.core.NODES},
                starttime=process['starttime'], uid=0, gid=0, groups=[0])
            observed['results']['timer-'+generation+'-'+name+'-result.json'] = result
            for node in timers.core.NODES:
                action = 'CREDENTIAL_RENEWAL_RPC' if name=='renewal' else 'READ_ONLY_SECURITY_SNAPSHOT'
                observed['records'][node].append(dict(request=dict(operation=action), returncode=0,
                    receiver_sha256=timers.native.RECEIVER_SHA, response=dict(schema=1, role='NL', operation_id=generation,
                    action='inspect', source_sha256=timers.native.SOURCE_SHA, result='PASS', payload={})))
                report['rpc_attempts']['timer-dispatch-'+generation+'-'+name+'-'+node] = dict(dispatched=True, acknowledged=True, outcome='ACKNOWLEDGED')
    for name in timers.TIMERS:
        old = copy.deepcopy(report['generations']['old']['states'][name])
        report['initial']['states'][name] = copy.deepcopy(old)
        old['timer']['ActiveState'] = 'inactive'
        report['holds'][name] = dict(held=True, observed=copy.deepcopy(old))
        report['held_active']['states'][name] = copy.deepcopy(old)
        old['service'].update(MainPID='0', ActiveState='inactive', SubState='dead')
        report['drained'][name] = copy.deepcopy(old)
        report['restore'][name] = dict(restored=True, observed=copy.deepcopy(report['generations']['new']['states'][name]))
        report['final']['states'][name] = copy.deepcopy(report['generations']['new']['states'][name])
        report['final']['states'][name]['timer']['ActiveState'] = 'inactive'
        report['final']['states'][name]['service'].update(MainPID='0', ActiveState='inactive', SubState='dead')
    report['restored_again'] = copy.deepcopy(report['restore'])
    report['cleanup'] = dict(before=copy.deepcopy(report['generations']['new']['states']))
    report['records'] = {node: report['generations']['old']['records'][node]+report['generations']['new']['records'][node] for node in timers.core.NODES}
    report['records_after_drain'] = copy.deepcopy(report['records'])
    report['records_after_hold'] = copy.deepcopy(report['generations']['old']['records'])
    report['dispatch_readbacks'] = {}
    for generation in ('old', 'new'):
        for index, name in enumerate(timers.TIMERS):
            for node in timers.core.NODES:
                offset = index + (2 if generation == 'new' else 0)
                report['dispatch_readbacks'][generation+'-'+name+'-'+node] = dict(
                    before=copy.deepcopy(report['records'][node][:offset]), after=copy.deepcopy(report['records'][node][:offset+1]),
                    before_material=report['readbacks'][node], after_material=report['readbacks'][node])
    return report


def test_complete_timer_report_fixture(physical_report):
    assert timers.acceptance(physical_report) == 'PASS'


@pytest.mark.parametrize('defect', ['receiver-record', 'missing-switch', 'restore-invocation', 'old-trigger',
                                  'old-hold-pid', 'refused-ack', 'missing-rpc'])
def test_independent_timer_validator_counterexamples(physical_report, defect):
    report = physical_report
    if defect == 'receiver-record':
        report['records'] = copy.deepcopy(report['records'])
        report['records']['nl1'][0]['returncode'] = 1
    elif defect == 'missing-switch':
        del report['switch']
    elif defect == 'restore-invocation':
        report['restore']['renewal']['observed']['timer']['InvocationID'] = 'foreign'
    elif defect == 'old-trigger':
        report['generations']['new']['states']['renewal']['timer']['LastTriggerUSecMonotonic'] = report['generations']['old']['states']['renewal']['timer']['LastTriggerUSecMonotonic']
        report['generations']['new']['states']['renewal']['timer']['trigger_monotonic_usec'] = 190
    elif defect == 'old-hold-pid':
        report['held_active']['states']['renewal']['service']['MainPID'] = '999'
    elif defect == 'refused-ack':
        report['rpc_attempts']['timer-switch---']['outcome'] = 'REFUSED'
    else:
        del report['rpc_attempts']['timer-hold---']
    assert timers.acceptance(report) == 'NOT_ACCEPTED'


def test_restore_receipt_rejects_replaced_active_timer(context):
    controller, backend = context
    advance(controller)
    controller.restore()
    backend.states['renewal']['timer']['InvocationID'] = 'foreign'
    with pytest.raises(ValueError, match='RESTORE_CHANGED'):
        controller.restore()


def test_cleanup_rejects_foreign_timer_without_effect(context, monkeypatch):
    controller, backend = context
    advance(controller)
    controller.restore()
    before = copy.deepcopy(backend.effects)
    backend.states['directory']['timer']['InvocationID'] = 'foreign'
    monkeypatch.setattr(timers, 'release_writers', lambda generation: pytest.fail('must not release'))
    with pytest.raises(ValueError, match='RESTORE_CHANGED'):
        controller.cleanup()
    assert before == backend.effects


@pytest.mark.parametrize('defect', ['late-record', 'boot', 'dispatch-scope', 'not-dispatched', 'receiver-delta'])
def test_extended_timer_proof_refuses_incomplete_evidence(physical_report, defect):
    if defect == 'late-record':
        physical_report['records_after_drain']['nl1'].append({})
    elif defect == 'boot':
        physical_report['generations']['new']['boot'] = 'foreign'
    elif defect == 'dispatch-scope':
        physical_report['generations']['new']['results']['timer-new-renewal-result.json']['dispatches']['nl1']['scope']['consumer'] = 'directory'
    elif defect == 'not-dispatched':
        physical_report['rpc_attempts']['timer-hold---']['dispatched'] = False
    else:
        physical_report['dispatch_readbacks']['old-renewal-nl1']['after'] = []
    assert timers.acceptance(physical_report) == 'NOT_ACCEPTED'


@pytest.mark.parametrize('defect', ['held-active', 'drained-active', 'cleanup-invocation', 'final-invocation', 'zero-old-trigger'])
def test_r2_counterexamples(physical_report, defect):
    if defect == 'held-active':
        physical_report['held_active']['states']['directory']['timer']['ActiveState'] = 'active'
    elif defect == 'drained-active':
        physical_report['drained']['directory']['timer']['ActiveState'] = 'active'
    elif defect == 'cleanup-invocation':
        physical_report['cleanup']['before']['directory']['service']['InvocationID'] = 'foreign'
    elif defect == 'final-invocation':
        physical_report['final']['states']['directory']['service']['InvocationID'] = 'foreign'
    else:
        physical_report['generations']['old']['states']['directory']['timer']['trigger_monotonic_usec'] = 0
    assert timers.acceptance(physical_report) == 'NOT_ACCEPTED'


@pytest.mark.parametrize('defect', ['lost-reference', 'not-exited', 'boot', 'old-start', 'exit-time', 'exit-pid', 'held-job', 'final-job'])
def test_r2_observer_and_terminal_counterexamples(physical_report, defect):
    if defect == 'lost-reference':
        physical_report['drained']['renewal']['observer']['identity']['connection'] = ':1.10'
    elif defect == 'not-exited':
        physical_report['observer_release']['exited'] = False
    elif defect == 'boot':
        physical_report['setup']['observer']['identity']['boot'] = 'foreign'
    elif defect == 'old-start':
        physical_report['generations']['old']['states']['renewal']['service']['start_monotonic_usec'] = 1
    elif defect == 'exit-time':
        physical_report['final']['states']['renewal']['service']['exit_monotonic_usec'] = 0
    elif defect == 'exit-pid':
        physical_report['final']['states']['renewal']['service']['ExecMainPID'] = '999'
    elif defect == 'held-job':
        physical_report['held_active']['states']['renewal']['timer']['Job'] = 'pending'
    else:
        physical_report['final']['states']['renewal']['timer']['Job'] = 'pending'
    assert timers.acceptance(physical_report) == 'NOT_ACCEPTED'


def test_cleared_invocation_requires_exact_terminal_process_and_times(physical_report):
    for state in (physical_report['drained']['renewal'], physical_report['final']['states']['renewal']):
        state['service']['InvocationID'] = ''
    assert timers.acceptance(physical_report) == 'PASS'


def test_failure_diagnostics_survives_missing_unit_and_observer(tmp_path, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(timers, 'TEST', tmp_path)
    monkeypatch.setattr(timers.native, 'PRIVATE', str(tmp_path))
    monkeypatch.setattr(timers.observer, 'request', lambda: pytest.fail('must not use observer'))
    def run(arguments, **kwargs):
        if arguments[2] == timers.TIMERS['directory']:
            raise TimeoutError()
        return SimpleNamespace(returncode=0, stdout=b'MainPID=0\nActiveState=inactive\n')
    monkeypatch.setattr(timers.sandbox, 'run', run)
    result = timers.failure_diagnostics()
    assert len(result['units']) == 4
    assert result['units'][timers.TIMERS['directory']]['outcome'] == 'UNKNOWN'
    assert result['units'][timers.SERVICES['directory']]['properties']['MainPID'] == '0'


def test_observer_loss_blocks_hold_without_effect(context, monkeypatch):
    controller, backend = context
    controller.capture()
    monkeypatch.setattr(backend, 'observe', lambda name: (_ for _ in ()).throw(ValueError('TIMER_OBSERVER_LOST')))
    with pytest.raises(ValueError, match='OBSERVER_LOST'):
        controller.hold()
    assert backend.effects == []
