"""Sandbox-only real PID1 timer holds; inspect callbacks are NOT issuance."""

import base64
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_root_sandbox as native
from scripts import owner_week_preflight as preflight
from scripts import owner_week_successor as core
from scripts import owner_week_timer_observer as observer

TIMERS = {'renewal': 'family-connect-credential-renewal.timer',
          'directory': 'family-connect-restricted-directory-sync.timer'}
SERVICES = {name: timer[:-6] + '.service' for name, timer in TIMERS.items()}
TEST = Path('/opt/fc-test')
FIELDS = ('Id', 'LoadState', 'ActiveState', 'SubState', 'UnitFileState', 'InvocationID', 'ControlGroup',
          'MainPID', 'ControlPID', 'ExecMainPID', 'ExecMainCode', 'Result', 'ExecMainStatus', 'Job', 'Type', 'Unit', 'Triggers',
          'TimersMonotonic', 'TimersCalendar', 'Persistent', 'AccuracyUSec',
          'RandomizedDelayUSec', 'LastTriggerUSecMonotonic', 'FragmentPath', 'DropInPaths',
          'NeedDaemonReload', 'BindPaths', 'BindReadOnlyPaths', 'ExecStart')
TIMER_CONFIG = ('Id', 'LoadState', 'UnitFileState', 'Unit', 'Persistent', 'AccuracyUSec',
                'RandomizedDelayUSec', 'FragmentPath', 'DropInPaths', 'definition_sha256')


def read(path):
    return json.loads(Path(path).read_bytes())


def fingerprint(state):
    return {key: state[key] for key in TIMER_CONFIG}


def idle(state):
    return (state['ActiveState'] == 'inactive' and state['SubState'] == 'dead' and
            state['MainPID'] == '0' and state['Job'] in ('', '0') and
            state['Result'] == 'success' and state['ExecMainStatus'] == '0' and
            state.get('ControlPID', '0') == '0' and not state.get('cgroup_members', []))


def terminal_identity(state, original):
    return (idle(state) and state['InvocationID'] in ('', original['InvocationID']) and
            state['ExecMainPID'] == original['MainPID'] and state['ExecMainCode'] == '1' and
            0 < state['start_monotonic_usec'] == original['start_monotonic_usec'] <= state['exit_monotonic_usec'])


