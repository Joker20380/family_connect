import json
from pathlib import Path

import pytest

from scripts import runtime14_preacquire_verifier as verifier


def test_terminal_does_not_convert_not_started_or_noop_to_issuance():
    completed = {role: {'operation': {'result': 'CLEANED'}} for role in ['RU', 'NL1', 'NL2']}
    pending = dict.fromkeys(completed, [])
    record = dict(operation_id='operation', state='COMMITTED', commit_decided=True)
    assert verifier.classify_terminal(record, completed, pending)['result'] == 'COMMITTED_CLEANED_NOT_MATERIAL_ACCEPTANCE'
    for state in ['NOT_STARTED', 'NOOP', 'RECOVERY_REQUIRED', 'ACQUIRING']:
        with pytest.raises(verifier.Rejected, match='UNKNOWN_NONTERMINAL'):
            verifier.classify_terminal(dict(record, state=state), completed, pending)
    with pytest.raises(verifier.Rejected, match='UNKNOWN_PENDING_EFFECTS'):
        verifier.classify_terminal(record, completed, dict(pending, RU=['owner.json']))
    with pytest.raises(verifier.Rejected, match='UNKNOWN_CLEANUP'):
        verifier.classify_terminal(record, dict(completed, NL2={}), pending)


@pytest.mark.parametrize('field', ['node_config', 'nl_source_sha256', 'secondary', 'schema'])
def test_controller_requires_exact_plan_not_node_report(field):
    config = dict(schema=2, node_config='/candidate/node.json', coordinator_state='/existing/state',
        nl_source_sha256=verifier.BASELINE, approved_leaf_crl_schedule=True,
        ssh=dict(key='/key', known_hosts='/pins', target='root@nl1'),
        secondary=dict(source_sha256=verifier.BASELINE, ssh=dict(key='/key', known_hosts='/pins2', target='root@nl2')))
    raw = verifier.canonical(config)
    assert verifier.verify_controller(raw, raw, '/candidate/node.json', {'NL1': verifier.BASELINE, 'NL2': verifier.BASELINE}) == config
    with pytest.raises(verifier.Rejected, match='CONTROLLER_PREIMAGE_CHANGED'):
        verifier.verify_controller(verifier.canonical(dict(config, **{field: None})), raw, '/candidate/node.json', {})


def test_self_reported_hash_cannot_replace_bytes():
    config = dict(role='RU', source_sha256=verifier.CANDIDATE,
        source_files={name: '0' * 64 for name in verifier.MODULES}, api_archive='/api', api_sha256=verifier.API)
    raw = verifier.canonical(config)
    def read(path):
        return raw if str(path) == '/config' else b'changed bytes'
    with pytest.raises(verifier.Rejected, match='SOURCE_BYTES_CHANGED'):
        verifier.verify_closure('RU', '/runtime', '/config', raw, '/api', read=read)


@pytest.mark.parametrize('role,source', [('RU', verifier.BASELINE), ('NL1', verifier.CANDIDATE), ('NL2', verifier.CANDIDATE)])
def test_only_exact_mixed_combination(role, source):
    raw = verifier.canonical(dict(source_files=dict.fromkeys(verifier.MODULES, '0' * 64), source_sha256=source))
    with pytest.raises(verifier.Rejected, match='MIXED_SOURCE_PLAN'):
        verifier.verify_closure(role, '/runtime', '/config', raw, '/api', read=lambda path: raw)
