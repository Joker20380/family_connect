import ast
import errno
import fcntl
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from types import SimpleNamespace

import pytest

from control import mesh_host_rpc as rpc
from scripts import mesh_closure_rpc as domain
from scripts.mesh_host_rpc import Peer


def reader_fixture(tmp_path, monkeypatch):
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/closure_agent.py'
    tree = ast.parse(source.read_text())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'reader_proofs')
    common = dict(operation='isolated-test', manifest_sha256='a'*64, expires_at=int(time.time())+60,
                  retirement_sha256='b'*64, participants={role: dict(boot_id=role) for role in ('RU', 'NL1', 'NL2')})
    hosts = {}
    for role, proofs in [('RU', ('RU', 'cohort')), ('NL1', ('NL1', 'chat')), ('NL2', ('NL2',))]:
        path = tmp_path/(role+'.json')
        path.write_text(json.dumps(dict(role=role)))
        hosts[role] = dict(plan=common, proofs={name: dict(sha256=rpc.digest(name.encode())) for name in proofs},
                           sequence=[{}], binding=dict(path=str(path)))

    class Denied:
        def __init__(self, config):
            pass

        def call(self, *arguments):
            raise subprocess.CalledProcessError(75, ['synthetic'])

    namespace = dict(guard=lambda: None, ROLE='RU', ROOT=tmp_path, native=SimpleNamespace(ROOT=tmp_path),
                     reader_peer=lambda role, value: value['binding'], json=json, Path=Path, Peer=Denied,
                     host=SimpleNamespace(proof_name=lambda role: role), domain=domain,
                     closure=SimpleNamespace(http=SimpleNamespace(Budget=domain.Budget)), rpc=rpc,
                     subprocess=subprocess)
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
    return namespace['reader_proofs'], hosts


def test_reader_direct_and_nested_calls_do_not_compete_for_real_dispatch_locks(tmp_path, monkeypatch):
    reader, hosts = reader_fixture(tmp_path, monkeypatch)
    rendezvous = threading.Barrier(3)
    direct_locked, nested_attempted = threading.Event(), threading.Event()
    calls, budgets, phases = [], [], []
    original_batch = domain.batch
    monkeypatch.setattr(rpc, 'private', lambda path, **keywords: Path(path))

    def endpoint(participant):
        peer = object.__new__(Peer)
        peer.root = tmp_path/('outbound-'+participant)
        peer.root.mkdir(exist_ok=True)
        peer.request = lambda action, payload, boot: payload
        peer.exchange = transport
        return peer

    def transport(payload):
        selected, nested = payload
        calls.append((selected, nested))
        if nested:
            return None
        if selected in ('RU', 'NL1', 'NL2'):
            if selected == 'NL1':
                direct_locked.set()
            rendezvous.wait(timeout=5)
            if selected == 'NL1':
                assert nested_attempted.wait(timeout=5)
        if selected == 'cohort':
            assert direct_locked.wait(timeout=5)
            try:
                for child in ('NL1', 'NL2', 'chat'):
                    endpoint(domain.ROLES[child]).call('observe', (child, True), None)
            finally:
                nested_attempted.set()

    def batch(plan, bindings, budget, **keywords):
        phases.append(tuple(bindings))
        budgets.append(budget)
        if 'cohort' not in bindings:
            nested_attempted.set()
        return original_batch(plan, bindings, budget, **keywords)

    def deliver(plan, selected, binding, budget):
        assert binding['sha256'] == rpc.digest(selected.encode())
        endpoint(domain.ROLES[selected]).call('observe', (selected, False), None)
        return binding['sha256'], dict(result='CLOSED')

    monkeypatch.setattr(domain, 'batch', batch)
    monkeypatch.setattr(domain, 'deliver', deliver)
    result = reader(hosts)
    expected = [name for value in hosts.values() for name in value['proofs']]
    assert list(result['proofs']) == expected
    assert result['proofs'] == {name: rpc.digest(name.encode()) for name in expected}
    assert phases == [('RU', 'NL1', 'chat', 'NL2'), ('cohort',)]
    assert budgets[0] is budgets[1]
    assert [name for name, nested in calls if nested] == ['NL1', 'NL2', 'chat']
    assert result['business_denied'] is True


def test_peer_refuses_genuinely_external_dispatch_lock(tmp_path, monkeypatch):
    peer = object.__new__(Peer)
    peer.root = tmp_path
    monkeypatch.setattr(rpc, 'private', lambda path, **keywords: Path(path))
    peer.request = lambda *arguments: pytest.fail('must not dispatch')
    descriptor = os.open(tmp_path/'dispatch.lock', os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError) as failure:
            peer.call('observe', {}, None)
        assert failure.value.errno in (errno.EAGAIN, errno.EACCES)
        assert rpc.failure_diagnostic(failure.value)['stage'] == 'lock_acquisition'
        assert rpc.failure_diagnostic(failure.value)['category'] == 'lock_contention'
    finally:
        os.close(descriptor)


@pytest.mark.parametrize('bad', ['missing', 'duplicate', 'hash', 'deadline', 'missing-result'])
def test_reader_preserves_complete_bindings_and_one_deadline(tmp_path, monkeypatch, bad):
    reader, hosts = reader_fixture(tmp_path, monkeypatch)
    if bad == 'missing':
        del hosts['NL1']['proofs']['chat']
    if bad == 'duplicate':
        hosts['NL2']['proofs']['RU'] = hosts['RU']['proofs']['RU']
    calls = []
    original_batch = domain.batch

    def batch(plan, bindings, budget, **keywords):
        calls.append(tuple(bindings))
        result = original_batch(plan, bindings, budget, **keywords)
        if bad == 'deadline':
            budget.monotonic_end = time.monotonic()-1
        if bad == 'missing-result':
            result.pop('chat', None)
        return result

    def deliver(plan, selected, binding, budget):
        return ('f'*64 if bad == 'hash' else binding['sha256']), dict(result='CLOSED')

    monkeypatch.setattr(domain, 'batch', batch)
    monkeypatch.setattr(domain, 'deliver', deliver)
    with pytest.raises((AssertionError, ValueError)) as failure:
        reader(hosts)
    if bad in ('missing', 'duplicate'):
        assert not calls
    if bad == 'deadline':
        assert str(failure.value) == 'RETIREMENT_DEADLINE_EXCEEDED'