class Controller:
    def __init__(self, directory, backend, operation, generation, clock=time.time):
        core.require(operation.startswith('preview-sandbox-') and '/' not in operation, 'TIMER_OPERATION')
        self.directory, self.backend = Path(directory), backend
        self.operation, self.generation, self.clock = operation, generation, clock

    @contextmanager
    def locked(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(self.directory / 'lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(descriptor)

    def path(self, action, suffix):
        return self.directory / (action + '.' + suffix + '.json')

    def unresolved(self):
        return [path.name for path in self.directory.glob('*.intent.json')
                if not path.with_name(path.name.replace('.intent.', '.ack.')).exists()]

    def initial(self):
        initial = read(self.directory / 'initial.json')
        core.require(initial['operation'] == self.operation and initial['generation'] == self.generation,
                     'TIMER_GENERATION_CHANGED')
        core.require(initial['boot'] == self.backend.boot(), 'TIMER_BOOT_CHANGED')
        core.require(initial['binding_identity'] == self.backend.identity(), 'TIMER_GENERATION_CHANGED')
        core.require(not self.unresolved(), 'TIMER_UNKNOWN_NO_REPLAY')
        core.require(0 <= self.clock() - initial['observed_at'] <= preflight.MAX_AGE,
                     'TIMER_INVENTORY_EXPIRED')
        return initial

    def effect(self, action, execute):
        acknowledgement = self.path(action, 'ack')
        if acknowledgement.exists():
            return read(acknowledgement)['result']
        core.require(not self.unresolved(), 'TIMER_UNKNOWN_NO_REPLAY')
        sandbox.save(self.path(action, 'intent'), dict(operation=self.operation, generation=self.generation,
            action=action, outcome='UNKNOWN', replay='FORBIDDEN'))
        result = execute()
        sandbox.save(acknowledgement, dict(operation=self.operation, generation=self.generation, result=result))
        return result

    def capture(self):
        with self.locked():
            core.require(not (self.directory / 'initial.json').exists(), 'TIMER_ALREADY_CAPTURED')
            states = {name: self.backend.observe(name) for name in TIMERS}
            for name, state in states.items():
                timer, service = state['timer'], state['service']
                core.require(timer['Id'] == TIMERS[name] and timer['Unit'] == SERVICES[name] and
                             timer['LoadState'] == service['LoadState'] == 'loaded' and
                             timer['NeedDaemonReload'] == service['NeedDaemonReload'] == 'no' and
                             service['Type'] == 'oneshot' and
                             timer['ActiveState'] in ('active', 'inactive') and
                             timer['UnitFileState'] in ('enabled', 'enabled-runtime', 'disabled'), 'TIMER_INITIAL_CONTRACT')
                core.require(not self.backend.hold_owner(name), 'TIMER_FOREIGN_HOLD')
                self.backend.verify_binding(name, 'old', state)
            result = dict(operation=self.operation, generation=self.generation,
                          boot=self.backend.boot(), binding_identity=self.backend.identity(),
                          observed_at=self.clock(), states=states)
            sandbox.save(self.directory / 'initial.json', result)
            return result

    def check_timer(self, name, initial):
        current = self.backend.observe(name)
        core.require(fingerprint(current['timer']) == fingerprint(initial['states'][name]['timer']) and
                     current['timer']['NeedDaemonReload'] == 'no', 'TIMER_DEFINITION_CHANGED')
        return current

    def hold(self):
        with self.locked():
            initial = self.initial()
            core.require(not self.path('switch', 'intent').exists(), 'TIMER_HOLD_AFTER_SWITCH')
            result = {}
            for name in TIMERS:
                current = self.check_timer(name, initial)
                self.backend.verify_binding(name, 'old', current)
                original = initial['states'][name]['service']
                core.require(current['service']['InvocationID'] == original['InvocationID'] and
                             current['service']['MainPID'] in ('0', original['MainPID']), 'TIMER_WRITER_CHANGED')
                if initial['states'][name]['timer']['ActiveState'] != 'active':
                    core.require(current['timer']['ActiveState'] == 'inactive' and
                                 not self.backend.hold_owner(name), 'TIMER_UNOWNED_CHANGED')
                    result[name] = dict(held=False)
                    continue
                action = 'hold-' + name
                if self.path(action, 'ack').exists():
                    self.held(name, initial)
                    result[name] = read(self.path(action, 'ack'))['result']
                    continue
                core.require(current['timer']['InvocationID'] == initial['states'][name]['timer']['InvocationID'] and
                             current['timer']['ActiveState'] == 'active' and
                             not self.backend.hold_owner(name), 'TIMER_HOLD_PRESTATE')
                def stop(name=name):
                    self.backend.claim(name, self.operation)
                    self.backend.stop(name)
                    observed = self.check_timer(name, initial)
                    core.require(observed['timer']['ActiveState'] == 'inactive' and
                                 observed['timer']['Job'] in ('', '0'), 'TIMER_STOP_UNCONFIRMED')
                    return dict(held=True, observed=observed)
                result[name] = self.effect(action, stop)
            return result

    def held(self, name, initial):
        state = self.check_timer(name, initial)
        core.require(state['timer']['ActiveState'] == 'inactive' and state['timer']['Job'] in ('', '0'),
                     'TIMER_NOT_HELD')
        if initial['states'][name]['timer']['ActiveState'] == 'active':
            core.require(self.path('hold-' + name, 'ack').exists() and
                         self.backend.hold_owner(name) == self.operation, 'TIMER_HOLD_OWNERSHIP')
            stopped = read(self.path('hold-' + name, 'ack'))['result']['observed']
            core.require(state['timer']['InvocationID'] == stopped['timer']['InvocationID'] and
                         state['timer']['LastTriggerUSecMonotonic'] == stopped['timer']['LastTriggerUSecMonotonic'],
                         'TIMER_DISPATCH_DURING_HOLD')
        else:
            core.require(not self.backend.hold_owner(name), 'TIMER_FOREIGN_HOLD')
        return state

    def drain(self):
        with self.locked():
            initial = self.initial()
            core.require(not self.path('switch', 'intent').exists(), 'TIMER_DRAIN_AFTER_SWITCH')
            states = {name: self.held(name, initial) for name in TIMERS}
            for name, state in states.items():
                self.backend.verify_binding(name, 'old', state)
                original = initial['states'][name]['service']
                core.require(idle(state['service']) and (state['service']['InvocationID'] == original['InvocationID'] or
                             terminal_identity(state['service'], original)), 'TIMER_WRITER_UNSETTLED')
            if (self.directory / 'drained.json').exists():
                core.require(read(self.directory / 'drained.json') == states, 'TIMER_DRAIN_CHANGED')
            else:
                sandbox.save(self.directory / 'drained.json', states)
            return states

    def switch(self):
        with self.locked():
            initial = self.initial()
            drained = read(self.directory / 'drained.json')
            core.require(not self.path('switch', 'intent').exists(), 'TIMER_SWITCH_NO_REPLAY')
            for name in TIMERS:
                state = self.held(name, initial)
                core.require(state == drained[name] and idle(state['service']), 'TIMER_WRITER_CHANGED')
                self.backend.verify_binding(name, 'old', state)
            return self.effect('switch', self.backend.switch)

    def restore(self):
        with self.locked():
            initial = self.initial()
            core.require(self.path('switch', 'ack').exists(), 'TIMER_SWITCH_INCOMPLETE')
            self.backend.verify_new()
            result = {}
            for name in TIMERS:
                current = self.check_timer(name, initial)
                self.backend.verify_binding(name, 'new', current)
                action = 'restore-' + name
                if self.path(action, 'ack').exists():
                    self.restored(name, current)
                    result[name] = read(self.path(action, 'ack'))['result']
                    continue
                current = self.held(name, initial)
                core.require(idle(current['service']), 'TIMER_WRITER_UNSETTLED')
                if initial['states'][name]['timer']['ActiveState'] != 'active':
                    result[name] = dict(restored=False)
                    continue
                def start(name=name):
                    self.backend.start(name)
                    state = self.check_timer(name, initial)
                    core.require(state['timer']['ActiveState'] == 'active', 'TIMER_RESTORE_UNCONFIRMED')
                    self.backend.verify_binding(name, 'new', state)
                    return dict(restored=True, observed=state)
                result[name] = self.effect(action, start)
            return result

    def restored(self, name, current):
        core.require(self.path('restore-' + name, 'ack').exists(), 'TIMER_RESTORE_CHANGED')
        receipt = read(self.path('restore-' + name, 'ack'))
        core.require(receipt['operation'] == self.operation and receipt['generation'] == self.generation and
                     current['timer']['ActiveState'] == 'active' and
                     current['timer']['InvocationID'] == receipt['result']['observed']['timer']['InvocationID'] and
                     self.backend.hold_owner(name) == self.operation, 'TIMER_RESTORE_CHANGED')

    def cleanup(self):
        with self.locked():
            initial = self.initial()
            core.require(not self.path('cleanup', 'intent').exists(), 'TIMER_CLEANUP_NO_REPLAY')
            self.backend.verify_new()
            before = {name: self.check_timer(name, initial) for name in TIMERS}
            for name in TIMERS:
                self.restored(name, before[name])
            def execute():
                for name in TIMERS:
                    self.backend.stop(name)
                release_writers('new')
                return dict(before=before)
            return self.effect('cleanup', execute)

    def reconcile(self):
        with self.locked():
            return dict(operation=self.operation, boot=self.backend.boot(), unknown=self.unresolved(),
                        states={name: self.backend.observe(name) for name in TIMERS},
                        owners={name: self.backend.hold_owner(name) for name in TIMERS}, replay=False)


class SystemdBackend:
    def __init__(self):
        core.require(sandbox.guest_boundary() == 'RU', 'TIMER_RU_SANDBOX_ONLY')
        self.manifest = read(TEST / 'timer-lifecycle.json')
        core.require(self.manifest['schedule_scope'] == 'TEST_ONLY' and
                     self.manifest['issuer'] == 'PINNED_READ_ONLY_INSPECT', 'TIMER_FIXTURE_SCOPE')

    def boot(self):
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()

    def identity(self):
        return core.digest(core.canonical(self.manifest))

    def unit(self, name):
        arguments = ['systemctl', 'show', name, '--no-pager']
        for field in FIELDS:
            arguments.extend(['-p', field])
        result = sandbox.run(arguments)
        state = dict(line.split('=', 1) for line in result.stdout.decode().splitlines() if '=' in line)
        raw = sandbox.run(['systemctl', 'cat', name]).stdout
        state['definition_sha256'] = core.digest(raw)
        return state

    def observe(self, name):
        core.require(name in TIMERS, 'TIMER_ALLOWLIST')
        reference = observer.request()
        core.require(reference['identity']['operation'] == self.manifest['operation'] and
                     reference['referenced'] == list(observer.UNITS), 'TIMER_OBSERVER_BINDING')
        timer, service = self.unit(TIMERS[name]), self.unit(SERVICES[name])
        def dbus(*arguments):
            value = json.loads(sandbox.run(['busctl', '--json=short', *arguments]).stdout)['data']
            return value[0] if isinstance(value, list) and len(value) == 1 else value
        for unit, state, interface, properties in (
                (TIMERS[name], timer, 'Timer', {'trigger_monotonic_usec': 'LastTriggerUSecMonotonic'}),
                (SERVICES[name], service, 'Service', {'start_monotonic_usec': 'ExecMainStartTimestampMonotonic',
                                                    'exit_monotonic_usec': 'ExecMainExitTimestampMonotonic'})):
            path = dbus('call', 'org.freedesktop.systemd1', '/org/freedesktop/systemd1',
                        'org.freedesktop.systemd1.Manager', 'GetUnit', 's', unit)
            for output, prop in properties.items():
                state[output] = dbus('get-property', 'org.freedesktop.systemd1', path,
                                    'org.freedesktop.systemd1.' + interface, prop)
            state['active_monotonic_usec'] = dbus('get-property', 'org.freedesktop.systemd1', path,
                                                'org.freedesktop.systemd1.Unit', 'ActiveEnterTimestampMonotonic')
        group = service['ControlGroup']
        service['cgroup_members'] = []
        if group:
            core.require(group.startswith('/') and '..' not in Path(group).parts, 'TIMER_CGROUP_PATH')
            for path in (Path('/sys/fs/cgroup') / group.lstrip('/')).rglob('cgroup.procs'):
                service['cgroup_members'].extend(path.read_text().split())
        core.require(observer.request() == reference, 'TIMER_OBSERVER_CHANGED')
        return dict(timer=timer, service=service, observer=reference)

    def hold_owner(self, name):
        path = TEST / ('timer-hold-' + name + '.json')
        return read(path)['operation'] if path.exists() else None

    def claim(self, name, operation):
        sandbox.save(TEST / ('timer-hold-' + name + '.json'), dict(operation=operation, timer=TIMERS[name]))

    def stop(self, name):
        core.require(name in TIMERS, 'TIMER_ALLOWLIST')
        sandbox.run(['systemctl', 'stop', TIMERS[name]])

    def start(self, name):
        core.require(name in TIMERS, 'TIMER_ALLOWLIST')
        sandbox.run(['systemctl', 'start', TIMERS[name]])

    def verify_binding(self, name, generation, state):
        expected = self.manifest['definitions'][generation][name]
        for path, digest in expected.items():
            core.require(core.digest(Path(path).read_bytes()) == digest, 'TIMER_SERVICE_DEFINITION_CHANGED')
        spec = read(TEST / ('root-' + generation + '.json'))
        service = state['service']
        core.require(service['NeedDaemonReload'] == 'no' and service['Type'] == 'oneshot' and
                     service['FragmentPath'] == '/run/systemd/system/' + SERVICES[name] and
                     service['DropInPaths'] == '/run/systemd/system/' + SERVICES[name] + '.d/route.conf',
                     'TIMER_EFFECTIVE_UNIT')
        core.require(core.digest(Path(spec['carrier_root'] + '/ssh').read_bytes()) == spec['wrapper_sha256'],
                     'TIMER_WRAPPER_CHANGED')
        for field, value in spec['consumers'][name]['transition']['mounts'].items():
            actual = sorted(token.split(':')[:2] for token in shlex.split(service[field]))
            expected_mounts = sorted(token.split(':')[:2] for token in shlex.split(value))
            core.require(actual == expected_mounts, 'TIMER_EFFECTIVE_BINDING')

    def verify_new(self):
        for name in TIMERS:
            self.verify_binding(name, 'new', self.observe(name))
        spec = read(TEST / 'new.json')
        return {node: sandbox.route_chain(spec, node, 'new') for node in core.NODES}

    def switch(self):
        for name in TIMERS:
            write_service(name, 'new')
        sandbox.run(['systemctl', 'daemon-reload'])
        return self.verify_new()


def service_bytes(name, generation):
    spec = read(TEST / ('root-' + generation + '.json'))
    lines = ['[Service]', 'Type=oneshot', 'Restart=no', 'RemainAfterExit=no']
    for key, value in spec['consumers'][name]['properties'].items():
        if key in ('EnvironmentFiles', 'SystemCallFilter'):
            core.require(value in (None, '', '~'), 'TIMER_UNSUPPORTED_PROPERTY')
        elif value is not None:
            lines.append(key + '=' + value)
    lines.append('ExecStart=/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_timer_sandbox.py --client ' + name + ' ' + generation)
    return ('\n'.join(lines) + '\n').encode(), base64.b64decode(spec['consumers'][name]['transition']['override_b64'])


def write_service(name, generation):
    definition, override = service_bytes(name, generation)
    sandbox.put('/run/systemd/system/' + SERVICES[name], definition, 0o644)
    sandbox.put('/run/systemd/system/' + SERVICES[name] + '.d/route.conf', override, 0o644)


def fixture_setup():
    core.require(sandbox.guest_boundary() == 'RU', 'TIMER_RU_SANDBOX_ONLY')
    operation = read(TEST / 'new.json')['operation'].removesuffix('-new')
    sandbox.save(TEST / 'timer-setup.intent.json', dict(operation=operation, outcome='UNKNOWN', replay=False))
    definitions = {}
    for generation in ('old', 'new'):
        definitions[generation] = {}
        for name in TIMERS:
            definition, override = service_bytes(name, generation)
            definitions[generation][name] = {'/run/systemd/system/' + SERVICES[name]: core.digest(definition),
                '/run/systemd/system/' + SERVICES[name] + '.d/route.conf': core.digest(override)}
    sandbox.save(TEST / 'timer-lifecycle.json', dict(operation=operation, definitions=definitions,
        schedule_scope='TEST_ONLY', issuer='PINNED_READ_ONLY_INSPECT'))
    for name in TIMERS:
        core.require(sandbox.run(['systemctl', 'show', TIMERS[name], '-p', 'LoadState', '--value'], check=False).stdout.strip() == b'not-found',
                     'TIMER_FIXTURE_COLLISION')
        write_service(name, 'old')
        sandbox.put('/run/systemd/system/' + TIMERS[name], '[Unit]\nDescription=ISOLATED TEST SCHEDULE ONLY\n'
            '[Timer]\nUnit=' + SERVICES[name] + '\nOnActiveSec=1s\nOnUnitInactiveSec=2s\nAccuracySec=100ms\nRandomizedDelaySec=0\n'
            'Persistent=false\n[Install]\nWantedBy=timers.target\n', 0o644)
    sandbox.run(['systemctl', 'daemon-reload'])
    for name in TIMERS:
        if name == 'renewal':
            sandbox.run(['systemctl', 'enable', '--runtime', TIMERS[name]])
        sandbox.run(['systemctl', 'start', TIMERS[name]])
    references = observer.start(operation)
    result = dict(operation=operation, test_schedule='OnActiveSec=1s; OnUnitInactiveSec=2s', issuance='NOT_RUN', observer=references)
    sandbox.save(TEST / 'timer-setup.ack.json', result)
    return result


def guest_action(action, request):
    core.require(sandbox.guest_boundary() == 'RU', 'TIMER_RU_SANDBOX_ONLY')
    if action == 'timer-setup':
        return fixture_setup()
    if action == 'timer-diagnostics':
        return failure_diagnostics()
    if action == 'timer-observer-release':
        return observer.release()
    backend = SystemdBackend()
    operation = backend.manifest['operation']
    controller = Controller(TEST / 'timer-journal', backend, operation, read(TEST / 'new.json')['operation'])
    if action == 'timer-results':
        return {path.name: read(path) for path in Path(native.PRIVATE).glob('timer-*.json')}
    if action == 'timer-progress':
        return dict(states={name: backend.observe(name) for name in TIMERS}, results=guest_action('timer-results', {}))
    if action == 'timer-dispatch':
        from scripts.owner_week_combined_runtime import trace_dispatch, wait_file
        generation, name, node = (request[key] for key in ('generation', 'consumer', 'node'))
        core.require(generation in ('old', 'new') and name in TIMERS and node in core.NODES, 'TIMER_DISPATCH_SCOPE')
        with controller.locked():
            binding = observation()
            state = binding['states'][name]['service']
            prefix = Path(native.PRIVATE) / ('timer-' + generation + '-' + name)
            ready = read(str(prefix) + '-ready.json')
            core.require(ready['invocation'] == state['InvocationID'] and ready['pid'] == int(state['MainPID']),
                         'TIMER_DISPATCH_IDENTITY')
            scope = dict(operation=operation, generation=generation, consumer=name, node=node, invocation=ready['invocation'])
            action_key = 'dispatch-' + generation + '-' + name + '-' + node
            core.require(not controller.path(action_key, 'intent').exists(), 'TIMER_DISPATCH_NO_REPLAY')
            def execute():
                def permit():
                    sandbox.save(str(prefix) + '-' + node + '-permit.json', scope)
                    deadline = time.monotonic() + 16
                    path = Path(str(prefix) + '-' + node + '-result.json')
                    while not path.exists() and time.monotonic() < deadline:
                        core.require(not Path(str(prefix) + '-failure.json').exists(), 'TIMER_ONESHOT_FAILED')
                        time.sleep(.05)
                    core.require(path.exists(), 'TIMER_NATIVE_RESPONSE_UNKNOWN')
                    return read(path)
                traced = trace_dispatch(generation, node, permit)
                traced['dispatch']['scope'] = scope
                core.require(observation()['processes'][name] == binding['processes'][name], 'TIMER_DISPATCH_PROCESS_CHANGED')
                sandbox.save(str(prefix) + '-' + node + '-dispatch.json', traced['dispatch'])
                return dict(scope=scope, binding=binding['processes'][name], dispatch=traced['dispatch'])
            return controller.effect(action_key, execute)
    if action == 'timer-observation':
        return observation()
    if action == 'timer-release':
        with controller.locked():
            initial = controller.initial()
            for name in TIMERS:
                controller.held(name, initial)
            return controller.effect('release-writers', lambda: release_writers('old'))
    if action == 'timer-cleanup':
        return controller.cleanup()
    methods = {'timer-capture': controller.capture, 'timer-hold': controller.hold,
               'timer-drain': controller.drain, 'timer-switch': controller.switch,
               'timer-restore': controller.restore, 'timer-reconcile': controller.reconcile}
    core.require(action in methods, 'TIMER_ACTION')
    return methods[action]()


def failure_diagnostics():
    result = dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), units={}, controller={}, clients={}, observer={})
    failure = TEST / 'first-failure-RU.json'
    if failure.exists():
        first = read(failure)
        result['first_failure'] = {key: first.get(key) for key in ('at', 'stage', 'error_type')}
        reason = first.get('reason', '')
        result['first_failure']['category'] = reason if re.fullmatch('[A-Z_]{1,96}', reason) else (
            'DBUS_UNIT_NOT_LOADED' if 'not loaded' in reason and 'busctl' in reason else 'SEE_OBSERVER_OR_UNIT_DIAGNOSTICS')
    for unit in observer.UNITS:
        try:
            value = sandbox.run(['systemctl', 'show', unit, '-p', ','.join(FIELDS)], timeout=3, check=False)
            result['units'][unit] = dict(returncode=value.returncode,
                properties=dict(line.split('=', 1) for line in value.stdout.decode().splitlines() if '=' in line))
        except Exception as error:
            result['units'][unit] = dict(category=type(error).__name__, outcome='UNKNOWN')
    for label, paths in (('controller', list((TEST / 'timer-journal').glob('*.json')) + list(TEST.glob('timer-hold-*.json'))),
                         ('observer', TEST.glob('timer-observer*.json')), ('clients', Path(native.PRIVATE).glob('timer-*.json'))):
        for path in paths:
            try:
                result[label][path.name] = read(path)
            except Exception as error:
                result[label][path.name] = dict(category=type(error).__name__, outcome='UNKNOWN')
    return result


