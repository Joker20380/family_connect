"""Disposable stdio transport, exact baseline node, systemd Barrier double."""
import base64
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys


def main():
    os.umask(0o077)
    configuration = json.loads(Path(sys.argv[1]).read_bytes())
    runtime = Path(configuration['runtime'])
    api = Path(configuration['api'])
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in runtime.glob('*.py')}
    checksum = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert checksum == 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
    assert hashlib.sha256(api.read_bytes()).hexdigest() == '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'
    sys.path[:0] = [str(runtime), str(api)]
    for name in hashes:
        module = importlib.import_module(name[:-3])
        assert Path(module.__file__).resolve() == runtime / name
    from credential_renewal import Validator, Rejected, canonical
    from control.friends.restricted import delegation
    from node import dispatch
    from production_node import ProductionNode
    from test_activated_maintenance import Barrier
    clock = lambda: configuration['now']
    live = Path(configuration['live'])
    barrier = Barrier('NL', live, clock, configuration['family'], configuration['gateway'])
    node = ProductionNode('NL', live, Path(configuration['state']),
        Validator(base64.b64decode(configuration['anchor']), delegation, all_activated=True),
        clock=clock, barrier=barrier, profile_uid=os.geteuid(),
        gateway_ids=configuration['gateway_ids'], gateway_slot=configuration['slot'])
    print(canonical(dict(ready=True, source=checksum, pid=os.getpid())).decode(), flush=True)
    for line in sys.stdin.buffer:
        request = json.loads(line)
        assert request['expected_source_sha256'] == checksum
        try:
            payload = dispatch(node, request)
            response = dict(result='PASS', payload=payload)
        except Rejected as error:
            response = dict(result='REJECTED', payload=dict(cause=str(error)))
        response.update(schema=1, role='NL', action=request['action'], operation_id=request['operation_id'],
                        source_sha256=checksum)
        print(canonical(response).decode(), flush=True)
    assert not barrier.stopped()


if __name__ == '__main__':
    main()
