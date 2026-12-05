"""Create-only inactive target apply. Does not install runtime, start services or admit a writer."""
import argparse
import json
import os
from pathlib import Path
import time

from scripts import mesh_state_projection as projection
from scripts import mesh_whole_state as transfer
from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory

MACHINE_ID = Path('/etc/machine-id')


def readable(path, identity):
    if identity['uid'] == os.geteuid() == 0 and identity['gid'] == os.getegid() == 0:
        with path.open('rb') as stream:
            stream.read(1)
        return
    process = os.fork()
    if process == 0:
        try:
            os.setgroups([])
            os.setgid(identity['gid'])
            os.setuid(identity['uid'])
            with path.open('rb') as stream:
                stream.read(1)
            os._exit(0)
        except Exception:
            os._exit(1)
    _, status = os.waitpid(process, 0)
    require(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, 'TARGET_SERVICE_READ_DENIED:' + str(path))


def private_parents(path, root):
    current = root
    for part in path.relative_to(root).parts:
        current = current / part
        if not current.exists():
            current.mkdir(mode=0o700)
            sync_directory(current.parent)
        require(current.is_dir() and not current.is_symlink(), 'TARGET_PARENT_CHANGED')


def target_inventory(plan, receipt, target, budget):
    projection.metadata(target, dict(kind='directory', uid=0, gid=0, mode=0o700))
    records = {}
    expected_paths = {Path('config'), Path('config/normal-api.json'), Path('intent.json')}
    if (target / 'applied.json').exists():
        expected_paths.add(Path('applied.json'))
    for name, source_record in receipt['payload'].items():
        if name.endswith('/.'):
            continue
        key, entry = projection.entry_for(plan['projection'], name)
        if entry['class'] == 'partition':
            continue
        relative = projection.target_relative(plan['projection'], name)
        expected_paths.add(relative)
        expected_paths.update(parent for parent in relative.parents if parent != Path('.'))
        path = target / relative
        expected = dict(entry['target_metadata'], kind=source_record['kind'])
        if name != key:
            expected['mode'] = source_record['mode']
        projection.metadata(path, expected)
        if source_record['kind'] == 'file':
            record = projection.file_record(path, expected, budget)
            require(record['sha256'] == source_record['sha256'], 'TARGET_BYTES_CHANGED:' + name)
            identity = projection.target_identity(entry)
            readable(path, identity)
            records[str(relative)] = record
        else:
            records[str(relative)] = expected
    require({path.relative_to(target) for path in target.rglob('*')} == expected_paths, 'TARGET_UNCLASSIFIED')
    for relative in expected_paths - {Path(name) for name in records}:
        path = target / relative
        if path.is_dir():
            projection.metadata(path, dict(kind='directory', uid=0, gid=0, mode=0o700))
    budget.remaining()
    return records


