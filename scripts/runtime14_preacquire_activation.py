"""One admitted RU-only runtime14 installation; no credential mutation or rollback."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from runtime14_preacquire_verifier import (API, BASELINE, CANDIDATE, MODULES, SERIALIZER, canonical,
    digest, read_root_file, require, verify_closure, verify_controller, verify_launcher)

TARGET = Path('/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270')
RENEWAL = 'family-connect-credential-renewal.service'
DIRECTORY = 'family-connect-restricted-directory-sync.service'
PROTECTED = ('BindPaths', 'BindReadOnlyPaths', 'User', 'UMask', 'NoNewPrivileges', 'PrivateTmp',
    'ProtectSystem', 'ProtectHome', 'ReadWritePaths', 'Restart', 'LimitCORE')


def unit(name):
    fields = (*PROTECTED, 'ActiveState', 'SubState', 'MainPID', 'UnitFileState', 'ExecStart')
    result = subprocess.run(['/usr/bin/systemctl', 'show', name, '--all', '--property=' + ','.join(fields)],
        capture_output=True, timeout=5, check=True)
    return dict(line.split('=', 1) for line in result.stdout.decode().splitlines())


def fresh(plan):
    require(plan['purpose'] == 'RUNTIME14_RU_ONLY_ACTIVATION_V1'
        and plan['created_at'] <= time.time() < plan['expires_at'] <= min(plan['created_at'] + 30,
            plan['forward_expires_at'] - 300), 'ACTIVATION_ADMISSION_EXPIRED')


def put_new(path, raw, mode):
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, mode)
    try:
        os.fchmod(descriptor, mode)
        os.fchown(descriptor, 0, 0)
        with os.fdopen(os.dup(descriptor), 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(descriptor)
    descriptor = os.open(Path(path).parent, os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def activate(plan, payload):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    fresh(plan)
    require(plan['sources'] == {'RU': CANDIDATE, 'NL': BASELINE, 'NL2': BASELINE}, 'MIXED_SOURCE_PLAN')
    names = {'renewal/' + name for name in MODULES} | {'node-fleet.json', 'controller-fleet.json', 'review-only-renewal.conf'}
    require(set(plan['files']) == names, 'PAYLOAD_SCHEMA')
    files = {name: read_root_file(payload / name, 0o600) for name in names}
    require({name: digest(raw) for name, raw in files.items()} == plan['files'], 'PAYLOAD_BINDING')
    require(digest(canonical({name: digest(files['renewal/' + name]) for name in MODULES})) == CANDIDATE, 'CANDIDATE_BYTES')
    candidate_config = json.loads(files['controller-fleet.json'])
    verify_controller(files['controller-fleet.json'], files['controller-fleet.json'], TARGET / 'node-fleet.json',
        {'NL1': BASELINE, 'NL2': BASELINE})
    old_raw = read_root_file(plan['old_controller']['path'], 0o600)
    require(digest(old_raw) == plan['old_controller']['sha256'], 'OLD_CONTROLLER_CHANGED')
    old = json.loads(old_raw)
    old_node_raw = read_root_file(old['node_config'], 0o600)
    require(digest(old_node_raw) == plan['old_node_sha256'], 'OLD_NODE_CHANGED')
    old_node = json.loads(old_node_raw)
    baseline = Path(plan['baseline_runtime'])
    require(digest(canonical({name: digest(read_root_file(baseline / name)) for name in MODULES})) == BASELINE,
        'BASELINE_BYTES')
    require(digest(read_root_file(old_node['api_archive'])) == API, 'API_BYTES')
    require(candidate_config == dict(old, node_config=str(TARGET / 'node-fleet.json')), 'CONTROLLER_SCOPE_EXPANDED')
    next_node = json.loads(files['node-fleet.json'])
    require({key: value for key, value in next_node.items() if key not in ('source_files', 'source_sha256')} ==
        {key: value for key, value in old_node.items() if key not in ('source_files', 'source_sha256')}, 'NODE_SCOPE_EXPANDED')
    require(digest(read_root_file(plan['serializer'])) == SERIALIZER, 'SERIALIZER_CHANGED')
    expected_argv = [plan['python'], '-I', plan['serializer'], '--runtime', str(TARGET / 'renewal'),
        '--config', str(TARGET / 'controller-fleet.json')]
    require(files['review-only-renewal.conf'] == ('[Service]\nExecStart=\nExecStart=' + ' '.join(expected_argv) + '\n').encode(),
        'DROPIN_BYTES')
    require(not TARGET.exists() and not TARGET.is_symlink(), 'VERSIONED_TARGET_EXISTS')
    dropin = Path('/etc/systemd/system') / (RENEWAL + '.d') / 'zzzzzzz-runtime14-preacquire.conf'
    require(not dropin.exists() and not dropin.is_symlink(), 'DROPIN_EXISTS')
    require(unit(RENEWAL) == plan['renewal_prestate'], 'UNIT_PREIMAGE_CHANGED')
    old_argv = re.search(r'argv\[\]=(.*?) ; ignore_errors=', plan['renewal_prestate']['ExecStart']).group(1).split()
    verify_launcher(read_root_file(plan['serializer']), old_argv,
        [plan['python'], '-I', plan['serializer'], '--runtime', str(baseline), '--config', plan['old_controller']['path']],
        {key: plan['renewal_prestate'][key] for key in PROTECTED}, {key: plan['renewal_prestate'][key] for key in PROTECTED})
    sys.path.insert(0, str(baseline))
    from node import construct
    from runtime_controller import LocalNode
    from production_controller import ProductionController
    from production_transport import SshNode
    from credential_renewal import atomic, parse, read_private
    for name in MODULES:
        import importlib
        require(Path(importlib.import_module(name[:-3]).__file__).resolve() == baseline / name, 'BASELINE_IMPORT_ORIGIN')
    node, source = construct(Path(old['node_config']))
    require(node.role == 'RU' and source == BASELINE and node.validator.all_activated, 'RU_NATIVE_ADMISSION_MODE')
    nodes = {'RU': LocalNode(node, source), 'NL': SshNode('NL', BASELINE, forced=old['ssh']),
        'NL2': SshNode('NL', BASELINE, forced=old['secondary']['ssh'])}
    controller = ProductionController(Path(old['coordinator_state']), nodes, node.validator)
    timers = (RENEWAL.replace('.service', '.timer'), DIRECTORY.replace('.service', '.timer'))
    require(set(plan['timers']) == set(timers), 'OWN_TIMER_SCOPE')
    intent_path = controller.root / ('runtime14-activation-' + plan['nonce'] + '.json')
    require(re.fullmatch('[0-9a-f]{32}', plan['nonce']) is not None and not intent_path.exists(), 'ACTIVATION_NO_REPLAY')
    for name, evidence in plan['timers'].items():
        require(unit(name) == evidence['prestate'] and evidence['prestate']['ActiveState'] in ('active', 'inactive'), 'TIMER_PREIMAGE')
        require(digest(read_root_file(evidence['definition'])) == evidence['sha256'], 'TIMER_DEFINITION')
    atomic(intent_path, canonical(dict(plan=plan, result='INTENT_NOT_ACTIVATED')))
    for name, evidence in plan['timers'].items():
        fresh(plan)
        if evidence['prestate']['ActiveState'] == 'active':
            subprocess.run(['/usr/bin/systemctl', 'stop', name], timeout=5, check=True)
    while any(unit(name)['MainPID'] != '0' for name in (RENEWAL, DIRECTORY)):
        fresh(plan)
        time.sleep(0.03)
    with controller.operation.lock(), node.operation.lock():
        marker = controller.root / 'transaction.json'
        require(digest(read_private(marker)) == plan['transaction_sha256'], 'TRANSACTION_CHANGED')
        record = parse(read_private(marker))
        require(record['state'] == 'COMMITTED' and record['commit_decided'] is True, 'CURRENT_TERMINAL_REQUIRED')
        require({path.name for path in node.state.iterdir()} <= {'operation.lock', 'archive', 'completed.json'}, 'RU_EFFECT_PRESENT')
        completed = parse(read_private(node.state / 'completed.json')).get(record['operation_id'])
        require(completed is not None and completed['result'] == 'CLEANED'
            and (node.state / 'archive' / record['operation_id']).exists(), 'RU_CLEANUP_UNCONFIRMED')
        snapshot, gateway, current, pending = controller.read(record['operation_id'])
        controller.check_admission(current)
        require(set(plan['participants']) == {'NL', 'NL2'}, 'INDEPENDENT_NL_REQUIRED')
        for role, reading in plan['participants'].items():
            require(reading['operation'] == record['operation_id'] and reading['nonce'] == plan['nonce']
                and reading['source'] == BASELINE and reading['inspect'] == current[role]
                and plan['created_at'] <= reading['observed_at'] <= time.time() < plan['expires_at'], 'NL_ADMISSION_CHANGED')
            require(set(reading['entries']) <= {'operation.lock', 'archive', 'completed.json'}
                and reading['completed']['result'] == 'CLEANED' and reading['archived'], 'NL_TERMINAL_REQUIRED')
            require(digest(canonical(reading['verification']['source_files'])) == BASELINE, 'NL_SOURCE_BYTES')
        fresh(plan)
        TARGET.mkdir(mode=0o700)
        (TARGET / 'renewal').mkdir(mode=0o700)
        for name in sorted(names - {'review-only-renewal.conf'}):
            fresh(plan)
            put_new(TARGET / name, files[name], 0o600)
        verify_closure('RU', TARGET / 'renewal', TARGET / 'node-fleet.json', files['node-fleet.json'], next_node['api_archive'])
        dropin.parent.mkdir(mode=0o755, exist_ok=True)
        require(not dropin.parent.is_symlink() and dropin.parent.stat().st_uid == 0
            and not dropin.parent.stat().st_mode & 0o022, 'DROPIN_PARENT_CUSTODY')
        fresh(plan)
        put_new(dropin, files['review-only-renewal.conf'], 0o644)
        subprocess.run(['/usr/bin/systemctl', 'daemon-reload'], timeout=5, check=True)
        actual = unit(RENEWAL)
        argv = re.search(r'argv\[\]=(.*?) ; ignore_errors=', actual['ExecStart']).group(1).split()
        verify_launcher(read_root_file(plan['serializer']), argv, expected_argv,
            {key: actual[key] for key in PROTECTED}, {key: plan['renewal_prestate'][key] for key in PROTECTED})
        require(digest(read_private(marker)) == plan['transaction_sha256'], 'TRANSACTION_CHANGED')
        atomic(controller.root / ('runtime14-activation-readback-' + plan['nonce'] + '.json'),
            canonical(dict(result='INSTALLED_NOT_NEW_ISSUANCE', effective_unit=actual, files=plan['files'],
                direct_credential_calls=0, intent_sha256=digest(read_private(intent_path)))))
    for name, evidence in plan['timers'].items():
        fresh(plan)
        require(digest(read_root_file(evidence['definition'])) == evidence['sha256'], 'TIMER_DEFINITION_CHANGED')
        if evidence['prestate']['ActiveState'] == 'active':
            subprocess.run(['/usr/bin/systemctl', 'start', name], timeout=5, check=True)
        actual = unit(name)
        require(all(actual[key] == evidence['prestate'][key] for key in ('ActiveState', 'UnitFileState')), 'OWN_RESTORE_UNKNOWN')
    receipt = dict(result='RU_ONLY_ACTIVATED_OWN_TIMERS_RESTORED', direct_credential_calls=0,
        nonce=plan['nonce'], candidate=CANDIDATE, production_acceptance=False)
    atomic(controller.root / ('runtime14-activation-receipt-' + plan['nonce'] + '.json'), canonical(receipt))
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--payload', type=Path, required=True)
    args = parser.parse_args()
    raw = read_root_file(args.plan, 0o600)
    require(digest(raw) == args.plan_sha256, 'ACTIVATION_PLAN_BINDING')
    print(json.dumps(activate(json.loads(raw), args.payload), sort_keys=True))
