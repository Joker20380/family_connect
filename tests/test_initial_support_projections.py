from copy import deepcopy
import json
import os
from pathlib import Path
import time

import pytest
import RNS

from provisioning.support_worker import SupportOwner, SupportStore, SupportError
from scripts import control_ha_initial_projections as semantic
from scripts.control_ha_initial_inputs import store as read_store
from scripts.control_ha_initial_projection_source import Source
from scripts.control_ha_initial import digest


def peer(number):
    return dict(pseudonym=f'{number:064x}', device=f'{number:032x}',
                public=RNS.Identity().get_public_key().hex(), state='verified')


def document(public, sequence, devices):
    expiry = int(time.time())+110
    return dict(schema=1, sequence=sequence, expires_at=expiry, sender_public=public, devices=deepcopy(devices),
                node=dict(host='127.0.0.1', port=41990, public_key=public, expires_at=expiry))


@pytest.fixture
def existing(tmp_path):
    key = b'k'*32
    key_path = tmp_path/'key'
    key_path.write_bytes(key)
    key_path.chmod(0o600)
    store = SupportStore(tmp_path/'store', key, create=True)
    public = store.chat_identity().get_public_key().hex()
    with store._lock, store._db:
        store._put('existing-business', {'value': 'not empty'})
    owner = SupportOwner(store, public)
    try:
        yield store, owner, public, key_path
    finally:
        store.close()


def projection(store):
    return {name:store._get(name) for name in semantic.NAMES if store._get(name) is not None}


def observed(existing):
    store, owner, public, key = existing
    return read_store(key.parent/'store', key, public, os.getuid(), quiescent=False)


def test_real_worker_keeps_intermediate_pins_and_sticky_blocks(existing):
    store, owner, public, key = existing
    original, added = peer(1), peer(2)
    owner.update(document(public, 1, [original]))
    anchor = projection(store)
    cipher_before = observed(existing)['records']
    publications = []
    states = [[original, added], [original], [dict(original,state='revoked')], [original],
              [dict(original,public=RNS.Identity().get_public_key().hex())], [original],
              [dict(original,state='revoked')], []]
    for sequence, devices in enumerate(states, 2):
        snapshot = document(public, sequence, devices)
        before = projection(store)
        expected = semantic.advance(before, snapshot, public)
        owner.update(snapshot)
        assert projection(store) == expected
        publications.append(dict(accepted_before=before, snapshot=snapshot))
        semantic.verify(anchor, projection(store), publications, public, active=snapshot,
                        now=time.time(), require_applied=True)
    assert projection(store)['support-threads'][original['pseudonym']]['blocked'] == 'revoked'
    assert projection(store)['support-threads'][added['pseudonym']]['public'] == added['public']
    cipher_after = observed(existing)['records']
    assert all(cipher_before[name] != cipher_after[name] for name in semantic.NAMES)
    assert all(cipher_after[name] == value for name,value in cipher_before.items() if name not in semantic.NAMES)
    with pytest.raises(ValueError, match='ACCEPTED_HISTORY|UNWITNESSED'):
        semantic.verify(anchor, projection(store), publications[-1:], public)


@pytest.mark.parametrize('fault', ['delete','public','device','unblock','extra','duplicate'])
def test_pin_tampering_refused(existing, fault):
    store, owner, public, key = existing
    original, added = peer(1), peer(2)
    owner.update(document(public, 1, [original, added]))
    anchor = projection(store)
    snapshot = document(public, 2, [dict(original,state='revoked'), added])
    owner.update(snapshot)
    current = projection(store)
    pins = current['support-threads']
    if fault == 'delete':
        del pins[original['pseudonym']]
    elif fault in ('public','device'):
        pins[original['pseudonym']][fault] = peer(3)[fault]
    elif fault == 'unblock':
        pins[original['pseudonym']]['blocked'] = None
    elif fault == 'extra':
        extra = peer(3)
        pins[extra['pseudonym']] = dict(extra,blocked=None)
    else:
        pins[added['pseudonym']]['device'] = original['device']
    with pytest.raises(ValueError,match='INITIAL_'):
        semantic.verify(anchor,current,[dict(accepted_before=anchor,snapshot=snapshot)],public)


@pytest.mark.parametrize('fault', ['lower','same','sender','node','expiry','duplicate-device','duplicate-public','bool-sequence'])
def test_snapshot_refusals_match_worker(existing, fault):
    store, owner, public, key = existing
    original = peer(1)
    owner.update(document(public, 2, [original]))
    anchor = projection(store)
    snapshot = document(public, 3, [original])
    if fault == 'lower':
        snapshot['sequence'] = 1
    elif fault == 'same':
        snapshot.update(sequence=2,devices=[])
    elif fault == 'sender':
        snapshot['sender_public'] = peer(2)['public']
    elif fault == 'node':
        snapshot['node']['expires_at'] -= 1
    elif fault == 'expiry':
        snapshot['expires_at'] = snapshot['node']['expires_at'] = int(time.time())-1
    elif fault == 'bool-sequence':
        snapshot['sequence'] = True
    else:
        added = peer(2)
        added['device' if fault == 'duplicate-device' else 'public'] = original['device' if fault == 'duplicate-device' else 'public']
        snapshot['devices'].append(added)
    with pytest.raises((ValueError, SupportError)):
        owner.update(snapshot)
    with pytest.raises(ValueError,match='INITIAL_'):
        semantic.snapshot(snapshot,public,now=time.time())
        semantic.advance(anchor,snapshot,public)
    assert projection(store) == anchor