def apply(plan_path, pin, capture_root, capture_pin, *, history=False):
    plan = transfer.plan_read(plan_path, pin, history=history)
    require(plan['schema'] == 'fc-mesh-whole-state-plan-v2', 'TARGET_REQUIRES_PROJECTION')
    budget = Budget(time.time() + 120 if history else plan['expires_at'])
    mapping = plan['projection']
    require(read(MACHINE_ID).decode().strip() == mapping['target']['machine_id'], 'TARGET_MACHINE_BINDING')
    verification = transfer.verify(plan_path, pin, capture_root, capture_pin, history=history)
    receipt = json.loads(transfer.read_receipt(capture_root / 'capture.json'))
    derived = {}
    for name, entry in mapping['entries'].items():
        if entry['class'] == 'derived':
            projection.target_identity(entry)
            derived[name] = dict(public_destination=entry['target_public_destination'],
                                 new_producer=entry['new_producer'], identity=entry['target_identity'],
                                 freshness=entry['freshness'], imported_current_sample=False)
    target = Path(mapping['target']['root'])
    require(target.resolve() == target and not any(path.is_symlink() for path in (target, *target.parents)),
            'TARGET_UNSAFE_PATH')
    require(not any(target == Path(source) or Path(source) in target.parents for source in plan['roots'].values()) and
            target != capture_root and capture_root not in target.parents, 'TARGET_OVERLAPS_SOURCE')
    configuration = dict(schema='fc-mesh-normal-api-mapping-v1', activation_permitted=False,
                         operation=plan['operation'], plan_sha256=pin, capture_sha256=capture_pin,
                         projection_sha256=plan['projection_sha256'], **mapping['target']['api'])
    configuration['derived_exports'] = derived
    if target.exists():
        intent = json.loads(read(target / 'intent.json'))
        require(intent['plan_sha256'] == pin and intent['capture_sha256'] == capture_pin, 'TARGET_INTENT_OWNER')
        require((target / 'applied.json').exists(), 'PARTIAL_TARGET_RETAINED')
        terminal = json.loads(transfer.read_receipt(target / 'applied.json'))
        require(terminal['configuration_sha256'] == digest(read(target / 'config/normal-api.json')) ==
                digest(transfer.canonical(configuration) + b'\n'), 'TARGET_CONFIGURATION_CHANGED')
        require(terminal['inventory'] == target_inventory(plan, receipt, target, budget), 'TARGET_INVENTORY_CHANGED')
        require(terminal['plan_sha256'] == pin and terminal['capture_sha256'] == capture_pin and
                terminal['result'] == 'TARGET_APPLIED_INACTIVE' and terminal['activation_permitted'] is False,
                'TARGET_TERMINAL_BINDING')
        budget.remaining()
        return dict(terminal, observation_mode='HISTORICAL_READ_ONLY', original_expires_at=plan['expires_at']) if history else terminal
    require(not history, 'HISTORY_CANNOT_AUTHORIZE_TARGET_APPLY')
    require(target.parent.is_dir() and target.parent.stat().st_uid == 0 and
            not target.parent.stat().st_mode & 0o022, 'TARGET_PARENT_UNSAFE')
    require(all(parent.stat().st_uid == 0 and not parent.stat().st_mode & 0o022 for parent in target.parents),
            'TARGET_ANCESTOR_UNSAFE')
    target.mkdir(mode=0o700)
    sync_directory(target.parent)
    save(target / 'intent.json', dict(operation=plan['operation'], plan_sha256=pin, capture_sha256=capture_pin))
    for name, record in receipt['payload'].items():
        budget.remaining()
        if name.endswith('/.'):
            continue
        key, entry = projection.entry_for(mapping, name)
        if entry['class'] == 'partition':
            continue
        projection.target_identity(entry)
        destination = target / projection.target_relative(mapping, name)
        private_parents(destination.parent, target)
        expected = dict(entry['target_metadata'], kind=record['kind'])
        if name != key:
            expected['mode'] = record['mode']
        if record['kind'] == 'directory':
            destination.mkdir(mode=expected['mode'], exist_ok=True)
        else:
            with (capture_root / 'payload' / name).open('rb') as source, destination.open('xb') as copied:
                while chunk := source.read(1024 * 1024):
                    budget.remaining()
                    copied.write(chunk)
                copied.flush()
                os.fsync(copied.fileno())
        os.chown(destination, expected['uid'], expected['gid'])
        os.chmod(destination, expected['mode'])
        if record['kind'] == 'file':
            with destination.open('rb') as copied:
                os.fsync(copied.fileno())
        else:
            sync_directory(destination)
        sync_directory(destination.parent)
    (target / 'config').mkdir(mode=0o700)
    save(target / 'config/normal-api.json', configuration)
    result = dict(schema='fc-mesh-inactive-target-v1', operation=plan['operation'], plan_sha256=pin,
                  capture_sha256=capture_pin, verification=verification, activation_permitted=False,
                  result='TARGET_APPLIED_INACTIVE', admission='SEPARATE_LIVE_FENCE_GATE_REQUIRED',
                  configuration_sha256=digest(read(target / 'config/normal-api.json')),
                  inventory=target_inventory(plan, receipt, target, budget))
    transfer.receipt_shape(target / 'applied.json', result)
    require(len(transfer.canonical(result)) + 1 <= transfer.INVENTORY_RECEIPT_LIMIT, 'INVENTORY_RECEIPT_SIZE')
    save(target / 'applied.json', result)
    budget.remaining()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--capture-sha256', required=True)
    parser.add_argument('--history', action='store_true', help='Verify an existing inactive target only; never apply')
    args = parser.parse_args()
    print(json.dumps(apply(args.plan, args.plan_sha256, args.capture, args.capture_sha256, history=args.history)))


if __name__ == '__main__':
    main()
