"""Read and deliver actual host-local closure proofs; never close, settle or activate."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import math
import os
from pathlib import Path
import sys
import time

if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import mesh_host_rpc as rpc
from scripts import mesh_closure_proof as closure
from scripts import mesh_whole_state as whole
from scripts.mesh_host_rpc import Peer, load
from scripts.mesh_http_retirement import Budget, read, require, save

ROLES = {'http': 'RU', 'cohort': 'RU', 'RU': 'RU', 'NL1': 'NL1', 'NL2': 'NL2', 'chat': 'NL1'}
SCHEMA = 'fc-mesh-domain-closure-observation-v1'
MAX_CLOCK_SKEW = 5
MAX_READBACK_SECONDS = 90


def await_observation(observed_at, budget, monotonic_end=None):
    require(type(observed_at) in (int, float) and math.isfinite(observed_at),
            'RPC_CLOSURE_OBSERVATION_CLOCK')
    previous = time.time()
    require(observed_at-previous <= MAX_CLOCK_SKEW, 'RPC_CLOSURE_CLOCK_SKEW')
    deadline = min(time.monotonic()+MAX_CLOCK_SKEW,
                   math.inf if monotonic_end is None else monotonic_end)
    while True:
        remaining = min(budget.remaining(), deadline-time.monotonic())
        current = time.time()
        require(current >= previous and remaining > 0, 'RPC_CLOSURE_CLOCK_WINDOW')
        if observed_at <= current:
            return
        time.sleep(min(observed_at-current, remaining, .05))
        previous = current


def sealed_proof(raw):
    require(type(raw) is bytes and len(raw) <= rpc.LIMIT//16 and raw.endswith(b'\n'),
            'RPC_CLOSURE_DOCUMENT_BOUNDS')
    return rpc.document(raw[:-1])


def validate(plan, role, binding, raw, current, budget):
    require(role in ROLES, 'RPC_CLOSURE_ROLE')
    saved = sealed_proof(raw)
    require(raw == rpc.canonical(saved)+b'\n' and
            binding['sha256'] in (None, rpc.digest(raw)), 'RPC_CLOSURE_SEALED_BYTES')
    require(type(current) is dict and
            dict(current, observed_at=saved['observed_at']) == saved, 'RPC_CLOSURE_LIVE_CHANGED')
    proof_plan = dict(plan, proofs={role: dict(binding, sha256=rpc.digest(raw))})
    whole.proofs_read(proof_plan, budget, delivered={role: raw})
    require(type(current['observed_at']) in (int, float) and
            0 <= time.time()-current['observed_at'] <= 5, 'RPC_CLOSURE_OBSERVATION_STALE')
    budget.remaining()


def observe(config, payload):
    require(os.geteuid() == 0 and payload is None and set(config) == {
        'schema', 'role', 'plan', 'producer', 'proof'}, 'RPC_CLOSURE_LOCAL_CONFIG')
    role, plan = config['role'], config['plan']
    require(config['schema'] == SCHEMA and role in ROLES, 'RPC_CLOSURE_ROLE')
    participant = plan['participants'][ROLES[role]]
    machine, boot = rpc.MACHINE.read_text().strip(), rpc.BOOT.read_text().strip()
    require(participant == dict(machine_id=machine, boot_id=boot), 'RPC_CLOSURE_LOCAL_MACHINE_BOOT')
    require(type(plan['expires_at']) is int and 0 < plan['expires_at']-time.time() <= 600,
            'RPC_CLOSURE_PLAN_EXPIRED')
    budget = Budget(plan['expires_at'])
    producer = config['producer']
    if role == 'http':
        current = closure.http_observe(plan, producer)
    else:
        child, child_config, unused = closure.config_read(Path(producer['root']), producer['plan_sha256'])
        closure.shared(plan, child)
        require(child_config['role'] == role and child['participants'][ROLES[role]] == participant,
                'RPC_CLOSURE_PRODUCER_BINDING')
        current = closure.observe(Path(producer['root']), producer['plan_sha256'])
    raw = read(config['proof']['path'])
    validate(plan, role, config['proof'], raw, current, budget)
    require(boot == rpc.BOOT.read_text().strip(), 'RPC_CLOSURE_BOOT_CHANGED')
    return dict(schema=SCHEMA, result='LIVE_CLOSURE_OBSERVED', role=role, machine_id=machine,
                boot_id=boot, sealed=base64.b64encode(raw).decode(), current=current)


def fetch(plan, role, binding, budget):
    require(role in ROLES and 'producer' not in binding and 'namespace' not in binding,
            'RPC_CLOSURE_NO_FOREIGN_RUNTIME')
    route = binding['rpc']
    require(set(route) == {'peer', 'observation'}, 'RPC_CLOSURE_ROUTE')
    peer = Peer(load(route['peer']['path'], route['peer']['sha256']))
    participant = plan['participants'][ROLES[role]]
    require(peer.config['target'] == participant['machine_id'] and peer.config['role'] == ROLES[role],
            'RPC_CLOSURE_PEER_ROLE')
    budget.remaining()
    started = time.time()
    monotonic_end = time.monotonic()+min(MAX_READBACK_SECONDS, budget.remaining())
    answer = peer.call('observe', dict(name=route['observation'], value=None), participant['boot_id'])['body']
    budget.remaining()
    require(time.time() >= started and time.monotonic() <= monotonic_end, 'RPC_CLOSURE_CLOCK_WINDOW')
    value, identity = answer['result'], answer['identity']
    require(set(value) == {'schema', 'result', 'role', 'machine_id', 'boot_id', 'sealed', 'current'} and
            value['schema'] == SCHEMA and value['result'] == 'LIVE_CLOSURE_OBSERVED' and
            value['role'] == role and value['machine_id'] == identity['machine_id'] == participant['machine_id'] and
            value['boot_id'] == identity['boot_id'] == participant['boot_id'] and
            identity['role'] == ROLES[role], 'RPC_CLOSURE_RESPONSE_IDENTITY')
    raw = base64.b64decode(value['sealed'], validate=True)
    await_observation(sealed_proof(raw)['observed_at'], budget, monotonic_end)
    await_observation(value['current']['observed_at'], budget, monotonic_end)
    validate(plan, role, binding, raw, value['current'], budget)
    require(started-MAX_CLOCK_SKEW <= value['current']['observed_at'] <= time.time() and
            time.time() >= started and time.monotonic() <= monotonic_end,
            'RPC_CLOSURE_FRESH_READBACK')
    return raw, value['current']


def deliver(plan, role, binding, budget):
    raw, current = fetch(plan, role, binding, budget)
    destination = Path(binding['path'])
    closure.cohort.secure_directory(destination.parent)
    if not destination.exists():
        budget.remaining()
        save(destination, sealed_proof(raw))
    require(read(destination) == raw, 'RPC_CLOSURE_DELIVERY_CONFLICT')
    budget.remaining()
    return rpc.digest(raw), current


def batch(plan, bindings, budget, *, delivery=False):
    require(type(bindings) is dict and bindings and set(bindings) <= set(ROLES), 'RPC_CLOSURE_BATCH_ROLES')
    grouped = {}
    destinations = set()
    for role, binding in bindings.items():
        require('rpc' in binding and 'producer' not in binding and 'namespace' not in binding,
                'RPC_CLOSURE_NO_FOREIGN_RUNTIME')
        if delivery:
            destination = str(Path(binding['path']).resolve())
            require(destination not in destinations, 'RPC_CLOSURE_BATCH_DESTINATION')
            destinations.add(destination)
        grouped.setdefault(ROLES[role], []).append((role, binding))
    budget.remaining()

    def observe_host(items):
        values = {}
        for role, binding in items:
            budget.remaining()
            values[role] = (deliver if delivery else fetch)(plan, role, binding, budget)
        return values

    result = {}
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(observe_host, items) for items in grouped.values()]
        for future in futures:
            result.update(future.result())
    budget.remaining()
    return {role: result[role] for role in bindings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    arguments = parser.parse_args()
    config = load(arguments.config, arguments.sha256)
    payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
    sys.stdout.buffer.write(rpc.canonical(observe(config, payload)))


if __name__ == '__main__':
    main()
