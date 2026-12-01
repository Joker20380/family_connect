from contextlib import contextmanager
import multiprocessing
import os
from pathlib import Path
import time

import pytest

from scripts.control_ha_initial import read
from scripts.control_ha_initial_observer import ProjectionObservation
from scripts.control_ha_initial_admission import admitted, Queue, process_deadline
from scripts.control_ha_initial import serialized
from tests.test_initial_support_application import application
from tests.test_initial_support_observer import route
from tests.test_initial_support_projections import existing
from tests.test_paid_beta import registry


def test_uncoordinated_reader_first_real_mutation_refusal(route):
    context = multiprocessing.get_context('fork')
    parent, child = context.Pipe()
    complete = Path(route.plan['root'], 'complete.json').read_bytes()

    def collect():
        parent.close()
        child.send('started')
        assert child.recv() == 'reader-locked'
        try:
            route.backend.refresh(route.plan)
        except ValueError as error:
            child.send(dict(reason=str(error), at=time.monotonic()))
        else:
            child.send(dict(reason='UNEXPECTED_PUBLICATION'))

    process = context.Process(target=collect)
    process.start()
    child.close()
    try:
        assert parent.poll(5) and parent.recv() == 'started'
        observer = ProjectionObservation(time.monotonic()+5)
        with observer.locked(route.source.base, 'application.support-initial.after'):
            parent.send('reader-locked')
            assert parent.poll(2)
            failure = parent.recv()
            assert failure['reason'] == 'INITIAL_CONTROLLER_BUSY'
        process.join(2)
        assert process.exitcode == 0
        assert Path(route.plan['root'], 'complete.json').read_bytes() == complete
        print('READER_FIRST_BASELINE', dict(failure=failure, events=observer.events,
              real_kernel_flock=True, systemd=False, historical_holder_identified=False))
    finally:
        if process.is_alive():
            process.terminate()
        process.join(2)
        assert not process.is_alive()
        process.close()
        parent.close()


def participant(directory, channel, seconds=5):
    original = Queue.pause
    notified = []

    def pause(self):
        if not notified:
            channel.send(('waiting', time.monotonic()))
            notified.append(True)
        original(self)

    Queue.pause = pause
    event = {}
    try:
        with admitted(directory, time.monotonic()+seconds, event):
            channel.send(('acquired', time.monotonic()))
            assert channel.poll(seconds) and channel.recv() == 'release'
    except ValueError as error:
        channel.send(('refused', str(error)))
    finally:
        channel.send(('ended', event))
        channel.close()


@contextmanager
def launched(directory, seconds=5):
    context = multiprocessing.get_context('spawn')
    parent, child = context.Pipe()
    process = context.Process(target=participant, args=(str(directory), child, seconds))
    process.start()
    child.close()
    try:
        yield parent, process
    finally:
        if process.is_alive():
            process.terminate()
        process.join(3)
        assert not process.is_alive()
        process.close()
        parent.close()


def receive(channel, kind):
    assert channel.poll(5), kind
    value = channel.recv()
    assert value[0] == kind, value
    return value[1]


def test_fifo_prevents_new_readers_overtaking_waiting_collector(tmp_path):
    with launched(tmp_path) as (collector, unused):
        receive(collector, 'acquired')
        with launched(tmp_path) as (observer, unused2):
            receive(observer, 'waiting')
            with launched(tmp_path) as (later, unused3):
                receive(later, 'waiting')
                collector.send('release')
                receive(collector, 'ended')
                receive(observer, 'acquired')
                assert not later.poll(.05)
                observer.send('release')
                receive(observer, 'ended')
                receive(later, 'acquired')
                later.send('release')
                assert receive(later, 'ended')['contention']
    assert not list((tmp_path/'automatic-admission').glob('ticket-*'))


