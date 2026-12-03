import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import shutil
import stat
import tempfile

import pytest

from control.capture_gate import initialize
from control.capture_receiver import close_admission
from scripts import mesh_receiver_entrypoint as entrypoint
from scripts.package_capture_receivers import build


pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='actual root-owned entrypoint required')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def installed(tmp_path, monkeypatch, capfd):
    import zipfile
    gate = initialize(tmp_path/'gate')
    native = tmp_path/'native.py'
    native.write_text('import sys\nprint("NATIVE", sys.argv[1:])\n')
    native.chmod(0o600)
    paid = tmp_path/'paid.pyz'
    with zipfile.ZipFile(paid, 'w') as archive:
        archive.writestr('fixture.py', 'VALUE = 1')
    paid.chmod(0o600)
    monkeypatch.setitem(entrypoint.RECEIVERS, 'NL1', (sha(native), sha(paid)))
    launcher = tmp_path/'receiver.pyz'
    build(launcher)
    launcher.chmod(0o600)
    binding = tmp_path/'binding.json'
    binding.write_text(json.dumps(dict(schema=1, kind='awg-register', capture_gate=str(gate.directory),
        entry_path=str(native), entry_sha256=sha(native), libraries=[dict(path=str(paid), sha256=sha(paid))])))
    binding.chmod(0o600)
    policy = tmp_path/'policy.json'
    policy.write_text(json.dumps(dict(schema=1, generation='old', capture_gate=str(gate.directory))))
    policy.chmod(0o600)
    target = tmp_path/'awg-gateway.py'
    target.write_bytes(native.read_bytes());target.chmod(0o600)
    original = Path(sys.executable).resolve()
    info = original.stat()
    with capfd.disabled():
        print('ENTRYPOINT_TEST_INTERPRETER', json.dumps(dict(path=str(original), uid=info.st_uid,
            gid=info.st_gid, euid=os.geteuid(), mode=oct(info.st_mode), nlink=info.st_nlink,
            size=info.st_size, regular=stat.S_ISREG(info.st_mode),
            fixture_noexec=bool(os.statvfs(tmp_path).f_flag & os.ST_NOEXEC))), flush=True)
    runtime = Path(tempfile.mkdtemp(prefix='receiver-runtime-',
        dir=os.environ.get('FC_TEST_SNAPSHOT_ROOT', str(tmp_path))))
    (runtime/'bin').mkdir(parents=True)
    python = runtime/'bin/python'
    shutil.copyfile(original, python)
    python.chmod(0o755)
    (runtime/'pyvenv.cfg').write_text(f'home = {Path(sys.base_prefix)/"bin"}\ninclude-system-site-packages = false\n')
    if sysconfig.get_config_var('Py_ENABLE_SHARED'):
        library = Path(sysconfig.get_config_var('LIBDIR')) / sysconfig.get_config_var('INSTSONAME')
        (runtime/'lib').mkdir()
        shutil.copyfile(library, runtime/'lib'/library.name)
        (runtime/'lib'/library.name).chmod(0o644)
    assert python.stat().st_uid == 0 and python.stat().st_nlink == 1
    runtime_probe = subprocess.run([str(python), '-I', '-B', '-c',
        'import sys; print(sys.executable)'], capture_output=True, timeout=5)
    assert runtime_probe.returncode == 0 and runtime_probe.stdout.decode().strip() == str(python), runtime_probe.stderr
    plan = dict(schema=1, operation='test-one', participant='NL1', entrypoint=str(target))
    for role, path in dict(native=native, paid=paid, launcher=launcher, binding=binding,
                           policy=policy, python=python).items():
        plan[role] = dict(path=str(path), sha256=sha(path))
    plan_path = tmp_path/'plan.json'
    plan_path.write_text(json.dumps(plan));plan_path.chmod(0o600)
    try:
        yield plan_path, plan, gate
    finally:
        shutil.rmtree(runtime)


def test_install_repeat_manual_close_and_paid_watch_dispatch(installed):
    plan_path, plan, gate = installed
    result = entrypoint.install(plan_path, sha(plan_path))
    assert result['activation_permitted'] is False and result['legacy_workloads'] == 'NOT_ATTESTED'
    target = Path(plan['entrypoint'])
    original = target.read_bytes()
    assert entrypoint.install(plan_path, sha(plan_path)) == result
    assert target.read_bytes() == original
    before = subprocess.run([sys.executable, str(target), 'register'], capture_output=True, timeout=5)
    assert before.returncode == 0 and b"['register']" in before.stdout
    close_admission(gate, Path(plan['policy']['path']), plan['policy']['sha256'], 'move', 'a'*64)
    after = subprocess.run([sys.executable, str(target), 'register'], input=b'{}', capture_output=True, timeout=5)
    assert after.returncode == 75 and not after.stdout
    watch = subprocess.run([sys.executable, str(target), 'paid-watch'], capture_output=True, timeout=5)
    assert watch.returncode == 0 and b"['paid-watch']" in watch.stdout


@pytest.mark.parametrize('role', ['native', 'paid', 'launcher', 'binding', 'policy'])
def test_actual_dispatch_refuses_changed_dependency(installed, role):
    plan_path, plan, gate = installed
    entrypoint.install(plan_path, sha(plan_path))
    Path(plan[role]['path']).write_bytes(b'changed')
    reply = subprocess.run([sys.executable, plan['entrypoint'], 'register'], capture_output=True, timeout=5)
    assert reply.returncode == 1 and not reply.stdout
    assert reply.stderr == b'MESH_RECEIVER_ENTRYPOINT_REFUSED\n'


@pytest.mark.parametrize('role', ['launcher', 'binding', 'policy'])
@pytest.mark.parametrize('mode', ['paid-watch', 'paid-preflight', 'run'])
def test_enforcement_does_not_depend_on_admission(installed, role, mode):
    plan_path, plan, gate = installed
    entrypoint.install(plan_path, sha(plan_path))
    close_admission(gate, Path(plan['policy']['path']), plan['policy']['sha256'], 'move', 'a'*64)
    Path(plan[role]['path']).write_bytes(b'changed')
    watch = subprocess.run([sys.executable, plan['entrypoint'], mode], capture_output=True, timeout=5)
    assert watch.returncode == 0 and watch.stdout == f"NATIVE ['{mode}']\n".encode()
    denied = subprocess.run([sys.executable, plan['entrypoint'], mode], capture_output=True, timeout=5,
                            env=dict(os.environ, SSH_CONNECTION='127.0.0.1 1 127.0.0.1 2'))
    assert denied.returncode == 1 and not denied.stdout
    register = subprocess.run([sys.executable, plan['entrypoint'], 'register'], capture_output=True, timeout=5)
    assert register.returncode == 1 and not register.stdout


@pytest.mark.parametrize('role', ['native', 'paid', 'python'])
def test_enforcement_requires_own_dependencies(installed, role):
    plan_path, plan, gate = installed
    entrypoint.install(plan_path, sha(plan_path))
    Path(plan[role]['path']).write_bytes(b'changed')
    result = subprocess.run([sys.executable, plan['entrypoint'], 'paid-watch'], capture_output=True, timeout=5)
    assert result.returncode == 1 and result.stderr == b'MESH_RECEIVER_ENTRYPOINT_REFUSED\n'


def test_substituted_native_or_binding_is_not_installed(installed):
    plan_path, plan, gate = installed
    Path(plan['entrypoint']).write_text('different original')
    with pytest.raises(ValueError, match='ENTRYPOINT_PRESTATE'):
        entrypoint.install(plan_path, sha(plan_path))
