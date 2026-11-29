from copy import deepcopy
import time

import pytest

from control.friends.subscription_events import read as read_feed
from control.friends.chat import ChatAccess
from provisioning.subscription_notifications import Notifications
from scripts import control_ha_initial_notifications as semantic
from tests.test_initial_support_projections import existing
from tests.test_paid_beta import registry, event


def records(store):
    return {name: store._get(name) for name, in store._db.execute('SELECT id FROM records') if semantic.member(name)}


@pytest.fixture
def progress(existing, registry):
    store, owner, public, key = existing
    now = int(time.time())
    ChatAccess(registry[0]).initialize()
    baseline = read_feed(registry[0].path, b'h'*32, now=now)
    first = dict(feed=baseline, collected_at=now, accepted_before={})
    owner.notifications.ingest(baseline, now=now)
    expected = semantic.advance({}, baseline, collected_at=now)
    assert records(store) == expected
    event(registry, event_id='synthetic-payment-01', now=now, period_start=now-10, paid_until=now+3600)
    feed = read_feed(registry[0].path, b'h'*32, **owner.notifications.cursor(), now=now)
    second = dict(feed=feed, collected_at=now, accepted_before=expected)
    return store, owner, now, [first, second]


def test_actual_feed_worker_durable_job_repeat_and_worker_restart(progress):
    store, owner, now, history = progress
    feed = history[-1]['feed']
    immutable = {name: sealed for name, sealed in store._db.execute('SELECT id,sealed FROM records')
                 if not semantic.member(name)}
    owner.notifications.ingest(feed, now=now)
    owner.notifications.dispatch(now=now)
    expected = semantic.verify({}, records(store), history, now=now)
    jobs = owner.notifications.jobs()
    assert len(jobs) == 1 and jobs[0]['status'] == 'blocked'
    assert jobs[0]['reason'] == 'identity_missing_at_capture' and jobs[0]['message_id'] is None
    cursor = owner.notifications.cursor()
    owner.notifications = Notifications(owner)
    owner.notifications.dispatch(now=now)
    semantic.verify({}, records(store), history, now=now)
    next_feed = dict(feed, cursor=cursor['cursor'], anchor=cursor['anchor'], events=[])
    owner.notifications.ingest(next_feed, now=now)
    owner.notifications.dispatch(now=now)
    history.append(dict(feed=next_feed, collected_at=now, accepted_before=expected))
    semantic.verify({}, records(store), history, now=now)
    assert len(owner.notifications.jobs()) == 1 and owner.notifications.cursor() == cursor
    assert {name: sealed for name, sealed in store._db.execute('SELECT id,sealed FROM records')
            if not semantic.member(name)} == immutable


@pytest.mark.parametrize('fault', ['cursor', 'job-delete', 'job-text', 'job-request', 'message', 'status', 'reason', 'extra', 'baseline'])
def test_unwitnessed_normal_state_is_refused(progress, fault):
    store, owner, now, history = progress
    owner.notifications.ingest(history[-1]['feed'], now=now)
    current = records(store)
    job_name = next(name for name in current if name.startswith(semantic.PREFIX))
    if fault == 'cursor':
        current[semantic.CURSOR]['position_hash'] = 'f'*64
    elif fault == 'job-delete':
        del current[job_name]
    elif fault == 'job-text':
        current[job_name]['text'] = 'untrusted text'
    elif fault == 'job-request':
        current[job_name]['request_id'] = 'untrusted request'
    elif fault == 'message':
        current[job_name]['message_id'] = 'untrusted message'
    elif fault == 'status':
        current[job_name]['status'] = 'recipient_stored'
    elif fault == 'reason':
        current[job_name].update(status='blocked',reason='source_catching_up')
    elif fault == 'extra':
        current['subscription-unknown'] = {}
    else:
        current[semantic.BASELINE]['excluded_events'] += 1
    with pytest.raises(ValueError, match='APPLICATION_'):
        semantic.verify({}, current, history, now=now)


@pytest.mark.parametrize('fault', ['anchor', 'highwater', 'late', 'order', 'delivery', 'old-event', 'missing'])
def test_source_transition_refusals(progress, fault):
    store, owner, now, history = progress
    witness = deepcopy(history[-1])
    feed = witness['feed']
    if fault == 'anchor':
        feed['anchor'] = 'a'*64
    elif fault == 'highwater':
        feed['highwater'] = -1
    elif fault == 'late':
        witness['collected_at'] = feed['expires_at']
    elif fault == 'order':
        feed['events'][0]['position'] = feed['cursor']
    elif fault == 'delivery':
        feed['subscriptions'][0]['public'] = 'b'*128
    elif fault == 'old-event':
        feed['events'][0]['result'] = 'REJECTED'
    else:
        feed['subscriptions'] = []
    with pytest.raises(ValueError, match='APPLICATION_'):
        semantic.advance(witness['accepted_before'], feed, collected_at=witness['collected_at'])