def release_writers(generation):
    for name in TIMERS:
        sandbox.save(Path(native.PRIVATE) / ('timer-' + generation + '-' + name + '-release.json'), dict(released=True))
    return dict(released=True)


def client(name, generation):
    core.require(name in TIMERS and generation in ('old', 'new'), 'TIMER_CLIENT_SCOPE')
    native.client_identity(name)
    native.imports()
    from production_transport import SshNode
    from scheduled_evaluate import read_gateway, inspect_gateway
    from credential_renewal import Validator
    from control.friends.restricted import delegation
    from types import SimpleNamespace
    from scripts.owner_week_combined_runtime import wait_file
    spec = read(TEST / ('root-' + generation + '.json'))
    fixtures = read(Path(native.PRIVATE) / 'fixtures.json')
    config = read(Path(native.BASE) / 'controller-fleet.json')
    routes = dict(nl1=config['ssh'], nl2=config['secondary']['ssh'])
    invocation = os.environ.get('INVOCATION_ID', '')
    core.require(len(invocation) == 32, 'TIMER_INVOCATION')
    prefix = Path(native.PRIVATE) / ('timer-' + generation + '-' + name)
    sandbox.save(str(prefix) + '-intent.json', dict(invocation=invocation, outcome='UNKNOWN', replay=False))
    identity = dict(pid=os.getpid(), starttime=sandbox.process_start(os.getpid()), uid=os.getuid(), gid=os.getgid(),
                    groups=os.getgroups(), invocation=invocation)
    audit = read(TEST / (generation + '.json'))['paths']['audit']
    try:
        audit_count = len(list((Path(audit) / 'sessions').glob('*-attached.json')))
    except PermissionError:
        audit_count = 0
    sandbox.save(str(prefix) + '-ready.json', dict(**identity, audit_session_count=audit_count))
    sockets = {node: dict(inode=os.stat('/run/fc-mesh-owner-control-20261202/' + node + '.sock').st_ino,
                         device=os.stat('/run/fc-mesh-owner-control-20261202/' + node + '.sock').st_dev) for node in core.NODES}
    filename, expected = native.CLIENTS[name]
    core.require(core.digest(Path(native.RUNTIME + '/' + filename).read_bytes()) == expected, 'TIMER_CLIENT_PIN')
    results, dispatches = {}, {}
    for node in core.NODES:
        scope = dict(operation=spec['operation'].removesuffix('-' + generation), generation=generation,
                     consumer=name, node=node, invocation=invocation)
        core.require(wait_file(Path(str(prefix) + '-' + node + '-permit.json')) == scope, 'TIMER_PERMIT_BINDING')
        def execute(node=node):
            if name == 'renewal':
                return SshNode('NL', native.SOURCE_SHA, forced=routes[node]).call('inspect', spec['operation'])
            value = read_gateway(native.KEY, routes[node]['known_hosts'], routes[node]['target'])
            fixture = fixtures[node]
            participant = SimpleNamespace(validator=Validator(base64.b64decode(fixture['anchor']), delegation))
            inspect_gateway(participant, value, fixture['authority'], fixture['authority']['authority'], fixture['gateway'], int(time.time()))
            return value
        sandbox.save(str(prefix) + '-' + node + '-intent.json', dict(scope=scope, outcome='UNKNOWN', replay=False))
        results[node] = execute()
        sandbox.save(str(prefix) + '-' + node + '-result.json', dict(scope=scope, result=results[node]))
        dispatches[node] = wait_file(Path(str(prefix) + '-' + node + '-dispatch.json'))
    sandbox.save(str(prefix) + '-result.json', dict(**identity, operation=spec['operation'],
        wrapper_sha256=core.digest(Path('/usr/bin/ssh').read_bytes()), sockets=sockets, results=results, dispatches=dispatches,
        mount_namespace=os.readlink('/proc/self/ns/mnt'), client_sha256=expected))
    deadline = time.monotonic() + 25
    release = Path(native.PRIVATE) / ('timer-' + generation + '-' + name + '-release.json')
    while not release.exists() and time.monotonic() < deadline:
        time.sleep(.1)
    core.require(release.exists(), 'TIMER_WRITER_RELEASE_TIMEOUT')


