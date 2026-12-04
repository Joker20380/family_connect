from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

from control import capture_mailbox as mailbox
from control.capture_gate import initialize
from control.capture_receiver import BOOTSTRAP, close_admission, pinned
from scripts import mesh_mailbox_entrypoint as entrypoint
from scripts.package_mesh_mailbox import build
from scripts import mesh_ssh_retirement as retirement
from test_mesh_receiver_entrypoint import installed

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned isolated mailbox bindings')
ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value))
    path.chmod(0o600)
    return dict(path=str(path), sha256=sha(path))


@pytest.fixture
def bound(installed, tmp_path, monkeypatch):
    monkeypatch.setattr(mailbox, 'ROOT', tmp_path)
    monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'chat-sync')
    native = tmp_path / 'mailbox-native.py'
    native.write_bytes((ROOT / 'pilot/messenger/accept_membership.py').read_bytes())
    native.chmod(0o600)
    imports = []
    for name, checksum in mailbox.IMPORTS:
        path = tmp_path / 'app' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
        path.chmod(0o600)
        assert sha(path) == checksum
        imports.append(dict(path=str(path), sha256=checksum))
    interpreter = installed[1]['python']
    monkeypatch.setattr(mailbox.sys, 'executable', interpreter['path'])
    gate = initialize(tmp_path / 'mailbox-gate')
    launcher = tmp_path / 'mailbox.pyz'
    build(launcher)
    launcher.chmod(0o600)
    binding = write(tmp_path / 'mailbox-binding.json', dict(schema='fc-mesh-mailbox-binding-v1',
        capture_gate=str(gate.directory), native=dict(path=str(native), sha256=sha(native)),
        imports=imports, python=interpreter))
    policy = write(tmp_path / 'mailbox-policy.json', dict(schema=1, generation='old',
                                                        capture_gate=str(gate.directory)))
    plan = dict(schema='fc-mesh-mailbox-entrypoint-v1', operation='mailbox-test', participant='NL1',
        entrypoint=str(tmp_path / 'accept_membership.py'), native=dict(path=str(native), sha256=sha(native)),
        launcher=dict(path=str(launcher), sha256=sha(launcher)), binding=binding, policy=policy,
        python=interpreter)
    Path(plan['entrypoint']).write_bytes(native.read_bytes())
    path = tmp_path / 'mailbox-plan.json'
    write(path, plan)
    return plan, path, gate


def test_install_exact_import_contract_and_repeat(bound):
    plan, path, gate = bound
    result = entrypoint.install(path, sha(path))
    assert result['legacy_workloads'] == 'NOT_ATTESTED' and not result['activation_permitted']
    assert entrypoint.install(path, sha(path)) == result
    with ExitStack() as stack:
        actual, invocation = mailbox.load(stack, Path(plan['binding']['path']), plan['binding']['sha256'])
        assert actual.directory == gate.directory
        assert invocation[2] == 'mesh-mailbox' and len(invocation[4]) == 2
    close_admission(gate, Path(plan['policy']['path']), plan['policy']['sha256'], 'mailbox-test', 'a'*64)
    marker = (gate.directory / 'receiver-closed.json').read_bytes()
    assert entrypoint.install(path, sha(path)) == result
    assert (gate.directory / 'receiver-closed.json').read_bytes() == marker


@pytest.mark.parametrize('fault', ['native', 'import', 'import-path', 'extra-import', 'python', 'command'])
def test_refuse_before_native_import_stdin_or_effect(bound, fault, monkeypatch):
    plan, _, gate = bound
    path = Path(plan['binding']['path'])
    value = json.loads(path.read_bytes())
    if fault == 'native':
        Path(plan['native']['path']).write_text('raise RuntimeError("replaced")')
    elif fault == 'import':
        Path(value['imports'][1]['path']).write_text('raise RuntimeError("replaced")')
    elif fault == 'import-path':
        value['imports'][1]['path'] = value['imports'][0]['path']
    elif fault == 'extra-import':
        value['imports'].append(value['imports'][0])
    elif fault == 'python':
        value['python']['path'] += '-other'
    else:
        monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'chat-sync extra')
    write(path, value)
    with ExitStack() as stack, pytest.raises(ValueError, match='CAPTURE_BINDING_REFUSED'):
        mailbox.load(stack, path, sha(path))
    assert not list((gate.directory / 'pending').iterdir())


