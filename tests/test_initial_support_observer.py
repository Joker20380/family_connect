from contextlib import contextmanager
import errno
import fcntl
import json
import multiprocessing
import os
from pathlib import Path
import signal
import time
from types import SimpleNamespace

import pytest

from control.publisher_deadline import bounded
from scripts.control_ha_initial import SCHEMA, digest, read, require, save, serialized
from scripts.control_ha_initial_observer import ProjectionObservation


@contextmanager
def holder(directory, change=None):
    context = multiprocessing.get_context('fork')
    parent, child = context.Pipe()

    def hold():
        parent.close()
        with serialized(directory):
            child.send('held')
            command = child.recv()
            if change is not None:
                change()
            if command == 'die':
                os._exit(0)
        child.send('released')

    process = context.Process(target=hold)
    process.start()
    child.close()
    try:
        assert parent.poll(5) and parent.recv() == 'held'
        yield parent, process
    finally:
        if process.is_alive():
            process.terminate()
        process.join(5)
        assert not process.is_alive()
        process.close()
        parent.close()


def release_on_contention(monkeypatch, connection, command='release'):
    original = fcntl.flock
    notified = []

    def attempt(descriptor, flags):
        try:
            return original(descriptor, flags)
        except BlockingIOError:
            if not notified:
                notified.append(True)
                connection.send(command)
            raise

    monkeypatch.setattr(fcntl, 'flock', attempt)
    return notified


def test_real_holder_release_reads_new_bytes_and_keeps_mutations_fail_fast(tmp_path, monkeypatch):
    value = tmp_path/'value.json'
    save(value, {'sequence': 1})
    with holder(tmp_path, lambda: save(value, {'sequence': 2}, replace=True)) as (channel, process):
        started = time.monotonic()
        with pytest.raises(ValueError, match='^INITIAL_CONTROLLER_BUSY$'):
            with serialized(tmp_path):
                pytest.fail('mutation effect')
        assert time.monotonic()-started < .5
        seen = release_on_contention(monkeypatch, channel)
        observer = ProjectionObservation(time.monotonic()+2)
        with observer.locked(tmp_path, 'test.read'):
            assert read(value) == {'sequence': 2}
            with pytest.raises(ValueError, match='INITIAL_CONTROLLER_BUSY'):
                with serialized(tmp_path):
                    pytest.fail('shared lock must not replace exclusive lock')
        assert seen and observer.events[0]['contention'] and observer.events[0]['result'] == 'OBSERVED'
        assert channel.poll(1) and channel.recv() == 'released'
        process.join(1)
    with serialized(tmp_path):
        pass


def test_deadline_exhaustion_closes_fd_and_keeps_outer_timer(tmp_path):
    descriptors = len(list(Path('/proc/self/fd').iterdir()))
    with holder(tmp_path):
        deadline = time.monotonic()+.12
        observer = ProjectionObservation(deadline)
        with pytest.raises(ValueError, match='OUTER_DEADLINE'):
            with bounded(deadline, 'OUTER_DEADLINE'):
                timer = signal.getitimer(signal.ITIMER_REAL)[0]
                with pytest.raises(ValueError, match='^(OUTER_DEADLINE|INITIAL_OBSERVER_LOCK_DEADLINE)$'):
                    with observer.locked(tmp_path, 'test.exhausted'):
                        pytest.fail('late PASS')
                assert signal.getitimer(signal.ITIMER_REAL)[0] <= timer
                with pytest.raises(ValueError, match='INITIAL_OBSERVER_LOCK_DEADLINE'):
                    observer.remaining()
                assert time.monotonic()-deadline < .5
    assert len(list(Path('/proc/self/fd').iterdir())) <= descriptors
    with serialized(tmp_path):
        pass


