"""One-shot operator delivery through the admitted adapter's pinned root SSH path.

No credentials are sent to RU. The RU lock holder writes a challenge, while the
operator reads NL facts and deposits one bounded response. This is not a native
credential RPC and cannot acquire, prepare, promote or issue credentials.
"""
import concurrent.futures
import json
from pathlib import Path
import secrets
import time

from runtime14_preacquire_verifier import canonical, digest, read_root_file, require

PROTOCOL = 'runtime14-preowner-new-adapter-delivery-v1'
LIMIT = 1_000_000
REMOTE_READER = '''
import sys, types
require(os.geteuid()==0,'ROOT_REQUIRED')
for name in ('runtime14_preacquire_verifier','runtime14_preowner_observe'):
 raw=P['sources'][name].encode()
 require(hashlib.sha256(raw).hexdigest()==P['hashes'][name],'READER_BYTES')
 module=types.ModuleType(name);module.__file__='<sealed-operator-reader>'
 sys.modules[name]=module
 exec(compile(raw,module.__file__,'exec'),module.__dict__)
started=time.time()
reading=sys.modules['runtime14_preowner_observe'].observe(P['request'])
print(json.dumps(dict(binding=P['binding'],reading=reading,remote_interval=[started,time.time()])))
'''
MAILBOX_READ = '''
require(os.geteuid()==0,'ROOT_REQUIRED')
path=Path(P['mailbox'])/'request.json'
print(json.dumps(dict(request=json.loads(secure_read(path)) if path.exists() else None)))
'''
MAILBOX_WRITE = '''
require(os.geteuid()==0,'ROOT_REQUIRED')
directory=Path(P['mailbox'])
request=json.loads(secure_read(directory/'request.json'))
require(request==P['request'] and time.time()<request['expires_at'],'DELIVERY_REQUEST_CHANGED_OR_EXPIRED')
raw=canonical(P['response'])
require(len(raw)<1000000,'DELIVERY_SIZE')
temporary=directory/('response-'+hashlib.sha256(raw).hexdigest()+'.partial')
descriptor=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
try:
 with os.fdopen(os.dup(descriptor),'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
finally:os.close(descriptor)
os.link(temporary,directory/'response.json',follow_symlinks=False)
temporary.unlink()
descriptor=os.open(directory,os.O_DIRECTORY)
try:os.fsync(descriptor)
finally:os.close(descriptor)
print(json.dumps(dict(result='DELIVERED_NOT_TERMINAL',sha256=hashlib.sha256(raw).hexdigest())))
'''


def binding(scope, phase, challenge, sequence):
    return dict(protocol=PROTOCOL, operation=scope['operation'], transaction_sha256=scope['transaction_sha256'],
        scope_sha256=digest(canonical(scope)), phase=phase, challenge=challenge, sequence=sequence,
        created_at=scope['created_at'], expires_at=scope['expires_at'])


def validate_response(scope, request, response, now):
    require(set(response) == {'request', 'participants'} and response['request'] == request, 'DELIVERY_BINDING')
    require(set(response['participants']) == {'NL', 'NL2'}, 'DELIVERY_PARTICIPANTS')
    require(scope['created_at'] <= request['requested_at'] <= now < scope['expires_at'], 'DELIVERY_EXPIRED')
    result = {}
    for role, value in response['participants'].items():
        target = scope['observer']['targets'][role]
        expected = dict(request, role=role, target=target,
            reader_hashes=scope['observer']['reader_hashes'], config_sha256=scope['participants'][role]['config_sha256'])
        require(value['binding'] == expected, 'DELIVERY_TARGET_OR_CHALLENGE')
        start, end = value['authenticated_interval']
        remote_start, remote_end = value['remote_interval']
        require(request['requested_at'] <= start <= remote_start <= value['reading']['observed_at']
            <= remote_end <= end <= now < scope['expires_at'], 'DELIVERY_INTERVAL')
        require(value['reading']['nonce'] == request['challenge'], 'DELIVERY_NONCE')
        require(value['reading']['config_sha256'] == expected['config_sha256'], 'DELIVERY_CONFIG')
        require(value['reading']['operation'] == scope['operation'] and value['reading']['role'] == role
            and value['reading']['source'] == scope['sources'][role], 'DELIVERY_READER_ROLE')
        for field in ('runtime', 'config_path', 'state'):
            require(value['reading'][field] == scope['participants'][role][field], 'DELIVERY_RESOURCE_PATH')
        result[role] = dict(value['reading'], delivery=value)
    return result


def wait_observations(scope, phase='post-intent', sequence=1):
    from credential_renewal import atomic
    observer = scope['observer']
    require(observer['protocol'] == PROTOCOL and digest(read_root_file(__file__)) == observer['source_sha256'],
        'DELIVERY_SOURCE')
    directory = Path(observer['mailbox'])
    require(directory.parent == Path(scope['coordinator']) and directory.name == 'delivery-' + scope['nonce'],
        'DELIVERY_PATH')
    directory.mkdir(mode=0o700)
    request = dict(binding(scope, phase, secrets.token_hex(16), sequence), requested_at=time.time())
    atomic(directory / 'request.json', canonical(request))
    while time.time() < scope['expires_at']:
        response_path = directory / 'response.json'
        if response_path.exists():
            raw = read_root_file(response_path, 0o600)
            require(len(raw) < LIMIT, 'DELIVERY_SIZE')
            response = json.loads(raw)
            readings = validate_response(scope, request, response, time.time())
            atomic(directory / 'accepted.json', canonical(dict(request_sha256=digest(canonical(request)),
                response_sha256=digest(raw), accepted_at=time.time(), result='OBSERVATIONS_NOT_TERMINAL')))
            return readings
        time.sleep(min(0.02, max(0, scope['expires_at'] - time.time())))
    raise ValueError('DELIVERY_TIMEOUT_UNKNOWN_HOLDS_REQUIRED')


