from copy import deepcopy
import json
import os
from pathlib import Path
import time

import pytest

from scripts.control_ha_initial_application import ApplicationSource
from scripts.control_ha_initial_inputs import store as read_store
from scripts import control_ha_initial_notifications as notifications
from tests.test_initial_support_notifications import progress
from tests.test_initial_support_projections import existing, peer, document
from tests.test_paid_beta import registry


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


def test_source_feed_progress_floor_repeat_and_archive_rollover(application,existing,progress):
    store,owner,now,history = progress
    source = application
    source.plan['inputs']['store']['notifications'] = {}
    source.plan['inputs']['store']['records'] = {name: sealed for name,sealed in source.plan['inputs']['store']['records'].items()
                                             if not notifications.member(name)}
    source.binding['anchor'] = __import__('scripts.control_ha_initial',fromlist=['digest']).digest(source.plan['inputs']['store'])
    with source.locked():
        snapshot = document(existing[2],1,[peer(1)])
        source.synthetic(snapshot,dict(observation(existing),notifications={}))
        owner.update(snapshot)
        baseline = history[0]['feed']
        before = deepcopy(observation(existing))
        before['notifications'] = {}
        before['records'] = {name: sealed for name,sealed in before['records'].items() if not notifications.member(name)}
        source.publish_feed(baseline,before)
        source.normal(observation(existing),accepted=True)
        source.publish_feed(history[1]['feed'],observation(existing))
        Path(source.config['application']['subscription_feed']).unlink()
        source.publish_feed(history[1]['feed'],observation(existing))
        assert len(source.feed_history()) == 2
        owner.notifications.ingest(history[1]['feed'],now=now)
        owner.notifications.dispatch(now=now)
        current = observation(existing)
        source.verify(current,source.current_file(),active=True)
        source.rollover(current)
        assert source.audit()['epochs'] == 1
        assert source.feed_file() is not None
        assert not source.publications() and not source.feed_history()
        source.verify(current,source.current_file(),active=True)
        rollback = deepcopy(current)
        rollback['notifications'] = history[1]['accepted_before']
        with pytest.raises(ValueError,match='APPLICATION_NOTIFICATION_UNWITNESSED_CHANGE'):
            source.verify(rollback,source.current_file())
        saved = Path(source.base,'feed-0000.json')
        saved.write_bytes(saved.read_bytes()+b'\n')
        with pytest.raises(ValueError,match='APPLICATION_CHECKPOINT_ARCHIVE_CHANGED'):
            source.audit()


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
