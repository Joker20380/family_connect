import copy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.control_ha_initial import Initial, SCHEMA, digest, read, save, serialized
from scripts.control_ha_mailbox_startup import Startup
from scripts.control_ha_initial_mailbox import InitialStartup


class Backend:
    def __init__(self):
        self.boot_id = 'boot-a'
        self.alive = None
        self.authority = None
        self.accepted = None
        self.starts = 0
        self.effects = 0
        self.fail = None
        self.configuration = {'store': 'existing', 'mailbox': 'existing'}
        self.data = b'existing nonempty encrypted identity and business data'

    def preflight(self, configuration):
        if configuration != self.configuration:
            raise ValueError('INITIAL_INPUT_MISSING')
        if self.alive:
            raise ValueError('INITIAL_WRITER_PRESENT')
        return dict(resources=['a'*64, 'b'*64], custody={'scope':'isolated-synthetic'}, archive_sha256='c'*64)

    def boot(self):
        return self.boot_id

    def validate(self, plan):
        if plan['configuration'] != self.configuration:
            raise ValueError('INITIAL_INPUT_CHANGED')

    def stage(self, plan):
        self.trip('stage')

    def trip(self, name):
        if self.fail == name:
            self.fail = None
            raise ConnectionError('LOST_RESPONSE_' + name.upper())

    def process(self, plan):
        return self.alive

    def start(self, plan):
        self.starts += 1
        self.alive = dict(pid=123, start=str(self.starts), boot=self.boot_id, command=digest(plan), cgroup='d'*64)
        self.trip('start')

    def authorize(self, plan, authority):
        if self.authority is not None and self.authority != authority:
            raise ValueError('INITIAL_AUTHORITY_CHANGED')
        self.authority = authority
        self.trip('authority')

    def ready(self, plan, process):
        return self.authority['binding'] == self.alive == process

    def ticket(self, plan):
        return dict(operation=plan['operation'], generation=plan['generation'], boot=self.boot_id)

    def consume(self, plan, request):
        if self.accepted is None:
            self.effects += 1
            self.accepted = request
        assert self.accepted == request
        self.trip('consume')

    def observe(self, plan, request):
        if self.accepted != request or self.alive != request['witness']['candidate_binding']:
            raise ValueError('INITIAL_OBSERVATION_CHANGED')
        return dict(binding=self.alive, request_sha256=digest(request), capture_permitted=False)

    def wait(self, duration):
        raise ValueError('INITIAL_START_UNKNOWN')

    def absence(self, plan):
        if self.alive:
            raise ValueError('INITIAL_WRITER_PRESENT')
        return dict(authority_unusable=True, writers_absent=True, mailbox_closed_or_absent=True,
                    boot=self.boot_id, reason='NEW_BOOT')


@pytest.fixture
def setup(tmp_path):
    root=tmp_path/'registry'
    root.mkdir(mode=0o700)
    backend=Backend()
    return Initial(root, backend), backend


@pytest.mark.parametrize('failure', ['stage','start','authority','consume'])
def test_initial_loss_reconciles_without_repeated_effects(setup, failure):
    controller, backend = setup
    plan = controller.prepare(backend.configuration, '1'*32)
    before = backend.data
    backend.fail = failure
    with pytest.raises(ConnectionError):
        controller.run(plan['operation'])
    result = controller.run(plan['operation'])
    receipts = controller.history(plan)
    assert result['result'] == 'INITIAL_SUPPORT_COMPLETE'
    assert controller.run(plan['operation']) == result
    assert controller.history(plan) == receipts
    assert backend.starts == backend.effects == 1 and backend.data == before
    assert any(name.startswith('unknown-') for name in receipts)
    assert 'old_binding' not in json.dumps(plan)


def test_initial_missing_input_does_not_stage_or_mutate(setup):
    controller, backend = setup
    with pytest.raises(ValueError, match='INITIAL_INPUT_MISSING'):
        controller.prepare({}, '1'*32)
    assert not (controller.registry/'active.json').exists() and backend.starts == 0
    assert backend.data == b'existing nonempty encrypted identity and business data'


