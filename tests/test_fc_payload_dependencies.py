import base64
import hashlib
import struct

import pytest

from scripts.fc_payload_dependencies import elf, records, resolve
from scripts.package_system_python import verify_record_member
from scripts import package_system_python
from scripts import fc_payload_dependencies


def test_virtual_absolute_symlink_never_resolves_host(tmp_path):
    (tmp_path / 'usr/bin').mkdir(parents=True)
    (tmp_path / 'usr/bin/python3').write_bytes(b'accepted guest')
    (tmp_path / 'bin').symlink_to('/usr/bin')
    target, links = resolve(tmp_path, '/bin/python3')
    assert target.read_bytes() == b'accepted guest'
    assert links == [dict(path='/bin', target='/usr/bin')]


def test_virtual_link_escape_loop_and_missing(tmp_path):
    (tmp_path / 'escape').symlink_to('../../etc/passwd')
    with pytest.raises(ValueError, match='DEPENDENCY_ESCAPE'):
        resolve(tmp_path, '/escape')
    (tmp_path / 'loop').symlink_to('/loop')
    with pytest.raises(ValueError, match='DEPENDENCY_LINK_LOOP'):
        resolve(tmp_path, '/loop')
    with pytest.raises(FileNotFoundError):
        resolve(tmp_path, '/usr/bin/python3')


def test_regular_reader_refuses_symlink_fifo_and_oversize(tmp_path):
    import os

    file = tmp_path/'file'
    file.write_bytes(b'data')
    assert fc_payload_dependencies.read_regular(file) == b'data'
    with pytest.raises(ValueError, match='DEPENDENCY_READ_BOUND'):
        fc_payload_dependencies.read_regular(file, 3)
    link = tmp_path/'link'
    link.symlink_to(file)
    with pytest.raises(OSError):
        fc_payload_dependencies.read_regular(link)
    fifo = tmp_path/'fifo'
    os.mkfifo(fifo)
    with pytest.raises(ValueError, match='DEPENDENCY_READ_BOUND'):
        fc_payload_dependencies.read_regular(fifo)


def test_record_verification_shared_with_system_python():
    raw = b'locked bytes'
    digest = hashlib.sha256(raw)
    encoded = base64.urlsafe_b64encode(digest.digest()).decode().rstrip('=')
    assert verify_record_member(raw, 'sha256', encoded, len(raw), 'fixture') == digest.hexdigest()
    for mode, expected, size in [('md5', encoded, len(raw)), ('sha256', encoded, 0), ('sha256', 'wrong', len(raw))]:
        with pytest.raises(ValueError, match='Runtime RECORD mismatch'):
            verify_record_member(raw, mode, expected, size, 'fixture')