def acceptance(report):
    try:
        from scripts.owner_week_http_lifecycle_sandbox import verify_dispatch
        core.require(report['status'] == 'PASS' and not report['final']['unknown'], 'TIMER_FINAL')
        actions = {'timer-' + action + '---' for action in ('setup', 'capture', 'hold', 'release', 'switch', 'restore', 'cleanup', 'observer-release')}
        actions.update('timer-dispatch-' + generation + '-' + name + '-' + node
                       for generation in ('old', 'new') for name in TIMERS for node in core.NODES)
        core.require(set(report['rpc_attempts']) == actions and all(entry['acknowledged'] is True and
                     entry['dispatched'] is True and entry['outcome'] == 'ACKNOWLEDGED'
                     for entry in report['rpc_attempts'].values()),
                     'TIMER_RPC_UNKNOWN')
        core.require(set(report['generations']) == {'old', 'new'} and report['held_quiet'] is True and
                     report['recovery_no_effect'] is True, 'TIMER_EVIDENCE')
        reference = report['setup']['observer']
        released = report['observer_release']
        core.require(reference['status'] == released['status'] == 'PASS' and
                     reference['referenced'] == released['released'] == list(observer.UNITS) and
                     released['referenced'] == [] and released['exited'] is True and
                     reference['identity'] == released['identity'] and
                     reference['identity']['operation'] == report['initial']['operation'] and
                     reference['identity']['boot'] == report['initial']['boot'], 'TIMER_OBSERVER_CONTINUITY')
        for name in TIMERS:
            held = report['holds'][name]
            old = report['generations']['old']['states'][name]
            new = report['generations']['new']['states'][name]
            restored = report['restore'][name]['observed']['timer']
            for state in (report['initial']['states'][name], report['held_active']['states'][name],
                          report['drained'][name], report['cleanup']['before'][name], report['final']['states'][name], old, new):
                core.require(state['observer'] == reference, 'TIMER_OBSERVER_CONTINUITY')
            for state in (held['observed'], report['held_active']['states'][name], report['drained'][name]):
                core.require(state['timer']['ActiveState'] == 'inactive' and state['timer']['Job'] in ('', '0') and
                             state['timer']['InvocationID'] == old['timer']['InvocationID'] and
                             state['timer']['trigger_monotonic_usec'] == old['timer']['trigger_monotonic_usec'],
                             'TIMER_HOLD_STATE_CHANGED')
            core.require(report['cleanup']['before'][name]['service']['InvocationID'] == new['service']['InvocationID'] and
                         report['cleanup']['before'][name]['service']['MainPID'] == new['service']['MainPID'] and
                         terminal_identity(report['final']['states'][name]['service'], new['service']), 'TIMER_NEW_TERMINAL_IDENTITY')
            chain_fields = ('port', 'listener_inode', 'session', 'owner', 'forward', 'gateway', 'owner_client')
            core.require(all(all(report['switch'][node][field] ==
                         report['generations']['new']['bindings'][name]['chains'][node][field]
                         for field in chain_fields) for node in core.NODES) and
                         report['restored_again'] == report['restore'] and
                         restored['InvocationID'] == new['timer']['InvocationID'] ==
                         report['cleanup']['before'][name]['timer']['InvocationID'], 'TIMER_SWITCH_RESTORE_PROOF')
            core.require(old['timer']['InvocationID'] != new['timer']['InvocationID'] and
                         old['timer']['trigger_monotonic_usec'] < new['timer']['active_monotonic_usec'] <=
                         new['timer']['trigger_monotonic_usec'] <= new['service']['start_monotonic_usec'] <=
                         report['generations']['new']['monotonic_usec'], 'TIMER_AUTOMATIC_TRIGGER_PROOF')
            for entry in (report['initial']['states'][name], held['observed'], report['held_active']['states'][name]):
                core.require(entry['service']['MainPID'] == old['service']['MainPID'] and
                             entry['service']['InvocationID'] == old['service']['InvocationID'], 'TIMER_OLD_WRITER_IDENTITY')
            core.require(terminal_identity(report['drained'][name]['service'], old['service']),
                         'TIMER_DRAIN_INVOCATION')
            core.require(held['held'] is True and held['observed']['timer']['ActiveState'] == 'inactive' and
                         report['held_active']['owners'][name] == report['initial']['operation'] and
                         int(report['held_active']['states'][name]['service']['MainPID']) > 0 and
                         idle(report['drained'][name]['service']) and
                         report['restore'][name]['restored'] is True and
                         report['restore'][name]['observed']['timer']['ActiveState'] == 'active' and
                         report['final']['owners'][name] == report['initial']['operation'], 'TIMER_HOLD_EVIDENCE')
        for generation in ('old', 'new'):
            observed = report['generations'][generation]
            core.require(observed['boot'] == report['initial']['boot'] == report['final']['boot'], 'TIMER_BOOT_PROOF')
            for name in TIMERS:
                state = observed['states'][name]
                core.require(0 < state['timer']['active_monotonic_usec'] <= state['timer']['trigger_monotonic_usec'] <=
                             state['service']['start_monotonic_usec'] <= observed['monotonic_usec'], 'TIMER_TRIGGER_TIME')
                result = observed['results']['timer-' + generation + '-' + name + '-result.json']
                expected = observed['bindings'][name]
                process = observed['processes'][name]
                core.require(state['timer']['ActiveState'] == 'active' and
                             state['timer']['LastTriggerUSecMonotonic'] not in ('', '0', '0s', 'n/a') and
                             state['service']['InvocationID'] == result['invocation'] and
                             state['service']['MainPID'] == str(result['pid']) and
                             result['wrapper_sha256'] == expected['wrapper_sha256'] and
                             result['sockets'] == expected['sockets'] and
                             process['wrapper_sha256'] == result['wrapper_sha256'] and
                             process['sockets'] == result['sockets'] and process['pid'] == result['pid'] and
                             process['mount_namespace'] == result['mount_namespace'] and
                             result['operation'] == expected['operation'] and
                             result['mount_namespace'] != observed['parent_mount_namespace'], 'TIMER_NATIVE_BINDING')
                core.require(process['invocation'] == result['invocation'] and
                             process['cgroup'] == state['service']['ControlGroup'] and
                             all(process[field] == result[field] for field in ('starttime', 'uid', 'gid', 'groups')),
                             'TIMER_PROCESS_IDENTITY')
                for node in core.NODES:
                    readback = report['dispatch_readbacks'][generation + '-' + name + '-' + node]
                    core.require(len(readback['after']) == len(readback['before']) + 1 and
                                 readback['after'][:-1] == readback['before'] and
                                 readback['before_material'] == readback['after_material'] == report['readbacks'][node],
                                 'TIMER_RECEIVER_READBACK')
                    expected_value = report['readbacks'][node]['inspect' if name == 'renewal' else 'snapshot']
                    core.require(result['results'][node] == expected_value, 'TIMER_NATIVE_READBACK')
                    action = 'CREDENTIAL_RENEWAL_RPC' if name == 'renewal' else 'READ_ONLY_SECURITY_SNAPSHOT'
                    matched = [entry for entry in observed['records'][node] if
                               entry['request']['operation'] == action and entry['returncode'] == 0 and
                               entry['receiver_sha256'] == native.RECEIVER_SHA]
                    core.require(len(matched) == 1, 'TIMER_RECEIVER_DUPLICATE_OR_MISSING')
                    core.require(matched[0] == readback['after'][-1], 'TIMER_RECEIVER_CAUSALITY')
                    verify_dispatch(matched[0], result['dispatches'][node], expected, result['operation'], node, generation)
                    core.require(result['dispatches'][node]['scope'] == dict(operation=report['initial']['operation'],
                        generation=generation, consumer=name, node=node, invocation=result['invocation']), 'TIMER_DISPATCH_SCOPE')
                    if name == 'renewal':
                        core.require(matched[0]['response'] == dict(schema=1, role='NL', operation_id=result['operation'],
                            action='inspect', source_sha256=native.SOURCE_SHA, result='PASS', payload=expected_value),
                            'TIMER_NATIVE_RPC_ENVELOPE')
            for name in TIMERS:
                core.require(observed['states'][name]['timer']['UnitFileState'] ==
                             report['initial']['states'][name]['timer']['UnitFileState'], 'TIMER_ENABLED_CHANGED')
        for node in core.NODES:
            expected_records = report['generations']['old']['records'][node] + report['generations']['new']['records'][node]
            core.require(len(expected_records) == 4 and report['records'][node] == expected_records ==
                         report['records_after_drain'][node] and report['records_after_hold'][node] ==
                         report['generations']['old']['records'][node], 'TIMER_EXTRA_DISPATCH')
        for name in TIMERS:
            core.require(report['generations']['old']['states'][name]['service']['InvocationID'] !=
                         report['generations']['new']['states'][name]['service']['InvocationID'], 'TIMER_INVOCATION_REUSED')
        core.require(report['old_readbacks'] == report['readbacks'] and
                     all(idle(state['service']) and state['timer']['ActiveState'] == 'inactive' and state['timer']['Job'] in ('', '0')
                         for state in report['final']['states'].values()), 'TIMER_FINAL_STATE')
        return 'PASS'
    except (ValueError, KeyError, TypeError):
        return 'NOT_ACCEPTED'


