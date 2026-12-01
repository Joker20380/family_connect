"""Joint installed-code qualification; Docker/pages remain unrelated fixture adapters."""
from contextlib import contextmanager
import fcntl
import hashlib
import inspect
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
import uuid
from types import SimpleNamespace

import pytest

from control import application_installed as installed
from control import application_installed_readback as reader
from control import application_timers as timers
from control.docker_cold import Transition
from scripts.control_ha_initial import read, save, serialized
from scripts.control_ha_initial_application import collector_unit, ApplicationSource
from scripts.control_ha_initial_observer import ProjectionObservation
from tests.test_initial_support_system import target, observation
from tests.test_initial_support_application_system import installed_source, command


@pytest.fixture
def joint(installed_source, monkeypatch, request):
    controller, backend, config, root, gate = installed_source
    legacy = getattr(request,'param',None) == 'legacy'
    budget = getattr(request,'param',None) == 'budget'
    stopped = None
    stop_script = root/'terminal.py'
    if budget:
        stop_script.write_text('import os,socket,sys\n'
            'if os.environ.get("SERVICE_RESULT")!="success":\n'
            ' with socket.socket(socket.AF_UNIX) as channel:\n'
            '  channel.settimeout(8)\n'
            '  channel.connect(sys.argv[1])\n'
            '  channel.sendall(os.environ["INVOCATION_ID"].encode())\n'
            '  channel.recv(32)\n')
        stop_script.chmod(0o600)
        stopped = socket.socket(socket.AF_UNIX)
        stopped.bind(str(root/'terminal.sock'))
        stopped.listen(1)
    if legacy:
        for module in ('control_ha_initial_application.py','control_ha_initial_observer.py'):
            raw = subprocess.check_output(['git','show','2024d72b9bbd16e5ed8ed1ffbbb5064581bfb0c8:scripts/'+module])
            Path(config['source'],'scripts',module).write_bytes(raw)
    def service(*args):
        value = collector_unit(*args,fixture=True)
        if budget and args[-1] == 'bindings':
            value += 'ExecStopPost=/usr/bin/python3 '+str(stop_script)+' '+str(root/'terminal.sock')+'\n'
        return value.replace(' --automatic ',' ') if legacy else value
    plan = controller.prepare(config, uuid.uuid4().hex)
    accepted = backend.start_admission(plan['operation'])
    operation = root/'joint'
    operation.mkdir(mode=0o700)
    names = ['fc-joint-'+action+'-'+plan['operation'] for action in ('bindings','feed')]
    pins = {}
    if budget:
        pins[str(stop_script)] = hashlib.sha256(stop_script.read_bytes()).hexdigest()
    for index, action in enumerate(('bindings','feed')):
        for suffix, text in (('.service',service(config,controller.registry,root/'config.json',action)),
                             ('.timer',timers.timer_unit(index))):
            path = Path('/etc/systemd/system',names[index]+suffix)
            assert not path.exists()
            path.write_text(text)
            path.chmod(0o644)
            pins[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(installed,'collector_unit',service)
    command('systemctl','daemon-reload')
    driver = object.__new__(installed.Driver)
    driver.legacy = False
    driver.backend,driver.support,driver.operation = backend,config,operation
    driver.contract = dict(collector_units=names,runtime='fixture-runtime',socket='fixture-socket',
        support_registry=str(controller.registry),support_configuration=str(root/'config.json'),
        acceptance=dict(notification_progress=dict(minimum_position=1,jobs=1)))
    driver.deadline = time.monotonic()+170
    driver.phase = lambda action, role: {'unrelated_fixture_adapter':role}
    transition = object.__new__(Transition)
    transition.root,transition.plan,transition.lock = operation,{'operation':plan['operation']},None
    transition.guard = lambda:None
    common = dict(phase='normal',boot=timers.boot(),capture_lease=None)
    try:
        with transition:
            stable = transition.step('application-normal',lambda:driver.normal('observe',common),
                                     lambda:driver.normal('apply',common))['observed']
        manifest,contract = root/'manifest.json',root/'contract.json'
        save(manifest,dict(sources=pins,persistent=[],runtime='fixture-runtime'))
        save(contract,driver.contract)
        save(operation/'application-binding.json',dict(schema=1,boot=timers.boot(),
             manifest_sha256=reader.digest(manifest),capture_lease=None))
        save(operation/'application-complete.json',dict(unrelated_coordinator_fixture=True))
        driver.plan = dict(socket='fixture-socket',publisher={},plugin_socket='unused')
        driver.api = SimpleNamespace(get=lambda *args:[{'Id':role} for role in ('postgres','console','publisher')])
        driver.container = lambda role:{'id':role}
        driver.postgres = lambda **kwargs:None
        driver.pages = lambda **kwargs:None
        monkeypatch.setattr(reader,'Driver',lambda *args,**kwargs:driver)
        monkeypatch.setattr(reader,'load',lambda *args:driver.contract)
        monkeypatch.setattr(reader,'selected',lambda *args:operation)
        monkeypatch.setattr(reader,'CycleReader',lambda *args,**kwargs:None)
        monkeypatch.setattr(reader,'Publisher',lambda *args:SimpleNamespace(observe=lambda:{'id':'publisher'}))
        yield SimpleNamespace(controller=controller,backend=backend,config=config,root=root,plan=plan,
            operation=operation,names=names,pins=pins,driver=driver,transition=transition,common=common,
            stable=stable,manifest=manifest,contract=contract,accepted=accepted,stopped=stopped)
    finally:
        for name in names:
            state = command('systemctl','show',name+'.service','-p','InvocationID,Result,ExecMainStatus,ActiveState')
            print('JOINT_FINAL_VECTOR '+state.replace('\n',' '))
            subprocess.run(['systemctl','disable','--now',name+'.timer'],capture_output=True,timeout=30)
            subprocess.run(['systemctl','stop',name+'.service'],capture_output=True,timeout=30)
            for suffix in ('.timer','.service'):
                Path('/etc/systemd/system',name+suffix).unlink()
        command('systemctl','daemon-reload')
        if stopped is not None:
            stopped.close()


def wait_queued(fixture, name, deadline):
    source = fixture.backend.source(fixture.plan)
    while True:
        vector = timers.state(name+'.service',deadline=deadline)
        assert vector['ActiveState'] != 'failed', json.dumps(vector,sort_keys=True)
        for path in (source.base/'automatic-admission').glob('ticket-*'):
            try:
                ticket = read(path)
            except FileNotFoundError:
                continue
            if str(ticket['pid']) == vector['MainPID'] and vector['MainPID'] != '0':
                assert vector['ActiveState'] == 'activating' and vector['InvocationID']
                descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
                try:
                    with pytest.raises(BlockingIOError):
                        fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
                finally:
                    os.close(descriptor)
                with serialized(fixture.controller.registry):
                    pass
                return dict(vector=vector,queued_at=time.monotonic(),ticket=path.name)
        timers.remaining(deadline,1)
        threading.Event().wait(.02)


def invocation_result(fixture, name, encountered, deadline):
    observer = fixture.driver.timer_observer(deadline)
    accepted = fixture.driver.observe_collectors(observer,stage='joint.encountered')
    invocation = encountered['vector']['InvocationID']
    assert accepted[name]['service']['InvocationID'] == invocation
    journal = subprocess.run(['journalctl','_SYSTEMD_INVOCATION_ID='+invocation,'--no-pager','-o','cat'],
        capture_output=True,text=True,timeout=timers.remaining(deadline,5),check=True).stdout
    lines = [line.split(' ',1)[1] for line in journal.splitlines() if line.startswith('FC_AUTOMATIC_ADMISSION ')]
    assert len(lines) == 1, journal[-2000:]
    admission = json.loads(lines[0])
    assert admission['invocation'] == invocation and admission['operation'] == fixture.plan['operation']
    assert admission['admission']['contention'] and admission['admission']['result'] == 'COMPLETED'
    assert admission['admission']['acquired_monotonic'] >= encountered['released_at']
    assert admission['admission']['ended_monotonic'] < admission['deadline']
    assert 'INITIAL_CONTROLLER_BUSY' not in journal
    return dict(admission=admission,vector=accepted[name],journal_sha256=hashlib.sha256(journal.encode()).hexdigest())


@pytest.mark.parametrize('stage,action',[
    ('application.support-initial.before','bindings'),
    ('application.support-initial.after','bindings'),
    ('application.feed.after','bindings'),
    ('application.feed.body','feed'),
    ('normal.support.after','bindings'),
    ('application.support-final.after','bindings')])
def test_joint_reader_first_same_automatic_invocation(joint, monkeypatch, stage, action):
    fixture = joint
    source = fixture.backend.source(fixture.plan)
    original = fixture.backend.store(fixture.config,quiescent=False)
    records = {path:path.read_bytes() for path in (
        Path(fixture.plan['root'])/'complete.json',fixture.operation/'application-normal-complete.json',
        fixture.operation/'installed-automatic-cycles.json')}
    name = fixture.names[0 if action == 'bindings' else 1]
    encountered = []
    active_stage = []
    original_locked = ProjectionObservation.locked
    original_normal = ApplicationSource.normal

    def intersect(observer):
        if encountered:
            return
        value = wait_queued(fixture,name,observer.deadline)
        value['sequence_before'] = source.current_file()['document']['sequence']
        value['feed_count_before'] = len(source.feed_history())
        value['deadline'] = observer.deadline
        entered = threading.Event()
        release = threading.Event()
        def barrier():
            entered.set()
            assert release.wait(5)
        participant = threading.Thread(target=barrier)
        participant.start()
        assert entered.wait(1)
        assert not release.wait(2)
        release.set()
        participant.join(1)
        assert not participant.is_alive()
        assert source.current_file()['document']['sequence'] == value['sequence_before']
        encountered.append(value)

    @contextmanager
    def locked(observer, directory, current_stage):
        with original_locked(observer,directory,current_stage):
            active_stage.append((current_stage,observer))
            try:
                if current_stage == stage:
                    intersect(observer)
                yield
            finally:
                active_stage.pop()
                if encountered and 'released_at' not in encountered[0]:
                    encountered[0]['released_at'] = time.monotonic()

    def normal(source, current, *, accepted=False):
        caller = inspect.currentframe().f_back.f_code
        if (stage == 'application.feed.body' and accepted and active_stage and
                active_stage[-1][0] == 'application.feed.after' and caller is reader._observe.__code__):
            intersect(active_stage[-1][1])
        return original_normal(source,current,accepted=accepted)

    monkeypatch.setattr(ProjectionObservation,'locked',locked)
    monkeypatch.setattr(ApplicationSource,'normal',normal)
    fixture.driver.deadline = time.monotonic()+170
    if stage.startswith('normal'):
        with fixture.transition:
            result = fixture.transition.step('application-normal',lambda:fixture.driver.normal('observe',fixture.common),
                lambda:pytest.fail('completed normal must not apply'))['observed']
        assert result == fixture.stable
    else:
        assert reader.observe(fixture.contract,fixture.manifest,fixture.operation)['result'] == 'INSTALLED_APPLICATION_ACCEPTED'
    assert len(encountered) == 1
    result = invocation_result(fixture,name,encountered[0],encountered[0]['deadline'])
    if action == 'bindings':
        assert source.current_file()['document']['sequence'] > encountered[0]['sequence_before']
    else:
        assert len(source.feed_history()) > encountered[0]['feed_count_before']
    observer = ProjectionObservation(encountered[0]['deadline'])
    assert fixture.driver.support_observe(observer=observer,stage='joint.final') == fixture.accepted['observed']
    current = fixture.backend.store(fixture.config,quiescent=False)
    assert all(path.read_bytes() == value for path,value in records.items())
    assert all(current['records'][key] == value for key,value in original['records'].items()
               if key not in ('support-bindings','support-threads'))
    assert current['notifications'] == original['notifications']
    assert fixture.backend.process(fixture.plan) == fixture.accepted['observed']['process']
    assert fixture.backend.state(fixture.plan)['NRestarts'] == '0'
    observation(dict(case='joint-reader-first',stage=stage,action=action,encountered=encountered,
        result=result,complete_preserved=True,jobs=1,full_installation_accepted=False))


@pytest.mark.parametrize('joint',['legacy'],indirect=True)
def test_original_entrypoint_reader_first_refuses_same_invocation(joint, monkeypatch):
    fixture = joint
    original_locked = ProjectionObservation.locked
    rejected = []

    @contextmanager
    def locked(observer, directory, stage):
        with original_locked(observer,directory,stage):
            if stage == 'application.support-initial.after' and not rejected:
                previous = timers.state(fixture.names[0]+'.service',deadline=observer.deadline)['InvocationID']
                while True:
                    vector = timers.state(fixture.names[0]+'.service',deadline=observer.deadline)
                    if vector['InvocationID'] != previous and vector['ActiveState'] == 'failed':
                        break
                    timers.remaining(observer.deadline,1)
                    threading.Event().wait(.02)
                journal = subprocess.run(['journalctl','_SYSTEMD_INVOCATION_ID='+vector['InvocationID'],
                    '--no-pager','-o','cat'],capture_output=True,text=True,check=True,
                    timeout=timers.remaining(observer.deadline,5)).stdout
                assert 'INITIAL_CONTROLLER_BUSY' in journal
                assert 'refresh' in journal and 'locked' in journal and 'serialized' in journal
                rejected.append(dict(vector=vector,at=time.monotonic(),stage=stage,
                    journal_sha256=hashlib.sha256(journal.encode()).hexdigest(),
                    source='2024d72b9:control_ha_initial_application.py',
                    projection=fixture.backend.source(fixture.plan).current_file()['document']['sequence']))
                with pytest.raises(ValueError,match='^APPLICATION_COLLECTOR_TERMINAL_FAILURE$'):
                    fixture.driver.observe_collectors(fixture.driver.timer_observer(observer.deadline),stage='joint.legacy')
            yield

    monkeypatch.setattr(ProjectionObservation,'locked',locked)
    with pytest.raises(ValueError,match='^APPLICATION_COLLECTOR_TERMINAL_FAILURE$'):
        reader.observe(fixture.contract,fixture.manifest,fixture.operation)
    assert len(rejected) == 1
    observation(dict(case='joint-original-reader-first',rejected=rejected,
        original_failure_preserved=True,historical_kernel_holder_identified=False,full_installation_accepted=False))


@pytest.mark.parametrize('joint',['budget'],indirect=True)
def test_joint_collector_budget_includes_admission_wait(joint):
    fixture = joint
    source = fixture.backend.source(fixture.plan)
    proof = (fixture.operation/'installed-automatic-cycles.json').read_bytes()
    observer = ProjectionObservation(time.monotonic()+55)
    with observer.locked(source.base,'joint.budget'):
        initial = source.current_file()
        held = wait_queued(fixture,fixture.names[0],observer.deadline)
        fixture.stopped.settimeout(timers.remaining(observer.deadline,30))
        terminal,_ = fixture.stopped.accept()
        terminal.settimeout(1)
        try:
            assert terminal.recv(128).decode() == held['vector']['InvocationID']
            state = timers.state(fixture.names[0]+'.service',deadline=observer.deadline)
            assert state['InvocationID'] == held['vector']['InvocationID']
            assert state['Result'] in ('exit-code','timeout') and state['ExecMainStatus'] != '0'
            assert source.current_file() == initial
            journal = subprocess.run(['journalctl','_SYSTEMD_INVOCATION_ID='+state['InvocationID'],
                '--no-pager','-o','cat'],capture_output=True,text=True,check=True,
                timeout=timers.remaining(observer.deadline,5)).stdout
            assert 'INITIAL_AUTOMATIC_ADMISSION_DEADLINE' in journal or state['Result'] == 'timeout'
            assert 'APPLICATION_BINDINGS_PUBLISHED' not in journal
            with pytest.raises(ValueError,match='^APPLICATION_COLLECTOR_TERMINAL_FAILURE$'):
                fixture.driver.observe_collectors(fixture.driver.timer_observer(observer.deadline),stage='joint.budget.failure')
        finally:
            try:
                terminal.sendall(b'observed')
            except OSError:
                pass
            finally:
                terminal.close()
    assert (fixture.operation/'installed-automatic-cycles.json').read_bytes() == proof
    observation(dict(case='joint-admission-budget',held=held,failed=state,at=time.monotonic(),
        deadline=observer.deadline,events=observer.events,
        journal_sha256=hashlib.sha256(journal.encode()).hexdigest(),full_installation_accepted=False))
