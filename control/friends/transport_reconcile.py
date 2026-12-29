"""One bounded read-only reconciliation cycle over explicitly pinned commands."""
import argparse
import json
from pathlib import Path
import subprocess

from .transport_policy import NODES, snapshot

# The nodes the centre asks, here and before a first payment. `gateway-ru` is not one of them: since December 2026
# its AWG and TCP are stopped by the owner's decision, so it serves nobody and cannot answer. A command still
# written for it is not run.
SERVING = ('nl-amsterdam-1', 'nl-amsterdam-2')


def complete(commands):
    return type(commands) is dict and set(SERVING) <= set(commands) <= set(NODES)


def cycle(registry, commands):
    if not complete(commands):
        raise ValueError('COMPLETE_NODE_SET_REQUIRED')
    results = {}
    for node in SERVING:
        try:
            command = commands[node]
            if not isinstance(command, list) or not command or not all(type(item) is str for item in command):
                raise ValueError('INVALID_NODE_COMMAND')
            envelope = snapshot(registry, node)
            reply = subprocess.run(command, input=json.dumps(dict(operation='reconcile', paid=envelope)).encode(),
                capture_output=True, timeout=12, check=True)
            if len(reply.stdout) > 1024 or json.loads(reply.stdout) != {'schema': 1, 'node': node, 'result': 'applied'}:
                raise ValueError('INVALID_NODE_ACK')
            results[node] = 'applied'
        except Exception:
            results[node] = 'unavailable'
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', required=True, type=Path)
    parser.add_argument('--commands', required=True, type=Path)
    args = parser.parse_args()
    if args.commands.is_symlink() or args.commands.stat().st_mode & 0o077:
        raise ValueError('PRIVATE_COMMANDS_REQUIRED')
    results = cycle(args.registry, json.loads(args.commands.read_text()))
    print(json.dumps(results))
    return int(any(value != 'applied' for value in results.values()))


if __name__ == '__main__':
    raise SystemExit(main())
