import copy
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from scripts import owner_week_issuance_sandbox as issuance


@pytest.fixture
def materials():
    before = dict(nodes={role: dict(gateway=role, anchor_sha256='a' * 64, normal_ttl=14400,
        crl_sequence=1, minimum_crl=1, minimum_revision=1, crl_sha256='b' * 64,
        leaf_sha256='c' * 64, leaf_expires_at=100, crl_expires_at=104) for role in ('NL1', 'NL2')})
    after = copy.deepcopy(before)
    for node in after['nodes'].values():
        node.update(crl_sequence=2, minimum_crl=2, crl_sha256='d' * 64,
                    leaf_sha256='e' * 64, leaf_expires_at=12100, crl_expires_at=12104)
    return before, after


def test_normal_ttl_material_change_does_not_claim_physical_acceptance(materials):
    assert issuance.verify_material_change(*materials) is None


@pytest.mark.parametrize('field', ['crl_sequence', 'minimum_crl', 'crl_sha256', 'leaf_sha256',
                                 'leaf_expires_at', 'crl_expires_at'])
@pytest.mark.parametrize('role', ['NL1', 'NL2'])
def test_stale_material_or_floor_is_rejected(materials, field, role):
    before, after = materials
    after['nodes'][role][field] = before['nodes'][role][field]
    with pytest.raises(Exception):
        issuance.verify_material_change(before, after)


@pytest.mark.parametrize('field,value', [('gateway', 'foreign'), ('anchor_sha256', 'f' * 64),
                                       ('normal_ttl', 120), ('minimum_revision', 0)])
def test_identity_trust_policy_or_revision_cannot_regress(materials, field, value):
    before, after = materials
    after['nodes']['NL2'][field] = value
    with pytest.raises(Exception):
        issuance.verify_material_change(before, after)


def test_both_gateways_must_share_new_crl(materials):
    before, after = materials
    after['nodes']['NL2']['crl_sha256'] = 'f' * 64
    with pytest.raises(Exception, match='ISSUANCE_COMMON_CRL'):
        issuance.verify_material_change(before, after)


@pytest.mark.parametrize('fields', [dict(payload='secret'), dict(stderr='secret'), dict(private_key='secret'),
    dict(environment='secret'), dict(action='PRIVATE KEY'), dict(action='opaque-secret'),
    dict(reason='opaque-secret'), dict(stage='PASS'), dict(role='OWNER'), dict(at=float('nan')),
    dict(generation='new-label-only'), dict(connection='opaque-secret'), dict(returncode=True),
    dict(request_sha256='secret'), dict(operation='invalid'), dict(outcome='COMMITTED')])
def test_non_allowlisted_evidence_is_rejected(fields):
    with pytest.raises(Exception):
        issuance.safe_record(**fields)


@pytest.fixture
def dispatch():
    return dict(operation='scheduled-1797160000-' + '1' * 16, action='stage', role='NL1',
        request_sha256='a' * 64, sandbox_operation='preview-sandbox-' + '2' * 16,
        generation='new', connection='10.1.1.1 2345 10.1.1.2 22')


def test_restart_or_lost_ack_never_replays(tmp_path, dispatch):
    journal = issuance.DispatchJournal(tmp_path)
    journal.intent(**dispatch)
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        issuance.DispatchJournal(tmp_path).intent(**dispatch)


@pytest.mark.parametrize('outcome,returncode,stage', [('PASS', 0, 'ACK'), ('REFUSED', 0, 'UNKNOWN'),
                                                   ('UNKNOWN', 0, 'UNKNOWN'), ('PASS', 1, 'UNKNOWN')])
def test_completed_or_refused_ack_cannot_authorize_reexecution(tmp_path, dispatch, outcome, returncode, stage):
    journal = issuance.DispatchJournal(tmp_path)
    token = journal.intent(**dispatch)
    assert journal.acknowledge(token, response_sha256='b' * 64, returncode=returncode, outcome=outcome)['stage'] == stage
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        journal.intent(**dispatch)
    assert len(list(tmp_path.glob('*.json'))) == 2


def test_unknown_blocks_a_different_mutating_action(tmp_path, dispatch):
    journal = issuance.DispatchJournal(tmp_path)
    journal.intent(**dispatch)
    with pytest.raises(Exception, match='ISSUANCE_UNRESOLVED_INTENT'):
        journal.intent(**dict(dispatch, action='promote'))


def test_unknown_blocks_a_fresh_operation(tmp_path, dispatch):
    journal = issuance.DispatchJournal(tmp_path)
    journal.intent(**dispatch)
    with pytest.raises(Exception, match='ISSUANCE_UNRESOLVED_INTENT'):
        journal.intent(**dict(dispatch, operation='scheduled-1797169999-' + '9' * 16))
    assert len(list(tmp_path.glob('*.json'))) == 1


@pytest.mark.parametrize('outcome,returncode', [('REFUSED', 0), ('UNKNOWN', 0), ('PASS', 1)])
def test_unconfirmed_ack_blocks_next_action(tmp_path, dispatch, outcome, returncode):
    journal = issuance.DispatchJournal(tmp_path)
    token = journal.intent(**dispatch)
    journal.acknowledge(token, response_sha256='b' * 64, returncode=returncode, outcome=outcome)
    with pytest.raises(Exception, match='ISSUANCE_UNRESOLVED_INTENT'):
        journal.intent(**dict(dispatch, action='promote'))


def test_real_write_sequence_requires_every_prior_ack(tmp_path, dispatch):
    journal = issuance.DispatchJournal(tmp_path)
    for action in ('acquire', 'quiesce', 'stage', 'promote', 'commit-decision', 'resume', 'cleanup'):
        token = journal.intent(**dict(dispatch, action=action))
        journal.acknowledge(token, response_sha256='b' * 64, returncode=0, outcome='PASS')
    assert len(list(tmp_path.glob('*.ack.json'))) == 7


