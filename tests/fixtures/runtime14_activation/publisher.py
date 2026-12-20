"""Fixture directory publisher, not the production bootstrap/client workload."""
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, '/lab/api.pyz')
from control.friends.restricted import iso

role = sys.argv[1]
assert role in ('NL', 'NL2') and os.geteuid() == 0
profile = json.loads(Path('/lab/profile-' + role + '/profile.json').read_bytes())
directory = Path('/lab/publisher-' + role + '/directory.json')
value = json.loads(directory.read_bytes())
assert value['family'] == profile['family'] and value['seeds'][0]['gateway'] == profile['gateway']
value.update(issued_at=iso(int(time.time()) - 1), expires_at=iso(int(time.time()) + 3600))
pending = directory.with_suffix('.pending')
with pending.open('xb') as stream:
    os.chmod(pending, 0o600)
    os.chown(pending, 41001, 41002)
    stream.write(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())
    stream.flush()
    os.fsync(stream.fileno())
os.replace(pending, directory)
descriptor = os.open(directory.parent, os.O_RDONLY | os.O_DIRECTORY)
os.fsync(descriptor)
os.close(descriptor)
