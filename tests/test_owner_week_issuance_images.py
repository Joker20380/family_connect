import json
from pathlib import Path

import pytest

from scripts import owner_week_issuance_images as images
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox


def test_native_nl_verifier_installation_follows_actual_locator_rebinding():
    import inspect
    source = inspect.getsource(images.finalize)
    assert source.index('rebind_profile_after_copy') < source.index('runtime.install_config_paths(role)')
    assert "if (TEST / 'native-executor.json').exists() else None" in source
    assert 'verifier_configurations=configurations' in source


def test_native_exact_ssh_checks_precede_ru_early_return():
    import inspect
    source = inspect.getsource(images.finalize)
    assert source.index('native_ssh_prerequisite(role)') < source.index("if role == 'RU':")
    assert images.DEFAULT_SSH_CONFIG == 'Include /etc/ssh/sshd_config.fc-test\n'


def test_finalize_ru_executes_common_native_ssh_check(tmp_path, monkeypatch):
    from types import SimpleNamespace
    (tmp_path / 'native-executor.json').write_text('{}')
    monkeypatch.setattr(images, 'TEST', tmp_path)
    monkeypatch.setattr(images.issuance, 'fixture_boundary', lambda: None)
    monkeypatch.setattr(images.issuance, 'read', lambda path: {'exec_argv': {}})
    monkeypatch.setattr(images.runtime, 'verify_capsule', lambda *args: None)
    monkeypatch.setattr(images.runtime, 'runtime_state', lambda: tmp_path / 'runtime')
    monkeypatch.setattr(images.runtime, 'install_config_paths', lambda: {})
    original = Path.read_text
    monkeypatch.setattr(Path, 'read_text', lambda path, *args, **kwargs:
        'RU' if str(path) == '/etc/fc-fixture-role' else original(path, *args, **kwargs))
    monkeypatch.setattr(images, 'checked', lambda *args: SimpleNamespace(returncode=0))
    roles = []
    monkeypatch.setattr(images, 'native_ssh_prerequisite', lambda role: roles.append(role) or {'role': role})
    assert images.finalize('RU')['ssh'] == {'role': 'RU'}
    assert roles == ['RU']


def test_final_image_checks_default_include_and_independent_identity():
    import inspect
    source = inspect.getsource(images.offline_image)
    assert "'etc/ssh/sshd_config'" in source
    assert 'ISSUANCE_IMAGE_SSH_INCLUDES' in source
    assert 'ISSUANCE_IMAGE_HOST_IDENTITY' in source
    assert "['ssh-keygen', '-y'" in source


def test_native_preboot_imports_do_not_write_into_the_immutable_capsule():
    import inspect
    source = inspect.getsource(images.prepare_images)
    assert "'/usr/bin/python3.14', '-I', '-B', '-c'" in source


def test_native_image_scope_cannot_be_a_standalone_flag(tmp_path):
    assert images.native_specification(tmp_path) is None
    specification = dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY', production_credentials=[],
                         fixture_operation='preview-sandbox-' + 'a' * 16)
    (tmp_path / 'native-executor.json').write_text(json.dumps(specification))
    (tmp_path / 'issuance-mode.json').write_text(json.dumps(dict(scope='FRESH_TEST_ONLY', operation='other')))
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_SCOPE'):
        images.native_specification(tmp_path)
    (tmp_path / 'issuance-mode.json').write_text(json.dumps(dict(scope='FRESH_TEST_ONLY',
        operation=specification['fixture_operation'])))
    assert images.native_specification(tmp_path) == specification
    specification['production_credentials'] = ['forbidden']
    (tmp_path / 'native-executor.json').write_text(json.dumps(specification))
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_SCOPE'):
        images.native_specification(tmp_path)


@pytest.mark.parametrize('role', issuance.ROLES)
def test_native_sshd_keeps_per_account_grants_and_private_test_directory(role):
    raw = images.ssh_config(role, native_mode=True)
    assert 'AuthorizedKeysFile .ssh/authorized_keys\n' in raw
    assert 'AllowUsers root family-restricted\n' in raw
    assert 'PermitRootLogin prohibit-password\n' in raw
    assert 'HostKey /opt/fc-test/host\n' in raw
    assert 'PasswordAuthentication no\n' in raw
    assert 'UsePAM yes\n' in raw
    assert 'AllowTcpForwarding remote\n' in raw if role == 'RU' else 'AllowTcpForwarding no\n' in raw


