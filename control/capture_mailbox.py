"""Exact installed mailbox imports, admitted before executing any native source."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import resource
import sys

from .capture_gate import Busy, Gate, GateError
from .capture_receiver import absolute, close_admission, pinned, require, run, unique

NATIVE = '7e575dd6d3f030b1fc5e6398491088ad5e5a29a99331c14afa99f0d20f2d0023'
IMPORTS = (
    ('messenger/__init__.py', '5276c4dec78953223d5bc4296242b30411baf74ae2e5de55471a7485effbf415'),
    ('messenger/membership.py', 'a0c7513ceed6e58e83026066db5b3d01a595c408424185e9ebc8e21bd89cc4b4'),
)
ROOT = Path('/opt/apps/family_connect/mailbox-pilot')


def load(stack, path, expected):
    _, raw = pinned(stack, str(path), expected, 65536, private=True)
    binding = json.loads(raw, object_pairs_hook=unique)
    require(set(binding) == {'schema', 'capture_gate', 'native', 'imports', 'python'} and
            binding['schema'] == 'fc-mesh-mailbox-binding-v1')
    require(os.geteuid() == 0 and os.environ.get('SSH_ORIGINAL_COMMAND') == 'chat-sync')
    require(set(binding['python']) == {'path', 'sha256'} and
            str(Path(sys.executable).resolve()) == binding['python']['path'])
    pinned(stack, binding['python']['path'], binding['python']['sha256'], 32 * 1024 * 1024)
    require(set(binding['native']) == {'path', 'sha256'} and binding['native']['sha256'] == NATIVE)
    native, _ = pinned(stack, binding['native']['path'], NATIVE, 65536)
    require(binding['imports'] == [dict(path=str(ROOT / 'app' / name), sha256=checksum)
                                    for name, checksum in IMPORTS])
    libraries = [pinned(stack, item['path'], item['sha256'], 65536)[0]
                 for item in binding['imports']]
    gate = Gate(absolute(binding['capture_gate']))
    return gate, (native, binding['native']['path'], 'mesh-mailbox', (), libraries, None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binding', type=Path, required=True)
    parser.add_argument('--binding-sha256', required=True)
    parser.add_argument('--admission-policy', type=Path, required=True)
    parser.add_argument('--admission-policy-sha256', required=True)
    parser.add_argument('--close-operation')
    parser.add_argument('--manifest-sha256')
    args = parser.parse_args(argv)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        with ExitStack() as stack:
            gate, invocation = load(stack, args.binding, args.binding_sha256)
            if args.close_operation is not None:
                result = close_admission(gate, args.admission_policy, args.admission_policy_sha256,
                                         args.close_operation, args.manifest_sha256)
                print(json.dumps(result, sort_keys=True))
            else:
                require(args.manifest_sha256 is None)
                run(gate, invocation, policy=args.admission_policy,
                    policy_sha256=args.admission_policy_sha256)
        return 0
    except Busy:
        print('CAPTURE_BUSY', file=sys.stderr)
        return 75
    except (OSError, ValueError, GateError):
        print('MESH_MAILBOX_REFUSED', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
