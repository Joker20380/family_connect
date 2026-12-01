import json
import os
from pathlib import Path
import stat
import subprocess
import sys

import pytest

from scripts import fc_legacy_stage as stage


def test_legacy_capsule_includes_exact_runtime_contracts(tmp_path):
    import io
    import tarfile
    capsule = tmp_path/'source.tar'
    names = ('control/application_legacy.py', 'deploy/support-chat/support-capture-v1.json',
             'deploy/support-chat/support-capture-v2.json')
    with tarfile.open(capsule, 'w', format=tarfile.PAX_FORMAT, pax_headers={'comment': 'a'*40}) as archive:
        for name in names:
            member = tarfile.TarInfo(name)
            member.mode, member.size = 0o644, 3
            archive.addfile(member, io.BytesIO(b'{}\n'))
    output = tmp_path/'output'
    output.mkdir()
    stage.legacy_source_tree(capsule, output, 'a'*40)
    assert {str(path.relative_to(output)) for path in output.rglob('*') if path.is_file()} == set(names)
    assert all((output/name).read_bytes() == b'{}\n' for name in names)


def test_initial_preflight_still_refuses_legacy(tmp_path, monkeypatch):
    from control import application_installed_arm as arm
    monkeypatch.setattr(arm, 'load', lambda path: {'support_backend': 'legacy-resume'})
    with pytest.raises(ValueError, match='INSTALLED_LEGACY_DEDICATED_STAGE_REQUIRED'):
        arm.preflight(tmp_path/'contract', tmp_path/'inputs', tmp_path/'manifest', 'fc-runtime.service')


def test_application_cannot_import_from_developer_checkout(tmp_path):
    with pytest.raises(ValueError, match='LEGACY_INSTALLED_STAGE_REQUIRED'):
        stage.application(tmp_path/'contract', tmp_path/'inputs', tmp_path/'manifest')


def test_delivery_requires_real_root_before_package_access():
    if os.geteuid() == 0:
        pytest.skip('unprivileged rejection case')
    with pytest.raises(ValueError, match='LEGACY_STAGE_ROOT_REQUIRED'):
        stage.delivery('f'*64, apply=True)