def test_existing_locked_collector_preserves_output_and_refuses_changes(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from pathlib import PurePosixPath

    for directory in ('provisioning', 'messenger'):
        (tmp_path/directory).mkdir()
        (tmp_path/directory/'requirements.lock').write_text('example==1.0\n')
    raw = b'locked bytes'
    (tmp_path/'example.py').write_bytes(raw)
    digest = hashlib.sha256(raw).digest()
    class Member(PurePosixPath):
        hash = SimpleNamespace(mode='sha256', value=base64.urlsafe_b64encode(digest).decode().rstrip('='))
        size = len(raw)

    distribution = SimpleNamespace(version='1.0', files=[Member('example.py')], locate_file=lambda path: tmp_path/path)
    monkeypatch.setattr(package_system_python, 'ROOT', tmp_path)
    monkeypatch.setattr(package_system_python.importlib.metadata, 'distribution', lambda name: distribution)
    result = package_system_python.collect()
    assert result['vendor/example.py'] == raw
    assert set(result) == {'vendor/example.py', 'python-runtime.json'}
    (tmp_path/'example.py').write_bytes(b'not locked bytes')
    with pytest.raises(ValueError, match='Runtime RECORD mismatch'):
        package_system_python.collect()
    distribution.version = '2.0'
    with pytest.raises(ValueError, match='Runtime lock mismatch'):
        package_system_python.collect()


def test_record_snapshot_versions_and_shebang_member(tmp_path):
    site = '/opt/basic-python/lib/python3.14/site-packages'
    root = tmp_path / site.lstrip('/')
    metadata = root / 'example-1.0.dist-info'
    metadata.mkdir(parents=True)
    (metadata / 'METADATA').write_text('Name: example\nVersion: 1.0\n')
    (root / 'module.py').write_bytes(b'payload')
    digest = base64.urlsafe_b64encode(hashlib.sha256(b'payload').digest()).decode().rstrip('=')
    record = metadata / 'RECORD'
    record.write_text('module.py,sha256=' + digest + ',7\nexample-1.0.dist-info/RECORD,,\n')
    result = records(tmp_path, site)
    assert result[0]['name'] == 'example' and result[0]['version'] == '1.0'
    original = record.read_text()
    record.write_text(original + 'module.py,sha256=' + digest + ',7\n')
    with pytest.raises(ValueError, match='RECORD_DUPLICATE_MEMBER'):
        records(tmp_path, site)
    record.write_text(original)
    (root / 'module.py').write_bytes(b'changed')
    with pytest.raises(ValueError, match='Runtime RECORD mismatch'):
        records(tmp_path, site)


def test_record_unhashed_source_is_not_bytecode(tmp_path):
    site = '/opt/basic-python/lib/python3.14/site-packages'
    root = tmp_path / site.lstrip('/')
    metadata = root / 'example.dist-info'
    metadata.mkdir(parents=True)
    (metadata / 'METADATA').write_text('Name: example\nVersion: 1.0\n')
    (root / 'module.py').write_bytes(b'payload')
    (metadata / 'RECORD').write_text('module.py,,\n')
    with pytest.raises(ValueError, match='RECORD_UNHASHED_CODE'):
        records(tmp_path, site)


def test_metadata_directory_link_does_not_read_origin(tmp_path):
    site = '/opt/basic-python/lib/python3.14/site-packages'
    directory = tmp_path / site.lstrip('/')
    directory.mkdir(parents=True)
    external = tmp_path/'outside'
    external.mkdir()
    (external/'METADATA').write_bytes(b'must not be read')
    (directory/'example.dist-info').symlink_to(external, target_is_directory=True)
    with pytest.raises(ValueError, match='RECORD_METADATA_DIRECTORY'):
        records(tmp_path, site)


def test_site_absolute_link_resolves_in_virtual_root(tmp_path):
    (tmp_path/'opt').symlink_to('/unavailable-outside-root')
    with pytest.raises(FileNotFoundError):
        records(tmp_path, '/opt/basic-python/lib/python3.14/site-packages')


def test_snapshot_lock_is_not_a_host_environment_substitution(tmp_path, monkeypatch):
    distributions = [dict(name=name, version=version) for name, version in
                     fc_payload_dependencies.ACCEPTED_DISTRIBUTIONS.items()]
    next(row for row in distributions if row['name'] == 'pycparser')['version'] = '3.0'
    monkeypatch.setattr(fc_payload_dependencies, 'records', lambda root, site: distributions)
    with pytest.raises(ValueError, match='ACCEPTED_DISTRIBUTIONS_CHANGED'):
        fc_payload_dependencies.inspect(tmp_path)


def test_missing_required_distribution_is_not_a_closed_runtime(tmp_path, monkeypatch):
    distributions = [dict(name=name, version=version) for name, version in
                     fc_payload_dependencies.ACCEPTED_DISTRIBUTIONS.items() if name != 'cryptography']
    monkeypatch.setattr(fc_payload_dependencies, 'records', lambda root, site: distributions)
    with pytest.raises(ValueError, match='ACCEPTED_DISTRIBUTIONS_CHANGED'):
        fc_payload_dependencies.inspect(tmp_path)


def test_elf_static_and_invalid_architecture():
    header = bytearray(64)
    header[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<H', header, 18, 62)
    struct.pack_into('<HH', header, 54, 56, 0)
    assert elf(bytes(header)) == dict(interpreter=None, needed=[], search=[], architecture='amd64')
    struct.pack_into('<H', header, 18, 183)
    with pytest.raises(ValueError, match='ELF_ARCHITECTURE'):
        elf(bytes(header))
    assert elf(b'not executable') is None


def test_elf_interpreter_and_needed_offsets():
    raw = bytearray(512)
    raw[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<H', raw, 18, 62)
    struct.pack_into('<Q', raw, 32, 64)
    struct.pack_into('<HH', raw, 54, 56, 3)
    struct.pack_into('<IIQQQQQQ', raw, 64, 1, 0, 0, 0x400000, 0, 512, 512, 4096)
    struct.pack_into('<IIQQQQQQ', raw, 120, 2, 0, 256, 0, 0, 64, 64, 8)
    interpreter = b'/lib64/ld-linux-x86-64.so.2\0'
    struct.pack_into('<IIQQQQQQ', raw, 176, 3, 0, 400, 0, 0, len(interpreter), len(interpreter), 1)
    for offset, row in enumerate([(5, 0x400000 + 350), (10, 11), (1, 1), (0, 0)]):
        struct.pack_into('<qQ', raw, 256+offset*16, *row)
    raw[350:361] = b'\0libc.so.6\0'
    raw[400:400+len(interpreter)] = interpreter
    assert elf(bytes(raw))['needed'] == ['libc.so.6']
    assert elf(bytes(raw))['interpreter'] == interpreter[:-1].decode()
    struct.pack_into('<Q', raw, 280, 1024)
    with pytest.raises(ValueError, match='ELF_STRTAB'):
        elf(bytes(raw))