def test_cross_operation_selection_and_global_lock(setup):
    controller, backend = setup
    controller.prepare(backend.configuration, '1'*32)
    with pytest.raises(ValueError, match='INITIAL_TARGET_ALREADY_OWNED'):
        controller.prepare(backend.configuration, '2'*32)
    with serialized(controller.registry):
        with pytest.raises(ValueError, match='INITIAL_CONTROLLER_BUSY'):
            controller.prepare(backend.configuration, '1'*32)
    assert backend.starts == 0


def test_separate_controller_process_cannot_lock_same_registry(setup):
    controller, backend = setup
    script = ('import sys;from pathlib import Path;from scripts.control_ha_initial import serialized;'
              '\nwith serialized(Path(sys.argv[1])): raise AssertionError("CONCURRENT_CONTROLLER")')
    with serialized(controller.registry):
        result = subprocess.run([sys.executable,'-c',script,str(controller.registry)], capture_output=True, timeout=5)
    assert result.returncode != 0 and b'INITIAL_CONTROLLER_BUSY' in result.stderr


def test_new_boot_has_typed_predecessor_and_no_receipt_rewrite(setup):
    controller, backend = setup
    old = controller.prepare(backend.configuration, '1'*32)
    controller.run(old['operation'])
    previous = controller.history(old)
    backend.alive, backend.authority, backend.accepted = None, None, None
    backend.boot_id = 'boot-b'
    with pytest.raises(ValueError, match='INITIAL_BOOT_CHANGED'):
        controller.run(old['operation'])
    refusal_history = controller.history(old)
    assert all(refusal_history[name] == value for name,value in previous.items())
    new = controller.prepare(backend.configuration, '2'*32, predecessor=old['operation'])
    assert new['generation'] != old['generation']
    result = controller.run(new['operation'])
    assert result['observed']['binding']['boot'] == 'boot-b'
    assert controller.history(old) == refusal_history
    assert backend.starts == backend.effects == 2


def test_missing_process_after_intent_stays_unknown(setup):
    controller, backend = setup
    plan = controller.prepare(backend.configuration, '1'*32)
    save(Path(plan['root'])/'start-intent.json',dict(plan_sha256=digest(plan),boot=plan['boot']))
    with pytest.raises(ValueError, match='INITIAL_START_UNKNOWN'):
        controller.run(plan['operation'])
    assert backend.starts == 0 and backend.effects == 0


def test_conflicting_authority_and_completed_process_refuse(setup):
    controller, backend = setup
    plan = controller.prepare(backend.configuration, '1'*32)
    controller.run(plan['operation'])
    accepted = (Path(plan['root'])/'complete.json').read_bytes()
    backend.alive = dict(backend.alive, start='other')
    with pytest.raises(ValueError, match='INITIAL_OBSERVATION_CHANGED'):
        controller.run(plan['operation'])
    assert (Path(plan['root'])/'complete.json').read_bytes() == accepted and backend.starts == 1


def test_initial_never_accepts_replacement_shape(setup):
    controller, backend = setup
    plan = controller.prepare(backend.configuration, '1'*32)
    path = Path(plan['root'])/'plan.json'
    save(path, dict(plan,schema=1,old_binding={}),replace=True)
    with pytest.raises(ValueError, match='INITIAL_PLAN'):
        controller.run(plan['operation'])
    assert backend.starts == 0


def test_mailbox_history_types_do_not_fallback(tmp_path):
    manifest=dict(schema=SCHEMA,operation='1'*32,generation='2'*64,target_sha256='3'*64,plan_sha256='4'*64,
                  input_sha256='5'*64,custody_sha256='6'*64,archive_sha256='7'*64,
                  support_public='8'*128,support_uid=os.geteuid())
    path=tmp_path/'manifest.json'
    path.write_text(json.dumps(manifest));path.chmod(0o600)
    initial=InitialStartup(path,owner_uid=os.geteuid())
    ticket=initial.ticket()
    assert ticket['schema']==SCHEMA and 'owner_binding_sha256' not in ticket
    with pytest.raises(ValueError,match='MANIFEST_SHAPE'):
        Startup(path,owner_uid=os.geteuid())
    path.write_text(json.dumps(dict(schema=1,generation='2'*64,support_public='8'*128,
        owner_binding_sha256='3'*64,replacement_plan_sha256='4'*64)))
    with pytest.raises(ValueError,match='INITIAL_MAILBOX_SCHEMA'):
        InitialStartup(path,owner_uid=os.geteuid())