@pytest.mark.parametrize('fault,reason', [
    ('identity', 'INITIAL_OBSERVER_LOCK_CHANGED'), ('symlink', 'INITIAL_SYMLINK'),
    ('mode', 'INITIAL_PATH_OWNER'), ('record', 'JSONDecodeError'),
    ('process-exit-partial', 'JSONDecodeError'),
])
def test_changes_during_wait_keep_specific_refusal(tmp_path, monkeypatch, fault, reason):
    value = tmp_path/'value.json'
    save(value, {'sequence': 1})
    lock = tmp_path/'controller.lock'

    def change():
        if fault == 'identity':
            lock.unlink()
            lock.touch(mode=0o600)
        elif fault == 'symlink':
            lock.unlink()
            lock.symlink_to(value)
        elif fault == 'mode':
            lock.chmod(0o666)
        else:
            value.write_text('{partial')

    before = len(list(Path('/proc/self/fd').iterdir()))
    with holder(tmp_path, change) as (channel, process):
        release_on_contention(monkeypatch, channel, 'die' if fault == 'process-exit-partial' else 'release')
        observer = ProjectionObservation(time.monotonic()+2)
        with pytest.raises((ValueError, json.JSONDecodeError)) as error:
            with observer.locked(tmp_path, 'test.changed'):
                read(value)
        assert str(error.value) == reason or type(error.value).__name__ == reason
        assert observer.events[0]['result'] != 'OBSERVED'
        process.join(1)
    assert len(list(Path('/proc/self/fd').iterdir())) <= before


@pytest.mark.parametrize('failure', [PermissionError(errno.EACCES, 'denied'),
                                    OSError(errno.EIO, 'I/O'), KeyboardInterrupt()])
def test_non_contention_errors_are_not_retried_and_lock_released(tmp_path, monkeypatch, failure):
    with serialized(tmp_path):
        pass
    original = fcntl.flock
    attempts = []

    def refuse(*arguments):
        attempts.append(True)
        raise failure

    monkeypatch.setattr(fcntl, 'flock', refuse)
    observer = ProjectionObservation(time.monotonic()+2)
    with pytest.raises(type(failure)):
        with observer.locked(tmp_path, 'test.error'):
            pytest.fail('unexpected effect')
    assert len(attempts) == 1
    monkeypatch.setattr(fcntl, 'flock', original)
    with serialized(tmp_path):
        pass


def test_no_late_pass_when_body_crosses_deadline(tmp_path):
    with serialized(tmp_path):
        pass
    observer = ProjectionObservation(time.monotonic()+.05)
    with pytest.raises(ValueError, match='INITIAL_OBSERVER_LOCK_DEADLINE'):
        with observer.locked(tmp_path, 'test.body'):
            signal.pause()
    with serialized(tmp_path):
        pass


def test_outer_alarm_is_not_replaced_by_longer_observer_budget(tmp_path):
    with holder(tmp_path):
        started = time.monotonic()
        with pytest.raises(ValueError, match='^OUTER_EARLIER$'):
            with bounded(started+.08, 'OUTER_EARLIER'):
                handler = signal.getsignal(signal.SIGALRM)
                observer = ProjectionObservation(started+5)
                with observer.locked(tmp_path, 'test.outer'):
                    pytest.fail('outer deadline ignored')
        assert time.monotonic()-started < .5
        assert observer.events[0]['result'] == 'OUTER_EARLIER'
    assert signal.getsignal(signal.SIGALRM) != handler


@pytest.mark.parametrize('inherited_exit_handler', [False, True])
def test_terminated_observer_releases_real_kernel_lock(tmp_path, inherited_exit_handler):
    with serialized(tmp_path):
        pass
    context = multiprocessing.get_context('fork')
    parent, child = context.Pipe()

    def observe():
        parent.close()
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        with ProjectionObservation(time.monotonic()+5).locked(tmp_path, 'test.termination'):
            child.send('observing')
            child.recv()

    process = context.Process(target=observe)
    previous = signal.getsignal(signal.SIGTERM)
    try:
        signal.signal(signal.SIGTERM, (lambda *arguments: os._exit(0)) if inherited_exit_handler else signal.SIG_DFL)
        process.start()
    finally:
        signal.signal(signal.SIGTERM, previous)
    child.close()
    try:
        assert parent.poll(2) and parent.recv() == 'observing'
        with pytest.raises(ValueError, match='INITIAL_CONTROLLER_BUSY'):
            with serialized(tmp_path):
                pytest.fail('observer must hold exclusive lock')
    finally:
        process.terminate()
        process.join(2)
        assert process.exitcode == -signal.SIGTERM
        process.close()
        parent.close()
    with serialized(tmp_path):
        pass


