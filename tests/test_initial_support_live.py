from contextlib import contextmanager, nullcontext
from copy import deepcopy
import json
import hashlib
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
import uuid
from types import SimpleNamespace

import pytest

from scripts.control_ha_initial import read, save
from scripts.control_ha_initial_observer import ProjectionObservation
from tests.test_initial_support_application import application, observation
from tests.test_initial_support_projections import existing, document, peer
from tests.test_initial_support_observer import route, holder, release_on_contention
from tests.test_paid_beta import registry
from tests.test_initial_support_system import target
from tests.test_initial_support_application_system import installed_source, command


def invoke(route, call):
    if call != 'normal.support.after':
        return route.reader.observe(route.contract, route.manifest, route.operation)
    driver = route.driver
    driver.contract = dict(collector_units=[])
    driver.operation = route.operation
    driver.deadline = time.monotonic()+10
    driver.phase = lambda *args: {'unrelated': True}
    driver.timer_observer = lambda deadline: SimpleNamespace(recorded=lambda root: nullcontext(SimpleNamespace(check=lambda: None)))
    return driver.normal('observe', dict(phase='normal'))


@pytest.mark.parametrize('stage', ['application.support-initial.after', 'application.support-final.after',
                                  'application.feed.after', 'normal.support.after'])
def test_real_publication_after_ready_is_applied_before_acceptance(route, monkeypatch, stage):
    owner = route.existing[1]
    ready_calls = []
    def ready(*args):
        snapshot = route.backend.source(route.plan).current_file()['document']
        owner.update(snapshot)
        ready_calls.append(snapshot['sequence'])
        return True
    monkeypatch.setattr(route.backend, 'ready', ready)
    original = ProjectionObservation.locked
    published = []
    rejected_state = []
    complete = Path(route.plan['root'], 'complete.json').read_bytes()
    def publish():
        source = route.backend.source(route.plan)
        source.synthetic(document(route.existing[2], 2, [peer(2)]), observation(route.existing))
    @contextmanager
    def locked(observer, directory, current_stage):
        if current_stage == stage and not published:
            assert ready_calls and ready_calls[-1] == 1
            with holder(directory, publish) as (channel, process):
                with monkeypatch.context() as patch:
                    release_on_contention(patch, channel)
                    with original(observer, directory, current_stage):
                        current = observation(route.existing)
                        source = route.backend.source(route.plan)
                        assert current['projections'] == source.publications()[-1]['accepted_before']
                        rejected_state.append((current['projections']['support-bindings']['sequence'],
                                               source.current_file()['document']['sequence']))
                        published.append(True)
                        yield
                process.join(2)
        else:
            with original(observer, directory, current_stage):
                yield
    monkeypatch.setattr(ProjectionObservation, 'locked', locked)
    invoke(route, stage)
    assert rejected_state == [(1, 2)] and 2 in ready_calls
    assert observation(route.existing)['projections']['support-bindings']['sequence'] == 2
    assert Path(route.plan['root'], 'complete.json').read_bytes() == complete


@pytest.mark.parametrize('count', [1, 3, 10])
def test_multiple_witnessed_advances_one_budget_and_no_ipc_under_lock(route, monkeypatch, count):
    from scripts.control_ha_initial import serialized
    owner = route.existing[1]
    calls = []
    complete = Path(route.plan['root'], 'complete.json').read_bytes()
    anchors = observation(route.existing)['records']
    def ready(*args):
        source = route.backend.source(route.plan)
        with serialized(source.base):
            snapshot = source.current_file()['document']
            owner.update(snapshot)
            calls.append(snapshot['sequence'])
            if len(calls) <= count:
                source.synthetic(document(route.existing[2], snapshot['sequence']+1, []), observation(route.existing))
        return True
    monkeypatch.setattr(route.backend, 'ready', ready)
    observer = ProjectionObservation(time.monotonic()+8)
    result = route.driver.support_observe(observer=observer)
    assert result['process'] == read(route.process) and calls == list(range(1, count+2))
    assert {event['deadline'] for event in observer.events} == {observer.deadline}
    assert observer.event_count == 2*(count+1) and len(observer.events) <= 16
    assert Path(route.plan['root'], 'complete.json').read_bytes() == complete
    after = observation(route.existing)
    assert all(after['records'][name] == value for name,value in anchors.items()
               if name not in ('support-bindings','support-threads'))
    assert after['notifications'] == observation(route.existing)['notifications']


