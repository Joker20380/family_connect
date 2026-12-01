from contextlib import contextmanager
from copy import deepcopy
import hashlib
import multiprocessing
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
import uuid
from types import SimpleNamespace

import pytest

from control import application_timers as timers
from control.application_installed import Driver
from control.docker_cold import publish
from scripts.control_ha_initial import read, save
from scripts.control_ha_initial_observer import ProjectionObservation
from tests.test_initial_support_observer import route, holder, release_on_contention
from tests.test_initial_support_application import application
from tests.test_initial_support_projections import existing
from tests.test_paid_beta import registry
from tests.test_initial_support_system import target, observation
from tests.test_initial_support_application_system import installed_source, command


def vectors(name='fc-pair', start=100, trigger=99, invocation='a'*32):
    common = dict(LoadState='loaded', UnitFileState='enabled', FragmentPath='/unused',
                  DropInPaths='', NeedDaemonReload='no', Result='success')
    service = dict(common, Id=name+'.service', ActiveState='inactive', SubState='dead', Type='oneshot',
        InvocationID=invocation, ExecMainStartTimestampMonotonic=str(start),
        ExecMainExitTimestampMonotonic=str(start+10), InactiveExitTimestampMonotonic=str(start),
        ExecMainCode='1', ExecMainStatus='0', MainPID='0', ControlPID='0', TriggeredBy=name+'.timer')
    timer = dict(common, Id=name+'.timer', ActiveState='active', SubState='waiting',
                 Unit=name+'.service', LastTriggerUSecMonotonic=str(trigger))
    return {name+'.service': service, name+'.timer': timer}


