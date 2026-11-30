import io
import os
from pathlib import Path
import tarfile

import pytest

from scripts.fc_existing_installer import copy_member, source_tree, stage_source
from control.application_installed_runtime import render


def test_runtime_blueprint_rejects_wrong_socket_before_sources():
    from control.application_installed_runtime import blueprint
    with pytest.raises(ValueError,match='INSTALLED_RUNTIME_SOCKET'):
        blueprint({'socket':'/run/docker.sock'}, {})


def capsule(path, name, *, mode=0o644, kind=tarfile.REGTYPE, revision='a'*40):
    with tarfile.open(path,'w',format=tarfile.PAX_FORMAT,pax_headers={'comment':revision}) as archive:
        member = tarfile.TarInfo(name)
        member.type,member.mode,member.size = kind,mode,4
        if kind == tarfile.SYMTYPE:
            member.linkname = '/etc/passwd'
            member.size = 0
        archive.addfile(member,io.BytesIO(b'test') if member.size else None)


@pytest.mark.parametrize('fault',['path','link','mode','source'])
def test_source_capsule_refuses_before_extraction(tmp_path,fault):
    archive = tmp_path/'source.tar'
    capsule(archive,'../outside' if fault == 'path' else 'scripts/entry.py',
        mode=0o666 if fault == 'mode' else 0o644,kind=tarfile.SYMTYPE if fault == 'link' else tarfile.REGTYPE,
        revision='b'*40 if fault == 'source' else 'a'*40)
    output = tmp_path/'output'
    output.mkdir()
    with pytest.raises(ValueError,match='INSTALLER_CAPSULE_|INSTALLER_SOURCE_'):
        source_tree(archive,output,'a'*40)
    assert list(output.iterdir()) == [] and not (tmp_path/'outside').exists()


def test_source_staging_has_stable_complete_bytes_and_refuses_drift(tmp_path):
    archive = tmp_path/'source.tar'
    capsule(archive,'scripts/entry.py',mode=0o664)
    prepared = tmp_path/'prepared'
    prepared.mkdir()
    source_tree(archive,prepared,'a'*40)
    target = tmp_path/'target'
    stage_source(prepared,target)
    entry = target/'scripts/entry.py'
    assert entry.stat().st_mode & 0o777 == 0o644
    identity = (entry.stat().st_ino,entry.read_bytes())
    stage_source(prepared,target)
    assert (entry.stat().st_ino,entry.read_bytes()) == identity
    entry.write_bytes(b'drift')
    with pytest.raises(ValueError,match='INSTALLER_STAGED_MEMBER_CHANGED'):
        stage_source(prepared,target)
    assert entry.read_bytes() == b'drift'


def test_interrupted_file_copy_publishes_nothing_and_can_retry(tmp_path,monkeypatch):
    import scripts.fc_existing_installer as installer
    member = tmp_path/'input'
    member.write_bytes(b'necessary source')
    target = tmp_path/'output'
    real = installer.os.link
    def lost(*args):
        raise RuntimeError('before publication')
    monkeypatch.setattr(installer.os,'link',lost)
    with pytest.raises(RuntimeError,match='before publication'):
        copy_member(member,target)
    assert not target.exists() and not list(tmp_path.glob('.fc-install-*'))
    monkeypatch.setattr(installer.os,'link',real)
    copy_member(member,target)
    assert target.read_bytes() == member.read_bytes()
    assert target.stat().st_nlink == 1


def test_runtime_units_keep_cold_guards_and_no_legacy_start():
    value = render('/opt/fc-installed-source','/opt/basic-python/bin/python','/var/lib/fc/runtime')
    assert len(value) == 7
    assert all('ConditionPathExists=/run/fc-no-legacy-runtime-authority' in value[name+'.d/10-fc-installed-interlock.conf']
               for name in ('docker.service','docker.socket','containerd.service'))
    assert 'control.docker_boot' in value['fc-installed-runtime-prepare.service']
    assert 'Delegate=yes' in value['fc-installed-runtime.service']
    assert 'Restart=no' in value['fc-installed-runtime.service']
    assert 'fc-installed-runtime-policy.service' in value['fc-installed-runtime.service']
