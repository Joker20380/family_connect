from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import control_ha_legacy_mailbox as endpoint
from scripts.control_ha_initial import read, save
from scripts.control_ha_mailbox_control import sha


@pytest.fixture
def protocol(tmp_path, monkeypatch):
    initial = tmp_path/'initial.json'
    save(initial, {'unit-test-protocol-only': True})
    state = SimpleNamespace(activations=0, preparations=0, admission='CLOSED', invalidated=True, partial=False)
    controller = object.__new__(endpoint.Endpoint)
    controller.path = tmp_path/'endpoint.json'
    controller.plan = dict(initial=str(initial), prefix='legacy-'+'a'*32)
    manifest = dict(schema=1, generation='b'*64, support_public='c'*128,
                    owner_binding_sha256='d'*64, replacement_plan_sha256='e'*64)
    request = dict(previous=str(initial), manifest=manifest)
    root = tmp_path/(controller.plan['prefix']+'-'+manifest['generation'])
    def prepare(previous, target, manifest_path):
        state.preparations += 1
        target.mkdir(mode=0o700)
        save(target/'manifest.json', read(manifest_path))
        if not state.partial:
            save(target/'rollover.json', dict(previous=previous, previous_sha256=sha(previous)))
            save(target/'control.json', {'unit-test-protocol-only': True})
    def activate(target):
        state.activations += 1
        save(target/'predecessor-reclosure.json', dict(observed=dict(fence=dict(new_link_admission='CLOSED',
            opening_invalidated=state.invalidated, in_process_drained=True, accepted_target_work=0))))
        save(target/'advanced.json', {'unit-test-protocol-only': True})
    def observe(controller, action):
        assert action == 'observe'
        return dict(observed=dict(ticket=dict(manifest_sha256=sha(root/'manifest.json')),
                                  fence=dict(new_link_admission=state.admission)))
    monkeypatch.setattr(endpoint, 'GenerationControl', lambda path: path)
    monkeypatch.setattr(endpoint.rollover, 'STATE_ROOT', tmp_path)
    monkeypatch.setattr(endpoint.rollover, 'prepare', prepare)
    monkeypatch.setattr(endpoint.rollover, 'activate', activate)
    monkeypatch.setattr(endpoint.rollover, 'call', observe)
    return controller, request, state, root


def test_remote_repeat_reads_actual_open_generation_without_reclosure(protocol):
    controller, request, state, root = protocol
    result = controller.transition(request)
    assert result['plan'] == str(root/'control.json')
    prior = (root/'predecessor-reclosure.json').read_bytes()
    state.admission = 'OPEN_LOCAL_ONLY'
    assert controller.transition(request)['observed']['observed']['fence']['new_link_admission'] == 'OPEN_LOCAL_ONLY'
    assert state.preparations == state.activations == 1
    assert (root/'predecessor-reclosure.json').read_bytes() == prior


def test_remote_partial_preparation_remains_unknown_not_repeated(protocol):
    controller, request, state, root = protocol
    state.partial = True
    with pytest.raises(ValueError, match='PREPARATION_UNKNOWN'):
        controller.transition(request)
    with pytest.raises(ValueError, match='PREPARATION_UNKNOWN'):
        controller.transition(request)
    assert state.preparations == 1 and state.activations == 0


def test_closed_without_invalidation_is_not_a_completed_reclosure(protocol):
    controller, request, state, root = protocol
    state.invalidated = False
    with pytest.raises(ValueError, match='RECLOSURE_REQUIRED'):
        controller.transition(request)


def test_remote_foreign_predecessor_cannot_be_substituted(protocol):
    controller, request, state, root = protocol
    request['previous'] = str(root/'foreign.json')
    with pytest.raises(ValueError, match='LINEAGE'):
        controller.transition(request)
    assert state.preparations == state.activations == 0
