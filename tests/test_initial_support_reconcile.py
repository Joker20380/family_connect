from copy import deepcopy
import hashlib
import json
import multiprocessing
import os
import sqlite3
from pathlib import Path
import time

import pytest

from control.capture_gate import Gate, GateError, MARKER, initialize
from messenger.store import Store
from scripts import control_ha_initial_reconcile as recovery
from scripts import control_ha_initial_notifications as notifications
from scripts.control_ha_initial import Initial, digest, read, save
from scripts.control_ha_initial_application import ApplicationSource, ApplicationSystem
from scripts.control_ha_initial_inputs import store as read_store
from tests.test_initial_support_application import application, observation
from tests.test_initial_support_projections import existing, peer, document
from tests.test_paid_beta import registry, event
from control.friends.chat import ChatAccess
from control.friends.subscription_events import read as read_feed


@pytest.fixture
def prepared(application, existing, monkeypatch):
    source = application
    store, owner, public, key = existing
    original = peer(1)
    with source.locked():
        first = document(public,1,[original])
        source.synthetic(first,observation(existing))
        owner.update(first)
        source.verify(observation(existing),source.current_file(),active=True)
    root = source.base.parent/source.plan['operation']
    root.mkdir(mode=0o700)
    source.plan.update(root=str(root),predecessor={'linked':True},boot='test-current-boot')
    source.config.update(store=str(key.parent/'store'),key=str(key),gate=str(key.parent/'gate'))
    initialize(source.config['gate'])
    class Backend:
        registry = source.base.parent
        def boot(self): return 'test-current-boot'
        def no_uid_writers(self, uid): pass
        def process(self, plan): return None
        def store(self, config, *, quiescent):
            return read_store(config['store'],config['key'],public,os.getuid(),quiescent=quiescent,notifications=True)
        def _validate_inputs(self, plan):
            current = self.store(source.config,quiescent=True)
            source.business(current)
            return {'store':current}
    backend = Backend()
    monkeypatch.setattr(Initial,'selected',lambda self,plan:None)
    monkeypatch.setattr(recovery,'apply',lambda backend,plan,intent: recovery.transaction(source.config,intent,lambda:None))
    return source,backend,original


def reconcile(prepared):
    source, backend, _ = prepared
    with source.locked():
        return recovery.reconcile(backend,source.plan,source,backend.store(source.config,quiescent=True))


@pytest.mark.parametrize('linked',[False,True])
def test_completed_projection_rollback_rejected_by_prestage(prepared,existing,monkeypatch,linked):
    source,backend,_ = prepared
    store,owner,public,key = existing
    rows = store._db.execute('SELECT id,sealed FROM records WHERE id IN (?,?)',
                            ('support-bindings','support-threads')).fetchall()
    with source.locked():
        source.synthetic(document(public,2,[peer(2)]),observation(existing))
    store.close()
    accepted = reconcile(prepared)
    history = {path:str(hashlib.sha256(path.read_bytes()).hexdigest())
               for root in (source.base,Path(source.plan['root'])) for path in root.glob('*.json')}
    snapshot = Path(source.config['snapshot']).read_bytes()
    database = Path(source.config['store'])/'history.sqlite'
    inode = database.stat().st_ino
    with sqlite3.connect(database) as connection:
        connection.executemany('UPDATE records SET sealed=? WHERE id=?',[(sealed,name) for name,sealed in rows])
    assert database.stat().st_ino == inode
    current = backend.store(source.config,quiescent=True)
    assert current['projections']['support-bindings']['sequence'] == 1
    assert all(current['records'][name] == value for name,value in accepted['records'].items()
               if name not in ('support-bindings','support-threads'))
    if linked:
        source.plan = deepcopy(source.plan)
        source.plan.update(operation='e'*32,boot='next-modelled-boot',root=str(source.base.parent/('e'*32)))
        Path(source.plan['root']).mkdir(mode=0o700)
        backend.boot = lambda:'next-modelled-boot'
    backend.source = lambda plan:ApplicationSource(backend.registry,plan)
    monkeypatch.setattr(Initial,'plan',lambda self,operation:source.plan)
    effects = []
    monkeypatch.setattr(Initial,'run',lambda self,operation:effects.append('worker-start'))
    monkeypatch.setattr(ApplicationSource,'collect',lambda self,current:effects.append('collection'))
    original = recovery.apply
    monkeypatch.setattr(recovery,'apply',lambda *args:(effects.append('writer'),original(*args))[1])
    with pytest.raises(ValueError,match='^INITIAL_ACCEPTED_PROJECTION_ROLLBACK$'):
        ApplicationSystem.start_admission(backend,source.plan['operation'])
    assert effects == []
    assert Path(source.config['snapshot']).read_bytes() == snapshot
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == value for path,value in history.items())


