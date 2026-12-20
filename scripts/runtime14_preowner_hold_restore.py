"""Release one recorded own renewal hold after confirmed C reconciliation and cleanup."""
import argparse
import importlib
import json
from pathlib import Path
import subprocess
import sys

import runtime14_preowner_recovery as recovery
from runtime14_preacquire_verifier import (BASELINE, MODULES, canonical, digest, read_root_file,
    require, verify_closure, verify_controller)


def unit(name):
    result = subprocess.run(['/usr/bin/systemctl', 'show', name,
        '--property=ActiveState,UnitFileState,MainPID'], capture_output=True, timeout=5, check=True)
    return dict(line.split('=', 1) for line in result.stdout.decode().splitlines())


def release(scope, original_hash, runtime, config_path):
    require(scope['observer']['hold_restore_sha256'] == digest(read_root_file(__file__))
        and scope['observer']['recovery_sha256'] == digest(read_root_file(recovery.__file__)), 'RESTORE_SOURCE_BINDING')
    config_raw = read_root_file(config_path, 0o600)
    require(digest(config_raw) == scope['controller_config_sha256'], 'CONTROLLER_BINDING')
    config = json.loads(config_raw)
    verify_controller(config_raw, config_raw, config['node_config'], {'NL1': BASELINE, 'NL2': BASELINE})
    node_raw = read_root_file(config['node_config'], 0o600)
    verify_closure('RU', runtime, config['node_config'], node_raw, json.loads(node_raw)['api_archive'])
    require(digest(node_raw) == scope['participants']['RU']['config_sha256'], 'NODE_CONFIG_BINDING')
    sys.path.insert(0, str(runtime))
    for name in MODULES:
        require(Path(importlib.import_module(name[:-3]).__file__).resolve() == runtime / name, 'IMPORT_ORIGIN')
    from node import construct
    from runtime_controller import LocalNode
    from production_controller import ProductionController
    from production_transport import SshNode
    from credential_renewal import atomic, parse, read_private
    node, source = construct(Path(config['node_config']))
    nodes = {'RU': LocalNode(node, source), 'NL': SshNode('NL', BASELINE, forced=config['ssh']),
        'NL2': SshNode('NL', BASELINE, forced=config['secondary']['ssh'])}
    controller = ProductionController(Path(config['coordinator_state']), nodes, node.validator)
    recovery.check_scope(scope, controller, node, controller.clock())
    with recovery.lock_boundary(controller, node, scope):
        original_raw = read_private(controller.root / ('preowner-closure-' + scope['operation'] + '.json'))
        require(digest(original_raw) == original_hash, 'ORIGINAL_INTENT_CHANGED')
        original = parse(original_raw)
        terminal = recovery.read_terminal(controller, original['scope'])
        require(terminal['terminal_sha256'] == scope['transaction_sha256'], 'TERMINAL_CHANGED')
        proof = parse(read_private(controller.root / ('preowner-reconcile-proof-' + scope['nonce'] + '.json')))
        require(proof['action'] == 'C' and proof['scope'] == scope and proof['original_intent_sha256'] == original_hash
            and proof['result'] == 'PRE_EFFECT_ABSENCE_RECONFIRMED', 'FRESH_C_REQUIRED')
        cleanup = parse(read_private(controller.root / ('preowner-cleanup-receipt-' + scope['nonce'] + '.json')))
        restored_raw = read_private(controller.root / ('preowner-restore-receipt-' + scope['nonce'] + '.json'))
        require(cleanup['result'] == 'OWN_WRAPPERS_STOPPED' and cleanup['restore_receipt_sha256'] == digest(restored_raw)
            and parse(restored_raw)['terminal_sha256'] == scope['transaction_sha256'], 'WRAPPER_CLEANUP_UNCONFIRMED')
        expected = [original['wrapper'], proof['wrapper']]
        require(cleanup['wrappers'] == [dict(unit=value['unit'], invocation=value['invocation']) for value in expected],
            'WRAPPER_CLEANUP_BINDING')
        for value in expected:
            current = unit(value['unit'])
            require(current['ActiveState'] == 'inactive' and current['MainPID'] == '0', 'WRAPPER_RUNNING')
        recovery.empty_state(node.state, scope['operation'])
        require(unit('family-connect-credential-renewal.service')['MainPID'] == '0', 'CONTROLLER_RUNNING')
        hold = original['scope']['renewal_hold']
        hold_raw = read_root_file(hold['intent_path'], 0o600)
        require(digest(hold_raw) == hold['intent_sha256'], 'ORIGINAL_HOLD_CHANGED')
        owned = parse(hold_raw)
        require(owned['operation'] == scope['operation'] and owned['prestate']['ActiveState'] in ('active', 'inactive'), 'HOLD_PRESTATE')
        definition = owned['renewal_definition']
        require(definition['path'] == '/etc/systemd/system/family-connect-credential-renewal.timer'
            and digest(read_root_file(definition['path'])) == definition['sha256'], 'HOLD_DEFINITION_CHANGED')
        before = unit(hold['unit'])
        require(before['ActiveState'] == 'inactive' and before['UnitFileState'] == owned['prestate']['UnitFileState'], 'HOLD_LOST')
        path = controller.root / ('preowner-renewal-release-' + original_hash + '.json')
        require(not path.exists(), 'RELEASE_INTENT_EXISTS_READBACK_ONLY')
        recovery.check_scope(scope, controller, node, controller.clock())
        atomic(path, canonical(dict(scope=scope, original_intent_sha256=original_hash, before=before,
            cleanup_sha256=digest(canonical(cleanup)), hold_sha256=hold['intent_sha256'])))
        recovery.check_scope(scope, controller, node, controller.clock())
        if owned['prestate']['ActiveState'] == 'active':
            subprocess.run(['/usr/bin/systemctl', 'start', hold['unit']], timeout=5, check=True)
        after = unit(hold['unit'])
        require(all(after[key] == owned['prestate'][key] for key in ('ActiveState', 'UnitFileState')), 'OWN_RENEWAL_RESTORE_UNKNOWN')
        result = dict(result='OWN_RENEWAL_PRESTATE_RESTORED', before=before, after=after,
            closure_replayed=False, direct_credential_calls=0, intent_sha256=digest(read_private(path)))
        atomic(controller.root / ('preowner-renewal-released-' + original_hash + '.json'), canonical(result))
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--scope', type=Path, required=True)
    parser.add_argument('--scope-sha256', required=True)
    parser.add_argument('--original-intent-sha256', required=True)
    args = parser.parse_args()
    raw = read_root_file(args.scope, 0o600)
    require(digest(raw) == args.scope_sha256, 'SCOPE_HASH')
    print(json.dumps(release(json.loads(raw), args.original_intent_sha256, args.runtime, args.config), sort_keys=True))