def observation():
    backend = SystemdBackend()
    result = dict(states={name: backend.observe(name) for name in TIMERS},
                  results=guest_action('timer-results', {}), bindings={}, processes={},
                  parent_mount_namespace=os.readlink('/proc/self/ns/mnt'), boot=backend.boot(),
                  monotonic_usec=time.monotonic_ns() // 1000)
    for name in TIMERS:
        state = result['states'][name]['service']
        pid = int(state['MainPID'])
        core.require(pid > 0, 'TIMER_PROCESS_MISSING')
        starttime = sandbox.process_start(pid)
        descriptor = os.pidfd_open(pid)
        try:
            process = Path('/proc') / str(pid)
            process_root = process / 'root'
            status = dict(line.split(':', 1) for line in (process / 'status').read_text().splitlines() if ':' in line)
            result['processes'][name] = dict(pid=pid, starttime=starttime,
                uid=int(status['Uid'].split()[0]), gid=int(status['Gid'].split()[0]),
                groups=[int(value) for value in status['Groups'].split()], cgroup=state['ControlGroup'], invocation=state['InvocationID'],
                wrapper_sha256=core.digest((process_root / 'usr/bin/ssh').read_bytes()),
                mount_namespace=os.readlink(process / 'ns/mnt'),
                sockets={node: dict(inode=(process_root / ('run/fc-mesh-owner-control-20261202/' + node + '.sock')).stat().st_ino,
                                    device=(process_root / ('run/fc-mesh-owner-control-20261202/' + node + '.sock')).stat().st_dev)
                         for node in core.NODES})
            core.require(str(pid) in Path('/sys/fs/cgroup' + state['ControlGroup'] + '/cgroup.procs').read_text().split() and
                         sandbox.process_start(pid) == starttime and backend.unit(SERVICES[name])['InvocationID'] == state['InvocationID'],
                         'TIMER_PROCESS_CHANGED')
        finally:
            os.close(descriptor)
    for generation in ('old', 'new'):
        spec = read(TEST / ('root-' + generation + '.json'))
        transport = read(TEST / (generation + '.json'))
        result['bindings'][generation] = {name: dict(operation=spec['operation'], wrapper_sha256=spec['wrapper_sha256'],
            chains={node: sandbox.route_chain(transport, node, generation) for node in core.NODES},
            sockets={node: dict(inode=Path(path).stat().st_ino, device=Path(path).stat().st_dev)
                     for node, path in transport['paths']['sockets'].items()}) for name in TIMERS}
    return result


def rehearse(controller, guests, directory):
    from scripts.owner_week_combined_runtime import Rpc
    rpc = Rpc(directory)
    report = dict(status='UNKNOWN', generations={}, dispatch_readbacks={}, actual_scheduled_issuance='NOT_RUN', rpc_attempts=rpc.attempts)
    sandbox.save(directory / 'timer-rehearsal.intent.json', dict(outcome='UNKNOWN', replay=False))
    try:
        report['setup'] = rpc.call(controller, 'timer-setup')
        def wait_results(generation, suffix='result'):
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                progress = controller.request('timer-progress')
                records = progress['results']
                for name in TIMERS:
                    state = progress['states'][name]['service']
                    failure = records.get('timer-' + generation + '-' + name + '-failure.json')
                    if failure or state['Result'] not in ('success', '') or state['ExecMainStatus'] not in ('0', ''):
                        report['first_failure'] = dict(stage='WAIT_' + suffix.upper(), generation=generation, consumer=name,
                            category=(failure or {}).get('category', 'TIMER_ONESHOT_FAILED'),
                            invocation=state['InvocationID'], MainPID=state['MainPID'], Result=state['Result'],
                            ExecMainStatus=state['ExecMainStatus'], intent=records.get('timer-' + generation + '-' + name + '-intent.json'))
                        raise ValueError('TIMER_ONESHOT_FAILED')
                if all('timer-' + generation + '-' + name + '-' + suffix + '.json' in records for name in TIMERS):
                    value = controller.request('timer-observation')
                    value['bindings'] = value['bindings'][generation]
                    return value
                time.sleep(.1)
            raise ValueError('TIMER_AUTOMATIC_START_TIMEOUT')
        def dispatch_generation(generation):
            wait_results(generation, 'ready')
            for name in TIMERS:
                for node in core.NODES:
                    before_records = guests[node.upper()].request('root-records')
                    before_material = guests[node.upper()].request('root-readback')
                    rpc.call(controller, 'timer-dispatch', generation=generation, consumer=name, node=node)
                    after_records = guests[node.upper()].request('root-records')
                    report['dispatch_readbacks'][generation + '-' + name + '-' + node] = dict(before=before_records,
                        after=after_records, before_material=before_material, after_material=guests[node.upper()].request('root-readback'))
                    core.require(after_records[:-1] == before_records and len(after_records) == len(before_records) + 1,
                                 'TIMER_RECEIVER_DISPATCH_COUNT')
            return wait_results(generation)
        def wait_idle():
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                observed = controller.request('timer-reconcile')
                if all(idle(state['service']) for state in observed['states'].values()):
                    return observed
                time.sleep(.1)
            raise ValueError('TIMER_WRITER_COMPLETION_TIMEOUT')
        report['generations']['old'] = dispatch_generation('old')
        report['generations']['old']['records'] = {node: guests[node.upper()].request('root-records') for node in core.NODES}
        report['initial'] = rpc.call(controller, 'timer-capture')
        report['holds'] = rpc.call(controller, 'timer-hold')
        report['held_active'] = controller.request('timer-reconcile')
        core.require(all(int(value['service']['MainPID']) > 0 for value in report['held_active']['states'].values()),
                     'TIMER_ACTIVE_WRITER_NOT_OBSERVED')
        rpc.call(controller, 'timer-release')
        wait_idle()
        report['drained'] = controller.request('timer-drain')
        before = controller.request('timer-results')
        time.sleep(3)
        after = controller.request('timer-results')
        report['held_quiet'] = before == after and controller.request('timer-drain') == report['drained']
        core.require(report['held_quiet'], 'TIMER_HELD_DISPATCH')
        report['records_after_hold'] = {node: guests[node.upper()].request('root-records') for node in core.NODES}
        report['old_readbacks'] = {node: guests[node.upper()].request('root-readback') for node in core.NODES}
        report['switch'] = rpc.call(controller, 'timer-switch')
        report['restore'] = rpc.call(controller, 'timer-restore')
        report['generations']['new'] = dispatch_generation('new')
        report['restored_again'] = controller.request('timer-restore')
        report['recovery_no_effect'] = report['restored_again'] == report['restore']
        report['records'] = {node: guests[node.upper()].request('root-records') for node in core.NODES}
        for node in core.NODES:
            old_records = report['generations']['old']['records'][node]
            core.require(report['records'][node][:len(old_records)] == old_records, 'TIMER_OLD_RECORDS_CHANGED')
        report['generations']['new']['records'] = {node: report['records'][node][len(report['generations']['old']['records'][node]):]
                                                for node in core.NODES}
        report['readbacks'] = {node: guests[node.upper()].request('root-readback') for node in core.NODES}
        report['cleanup'] = rpc.call(controller, 'timer-cleanup')
        report['final'] = wait_idle()
        report['records_after_drain'] = {node: guests[node.upper()].request('root-records') for node in core.NODES}
        report['observer_release'] = rpc.call(controller, 'timer-observer-release')
        report['status'] = 'PASS'
        core.require(acceptance(report) == 'PASS', 'TIMER_INDEPENDENT_ACCEPTANCE')
        return report
    except Exception as error:
        report['status'] = 'FAIL'
        report.setdefault('first_failure', dict(category=str(error) if re.fullmatch('[A-Z_]{1,96}', str(error)) else 'TIMER_STAGE_FAILED'))
        try:
            report['failure_readback'] = controller.request('timer-diagnostics')
        except Exception:
            report['failure_readback'] = 'UNKNOWN'
        raise
    finally:
        sandbox.save(directory / 'timer-lifecycle.json', report)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--client':
        try:
            client(sys.argv[2], sys.argv[3])
        except Exception as error:
            category = str(error) if re.fullmatch('[A-Z_]{1,96}', str(error)) else 'NATIVE_CLIENT_ERROR'
            sandbox.save(Path(native.PRIVATE) / ('timer-' + sys.argv[3] + '-' + sys.argv[2] + '-failure.json'),
                         dict(category=category, stage='NATIVE_CLIENT', invocation=os.environ.get('INVOCATION_ID', ''),
                              pid=os.getpid(), outcome='UNKNOWN', replay=False))
            raise SystemExit(1) from None
    else:
        raise SystemExit('SANDBOX_TIMER_CLIENT_ONLY')
