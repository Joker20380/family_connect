"""Read an actual local native fence and drained gate; never a full writer closure proof."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import time

if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import capture_receiver
from control.capture_gate import Gate
from control import mesh_host_rpc as rpc


def observe(config, payload):
    rpc.require(payload is None and os.geteuid() == 0, 'RECEIVER_OBSERVATION_LOCAL_ONLY')
    rpc.require(set(config) == {'schema', 'machine_id', 'policy', 'operation', 'manifest_sha256'} and
                config['schema'] == 'fc-mesh-native-receiver-observation-v1' and
                config['machine_id'] == rpc.MACHINE.read_text().strip() and
                rpc.hex_value(config['manifest_sha256']), 'RECEIVER_OBSERVATION_BINDING')
    boot = rpc.BOOT.read_text().strip()
    policy = json.loads(rpc.pinned(config['policy']), object_pairs_hook=capture_receiver.unique)
    gate = Gate(policy['capture_gate'])
    with ExitStack() as stack:
        capture_receiver.admission_policy(stack, gate, Path(config['policy']['path']), config['policy']['sha256'])
        stack.enter_context(gate.drain(1))
        expected = dict(schema=1, generation=policy['generation'], operation=config['operation'],
                        manifest_sha256=config['manifest_sha256'], policy_sha256=config['policy']['sha256'])
        checksum = rpc.digest(json.dumps(expected, sort_keys=True).encode()+b'\n')
        capture_receiver.pinned(stack, str(gate.directory/'receiver-closed.json'), checksum, 65536, private=True)
        rpc.require(boot == rpc.BOOT.read_text().strip(), 'RECEIVER_OBSERVATION_BOOT_CHANGED')
        return dict(schema=config['schema'], result='RECEIVER_CLOSED_QUIESCENT', closed=expected,
                    machine_id=config['machine_id'], boot_id=boot, observed_at=time.time(),
                    fence_sha256=checksum, outstanding_native_operations=[],
                    legacy_workloads='NOT_ATTESTED', activation_permitted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    arguments = parser.parse_args()
    config = rpc.document(rpc.pinned(dict(path=str(arguments.config), sha256=arguments.sha256)))
    payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
    sys.stdout.buffer.write(rpc.canonical(observe(config, payload)))


if __name__ == '__main__':
    main()
