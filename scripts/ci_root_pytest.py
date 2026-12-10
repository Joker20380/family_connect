"""Install ownership fixtures privately; native subreapers require a single-threaded runner.

The enclosing CI lifecycle observer supplies out-of-process deadlines/diagnostics.
An in-process faulthandler timeout thread violates the native fork/reaping contract.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[1]
TEMPORARY_BASE = Path('/var/lib')
sys.path.insert(0, str(ROOT))
from scripts.ci_pytest_context import ROOT_CLASS, ROOT_FILES


def temporary_base():
    path = TEMPORARY_BASE
    if path != path.resolve() or any(not parent.is_dir() or parent.stat().st_uid != 0 or
            parent.stat().st_mode & 0o022 for parent in (path, *path.parents)):
        raise ValueError('ROOT_FIXTURE_TEMPORARY_BASE_NOT_TRUSTED')
    if os.statvfs(path).f_flag & os.ST_NOEXEC:
        raise ValueError('ROOT_FIXTURE_TEMPORARY_BASE_NOEXEC')
    return str(path)


def trusted_file(path):
    path = Path(path).resolve()
    info = path.stat()
    return (stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
            info.st_nlink == 1 and info.st_size <= 32*1024*1024 and all(
                parent.stat().st_uid == 0 and not parent.stat().st_mode & 0o022 for parent in path.parents))


def copy_sources(source, destination, names):
    total = 0
    destination.mkdir(mode=0o755)
    for name in names:
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or not relative.parts:
            raise ValueError('ROOT_FIXTURE_SOURCE_PATH')
        original = source/relative
        if original != original.resolve() or not original.is_file():
            raise ValueError('ROOT_FIXTURE_SOURCE_NOT_REGULAR')
        before = original.stat()
        total += before.st_size
        if before.st_size > 128*1024*1024 or total > 1024*1024*1024:
            raise ValueError('ROOT_FIXTURE_SOURCE_LIMIT')
        raw = original.read_bytes()
        after = original.stat()
        if any(getattr(after, field) != getattr(before, field) for field in
               ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_uid', 'st_mode', 'st_nlink')):
            raise ValueError('ROOT_FIXTURE_SOURCE_CHANGED')
        target = destination/relative
        target.parent.mkdir(parents=True, mode=0o755, exist_ok=True)
        with target.open('xb') as output:
            output.write(raw)
        target.chmod(0o755 if before.st_mode & 0o111 else 0o644)
        if hashlib.sha256(target.read_bytes()).digest() != hashlib.sha256(raw).digest():
            raise ValueError('ROOT_FIXTURE_SOURCE_COPY')


def install_interpreter(destination):
    original = Path(sys.executable).resolve()
    checksum = hashlib.sha256(original.read_bytes()).hexdigest()
    venv.EnvBuilder(system_site_packages=True, symlinks=False, with_pip=False).create(destination)
    target = destination/'bin/python'
    if not trusted_file(target) or hashlib.sha256(target.read_bytes()).hexdigest() != checksum:
        raise ValueError('ROOT_FIXTURE_INTERPRETER_COPY')
    library = destination/'lib'/('python'+'.'.join(map(str, sys.version_info[:2])))/'site-packages'
    packages = [str(Path(path).resolve()) for path in sys.path if path and
                Path(path).name in ('site-packages', 'dist-packages') and Path(path).is_dir()]
    (library/'fc-test-dependencies.pth').write_text(''.join(path+'\n' for path in packages))
    observed = subprocess.run([str(target), '-I', '-c',
        'import json,sys; print(json.dumps(dict(executable=sys.executable,version=list(sys.version_info[:3]))))'],
        capture_output=True, text=True, timeout=15, check=True)
    value = json.loads(observed.stdout)
    if Path(value['executable']).resolve() != target.resolve() or value['version'] != list(sys.version_info[:3]):
        raise ValueError('ROOT_FIXTURE_INTERPRETER_IDENTITY')
    return target


def staged(collection, temporary):
    raw = subprocess.run(['git', '-c', 'safe.directory='+str(ROOT), '-C', str(ROOT), 'ls-files', '-z'],
                         capture_output=True, timeout=15, check=True).stdout
    if not raw or len(raw) > 1024*1024:
        raise ValueError('ROOT_FIXTURE_TRACKED_SOURCE_LIMIT')
    names = raw.decode().rstrip('\0').split('\0')
    if len(names) != len(set(names)) or len(names) > 20000:
        raise ValueError('ROOT_FIXTURE_TRACKED_SOURCE_SET')
    source = temporary/'source'
    copy_sources(ROOT, source, names)
    python = install_interpreter(temporary/'python')
    print(json.dumps(dict(result='ROOT_FIXTURE_RUNTIME_INSTALLED', source_files=len(names),
        python_sha256=hashlib.sha256(python.read_bytes()).hexdigest(), version=list(sys.version_info[:3]))), flush=True)
    return subprocess.run([str(python), str(source/'scripts/ci_root_pytest.py'), '--staged',
                           '--collection', str(collection.resolve())], cwd=source).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collection', type=Path, required=True)
    parser.add_argument('--staged', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error('Ownership fixtures require isolated UID 0')
    os.umask(0o022)
    if not trusted_file(sys.executable) or not trusted_file(__file__):
        if args.staged:
            raise ValueError('ROOT_FIXTURE_INSTALLATION_NOT_TRUSTED')
        with tempfile.TemporaryDirectory(prefix='fc-root-runtime-', dir=temporary_base()) as temporary:
            Path(temporary).chmod(0o755)
            raise SystemExit(staged(args.collection, Path(temporary)))
    previous_environment, previous_temporary = os.environ.get('TMPDIR'), tempfile.tempdir
    with tempfile.TemporaryDirectory(prefix='fc-root-fixtures-', dir=temporary_base()) as temporary:
        Path(temporary).chmod(0o711)
        try:
            os.environ['TMPDIR'] = temporary
            tempfile.tempdir = temporary
            import pytest
            result = pytest.main(['-p', 'scripts.ci_pytest_context', '--fixture-context=root',
                '--fixture-collection=' + str(args.collection), '--basetemp=' + temporary + '/pytest',
                '-o', 'faulthandler_timeout=0', '-q', '--tb=short',
                *sorted(ROOT_FILES), ROOT_CLASS.removesuffix('::')])
        finally:
            tempfile.tempdir = previous_temporary
            if previous_environment is None:
                os.environ.pop('TMPDIR', None)
            else:
                os.environ['TMPDIR'] = previous_environment
    raise SystemExit(result)


if __name__ == '__main__':
    main()