@pytest.mark.parametrize('boundary',['before-floor','after-floor','after-complete'])
def test_floor_crash_windows_reconcile_without_rewriting_effect(prepared,existing,monkeypatch,boundary):
    source,backend,_ = prepared
    with source.locked():
        source.synthetic(document(existing[2],2,[peer(2)]),observation(existing))
    existing[0].close()
    original_floor = ApplicationSource.historical_floor
    original_save = recovery.save
    def interrupted_floor(self,*args,**kwargs):
        if boundary == 'after-floor': original_floor(self,*args,**kwargs)
        raise RuntimeError('controlled-floor-response-loss')
    def interrupted_save(path,value,**kwargs):
        result = original_save(path,value,**kwargs)
        if str(path).endswith('-complete.json'): raise RuntimeError('controlled-complete-response-loss')
        return result
    with monkeypatch.context() as patch:
        if boundary == 'after-complete': patch.setattr(recovery,'save',interrupted_save)
        else: patch.setattr(ApplicationSource,'historical_floor',interrupted_floor)
        with pytest.raises(RuntimeError,match='controlled-'): reconcile(prepared)
    committed = backend.store(source.config,quiescent=True)
    assert committed['projections']['support-bindings']['sequence'] == 2
    before = {path:path.read_bytes() for path in source.base.glob('reconciliation-floor-*.json')}
    monkeypatch.setattr(recovery,'apply',lambda *args:pytest.fail('committed SQLite effect must not repeat'))
    assert reconcile(prepared) == committed
    assert reconcile(prepared) == committed
    assert len(list(source.base.glob('reconciliation-floor-*.json'))) == 1
    assert all(path.read_bytes() == value for path,value in before.items())
    assert read(next(Path(source.plan['root']).glob('*-complete.json')))['capture_permitted'] is False


def test_historical_floor_allows_pending_forward_progress_and_rollover(prepared,existing):
    source,backend,_ = prepared
    with source.locked(): source.synthetic(document(existing[2],2,[peer(2)]),observation(existing))
    existing[0].close()
    accepted = reconcile(prepared)
    complete = next(Path(source.plan['root']).glob('*-complete.json'))
    sealed = complete.read_bytes()
    with source.locked():
        source.synthetic(document(existing[2],3,[]),accepted)
        source.verify(accepted,source.current_file())
    advanced = reconcile(prepared)
    assert advanced['projections']['support-bindings']['sequence'] == 3
    assert advanced['projections']['support-threads'] == accepted['projections']['support-threads']
    with source.locked():
        source.rollover(advanced)
        assert source.audit()['epochs'] == 1
        source.verify(advanced,source.current_file())
        with pytest.raises(ValueError,match='INITIAL_ACCEPTED_PROJECTION_ROLLBACK'):
            source.verify(accepted,source.current_file())
    assert complete.read_bytes() == sealed


def test_completed_reconciliation_missing_floor_is_not_recreated(prepared,existing):
    source,backend,_ = prepared
    with source.locked(): source.synthetic(document(existing[2],2,[]),observation(existing))
    existing[0].close()
    reconcile(prepared)
    next(source.base.glob('reconciliation-floor-*.json')).unlink()
    with pytest.raises(ValueError,match='INITIAL_RECONCILE_FLOOR_MISSING'): reconcile(prepared)