def test_unknown_request_payload_change_does_not_create_new_dispatch(tmp_path, dispatch):
    journal = issuance.DispatchJournal(tmp_path)
    journal.intent(**dispatch)
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        journal.intent(**dict(dispatch, request_sha256='f' * 64))


def test_fixture_cannot_run_on_host():
    if Path('/opt/fc-test/issuance-mode.json').exists():
        pytest.skip('already inside explicitly marked test namespace')
    with pytest.raises(Exception, match='ISSUANCE_SANDBOX_ONLY'):
        issuance.fixture_boundary()


@pytest.fixture
def source_package():
    package = os.environ.get('FC_WEEK_ISSUANCE_PACKAGE')
    finite = os.environ.get('FC_WEEK_ISSUANCE_FINITE')
    if not package or not finite:
        pytest.skip('private accepted source package not supplied')
    return Path(package), Path(finite)


def test_installed_17_files_14_modules_and_serialized_origin(source_package):
    report = issuance.audit_sources(*source_package)
    assert len(report['files']) == 17 and len(report['source_files']) == 14
    assert report['source_sha256'] == issuance.native.SOURCE_SHA
    assert report['launcher_sha256'] == issuance.LAUNCHER_SHA


def test_mismatched_finite_pin_fails_before_source_use(source_package, tmp_path):
    damaged = tmp_path / 'finite.json'
    damaged.write_bytes(source_package[1].read_bytes() + b' ')
    with pytest.raises(Exception, match='ISSUANCE_FINITE_PIN'):
        issuance.audit_sources(source_package[0], damaged)


def test_mismatched_source_pin(source_package, tmp_path):
    package, finite = source_package
    target = tmp_path / 'package'
    shutil.copytree(package, target)
    runtime = target / 'executable_sources' / issuance.native.RUNTIME.lstrip('/') / 'runtime_controller.py'
    runtime.write_bytes(runtime.read_bytes() + b'\n')
    with pytest.raises(Exception, match='ISSUANCE_SOURCE_PIN'):
        issuance.audit_sources(target, finite)


def test_local_completion_never_accepts_synthetic_status(tmp_path):
    (tmp_path / 'coordinator').mkdir()
    (tmp_path / 'coordinator/transaction.json').write_text(json.dumps(dict(status='PASS', operation_id='scheduled-old')))
    with pytest.raises(Exception):
        issuance.verify_local_completion(tmp_path, {})


@pytest.fixture
def rpc_fixture(dispatch):
    request = dict(schema=1, role='NL', action='stage', operation_id=dispatch['operation'],
                   expected_source_sha256=issuance.native.SOURCE_SHA, payload={'private_test_value': 'never-persist-this'})
    raw = issuance.core.canonical(dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=request))
    response = dict(schema=1, role='NL', action='stage', operation_id=dispatch['operation'],
                    source_sha256=issuance.native.SOURCE_SHA, result='PASS', payload={'private_test_value': 'never-persist-this'})
    context = {name: dispatch[name] for name in ('role', 'sandbox_operation', 'generation', 'connection')}
    return raw, response, context


def test_rpc_evidence_contains_no_request_response_or_stderr(tmp_path, rpc_fixture):
    raw, response, context = rpc_fixture
    output = issuance.core.canonical(response)
    answer, receipt = issuance.receive_rpc(raw, lambda unused: SimpleNamespace(stdout=output, returncode=0,
        stderr=b'never-persist-this'), context, issuance.DispatchJournal(tmp_path))
    assert answer == output and receipt['outcome'] == 'PASS'
    for path in tmp_path.glob('*.json'):
        text = path.read_text()
        assert 'never-persist-this' not in text and 'payload' not in text and 'stderr' not in text


@pytest.mark.parametrize('change', ['old', 'missing', 'wrong-source'])
def test_bad_pre_dispatch_binding_blocks_invoke(tmp_path, rpc_fixture, change):
    raw, response, context = rpc_fixture
    if change == 'old':
        context['generation'] = 'old'
    elif change == 'missing':
        del context['connection']
    else:
        request = json.loads(raw)
        request['request']['expected_source_sha256'] = '0' * 64
        raw = issuance.core.canonical(request)
    calls = []
    with pytest.raises(Exception):
        issuance.receive_rpc(raw, lambda value: calls.append(value), context, issuance.DispatchJournal(tmp_path))
    assert not calls and not list(tmp_path.iterdir())


@pytest.mark.parametrize('failure', ['lost', 'malformed', 'foreign', 'refused'])
def test_rpc_unknown_or_refusal_never_replays(tmp_path, rpc_fixture, failure):
    raw, response, context = rpc_fixture
    calls = []
    def invoke(value):
        calls.append(value)
        if failure == 'lost':
            raise OSError('never-persist-this')
        if failure == 'foreign':
            response['operation_id'] = 'scheduled-1-' + 'e' * 16
        if failure == 'refused':
            response['result'] = 'REJECTED'
        return SimpleNamespace(stdout=b'not-json' if failure == 'malformed' else issuance.core.canonical(response),
                               returncode=0, stderr=b'never-persist-this')
    journal = issuance.DispatchJournal(tmp_path)
    with pytest.raises(Exception, match='ISSUANCE_') as error:
        issuance.receive_rpc(raw, invoke, context, journal)
    assert 'never-persist-this' not in str(error.value)
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        issuance.receive_rpc(raw, invoke, context, journal)
    assert len(calls) == 1
