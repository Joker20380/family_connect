"""Private read-only replay of real notification ingestion, not undelivered fixtures."""
from contextlib import closing, nullcontext
import hashlib
import json
from pathlib import Path
import sqlite3
import threading
from types import SimpleNamespace
import time

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from messenger import codec
from provisioning.subscription_notifications import Notifications
from provisioning.support_worker import SupportOwner
from scripts import control_ha_initial_inputs as inputs
from scripts import control_ha_initial_projections as projections
from scripts.control_ha_initial import require

PREFIX = 'subscription-job:'
TERMINAL = {'baseline_excluded', 'recipient_stored', 'expired', 'superseded'}
MUTABLE = {'status', 'reason', 'attempt', 'retry_at', 'message_id', 'delivery_status'}


def snapshot(plan, *, quiescent=False):
    arguments = plan['new_argv']
    def option(name):
        require(arguments.count(name) == 1, 'LEGACY_STORE_ARGUMENT')
        return arguments[arguments.index(name)+1]
    result = inputs.store(option('--store'), option('--key'), option('--sender-public'), plan['uid'],
                          quiescent=quiescent, notifications=True)
    cipher = AESGCM(inputs.raw(option('--key'), 32))
    values, hashes = {}, {}
    database = Path(option('--store'))/'history.sqlite'
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True, timeout=1)) as connection, connection:
        connection.execute('PRAGMA query_only=ON')
        connection.execute('BEGIN')
        for name, sealed in connection.execute('SELECT id,sealed FROM records ORDER BY rowid'):
            hashes[name] = hashlib.sha256(sealed).hexdigest()
            values[name] = json.loads(cipher.decrypt(sealed[:12], sealed[12:], b'fc-chat-v1:'+name.encode()))
    require(hashes == result['records'], 'LEGACY_STORE_OBSERVATION_RACE')
    result['values'] = values
    return result


class ReplayStore:
    def __init__(self, values):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(':memory:')
        self._db.execute('CREATE TABLE records (id TEXT PRIMARY KEY, value TEXT NOT NULL)')
        for name, value in values.items():
            self._put(name, value)

    def _get(self, name):
        row = self._db.execute('SELECT value FROM records WHERE id=?', (name,)).fetchone()
        return None if row is None else json.loads(row[0])

    def _put(self, name, value):
        self._db.execute('INSERT INTO records VALUES (?,?) ON CONFLICT(id) DO UPDATE SET value=excluded.value',
                         (name, json.dumps(value)))

    def values(self):
        return {name: json.loads(value) for name, value in self._db.execute('SELECT id,value FROM records')}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def consumption_group(values, records, actual):
    require(len(records) <= 128, 'LEGACY_PUBLICATION_APPLICATION_LIMIT')
    payloads = {canonical({name: value for name, value in record['document'].items()
                          if name not in ('observed_at', 'expires_at')}) for record in records}
    require(len(payloads) == 1, 'LEGACY_PUBLICATION_APPLICATION_UNPROVEN')
    candidates = {}
    for record in records:
        candidate = ReplayStore(values)
        notification = Notifications(SimpleNamespace(store=candidate, capture_gate=SimpleNamespace(operation=nullcontext)))
        try:
            notification.ingest(record['document'], now=record['collected_at'])
            result = candidate.values()
            jobs = {name: value for name, value in result.items() if name.startswith(PREFIX)}
            if all(name in actual and canonical({key: value for key, value in job.items() if key not in MUTABLE}) ==
                   canonical({key: value for key, value in actual[name].items() if key not in MUTABLE})
                   for name, job in jobs.items()) and result.get('subscription-baseline') == actual.get('subscription-baseline'):
                candidates[canonical(record['document'])] = record
        finally:
            candidate._db.close()
    require(len(candidates) == 1, 'LEGACY_PUBLICATION_APPLICATION_UNPROVEN')
    return next(iter(candidates.values()))


def replay(anchor, publications, public, actual):
    store = ReplayStore(anchor)
    owner = SimpleNamespace(store=store, capture_gate=SimpleNamespace(operation=nullcontext))
    notifications = Notifications(owner)
    try:
        groups, previous, active = {}, -1, None
        for record in publications:
            require(record['sequence'] == previous+1 and record['kind'] in ('bindings', 'notifications'),
                    'LEGACY_PUBLICATION_ORDER')
            previous += 1
            document = record['document']
            collected = record['collected_at']
            require(collected < document['expires_at'] <= collected+120, 'LEGACY_PUBLICATION_EXPIRED')
            if record['kind'] == 'notifications':
                request = canonical([document['cursor'], document['anchor']])
                if document['position'] > document['cursor']:
                    if active is not None and active[0] == request:
                        groups[active[1]].append(record)
                        groups[record['sequence']] = None
                    else:
                        active = request, record['sequence']
                        groups[record['sequence']] = [record]
                else:
                    active = None
        for record in publications:
            if record['sequence'] in groups:
                group = groups[record['sequence']]
                if group is None:
                    continue
                if len(group) > 1:
                    record = consumption_group(store.values(), group, actual)
            document, collected = record['document'], record['collected_at']
            if record['kind'] == 'notifications':
                cursor = notifications.cursor()
                if (document['cursor'], document['anchor']) == (cursor['cursor'], cursor['anchor']):
                    notifications.ingest(document, now=collected)
                else:
                    require(notifications.current is not None and
                            canonical(document) == canonical(notifications.current) and
                            store._get('subscription-cursor') == dict(position=document['position'],
                                position_hash=document['position_hash'], highwater=document['highwater']),
                            'LEGACY_PUBLICATION_APPLICATION_UNPROVEN')
            else:
                before = {name: store._get(name) for name in projections.NAMES if store._get(name) is not None}
                for name, value in projections.advance(before, document, public).items():
                    store._put(name, value)
        return store.values(), notifications.current
    finally:
        store._db.close()


