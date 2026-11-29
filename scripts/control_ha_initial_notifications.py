"""Read-only, source-witnessed undelivered notification progress for installed admission."""
from copy import deepcopy
import uuid

from provisioning.subscription_notifications import render
from scripts.control_ha_initial import require
from scripts.control_ha_initial_projections import hexadecimal

CONTRACT = 'fc-existing-notifications-undelivered-v1'
BASELINE = 'subscription-baseline'
CURSOR = 'subscription-cursor'
PREFIX = 'subscription-job:'


def member(name):
    return name in (BASELINE, CURSOR) or name.startswith(PREFIX)


def integer(value, minimum=0):
    return type(value) is int and minimum <= value <= 2**53-1


def validate_feed(feed, *, collected_at):
    require(type(feed) is dict and set(feed) == {
        'schema', 'cursor', 'anchor', 'position', 'position_hash', 'highwater', 'baseline_count',
        'observed_at', 'expires_at', 'events', 'subscriptions'}, 'APPLICATION_FEED_SCHEMA')
    require(type(feed['schema']) is int and feed['schema'] == 1 and integer(feed['cursor'], -1) and
            all(integer(feed[name]) for name in ('position', 'highwater', 'baseline_count', 'observed_at', 'expires_at')) and
            feed['cursor'] <= feed['position'] <= feed['highwater'] and
            hexadecimal(feed['position_hash'], 64) and
            (feed['anchor'] is None if feed['cursor'] == -1 else hexadecimal(feed['anchor'], 64)),
            'APPLICATION_FEED_POSITION')
    require(collected_at-120 <= feed['observed_at'] <= collected_at+1 and
            collected_at < feed['expires_at'] <= collected_at+120, 'APPLICATION_FEED_EXPIRED')
    require(type(feed['subscriptions']) is list and len(feed['subscriptions']) <= 10 and
            type(feed['events']) is list and len(feed['events']) <= 128, 'APPLICATION_FEED_LIMIT')
    subscriptions = {}
    pseudonyms = set()
    for item in feed['subscriptions']:
        require(type(item) is dict and hexadecimal(item.get('device'), 32) and
                hexadecimal(item.get('pseudonym'), 64) and item['device'] not in subscriptions and
                item['pseudonym'] not in pseudonyms, 'APPLICATION_FEED_IDENTITY')
        require(item.get('public') is None and item.get('state') in ('active', 'trial') and
                integer(item.get('paid_until')) and item['paid_until'] > feed['expires_at'] and
                item.get('grace_until') is None, 'APPLICATION_UNDELIVERED_SCOPE')
        subscriptions[item['device']] = item
        pseudonyms.add(item['pseudonym'])
    position = feed['cursor']
    events = set()
    for event in feed['events']:
        require(type(event) is dict and event.get('result') == 'APPLIED' and
                event.get('event_type') in ('payment', 'grace', 'revoke') and
                event.get('device') in subscriptions and integer(event.get('position'), 1) and
                position < event['position'] <= feed['position'] and
                integer(event.get('version'), 1) and integer(event.get('occurred_at')) and
                type(event.get('event_id')) is str and 1 <= len(event['event_id']) <= 128 and
                event['event_id'] not in events, 'APPLICATION_FEED_EVENT')
        events.add(event['event_id'])
        position = event['position']
        try:
            text = render(event)
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError('APPLICATION_FEED_EVENT') from None
        require(len(text.encode()) <= 4096, 'APPLICATION_FEED_EVENT_SIZE')
    require(not feed['events'] if feed['cursor'] == -1 else position == feed['position'],
            'APPLICATION_FEED_ORDER')
    return subscriptions


def advance(prior, feed, *, collected_at):
    subscriptions = validate_feed(feed, collected_at=collected_at)
    cursor = prior.get(CURSOR)
    expected = (cursor['position'], cursor['position_hash']) if cursor else (-1, None)
    require((feed['cursor'], feed['anchor']) == expected, 'APPLICATION_FEED_ANCHOR')
    require(cursor is None or feed['highwater'] >= cursor['highwater'], 'APPLICATION_FEED_HIGHWATER')
    result = deepcopy(prior)
    if cursor is None:
        require(not prior, 'APPLICATION_NOTIFICATION_BASELINE_SCOPE')
        result[BASELINE] = dict(position=feed['position'], position_hash=feed['position_hash'],
            excluded_events=feed['baseline_count'], observed_at=feed['observed_at'], status='baseline_excluded')
    for event in feed['events']:
        key = 'event:'+event['event_id']
        item = subscriptions[event['device']]
        job = dict(key=key, request_id=str(uuid.uuid5(uuid.NAMESPACE_URL, 'fc-subscription:'+key)),
            device=item['device'], pseudonym=item['pseudonym'], public=None,
            source=dict(kind='event', event_id=event['event_id'], event_type=event['event_type'],
                        version=event['version'], occurred_at=event['occurred_at']),
            events=[event['event_id']],
            text=render(event)+' Это сообщение о зафиксированной операции. Текущее состояние — в «Подписка и доступ» после Refresh.',
            created_at=feed['observed_at'], expires_at=feed['observed_at']+7*86400,
            expected=None, message_id=None, status='saved', reason=None, attempt=0, retry_at=0)
        require(PREFIX+key not in result, 'APPLICATION_FEED_EVENT_REUSED')
        result[PREFIX+key] = job
    result[CURSOR] = dict(position=feed['position'], position_hash=feed['position_hash'], highwater=feed['highwater'])
    return result


def canonical(records, *, now, feeds=None):
    require(type(records) is dict and len(records) <= 1000, 'APPLICATION_NOTIFICATION_LIMIT')
    result = deepcopy(records)
    for name, job in result.items():
        require(member(name), 'APPLICATION_NOTIFICATION_RECORD')
        if not name.startswith(PREFIX):
            continue
        require(type(job) is dict and job.get('message_id') is None and job.get('public') is None and
                type(job.get('expires_at')) is int, 'APPLICATION_UNDELIVERED_SCOPE')
        state = (job.get('status'), job.get('reason'))
        reasons = {'source_unavailable'}
        if feeds is None:
            reasons.update(('identity_missing_at_capture','source_catching_up','subscription_missing'))
        else:
            cursor = records.get(CURSOR)
            for feed in feeds:
                if cursor is None or (feed['position'],feed['position_hash'],feed['highwater']) != (
                        cursor['position'],cursor['position_hash'],cursor['highwater']):
                    continue
                reasons.add('source_catching_up' if feed['position'] != feed['highwater'] else
                            'identity_missing_at_capture' if any(item['device'] == job['device'] for item in feed['subscriptions'])
                            else 'subscription_missing')
        require(state == ('saved',None) or state[0] == 'blocked' and state[1] in reasons or
                state == ('expired', 'notification_ttl') and now >= job['expires_at'],
                'APPLICATION_NOTIFICATION_STATUS')
        job['status'], job['reason'] = 'saved', None
    return result


def verify(anchor, current, publications, *, now, context=None):
    expected = deepcopy(anchor)
    pending = None
    for publication in publications:
        require(publication['accepted_before'] == expected, 'APPLICATION_NOTIFICATION_HISTORY')
        pending = expected
        expected = advance(expected, publication['feed'], collected_at=publication['collected_at'])
    observed = canonical(current, now=now,feeds=([context] if context else [])+
                         [publication['feed'] for publication in publications])
    require(observed == expected or pending is not None and observed == pending,
            'APPLICATION_NOTIFICATION_UNWITNESSED_CHANGE')
    return expected
