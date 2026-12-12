import copy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import owner_week_combined_sandbox as combined
from scripts import owner_week_load_sandbox as load
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core


def receipts():
    return [dict(consumer=consumer, generation=generation, node=node, operation='fresh', status='PASS',
        proof=dict(client=combined.CLIENTS[consumer], node=node, generation=generation,
            operation='fresh', attempt=1, **{name: 'PASS' for name in
            ('wrapper', 'socket', 'route_chain', 'receiver', 'response', 'causal_readback')}))
        for consumer, generation, node in combined.CELLS]


@pytest.mark.parametrize('field,value', [('attempt', True), ('attempt', -1),
    ('attempt', 'not-an-attempt'), ('proof', None), ('generation', [])])
def test_malformed_receipt_controlled_refusal(field, value):
    records = receipts()
    if field == 'attempt':
        records[0]['proof'][field] = value
    else:
        records[0][field] = value
    assert combined.evaluate_matrix(records, 'fresh')['status'] == 'NOT_ACCEPTED'


@pytest.mark.parametrize('index', range(16))
@pytest.mark.parametrize('defect', ['FAIL', 'UNKNOWN', 'NOT_RUN', 'PARTIAL', 'missing', 'duplicate',
    'foreign-operation', 'generation', 'client', 'proof-operation', 'attempt',
    'wrapper', 'socket', 'route_chain', 'receiver', 'response', 'causal_readback'])
def test_every_required_cell_fails_closed(index, defect):
    records = receipts()
    assert combined.evaluate_matrix(records, 'fresh')['status'] == 'PASS'
    record = records[index]
    if defect == 'missing':
        records.pop(index)
    elif defect == 'duplicate':
        records.append(copy.deepcopy(record))
    elif defect == 'foreign-operation':
        record['operation'] = 'historical'
    elif defect == 'generation':
        record['generation'] = 'new' if record['generation'] == 'old' else 'old'
    elif defect in ('FAIL', 'UNKNOWN', 'NOT_RUN', 'PARTIAL'):
        record['status'] = defect
    else:
        record['proof']['operation' if defect == 'proof-operation' else defect] = None
    result = combined.evaluate_matrix(records, 'fresh')
    assert result['status'] == 'NOT_ACCEPTED'
    assert result['first_failure']
    assert len(result['cells']) == 16


def test_no_results_never_becomes_pass():
    result = combined.evaluate_matrix([], 'fresh')
    assert result['status'] == 'NOT_ACCEPTED'
    assert {cell['status'] for cell in result['cells']} == {'NOT_RUN'}
    assert combined.evaluate_matrix(receipts(), None)['status'] == 'NOT_ACCEPTED'
    assert combined.evaluate_matrix(receipts() + [None], 'fresh')['status'] == 'NOT_ACCEPTED'


def test_offline_combined_cannot_accidentally_enter_single_mode_runtime(tmp_path):
    (tmp_path / 'combined.json').write_text('{}')
    with pytest.raises(ValueError, match='COMBINED_RUNTIME_NOT_QUALIFIED'):
        sandbox.prepare_images(tmp_path)
    assert not (tmp_path / 'rootfs').exists()


def test_attempt_identity_and_exclusive_intent(tmp_path):
    paths = [combined.attempt_path(tmp_path, generation, consumer, node, 1, 'intent')
             for consumer, generation, node in combined.CELLS]
    assert len(set(paths)) == 16
    for path in paths:
        sandbox.save(path, dict(status='UNKNOWN', dispatched=False, acknowledged=False))
        with pytest.raises(FileExistsError):
            sandbox.save(path, dict(status='PASS'))
        assert json.loads(path.read_bytes())['status'] == 'UNKNOWN'
    with pytest.raises(core.Rejected):
        combined.attempt_path(tmp_path, 'new', 'http', 'nl1', '../foreign', 'intent')