def test_fifo_lock_and_replacement_after_acquisition_are_refused(tmp_path):
    lock = tmp_path/'controller.lock'
    os.mkfifo(lock,0o600)
    with pytest.raises(ValueError, match='INITIAL_CONTROL_OWNER'):
        with ProjectionObservation(time.monotonic()+1).locked(tmp_path, 'test.type'):
            pytest.fail('fifo accepted')
    lock.unlink()
    with serialized(tmp_path):
        pass
    with pytest.raises(ValueError, match='INITIAL_OBSERVER_LOCK_CHANGED'):
        with ProjectionObservation(time.monotonic()+1).locked(tmp_path, 'test.replaced'):
            lock.unlink()
            lock.touch(mode=0o600)


from tests.test_initial_support_application import application, observation
from tests.test_initial_support_projections import existing, document, peer
from tests.test_paid_beta import registry


@pytest.fixture
def route(application, existing, registry, tmp_path, monkeypatch):
    from control import application_installed_readback as reader
    from control.application_installed import Driver
    from control.friends.chat import ChatAccess
    from control.friends.subscription_events import read as read_feed
    from scripts.control_ha_initial_application import ApplicationSystem
    from scripts.control_ha_support_replace import CANDIDATE

    source = application
    plan = source.plan
    plan.update(schema=SCHEMA, boot='boot-a', root=str(source.base.parent/plan['operation']))
    Path(plan['root']).mkdir(mode=0o700)
    control = tmp_path/'control'
    control.mkdir(mode=0o700)
    (control/plan['operation']).mkdir(mode=0o700)
    plan['configuration']['control'] = str(control)
    save(Path(plan['root'])/'plan.json', plan)
    save(Path(plan['root'])/'complete.json', {'immutable': True})
    save(source.base.parent/'active.json', {name: plan['operation'] for name in plan['resources']})
    process_file = tmp_path/'process.json'
    boot_file = tmp_path/'boot.json'
    save(boot_file, {'boot': 'boot-a'})
    process = {'pid': 123, 'start': '1', 'boot': plan['boot']}
    save(process_file, process)
    request = dict(witness={'candidate_binding': process}, ticket={'generation': 'current'})
    save(Path(plan['root'])/'request.json', request)
    authority_path = control/plan['operation']/'authority.json'
    save(authority_path, dict(schema=1, binding=process, archive_sha256=CANDIDATE))
    backend = object.__new__(ApplicationSystem)
    backend.registry = source.base.parent
    monkeypatch.setattr(backend, 'boot', lambda: read(boot_file)['boot'])
    monkeypatch.setattr(backend, 'process', lambda *args: read(process_file))
    monkeypatch.setattr(backend, 'ready', lambda *args: True)
    mailbox = dict(ticket=request['ticket'], consumed={'request_sha256': digest(request)}, fence=dict(
        new_link_admission='OPEN_LOCAL_ONLY', opening_invalidated=False, accepted_target_work=0,
        direct_support_writes_closed=True, old_links_excluded=True))
    monkeypatch.setattr(backend, 'mailbox', lambda *args: mailbox)
    monkeypatch.setattr(backend, 'store', lambda *args, **kwargs: observation(existing))
    monkeypatch.setattr(backend, '_validate_inputs', lambda *args: {'store': observation(existing)})
    with source.locked():
        snapshot = document(existing[2], 1, [peer(1)])
        source.synthetic(snapshot, observation(existing))
        existing[1].update(snapshot)
        ChatAccess(registry[0]).initialize()
        feed = read_feed(registry[0].path, b'h'*32, now=int(time.time()))
        source.publish_feed(feed, observation(existing))
        existing[1].notifications.ingest(feed, now=int(time.time()))
        source.verify(observation(existing), source.current_file(), active=True)

    operation = tmp_path/'application'
    operation.mkdir(mode=0o700)
    selected = tmp_path/'selected.json'
    save(selected, {'operation': str(operation)})
    pinned = tmp_path/'pinned.py'
    pinned.write_text('unchanged')
    manifest = tmp_path/'manifest.json'
    save(manifest, dict(sources={str(pinned): reader.digest(pinned)}, persistent=[], runtime='runtime'))
    save(operation/'application-binding.json', dict(schema=1, boot='boot-a',
        manifest_sha256=reader.digest(manifest), capture_lease=None))
    save(operation/'application-complete.json', {'immutable': True})
    save(operation/'installed-automatic-cycles.json', {'previous': {}})
    contract = dict(runtime='runtime', socket='socket', collector_units=[],
                    acceptance=dict(notification_progress={'minimum_position': 0, 'jobs': 0}))
    contract_path = tmp_path/'contract.json'
    save(contract_path, contract)
    driver = object.__new__(Driver)
    driver.legacy = False
    driver.backend, driver.support = backend, plan['configuration']
    driver.plan = dict(socket='socket', publisher={}, plugin_socket='plugin')
    driver.api = SimpleNamespace(get=lambda *args: [{'Id': role} for role in ('postgres','console','publisher')])
    driver.container = lambda role: {'id': role}
    driver.postgres = lambda **kwargs: None
    driver.pages = lambda **kwargs: None
    driver.timer_observer = lambda deadline: SimpleNamespace(recorded=lambda operation: __import__('contextlib').nullcontext(None))
    driver.observe_collectors = lambda *args, **kwargs: {}
    monkeypatch.setattr(reader, 'Driver', lambda *args, **kwargs: driver)
    monkeypatch.setattr(reader, 'load', lambda *args: contract)
    monkeypatch.setattr(reader, 'boot', lambda: read(boot_file)['boot'])
    monkeypatch.setattr(reader, 'selected', lambda *args: Path(read(selected)['operation']))
    monkeypatch.setattr(reader, 'CycleReader', lambda *args, **kwargs: None)
    monkeypatch.setattr(reader, 'Publisher', lambda *args: SimpleNamespace(observe=lambda: {'id':'publisher'}))
    return SimpleNamespace(reader=reader, source=source, backend=backend, driver=driver, plan=plan,
        existing=existing, operation=operation, manifest=manifest, process=process_file, authority=authority_path,
        selected=selected, pinned=pinned, contract=contract_path, boot=boot_file, paid=registry,
        acceptance=contract['acceptance'])