def test_historical_fence_preserves_unknown_without_authorizing_capture(prepared,existing):
    source,backend,_ = prepared
    marker = Path(source.config['gate'])/'pending'/('a'*32)
    marker.write_bytes(MARKER)
    marker.chmod(0o600)
    retained = recovery.pending_markers(source.config)
    with source.locked():
        source.synthetic(document(existing[2],2,[peer(2)]),observation(existing))
    with pytest.raises(GateError,match='UNSETTLED_OPERATION'):
        with Gate(source.config['gate']).drain(1):
            pytest.fail('UNKNOWN must continue to deny capture')
    existing[0].close()
    reconcile(prepared)
    assert recovery.pending_markers(source.config) == retained
    with pytest.raises(GateError,match='UNSETTLED_OPERATION'):
        with Gate(source.config['gate']).drain(1):
            pytest.fail('historical reconciliation must not settle UNKNOWN')


def test_historical_fence_refuses_real_concurrent_operation(prepared):
    source,_,_ = prepared
    parent,child = multiprocessing.get_context('fork').Pipe()
    def holder():
        with Gate(source.config['gate']).operation():
            child.send('held')
            child.recv()
    process = multiprocessing.get_context('fork').Process(target=holder)
    process.start()
    try:
        assert parent.poll(5) and parent.recv() == 'held'
        with pytest.raises(ValueError,match='^INITIAL_RECONCILE_GATE_BUSY$'):
            with recovery.historical_gate(source.config,recovery.pending_markers(source.config)):
                pytest.fail('competing operation must retain its exclusive boundary')
        parent.send('release')
        process.join(5)
        assert process.exitcode == 0
        with Gate(source.config['gate']).drain(1): pass
    finally:
        if process.is_alive(): process.kill(); process.join(5)
        parent.close(); child.close()


def test_historical_fence_refuses_changed_pending_inventory(prepared,existing,monkeypatch):
    source,backend,_ = prepared
    with source.locked():
        source.synthetic(document(existing[2],2,[peer(2)]),observation(existing))
    before = observation(existing)
    existing[0].close()
    def changed(*arguments):
        marker = Path(source.config['gate'])/'pending'/('b'*32)
        marker.write_bytes(MARKER)
        marker.chmod(0o600)
        recovery.transaction(source.config,arguments[-1],lambda:None)
    monkeypatch.setattr(recovery,'apply',changed)
    with pytest.raises(ValueError,match='^INITIAL_RECONCILE_PENDING_CHANGED$'): reconcile(prepared)
    assert observation(existing)['records'] == before['records']


@pytest.mark.parametrize('expired',[False,True])
@pytest.mark.parametrize('change',['new','revoked','identity_changed'])
def test_historical_pending_preserves_worker_restrictions_and_repeat(prepared,existing,monkeypatch,expired,change):
    source,backend,original = prepared
    store,owner,public,key = existing
    candidate = peer(2) if change == 'new' else deepcopy(original)
    if change == 'revoked': candidate['state'] = 'revoked'
    if change == 'identity_changed': candidate['public'] = peer(3)['public']
    snapshot = document(public,2,[candidate])
    before = observation(existing)
    with source.locked(): source.synthetic(snapshot,before)
    expected = recovery.transition(before,source.publications()[-1],None,public)
    owner.update(snapshot)
    assert observation(existing)['projections'] == expected['projections']
    with store._db:
        for name,value in before['projections'].items(): store._put(name,value)
    store.close()
    Path(source.config['snapshot']).unlink()
    if expired: monkeypatch.setattr(recovery.time,'time',lambda:snapshot['expires_at']+1)
    result = reconcile(prepared)
    assert result['projections'] == expected['projections']
    assert result['records']['existing-business'] == before['records']['existing-business']
    receipts = {path.name:path.read_bytes() for path in Path(source.plan['root']).glob('reconciliation-*')}
    assert reconcile(prepared) == result
    assert receipts == {path.name:path.read_bytes() for path in Path(source.plan['root']).glob('reconciliation-*')}
    later = document(public,3,[])
    with source.locked():
        source.synthetic(later,result)
    reopened = Store(key.parent/'store',key.read_bytes(),create=False)
    try:
        from provisioning.support_worker import SupportStore, SupportOwner
        reopened.close()
        reopened = SupportStore(key.parent/'store',key.read_bytes(),create=False)
        SupportOwner(reopened,public).update(later)
        assert reopened._get('support-threads') == expected['projections']['support-threads']
    finally: reopened.close()


