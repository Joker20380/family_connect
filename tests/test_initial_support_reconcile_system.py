"""Real UID/systemd linked start; volatile loss/boot selection is fixture-modelled."""
from copy import deepcopy
import json
import multiprocessing
import os
from pathlib import Path
import signal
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
        full_installation_accepted=False))