@pytest.mark.parametrize('change', ['refresh', 'epoch', 'selected', 'process', 'authority', 'source',
                                  'request', 'application-selected', 'boot'])
def test_installed_route_one_deadline_and_fresh_final_validation(route, monkeypatch, change):
    original = ProjectionObservation.locked
    calls = []
    complete = Path(route.plan['root'])/'complete.json'
    complete_bytes = complete.read_bytes()
    anchors = observation(route.existing)['records']

    def mutate():
        if change == 'selected':
            save(route.source.base.parent/'active.json', {}, replace=True)
        elif change == 'process':
            save(route.process, {'pid': 456}, replace=True)
        elif change == 'authority':
            save(route.authority, {'invalid': True}, replace=True)
        elif change == 'source':
            route.pinned.write_text('changed')
        elif change == 'request':
            save(Path(route.plan['root'])/'request.json', {'invalid': True}, replace=True)
        elif change == 'application-selected':
            save(route.selected, {'operation': '/other'}, replace=True)
        elif change == 'boot':
            save(route.boot, {'boot': 'boot-b'}, replace=True)
        else:
            source = route.backend.source(route.plan)
            source.select_epoch()
            snapshot = document(route.existing[2], 2, [peer(2)])
            source.synthetic(snapshot, observation(route.existing))
            route.existing[1].update(snapshot)
            source.verify(observation(route.existing), source.current_file(), active=True)
            if change == 'epoch':
                source.rollover(observation(route.existing))

    @contextmanager
    def contested(observer, directory, stage):
        calls.append((stage, observer.deadline, time.monotonic()))
        with holder(directory, mutate if stage == 'application.support-final.after' else None) as (channel, process):
            with monkeypatch.context() as patch:
                seen = release_on_contention(patch, channel)
                with original(observer, directory, stage):
                    assert seen
                    yield
                process.join(1)

    monkeypatch.setattr(ProjectionObservation, 'locked', contested)
    if change in ('refresh', 'epoch'):
        result = route.reader.observe(route.contract, route.manifest, route.operation)
        assert result['result'] == 'INSTALLED_APPLICATION_ACCEPTED'
        assert observation(route.existing)['projections']['support-bindings']['sequence'] == 2
        assert len(observation(route.existing)['projections']['support-threads']) == 2
        if change == 'epoch':
            assert route.backend.source(route.plan).checkpoint['epoch'] == 1
    else:
        reason = dict(selected='INITIAL_SUPERSEDED', process='INITIAL_OBSERVER_INTERVAL_CHANGED',
                      authority='INITIAL_OBSERVER_AUTHORITY', source='APPLICATION_READER_SOURCE_CHANGED',
                      request='INITIAL_OBSERVER_HISTORY_CHANGED',
                      boot='APPLICATION_BOOT_CHANGED',
                      **{'application-selected':'APPLICATION_READER_SELECTED_OPERATION'})[change]
        with pytest.raises(ValueError, match='^'+reason+'$'):
            route.reader.observe(route.contract, route.manifest, route.operation)
    assert [entry[0] for entry in calls] == ['application.support-initial.before',
        'application.support-initial.after', 'application.feed.before', 'application.feed.after',
        'application.support-final.before', 'application.support-final.after']
    assert len({entry[1] for entry in calls}) == 1
    assert complete.read_bytes() == complete_bytes
    for name, sealed in anchors.items():
        if name not in ('support-bindings','support-threads'):
            assert observation(route.existing)['records'][name] == sealed
    assert list(route.source.base.rglob('feed-floor.json'))
    assert list(route.source.base.rglob('feed-observation-*.json'))
    assert list(route.source.base.rglob('observation-*.json'))
    evidence = read(next(route.operation.glob('projection-observer-*.json')))
    assert len(evidence['events']) == 6 and all(event['contention'] for event in evidence['events'])
    assert all(event['holder'] is None for event in evidence['events'])