def test_historical_expired_is_not_active_authority(existing):
    store, owner, public, key = existing
    snapshot = document(public, 1, [peer(1)])
    owner.update(snapshot)
    anchor = projection(store)
    semantic.validate(anchor,public)
    with pytest.raises(ValueError,match='EXPIRED'):
        semantic.snapshot(snapshot,public,now=snapshot['expires_at'])


def test_authenticated_record_id_binding_and_foreign_ciphertext_refused(existing):
    store, owner, public, key = existing
    owner.update(document(public,1,[peer(1)]))
    with store._lock, store._db:
        store._db.execute("UPDATE records SET sealed=(SELECT sealed FROM records WHERE id='support-threads') "
                          "WHERE id='support-bindings'")
    with pytest.raises(ValueError,match='STORE_KEY_MISMATCH'):
        observed(existing)


def test_source_journal_keeps_every_consumed_state_and_reconciles_publish(existing,tmp_path,monkeypatch):
    store, owner, public, key = existing
    monkeypatch.setenv('FC_INITIAL_SYSTEM_FIXTURE','1')
    registry = tmp_path/'registry'
    registry.mkdir(mode=0o700)
    snapshot_path = tmp_path/'snapshot.json'
    configuration = dict(uid=os.getuid(),gid=os.getgid(),snapshot=str(snapshot_path),public=public,
                         projection_source=dict(kind='isolated-synthetic',identity='a'*32),
                         custody=dict(scope='isolated-synthetic'))
    plan = dict(operation='b'*32,resources=['c'*64,'d'*64],configuration=configuration,
                inputs=dict(store=observed(existing),projection_source=configuration['projection_source'],software={}))
    original = peer(1)
    first = document(public,1,[original])
    source = Source(registry,plan)
    with source.locked():
        source.synthetic(first,observed(existing))
        snapshot_path.unlink()
        source.synthetic(first,observed(existing))
        assert len(source.publications()) == 1
        with pytest.raises(ValueError,match='UNWITNESSED'):
            source.synthetic(document(public,2,[]),observed(existing))
        owner.update(first)
        source.verify(observed(existing),source.current_file(),active=True)
        second = document(public,2,[])
        source.synthetic(second,observed(existing))
        owner.update(second)
        source.verify(observed(existing),source.current_file(),active=True)
        assert original['pseudonym'] in projection(store)['support-threads']
        with store._lock,store._db:
            store._put('support-bindings',first)
        with pytest.raises(ValueError,match='ACCEPTED_PROJECTION_ROLLBACK'):
            source.verify(observed(existing),source.current_file())
        owner.update(second)
        snapshot_path.write_text(json.dumps(document(public,999,[])))
        with pytest.raises(ValueError,match='SOURCE'):
            source.verify(observed(existing),source.current_file())
        assert digest(plan) == digest(deepcopy(plan))


def test_projection_source_is_typed_metadata_not_a_path():
    from scripts.control_ha_initial_system import configuration_paths
    config = {name:'/existing/'+name for name in
              ('python','source','archive','store','key','mailbox','gate','runtime','snapshot','control')}
    config['projection_source'] = dict(kind='isolated-synthetic',identity='a'*32)
    configuration_paths(config)
    for invalid in ('relative','/escape/../key',{'not':'path'}):
        with pytest.raises(ValueError,match='INITIAL_CONFIGURATION_PATH'):
            configuration_paths(dict(config,key=invalid))


def test_only_exact_empty_inbox_migration_is_an_allowed_new_record(existing):
    store, owner, public, key = existing
    before = observed(existing)
    anchor = deepcopy(before)
    del anchor['records']['inbox']
    anchor['startup_inbox'] = None
    assert semantic.business(anchor,before) == {'inbox': before['records']['inbox']}
    for changed in (dict(before,records={**before['records'],'arbitrary':'a'*64}),
                    dict(before,startup_inbox={'unexpected':True})):
        with pytest.raises(ValueError,match='INITIAL_'):
            semantic.business(anchor,changed)
    messages = deepcopy(anchor)
    messages['records']['message:existing'] = 'b'*64
    with pytest.raises(ValueError,match='INBOX_MIGRATION_SCOPE'):
        semantic.business(messages,before)
