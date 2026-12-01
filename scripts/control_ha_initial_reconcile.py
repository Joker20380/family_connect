"""Fenced historical projection writer, not a live authority or notification dispatcher.

Called only by the selected initial controller before staging its linked writer,
under registry -> projection locks. The UID child exclusively fences the target
gate without settling UNKNOWN, and takes the Store owner lock. Intent precedes SQLite
compare-and-apply transaction; an after-state readback reconciles a lost reply.
"""
from copy import deepcopy
from contextlib import contextmanager, nullcontext
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from scripts.control_ha_initial import Initial, digest, read, require, save
from scripts import control_ha_initial_inputs as inputs
from scripts import control_ha_initial_notifications as notifications
from scripts import control_ha_initial_projections as projections

SCHEMA = 'fc-initial-historical-reconciliation-v1'


def transition(before, publication, feed, public):
    after = dict(projections=deepcopy(before['projections']), notifications=deepcopy(before['notifications']))
    if publication is not None:
        require(before['projections'] == publication['accepted_before'], 'INITIAL_RECONCILE_PROJECTION_BEFORE')
        projections.snapshot(publication['snapshot'], public, now=publication['collected_at'])
        after['projections'] = projections.advance(before['projections'], publication['snapshot'], public)
    if feed is not None:
        require(notifications.canonical(before['notifications'], now=time.time()) == feed['accepted_before'],
                'INITIAL_RECONCILE_FEED_BEFORE')
        expected = notifications.advance(feed['accepted_before'], feed['feed'], collected_at=feed['collected_at'])
        for name, value in expected.items():
            if name not in before['notifications'] or name == notifications.CURSOR:
                after['notifications'][name] = value
    return after


def allowed(before, after):
    return {name for section in ('projections', 'notifications') for name, value in after[section].items()
            if before[section].get(name) != value}


def matches(current, intent, *, after):
    before = intent['before']
    expected = intent['after'] if after else before
    changed = allowed(before, intent['after']) if after else set()
    require(all(current[section] == expected[section] for section in ('projections', 'notifications')),
            'INITIAL_RECONCILE_STATE_UNKNOWN')
    require(set(current['records']) == set(before['records']) | changed and
            all(current['records'].get(name) == sealed for name, sealed in before['records'].items()
                if name not in changed), 'INITIAL_RECONCILE_ANCHOR_CHANGED')
    require({name:value for name,value in current.items() if name not in ('records','projections','notifications')} ==
            {name:value for name,value in before.items() if name not in ('records','projections','notifications')},
            'INITIAL_RECONCILE_MAPPING_CHANGED')


def parent_identity(pid):
    root = Path('/proc')/str(pid)
    require(root.stat().st_uid == 0, 'INITIAL_RECONCILE_ROOT_PARENT')
    return root.joinpath('stat').read_text().rsplit(') ',1)[1].split()[19]


def pending_markers(config):
    root = Path(config['gate'])/'pending'
    names = list(root.iterdir())
    require(len(names) <= 1024,'INITIAL_RECONCILE_PENDING_LIMIT')
    result = {}
    for path in sorted(names):
        require(re.fullmatch('[0-9a-f]{32}',path.name) is not None,'INITIAL_RECONCILE_PENDING_NAME')
        pin = inputs.node(path,config['uid'])
        raw = inputs.raw(path,1024)
        require(inputs.node(path,config['uid']) == pin,'INITIAL_RECONCILE_PENDING_CHANGED')
        result[path.name] = dict(pin=pin,sha256=hashlib.sha256(raw).hexdigest(),size=len(raw))
    return result


