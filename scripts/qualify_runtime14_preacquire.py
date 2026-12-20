"""Run addressed cases in a fresh interpreter with verified runtime origins."""
import argparse
import importlib
import json
import os
from pathlib import Path
import sys

from runtime14_preacquire_candidate import BASELINE, canonical, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--api', required=True, type=Path)
    parser.add_argument('--remote-runtime', required=True, type=Path)
    parser.add_argument('--observations', type=Path)
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--case')
    parser.add_argument('--preowner-closure', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    runtime = args.runtime.resolve()
    api = args.api.resolve()
    assert digest(api.read_bytes()) == '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'
    remote = args.remote_runtime.resolve()
    assert digest(canonical({path.name: digest(path.read_bytes()) for path in remote.glob('*.py')})) == BASELINE
    hashes = {path.name: digest(path.read_bytes()) for path in runtime.glob('*.py')}
    checksum = digest(canonical(hashes))
    if args.baseline:
        assert checksum == BASELINE
    else:
        manifest = json.loads((runtime / 'candidate-manifest.json').read_bytes())
        assert manifest['baseline_sha256'] == BASELINE
        assert manifest['source_sha256'] == checksum and manifest['source_files'] == hashes
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(runtime), str(api), str(root), str(root / 'tests'), str(root / 'scripts')]
    for name in hashes:
        module = importlib.import_module(name[:-3])
        assert Path(module.__file__).resolve() == runtime / name
    restricted = importlib.import_module('control.friends.restricted')
    assert restricted.__file__.startswith(str(api) + '/')
    args.evidence.mkdir(mode=0o700)
    os.environ['FC_PREACQUIRE_EVIDENCE'] = str(args.evidence.resolve())
    os.environ['FC_PREACQUIRE_BASELINE'] = '1' if args.baseline else '0'
    os.environ['FC_PREACQUIRE_REMOTE'] = str(remote)
    os.environ['FC_PREACQUIRE_API'] = str(api)
    os.environ['FC_PREACQUIRE_OBSERVATIONS'] = str((args.observations or args.evidence.parent).resolve())
    import pytest
    selection = args.case or ('baseline' if args.baseline else 'not baseline')
    suite = 'runtime14_preowner_cases.py' if args.preowner_closure else 'runtime14_preacquire_cases.py'
    result = pytest.main(['-q', '-s', str(root / 'tests' / suite),
        '-k', selection, '--basetemp', str(args.evidence / 'states')])
    origins = {name: module.__file__ for name, module in sys.modules.items()
        if name.startswith(('control.friends.', 'device_identity.')) and getattr(module, '__file__', None)}
    for name, origin in origins.items():
        assert origin.startswith(str(api) + '/')
    (args.evidence / 'origins.json').write_bytes(canonical(dict(runtime_sha256=checksum,
        api_sha256=digest(api.read_bytes()), modules=origins)))
    raise SystemExit(result)


if __name__ == '__main__':
    main()