def collect(route, plan, scope, request, role, sources, evidence):
    observer = scope['observer']
    target = observer['targets'][role]
    route_role = 'NL1' if role == 'NL' else role
    require(target == 'root@' + route.HOSTS[route_role], 'ADAPTER_TARGET')
    hashes = {name: digest(raw.encode()) for name, raw in sources.items()}
    require(hashes == observer['reader_hashes'], 'ADAPTER_READER_BYTES')
    original = scope['participants'][role]
    payload = dict(request={key: original[key] for key in ('runtime', 'config_sha256')}, sources=sources, hashes=hashes,
        binding=dict(request, role=role, target=target, reader_hashes=hashes, config_sha256=original['config_sha256']))
    payload['request'].update(operation=scope['operation'], nonce=request['challenge'], role=role,
        config=original['config_path'])
    started = time.time()
    require(started < scope['expires_at'], 'ADAPTER_SCOPE_EXPIRED')
    result = route.remote_json(plan, route_role, REMOTE_READER, payload,
        timeout=scope['expires_at'] - started, interpreter=observer['interpreters'][role], evidence_dir=evidence)
    result['authenticated_interval'] = [started, time.time()]
    return result


def deliver(route, plan, scope, sources, evidence):
    observer = scope['observer']
    require(observer['protocol'] == PROTOCOL, 'ADAPTER_PROTOCOL')
    require(plan['created_at'] <= scope['created_at'] <= time.time() < scope['expires_at']
        <= min(scope['created_at'] + 30, plan['forward_expires_at'] - 300), 'ADAPTER_ADMISSION_WINDOW')
    deadline = time.monotonic() + scope['expires_at'] - time.time()
    require(observer['adapter_plan_sha256'] == plan['_sha256'], 'ADAPTER_PLAN')
    require(observer['adapter_argv'] == {role: route._ssh_argv(plan, role) for role in ('RU', 'NL1', 'NL2')},
        'ADAPTER_ARGV_CHANGED')
    while time.time() < scope['expires_at'] and time.monotonic() < deadline:
        result = route.remote_json(plan, 'RU', MAILBOX_READ, dict(mailbox=observer['mailbox']),
            timeout=scope['expires_at'] - time.time(), interpreter=observer['interpreters']['RU'], evidence_dir=evidence)
        request = result['request']
        if request is not None:
            expected = binding(scope, request['phase'], request['challenge'], request['sequence'])
            require(request == dict(expected, requested_at=request['requested_at'])
                and request['phase'] in ('post-intent', 'reconcile-A', 'reconcile-B', 'reconcile-C')
                and request['sequence'] == 1, 'ADAPTER_REQUEST')
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                futures = {role: pool.submit(collect, route, plan, scope, request, role, sources, evidence)
                    for role in ('NL', 'NL2')}
                response = dict(request=request, participants={role: future.result() for role, future in futures.items()})
            validate_response(scope, request, response, time.time())
            return route.remote_json(plan, 'RU', MAILBOX_WRITE,
                dict(mailbox=observer['mailbox'], request=request, response=response),
                timeout=scope['expires_at'] - time.time(), interpreter=observer['interpreters']['RU'], evidence_dir=evidence)
        time.sleep(0.05)
    raise ValueError('OPERATOR_DELIVERY_EXPIRED_UNKNOWN')


def main():
    import argparse
    import importlib.util
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adapter-context', required=True, type=Path)
    parser.add_argument('--adapter-context-sha256', required=True)
    parser.add_argument('--scope', required=True, type=Path)
    parser.add_argument('--scope-sha256', required=True)
    parser.add_argument('--evidence', required=True, type=Path)
    args = parser.parse_args()
    context_raw, scope_raw = args.adapter_context.read_bytes(), args.scope.read_bytes()
    require(digest(context_raw) == args.adapter_context_sha256 and digest(scope_raw) == args.scope_sha256,
        'OPERATOR_INPUT_BINDING')
    scope = json.loads(scope_raw)
    require(scope['created_at'] <= time.time() < scope['expires_at'] <= scope['created_at'] + 30, 'OPERATOR_SCOPE_EXPIRED')
    require(digest(Path(__file__).read_bytes()) == scope['observer']['source_sha256'], 'OPERATOR_SOURCE_BINDING')
    spec = importlib.util.spec_from_file_location('sealed_operator_context', args.adapter_context)
    module = importlib.util.module_from_spec(spec)
    exec(compile(context_raw, str(args.adapter_context), 'exec'), module.__dict__)
    sources = {name: Path(__file__).with_name(name + '.py').read_text()
        for name in ('runtime14_preacquire_verifier', 'runtime14_preowner_observe')}
    args.evidence.mkdir(mode=0o700)
    print(json.dumps(deliver(module.route, module.PLAN, scope, sources, args.evidence), sort_keys=True))


if __name__ == '__main__':
    main()