@pytest.mark.parametrize('order', [('root', 'http'), ('http', 'root')])
def test_actual_pinned_package_collision_and_subprocess_origins(order):
    root = os.environ.get('FC_ROOT_API_ARCHIVE')
    http = os.environ.get('FC_HTTP_PAID_ARCHIVE')
    if not root or not http:
        pytest.skip('Pinned ROOT and HTTP archives required')
    from scripts.owner_week_root_sandbox import API_SHA
    from scripts.owner_week_http_sandbox import PAID_SHA
    paths = dict(root=root, http=http)
    modules = dict(root='control.friends.profile_store', http='control.friends.transport_gateway')
    assert core.digest(Path(root).read_bytes()) == API_SHA
    assert core.digest(Path(http).read_bytes()) == PAID_SHA
    statements = ['import importlib,sys']
    for consumer in order:
        statements += ['sys.path.insert(0,' + repr(paths[consumer]) + ')',
                       'importlib.import_module(' + repr(modules[consumer]) + ')']
    conflict = subprocess.run([sys.executable, '-I', '-c', ';'.join(statements)], capture_output=True)
    assert conflict.returncode != 0 and b'ModuleNotFoundError' in conflict.stderr
    for consumer in order:
        code = ('import sys,importlib; sys.path.insert(0,' + repr(paths[consumer]) + '); '
                'print(importlib.import_module(' + repr(modules[consumer]) + ').__file__)')
        result = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, check=True, text=True)
        assert result.stdout.strip() == paths[consumer] + '/' + modules[consumer].replace('.', '/') + '.py'


@pytest.mark.parametrize('consumer', ['root', 'http'])
def test_combined_readback_uses_isolated_interpreter_without_parent_imports(monkeypatch, consumer):
    from types import SimpleNamespace
    from scripts import owner_week_http_sandbox as http
    from scripts import owner_week_root_sandbox as root
    original = Path.exists
    monkeypatch.setattr(Path, 'exists', lambda path: True if str(path) == '/opt/fc-test/combined.json' else original(path))
    commands = []
    def run(arguments, **keywords):
        commands.append((arguments, keywords))
        return SimpleNamespace(stdout=b'{"isolated": true}')
    monkeypatch.setattr(sandbox, 'run', run)
    assert (root.readback() if consumer == 'root' else http.paid_readback()) == dict(isolated=True)
    assert len(commands) == 1
    arguments, keywords = commands[0]
    assert arguments[:2] == ['/usr/bin/python3.14', '-I']
    assert arguments[-1] == ('--readback-isolated' if consumer == 'root' else '--paid-readback-isolated')
    assert keywords == dict(env=dict(PATH='/usr/bin:/bin', LANG='C'))


def test_load_does_not_broaden_private_siblings(tmp_path):
    private = [tmp_path / 'opt/apps/family_connect/friends-access',
               tmp_path / 'opt/apps/family_connect/friends-restricted/native-root',
               tmp_path / 'var/lib/fc-profile-control/private']
    for directory in private:
        directory.mkdir(mode=0o700, parents=True)
        (directory / 'key').write_bytes(b'private fixture')
        (directory / 'key').chmod(0o600)
    public = tmp_path / load.BASE.lstrip('/')
    public.mkdir(parents=True)
    load.public_directories(tmp_path, [public])
    for directory in private:
        assert directory.stat().st_mode & 0o777 == 0o700
        assert (directory / 'key').stat().st_mode & 0o777 == 0o600


def test_http_and_root_success_never_mask_load_failure():
    outcome = dict(status='TRANSPORT_QUALIFIED_NATIVE_ROOT_PASS', process_cleanup=True,
        diagnostic_roles=list(sandbox.ROLES),
        packet_evidence=dict(status='PASS', captures=sorted(sandbox.CAPTURES), frames_per_capture=6),
        flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES},
        selected_native_consumer='http', selected_native_consumers=['renewal', 'directory'],
        native_consumers=dict(http='PASS', renewal='PASS', directory='PASS', load='FAIL'), load={})
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=True)
    assert sandbox.host_exit_code(0, outcome, cleanup) == 1
    assert sandbox.acceptance(outcome)['native_functional_acceptance'] == 'NOT_ACCEPTED'
    outcome['native_consumers']['load'] = 'PASS'
    assert sandbox.host_exit_code(0, outcome, cleanup) == 0
    cleanup['authority_removed'] = False
    assert sandbox.host_exit_code(0, outcome, cleanup) == 1


def test_combined_matrix_alone_does_not_authorize_switch_or_cleanup():
    outcome = dict(selected_native_consumer='combined', operation='fresh', matrix=receipts())
    assert sandbox.acceptance(outcome)['native_functional_acceptance'] == 'NOT_ACCEPTED'
    assert sandbox.preserve_unknown_images(outcome)
    result = sandbox.final_classification(0, outcome,
        dict(unknown_images_retained=True, container_absent=True, sockets_removed=True, authority_removed=False))
    assert result['retained_unknown_evidence'] == 'RETAINED'
    assert result['test_authority_removal'] == result['overall_acceptance'] == 'NOT_ACCEPTED'
    assert result['launcher_exit_code'] == 1