def test_capsule_covers_both_crossings_and_verifies_content(tmp_path):
    first = runtime.stage_capsule(tmp_path / 'runner')
    assert set(runtime.SOURCE_FILES) <= set(first)
    assert set(sandbox.FILES) <= set(first)
    assert runtime.verify_capsule(tmp_path / 'runner', first) == first
    second = runtime.stage_capsule(tmp_path / 'guest', tmp_path / 'runner')
    assert runtime.verify_capsule(tmp_path / 'guest', first) == second == first
    (tmp_path / 'guest/scripts/owner_week_issuance_sandbox.py').write_text('corrupted')
    with pytest.raises(Exception, match='ISSUANCE_CAPSULE_HASH'):
        runtime.verify_capsule(tmp_path / 'guest', first)


def test_missing_capsule_member_rejected_even_with_matching_manifest(tmp_path):
    manifest = runtime.stage_capsule(tmp_path)
    manifest.pop('scripts/owner_week_issuance_runtime.py')
    (tmp_path / 'issuance-sources.json').write_text(json.dumps(manifest))
    with pytest.raises(Exception, match='ISSUANCE_CAPSULE_COMPLETE'):
        runtime.verify_capsule(tmp_path, manifest)


def test_unmanifested_executable_cannot_shadow_dependencies(tmp_path):
    manifest = runtime.stage_capsule(tmp_path)
    (tmp_path / 'json.py').write_text('shadow module')
    with pytest.raises(Exception, match='ISSUANCE_CAPSULE_UNMANIFESTED'):
        runtime.verify_capsule(tmp_path, manifest)


def test_private_key_census_recognizes_json_encoded_keys(tmp_path):
    key = '-----BEGIN PRIVATE KEY-----\n' + 'A' * 64 + '\n-----END PRIVATE KEY-----'
    (tmp_path / 'profile.json').write_text(json.dumps(dict(private_key=key)))
    (tmp_path / 'source.py').write_text("kind = 'PRIVATE KEY'")
    assert images.private_key_locations(tmp_path) == {'profile.json'}


@pytest.mark.parametrize('role', issuance.ROLES)
def test_guest_sshd_uses_only_public_grants_without_opening_test_directory(role):
    raw = images.ssh_config(role)
    assert 'AuthorizedKeysFile /etc/fc-issuance-ssh/authorized_keys' in raw
    assert '/source/' not in raw and 'HostKey /opt/fc-test/host' in raw
    assert 'AllowTcpForwarding remote' in raw if role == 'RU' else 'AllowTcpForwarding no' in raw
    assert 'AllowUsers root' in raw if role == 'RU' else 'AllowUsers family-restricted' in raw


def test_issuance_builder_does_not_fall_through_legacy_root_setup(tmp_path, monkeypatch):
    (tmp_path / 'issuance-mode.json').write_text('{}')
    boot = tmp_path / 'clean-base/boot'
    boot.mkdir(parents=True)
    (boot / 'vmlinuz-test').touch()
    (boot / 'initrd.img-test').touch()
    calls = []
    monkeypatch.setattr(images, 'prepare_images', lambda root, **kwargs: calls.append((root, kwargs)))
    assert sandbox.prepare_images(tmp_path, build_disks=False) == (boot / 'vmlinuz-test', boot / 'initrd.img-test')
    assert calls == [(tmp_path, dict(build_disks=False))]


def test_role_custody_rejects_foreign_role_before_image_admission(tmp_path):
    tmp_path.chmod(0o755)
    root = tmp_path / 'opt/fc-issuance'
    (root / 'RU').mkdir(parents=True)
    (root / 'NL1').mkdir()
    with pytest.raises(Exception, match='ISSUANCE_FOREIGN_ROLE'):
        images.custody(tmp_path, 'RU')
