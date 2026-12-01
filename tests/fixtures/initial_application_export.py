"""Forced-command, synthetic collector source; never installed by the application installer."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import socket

sys.path.insert(0,sys.argv[1])
from control.friends.pseudonyms import load, seal

configuration = json.loads(Path(sys.argv[2]).read_bytes())
now = int(time.time())
command = os.environ.get('SSH_ORIGINAL_COMMAND','')
genesis = hashlib.sha256(b'null').hexdigest()
event_hash = hashlib.sha256(b'isolated canonical payment').hexdigest()
device = 'd'*32
pseudonym = 'a'*64
if command == 'support-bindings':
    if configuration.get('observer_barrier'):
        with socket.socket(socket.AF_UNIX) as barrier:
            barrier.settimeout(10)
            barrier.connect(configuration['observer_barrier'])
            barrier.sendall(b'collector-locked')
            assert barrier.recv(32) == b'release', 'FIXTURE_OBSERVER_BARRIER'
    ttl = configuration.get('ttl',100)
    document = dict(schema=1,sequence=time.time_ns()//1000000,expires_at=now+ttl,
        sender_public=configuration['public'],node=dict(host='127.0.0.2',port=41990,
        public_key=configuration['public'],expires_at=now+ttl),devices=configuration.get('peers',[configuration['peer']]))
    channel = 'support'
else:
    assert command in ('subscription-notifications -1 none','subscription-notifications 0 '+genesis,
                       'subscription-notifications 1 '+event_hash), 'FIXTURE_CURSOR'
    cursor = int(command.split()[1])
    event = dict(event_id='synthetic-payment-01',event_type='payment',result='APPLIED',device=device,
                 position=1,version=1,occurred_at=configuration['created'],prior=None,
                 period_start=configuration['created']-10,paid_until=configuration['created']+3600)
    document = dict(schema=1,cursor=cursor,anchor=None if cursor == -1 else genesis if cursor == 0 else event_hash,
        position=0 if cursor == -1 else 1,position_hash=genesis if cursor == -1 else event_hash,
        highwater=0 if cursor == -1 else 1,baseline_count=0 if cursor == -1 else 1,
        observed_at=now,expires_at=now+configuration.get('ttl',100),events=[event] if cursor == 0 else [],
        subscriptions=[dict(device=device,pseudonym=pseudonym,public=None,state='active',version=1,
                           paid_until=configuration['created']+3600,grace_until=None,last_event_id=event['event_id'],
                           invited=1,device_revoked=0,support_sender=configuration['public'])])
    channel = 'notifications'
print(json.dumps(seal(document,channel,b'a'*32,load(configuration['aliases']))))
