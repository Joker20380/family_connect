import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest

from scripts import ci_root_pytest as root

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='actual isolated root fixture installation')


def test_root_temporary_base_requires_executable_mount(monkeypatch):
    assert root.temporary_base() == '/var/lib'
    monkeypatch.setattr(root.os, 'statvfs', lambda path: SimpleNamespace(f_flag=os.ST_NOEXEC))
    with pytest.raises(ValueError, match='TEMPORARY_BASE_NOEXEC'):
        root.temporary_base()


@pytest.mark.parametrize('bad', ['symlink', 'writable', 'foreign'])
def test_root_temporary_base_rejects_untrusted_paths(tmp_path, monkeypatch, bad):
    path = tmp_path/'base'
    if bad == 'symlink':
        path.symlink_to('/var/lib', target_is_directory=True)
    else:
        path.mkdir(mode=0o755)
        if bad == 'writable': path.chmod(0o777)
        else: os.chown(path, 65534, 65534)
    monkeypatch.setattr(root, 'TEMPORARY_BASE', path)
    with pytest.raises(ValueError, match='TEMPORARY_BASE_NOT_TRUSTED'):
        root.temporary_base()


def test_source_installation_preserves_bits_and_does_not_change_runner_checkout(tmp_path):
    source = tmp_path/'checkout'
    source.mkdir(mode=0o755)
    (source/'handler.py').write_bytes(b'print("real source")\n')
    (source/'handler.py').chmod(0o664)
    os.chown(source/'handler.py', 65534, 65534)
    (source/'not-tracked-private-state').write_bytes(b'never copied')
    destination = tmp_path/'installed'
    root.copy_sources(source, destination, ['handler.py'])
    assert (destination/'handler.py').read_bytes() == (source/'handler.py').read_bytes()
    assert root.trusted_file(destination/'handler.py')
    assert (source/'handler.py').stat().st_uid == 65534
    assert (source/'handler.py').stat().st_mode & 0o777 == 0o664
    assert not (destination/'not-tracked-private-state').exists()


@pytest.mark.parametrize('bad', ['symlink', 'parent', 'absolute', 'directory'])
def test_source_installation_refuses_escaping_or_non_regular_inputs(tmp_path, bad):
    source = tmp_path/'checkout'
    source.mkdir()
    value = 'input.py'
    if bad == 'symlink': (source/value).symlink_to('/etc/passwd')
    elif bad == 'parent': value = '../outside'
    elif bad == 'absolute': value = '/etc/passwd'
    else: (source/value).mkdir()
    with pytest.raises(ValueError, match='ROOT_FIXTURE_SOURCE'):
        root.copy_sources(source, tmp_path/'installed', [value])


def test_installed_interpreter_is_same_actual_binary_not_a_mock_or_changed_origin(tmp_path, monkeypatch):
    source = tmp_path/'runner-python'
    shutil.copyfile(Path(sys.executable).resolve(), source)
    source.chmod(0o775)
    os.chown(source, 65534, 65534)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    monkeypatch.setattr(sys, 'executable', str(source))
    target = root.install_interpreter(tmp_path/'installed-python')
    assert root.trusted_file(target)
    assert hashlib.sha256(target.read_bytes()).hexdigest() == before
    assert source.stat().st_uid == 65534 and source.stat().st_mode & 0o777 == 0o775
    result = subprocess.run([str(target), '-I', '-c',
        'import sys,pytest,cryptography;print(sys.executable);print(sys.version.split()[0])'],
        capture_output=True, text=True, timeout=15, check=True)
    assert result.stdout.splitlines() == [str(target), sys.version.split()[0]]


@pytest.mark.parametrize('failure', [False, True])
def test_native_root_runner_keeps_complete_selection_without_a_timeout_thread(tmp_path, monkeypatch, failure):
    commands = []
    environment = os.environ.get('TMPDIR')
    temporary = tempfile.tempdir
    monkeypatch.setattr(sys, 'argv', ['ci_root_pytest.py', '--collection', str(tmp_path/'collection.json')])
    def run(arguments):
        commands.append(arguments)
        assert Path(os.environ['TMPDIR']).stat().st_mode & 0o777 == 0o711
        if failure:
            raise RuntimeError('fixture-runner-failure')
        return 0
    monkeypatch.setattr(pytest, 'main', run)
    with pytest.raises(RuntimeError if failure else SystemExit) as stopped:
        root.main()
    assert str(stopped.value) == ('fixture-runner-failure' if failure else '0') and len(commands) == 1
    assert 'faulthandler_timeout=0' in commands[0]
    assert set(root.ROOT_FILES) <= set(commands[0])
    assert os.environ.get('TMPDIR') == environment
    assert tempfile.tempdir == temporary
    with tempfile.TemporaryDirectory() as restored:
        assert Path(restored).is_dir()