def test_sealed_imports_win_over_native_syspath_insertion(bound, tmp_path):
    plan, _, _ = bound
    body = tmp_path / 'import-observer.py'
    body.write_text('import sys\nfrom pathlib import Path\n'
        f'sys.path.insert(0, {str(tmp_path / "app")!r})\n'
        'from messenger.membership import validate\n'
        'assert validate({"sequence": 1, "expires_at": 101, "public_keys": []}, now=100)["sequence"] == 1\n'
        'print("SEALED_MEMBERSHIP_USED")\n')
    body.chmod(0o600)
    with ExitStack() as stack:
        _, invocation = mailbox.load(stack, Path(plan['binding']['path']), plan['binding']['sha256'])
        descriptor, _ = pinned(stack, str(body), sha(body), 65536)
        for name, _ in mailbox.IMPORTS:
            (tmp_path / 'app' / name).write_text('raise RuntimeError("unsealed path imported")')
        args = (descriptor, str(body), 'mesh-mailbox', (), invocation[4], None)
        result = subprocess.run([plan['python']['path'], '-I', '-B', '-c', BOOTSTRAP, json.dumps(args)],
                                pass_fds=(descriptor, *invocation[4]), capture_output=True, timeout=5)
    assert result.returncode == 0 and result.stdout == b'SEALED_MEMBERSHIP_USED\n', result.stderr


def test_package_is_deterministic_and_contains_only_closed_sources(tmp_path):
    first, second = tmp_path / 'one.pyz', tmp_path / 'two.pyz'
    result = build(first)
    assert build(second) == result and first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert set(archive.namelist()) == {'control/', '__main__.py', 'control/capture_gate.py',
                                          'control/capture_receiver.py', 'control/capture_mailbox.py'}
    assert not result['activation_permitted']


def test_mailbox_close_readback_is_operation_bound_not_full_proof(bound):
    plan, path, gate = bound
    entrypoint.install(path, sha(path))
    close_admission(gate, Path(plan['policy']['path']), plan['policy']['sha256'], 'mailbox-test', 'a'*64)
    retirement_plan = dict(operation='mailbox-test', participant='NL1', manifest_sha256='a'*64,
                           entrypoint_plan=dict(path=str(path), sha256=sha(path)))
    result = entrypoint.admission_read(retirement_plan)
    assert result['generation'] == 'old' and result['closed_sha256'] == sha(gate.directory/'receiver-closed.json')
    retirement_plan['manifest_sha256'] = 'b'*64
    with pytest.raises(ValueError, match='MAILBOX_DURABLE_CLOSE_BINDING'):
        entrypoint.admission_read(retirement_plan)


def test_explicit_mailbox_ssh_profile_does_not_broaden_register_matching(bound, tmp_path):
    import base64
    plan, _, _ = bound
    payload = base64.b64encode(b'fixture-public-key').decode()
    line = f'restrict,command="{plan["python"]["path"]} -B {plan["entrypoint"]}" ssh-ed25519 {payload}'
    path = tmp_path / 'authorized_keys'
    path.write_text(line+'\n')
    path.chmod(0o600)
    binding = dict(path=str(path), sha256=sha(path), line_sha256=retirement.digest(line.encode()),
                   fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(b'fixture-public-key').digest()).decode().rstrip('='))
    assert retirement.key_read(binding, plan, mailbox=True)['sha256'] == sha(path)
    with pytest.raises(ValueError, match='FORCED_COMMAND_BYPASS'):
        retirement.key_read(binding, plan)
    altered = line.replace(' -B ', ' -I -B ')
    path.write_text(altered+'\n')
    binding.update(sha256=sha(path), line_sha256=retirement.digest(altered.encode()))
    with pytest.raises(ValueError, match='FORCED_COMMAND_BYPASS'):
        retirement.key_read(binding, plan, mailbox=True)
