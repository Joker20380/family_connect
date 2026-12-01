from copy import deepcopy
import os
import sqlite3
import time

import pytest

from control import application_legacy_notifications as legacy
from provisioning.subscription_notifications import Notifications
from tests.test_initial_support_projections import existing, document, peer


def capture(existing):
    store, owner, public, key = existing
    return legacy.snapshot(dict(uid=os.getuid(), new_argv=['--store', str(key.parent/'store'),
        '--key', str(key), '--sender-public', public]))


def test_snapshot_closes_its_connection_before_return(existing, monkeypatch):
    original = sqlite3.connect
    connections = []
    def retained(*args, **kwargs):
        connection = original(*args, **kwargs)
        connections.append(connection)
        return connection
    monkeypatch.setattr(sqlite3, 'connect', retained)
    capture(existing)
    assert connections
    for connection in connections:
        with pytest.raises(sqlite3.ProgrammingError, match='closed'):
            connection.execute('SELECT 1')


@pytest.fixture
def history(existing):
    store, owner, public, key = existing
    now = int(time.time())
    recipient = peer(1)
    owner.update(document(public, 1, [recipient]))
    subscription = dict(device=recipient['device'], pseudonym=recipient['pseudonym'], public=recipient['public'],
        version=1, state='active', paid_until=now+3600, grace_until=None, last_event_id=None,
        device_revoked=False, invited=True, support_sender=public)
    baseline = dict(schema=1, cursor=-1, anchor=None, position=0, position_hash='a'*64, highwater=0,
        baseline_count=0, observed_at=now, expires_at=now+110, subscriptions=[subscription], events=[])
    owner.notifications.ingest(baseline, now=now)
    event = dict(result='APPLIED', event_id='isolated-payment', event_type='payment', device=recipient['device'],
        version=2, occurred_at=now, position=1, prior=None, period_start=now, paid_until=now+7200, grace_until=None)
    feed = dict(baseline, cursor=0, anchor='a'*64, position=1, position_hash='b'*64, highwater=1, events=[event])
    owner.notifications.ingest(feed, now=now)
    owner.notifications.dispatch(now=now)
    assert owner.notifications.jobs()[0]['message_id'] is not None
    assert owner.notifications.jobs()[0]['public'] == recipient['public']
    anchor = capture(existing)
    yield existing, anchor, feed, now


def test_real_known_public_job_payload_cursor_and_repeat(history):
    existing, anchor, feed, now = history
    store, owner, public, key = existing
    original = deepcopy(owner.notifications.jobs())
    repeated = dict(feed, cursor=1, anchor='b'*64, events=[])
    records = [dict(sequence=0, kind='notifications', document=repeated, collected_at=now)]
    owner.notifications.ingest(repeated, now=now)
    owner.notifications.dispatch(now=now)
    current = capture(existing)
    assert legacy.verify(anchor, current, records, now=now)['jobs'] == 1
    assert owner.notifications.jobs()[0]['message_id'] == original[0]['message_id']
    owner.notifications = Notifications(owner)
    owner.notifications.dispatch(now=now)
    assert legacy.verify(anchor, capture(existing), records, now=now)['jobs'] == 1


@pytest.mark.parametrize('fault', ['delete', 'extra', 'expiry', 'payload', 'request', 'cursor', 'message', 'pin', 'revocation'])
def test_legacy_history_rejects_unwitnessed_changes(history, fault):
    existing, anchor, feed, now = history
    current = deepcopy(anchor)
    job = next(value for name, value in current['values'].items() if name.startswith(legacy.PREFIX))
    name = legacy.PREFIX+job['key']
    if fault == 'delete':
        del current['values'][name]
    elif fault == 'extra':
        current['values'][name+'-copy'] = deepcopy(job)
    elif fault == 'expiry':
        job['expires_at'] += 1
    elif fault == 'payload':
        job['text'] = 'changed'
    elif fault == 'request':
        job['request_id'] = 'changed'
    elif fault == 'cursor':
        current['values']['subscription-cursor']['position'] = 0
    elif fault == 'message':
        job['message_id'] = 'changed'
    elif fault == 'pin':
        current['values']['support-threads'][job['pseudonym']]['public'] = '0'*128
    else:
        current['values']['support-threads'][job['pseudonym']]['blocked'] = 'revoked'
    with pytest.raises(ValueError, match='LEGACY_'):
        legacy.verify(anchor, current, [], now=now)


def test_blocked_and_expired_jobs_are_not_promoted_to_delivered(history):
    existing, anchor, feed, now = history
    store, owner, public, key = existing
    unknown = dict(feed['subscriptions'][0], device='2'*32, pseudonym='2'*64, public=None)
    owner.notifications.create('isolated-blocked', unknown, {'kind': 'fixture'}, 'never sent', now)
    owner.notifications.dispatch(now=now)
    blocked = capture(existing)
    job = next(job for job in owner.notifications.jobs() if job['key'] == 'isolated-blocked')
    assert job['status'] == 'blocked' and job['message_id'] is None
    assert legacy.verify(blocked, capture(existing), [], now=now)['jobs'] == 2
    owner.notifications.dispatch(now=now+7*86400)
    expired = capture(existing)
    assert legacy.verify(blocked, expired, [], now=now+7*86400)['jobs'] == 2
    changed = deepcopy(expired)
    changed['values'][legacy.PREFIX+'isolated-blocked']['status'] = 'blocked'
    with pytest.raises(ValueError, match='TERMINAL_ROLLBACK'):
        legacy.verify(expired, changed, [], now=now+7*86400)
