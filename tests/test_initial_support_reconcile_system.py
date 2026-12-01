"""Real UID/systemd linked start; volatile loss/boot selection is fixture-modelled."""
from copy import deepcopy
import json
import multiprocessing
import os
from pathlib import Path
import re
import signal
import sqlite3
import time
import uuid

import pytest

from scripts.control_ha_initial import SCHEMA, digest, read, save
from scripts import control_ha_initial_reconcile as recovery
from scripts.control_ha_initial_notifications import CURSOR, PREFIX
from scripts.control_ha_initial_observer import ProjectionObservation
from tests.test_initial_support_system import target, observation
from tests.test_initial_support_application_system import installed_source, command
from tests.test_initial_support_projections import peer


@pytest.mark.parametrize('linked',[False,True])
def test_native_completed_floor_refuses_projection_ciphertext_rollback(installed_source,monkeypatch,linked):
    controller,backend,config,root,gate = installed_source
    prior = controller.prepare(config,uuid.uuid4().hex)
    backend.start_admission(prior['operation'])
    assert backend.ready(prior,backend.process(prior))
    for role in ('support','mailbox'): command('systemctl','stop',backend.unit(prior,role))
    backend.no_uid_writers(config['uid'])
    database = Path(config['store'])/'history.sqlite'
    with sqlite3.connect(database) as connection:
        rows = connection.execute('SELECT id,sealed FROM records WHERE id IN (?,?)',
                                  ('support-bindings','support-threads')).fetchall()
    before = backend.store(config,quiescent=True)
    retained = controller.history(prior)
    with backend.source(prior).locked() as source:
        source.collect(before)
        assert source.publications()[-1]['accepted_before'] == before['projections']
    plan = controller.prepare(config,uuid.uuid4().hex,predecessor=prior['operation'])
    with backend.source(plan).locked() as source:
        accepted = recovery.reconcile(backend,plan,source,backend.store(config,quiescent=True))
        assert accepted['projections']['support-bindings']['sequence'] > before['projections']['support-bindings']['sequence']
        assert len(list(source.root.glob('reconciliation-floor-*.json'))) == 1
    complete = next(Path(plan['root']).glob('reconciliation-*-complete.json'))
    sealed = complete.read_bytes()
    snapshot = Path(config['snapshot']).read_bytes()
    stat = database.stat()
    with sqlite3.connect(database) as connection:
        connection.executemany('UPDATE records SET sealed=? WHERE id=?',[(sealed,name) for name,sealed in rows])
    assert (database.stat().st_ino,database.stat().st_mode) == (stat.st_ino,stat.st_mode)
    current = backend.store(config,quiescent=True)
    assert current['records'] == before['records']
    with monkeypatch.context() as patch:
        patch.setattr(recovery,'apply',lambda *args:pytest.fail('rollback must not invoke writer'))
        patch.setattr(type(source),'collect',lambda *args:pytest.fail('rollback must not collect'))
        if linked:
            patch.setattr(backend,'boot',lambda:'modelled-next-boot')
            operation = uuid.uuid4().hex
            with pytest.raises(ValueError,match='^INITIAL_ACCEPTED_PROJECTION_ROLLBACK$'):
                controller.prepare(config,operation,predecessor=plan['operation'])
            assert not (controller.registry/operation).exists()
        else:
            with pytest.raises(ValueError,match='^INITIAL_ACCEPTED_PROJECTION_ROLLBACK$'):
                backend.start_admission(plan['operation'])
    assert backend.process(plan) is None
    assert complete.read_bytes() == sealed and controller.history(prior) == retained
    assert Path(config['snapshot']).read_bytes() == snapshot
    observation(dict(case='completed-floor-ciphertext-rollback',new_operation=linked,
        real_writer_uid=config['uid'],prestage_refusal='INITIAL_ACCEPTED_PROJECTION_ROLLBACK',
        original_complete_preserved=True,new_effects=False,actual_reboot=False,
        full_installation_accepted=False))


@pytest.fixture(autouse=True)
def child_boundary_diagnostic(monkeypatch):
    original = recovery.subprocess.run
    def run(arguments, **options):
        result = original(arguments,**options)
        if result.returncode and any(isinstance(value,str) and 'import entry;entry()' in value for value in arguments):
            raw = result.stderr[:131072].decode('utf-8','replace')
            frames = [(Path(filename).name,int(line)) for filename,line in
                re.findall(r'File "([^"]+)", line ([0-9]+)',raw)
                if Path(filename).name in ('control_ha_initial_reconcile.py','control_ha_initial_inputs.py',
                                          'capture_gate.py','store.py')]
            classes = re.findall(r'^(PermissionError|FileNotFoundError|ModuleNotFoundError|ImportError|KeyError|'
                                 r'TypeError|ValueError|GateError|Busy|OperationalError):',raw,re.M)
            print('RECONCILIATION_CHILD_BOUNDARY '+json.dumps(dict(status=result.returncode,
                frames=frames[-8:],exception_classes=classes[-2:])))
        return result
    monkeypatch.setattr(recovery.subprocess,'run',run)


def test_native_uid_writer_no_effect(target):
    controller,backend,config = target
    plan = controller.prepare(config,uuid.uuid4().hex)
    before = backend.store(config,quiescent=True)
    before['notifications'] = {}
    intent = dict(schema=recovery.SCHEMA,boot=plan['boot'],before=before,publication=None,feed=None,
                  after=recovery.transition(before,None,None,config['public']),pending=recovery.pending_markers(config))
    recovery.apply(backend,plan,intent)
    assert backend.store(config,quiescent=True)['records'] == before['records']