def verify(anchor, current, publications, *, now=None):
    now = time.time() if now is None else now
    require(all(anchor[name] == current[name] for name in ('pins', 'public', 'key_sha256')),
            'LEGACY_NOTIFICATION_STORE_BINDING')
    original, actual = anchor['values'], current['values']
    expected, applied_feed = replay(original, publications, current['public'], actual)
    jobs = {name: value for name, value in actual.items() if name.startswith(PREFIX)}
    desired = {name: value for name, value in expected.items() if name.startswith(PREFIX)}
    require(jobs.keys() == desired.keys(), 'LEGACY_NOTIFICATION_JOB_SET')
    for name in ('meta', 'identity', 'subscription-baseline', 'subscription-cursor', *projections.NAMES):
        require(actual.get(name) == expected.get(name), 'LEGACY_NOTIFICATION_SOURCE_NOT_APPLIED')
    requests = set()
    messages = set()
    store = ReplayStore(actual)
    owner = SimpleNamespace(store=store, capture_gate=SimpleNamespace(operation=nullcontext),
                            chat=SimpleNamespace(public=bytes.fromhex(current['public'])))
    owner.binding = lambda pseudonym: SupportOwner.binding(owner, pseudonym)
    notifications = Notifications(owner)
    notifications.current = applied_feed
    try:
        for name, job in jobs.items():
            before = original.get(name)
            require({key: value for key, value in job.items() if key not in MUTABLE} ==
                    {key: value for key, value in desired[name].items() if key not in MUTABLE},
                    'LEGACY_NOTIFICATION_IDENTITY_OR_PAYLOAD')
            require(job['request_id'] not in requests, 'LEGACY_NOTIFICATION_DUPLICATE_REQUEST')
            requests.add(job['request_id'])
            if before:
                require(before['message_id'] is None or before['message_id'] == job['message_id'],
                        'LEGACY_NOTIFICATION_MESSAGE_CHANGED')
                require(before['status'] not in TERMINAL or before['status'] == job['status'],
                        'LEGACY_NOTIFICATION_TERMINAL_ROLLBACK')
                require(job['attempt'] >= before['attempt'] and job['retry_at'] >= before['retry_at'],
                        'LEGACY_NOTIFICATION_RETRY_ROLLBACK')
            if job['message_id']:
                message_id = job['message_id']
                require(message_id not in messages, 'LEGACY_NOTIFICATION_DUPLICATE_MESSAGE')
                messages.add(message_id)
                expected_request = dict(pseudonym=job['pseudonym'], address=codec.address(bytes.fromhex(job['public'])).hex(),
                    text=job['text'], expires_at=job['expires_at'],
                    source=dict(service='subscription-notifications-v1', source=job['source'], key=job['key']))
                require(actual.get('support-request:'+job['request_id']) == dict(request=expected_request, id=message_id) and
                        actual.get('subscription-message:'+message_id) == job['key'], 'LEGACY_NOTIFICATION_DELIVERY_BINDING')
                message = actual.get('message:'+message_id)
                require(message is not None and message['text'] == job['text'] and
                        message['peer'] == expected_request['address'] and message['expires_at'] == job['expires_at'] and
                        message['outgoing'] is True and message['require_stored'] is True and
                        job.get('delivery_status', message['status']) == message['status'] and
                        (job['status'] == message['status'] or job['status'] in ('superseded', 'expired')),
                        'LEGACY_NOTIFICATION_DELIVERY_STATE')
            elif before is not None and job == before:
                continue
            else:
                reason = notifications.blocked(job, now)
                require(job['status'] == 'saved' and job['reason'] is None or
                        job['status'] == 'blocked' and job['reason'] == reason and reason is not None or
                        job['status'] == 'superseded' and job['reason'] == reason == 'superseded' or
                        job['status'] == 'expired' and job['reason'] == 'notification_ttl' and now >= job['expires_at'] or
                        job['status'] == 'baseline_excluded' and desired[name]['status'] == 'baseline_excluded',
                        'LEGACY_NOTIFICATION_STATE_UNPROVEN')
        dynamic = {'inbox', 'support-bindings', 'support-threads', 'subscription-cursor', 'subscription-baseline'}
        for name, value in original.items():
            if name in dynamic or name.startswith(PREFIX):
                continue
            require(name in actual, 'LEGACY_RETAINED_RECORD_MISSING')
            if name.startswith('message:'):
                require({key: item for key, item in value.items() if key != 'status'} ==
                        {key: item for key, item in actual[name].items() if key != 'status'}, 'LEGACY_MESSAGE_PAYLOAD_CHANGED')
                require(value['status'] not in ('recipient_stored', 'expired') or actual[name]['status'] == value['status'],
                        'LEGACY_MESSAGE_TERMINAL_ROLLBACK')
            else:
                require(value == actual[name], 'LEGACY_RETAINED_RECORD_CHANGED')
        return dict(result='LEGACY_NOTIFICATION_HISTORY_VERIFIED', jobs=len(jobs),
                    cursor=current['notifications'].get('subscription-cursor'), capture_lease=None)
    finally:
        store._db.close()
