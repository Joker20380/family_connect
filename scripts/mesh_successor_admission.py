"""Exclusive successor admission and no-replay first-effect recovery, separate from copying."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import time

if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import mesh_transfer_operation as operation
from scripts import mesh_whole_state as transfer
from scripts import mesh_target_apply as target_apply
from scripts import mesh_state_projection as projection
from scripts.mesh_http_retirement import Budget, digest, read, require, save

MACHINE_ID = Path('/etc/machine-id')
AUTHORITY_ROOT = Path('/var/lib/fc-mesh-successor/authority')
PROOF_ROLES = {'http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'}
SNAPSHOT_FIELDS = ('capture_plan_sha256', 'capture_sha256', 'applied_sha256',
                   'configuration_sha256', 'projection_sha256', 'runtime_sha256', 'machine_id')


def load_plan(path, pin, *, history=False):
    plan = operation.load_plan(path, pin, history=history)
    config = plan['admission']
    age = config.get('live_fence_max_age_seconds', 5)
    require(type(age) is int and 1 <= age <= 30, 'ADMISSION_LIVE_FENCE_AGE_BOUND')
    require(config['source_sha256'] == digest(read(Path(__file__))), 'ADMISSION_SOURCE_PIN')
    require(read(MACHINE_ID).decode().strip() == plan['participants']['NL1']['machine_id'],
            'ADMISSION_ACTUAL_MACHINE')
    require(Path(config['authority_root']) == AUTHORITY_ROOT, 'ADMISSION_CANONICAL_AUTHORITY_REGISTRY')
    operation.private_directory(AUTHORITY_ROOT)
    for role in ('runtime', 'activate', 'live_fences'):
        operation.validate_step(config[role], plan)
    require(config['runtime']['plan'] == config['activate']['plan'], 'ADMISSION_SAME_RUNTIME_PLAN')
    require(Path(config['authority_root']) != Path(plan['state_root']), 'ADMISSION_DISTINCT_AUTHORITY_LEDGER')
    return plan


def normal_config(plan):
    native = operation.bound_json(plan['admission']['runtime']['plan'])
    config = native['pinnedconfigs']['normal_target']
    return operation.bound_json(config), config['sha256']


def binding(plan, pin, snapshot, **fields):
    return dict(schema='fc-mesh-successor-admission-v1', operation=plan['operation'],
                manifest_sha256=plan['manifest_sha256'], expires_at=plan['expires_at'],
                plan_sha256=pin, successor='NL1', snapshot=snapshot, **fields)


def bound_record(path, plan, pin, snapshot=None):
    value = json.loads(read(path))
    operation.shared_binding(value, plan)
    require(value.get('schema') == 'fc-mesh-successor-admission-v1' and
            value.get('plan_sha256') == pin and value.get('successor') == 'NL1', 'ADMISSION_LEDGER_OWNER')
    if snapshot is not None:
        require(value.get('snapshot') == snapshot, 'ADMISSION_SNAPSHOT_CHANGED')
    return value


def inactive_snapshot(plan, budget):
    path, pin = operation.capture_arguments(plan)
    captured = operation.captured_pin(plan)
    capture = operation.capture_plan(plan)
    target = Path(capture['projection']['target']['root'])
    require((target / 'applied.json').exists(), 'ADMISSION_REQUIRES_INACTIVE_APPLY')
    target_apply.apply(path, pin, Path(plan['capture']['delivered']), captured)
    budget.remaining()
    return dict(capture_plan_sha256=pin, capture_sha256=captured,
                applied_sha256=digest(transfer.read_receipt(target / 'applied.json')),
                configuration_sha256=digest(read(target / 'config/normal-api.json')),
                projection_sha256=capture['projection_sha256'],
                runtime_sha256=normal_config(plan)[1],
                machine_id=read(MACHINE_ID).decode().strip())


def runtime_binding(value, snapshot):
    require(all(value.get(key) == snapshot[key] for key in SNAPSHOT_FIELDS), 'ADMISSION_RUNTIME_BINDING')


def inactive_runtime(value, config):
    prefix = config.get('unit_prefix')
    require(isinstance(prefix, str) and re.fullmatch(r'fc-mesh-successor-[a-z0-9-]+', prefix),
            'ADMISSION_FRESH_INACTIVE_RUNTIME')
    names = {role: prefix + '-' + role + '.service' for role in ('signer', 'api', 'coordinator', 'namespace-probe')}
    names['schedule'] = prefix + '-coordinator.timer'
    names.update({name: name for name in config.get('auxiliary_units', {})})
    if config.get('publishers') is not None:
        names.update({name: prefix + '-' + name for name in
                      ('chat.service', 'chat.timer', 'directory.service', 'directory.timer',
                       'paid.service', 'paid.timer', 'tls-reload.service', 'tls-reload.path', 'tls-reload.timer')})
    if config.get('load_publisher') is not None:
        names.update({name: prefix + '-' + name for name in ('load.service', 'load.timer', 'load-probe.service')})
    units = value.get('units', {})
    require(isinstance(units, dict) and set(units) == set(names), 'ADMISSION_FRESH_INACTIVE_RUNTIME')
    for role, name in names.items():
        unit = units[role]
        require(isinstance(unit, dict) and unit.get('ActiveState') == 'inactive' and
                unit.get('LoadState') == 'loaded' and unit.get('NeedDaemonReload') == 'no' and
                unit.get('DropInPaths') == '' and isinstance(unit.get('FragmentPath'), str),
                'ADMISSION_FRESH_INACTIVE_RUNTIME')
        fragment = Path(unit['FragmentPath'])
        require(fragment.is_absolute() and '..' not in fragment.parts and fragment.name == name,
                'ADMISSION_FRESH_INACTIVE_RUNTIME')
        if fragment.suffix == '.service':
            require(unit.get('MainPID') == '0', 'ADMISSION_FRESH_INACTIVE_RUNTIME')
        else:
            require(fragment.suffix in ('.timer', '.path') and
                    ('MainPID' not in unit or unit['MainPID'] in ('', '0')),
                    'ADMISSION_FRESH_INACTIVE_RUNTIME')


def retained_snapshot(plan, pin, root):
    retained = bound_record(root / 'snapshot.json', plan, pin)
    snapshot = retained['snapshot']
    require(set(snapshot) == set(SNAPSHOT_FIELDS) and snapshot['machine_id'] ==
            read(MACHINE_ID).decode().strip() == plan['participants']['NL1']['machine_id'] and
            snapshot['runtime_sha256'] == normal_config(plan)[1],
            'ADMISSION_RETAINED_SNAPSHOT')
    path, capture_pin = operation.capture_arguments(plan)
    require(snapshot['capture_plan_sha256'] == capture_pin and
            snapshot['capture_sha256'] == operation.captured_pin(plan), 'ADMISSION_RETAINED_CAPTURE')
    capture = operation.capture_plan(plan)
    target = Path(capture['projection']['target']['root'])
    require(snapshot['projection_sha256'] == capture['projection_sha256'] and
            snapshot['configuration_sha256'] == digest(read(target / 'config/normal-api.json')) and
            snapshot['applied_sha256'] == digest(transfer.read_receipt(target / 'applied.json')),
            'ADMISSION_RETAINED_MAPPING')
    return snapshot


def live_fences(plan, snapshot, budget):
    from scripts.mesh_closure_rpc import MAX_CLOCK_SKEW
    step = plan['admission']['live_fences']
    started, monotonic_start = time.time(), time.monotonic()
    value = operation.component(step, 'status', plan, budget)
    require(value['result'] == step['success_result'] and value.get('participants') == plan['participants'] and
            type(value.get('observed_at')) in (int, float) and
            started <= value['observed_at'] <= time.time() and
            time.monotonic() - monotonic_start <= plan['admission'].get('live_fence_max_age_seconds', 5),
            'ADMISSION_FRESH_OLD_LIVE_FENCES')
    require(set(value.get('proofs', {})) == PROOF_ROLES, 'ADMISSION_FULL_LIVE_FENCES')
    capture = operation.capture_plan(plan)
    for role, proof in value['proofs'].items():
        old = capture['proofs'][role]
        earliest = started - MAX_CLOCK_SKEW if 'rpc' in old or plan.get('controller') == 'NL1' else started
        operation.shared_binding(proof, plan)
        require(proof.get('source_sha256') == old['source_sha256'] and
                type(proof.get('observed_at')) in (int, float) and
                earliest <= proof['observed_at'] <= value['observed_at'], 'ADMISSION_LIVE_PROOF_BINDING')
        if role == 'http':
            require(proof.get('result') == 'LOCAL_RETIRED' and proof.get('unit') == old['unit'] and
                    proof.get('retirement_plan_sha256') == old['retirement_plan_sha256'],
                    'ADMISSION_LIVE_HTTP_FENCE')
        else:
            require(proof.get('result') == 'CLOSED' and proof.get('outstanding_workloads') == [] and
                    all(proof.get(key) is True for key in ('admission_fenced', 'boot_fenced', 'manual_fenced',
                                                         'legacy_admission_closed', 'late_effects_closed')) and
                    proof.get('fence_id') == old['fence_id'] and
                    proof.get('effective_bindings_sha256') == old['effective_bindings_sha256'],
                    'ADMISSION_OLD_FENCE_NOT_CLOSED')
    budget.remaining()
    return value


def actual_effect(plan, snapshot, status, budget):
    evidence = status.get('first_effect', {})
    if evidence.get('result') != 'FIRST_EFFECT_OBSERVED':
        return dict(result='FIRST_EFFECT_NOT_ATTEMPTED' if evidence.get('result') == 'NOT_ATTEMPTED'
                    else 'FIRST_EFFECT_UNKNOWN_NO_REPLAY')
    config, config_pin = normal_config(plan)
    require(config_pin == snapshot['runtime_sha256'], 'FIRST_EFFECT_RUNTIME_PIN')
    records = operation.private_directory(Path(config['root']) / 'records')
    intent_path, receipt_path = records / 'first-effect-intent.json', records / 'first-effect-result.json'
    require(evidence['intent_path'] == str(intent_path) and evidence['receipt_path'] == str(receipt_path),
            'FIRST_EFFECT_EXACT_LEDGER_PATHS')
    intent_raw, receipt_raw = read(intent_path), read(receipt_path)
    require(digest(intent_raw) == evidence['intent_sha256'] and digest(receipt_raw) == evidence['receipt_sha256'],
            'FIRST_EFFECT_LEDGER_PIN')
    intent, receipt = json.loads(intent_raw), json.loads(receipt_raw)
    require(intent['operation'] == plan['operation'] and intent['effect_id'] == receipt['effect_id'] ==
            status['effect_id'] and intent['kind'] == receipt['kind'] == 'SIGNER_DISPATCH' and
            receipt['intent_sha256'] == digest(intent_raw), 'FIRST_EFFECT_SIGNER_BINDING')
    observed = receipt['observed']
    request_hash = observed['request_sha256']
    require(operation.sha256(request_hash) and intent['request_sha256'] == request_hash and
            observed['request_path'] == str(records / ('rpc-' + request_hash + '-intent.json')) and
            observed['result_path'] == str(records / ('rpc-' + request_hash + '-result.json')),
            'FIRST_EFFECT_ACTUAL_DISPATCH_PATHS')
    request_raw, result_raw = read(observed['request_path']), read(observed['result_path'])
    request, result = json.loads(request_raw), json.loads(result_raw)
    require(digest(transfer.canonical(request['request'])) == request_hash and
            digest(result_raw) == observed['result_sha256'] and result['intent_sha256'] == digest(request_raw),
            'FIRST_EFFECT_ACTUAL_DISPATCH_HASHES')
    process = observed['process']
    require(process == intent['process'] and type(process['pid']) is int and process['pid'] > 0 and
            str(process['start_ticks']).isdigit() and re.fullmatch('[a-f0-9-]{36}', process['boot_id']) and
            re.fullmatch('[a-f0-9]{32}', process['invocation_id']), 'FIRST_EFFECT_PROCESS_IDENTITY')
    require(request['effect_id'] == status['effect_id'] and request['process'] == process and
            request['action'] == observed['action'] and request['request_sha256'] == request_hash,
            'FIRST_EFFECT_DISPATCH_BINDING')
    cycle = cycle_authority(plan, config, status, request, intent, receipt)
    require(observed['action'] == request['request']['action'], 'FIRST_EFFECT_ACTION_BINDING')
    budget.remaining()
    summary = dict(result='FIRST_SUCCESSOR_DISPATCH_RECORDED', effect_id=status['effect_id'],
                action=observed['action'], request_sha256=request_hash, result_sha256=digest(result_raw),
                business_completion='NOT_INFERRED_FROM_DISPATCH', invocation_id=process['invocation_id'],
                cycle=cycle)
    owner = result.get('value')
    if observed['action'] == 'acquire':
        require(request['request']['expected_source_sha256'] == status['pins']['signer_source'],
                'FIRST_EFFECT_NATIVE_ARCHIVE')
        if isinstance(owner, dict) and owner.get('state') == 'ACQUIRED' and owner.get('operation_id') == request['request']['operation_id']:
            readback = native_owner_readback(config, owner, status, budget)
            summary.update(result='FIRST_AUTHORITATIVE_WRITE', kind='OWNER_ACQUIRED',
                           business_completion='ACQUIRED_ONLY_NOT_MIGRATION_COMMITTED',
                           operation_id=owner['operation_id'], native_owner=readback,
                           old_owner_rollback_permitted=False)
    return summary


def cycle_authority(plan, config, status, request, intent, receipt):
    identifier = request['request']['operation_id']
    require(isinstance(identifier, str) and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]{15,95}', identifier) and
            identifier != plan['operation'], 'FIRST_EFFECT_NEW_CYCLE_REQUIRED')
    path = Path(config['root']) / 'records/cycles' / identifier / 'intent.json'
    raw = read(path)
    cycle = json.loads(raw)
    seconds = config.get('cycle_seconds', 600)
    require(type(seconds) is int and 1 <= seconds <= 600 and
            cycle['operation_id'] == identifier and cycle['transfer_operation'] == plan['operation'] and
            cycle['effect_id'] == status['effect_id'], 'FIRST_EFFECT_CYCLE_BINDING')
    permit_raw = read(Path(plan['state_root']) / 'permit.json')
    permit = json.loads(permit_raw)
    require(cycle['admission_sha256'] == digest(permit_raw) and permit['activation_permitted'] is True and
            permit['effect_id'] == status['effect_id'] and permit['operation'] == plan['operation'] and
            permit['operation_plan_sha256'] == plan['_plan_sha256'] and
            permit['plan_sha256'] == plan['admission']['runtime']['plan']['sha256'] and
            permit['expires_at'] == plan['expires_at'], 'FIRST_EFFECT_DURABLE_ADMISSION')
    created, expires = cycle['created_at'], cycle['expires_at']
    require(type(created) in (int, float) and type(expires) in (int, float) and
            cycle['at'] == created and expires == created + seconds and created <= time.time() and
            all(type(value.get('at')) in (int, float) and created <= value['at'] <= expires
                for value in (request, intent, receipt)) and
            request['at'] <= receipt['at'] and intent['at'] <= receipt['at'], 'FIRST_EFFECT_CYCLE_WINDOW')
    process = cycle['process']
    require(type(process['pid']) is int and process['pid'] > 0 and str(process['start_ticks']).isdigit() and
            re.fullmatch('[a-f0-9-]{36}', process['boot_id']) and
            re.fullmatch('[a-f0-9]{32}', process['invocation_id']), 'FIRST_EFFECT_CYCLE_PROCESS')
    return dict(operation_id=identifier, intent_sha256=digest(raw), created_at=created, expires_at=expires)


def native_owner_readback(config, acquired, status, budget):
    node_path = Path(config['root']) / 'config/node.json'
    raw = read(node_path)
    require(digest(raw) == status['pins']['artifacts']['config/node.json'], 'FIRST_EFFECT_NATIVE_CONFIG')
    native = json.loads(raw)
    require(native['role'] == 'RU' and native['source_sha256'] == status['pins']['signer_source'],
            'FIRST_EFFECT_NATIVE_AUTHORITY')
    state = operation.private_directory(native['state'])
    target = operation.absolute(config['target_root'])
    require(target in state.parents, 'FIRST_EFFECT_NATIVE_STATE_MAPPING')
    lock = state / 'operation.lock'
    read(lock)
    descriptor = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('FIRST_EFFECT_NATIVE_OPERATION_BUSY') from None
        owner_path = state / 'owner.json'
        if owner_path.exists():
            raw = read(owner_path)
            owner = json.loads(raw)
            if owner.get('operation_id') == acquired['operation_id']:
                require(owner.get('schema') == acquired.get('schema') == 1 and
                        owner.get('expected_state') == acquired.get('expected_state'), 'FIRST_EFFECT_NATIVE_OWNER_CHANGED')
                budget.remaining()
                return dict(result='OWNER_PRESENT', state=owner['state'], sha256=digest(raw))
        completed = json.loads(read(state / 'completed.json'))
        entry = completed.get(acquired['operation_id'], {})
        require(entry.get('result') in ('CLEANED', 'CLEANED_FENCED_ROLLBACK'), 'FIRST_EFFECT_NATIVE_HISTORY_REQUIRED')
        archive = state / 'archive' / acquired['operation_id']
        manifest = json.loads(read(archive / 'archive-manifest.json'))
        require(digest(transfer.canonical(manifest)) == entry['manifest_sha256'], 'FIRST_EFFECT_NATIVE_ARCHIVE_MANIFEST')
        raw = read(archive / 'plan.json')
        saved = json.loads(raw)
        require(manifest.get('plan.json') == digest(raw) and saved['operation_id'] == acquired['operation_id'] and
                saved['ru_expected'] == acquired['expected_state'], 'FIRST_EFFECT_NATIVE_ARCHIVED_OWNER')
        budget.remaining()
        return dict(result='OWNER_ARCHIVED', manifest_sha256=entry['manifest_sha256'])
    finally:
        os.close(descriptor)


def run(plan_path, pin, action, *, history=False):
    require(action in ('admit', 'first-effect', 'status', 'reconcile'), 'ADMISSION_ACTION')
    readonly = action in ('status', 'reconcile', 'first-effect')
    require(not history or readonly, 'HISTORY_CANNOT_AUTHORIZE_EFFECTS')
    plan = load_plan(plan_path, pin, history=history)
    budget = Budget(time.time() + 120 if history else plan['expires_at'])
    if not readonly:
        operation.preflight_files(plan, budget)
    config = plan['admission']
    common = dict(operation=plan['operation'], manifest_sha256=plan['manifest_sha256'], plan_sha256=pin,
                  expires_at=plan['expires_at'], mode='HISTORICAL_READ_ONLY' if history else
                  'READ_ONLY' if readonly else 'ORIGINAL_WINDOW', repeated_business_effect=False,
                  first_effect_scope='NATIVE_OWNER_ONLY', earlier_api_publication_effects_possible=True,
                  authoritative_effect_absence_proven=False, old_writer_reopen_permitted=False)
    authority_plan = dict(plan, state_root=config['authority_root'])
    with ExitStack() as stack:
        if readonly:
            stack.enter_context(operation.readonly_window(budget))
        stack.enter_context(operation.locked_root(plan, budget))
        authority = stack.enter_context(operation.locked_root(authority_plan, budget))
        claim = authority / 'successor.json'
        root = Path(plan['state_root'])
        if claim.exists():
            bound_record(claim, plan, pin)
        snapshot_path = root / 'snapshot.json'
        intent = root / 'admission-intent.json'
        terminal = root / 'admission-terminal.json'
        require(not terminal.exists() or intent.exists(), 'ADMISSION_TERMINAL_WITHOUT_INTENT')
        if not snapshot_path.exists():
            if readonly:
                return dict(common, result='ADMISSION_NOT_STARTED')
            require(action == 'admit', 'FIRST_EFFECT_REQUIRES_ADMISSION')
            snapshot = inactive_snapshot(plan, budget)
            save(snapshot_path, binding(plan, pin, snapshot, result='VERIFIED_INACTIVE_SNAPSHOT'))
        snapshot = retained_snapshot(plan, pin, root)
        if not intent.exists():
            if readonly:
                return dict(common, result='ADMISSION_NOT_STARTED')
            require(action == 'admit', 'FIRST_EFFECT_REQUIRES_ADMISSION')
            inactive = inactive_snapshot(plan, budget)
            require(inactive == snapshot, 'ADMISSION_PRESTATE_CHANGED')
            runtime_intent, runtime_terminal = root / 'runtime-intent.json', root / 'runtime-terminal.json'
            if runtime_intent.exists():
                bound_record(runtime_intent, plan, pin, snapshot)
                ready = operation.component(config['runtime'], 'status', plan, budget)
            else:
                save(runtime_intent, binding(plan, pin, snapshot, result='RUNTIME_INTENT'))
                operation.component(config['runtime'], 'run', plan, budget)
                ready = operation.component(config['runtime'], 'status', plan, budget)
            runtime_binding(ready, snapshot)
            inactive_runtime(ready, normal_config(plan)[0])
            require(ready['result'] == config['runtime']['success_result'], 'ADMISSION_RUNTIME_UNKNOWN_NO_REPLAY')
            if not runtime_terminal.exists():
                save(runtime_terminal, binding(plan, pin, snapshot, result='RUNTIME_READY', receipt=ready))
            else:
                bound_record(runtime_terminal, plan, pin, snapshot)
            require(inactive_snapshot(plan, budget) == snapshot, 'ADMISSION_RUNTIME_CHANGED_TARGET')
            save(intent, binding(plan, pin, snapshot, result='ADMISSION_INTENT'))
            fences = live_fences(plan, snapshot, budget)
            save(root / 'live-fences.json', binding(plan, pin, snapshot, evidence=fences))
            if not claim.exists():
                save(claim, binding(plan, pin, snapshot, result='EXCLUSIVE_SUCCESSOR_RESERVED'))
            bound_record(claim, plan, pin, snapshot)
            permit = root / 'permit.json'
            save(permit, dict(schema='fc-mesh-successor-admission-v1', operation=plan['operation'],
                              manifest_sha256=plan['manifest_sha256'], expires_at=plan['expires_at'],
                              plan_sha256=config['activate']['plan']['sha256'], operation_plan_sha256=pin,
                              effect_id=ready['effect_id'], activation_permitted=True, snapshot=snapshot))
            require(time.time() - fences['observed_at'] <= config.get('live_fence_max_age_seconds', 5),
                    'ADMISSION_FENCE_STALE')
            budget.remaining()
            active = operation.component(config['activate'], 'run', plan, budget, admission=permit)
        else:
            bound_record(intent, plan, pin, snapshot)
            if not claim.exists():
                return dict(common, result='ADMISSION_UNKNOWN_NO_REPLAY')
            bound_record(claim, plan, pin, snapshot)
            bound_record(root / 'live-fences.json', plan, pin, snapshot)
            active = operation.component(config['activate'], 'status', plan, budget)
        runtime_binding(active, snapshot)
        if active['result'] != config['activate']['success_result']:
            return dict(common, result='ADMISSION_UNKNOWN_NO_REPLAY')
        ready = bound_record(root / 'runtime-terminal.json', plan, pin, snapshot)['receipt']
        require(active['effect_id'] == ready['effect_id'], 'ADMISSION_RUNTIME_EFFECT_ID')
        if terminal.exists():
            bound_record(terminal, plan, pin, snapshot)
        elif not readonly:
            budget.remaining()
            save(terminal, binding(plan, pin, snapshot, result='SUCCESSOR_ADMITTED'))
        actual = actual_effect(plan, snapshot, active, budget)
        budget.remaining()
        return dict(common, admission='SUCCESSOR_ACTIVATION_DISPATCHED', **actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('admit', 'first-effect', 'status', 'reconcile'))
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--history', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.plan, args.plan_sha256, args.action, history=args.history)))


if __name__ == '__main__':
    main()
