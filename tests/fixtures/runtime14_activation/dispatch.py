"""Fixture SSH envelope adapter; native baseline construct and dispatch are unchanged."""
import json
import os
from pathlib import Path
import subprocess
import sys
import hashlib
import time

os.umask(0o077)
assert os.environ.get('SSH_ORIGINAL_COMMAND') == 'restricted-sync'
role = sys.argv[1]
assert role in ('NL', 'NL2')
request = json.load(sys.stdin)
assert set(request) == {'schema', 'operation', 'request'}
assert request['schema'] == 1
if request['operation'] == 'PREOWNER_READ_ONLY_FIXTURE':
    assert request['request']['role'] == role
    child = subprocess.run([sys.executable, '-E', '-s', '-B', '/lab/runtime14_preowner_observe.py'],
        input=json.dumps(request['request']).encode(), capture_output=True, timeout=30)
    sys.stdout.buffer.write(child.stdout)
    sys.stderr.buffer.write(child.stderr)
    raise SystemExit(child.returncode)
assert request['operation'] == 'CREDENTIAL_RENEWAL_RPC'
audit = dict(role=role, action=request['request']['action'], operation=request['request']['operation_id'], pid=os.getpid())
def note(phase, **fields):
    with Path('/lab/evidence/rpc.jsonl').open('ab') as stream:
        stream.write(json.dumps(dict(audit, phase=phase, wall_ns=time.time_ns(), **fields), sort_keys=True).encode() + b'\n')
        stream.flush()
        os.fsync(stream.fileno())
note('before')
child = subprocess.run([sys.executable, '-E', '-s', '-B', '/lab/baseline/node.py', '--config', '/lab/' + role + '.json'],
    input=json.dumps(request['request'], sort_keys=True, separators=(',', ':')).encode(), capture_output=True, timeout=120)
note('after', exit=child.returncode, response_sha256=hashlib.sha256(child.stdout).hexdigest())
fault = Path('/lab/evidence/fault.json')
if fault.exists() and json.loads(fault.read_bytes())['mode'] == 'partial-stage' and role == 'NL2' and audit['action'] == 'stage' and child.returncode == 0:
    os._exit(79)
sys.stdout.buffer.write(child.stdout)
sys.stderr.buffer.write(child.stderr)
raise SystemExit(child.returncode)