def test_epoch_rollover_between_ready_and_final_sample(route, monkeypatch):
    calls = []
    def ready(*args):
        source = route.backend.source(route.plan)
        route.existing[1].update(source.current_file()['document'])
        with source.locked():
            if not calls:
                source.rollover(observation(route.existing))
                source.synthetic(document(route.existing[2], 2, []), observation(route.existing))
        calls.append(True)
        return True
    monkeypatch.setattr(route.backend, 'ready', ready)
    route.driver.support_observe(observer=ProjectionObservation(time.monotonic()+3))
    assert len(calls) == 2
    source = route.backend.source(route.plan)
    with source.locked():
        assert source.audit()['epochs'] == 1
        assert source.current_file()['document']['sequence'] == 2


def test_ipc_success_does_not_prove_application(route, monkeypatch):
    with route.source.locked():
        route.source.synthetic(document(route.existing[2], 2, []), observation(route.existing))
    calls = []
    monkeypatch.setattr(route.backend, 'ready', lambda *args: calls.append(True) or True)
    with pytest.raises(ValueError, match='^INITIAL_OBSERVER_REFRESH_NOT_APPLIED$'):
        route.driver.support_observe(observer=ProjectionObservation(time.monotonic()+3))
    assert calls == [True]


@pytest.mark.parametrize('fault', ['floor', 'business', 'partial', 'history', 'expired-before', 'expired-after',
                                 'selected', 'process', 'authority', 'boot'])
def test_invalid_progress_is_not_repaired_by_refresh(route, monkeypatch, fault):
    store, owner, public, key = route.existing
    prior = deepcopy(observation(route.existing)['projections'])
    with route.source.locked():
        snapshot = document(public, 2, [peer(2)])
        route.source.synthetic(snapshot, observation(route.existing))
        owner.update(snapshot)
        route.source.verify(observation(route.existing), route.source.current_file(), active=True)
    calls = []
    def corrupt():
        if fault == 'floor':
            with store._lock, store._db:
                for name,value in prior.items():
                    store._put(name, value)
        elif fault in ('business','partial'):
            with store._lock, store._db:
                store._put('existing-business' if fault == 'business' else 'support-threads', {})
        elif fault == 'history':
            path = next(route.source.root.glob('publication-*.json'))
            value = read(path)
            value['previous'] = 'bad'
            save(path, value, replace=True)
        elif fault.startswith('expired'):
            monkeypatch.setattr('scripts.control_ha_initial_live.time.time', lambda: snapshot['expires_at']+1)
        else:
            path, value = dict(selected=(route.source.base.parent/'active.json', {}),
                              process=(route.process, {'pid':456}), authority=(route.authority, {}),
                              boot=(route.boot, {'boot':'other'}))[fault]
            save(path, value, replace=True)
    def ready(*args):
        calls.append(True)
        if fault == 'expired-after' or fault in ('selected','process','authority','boot'):
            corrupt()
        return True
    monkeypatch.setattr(route.backend, 'ready', ready)
    if fault not in ('expired-after','selected','process','authority','boot'):
        corrupt()
    reasons = dict(floor='INITIAL_ACCEPTED_PROJECTION_ROLLBACK', business='INITIAL_EXISTING_DATA_CHANGED',
                   partial='INITIAL_PROJECTION_UNWITNESSED_CHANGE', history='INITIAL_PROJECTION_SOURCE_HISTORY',
                   **{'expired-before':'INITIAL_PROJECTION_EXPIRED', 'expired-after':'INITIAL_PROJECTION_EXPIRED'},
                   selected='INITIAL_SUPERSEDED', process='INITIAL_OBSERVER_INTERVAL_CHANGED',
                   authority='INITIAL_OBSERVER_AUTHORITY', boot='APPLICATION_BOOT_CHANGED')
    with pytest.raises(ValueError, match='^'+reasons[fault]+'$'):
        route.driver.support_observe(observer=ProjectionObservation(time.monotonic()+3))
    assert len(calls) == (1 if fault in ('expired-after','selected','process','authority','boot') else 0)


