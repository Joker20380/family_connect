"""Independent root reader for a sealed, authenticated operator channel."""
import importlib
import json
from pathlib import Path
import sys
import time

from runtime14_preacquire_verifier import MODULES, digest, read_root_file, require, verify_closure


def observe(request):
    require(set(request) == {'operation', 'nonce', 'role', 'runtime', 'config', 'config_sha256'}, 'READER_SCOPE')
    role = request['role']
    runtime = Path(request['runtime'])
    raw = read_root_file(request['config'], 0o600)
    require(digest(raw) == request['config_sha256'], 'NODE_CONFIG_BINDING')
    config = json.loads(raw)
    binding = verify_closure('NL1' if role == 'NL' else role, runtime, request['config'], raw, config['api_archive'])
    sys.path.insert(0, str(runtime))
    for name in MODULES:
        module = importlib.import_module(name[:-3])
        require(Path(module.__file__).resolve() == runtime / name, 'IMPORT_ORIGIN')
    from node import construct
    from credential_renewal import parse, read_private
    node, source = construct(Path(request['config']))
    with node.operation.lock():
        entries = sorted(path.name for path in node.state.iterdir())
        ledger = node.state / 'completed.json'
        completed = parse(read_private(ledger)).get(request['operation']) if ledger.exists() else None
        current = node.inspect()
        require(entries == sorted(path.name for path in node.state.iterdir()), 'STATE_CHANGED_DURING_OBSERVATION')
        return dict(operation=request['operation'], nonce=request['nonce'], role=role, source=source,
            observed_at=time.time(), entries=entries, completed=completed,
            archived=(node.state / 'archive' / request['operation']).exists(), inspect=current,
            config_sha256=digest(raw), config_path=request['config'], state=str(node.state), runtime=str(runtime), verification=binding)


if __name__ == '__main__':
    print(json.dumps(observe(json.load(sys.stdin)), sort_keys=True))
