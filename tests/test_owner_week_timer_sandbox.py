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
    calls = []
    def run(arguments):
        from types import SimpleNamespace
        calls.append(arguments)
        return SimpleNamespace(stdout=b'Id=unit\n' if 'show' in arguments else b'[Unit]\n')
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