@pytest.mark.parametrize('applied', [True, False])
def test_feed_progress_while_waiting_then_repeat_without_duplicate_job(route, monkeypatch, applied):
    from control.friends.subscription_events import read as read_feed
    from scripts import control_ha_initial_notifications as notifications
    from tests.test_paid_beta import event

    original = ProjectionObservation.locked
    route.acceptance['notification_progress'] = {'minimum_position': 1, 'jobs': 1}
    complete = Path(route.plan['root'])/'complete.json'
    retained = complete.read_bytes()

    def publish():
        now = int(time.time())
        owner = route.existing[1]
        event(route.paid,event_id='synthetic-payment-01',now=now,period_start=now-10,paid_until=now+3600)
        feed = read_feed(route.paid[0].path,b'h'*32,**owner.notifications.cursor(),now=now)
        source = route.backend.source(route.plan)
        source.publish_feed(feed,observation(route.existing))
        if applied:
            owner.notifications.ingest(feed,now=now)
            owner.notifications.dispatch(now=now)

    @contextmanager
    def contested(observer, directory, stage):
        if stage == 'application.feed.after':
            with holder(directory, publish) as (channel, process):
                with monkeypatch.context() as patch:
                    release_on_contention(patch,channel)
                    with original(observer,directory,stage):
                        yield
                    process.join(1)
        else:
            with original(observer,directory,stage):
                yield

    monkeypatch.setattr(ProjectionObservation,'locked',contested)
    if not applied:
        with pytest.raises(ValueError,match='^APPLICATION_READER_FEED_NOT_APPLIED$'):
            route.reader.observe(route.contract,route.manifest,route.operation)
    else:
        route.reader.observe(route.contract,route.manifest,route.operation)
        before = observation(route.existing)
        monkeypatch.setattr(ProjectionObservation,'locked',original)
        route.reader.observe(route.contract,route.manifest,route.operation)
        after = observation(route.existing)
        assert before == after
        assert after['notifications'][notifications.CURSOR]['position'] == 1
        assert [name for name in after['notifications'] if name.startswith(notifications.PREFIX)] == [
            notifications.PREFIX+'event:synthetic-payment-01']
    assert complete.read_bytes() == retained