@pytest.mark.parametrize('point', ['copy', 'dependency', 'completion'])
def test_delivery_intent_partial_reconciliation_and_exact_repeat(tmp_path, monkeypatch, point):
    package, source, evidence = (tmp_path/name for name in ('package', 'source', 'evidence'))
    package.mkdir()
    (package/'rootfs').mkdir()
    monkeypatch.setattr(stage, 'PACKAGE', package)
    monkeypatch.setattr(stage, 'SOURCE', source)
    monkeypatch.setattr(stage, 'EVIDENCE', evidence)
    monkeypatch.setattr(stage.os, 'geteuid', lambda: os.getuid())
    if os.getuid() != 0:
        real_require = stage.require
        def nonroot_test(condition, reason):
            if reason not in ('LEGACY_STAGE_ROOT_REQUIRED', 'LEGACY_STAGE_EVIDENCE_OWNER'):
                real_require(condition, reason)
        monkeypatch.setattr(stage, 'require', nonroot_test)
    monkeypatch.setattr(stage, 'owned_tree', lambda root: None)
    monkeypatch.setattr(stage, 'verify', lambda root, expected: {'initial': 'f'*40, 'schema': stage.LEGACY_SCHEMA})
    monkeypatch.setattr(stage, 'prerequisites', lambda: None)
    monkeypatch.setattr(stage, 'file_conflicts', lambda root: None)
    def capsule(unused, prepared, revision):
        assert revision == 'f'*40
        for name in ('control/application_legacy.py', 'scripts/control_ha_legacy_mailbox.py', 'scripts/fc_legacy_stage.py'):
            path = prepared/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(Path(stage.__file__).read_bytes() if path.name == 'fc_legacy_stage.py' else b'pass\n')
    monkeypatch.setattr(stage, 'legacy_source_tree', capsule)
    copied = stage.stage_source
    completed = False
    def copy(prepared, destination):
        nonlocal completed
        copied(prepared, destination)
        if point == 'copy' and not completed:
            completed = True
            raise TimeoutError('TEST_RESPONSE_LOST_AFTER_COPY')
    def dependencies(root):
        nonlocal completed
        if point == 'dependency' and not completed:
            completed = True
            raise TimeoutError('TEST_RESPONSE_LOST_BEFORE_DEPENDENCIES')
    monkeypatch.setattr(stage, 'stage_source', copy)
    monkeypatch.setattr(stage, 'rootfs_stage', dependencies)
    from scripts import control_ha_initial as initial
    save = initial.save
    def publish(path, value, **kwargs):
        nonlocal completed
        save(path, value, **kwargs)
        if point == 'completion' and path.name == 'delivery-complete.json' and not completed:
            completed = True
            raise TimeoutError('TEST_RESPONSE_LOST_AFTER_COMPLETE')
    monkeypatch.setattr(initial, 'save', publish)
    before_umask = os.umask(0o077)
    try:
        with pytest.raises(TimeoutError, match='TEST_RESPONSE_LOST'):
            stage.delivery('a'*64, apply=True)
        intent = (evidence/'delivery-intent.json').read_bytes()
        result = stage.delivery('a'*64, apply=True)
        files = {path: (path.stat().st_ino, path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
                 for path in source.rglob('*') if path.is_file()}
        assert result['result'] == 'LEGACY_DELIVERED_NOT_ARMED'
        assert stage.delivery('a'*64, apply=True) == result
        assert (evidence/'delivery-intent.json').read_bytes() == intent
        assert all((path.stat().st_ino, path.read_bytes(), stat.S_IMODE(path.stat().st_mode)) == value
                   for path, value in files.items())
        assert all(value[2] == 0o644 for value in files.values())
        assert all(stat.S_IMODE(path.stat().st_mode) == 0o755 for path in source.rglob('*') if path.is_dir())
        (source/'control/application_legacy.py').write_bytes(b'drift\n')
        with pytest.raises(ValueError, match='INSTALLER_STAGED_MEMBER_CHANGED'):
            stage.delivery('a'*64, apply=True)
    finally:
        os.umask(before_umask)


def test_root_delivery_owner_modes_and_uid_readability(tmp_path):
    if os.geteuid() != 0 or os.environ.get('FC_TEST_LEGACY_ROOT_STAGE') != '1':
        pytest.skip('explicit isolated root staging component required')
    from scripts.fc_existing_installer import stage_source
    source = tmp_path/'prepared'
    source.mkdir()
    (source/'module').mkdir()
    (source/'module/entry.py').write_text('print("DELIVERED_UID_READ_EXEC")\n')
    (source/'module/entry.py').chmod(0o644)
    target = tmp_path/'delivered'
    for path in (tmp_path, *tmp_path.parents):
        if str(path).startswith('/tmp/'):
            path.chmod(0o755)
    previous = os.umask(0o077)
    try:
        stage_source(source, target)
        (target/'module/internal-link').symlink_to('entry.py')
        stage.owned_tree(target)
        (target/'module/escape').symlink_to('/etc/passwd')
        with pytest.raises(ValueError, match='LEGACY_DELIVERY_LINK'):
            stage.owned_tree(target)
        (target/'module/escape').unlink()
        result = subprocess.run([sys.executable, '-I', '-B', str(target/'module/entry.py')],
                                user=65534, group=65534, extra_groups=(), capture_output=True, timeout=10)
        assert result.returncode == 0 and result.stdout == b'DELIVERED_UID_READ_EXEC\n'
        (target/'module/entry.py').chmod(0o666)
        with pytest.raises(ValueError, match='LEGACY_DELIVERY_OWNER_MODE'):
            stage.owned_tree(target)
    finally:
        os.umask(previous)