def test_legal_retries_then_blocked_ipc_exhaust_original_deadline(route, monkeypatch):
    calls = []
    read_fd, write_fd = os.pipe()
    def ready(*args):
        if len(calls) == 3:
            os.read(read_fd, 1)
        source = route.backend.source(route.plan)
        snapshot = source.current_file()['document']
        route.existing[1].update(snapshot)
        with source.locked():
            source.synthetic(document(route.existing[2], snapshot['sequence']+1, []), observation(route.existing))
        calls.append(True)
        return True
    monkeypatch.setattr(route.backend, 'ready', ready)
    start = time.monotonic()
    observer = ProjectionObservation(start+1)
    try:
        with pytest.raises(ValueError, match='^INITIAL_OBSERVER_LOCK_DEADLINE$'):
            route.driver.support_observe(observer=observer)
    finally:
        os.close(read_fd)
        os.close(write_fd)
    assert len(calls) == 3 and time.monotonic()-start < 2
    with route.source.locked():
        pass


@pytest.mark.parametrize('call', ['normal', 'independent', 'feed'])
def test_native_worker_applies_publication_after_ipc_from_automatic_collector(installed_source, monkeypatch, call):
    import fcntl
    from control import application_installed_readback as reader
    from control.application_installed import Driver
    from control.application_timers import timer_unit
    from scripts.control_ha_initial_application import collector_unit
    from tests.test_initial_support_system import observation as record
    controller, backend, config, root, gate = installed_source
    plan = controller.prepare(config, uuid.uuid4().hex)
    accepted = backend.start_admission(plan['operation'])
    process = backend.process(plan)
    complete = Path(plan['root'], 'complete.json').read_bytes()
    original = backend.store(config, quiescent=False)
    name = 'fc-live-'+plan['operation']
    feed_name = 'fc-live-feed-'+plan['operation']
    pins = {}
    for suffix,text in (('.service', collector_unit(config,controller.registry,root/'config.json','bindings',fixture=True)),
                        ('.timer', timer_unit(0))):
        path = Path('/etc/systemd/system',name+suffix)
        assert not path.exists()
        path.write_text(text)
        path.chmod(0o644)
        pins[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    for suffix,text in (('.service', collector_unit(config,controller.registry,root/'config.json','feed',fixture=True)),
                        ('.timer', timer_unit(1))):
        path = Path('/etc/systemd/system',feed_name+suffix)
        assert not path.exists()
        path.write_text(text)
        path.chmod(0o644)
        pins[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    command('systemctl','daemon-reload')
    barrier = socket.socket(socket.AF_UNIX)
    barrier.bind(str(root/'live.sock'))
    barrier.listen(1)
    barrier.settimeout(8)
    fixture_bytes = (root/'fixture.json').read_bytes()
    fixture = json.loads(fixture_bytes)
    fixture['observer_barrier'] = str(root/'live.sock')
    pending = []
    ready_calls = []
    applied = []
    stopped = []
    armed = []
    original_ready = backend.ready
    original_flock = fcntl.flock
    original_locked = ProjectionObservation.locked
    operation = root/'application-live'
    operation.mkdir(mode=0o700)
    stage_target = 'normal.support.after' if call == 'normal' else (
        'application.feed.after' if call == 'feed' else 'application.support-final.after')
    active_stage = []
    @contextmanager
    def locked(observer, directory, stage):
        active_stage[:] = [stage]
        if stage == stage_target and armed and not pending:
            barrier.settimeout(min(25,observer.deadline-time.monotonic()))
            connection,_ = barrier.accept()
            connection.settimeout(3)
            assert connection.recv(32) == b'collector-locked'
            pending.append(connection)
            os.kill(process['pid'],signal.SIGSTOP)
            stopped.append(True)
        with original_locked(observer,directory,stage):
            if pending and stage == stage_target and not applied:
                current = backend.store(config,quiescent=False)
                source = backend.source(plan)
                assert current['projections'] == source.publications()[-1]['accepted_before']
                applied.append(dict(before=current['projections']['support-bindings']['sequence'],
                                    published=source.current_file()['document']['sequence'], deadline=observer.deadline))
            yield
    def ready(*args):
        if stopped:
            os.kill(process['pid'],signal.SIGCONT)
            stopped.clear()
        result = original_ready(*args)
        ready_calls.append(result)
        if active_stage == [stage_target.replace('.after','.before')] and not armed:
            assert result
            (root/'fixture.json').write_text(json.dumps(fixture))
            armed.append(True)
        return result
    released = []
    def flock(descriptor, flags):
        try:
            return original_flock(descriptor,flags)
        except BlockingIOError:
            if pending and not released:
                pending[0].sendall(b'release')
                released.append(True)
            raise
    monkeypatch.setattr(backend,'ready',ready)
    monkeypatch.setattr(ProjectionObservation,'locked',locked)
    monkeypatch.setattr(fcntl,'flock',flock)
    driver = object.__new__(Driver)
    driver.legacy = False
    driver.backend,driver.support,driver.operation = backend,config,operation
    driver.contract = dict(collector_units=[],runtime='fixture',socket='fixture',
                          acceptance=dict(notification_progress=dict(minimum_position=1,jobs=1)))
    driver.deadline = time.monotonic()+170
    driver.phase = lambda *args: {'unrelated_fixture':True}
    driver.timer_observer = lambda deadline: SimpleNamespace(recorded=lambda root:nullcontext(SimpleNamespace(check=lambda:None)))
    driver.observe_collectors = lambda *args,**kwargs: {}
    save(operation/'installed-automatic-cycles.json',dict(fixture='unrelated normal automatic proof adapter'))
    try:
        command('systemctl','enable','--now',name+'.timer',feed_name+'.timer')
        until = time.monotonic()+150
        while True:
            current = backend.store(config,quiescent=False)
            if current['notifications'].get('subscription-cursor',{}).get('position') == 1:
                break
            assert time.monotonic() < until, 'FIXTURE_AUTOMATIC_FEED_NOT_PREPARED'
            time.sleep(.1)
        assert len([key for key in current['notifications'] if key.startswith('subscription-job:')]) == 1
        original = current
        if call == 'normal':
            Driver.normal(driver,'observe',dict(phase='normal'))
        else:
            manifest,contract = root/'live-manifest.json',root/'live-contract.json'
            save(manifest,dict(sources=pins,persistent=[],runtime='fixture'))
            save(contract,driver.contract)
            save(operation/'application-binding.json',dict(schema=1,boot=backend.boot(),
                 manifest_sha256=reader.digest(manifest),capture_lease=None))
            save(operation/'application-complete.json',dict(fixture='unrelated coordinator adapter'))
            driver.plan = dict(socket='fixture',publisher={},plugin_socket='unused')
            driver.api = SimpleNamespace(get=lambda *args:[{'Id':role} for role in ('postgres','console','publisher')])
            driver.container = lambda role:{'id':role}
            driver.postgres = lambda **kwargs:None
            driver.pages = lambda **kwargs:None
            monkeypatch.setattr(reader,'Driver',lambda *args,**kwargs:driver)
            monkeypatch.setattr(reader,'load',lambda *args:driver.contract)
            monkeypatch.setattr(reader,'selected',lambda *args:operation)
            monkeypatch.setattr(reader,'CycleReader',lambda *args,**kwargs:None)
            monkeypatch.setattr(reader,'Publisher',lambda *args:SimpleNamespace(observe=lambda:{'id':'publisher'}))
            assert reader.observe(contract,manifest,operation)['result'] == 'INSTALLED_APPLICATION_ACCEPTED'
        assert released and applied and all(value['published'] > value['before'] for value in applied)
        current = backend.store(config,quiescent=False)
        assert current['projections']['support-bindings']['sequence'] == applied[-1]['published']
        assert current['notifications'] == original['notifications']
        assert all(current['records'][key] == value for key,value in original['records'].items()
                   if key not in ('support-bindings','support-threads'))
        assert Path(plan['root'],'complete.json').read_bytes() == complete
        assert backend.process(plan) == accepted['observed']['process']
        state = command('systemctl','show',name+'.service','-p',
                        'InvocationID,Result,ExecMainStatus,ProtectSystem,NoNewPrivileges,User,Group')
        assert 'Result=success' in state and 'ExecMainStatus=0' in state and 'ProtectSystem=strict' in state
        assert command('systemctl','is-active',name+'.timer').strip() == 'active'
        record(dict(case='live-'+call,applied=applied,ready_calls=ready_calls,automatic=state,
                    complete_preserved=True,anchors_preserved=True,full_installation_accepted=False))
    finally:
        if stopped:
            os.kill(process['pid'],signal.SIGCONT)
        for connection in pending:
            connection.close()
        barrier.close()
        (root/'fixture.json').write_bytes(fixture_bytes)
        for unit in (name,feed_name):
            subprocess.run(['systemctl','disable','--now',unit+'.timer'],capture_output=True,timeout=15)
            subprocess.run(['systemctl','stop',unit+'.service'],capture_output=True,timeout=30)
            for suffix in ('.timer','.service'):
                Path('/etc/systemd/system',unit+suffix).unlink()
        command('systemctl','daemon-reload')