def test_installed_route_does_not_reset_deadline_at_final_lock(route, monkeypatch):
    original = ProjectionObservation.locked
    calls = []
    monkeypatch.setattr(route.reader, 'APPLICATION_SECONDS', .5)

    @contextmanager
    def contested(observer, directory, stage):
        calls.append(observer.deadline)
        if len(calls) == 5:
            with holder(directory):
                with original(observer, directory, stage):
                    pytest.fail('late final lock PASS')
        else:
            with original(observer, directory, stage):
                yield

    monkeypatch.setattr(ProjectionObservation, 'locked', contested)
    start = time.monotonic()
    with pytest.raises(ValueError, match='(READER_APPLICATION_DEADLINE|INITIAL_OBSERVER_LOCK_DEADLINE)'):
        route.reader.observe(route.contract, route.manifest, route.operation)
    assert len(calls) == 5 and len(set(calls)) == 1
    assert time.monotonic()-start < 1.5
    with serialized(route.source.base):
        pass


@pytest.mark.parametrize('primary_deadline', [False, True])
def test_observer_export_uses_remaining_application_deadline(route, monkeypatch, primary_deadline):
    monkeypatch.setattr(route.reader, 'APPLICATION_SECONDS', .15)
    monkeypatch.setattr(ProjectionObservation, 'persist', lambda *args: signal.pause())
    if primary_deadline:
        monkeypatch.setattr(route.driver, 'pages', lambda *args, **kwargs: signal.pause())
    started = time.monotonic()
    with pytest.raises(ValueError) as error:
        route.reader.observe(route.contract, route.manifest, route.operation)
    assert error.value.args == ('READER_APPLICATION_DEADLINE',)
    assert time.monotonic()-started < .8
    notes = getattr(error.value, '__notes__', [])
    if primary_deadline:
        assert len(notes) == 1
    if notes:
        note, = notes
        assert note.startswith('APPLICATION_READER_OBSERVATION_EXPORT_FAILED ')
        assert len(note) < 16384
        events = json.loads(note.split(' ', 1)[1])
        assert events and all(event['lock_identity'] for event in events)


def test_failed_export_keeps_primary_refusal_and_bounded_safe_diagnostics(route, monkeypatch):
    def refuse(*args, **kwargs):
        raise ValueError('PRIMARY_APPLICATION_REFUSAL')

    def fail(*args):
        raise OSError('private diagnostic must not be exported')

    monkeypatch.setattr(route.driver, 'pages', refuse)
    monkeypatch.setattr(ProjectionObservation, 'persist', fail)
    with pytest.raises(ValueError, match='PRIMARY_APPLICATION_REFUSAL') as error:
        route.reader.observe(route.contract, route.manifest, route.operation)
    note, = error.value.__notes__
    assert note.startswith('APPLICATION_READER_OBSERVATION_EXPORT_FAILED ')
    assert len(note) < 16384 and 'private diagnostic' not in note
    events = json.loads(note.split(' ', 1)[1])
    assert len(events) == 4 and all(event['lock_identity'] for event in events)