@pytest.fixture
def pairs(tmp_path, monkeypatch):
    value = vectors()
    source = tmp_path/'vectors.json'
    save(source, value)
    original = timers.TimerObservation.vector
    monkeypatch.setattr(timers, 'boot', lambda: 'boot-a')
    monkeypatch.setattr(timers, 'state', lambda unit, **kwargs: read(source)[unit])
    original_lstat = Path.lstat
    pins = {}
    for unit in value:
        path = tmp_path/unit
        path.write_text('pinned unit')
        path.chmod(0o644)
        value[unit]['FragmentPath'] = str(path)
        pins[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    save(source, value, replace=True)
    def info(path, **kwargs):
        result = original_lstat(path, **kwargs)
        if str(path) in pins:
            return SimpleNamespace(st_mode=result.st_mode, st_uid=0)
        return result
    monkeypatch.setattr(Path, 'lstat', info)
    return SimpleNamespace(path=source, values=value, pins=pins,
        observer=lambda seconds=2: timers.TimerObservation(time.monotonic()+seconds, pins, expected_boot='boot-a'))


def running(value, name='fc-pair'):
    value[name+'.service'].update(ActiveState='activating', SubState='start', MainPID='123',
                                 ExecMainExitTimestampMonotonic='0')
    value[name+'.timer']['SubState'] = 'running'
    return value


@contextmanager
def worker(pairs, final=None):
    context = multiprocessing.get_context('fork')
    parent, child = context.Pipe()
    def run():
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        save(pairs.path, running(deepcopy(pairs.values)), replace=True)
        child.send('running')
        assert child.recv() == 'release'
        save(pairs.path, final or pairs.values, replace=True)
        child.send('completed')
    process = context.Process(target=run)
    process.start()
    child.close()
    assert parent.poll(3) and parent.recv() == 'running'
    try:
        yield parent, process
    finally:
        if process.is_alive():
            process.terminate()
        process.join(3)
        assert not process.is_alive()
        parent.close()
        process.close()


def test_real_process_completion_no_premature_success(pairs, monkeypatch):
    with worker(pairs) as (channel, process):
        observer = pairs.observer()
        assert observer.pair('fc-pair', '0', 'test.running') is None
        assert read(pairs.path)['fc-pair.service']['Result'] == 'success'
        original = observer.pair
        def sample(*args):
            value = original(*args)
            if not process.exitcode and value is None:
                channel.send('release')
                assert channel.poll(2) and channel.recv() == 'completed'
                process.join(2)
            return value
        monkeypatch.setattr(observer, 'pair', sample)
        result = observer.observe(['fc-pair'], {'fc-pair':'0'}, stage='test.completed')
        assert result['fc-pair']['service']['InvocationID'] == 'a'*32


def test_invocation_changes_between_reads_cannot_mix_result(pairs, monkeypatch):
    observer = pairs.observer()
    original = timers.state
    calls = []
    def interleave(unit, **kwargs):
        value = original(unit, **kwargs)
        calls.append(unit)
        if len(calls) == 2:
            changed = running(deepcopy(pairs.values))
            changed['fc-pair.service']['InvocationID'] = 'b'*32
            changed['fc-pair.service']['ExecMainStartTimestampMonotonic'] = '200'
            save(pairs.path, changed, replace=True)
        return value
    monkeypatch.setattr(timers, 'state', interleave)
    assert observer.pair('fc-pair', '0', 'test.interleave') is None


@pytest.mark.parametrize('fault,reason', [
    ('exit','EXIT_FAILURE'), ('signal','EXIT_FAILURE'), ('timeout','TERMINAL_FAILURE'),
    ('failed','TERMINAL_FAILURE'), ('disabled','TIMER_DISABLED'), ('masked','UNIT_MASKED'),
    ('missing','IDENTITY_LOAD'), ('binding','SERVICE_BINDING'), ('source','SOURCE_CHANGED'),
    ('reload','CONFIGURATION'), ('no-field','UNIT_FIELDS'), ('boot','BOOT_CHANGED')])
def test_specific_refusals_not_retried(pairs, monkeypatch, fault, reason):
    value = deepcopy(pairs.values)
    service, timer = value['fc-pair.service'], value['fc-pair.timer']
    if fault == 'exit': service['ExecMainStatus'] = '1'
    if fault == 'signal': service['ExecMainCode'] = '2'
    if fault == 'timeout': service['Result'] = 'timeout'
    if fault == 'failed': service['ActiveState'] = 'failed'
    if fault == 'disabled': timer['UnitFileState'] = 'disabled'
    if fault == 'masked': timer['UnitFileState'] = 'masked'
    if fault == 'missing': timer['LoadState'] = 'not-found'
    if fault == 'binding': timer['Unit'] = 'foreign.service'
    if fault == 'reload': timer['NeedDaemonReload'] = 'yes'
    if fault == 'source': Path(timer['FragmentPath']).write_text('substituted')
    if fault == 'no-field': del service['InvocationID']
    observer = pairs.observer()
    if fault == 'boot': monkeypatch.setattr(timers, 'boot', lambda: 'boot-b')
    save(pairs.path, value, replace=True)
    with pytest.raises((ValueError, KeyError), match=reason if fault != 'no-field' else 'InvocationID'):
        observer.observe(['fc-pair'], {'fc-pair':'0'}, stage='test.refusal')


@pytest.mark.parametrize('kind', ['running','old-success','incoherent'])
def test_original_deadline_exhaustion_no_late_pass(pairs, monkeypatch, kind):
    observer = pairs.observer(.12)
    if kind == 'running': save(pairs.path, running(deepcopy(pairs.values)), replace=True)
    if kind == 'incoherent':
        original = timers.state
        calls = []
        def change(unit, **kwargs):
            value = original(unit, **kwargs)
            if unit.endswith('.service'):
                calls.append(unit)
                value['InvocationID'] = format(len(calls), '032x')
            return value
        monkeypatch.setattr(timers, 'state', change)
    began = time.monotonic()
    with pytest.raises(ValueError, match='APPLICATION_TIMER_OBSERVATION_DEADLINE'):
        observer.observe(['fc-pair'], {'fc-pair': '100' if kind == 'old-success' else '0'}, stage='test.exhaust')
    assert time.monotonic()-began < .6


def install_pair_route(route, pairs, monkeypatch):
    route.driver.contract = read(route.contract)
    route.driver.operation = route.operation
    route.driver.deadline = time.monotonic()+3
    route.driver.contract['collector_units'] = ['fc-pair']
    save(route.contract, route.driver.contract, replace=True)
    route.driver.timer_observer = lambda deadline: timers.TimerObservation(deadline, pairs.pins, expected_boot='boot-a')
    route.driver.observe_collectors = Driver.observe_collectors.__get__(route.driver)
    save(route.operation/'installed-automatic-cycles.json', dict(boot='boot-a',previous={'fc-pair':'0'},
        invocations={'fc-pair':pairs.values['fc-pair.service']},timers={'fc-pair':pairs.values['fc-pair.timer']}), replace=True)
    from control import application_installed
    monkeypatch.setattr(application_installed, 'boot', lambda: 'boot-a')
    monkeypatch.setattr(route.driver, 'phase', lambda action, role: {'ready': True})


@pytest.mark.parametrize('call', ['normal', 'independent'])
def test_exact_routes_timer_then_projection_one_deadline_and_stable_repeat(route, pairs, monkeypatch, call):
    install_pair_route(route, pairs, monkeypatch)
    complete = Path(route.plan['root'])/'complete.json'
    before = complete.read_bytes()
    automatic = (route.operation/'installed-automatic-cycles.json').read_bytes()
    with worker(pairs) as (channel, process), holder(route.source.base) as (lock_channel, holder_process):
        release_on_contention(monkeypatch, lock_channel)
        original = timers.TimerObservation.pair
        released = []
        def sample(self, *args):
            result = original(self, *args)
            if not released and result is None:
                released.append(True)
                channel.send('release')
                assert channel.poll(1) and channel.recv() == 'completed'
            return result
        monkeypatch.setattr(timers.TimerObservation, 'pair', sample)
        deadlines = []
        original_lock = ProjectionObservation.locked
        @contextmanager
        def locked(self, *args, **kwargs):
            deadlines.append(self.deadline)
            with original_lock(self, *args, **kwargs) as result:
                yield result
        monkeypatch.setattr(ProjectionObservation, 'locked', locked)
        if call == 'normal':
            result = Driver.normal(route.driver, 'observe', {'phase':'normal','boot':'boot-a','capture_lease':None})
        else:
            result = route.reader.observe(route.contract, route.manifest, route.operation)
        assert released and len(set(deadlines)) == 1
        observations = list(route.operation.glob('timer-observation-*.json'))
        assert read(observations[-1])['deadline'] == deadlines[0]
    assert before == complete.read_bytes() and automatic == (route.operation/'installed-automatic-cycles.json').read_bytes()
    if call == 'normal':
        again = Driver.normal(route.driver, 'observe', {'phase':'normal','boot':'boot-a','capture_lease':None})
        assert again == result
    assert (route.source.root/'feed-floor.json').exists() if call == 'independent' else True


def test_systemctl_io_uses_remaining_time_and_missing_fields_refuse(monkeypatch):
    seen = []
    def command(*args, **kwargs):
        seen.append(kwargs['timeout'])
        return SimpleNamespace(returncode=0, stdout=b'Id=fc-pair.timer\n')
    monkeypatch.setattr(timers.subprocess, 'run', command)
    with pytest.raises(ValueError, match='APPLICATION_UNIT_FIELDS'):
        timers.state('fc-pair.timer', deadline=time.monotonic()+.2)
    assert 0 < seen[0] <= .2


def test_exhausted_diagnostic_reaches_callback_without_private_fields(pairs):
    from control.application_boot import safe_diagnostic
    import json
    value = dict(schema='fc-timer-observation-v1',events=[dict(stage='normal.timers',unit='fc-pair.service',
        started=1,ended=2,remaining=0,vector=dict(pairs.values['fc-pair.service'],
                                               FragmentPath='/private/input',secret='not-exported'))])
    raw = b'APPLICATION_TIMER_DIAGNOSTIC '+json.dumps(value).encode()
    result = safe_diagnostic(ValueError('APPLICATION_TIMER_OBSERVATION_DEADLINE'),raw,1)
    assert result['timer_observation']['events'][0]['vector']['InvocationID'] == 'a'*32
    assert '/private/input' not in json.dumps(result) and 'not-exported' not in json.dumps(result)


@pytest.mark.parametrize('change', ['replace','delete'])
def test_original_automatic_proof_cannot_be_repinned_during_observation(pairs, tmp_path, change):
    proof = tmp_path/'installed-automatic-cycles.json'
    proof.write_text('original')
    with pytest.raises(ValueError,match='APPLICATION_AUTOMATIC_PROOF_CHANGED'):
        with pairs.observer().recorded(tmp_path):
            if change == 'delete':
                proof.unlink()
            else:
                proof.write_text('substituted')


@pytest.mark.parametrize('text,expected', [('3d 15min 13.460035s','260113460035'),
    ('10ms 2us','10002'), ('0','0'), ('1.000001s','1000001')])
def test_actual_systemctl_monotonic_format(text, expected):
    assert timers.monotonic_usec(text) == expected


def test_overlapping_pairs_latch_separate_success_not_simultaneous_idle(pairs, monkeypatch):
    observer = pairs.observer()
    calls = []
    def pair(name, previous, stage):
        calls.append(name)
        return {'service': {'InvocationID':name}, 'timer':{}} if (
            (len(calls) == 1 and name == 'first') or (len(calls) == 4 and name == 'second')) else None
    monkeypatch.setattr(observer,'pair',pair)
    result = observer.observe(['first','second'],dict(first='0',second='0'),stage='test.overlap')
    assert set(result) == {'first','second'} and len(calls) == 4


def test_terminal_failure_after_success_cannot_be_replaced(pairs, monkeypatch):
    observer = pairs.observer()
    calls = []
    def pair(name, previous, stage):
        calls.append(name)
        if len(calls) == 3:
            raise ValueError('APPLICATION_COLLECTOR_TERMINAL_FAILURE')
        return {} if len(calls) == 1 else None
    monkeypatch.setattr(observer,'pair',pair)
    with pytest.raises(ValueError, match='TERMINAL_FAILURE'):
        observer.observe(['first','second'],dict(first='0',second='0'),stage='test.failure')
    assert len(calls) == 3


@pytest.mark.parametrize('call', ['normal','independent'])
def test_route_exhaustion_cannot_restart_timer_budget(route, pairs, monkeypatch, call):
    install_pair_route(route,pairs,monkeypatch)
    save(pairs.path,running(deepcopy(pairs.values)),replace=True)
    if call == 'normal':
        route.driver.deadline = time.monotonic()+.2
    else:
        monkeypatch.setattr(route.reader,'APPLICATION_SECONDS',.2)
    before = (route.operation/'installed-automatic-cycles.json').read_bytes()
    began = time.monotonic()
    with pytest.raises(ValueError,match='DEADLINE'):
        if call == 'normal':
            Driver.normal(route.driver,'observe',dict(phase='normal',boot='boot-a',capture_lease=None))
        else:
            route.reader.observe(route.contract,route.manifest,route.operation)
    assert time.monotonic()-began < 1
    assert before == (route.operation/'installed-automatic-cycles.json').read_bytes()


@pytest.fixture
def kernel_pairs():
    if os.geteuid() != 0 or os.environ.get('FC_INITIAL_SYSTEM_FIXTURE') != '1':
        pytest.skip('explicit isolated systemd qualification required')
    root = Path('/run')/('fc-timer-kernel-'+uuid.uuid4().hex)
    root.mkdir(mode=0o755)
    script = root/'worker.py'
    script.write_text('import os,signal,socket,sys\n'
        'with socket.socket(socket.AF_UNIX) as channel:\n'
        ' channel.connect(sys.argv[1])\n'
        ' channel.sendall((sys.argv[2]+" "+os.environ["INVOCATION_ID"]).encode())\n'
        ' action=channel.recv(32)\n'
        ' if action==b"signal": os.kill(os.getpid(),signal.SIGTERM)\n'
        ' sys.exit(0 if action==b"complete" else 7)\n')
    script.chmod(0o644)
    stop_script = root/'stopped.py'
    stop_script.write_text('import os,socket,sys\n'
        'if os.environ.get("SERVICE_RESULT")=="timeout":\n'
        ' with socket.socket(socket.AF_UNIX) as channel:\n'
        '  channel.connect(sys.argv[1])\n'
        '  channel.sendall(os.environ["INVOCATION_ID"].encode())\n'
        '  channel.recv(32)\n')
    stop_script.chmod(0o644)
    stopped = socket.socket(socket.AF_UNIX)
    stopped.bind(str(root/'stopped'))
    (root/'stopped').chmod(0o666)
    stopped.listen(2)
    barrier = socket.socket(socket.AF_UNIX)
    barrier.bind(str(root/'barrier'))
    (root/'barrier').chmod(0o666)
    barrier.listen(4)
    barrier.settimeout(30)
    names = ['fc-kernel-'+str(index)+'-'+uuid.uuid4().hex for index in range(2)]
    pins = {}
    connections = []
    for index, name in enumerate(names):
        service = ('[Service]\nType=oneshot\nUser=fc-initial-test\nGroup=fc-initial-test\n'
            'UMask=0077\nProtectSystem=strict\nProtectHome=yes\nPrivateTmp=yes\nNoNewPrivileges=yes\n'
            'TimeoutStartSec=25\nExecStart=/usr/bin/python3 '+str(script)+' '+str(root/'barrier')+' '+name+'\n'
            'ExecStopPost=/usr/bin/python3 '+str(stop_script)+' '+str(root/'stopped')+'\n')
        for suffix, text in (('.service',service),('.timer',timers.timer_unit(index))):
            path = Path('/etc/systemd/system',name+suffix)
            assert not path.exists()
            path.write_text(text)
            path.chmod(0o644)
            pins[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    command('systemctl','daemon-reload')
    def accept():
        connection,_ = barrier.accept()
        connection.settimeout(2)
        name, invocation = connection.recv(128).decode().split()
        assert name in names and len(invocation) == 32
        connections.append(connection)
        return name, invocation, connection
    try:
        yield SimpleNamespace(root=root,names=names,pins=pins,accept=accept,stopped=stopped)
    finally:
        for name in names:
            subprocess.run(['systemctl','disable','--now',name+'.timer'],capture_output=True,timeout=15)
            subprocess.run(['systemctl','stop',name+'.service'],capture_output=True,timeout=30)
            print('KERNEL_TIMER_VECTOR '+command('systemctl','show',name+'.service','-p',','.join(timers.SERVICE)))
            for suffix in ('.service','.timer'):
                Path('/etc/systemd/system',name+suffix).unlink()
        command('systemctl','daemon-reload')
        for connection in connections:
            connection.close()
        barrier.close()
        stopped.close()


@pytest.mark.parametrize('fault', ['exit','signal','timeout','disabled','interleave','overlap'])
def test_kernel_timer_transitions(kernel_pairs, monkeypatch, fault):
    fixture = kernel_pairs
    name = fixture.names[0]
    started_units = fixture.names if fault == 'overlap' else [name]
    command('systemctl','enable','--now',*[unit+'.timer' for unit in started_units])
    arrivals = {}
    for unit in started_units:
        held_name, identity, channel = fixture.accept()
        assert held_name in started_units and held_name not in arrivals
        arrivals[held_name] = (identity,channel)
    invocation, connection = arrivals[name]
    observer = timers.TimerObservation(time.monotonic()+30,fixture.pins,expected_boot=timers.boot())
    assert observer.pair(name,'0','native.held') is None
    connection.sendall(b'complete')
    completed = observer.observe([name],{name:'0'},stage='native.first')
    start = completed[name]['service']['ExecMainStartTimestampMonotonic']
    observer = timers.TimerObservation(time.monotonic()+55,fixture.pins,expected_boot=timers.boot())
    if fault == 'disabled':
        command('systemctl','disable',name+'.timer')
        with pytest.raises(ValueError,match='APPLICATION_TIMER_DISABLED'):
            observer.observe([name],{name:'0'},stage='native.disabled')
    elif fault == 'interleave':
        original = timers.state
        changed = []
        pending = []
        def sample(unit, **kwargs):
            if unit == name+'.timer' and not changed:
                current, next_id, channel = fixture.accept()
                assert current == name and next_id != invocation
                changed.append(next_id)
                pending.append(channel)
            return original(unit,**kwargs)
        monkeypatch.setattr(timers,'state',sample)
        assert observer.pair(name,start,'native.interleave') is None
        assert changed and observer.events[0]['vector']['InvocationID'] == invocation
        assert observer.events[2]['vector']['InvocationID'] == changed[0]
        pending[0].sendall(b'complete')
        assert observer.observe([name],{name:start},stage='native.new')[name]['service']['InvocationID'] == changed[0]
    elif fault == 'overlap':
        second = fixture.names[1]
        next_id, second_channel = arrivals[second]
        original = observer.pair
        latched = []
        def sample(unit, previous, stage):
            value = original(unit,previous,stage)
            if unit == name and value is not None and not latched:
                latched.append(value)
                current, next_id, channel = fixture.accept()
                assert current == name and next_id != invocation
                second_channel.sendall(b'complete')
            return value
        monkeypatch.setattr(observer,'pair',sample)
        result = observer.observe([name,second],{name:'0',second:'0'},stage='native.overlap')
        assert set(result) == {name,second} and latched
        assert timers.state(name+'.service',deadline=observer.deadline)['ActiveState'] == 'activating'
    else:
        waiting_started = time.monotonic()
        current, next_id, channel = fixture.accept()
        assert current == name and next_id != invocation
        observer = timers.TimerObservation(time.monotonic()+55,fixture.pins,expected_boot=timers.boot())
        assert observer.pair(name,start,'native.next') is None
        held = observer.events[-2]['vector']
        assert held['InvocationID'] == next_id
        terminal_channel = None
        if fault != 'timeout':
            channel.sendall(b'signal' if fault == 'signal' else b'fail')
        try:
            if fault == 'timeout':
                fixture.stopped.settimeout(timers.remaining(observer.deadline,30,timers.DEADLINE))
                terminal_channel,_ = fixture.stopped.accept()
                terminal_channel.settimeout(1)
                assert terminal_channel.recv(128).decode() == next_id
            with pytest.raises(ValueError,match='TERMINAL_FAILURE|EXIT_FAILURE'):
                observer.observe([name],{name:'0'},stage='native.failure-after-success')
            assert observer.events[-1]['vector']['InvocationID'] == next_id
            if fault == 'timeout':
                assert observer.events[-1]['vector']['Result'] == 'timeout'
        finally:
            observation(dict(case='kernel-terminal-'+fault, waiting_started=waiting_started,
                observed_at=time.monotonic(), deadline=observer.deadline, held=held,
                expected_invocation=next_id, events=list(observer.events)[-6:], full_installation_accepted=False))
            if terminal_channel is not None:
                terminal_channel.sendall(b'release')
                terminal_channel.close()
    observation(dict(case='kernel-timer-'+fault,events=list(observer.events)[-6:],
        full_installation_accepted=False,successful_previous_invocation=invocation))


@pytest.mark.parametrize('call', ['normal','independent','nonzero','deadline'])
def test_native_exact_routes_automatic_timer_and_downstream_support(installed_source, monkeypatch, call):
    import fcntl
    from control import application_installed_readback as reader
    from scripts.control_ha_initial_application import collector_unit
    controller, backend, config, root, gate = installed_source
    plan = controller.prepare(config, uuid.uuid4().hex)
    accepted = backend.start_admission(plan['operation'])
    complete = Path(plan['root'],'complete.json').read_bytes()
    before = backend.store(config,quiescent=False)['records']
    operation = root/'application'
    operation.mkdir(mode=0o700)
    names = ['fc-timer-'+action+'-'+plan['operation'] for action in ('bindings','feed')]
    pins = {}
    for index, action in enumerate(('bindings','feed')):
        for suffix, text in (('.service',collector_unit(config,controller.registry,root/'config.json',action,fixture=True)),
                             ('.timer',timers.timer_unit(index))):
            path = Path('/etc/systemd/system',names[index]+suffix)
            assert not path.exists()
            path.write_text(text)
            path.chmod(0o644)
            pins[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    command('systemctl','daemon-reload')
    driver = object.__new__(Driver)
    driver.legacy = False
    driver.backend, driver.support, driver.operation = backend, config, operation
    driver.contract = dict(collector_units=names,runtime='fixture-runtime',socket='fixture-socket',
        acceptance=dict(notification_progress=dict(minimum_position=1,jobs=1)))
    driver.deadline = time.monotonic()+170
    driver.phase = lambda action, role: {'unrelated_fixture_adapter':role}
    driver.timer_observer = lambda deadline: timers.TimerObservation(deadline,pins,expected_boot=timers.boot())
    barrier = socket.socket(socket.AF_UNIX)
    barrier.bind(str(root/'timer.sock'))
    barrier.listen(2)
    barrier.settimeout(25)
    original_fixture = (root/'fixture.json').read_bytes()
    connections = []
    try:
        from control.docker_cold import Transition
        transition = object.__new__(Transition)
        transition.root, transition.plan, transition.lock = operation, {'operation':plan['operation']}, None
        transition.guard = lambda: None
        common = dict(phase='normal',boot=timers.boot(),capture_lease=None)
        with transition:
            stable = transition.step('application-normal',lambda: Driver.normal(driver,'observe',common),
                                     lambda: Driver.normal(driver,'apply',common))['observed']
        normal_complete = (operation/'application-normal-complete.json').read_bytes()
        automatic = (operation/'installed-automatic-cycles.json').read_bytes()
        driver.deadline = time.monotonic()+170
        fixture = read(root/'fixture.json')
        fixture['observer_barrier'] = str(root/'timer.sock')
        def enable_barrier():
            (root/'fixture.json').write_text(__import__('json').dumps(fixture))
        pending = []
        def await_collector():
            connection,_ = barrier.accept()
            connection.settimeout(5)
            assert connection.recv(32) == b'collector-locked'
            connections.append(connection)
            pending.append(connection)
        if call != 'independent':
            enable_barrier()
            await_collector()
        original_pair = timers.TimerObservation.pair
        incomplete = []
        def pair(self, name, previous, stage):
            value = original_pair(self,name,previous,stage)
            if value is None and name == names[0] and pending:
                incomplete.append(list(self.events)[-1])
                if call == 'nonzero':
                    pending.pop().close()
                elif call != 'deadline':
                    pending.pop().sendall(b'release')
            return value
        monkeypatch.setattr(timers.TimerObservation,'pair',pair)
        original_collectors = driver.observe_collectors
        timers_done = []
        deadlines = []
        def observed(observer, **kwargs):
            deadlines.append(observer.deadline)
            result = original_collectors(observer,**kwargs)
            timers_done.append(True)
            return result
        driver.observe_collectors = observed
        original_support = driver.support_observe
        def support(**kwargs):
            deadlines.append(kwargs['observer'].deadline)
            if timers_done:
                await_collector()
            return original_support(**kwargs)
        driver.support_observe = support
        original_flock = fcntl.flock
        contention = []
        def flock(descriptor, flags):
            try:
                return original_flock(descriptor,flags)
            except BlockingIOError:
                if pending:
                    contention.append(True)
                    pending.pop().sendall(b'release')
                raise
        monkeypatch.setattr(fcntl,'flock',flock)
        if call in ('nonzero','deadline'):
            if call == 'deadline':
                driver.deadline = time.monotonic()+.3
            began = time.monotonic()
            with pytest.raises(ValueError,match='TERMINAL_FAILURE|EXIT_FAILURE' if call == 'nonzero' else 'DEADLINE') as caught:
                Driver.normal(driver,'observe',dict(phase='normal',boot=timers.boot(),capture_lease=None))
            assert incomplete and Path(plan['root'],'complete.json').read_bytes() == complete
            assert (operation/'installed-automatic-cycles.json').read_bytes() == automatic
            observation(dict(case='timer-native-'+call,result=str(caught.value),elapsed=time.monotonic()-began,
                incomplete=incomplete[-1:],complete_preserved=True,full_installation_accepted=False))
            return
        if call == 'normal':
            with transition:
                result = transition.step('application-normal',lambda: Driver.normal(driver,'observe',common),
                    lambda: pytest.fail('completed normal must not apply again'))['observed']
            assert result == stable
        else:
            manifest = root/'application-manifest.json'
            save(manifest,dict(sources=pins,persistent=[],runtime='fixture-runtime'))
            contract = root/'application-contract.json'
            save(contract,driver.contract)
            save(operation/'application-binding.json',dict(schema=1,boot=timers.boot(),
                manifest_sha256=reader.digest(manifest),capture_lease=None))
            save(operation/'application-complete.json',dict(fixture_boundary='unrelated coordinator adapter'))
            driver.plan = dict(socket='fixture-socket',publisher={},plugin_socket='unused')
            driver.api = SimpleNamespace(get=lambda *args: [{'Id':role} for role in ('postgres','console','publisher')])
            driver.container = lambda role: {'id':role}
            driver.postgres = lambda **kwargs: None
            def pages(**kwargs):
                enable_barrier()
                await_collector()
            driver.pages = pages
            monkeypatch.setattr(reader,'Driver',lambda *args,**kwargs:driver)
            monkeypatch.setattr(reader,'load',lambda *args:driver.contract)
            monkeypatch.setattr(reader,'selected',lambda *args:operation)
            monkeypatch.setattr(reader,'CycleReader',lambda *args,**kwargs:None)
            monkeypatch.setattr(reader,'Publisher',lambda *args:SimpleNamespace(observe=lambda:{'id':'publisher'}))
            result = reader.observe(contract,manifest,operation)
            assert result['result'] == 'INSTALLED_APPLICATION_ACCEPTED'
        assert incomplete and contention and len(set(deadlines)) == 1
        assert Path(plan['root'],'complete.json').read_bytes() == complete
        assert (operation/'application-normal-complete.json').read_bytes() == normal_complete
        assert (operation/'installed-automatic-cycles.json').read_bytes() == automatic
        current = backend.store(config,quiescent=False)
        assert len([name for name in current['notifications'] if name.startswith('subscription-job:')]) == 1
        assert current['notifications']['subscription-cursor']['position'] == 1
        assert current['records']['existing-proof'] == before['existing-proof']
        assert backend.process(plan) == accepted['observed']['process']
        assert backend.state(plan)['NRestarts'] == '0'
        modes = command('systemctl','show',names[0]+'.service','-p','User,Group,ProtectSystem,NoNewPrivileges,TimeoutStartUSec')
        assert 'ProtectSystem=strict' in modes and 'NoNewPrivileges=yes' in modes and 'TimeoutStartUSec=25s' in modes
        observation(dict(case='timer-'+call+'-automatic-and-projection',incomplete=incomplete,
            deadlines=deadlines,contention=True,complete_preserved=True,automatic_proof_preserved=True,
            normal_transition_complete_preserved=True,
            cursor=1,jobs=1,service_environment=modes,full_installation_accepted=False))
    finally:
        (root/'fixture.json').write_bytes(original_fixture)
        for connection in connections:
            connection.close()
        barrier.close()
        for name in names:
            print('TIMER_NATIVE_STATE '+command('systemctl','show',name+'.service','-p','Result,ActiveState,SubState,ExecMainStatus'))
            subprocess.run(['systemctl','disable','--now',name+'.timer'],capture_output=True,timeout=30)
            subprocess.run(['systemctl','stop',name+'.service'],capture_output=True,timeout=30)
            for suffix in ('.timer','.service'):
                Path('/etc/systemd/system',name+suffix).unlink()
        command('systemctl','daemon-reload')
