"""Explicit, separately admitted closure of a runtime14 RU-acquire refusal."""
import copy
import re


RUNTIME14 = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'


def check_empty_state(state, operation):
    from credential_renewal import parse, read_private, require

    require({path.name for path in state.iterdir()} <= {'operation.lock', 'completed.json', 'archive'},
            'OWNERSHIP_OR_PARTIAL_EFFECT')
    completed = state / 'completed.json'
    require(not completed.exists() or operation not in parse(read_private(completed)), 'OPERATION_ALREADY_EXECUTED')
    require(not (state / 'archive' / operation).exists(), 'OPERATION_ARCHIVED')


def abort_unstarted(controller, node, operation, expected_sha256, observe, *, observation_nonce, apply=False,
                    fault=lambda event: None):
    from credential_renewal import atomic, canonical, digest, parse, read_private, require

    require(re.fullmatch('[a-z0-9-]{16,96}', operation) is not None, 'OPERATION_ID')
    require(re.fullmatch('[0-9a-f]{32}', observation_nonce) is not None, 'OBSERVATION_NONCE')
    require(node.role == 'RU' and controller.multiple and controller.validator.all_activated
            and list(controller.nodes) == ['RU', 'NL', 'NL2']
            and controller.nodes['RU'].node is node, 'LOCAL_RU_FIRST_REQUIRED')
    marker = controller.root / 'transaction.json'
    intent_path = controller.root / ('unstarted-stale-abort-' + operation + '.json')
    with controller.operation.lock(), node.operation.lock():
        raw = read_private(marker)
        record = parse(raw)
        require(record['operation_id'] == operation, 'OPERATION_ID')
        require(not intent_path.exists(), 'INTENT_EXISTS_READBACK_REQUIRED_NO_REPLAY')
        require(digest(raw) == expected_sha256, 'TRANSACTION_CHANGED')
        require(set(record) == {'schema', 'operation_id', 'state', 'first_cause', 'before_sha256',
                    'before', 'previous', 'previous_secondary', 'acquired', 'quiesced', 'commit_decided', 'gate'}
                and record['schema'] == 1 and record['state'] == 'RECOVERY_REQUIRED'
                and record['first_cause'] == 'STALE_NODE_STATE' and record['acquired'] == []
                and record['quiesced'] == [] and record['commit_decided'] is False,
                'UNSTARTED_RU_ACQUIRE_REQUIRED')
        require(digest(canonical(record['before'])) == record['before_sha256'], 'BEFORE_BINDING')
        check_empty_state(node.state, operation)
        plan = controller.root / 'plan.json'
        require(not plan.exists() or parse(read_private(plan))['operation_id'] != operation,
                'PREPARATION_ARTIFACT_PRESENT')
        witness = observe(operation)
        require(set(witness) == set(controller.nodes), 'NODE_SET')
        for role, reading in witness.items():
            require(reading['operation'] == operation and reading['source'] == RUNTIME14
                    and reading['nonce'] == observation_nonce
                    and 0 <= controller.clock() - reading['observed_at'] < 30
                    and reading['role'] == role and reading['state_entries'] <=
                    {'operation.lock', 'completed.json', 'archive'}
                    and reading['completed'] is None and reading['archive_exists'] is False,
                    'INDEPENDENT_STATE_PROOF')
        previous, gateway, current, pending = controller.read(operation)
        require(not pending and previous == record['previous']
                and gateway['secondary_snapshot'] == record['previous_secondary'], 'PREDECESSOR_CHANGED')
        for role, actual in current.items():
            expected = copy.deepcopy(record['before'][role])
            compared = copy.deepcopy(actual)
            require(witness[role]['inspect'] == actual, 'INDEPENDENT_INSPECT_CHANGED')
            if role == 'RU':
                expected.pop('database_sha256')
                compared.pop('database_sha256')
            require(compared == expected, 'NON_DATABASE_STATE_CHANGED')
        require(current['RU']['database_sha256'] != record['before']['RU']['database_sha256'],
                'NO_DATABASE_DRIFT')
        require(read_private(marker) == raw, 'TRANSACTION_CHANGED')
        require(all(0 <= controller.clock() - value['observed_at'] < 30 for value in witness.values()),
                'OBSERVATION_STALE')
        check_empty_state(node.state, operation)
        intent = dict(schema=1, purpose='RUNTIME14_UNSTARTED_RU_ACQUIRE_ABORT', operation_id=operation,
                      record_before=record, transaction_sha256=expected_sha256, current=current,
                      witness={role:dict(value, state_entries=sorted(value['state_entries']))
                               for role, value in witness.items()}, timestamp=int(controller.clock()))
        terminal = dict(record, state='ABORTED', terminal_result='UNSTARTED_ABORTED_READERS_UNCHANGED',
                        unstarted_abort_sha256=digest(canonical(intent)))
        if apply:
            atomic(intent_path, canonical(intent))
            fault('intent')
            require(read_private(marker) == raw, 'TRANSACTION_CHANGED')
            check_empty_state(node.state, operation)
            atomic(marker, canonical(terminal))
            fault('terminal')
            require(controller.receipts(terminal), 'TERMINAL_RECEIPT_UNKNOWN')
            fault('receipt')
        return dict(result='UNSTARTED_ABORTED' if apply else 'UNSTARTED_ABORTABLE', operation_id=operation,
                    first_cause=record['first_cause'], database_writes=0, material_writes=0,
                    readers_changed=False, terminal_sha256=digest(canonical(terminal)))