@contextmanager
def historical_gate(config, pending):
    from control.capture_gate import Gate
    gate = Gate(config['gate'])
    with gate.opened() as descriptors:
        try:
            for name in ('admission.lock','operations.lock'):
                fcntl.flock(descriptors[name],fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('INITIAL_RECONCILE_GATE_BUSY') from None
        require(pending_markers(config) == pending,'INITIAL_RECONCILE_PENDING_CHANGED')
        yield
        require(pending_markers(config) == pending,'INITIAL_RECONCILE_PENDING_CHANGED')


def write(request):
    intent, config = request['intent'], request['configuration']
    require(os.getuid() == config['uid'] and os.getgid() == config['gid'], 'INITIAL_RECONCILE_UID')
    def fence():
        require(os.getppid() == request['parent'] and parent_identity(os.getppid()) == request['parent_start'],
                'INITIAL_RECONCILE_PARENT_CHANGED')
        require(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == intent['boot'],
                'INITIAL_RECONCILE_BOOT_CHANGED')
        require(time.monotonic() < request['deadline'], 'INITIAL_RECONCILE_DEADLINE')
        require(all(inputs.node(pin['path'],config['uid'],directory=name in ('gate','gate/pending')) == pin
                    for name,pin in request['gate_pins'].items()), 'INITIAL_RECONCILE_GATE_CHANGED')
        require(all(hashlib.sha256(inputs.raw(path,64*1024**2)).hexdigest() == value
                    for path,value in request['software'].items()), 'INITIAL_RECONCILE_SOURCE_CHANGED')
    fence()
    require(intent['schema'] == SCHEMA and intent['after'] == transition(intent['before'],
            intent['publication'],intent['feed'],config['public']), 'INITIAL_RECONCILE_TRANSITION')
    transaction(config,intent,fence)


def transaction(config, intent, fence):
    from messenger.store import Store

    fence()
    with historical_gate(config,intent['pending']):
        store = Store(config['store'],inputs.raw(config['key'],32),create=False)
        try:
            current = inputs.store(config['store'],config['key'],config['public'],config['uid'],
                                   quiescent=False,notifications=True)
            matches(current,intent,after=False)
            with store._lock, store._db:
                store._db.execute('BEGIN IMMEDIATE')
                actual = {name:hashlib.sha256(sealed).hexdigest()
                          for name,sealed in store._db.execute('SELECT id,sealed FROM records')}
                require(actual == intent['before']['records'], 'INITIAL_RECONCILE_CAS_CHANGED')
                for section in ('projections','notifications'):
                    for name, value in intent['after'][section].items():
                        if intent['before'][section].get(name) != value:
                            store._put(name,value)
                fence()
                require(pending_markers(config) == intent['pending'],'INITIAL_RECONCILE_PENDING_CHANGED')
        finally:
            store.close()


def entry():
    try:
        raw = sys.stdin.buffer.read(1024**2+1)
        require(len(raw) <= 1024**2,'INITIAL_RECONCILE_REQUEST_SIZE')
        write(json.loads(raw))
    except Exception as error:
        from control.application_diagnostics import emit
        emit(error)
        raise


def apply(backend, plan, intent):
    config = plan['configuration']
    deadline = min(time.monotonic()+10, float(os.environ.get('FC_APPLICATION_CALLBACK_DEADLINE','inf')))
    request = dict(intent=intent,configuration=config,software=plan['inputs']['software'],
                   gate_pins={name:pin for name,pin in plan['inputs']['pins'].items() if name == 'gate' or name.startswith('gate/')},
                   parent=os.getpid(),parent_start=parent_identity(os.getpid()),deadline=deadline)
    payload = json.dumps(request).encode()
    require(len(payload) <= 1024**2, 'INITIAL_RECONCILE_REQUEST_SIZE')
    arguments = [config['python'],'-I','-B','-c',
        'import sys;sys.path.insert(0,sys.argv[1]);'
        'from scripts.control_ha_initial_reconcile import entry;entry()',config['source']]
    require(time.monotonic() < deadline,'INITIAL_RECONCILE_DEADLINE')
    from control.capture_gate import Gate
    gate = config['projection_source'].get('gate')
    with Gate(gate).drain(1) if gate else nullcontext():
        require(time.monotonic() < deadline,'INITIAL_RECONCILE_DEADLINE')
        result = subprocess.run(arguments,input=payload,capture_output=True,user=config['uid'],group=config['gid'],
            extra_groups=(),timeout=deadline-time.monotonic(),
            env=dict(PATH='/usr/sbin:/usr/bin:/sbin:/bin',HOME='/nonexistent',LANG='C'))
    if result.returncode:
        from control.application_diagnostics import primary
        from control.application_boot import safe_diagnostic
        reason = primary(result.stderr)
        error = ValueError(reason['reason'] if reason else 'INITIAL_RECONCILE_WRITER_REFUSED')
        error.diagnostic = safe_diagnostic(error,result.stderr,result.returncode)
        raise error
    require(time.monotonic() < deadline,'INITIAL_RECONCILE_DEADLINE')


def reconcile(backend, plan, source, current):
    try:
        return _reconcile(backend,plan,source,current)
    except Exception as error:
        reason = str(error) if re.fullmatch(r'(?:INITIAL|APPLICATION)_[A-Z0-9_]{1,100}',str(error)) else type(error).__name__
        try:
            value = dict(schema=SCHEMA,result='UNKNOWN',plan=digest(plan),operation=plan['operation'],
                         boot=plan['boot'],stage='historical-reconciliation',reason=reason)
            if hasattr(error,'diagnostic'):
                value['diagnostic'] = error.diagnostic
            save(Path(plan['root'])/('reconciliation-unknown-'+digest(value)+'.json'),value)
        except Exception:
            pass
        raise


def _reconcile(backend, plan, source, current):
    controller = Initial(backend.registry,backend)
    controller.selected(plan)
    require(plan['boot'] == backend.boot(), 'INITIAL_RECONCILE_BOOT_CHANGED')
    source.audit()
    publications, feeds = source.publications(), source.feed_history()
    file = source.current_file()
    if file is not None:
        require(file['document'] == (publications[-1]['snapshot'] if publications else
                                    source.anchor().get('support-bindings')), 'INITIAL_PROJECTION_SOURCE')
    source.feed_file()
    source.floors(current,publications)
    expected = projections.verify(source.anchor(),current['projections'],publications,source.config['public'])
    expected_feed = source.normal(current)
    publication = publications[-1] if current['projections'] != expected else None
    feed = feeds[-1] if notifications.canonical(current['notifications'],now=time.time()) != expected_feed else None
    root = Path(plan['root'])
    history = dict(projections=digest(publications),feeds=digest(feeds),epoch=digest(source.checkpoint))
    prefix = 'reconciliation-'+digest(history)
    path = root/(prefix+'-intent.json')
    receipt = root/(prefix+'-complete.json')
    def checked_intent():
        intent = read(path)
        require(set(intent) == {'schema','plan','boot','operation','binding','history','before','publication','feed','after','pending'} and
                intent['schema'] == SCHEMA and intent['plan'] == digest(plan) and intent['boot'] == plan['boot'] and
                intent['operation'] == plan['operation'] and intent['binding'] == source.binding and
                intent['history'] == history, 'INITIAL_RECONCILE_INTENT_BINDING')
        require((intent['publication'] is None or publications and intent['publication'] == publications[-1]) and
                (intent['feed'] is None or feeds and intent['feed'] == feeds[-1]), 'INITIAL_RECONCILE_WITNESS_CHANGED')
        require(intent['after'] == transition(intent['before'],intent['publication'],intent['feed'],source.config['public']),
                'INITIAL_RECONCILE_TRANSITION')
        return intent
    if receipt.exists():
        require(path.exists(), 'INITIAL_RECONCILE_INTENT_MISSING')
        sealed = read(receipt)
        intent = checked_intent()
        require(set(sealed) == {'schema','intent','plan','after','result','live_authority','dispatch','writer','capture_permitted'} and
                sealed['schema'] == SCHEMA and sealed['intent'] == digest(intent) and sealed['plan'] == digest(plan) and
                sealed['result'] == 'HISTORICAL_EFFECTS_RECONCILED' and sealed['live_authority'] is False and
                sealed['dispatch'] is False and sealed['capture_permitted'] is False and
                sealed['writer'] == 'control_ha_initial_reconcile',
                'INITIAL_RECONCILE_RECEIPT_BINDING')
        matches(sealed['after'],intent,after=True)
        source.historical_floor(current,intent,completed=True)
        return current
    if not path.exists() and publication is None and feed is None:
        return current
    require(plan['predecessor'] is not None and not (root/'stage-intent.json').exists(),
            'INITIAL_RECONCILE_PRESTART_ONLY')
    backend.no_uid_writers(plan['configuration']['uid'])
    require(backend.process(plan) is None,'INITIAL_RECONCILE_WRITER_PRESENT')
    if path.exists():
        intent = checked_intent()
    else:
        intent = dict(schema=SCHEMA,plan=digest(plan),boot=plan['boot'],operation=plan['operation'],
                      binding=source.binding,history=history,before=current,publication=publication,feed=feed,
                      after=transition(current,publication,feed,source.config['public']),
                      pending=pending_markers(plan['configuration']))
        save(path,intent)
    intent = checked_intent()
    require(pending_markers(plan['configuration']) == intent['pending'],'INITIAL_RECONCILE_PENDING_CHANGED')
    if all(current[section] == intent['after'][section] for section in ('projections','notifications')):
        matches(current,intent,after=True)
    else:
        matches(current,intent,after=False)
        apply(backend,plan,intent)
        current = backend.store(plan['configuration'],quiescent=True)
        matches(current,intent,after=True)
    controller.selected(plan)
    require(backend.boot() == plan['boot'],'INITIAL_RECONCILE_BOOT_CHANGED')
    backend._validate_inputs(plan)
    require(pending_markers(plan['configuration']) == intent['pending'],'INITIAL_RECONCILE_PENDING_CHANGED')
    source.floors(current,publications)
    projections.verify(source.anchor(),current['projections'],publications,source.config['public'],require_applied=True)
    require(notifications.canonical(current['notifications'],now=time.time()) == source.normal(current,accepted=True),
            'INITIAL_RECONCILE_FEED_NOT_APPLIED')
    source.historical_floor(current,intent)
    save(receipt,dict(schema=SCHEMA,intent=digest(intent),plan=digest(plan),after=current,
                      result='HISTORICAL_EFFECTS_RECONCILED',live_authority=False,dispatch=False,
                      writer='control_ha_initial_reconcile',capture_permitted=False))
    if intent['publication'] is not None and time.time() < intent['publication']['snapshot']['expires_at']:
        try:
            source.restore_document(intent['publication']['snapshot'])
        except ValueError as error:
            if str(error) != 'INITIAL_PROJECTION_EXPIRED' or time.time() < intent['publication']['snapshot']['expires_at']:
                raise
    return current
