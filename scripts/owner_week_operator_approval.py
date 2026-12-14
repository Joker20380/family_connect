"""Verify an operator's detached SSH signature; never produce approval or effects."""

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import tempfile

from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


NAMESPACE = 'family-connect-owner-week-effects-v1'
PRINCIPAL = 'family-connect-owner-operator'
SCHEMA = 'fc-owner-plan-operator-approval-v1'
OPERATOR_PUBLIC_KEY_SHA256 = '3e9934135172c9b4bdc4667a57f253a42550983d11213c4686bf33dced3b3777'


def statement(candidate, previous, commands, not_before, not_after):
    value = candidate.value
    core.require(type(not_before) is int and type(not_after) is int and
                 value['created_at'] <= not_before < not_after <=
                 previous.descriptor.value['forward_expires_at'] - core.MIN_HEADROOM + 1,
                 'APPROVAL_WINDOW')
    core.require(set(commands) == set(contract.adapter.STAGES), 'APPROVAL_COMMAND_STAGES')
    core.require(all(type(entries) is list for entries in commands.values()), 'APPROVAL_COMMAND_LISTS')
    return dict(schema=SCHEMA, namespace=NAMESPACE, principal=PRINCIPAL,
        candidate_sha256=candidate.sha256, predecessor_sha256=previous.descriptor.sha256,
        operation=value['operation'], predecessor_operation=previous.descriptor.value['operation'],
        expires_at=value['expires_at'], forward_expires_at=value['forward_expires_at'],
        not_before=not_before, not_after=not_after,
        commands_sha256=contract.sha(commands), source_sha256=contract.sha(value['dependency_hashes']),
        own_resources_sha256=contract.sha(value['cleanup']['own']),
        preserved_resources_sha256=contract.sha(value['cleanup']['preserve']),
        authority_policy='UNCHANGED_RU_ONLY', no_replay=True,
        admission='FRESH_INDEPENDENT_INVENTORY_AND_ACTUAL_SWITCH_TTL120_REQUIRED',
        retirement='NOT_AUTHORIZED', rollback='NOT_AUTOMATIC', production_qualification='SEPARATELY_REQUIRED')


@dataclass(frozen=True)
class VerifiedApproval:
    statement_sha256: str
    signature_sha256: str
    operator_key_sha256: str
    candidate_sha256: str
    not_after: int


@dataclass(frozen=True)
class ProductionApprovalRequest:
    statement_path: Path
    signature_path: Path
    candidate: contract.FrozenDocument
    previous: contract.Predecessor
    commands: dict
    scratch: Path


def verify_existing_operator(request, now):
    core.require(type(request) is ProductionApprovalRequest, 'PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED')
    core.require(request.previous.descriptor.value['owner']['key']['sha256'] == OPERATOR_PUBLIC_KEY_SHA256,
                 'OPERATOR_KEY_NOT_PINNED')
    contract.verify_sources()
    dependencies = request.candidate.value['dependency_hashes']
    core.require(all(dependencies.get(name) == digest for name, digest in contract.SOURCE_HASHES.items()),
                 'OPERATOR_APPROVAL_SOURCE_CHANGED')
    return verify(request.statement_path, request.signature_path, request.candidate, request.previous,
                  request.commands, now, request.scratch)


def verify(statement_path, signature_path, candidate, previous, commands, now, scratch):
    core.require(type(now) is int, 'APPROVAL_TIME')
    approval_raw = core.read_bound(statement_path, core.binding(statement_path), limit=32768)
    signature = core.read_bound(signature_path, core.binding(signature_path), limit=32768)
    approval = json.loads(approval_raw)
    expected = statement(candidate, previous, commands, approval['not_before'], approval['not_after'])
    core.require(approval_raw == core.canonical(expected), 'APPROVAL_EXACT_PLAN_SCOPE')
    core.require(approval['not_before'] <= now < approval['not_after'], 'APPROVAL_EXPIRED_OR_FUTURE')
    key = previous.descriptor.value['owner']['key']
    raw_key = core.read_bound(key['path'], key, limit=16384)
    words = raw_key.decode('ascii').strip().split()
    core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'APPROVAL_EXISTING_OPERATOR_KEY')
    decoded = base64.b64decode(words[1], validate=True)
    core.require(len(decoded) == 51 and decoded[:19] == b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00 ',
                 'APPROVAL_KEY_ENCODING')
    scratch = contract.adapter.private_root(scratch)
    with tempfile.TemporaryDirectory(prefix='operator-approval-', dir=scratch) as temporary:
        directory = Path(temporary)
        signer_path = directory / 'allowed-signers'
        signer_path.write_text(PRINCIPAL + ' namespaces="' + NAMESPACE + '" ' + ' '.join(words[:2]) + '\n')
        signer_path.chmod(0o600)
        signature_copy = directory / 'signature'
        signature_copy.write_bytes(signature)
        signature_copy.chmod(0o600)
        result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', str(signer_path),
            '-I', PRINCIPAL, '-n', NAMESPACE, '-s', str(signature_copy)], input=approval_raw,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
            env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'HOME': str(directory)})
    core.require(result.returncode == 0, 'OPERATOR_SIGNATURE_NOT_VERIFIED')
    core.require(core.read_bound(statement_path, core.binding(statement_path)) == approval_raw and
                 core.read_bound(signature_path, core.binding(signature_path)) == signature and
                 core.read_bound(key['path'], key) == raw_key, 'APPROVAL_CHANGED_DURING_VERIFY')
    return VerifiedApproval(core.digest(approval_raw), core.digest(signature), key['sha256'],
                            candidate.sha256, approval['not_after'])
