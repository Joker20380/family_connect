from copy import deepcopy
import hashlib
import json
from pathlib import Path
import time

import pytest

from scripts import control_ha_support_publications as publications
from scripts.control_ha_initial import save
from scripts.control_ha_mailbox_startup import encoded
from test_application_legacy_notifications import history, capture
from tests.test_initial_support_projections import existing
from scripts import control_ha_support_profile as profile


def journal(tmp_path):
    value = object.__new__(publications.Journal)
    value.root = tmp_path
    value.digest = 'a'*64
    value.configuration = dict(collectors={kind:dict(output=str(tmp_path/(kind+'.json')))
                                          for kind in ('bindings', 'notifications')})
    return value


def record(value, kind, document, *, complete=True):
    sequence = len(value.records())
    path = value.root/('publication-'+str(sequence).zfill(6)+'.json')
    save(path, dict(sequence=sequence, kind=kind, document=document, collected_at=time.time(),
                   configuration_sha256=value.digest, invocation='b'*32,
                   boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()))
    if complete:
        save(path.with_suffix('.complete.json'), dict(sha256=publications.replacement.digest(path), result='PUBLISHED'))
    return path


def test_source_witnesses_explain_real_progress_not_arbitrary_forward(history, tmp_path, monkeypatch):
    state, anchor, feed, now = history
    store, owner, public, key = state
    value = journal(tmp_path)
    initial = deepcopy(anchor['values']['support-bindings'])
    repeated = dict(feed, cursor=1, anchor='b'*64, events=[])
    record(value, 'bindings', initial)
    record(value, 'notifications', repeated)
    monkeypatch.setattr(value, 'latest', lambda:(value.records(), value.records()[-2:]))
    saved = value.anchor(anchor)
    advanced = deepcopy(initial)
    advanced['sequence'] = 2
    advanced['expires_at'] = now+110
    advanced['node']['expires_at'] = now+110
    owner.update(advanced)
    record(value, 'bindings', advanced)
    with pytest.raises(ValueError, match='SOURCE_NOT_APPLIED'):
        publications.notifications.verify(anchor, capture(state), [])
    assert publications.notifications.verify(anchor, capture(state), value.since(saved))['jobs'] == 1
    original = deepcopy(owner.notifications.jobs())
    changed = deepcopy(capture(state))
    changed['values']['subscription-cursor']['position'] += 1
    with pytest.raises(ValueError, match='SOURCE_NOT_APPLIED'):
        publications.notifications.verify(anchor, changed, value.since(saved))
    assert owner.notifications.jobs() == original
    event = dict(feed['events'][0], event_id='witnessed-second-payment', version=3, position=2,
                 prior=dict(paid_until=feed['events'][0]['paid_until'], grace_until=None))
    following = dict(repeated, position=2, position_hash='c'*64, highwater=2, events=[event])
    owner.notifications.ingest(following, now=now)
    record(value, 'notifications', following)
    assert publications.notifications.verify(anchor, capture(state), value.since(saved))['jobs'] == 2
    assert all(next(job for job in owner.notifications.jobs() if job['key'] == prior['key']) == prior for prior in original)


@pytest.mark.parametrize('fault', ['configuration', 'sequence', 'extra', 'boot', 'completion', 'prefix', 'seeds'])
def test_witness_binding_and_anchor_reject_substitution(tmp_path, fault):
    value = journal(tmp_path)
    path = record(value, 'bindings', dict(expires_at=time.time()+100))
    records = value.records()
    anchor = dict(configuration_sha256=value.digest, count=1, seeds=records,
                  prefix_sha256=hashlib.sha256(encoded(records)).hexdigest())
    if fault in ('prefix', 'seeds'):
        anchor['prefix_sha256' if fault == 'prefix' else 'seeds'] = 'f'*64 if fault == 'prefix' else [dict(records[0], invocation='c'*32)]
    elif fault == 'completion':
        save(path.with_suffix('.complete.json'), dict(sha256='f'*64, result='PUBLISHED'), replace=True)
    else:
        changed = deepcopy(records[0])
        changed[dict(configuration='configuration_sha256', sequence='sequence', extra='extra', boot='boot')[fault]] = 'foreign'
        save(path, changed, replace=True)
    with pytest.raises(ValueError, match='RECOVERY_PUBLICATION_'):
        value.since(anchor)


@pytest.mark.parametrize('published', [False, True])
def test_partial_publication_reconciles_exact_intent_once(tmp_path, monkeypatch, published):
    value = journal(tmp_path)
    output = Path(value.configuration['collectors']['bindings']['output'])
    document = dict(expires_at=time.time()+100, sequence=2)
    record(value, 'bindings', document, complete=False)
    calls = []
    def publish(path, expected):
        calls.append(deepcopy(expected))
        path.write_text(json.dumps(expected))
    monkeypatch.setattr(publications, 'publish', publish)
    if published:
        output.write_text(json.dumps(document))
    with pytest.raises(ValueError, match='INCOMPLETE'):
        value.records()
    first = value.reconcile()
    assert value.reconcile() == first
    assert len(calls) == (0 if published else 1)


def test_expired_unknown_publication_does_not_repeat_effect(tmp_path, monkeypatch):
    value = journal(tmp_path)
    record(value, 'bindings', dict(expires_at=time.time()-1), complete=False)
    monkeypatch.setattr(publications, 'publish', lambda *args:pytest.fail('unknown expired effect repeated'))
    with pytest.raises(ValueError, match='EXPIRED_UNKNOWN'):
        value.reconcile()


@pytest.mark.parametrize('fault', [None, 'channel', 'generation', 'aliases_digest', 'missing'])
def test_production_records_bind_existing_generation_channel_contract(tmp_path, fault):
    value = journal(tmp_path)
    value.configuration.update(schema='fc-support-publications-production-v1', generation=2, aliases_digest='d'*64)
    document = dict(sequence=0, kind='notifications', document=dict(expires_at=time.time()+100),
        collected_at=time.time(), configuration_sha256=value.digest, invocation='b'*32,
        boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        ingress=profile.ingress(value.configuration, 'notifications'))
    if fault == 'missing':
        del document['ingress']
    elif fault:
        document['ingress'][fault] = 3 if fault == 'generation' else 'foreign'
    path = tmp_path/'publication-000000.json'
    save(path, document)
    save(path.with_suffix('.complete.json'), dict(sha256=publications.replacement.digest(path), result='PUBLISHED'))
    if fault:
        with pytest.raises(ValueError, match='RECOVERY_PUBLICATION_INGRESS'):
            value.records()
    else:
        assert value.records() == [document]
