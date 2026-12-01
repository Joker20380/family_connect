"""Witness-bound live observation; IPC never holds the collector's source lock."""
from contextlib import contextmanager
from pathlib import Path
import time

from control.publisher_deadline import bounded
from scripts.control_ha_initial import Initial, digest, read, require
from scripts.control_ha_support_replace import CANDIDATE
from scripts import control_ha_initial_projections as projections


def bindings(backend, plan, request):
    controller = Initial(backend.registry, backend)
    controller.selected(plan)
    require(controller.plan(plan['operation']) == plan, 'INITIAL_OBSERVER_HISTORY_CHANGED')
    require(plan['boot'] == backend.boot(), 'APPLICATION_BOOT_CHANGED')
    require(read(Path(plan['root'])/'request.json') == request, 'INITIAL_OBSERVER_HISTORY_CHANGED')
    process = backend.process(plan)
    require(process == request['witness']['candidate_binding'], 'INITIAL_OBSERVER_INTERVAL_CHANGED')
    authority = read(backend.control(plan)/'authority.json')
    require(authority == dict(schema=1, binding=process, archive_sha256=CANDIDATE), 'INITIAL_OBSERVER_AUTHORITY')
    observed = backend.mailbox(plan)
    require(observed['ticket'] == request['ticket'] and observed['consumed']['request_sha256'] == digest(request),
            'INITIAL_OBSERVER_ADMISSION')
    fence = observed['fence']
    require(fence['new_link_admission'] == 'OPEN_LOCAL_ONLY' and not fence['opening_invalidated'] and
            fence['accepted_target_work'] == 0 and fence['direct_support_writes_closed'] and
            fence['old_links_excluded'], 'INITIAL_OBSERVER_MAILBOX_NOT_NORMAL')
    return dict(result='INITIAL_SUPPORT_READBACK', process=process, authority_sha256=digest(authority),
                ticket_sha256=digest(request['ticket']), request_sha256=digest(request), capture_permitted=False)


def sample(backend, plan, source, observer, stage):
    before = source.current_file(), source.feed_file()
    current = backend._validate_inputs(plan)['store']
    after = source.current_file(), source.feed_file()
    require(before == after, 'APPLICATION_SOURCE_FILE_CHANGED')
    event = dict(stage=stage, classification='unknown', binding=digest(source.binding),
                 epoch=source.checkpoint['epoch'] if source.checkpoint else 0,
                 history=None, publication=None, sequence=None, applied_sequence=None,
                 floors=digest({path.name: digest(read(path)) for pattern in
                     ('observation-*.json', 'reconciliation-floor-*.json') for path in source.root.glob(pattern)}))
    try:
        source.audit()
        expected = source.verify(current, after[0])
        require(after[0] is not None, 'INITIAL_PROJECTION_FILE_MISSING')
        document = after[0]['document']
        projections.snapshot(document, source.config['public'], now=time.time())
        event.update(history=digest(source.publications()), publication=digest(document),
                     sequence=document['sequence'],
                     applied_sequence=current['projections'].get('support-bindings', {}).get('sequence'),
                     classification='applied' if current['projections'] == expected else 'exact-pending')
        return current, after[0], event
    finally:
        observer.state(event)


@contextmanager
def observe(backend, plan, request, observer, stage):
    stable = None
    retained = {}
    sequence = 0
    with bounded(observer.deadline, 'INITIAL_OBSERVER_LOCK_DEADLINE'):
        while True:
            with backend.source(plan).locked(observer=observer, stage=stage+'.before') as source:
                current_binding = bindings(backend, plan, request)
                require(stable is None or stable == current_binding, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
                stable = current_binding
                current, document, before = sample(backend, plan, source, observer, stage+'.before')
                require(all(read(path) == record for path, record in retained.items()), 'INITIAL_OBSERVER_HISTORY_CHANGED')
                require(before['applied_sequence'] >= sequence, 'INITIAL_ACCEPTED_PROJECTION_ROLLBACK')
                sequence = before['applied_sequence']
                retained = {path: read(path) for path in source.root.glob('publication-*.json')}
                retained.update({path: read(path) for path in source.base.glob('checkpoint-*.json')})
            with bounded(observer.deadline, 'INITIAL_OBSERVER_LOCK_DEADLINE', limit=10):
                require(backend.ready(plan, stable['process']), 'INITIAL_OBSERVER_PROCESS')
            with backend.source(plan).locked(observer=observer, stage=stage+'.after') as source:
                require(bindings(backend, plan, request) == stable, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
                require(all(read(path) == record for path, record in retained.items()), 'INITIAL_OBSERVER_HISTORY_CHANGED')
                current, document, after = sample(backend, plan, source, observer, stage+'.after')
                require(after['applied_sequence'] >= sequence, 'INITIAL_ACCEPTED_PROJECTION_ROLLBACK')
                if after['classification'] == 'exact-pending':
                    require(after['sequence'] > before['sequence'], 'INITIAL_OBSERVER_REFRESH_NOT_APPLIED')
                    continue
                source.verify(current, document, active=True)
                require(bindings(backend, plan, request) == stable, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
                observer.remaining()
                yield source, current, stable
                require(bindings(backend, plan, request) == stable, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
                observer.remaining()
                return
