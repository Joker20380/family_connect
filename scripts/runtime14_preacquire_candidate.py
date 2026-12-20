"""Derive an unbound candidate from the exact retained runtime14 closure."""
import argparse
import hashlib
import json
import os
from pathlib import Path


BASELINE = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
PROTOCOL = 'local-validated-intent-v1'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('EXACT_PREIMAGE_REQUIRED')
    return text.replace(old, new, 1)


def derive(source, destination):
    source, destination = Path(source), Path(destination)
    contents = {path.name: path.read_bytes() for path in source.glob('*.py')}
    before = {name: digest(raw) for name, raw in contents.items()}
    if len(before) != 14 or digest(canonical(before)) != BASELINE:
        raise ValueError('EXACT_RUNTIME14_REQUIRED')
    node = contents['production_node.py'].decode()
    node = replace_once(node, '    def acquire(self, operation_id, expected):\n',
        '    def acquire(self, operation_id, expected, *, before_owner=None):\n')
    node = replace_once(node,
        "            if (self.state/'owner.json').exists():\n                return self.operation.acquire(operation_id,expected)\n            require(self.inspect() == expected, 'STALE_NODE_STATE')\n            return self.operation.acquire(operation_id,expected)",
        """            if before_owner is not None:
                require(self.role == 'RU' and not getattr(self, 'fenced_recovery', False), 'LOCAL_RU_REQUIRED')
                require({path.name for path in self.state.iterdir()} <= {'operation.lock','completed.json','archive'}
                        and not (self.state/'archive'/operation_id).exists(), 'OWNERSHIP_OR_PARTIAL_EFFECT')
            if (self.state/'owner.json').exists():
                return self.operation.acquire(operation_id,expected)
            require(self.inspect() == expected, 'STALE_NODE_STATE')
            if before_owner is not None:
                before_owner()
            return self.operation.acquire(operation_id,expected)""")
    contents['production_node.py'] = node.encode()
    runner = contents['runtime_controller.py'].decode()
    runner = replace_once(runner, '\n\ndef main():', """
    def acquire_scheduled(self, operation_id, expected, before_owner):
        return self.node.acquire(operation_id, expected, before_owner=before_owner)


def main():""")
    contents['runtime_controller.py'] = runner.encode()
    controller = contents['production_controller.py'].decode()
    controller = replace_once(controller,
        "        if marker.exists():\n            previous_record = parse(read_private(marker))",
        "        transaction_preimage = read_private(marker) if marker.exists() else None\n        if transaction_preimage is not None:\n            previous_record = parse(transaction_preimage)")
    controller = replace_once(controller,
        "            if previous_record['state'] not in ('COMMITTED','ABORTED'):\n",
        "            if previous_record['state'] not in ('COMMITTED','ABORTED'):\n                require(previous_record.get('acquire_protocol') != 'local-validated-intent-v1',\n                        'OPERATOR_RECOVERY_REQUIRED_NO_REPLAY')\n")
    controller = replace_once(controller,
        "        with self.operation.lock():\n            fresh,gateway,fresh_state,fresh_revocations_changed = self.read(operation)",
        """        with self.operation.lock():
            require((read_private(marker) if marker.exists() else None) == transaction_preimage, 'STALE_OPERATION')
            fresh,gateway,fresh_state,fresh_revocations_changed = self.read(operation)""")
    controller = replace_once(controller,
        "            self.save(record,'ACQUIRING')\n            try:\n                for role,node in self.nodes.items():\n                    node.call('acquire',operation,current[role])",
        """            intent_started = False
            if scheduled_scope:
                record['acquire_protocol'] = 'local-validated-intent-v1'
            def persist_initial_intent():
                nonlocal intent_started
                require((read_private(marker) if marker.exists() else None) == transaction_preimage, 'STALE_OPERATION')
                intent_started = True
                self.save(record, 'ACQUIRING')
                require(read_private(marker) == canonical(record), 'STALE_OPERATION')
            if not scheduled_scope:
                persist_initial_intent()
            try:
                for role,node in self.nodes.items():
                    if role == 'RU' and scheduled_scope:
                        node.acquire_scheduled(operation, current[role], persist_initial_intent)
                    else:
                        node.call('acquire',operation,current[role])""")
    controller = replace_once(controller,
        """            except Exception as error:
                record['first_cause'] = record['first_cause'] or (str(error) if isinstance(error,Rejected) else 'IO_OR_TRANSPORT_FAILURE')
                self.save(record,'RECOVERY_REQUIRED')
                return self.recover(record)

    def finish""",
        """            except Exception as error:
                failure_preimage = canonical(record)
                if scheduled_scope and record['state'] == 'COMMITTED':
                    require(read_private(marker) == failure_preimage, 'TRANSACTION_CHANGED_READBACK_REQUIRED')
                    raise Rejected('TERMINAL_RESULT_READBACK_REQUIRED') from error
                record['first_cause'] = record['first_cause'] or (str(error) if isinstance(error,Rejected) else 'IO_OR_TRANSPORT_FAILURE')
                if scheduled_scope and not intent_started:
                    require((read_private(marker) if marker.exists() else None) == transaction_preimage, 'STALE_OPERATION')
                    if type(error) is not Rejected or str(error) != 'STALE_NODE_STATE':
                        raise
                    record['state'] = 'NOT_STARTED'
                    require(self.receipts(record), 'REFUSAL_RECEIPT_UNKNOWN')
                    return dict(result='NOT_STARTED', first_cause=record['first_cause'], automatic_restart=False)
                if scheduled_scope:
                    require(read_private(marker) == failure_preimage, 'TRANSACTION_CHANGED_READBACK_REQUIRED')
                self.save(record,'RECOVERY_REQUIRED')
                if scheduled_scope:
                    require(self.receipts(record), 'RECOVERY_RECEIPT_UNKNOWN')
                    return dict(result='RECOVERY_REQUIRED', first_cause=record['first_cause'], automatic_restart=False)
                return self.recover(record)

    def finish""")
    contents['production_controller.py'] = controller.encode()
    after = {name: digest(raw) for name, raw in contents.items()}
    manifest = dict(schema=1, protocol=PROTOCOL, baseline_sha256=BASELINE,
        baseline_files=before, source_files=after, source_sha256=digest(canonical(after)),
        changed_files=sorted(name for name in before if before[name] != after[name]),
        production_configuration='absent', binding='unbound', operation_permit=None)
    destination.mkdir(mode=0o700)
    for name, raw in {**contents, 'candidate-manifest.json': canonical(manifest)}.items():
        with (destination / name).open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    descriptor = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(derive(args.baseline, args.output), sort_keys=True))


if __name__ == '__main__':
    main()