@pytest.mark.parametrize('expired,feed,loss',[(False,False,None),(True,False,None),
    (False,True,None),(True,True,None),(True,True,'before'),(True,True,'after')])
def test_native_pending_linked_boot_path(installed_source,monkeypatch,expired,feed,loss):
    controller,backend,config,root,gate = installed_source
    prior = controller.prepare(config,uuid.uuid4().hex)
    backend.start_admission(prior['operation'])
    backend.refresh_feed(prior['operation'])
    assert backend.ready(prior,backend.process(prior))
    deadline = time.monotonic()+75
    while True:
        before = backend.store(config,quiescent=False)
        if before['notifications'].get(CURSOR,{}).get('position') == 0:
            break
        assert time.monotonic() < deadline, 'FIXTURE_BASELINE_APPLICATION_DEADLINE'
        time.sleep(.1)
    fixture = json.loads((root/'fixture.json').read_bytes())
    fixture['ttl'] = 20 if expired else 100
    (root/'fixture.json').write_text(json.dumps(fixture))
    with backend.source(prior).locked() as source:
        pending_feed = source.collect_document('provisioning.subscription_collector',
            ('--socket',str(Path(config['runtime'])/'support.sock'))) if feed else None
    for role in ('support','mailbox'): command('systemctl','stop',backend.unit(prior,role))
    backend.no_uid_writers(config['uid'])
    preserved_pending = recovery.pending_markers(config)
    fixture = json.loads((root/'fixture.json').read_bytes())
    changed = deepcopy(fixture['peer'])
    changed['state'] = 'revoked'
    added = peer(2)
    fixture.update(peers=[changed,added],ttl=3 if expired else 100)
    (root/'fixture.json').write_text(json.dumps(fixture))
    with backend.source(prior).locked() as source:
        source.collect(backend.store(config,quiescent=True))
        if feed: source.publish_feed(pending_feed,backend.store(config,quiescent=True))
        pending = source.publications()[-1]
        assert backend.store(config,quiescent=True)['projections'] == pending['accepted_before']
    retained = controller.history(prior)
    linked = controller.prepare(config,uuid.uuid4().hex,predecessor=prior['operation'])
    Path(config['snapshot']).unlink()
    Path(config['application']['subscription_feed']).unlink()
    if expired:
        expiry = max(pending['snapshot']['expires_at'],pending_feed['expires_at'] if feed else 0)
        while time.time() <= expiry:
            time.sleep(min(.05,expiry-time.time()+.01))
    fixture.update(peers=[],ttl=100)
    (root/'fixture.json').write_text(json.dumps(fixture))
    save(controller.registry/('boot-'+digest(dict(boot=backend.boot(),target=digest(config)))+'.json'),
        dict(schema=SCHEMA,boot=backend.boot(),configuration_sha256=digest(config),operation=linked['operation'],
             predecessor_operation=prior['operation'],inputs=prior['inputs']))
    if loss:
        parent,child = multiprocessing.get_context('fork').Pipe()
        effect = recovery.apply
        def terminate_at_boundary():
            def interrupted(*args):
                if loss == 'after': effect(*args)
                child.send('effect-committed' if loss == 'after' else 'intent-durable')
                child.recv()
            recovery.apply = interrupted
            backend.boot_application(config)
        process = multiprocessing.get_context('fork').Process(target=terminate_at_boundary)
        process.start()
        try:
            assert parent.poll(40)
            assert parent.recv() == ('effect-committed' if loss == 'after' else 'intent-durable')
            process.kill()
            process.join(10)
            assert process.exitcode == -signal.SIGKILL
        finally:
            if process.is_alive(): process.kill(); process.join(10)
            parent.close(); child.close()
    accepted = backend.boot_application(config)
    current_plan = controller.plan(linked['operation'])
    assert current_plan['inputs'] == prior['inputs']
    request = read(Path(current_plan['root'])/'request.json')
    assert backend.observe(current_plan,request,observer=ProjectionObservation(time.monotonic()+15)) == accepted['observed']
    current = backend.store(config,quiescent=False)
    pins = current['projections']['support-threads']
    assert pins[changed['pseudonym']]['blocked'] == 'revoked'
    assert pins[added['pseudonym']]['public'] == added['public']
    if feed:
        assert current['notifications'][CURSOR]['position'] == 1
        assert len([name for name in current['notifications'] if name.startswith(PREFIX)]) == 1
    assert current['records']['existing-proof'] == before['records']['existing-proof']
    assert controller.history(prior) == retained
    assert all(recovery.pending_markers(config).get(name) == value for name,value in preserved_pending.items())
    sealed = controller.history(current_plan)
    process = backend.process(current_plan)
    assert backend.boot_application(config) == accepted
    assert backend.process(current_plan) == process
    assert controller.history(current_plan) == sealed
    receipt = read(next(Path(current_plan['root']).glob('reconciliation-*-complete.json')))
    assert receipt['live_authority'] is False and receipt['dispatch'] is False
    observation(dict(case='linked-historical-reconciliation',expired=expired,pending_feed=feed,controller_death=loss,
        worker_uid=config['uid'],worker_state=backend.state(current_plan),operation=current_plan['operation'],
        before_sequence=pending['accepted_before']['support-bindings']['sequence'],
        pending_sequence=pending['snapshot']['sequence'],receipt=digest(receipt),pins_preserved=True,
        original_complete_preserved=True,modelled_volatile_loss=True,actual_reboot=False,
        unsettled_markers_preserved=len(preserved_pending),capture_permitted=False,
        full_installation_accepted=False))
