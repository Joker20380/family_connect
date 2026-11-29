from copy import deepcopy
import json
import os
from pathlib import Path
import time

import pytest

from scripts.control_ha_initial_application import ApplicationSource
from scripts.control_ha_initial_application import ApplicationSystem
from scripts.control_ha_initial import digest, save
from scripts.control_ha_initial_inputs import store as read_store
from scripts import control_ha_initial_notifications as notifications
from tests.test_initial_support_projections import existing, peer, document
from tests.test_paid_beta import registry, event
from control.friends.chat import ChatAccess
from control.friends.subscription_events import read as read_feed


def observation(existing):
    store, owner, public, key = existing
    return read_store(key.parent/'store',key,public,os.getuid(),quiescent=False,notifications=True)


@pytest.fixture
def application(existing,tmp_path,monkeypatch):
    monkeypatch.setenv('FC_INITIAL_SYSTEM_FIXTURE','1')
    store,owner,public,key = existing
    root = tmp_path/'registry'
    root.mkdir(mode=0o700)
    config = dict(uid=os.getuid(),gid=os.getgid(),snapshot=str(tmp_path/'snapshot.json'),public=public,
                  projection_source=dict(kind='isolated-synthetic',identity='a'*32),
                  custody=dict(scope='isolated-synthetic'),
                  application=dict(schema=notifications.CONTRACT,subscription_feed=str(tmp_path/'subscription-feed.json')))
    plan = dict(operation='b'*32,resources=['c'*64,'d'*64],configuration=config,
                inputs=dict(store=observation(existing),projection_source=config['projection_source'],software={}))
    return ApplicationSource(root,plan)


def test_source_feed_progress_floor_repeat_and_archive_rollover(application,existing,registry):
    store,owner,public,key = existing
    now = int(time.time())
    ChatAccess(registry[0]).initialize()
    source = application
    with source.locked():
        snapshot = document(existing[2],1,[peer(1)])
        source.synthetic(snapshot,observation(existing))
        owner.update(snapshot)
        baseline = read_feed(registry[0].path,b'h'*32,now=now)
        source.publish_feed(baseline,observation(existing))
        pending = source.pending_feed(observation(existing))
        assert pending['result'] == 'APPLICATION_FEED_PENDING'
        assert source.pending_feed(observation(existing)) == pending
        assert len(source.feed_history()) == 1
        owner.notifications.ingest(baseline,now=now)
        assert source.pending_feed(observation(existing)) is None
        source.normal(observation(existing),accepted=True)
        before_event = deepcopy(observation(existing)['notifications'])
        event(registry,event_id='synthetic-payment-01',now=now,period_start=now-10,paid_until=now+3600)
        feed = read_feed(registry[0].path,b'h'*32,**owner.notifications.cursor(),now=now)
        source.publish_feed(feed,observation(existing))
        Path(source.config['application']['subscription_feed']).unlink()
        source.publish_feed(feed,observation(existing))
        assert len(source.feed_history()) == 2
        assert source.pending_feed(observation(existing))['result'] == 'APPLICATION_FEED_PENDING'
        owner.notifications.ingest(feed,now=now)
        owner.notifications.dispatch(now=now)
        current = observation(existing)
        source.verify(current,source.current_file(),active=True)
        source.rollover(current)
        assert source.audit()['epochs'] == 1
        assert source.feed_file() is not None
        assert not source.publications() and not source.feed_history()
        source.verify(current,source.current_file(),active=True)
        rollback = deepcopy(current)
        rollback['notifications'] = before_event
        with pytest.raises(ValueError,match='APPLICATION_NOTIFICATION_UNWITNESSED_CHANGE'):
            source.verify(rollback,source.current_file())
        saved = Path(source.base,'feed-0000.json')
        saved.write_bytes(saved.read_bytes()+b'\n')
        with pytest.raises(ValueError,match='APPLICATION_CHECKPOINT_ARCHIVE_CHANGED'):
            source.audit()


def test_pending_feed_does_not_extend_expiry(application,existing,registry,monkeypatch):
    now = int(time.time())
    ChatAccess(registry[0]).initialize()
    with application.locked():
        feed = read_feed(registry[0].path,b'h'*32,now=now)
        application.publish_feed(feed,observation(existing))
        stored = Path(application.config['application']['subscription_feed']).read_bytes()
        monkeypatch.setattr(time,'time',lambda: feed['expires_at'])
        with pytest.raises(ValueError,match='APPLICATION_PENDING_FEED_EXPIRED'):
            application.pending_feed(observation(existing))
        assert Path(application.config['application']['subscription_feed']).read_bytes() == stored


def test_projection_capacity_rolls_at_existing_limit_without_losing_pins(application,existing):
    source = application
    store,owner,public,key = existing
    original = peer(1)
    with source.locked():
        for sequence in range(1,258):
            snapshot = document(public,sequence,[original] if sequence == 1 else [])
            source.synthetic(snapshot,observation(existing))
            owner.update(snapshot)
        assert source.checkpoint['epoch'] == 1
        assert len(source.publications()) == 2
        assert original['pseudonym'] in observation(existing)['projections']['support-threads']
        source.verify(observation(existing),source.current_file(),active=True)
        assert source.audit()['epochs'] == 1


@pytest.mark.parametrize('fault',[None,'witness-boot','runtime','persistent','resources','same-boot-loss'])
def test_volatile_mapping_requires_current_boot_witness_and_keeps_permanent_pins(tmp_path,fault):
    backend = object.__new__(ApplicationSystem)
    backend.registry = tmp_path
    backend.boot = lambda: 'current-boot'
    backend.restoring = fault == 'same-boot-loss'
    old = dict(dev=1,ino=2,uid=5,gid=5,mode=0o700)
    new = dict(old,ino=3)
    expected = dict(pins={'runtime':old,'gate':dict(dev=1,ino=4)},resources=['a','b'])
    actual = deepcopy(expected)
    actual['pins']['runtime'] = new
    plan = dict(boot='current-boot' if fault == 'same-boot-loss' else 'old-boot',configuration={'runtime':'/run/fixture'})
    witness = dict(boot='wrong' if fault == 'witness-boot' else 'current-boot',configuration=digest(plan['configuration']),
                   original=old,current=new)
    save(tmp_path/('runtime-'+digest(dict(boot=backend.boot(),configuration=plan['configuration']))+'.json'),witness)
    if fault == 'runtime':
        actual['pins']['runtime'] = dict(new,ino=9)
    if fault == 'persistent':
        actual['pins']['gate']['ino'] += 1
    if fault == 'resources':
        actual['resources'] = ['c','b']
    if fault:
        with pytest.raises(ValueError,match='APPLICATION_|INITIAL_'):
            backend.mappings(plan,actual,expected)
    else:
        backend.mappings(plan,actual,expected)
    assert expected['pins']['runtime'] == old
