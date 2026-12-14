import json
from pathlib import Path
import subprocess

import pytest

from scripts import owner_week_operator_approval as approval
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


@pytest.fixture
def signed(tmp_path):
    tmp_path.chmod(0o700)
    key = tmp_path / 'disposable-key'
    subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)],
                   check=True, capture_output=True, timeout=10)
    public = key.with_suffix('.pub')
    public.chmod(0o600)
    previous = contract.Predecessor(contract.FrozenDocument.freeze(dict(operation='test-predecessor',
        forward_expires_at=10000, owner=dict(key=dict(path=str(public), **core.binding(public))))),
        '1' * 64, '2' * 64, ('test-predecessor',), 'OFFLINE_ACCEPTED_GENERATION')
    candidate = contract.FrozenDocument.freeze(dict(operation='test-weekly-successor', created_at=100,
        expires_at=604900, forward_expires_at=604899, dependency_hashes={'source': '3' * 64},
        cleanup=dict(own={'ports': [52000, 52001]}, preserve={'ports': [51000, 51001]})))
    commands = {stage: [] for stage in contract.adapter.STAGES}
    commands['SWITCH_CONSUMERS'] = [{'target': 'RU', 'action': 'exact-reviewed-switch'}]
    statement = tmp_path / 'approval'
    statement.write_bytes(core.canonical(approval.statement(candidate, previous, commands, 100, 500)))
    statement.chmod(0o600)
    subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', str(key), '-n', approval.NAMESPACE,
                    str(statement)], check=True, capture_output=True, timeout=10)
    signature = statement.with_suffix('.sig')
    signature.chmod(0o600)
    return dict(statement_path=statement, signature_path=signature, candidate=candidate, previous=previous,
                commands=commands, now=200, scratch=tmp_path)


def test_real_detached_signature_verifies_but_does_not_authorize_backend(signed):
    value = approval.verify(**signed)
    assert value.candidate_sha256 == signed['candidate'].sha256
    assert not list(signed['scratch'].glob('operator-approval-*'))
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        contract.authorize_production(value)
    request = approval.ProductionApprovalRequest(**{name: value for name, value in signed.items() if name != 'now'})
    with pytest.raises(core.Rejected, match='OPERATOR_KEY_NOT_PINNED'):
        contract.authorize_production(request)


@pytest.mark.parametrize('change', ['operation', 'command', 'expired', 'future', 'signature', 'key', 'retirement'])
def test_forged_stale_or_different_effects_refused(signed, change):
    if change == 'operation':
        value = signed['candidate'].value
        value['operation'] = 'another-operation'
        signed['candidate'] = contract.FrozenDocument.freeze(value)
    elif change == 'command':
        signed['commands']['SWITCH_CONSUMERS'][0]['target'] = 'foreign'
    elif change == 'expired':
        signed['now'] = 500
    elif change == 'future':
        signed['now'] = 99
    elif change == 'signature':
        signed['signature_path'].write_bytes(b'invalid-signature')
    elif change == 'key':
        public = Path(signed['previous'].descriptor.value['owner']['key']['path'])
        public.write_bytes(public.read_bytes() + b'changed')
    else:
        value = json.loads(signed['statement_path'].read_bytes())
        value['retirement'] = 'AUTHORIZED'
        signed['statement_path'].write_bytes(core.canonical(value))
    with pytest.raises(core.Rejected):
        approval.verify(**signed)