def test_ticket_retirement_does_not_unlink_during_another_scanners_mutex(tmp_path):
    with launched(tmp_path) as (channel, process):
        receive(channel, 'acquired')
        queue = Queue(tmp_path, time.monotonic()+3)
        with queue.mutex():
            ticket = next(queue.root.glob('ticket-*'))
            descriptor = os.open(ticket, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                original = os.fstat(descriptor)
                channel.send('release')
                receive(channel, 'ended')
                current = os.fstat(descriptor)
                assert current.st_nlink == original.st_nlink == 1
                assert ticket.exists()
                assert queue.live() == []
            finally:
                os.close(descriptor)
        process.join(2)
        assert process.exitcode == 0
    assert not list((tmp_path/'automatic-admission').glob('ticket-*'))


def test_nonblocking_retirement_does_not_relax_ticket_link_validation(tmp_path):
    with launched(tmp_path) as (channel, process):
        receive(channel, 'acquired')
        queue = Queue(tmp_path, time.monotonic()+3)
        ticket = next(queue.root.glob('ticket-*'))
        extra = tmp_path/'foreign-link'
        os.link(ticket, extra)
        try:
            with queue.mutex(), pytest.raises(ValueError, match='INITIAL_CONTROL_FILE'):
                queue.live()
        finally:
            extra.unlink()
        channel.send('release')
        receive(channel, 'ended')
        process.join(2)
        assert process.exitcode == 0


def test_reader_then_collector_waits_before_registry_and_source(tmp_path):
    source = tmp_path/'source'
    source.mkdir(mode=0o700)
    with serialized(source):
        pass
    observer = ProjectionObservation(time.monotonic()+6)
    with observer.locked(source, 'application.feed.after'):
        with launched(source) as (channel, process):
            receive(channel, 'waiting')
            with serialized(tmp_path):
                pass
            with pytest.raises(ValueError, match='INITIAL_CONTROLLER_BUSY'):
                with serialized(source):
                    pytest.fail('manual mutation must not join admission')
            process.terminate()
            process.join(2)
    with admitted(source, time.monotonic()+1, {}):
        with serialized(source):
            pass


def test_queue_budget_is_not_reset_and_no_late_pass(tmp_path):
    with admitted(tmp_path, time.monotonic()+5, {}):
        with launched(tmp_path, .15) as (channel, process):
            receive(channel, 'waiting')
            assert receive(channel, 'refused') == 'INITIAL_AUTOMATIC_ADMISSION_DEADLINE'
            event = receive(channel, 'ended')
            assert 'acquired_monotonic' not in event
            assert event['ended_monotonic']-event['started_monotonic'] < .5
            process.join(2)
            assert process.exitcode == 0
    with pytest.raises(ValueError, match='INITIAL_AUTOMATIC_ADMISSION_DEADLINE'):
        with admitted(tmp_path, time.monotonic()-.01, {}):
            pytest.fail('expired admission')


def test_dead_holder_is_reaped_without_pid_inference(tmp_path):
    with launched(tmp_path) as (channel, process):
        receive(channel, 'acquired')
        process.kill()
        process.join(2)
        assert len(list((tmp_path/'automatic-admission').glob('ticket-*'))) == 1
    with admitted(tmp_path, time.monotonic()+1, {}):
        assert len(list((tmp_path/'automatic-admission').glob('ticket-*'))) == 1
    assert not list((tmp_path/'automatic-admission').glob('ticket-*'))


def test_ticket_replacement_during_wait_is_not_same_lock(tmp_path):
    event = {}
    with admitted(tmp_path, time.monotonic()+5, event):
        with launched(tmp_path) as (channel, process):
            receive(channel, 'waiting')
            own = tmp_path/'automatic-admission'/event['ticket']
            waiting = next(path for path in own.parent.glob('ticket-*') if path != own)
            waiting.rename(waiting.with_suffix('.retained'))
            waiting.touch(mode=0o600)
            assert receive(channel, 'refused') == 'INITIAL_ADMISSION_LOCK_CHANGED'
            receive(channel, 'ended')
            process.join(2)


def test_collector_deadline_starts_at_process_not_admission():
    assert process_deadline() <= time.monotonic()+25


def test_process_budget_converts_boottime_to_monotonic(monkeypatch):
    fields = ['0']*20
    fields[19] = str(1000*os.sysconf('SC_CLK_TCK'))
    monkeypatch.setattr(Path,'read_text',lambda *args,**kwargs:'123 (python) '+' '.join(fields))
    monkeypatch.setattr(time,'clock_gettime',lambda clock:1003)
    monkeypatch.setattr(time,'monotonic',lambda:3)
    assert process_deadline() == 25


def test_exit_between_ticket_listing_and_open_is_completion(tmp_path, monkeypatch):
    with launched(tmp_path) as (channel, process):
        receive(channel, 'acquired')
        queue = Queue(tmp_path,time.monotonic()+3)
        original = os.open
        released = []
        def opened(path, flags, *args, **kwargs):
            if Path(path).name.startswith('ticket-') and not released:
                released.append(True)
                channel.send('release')
                receive(channel,'ended')
            return original(path,flags,*args,**kwargs)
        monkeypatch.setattr(os,'open',opened)
        with queue.mutex():
            assert queue.live() == []
        assert released
        process.join(2)
        assert process.exitcode == 0


def test_automatic_does_not_wait_for_competing_mutation_controller(route, monkeypatch):
    from scripts.control_ha_initial import save
    configuration = route.backend.registry/'automatic.json'
    save(configuration,route.plan['configuration'])
    with serialized(route.source.base):
        pass
    monkeypatch.setenv('INVOCATION_ID','b'*32)
    context = multiprocessing.get_context('fork')
    parent,child = context.Pipe()
    def automatic():
        parent.close()
        assert child.recv() == 'mutator-locked'
        began = time.monotonic()
        try:
            route.backend.automatic('bindings',configuration,began+5)
        except ValueError as error:
            child.send((str(error),time.monotonic()-began))
        else:
            child.send(('UNEXPECTED_SUCCESS',0))
    process = context.Process(target=automatic)
    process.start()
    child.close()
    try:
        with serialized(route.backend.registry):
            parent.send('mutator-locked')
            assert parent.poll(2)
            reason,elapsed = parent.recv()
            assert reason == 'INITIAL_CONTROLLER_BUSY' and elapsed < 1
        process.join(2)
        assert process.exitcode == 0
    finally:
        if process.is_alive():
            process.terminate()
        process.join(2)
        process.close()
        parent.close()


@pytest.mark.parametrize('change,reason',[
    ('selected','INITIAL_SUPERSEDED'),('process','INITIAL_OBSERVER_INTERVAL_CHANGED'),
    ('boot','APPLICATION_BOOT_CHANGED'),('authority','INITIAL_OBSERVER_AUTHORITY'),
    ('lock','INITIAL_AUTOMATIC_LOCK_CHANGED')])
def test_automatic_rechecks_bindings_after_wait_before_mutation(route, monkeypatch, change, reason):
    from scripts.control_ha_initial import save
    configuration = route.source.base.parent/'automatic-config.json'
    save(configuration,route.plan['configuration'])
    with serialized(route.source.base):
        pass
    effects = route.source.base.parent/'unexpected-effect'
    monkeypatch.setattr(route.backend,'refresh',lambda plan:effects.touch())
    monkeypatch.setenv('INVOCATION_ID','a'*32)
    context = multiprocessing.get_context('fork')
    parent,child = context.Pipe()

    def automatic():
        parent.close()
        assert child.recv() == 'start'
        original = Queue.pause
        notified = []
        def pause(self):
            if not notified:
                child.send('waiting')
                notified.append(True)
            original(self)
        Queue.pause = pause
        try:
            route.backend.automatic('bindings',configuration,time.monotonic()+5)
        except ValueError as error:
            child.send(str(error))
        else:
            child.send('UNEXPECTED_SUCCESS')

    process = context.Process(target=automatic)
    process.start()
    child.close()
    try:
        with admitted(route.source.base,time.monotonic()+5,{}):
            parent.send('start')
            assert parent.poll(3) and parent.recv() == 'waiting'
            if change == 'selected':
                save(route.backend.registry/'active.json',{},replace=True)
            elif change == 'process':
                save(route.process,dict(read(route.process),pid=456),replace=True)
            elif change == 'boot':
                save(route.process.parent/'boot.json',{'boot':'next'},replace=True)
            elif change == 'authority':
                authority = route.backend.control(route.plan)/'authority.json'
                save(authority,dict(read(authority),archive_sha256='0'*64),replace=True)
            else:
                lock = route.source.base/'controller.lock'
                lock.rename(lock.with_suffix('.retained'))
                lock.touch(mode=0o600)
        assert parent.poll(3) and parent.recv() == reason
        process.join(2)
        assert process.exitcode == 0 and not effects.exists()
    finally:
        if process.is_alive():
            process.terminate()
        process.join(2)
        process.close()
        parent.close()