@pytest.mark.parametrize('lost',['before','after'])
def test_lost_reply_and_exact_after_reconciliation(prepared,existing,monkeypatch,lost):
    source,backend,_ = prepared
    store,owner,public,key = existing
    with source.locked(): source.synthetic(document(public,2,[peer(2)]),observation(existing))
    store.close()
    effect = recovery.apply
    def interrupted(*args):
        if lost == 'after': effect(*args)
        raise RuntimeError('controlled-response-loss')
    monkeypatch.setattr(recovery,'apply',interrupted)
    with pytest.raises(RuntimeError,match='controlled-response-loss'): reconcile(prepared)
    intent = next(Path(source.plan['root']).glob('*-intent.json')).read_bytes()
    before = backend.store(source.config,quiescent=True)
    calls = []
    def counted(*args):
        calls.append(True)
        return effect(*args)
    monkeypatch.setattr(recovery,'apply',counted)
    result = reconcile(prepared)
    assert len(calls) == (1 if lost == 'before' else 0)
    if lost == 'after': assert result == before
    assert next(Path(source.plan['root']).glob('*-intent.json')).read_bytes() == intent


@pytest.mark.parametrize('fault',['business','pins','delete','boot','source','history','selected','stage','writer'])
def test_reconciliation_refuses_unbound_state(prepared,existing,monkeypatch,fault):
    source,backend,original = prepared
    store,owner,public,key = existing
    with source.locked(): source.synthetic(document(public,2,[peer(2)]),observation(existing))
    if fault == 'business':
        with store._db: store._put('existing-business',{'changed':True})
    elif fault == 'pins':
        with store._db: store._put('support-threads',{})
    elif fault == 'delete':
        with store._db: store._db.execute('DELETE FROM records WHERE id=?',('identity',))
    elif fault == 'boot': backend.boot = lambda:'other'
    elif fault == 'source': source.binding['source'] = {'kind':'other'}
    elif fault == 'history': (source.root/'publication-0001.json').write_text('{}')
    elif fault == 'selected':
        def refuse(*args): raise ValueError('INITIAL_NOT_SELECTED')
        monkeypatch.setattr(Initial,'selected',refuse)
    elif fault == 'stage': save(Path(source.plan['root'])/'stage-intent.json',{})
    elif fault == 'writer': backend.process = lambda plan: {'pid':123}
    store.close()
    before = hashlib.sha256(Path(source.config['store'],'history.sqlite').read_bytes()).hexdigest()
    with pytest.raises((ValueError,KeyError),match='INITIAL_|binding'): reconcile(prepared)
    assert hashlib.sha256(Path(source.config['store'],'history.sqlite').read_bytes()).hexdigest() == before


@pytest.mark.parametrize('expired',[False,True])
@pytest.mark.parametrize('pending',['feed','both','applied'])
def test_feed_independent_progress_no_duplicate_or_ttl_extension(prepared,existing,registry,monkeypatch,expired,pending):
    source,backend,_ = prepared
    store,owner,public,key = existing
    now = int(time.time())
    ChatAccess(registry[0]).initialize()
    with source.locked():
        baseline = read_feed(registry[0].path,b'h'*32,now=now)
        source.publish_feed(baseline,observation(existing))
        owner.notifications.ingest(baseline,now=now)
        source.normal(observation(existing),accepted=True)
        event(registry,event_id='synthetic-one',now=now,period_start=now-10,paid_until=now+3600)
        feed = read_feed(registry[0].path,b'h'*32,**owner.notifications.cursor(),now=now)
        source.publish_feed(feed,observation(existing))
        if pending == 'applied': owner.notifications.ingest(feed,now=now)
        if pending == 'both': source.synthetic(document(public,2,[peer(2)]),observation(existing))
    store.close()
    Path(source.config['application']['subscription_feed']).unlink()
    Path(source.config['snapshot']).unlink()
    if expired: monkeypatch.setattr(recovery.time,'time',lambda:now+8*86400)
    result = reconcile(prepared)
    jobs = [job for name,job in result['notifications'].items() if name.startswith(notifications.PREFIX)]
    assert len(jobs) == 1 and jobs[0]['message_id'] is None
    assert jobs[0]['created_at'] == now and jobs[0]['expires_at'] == now+7*86400
    assert result['notifications'][notifications.CURSOR]['position'] == 1
    assert reconcile(prepared) == result
    assert len(source.feed_history()) == 2


