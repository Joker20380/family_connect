"""Run pinned remote closure steps once; recover replies through signed readback only."""
from pathlib import Path
import time

from control import mesh_host_rpc as rpc
from scripts.mesh_host_rpc import Peer, load
from scripts.mesh_closure_rpc import MAX_CLOCK_SKEW, ROLES, await_observation
from scripts.mesh_http_retirement import read, require, save

SCHEMA = 'fc-mesh-closure-step-v1'


def journal_document(path):
    raw = read(path)
    require(raw.endswith(b'\n'), 'REMOTE_CLOSURE_JOURNAL_DOCUMENT')
    return rpc.document(raw[:-1])


def route(plan, item):
    require(set(item) == {'kind', 'action', 'role', 'rpc', 'step_sha256'} and
            item['role'] in ROLES and rpc.hex_value(item['step_sha256']), 'REMOTE_CLOSURE_STEP_FIELDS')
    from scripts.mesh_closure_proof import ALLOWED_STEPS, REQUIRED
    require(item['kind'] in ALLOWED_STEPS and item['action'] in ALLOWED_STEPS[item['kind']] and
            (item['kind'] == 'proof' and item['role'] in REQUIRED or
             item['kind'] == 'http' and item['role'] == 'http' or
             item['kind'] in REQUIRED.get(item['role'], set())), 'REMOTE_CLOSURE_STEP_ROLE')
    binding = item['rpc']
    require(set(binding) == {'peer', 'preflight', 'execute'} and
            binding['preflight'] == 'closure-step-check' and binding['execute'] == 'closure-step',
            'REMOTE_CLOSURE_RPC_SCOPE')
    peer = Peer(load(binding['peer']['path'], binding['peer']['sha256']))
    participant = plan['participants'][ROLES[item['role']]]
    require(peer.config['target'] == participant['machine_id'] and
            peer.config['role'] == ROLES[item['role']], 'REMOTE_CLOSURE_PARTICIPANT')
    return peer, participant


def validate(plan, item, value, result):
    require(type(value) is dict and set(value) == {'schema', 'result', 'operation', 'manifest_sha256',
            'expires_at', 'kind', 'action', 'role', 'step_sha256', 'observed_at', 'value'} and
            value['schema'] == SCHEMA and value['result'] == result and
            all(value[name] == plan[name] for name in ('operation', 'manifest_sha256', 'expires_at')) and
            all(value[name] == item[name] for name in ('kind', 'action', 'role', 'step_sha256')) and
            type(value['observed_at']) in (int, float) and value['observed_at'] <= time.time(),
            'REMOTE_CLOSURE_RESULT_BINDING')
    require(value['value'] is None if result == 'CLOSURE_STEP_PREFLIGHT' else type(value['value']) is dict,
            'REMOTE_CLOSURE_RESULT_VALUE')
    return value


def preflight(plan, item, budget):
    peer, participant = route(plan, item)
    budget.remaining()
    started, monotonic_end = time.time(), time.monotonic()+MAX_CLOCK_SKEW
    answer = peer.call('observe', dict(name=item['rpc']['preflight'], value=item['step_sha256']),
                       participant['boot_id'])['body']['result']
    await_observation(answer['observed_at'], budget, monotonic_end)
    validate(plan, item, answer, 'CLOSURE_STEP_PREFLIGHT')
    require(started-MAX_CLOCK_SKEW <= answer['observed_at'] <= time.time() and
            time.time() >= started and time.monotonic() <= monotonic_end,
            'REMOTE_CLOSURE_PREFLIGHT_STALE')
    budget.remaining()
    return answer


def response(peer, participant, envelope, answer):
    request = rpc.verified(envelope, peer.key.public_key().public_bytes_raw().hex())
    body = rpc.verified(answer, peer.config['receipt_public'])
    require(body['purpose'] == rpc.PURPOSE and body['request_id'] == request['id'] and
            body['request_sha256'] == rpc.digest(rpc.canonical(request)) and
            body['identity'] == dict(machine_id=participant['machine_id'], boot_id=participant['boot_id'],
                role=peer.config['role'], generation=peer.config['generation'], config_sha256=peer.config['config_sha256'])
            and 'reconciliation' not in body, 'REMOTE_CLOSURE_SIGNED_RESPONSE')
    return body['result']


def execute(plan, item, prefix, budget):
    peer, participant = route(plan, item)
    request_path = Path(str(prefix)+'-rpc-request.json')
    response_path = Path(str(prefix)+'-rpc-response.json')
    budget.remaining()
    if request_path.exists():
        envelope = journal_document(request_path)
        request = rpc.verified(envelope, peer.key.public_key().public_bytes_raw().hex())
        require(request['action'] == item['rpc']['execute'] and request['payload'] == item['step_sha256'] and
                request['purpose'] == rpc.PURPOSE and request['controller'] == peer.config['controller'] and
                request['target'] == participant['machine_id'] and request['boot_id'] == participant['boot_id'] and
                request['generation'] == peer.config['generation'] and
                request['config_sha256'] == peer.config['config_sha256'], 'REMOTE_CLOSURE_REQUEST_CHANGED')
        if response_path.exists():
            answer = journal_document(response_path)
        else:
            observed = peer.call('result', request['id'], participant['boot_id'])['body']['result']
            require(observed['state'] == 'COMPLETED' and observed['replay_permitted'] is False and
                    observed['original_sha256'] == rpc.digest(rpc.canonical(request)),
                    'REMOTE_CLOSURE_UNKNOWN_NO_REPLAY')
            answer = observed['response']
    else:
        require(not response_path.exists(), 'REMOTE_CLOSURE_ORPHAN_RESPONSE')
        envelope = peer.request(item['rpc']['execute'], item['step_sha256'], participant['boot_id'])
        save(request_path, envelope)
        budget.remaining()
        answer = peer.exchange(envelope)
    value = response(peer, participant, envelope, answer)
    await_observation(value['observed_at'], budget)
    result = validate(plan, item, value, 'CLOSURE_STEP_EXECUTED')
    if not response_path.exists():
        save(response_path, answer)
    budget.remaining()
    return result['value']
