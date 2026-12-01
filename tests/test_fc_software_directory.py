import hashlib
import os
from pathlib import Path
import time

import pytest

from scripts.fc_software_directory import copy_regular, encoded, file_hash, inventory, relocate_links, verify


@pytest.mark.parametrize('legacy', [False, True])
def test_installer_backend_contract_cannot_be_substituted(tmp_path, legacy):
    from scripts.fc_software_directory import APPLICATION, SUPPORT, INSTALLATION_SCHEMA, LEGACY_SCHEMA, INSTALLER, LEGACY_INSTALLER
    manifest = dict(schema=LEGACY_SCHEMA if legacy else INSTALLATION_SCHEMA, application=APPLICATION,
        initial='a'*40, support=SUPPORT, members={}, installable=True, limitations=[],
        installer=INSTALLER if legacy else LEGACY_INSTALLER)
    (tmp_path/'manifest.json').write_bytes(encoded(manifest))
    with pytest.raises(ValueError, match='PAYLOAD_INSTALLER_CONTRACT'):
        verify(tmp_path)


def test_package_backends_are_mutually_exclusive(tmp_path):
    from scripts.fc_software_directory import assemble
    with pytest.raises(ValueError, match='PAYLOAD_BACKEND_SELECTION'):
        assemble(tmp_path/'output', None, None, None, None, None, None, None, installed=True, legacy=True)
    assert not (tmp_path/'output').exists()


@pytest.fixture(autouse=True)
def private_creation_mode():
    previous=os.umask(0o022)
    try:
        yield
    finally:
        os.umask(previous)


def test_relocated_members_modes_and_relative_links(tmp_path):
    root=tmp_path/'first'
    root.mkdir()
    directory=root/'rootfs/usr/bin'
    directory.mkdir(parents=True)
    path=directory/'python3'
    path.write_bytes(b'fixture software')
    path.chmod(0o755)
    (directory/'python').symlink_to('python3')
    before=inventory(root)
    assert before['rootfs/usr/bin/python']==dict(type='link',target='python3')
    root.rename(tmp_path/'second')
    assert inventory(tmp_path/'second')==before


@pytest.mark.parametrize('kind',['absolute','escape','hardlink','fifo','writable'])
def test_unsafe_members_refused(tmp_path,kind):
    root=tmp_path/'payload'
    root.mkdir()
    directory=root/'rootfs'
    directory.mkdir()
    preserved=tmp_path/'external'
    preserved.write_bytes(b'preserve')
    path=directory/'unsafe'
    if kind=='absolute':
        path.symlink_to(preserved)
    elif kind=='escape':
        path.symlink_to('../../external')
    elif kind=='hardlink':
        os.link(preserved,path)
    elif kind=='fifo':
        os.mkfifo(path,0o600)
    else:
        path.write_bytes(b'test')
        path.chmod(0o666)
    with pytest.raises(ValueError,match='PAYLOAD_'):
        inventory(root)
    assert preserved.read_bytes()==b'preserve'


def test_copy_is_exclusive_complete_and_does_not_change_source(tmp_path):
    source=tmp_path/'original'
    source.write_bytes(b'existing software')
    source.chmod(0o750)
    before=file_hash(source,time.monotonic()+2)
    destination=tmp_path/'nested/copy'
    copy_regular(source,destination)
    assert file_hash(destination,time.monotonic()+2)==before
    with pytest.raises(FileExistsError):
        copy_regular(source,destination)
    assert file_hash(source,time.monotonic()+2)==before


def test_manifest_pin_precedes_dependency_or_application_execution(tmp_path):
    value=encoded({'arbitrary':'untrusted manifest'})
    (tmp_path/'manifest.json').write_bytes(value)
    with pytest.raises(ValueError,match='PAYLOAD_MANIFEST_HASH'):
        verify(tmp_path,'0'*64)
    with pytest.raises(ValueError,match='PAYLOAD_MANIFEST_SCHEMA'):
        verify(tmp_path,hashlib.sha256(value).hexdigest())


def test_virtual_root_links_include_empty_directories_and_added_targets(tmp_path):
    root=tmp_path/'payload/rootfs'
    (root/'usr/lib64').mkdir(parents=True)
    (root/'usr/bin').mkdir()
    (root/'usr/bin/python3').write_bytes(b'pinned interpreter')
    relocate_links(root,{'/lib64':'usr/lib64','/opt/python':'/usr/bin/python3'})
    assert (root/'lib64').resolve()==root/'usr/lib64'
    assert (root/'opt/python').read_bytes()==b'pinned interpreter'
    assert not os.readlink(root/'opt/python').startswith('/')
    inventory(root.parent)


def test_missing_virtual_dependency_is_not_satisfied_by_host(tmp_path):
    root=tmp_path/'rootfs'
    root.mkdir()
    with pytest.raises(FileNotFoundError):
        relocate_links(root,{'/python':'/usr/bin/python3'})


def test_source_worktree_mode_not_transferred_as_writable_payload(tmp_path):
    source=tmp_path/'source.py'
    source.write_bytes(b'print("reader")\n')
    source.chmod(0o664)
    expected=file_hash(source,time.monotonic()+2)
    root=tmp_path/'payload'
    copy_regular(source,root/'reader.py',delivery_mode=0o644)
    assert inventory(root)['reader.py']==dict(expected,mode=0o644)
    assert file_hash(source,time.monotonic()+2)==expected


def test_service_archive_delivery_is_readable_without_changing_private_original(tmp_path):
    source=tmp_path/'private.pyz'
    source.write_bytes(b'pinned archive bytes')
    source.chmod(0o600)
    destination=tmp_path/'payload/components/support.pyz'
    copy_regular(source,destination,delivery_mode=0o644)
    assert destination.read_bytes()==source.read_bytes()
    assert destination.stat().st_mode & 0o777==0o644
    assert source.stat().st_mode & 0o777==0o600