def test_pending_at_history_limit_reconciled_before_rollover(prepared,existing):
    source,backend,_ = prepared
    store,owner,public,key = existing
    with source.locked():
        for sequence in range(2,256):
            snapshot = document(public,sequence,[])
            source.synthetic(snapshot,observation(existing))
            if sequence < 255: owner.update(snapshot)
        assert len(source.publications()) == 255
    store.close()
    Path(source.config['snapshot']).unlink()
    current = reconcile(prepared)
    with source.locked():
        source.ensure_room(current)
        assert source.checkpoint['epoch'] == 1
        assert source.checkpoint['projections'] == current['projections']
        assert source.audit()['epochs'] == 1


def test_transaction_exception_rolls_back_all_rows_and_releases_gate(prepared,existing,monkeypatch):
    source,backend,_ = prepared
    store,owner,public,key = existing
    with source.locked(): source.synthetic(document(public,2,[peer(2)]),observation(existing))
    store.close()
    before = backend.store(source.config,quiescent=True)
    original = Store._put
    def fail_after_one_row(self,name,value):
        original(self,name,value)
        raise RuntimeError('controlled-before-commit')
    with monkeypatch.context() as patch:
        patch.setattr(Store,'_put',fail_after_one_row)
        with pytest.raises(RuntimeError,match='controlled-before-commit'): reconcile(prepared)
    assert backend.store(source.config,quiescent=True) == before
    assert reconcile(prepared)['projections'] != before['projections']


def test_expiry_between_intent_and_effect_preserves_original_document(prepared,existing,monkeypatch):
    source,backend,_ = prepared
    store,owner,public,key = existing
    snapshot = document(public,2,[peer(2)])
    with source.locked(): source.synthetic(snapshot,observation(existing))
    store.close()
    Path(source.config['snapshot']).unlink()
    original = recovery.apply
    def expires(*args):
        monkeypatch.setattr(recovery.time,'time',lambda:snapshot['expires_at']+1)
        return original(*args)
    monkeypatch.setattr(recovery,'apply',expires)
    assert reconcile(prepared)['projections']['support-bindings'] == snapshot
    assert not Path(source.config['snapshot']).exists()


@pytest.mark.parametrize('fault',['witness','operation','target','file'])
def test_retry_revalidates_exact_witness_and_files_before_any_write(prepared,existing,monkeypatch,fault):
    source,backend,_ = prepared
    store,owner,public,key = existing
    with source.locked(): source.synthetic(document(public,2,[peer(2)]),observation(existing))
    store.close()
    original = recovery.apply
    def lost(*args): raise RuntimeError('before-effect')
    monkeypatch.setattr(recovery,'apply',lost)
    with pytest.raises(RuntimeError,match='before-effect'): reconcile(prepared)
    path = next(Path(source.plan['root']).glob('*-intent.json'))
    intent = read(path)
    if fault == 'witness':
        intent['publication']['snapshot']['devices'] = []
        intent['after'] = recovery.transition(intent['before'],intent['publication'],intent['feed'],public)
    elif fault == 'operation': intent['operation'] = 'f'*32
    elif fault == 'target': intent['binding']['target'] = 'e'*64
    else: Path(source.config['snapshot']).write_text(json.dumps(document(public,3,[])))
    path.write_text(json.dumps(intent))
    before = backend.store(source.config,quiescent=True)
    monkeypatch.setattr(recovery,'apply',original)
    with pytest.raises(ValueError,match='INITIAL_RECONCILE_|INITIAL_PROJECTION_SOURCE'): reconcile(prepared)
    assert backend.store(source.config,quiescent=True) == before
