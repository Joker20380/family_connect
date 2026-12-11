import ast
import fnmatch
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import struct
import sys

import pytest

from scripts import ci_android_fixture as android
from scripts import ci_pytest_context as contexts


def test_native_support_ci_tracks_physical_migration_sources_on_push_and_pull_request():
    workflow = android.ROOT/'.github/workflows/ha02-native.yml'
    paths = [ast.literal_eval(line.strip().removeprefix('paths: ')) for line in workflow.read_text().splitlines()
             if line.strip().startswith('paths: ')]
    assert len(paths) == 2
    relevant = ('scripts/mesh_normal_target.py', 'scripts/test_mesh_closure_kernel.py',
        'deploy/friends/mesh-successor/runner.py', 'tests/fixtures/mesh_host_rpc/normal_runtime.py',
        'tests/fixtures/mesh_transfer_faults.py')
    for patterns in paths:
        assert all(any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns) for path in relevant)
        assert not any(fnmatch.fnmatchcase('docs/STATUS.md', pattern) for pattern in patterns)


def test_full_inventory_covers_every_explicit_native_file():
    import configparser
    config = configparser.ConfigParser()
    config.read(android.ROOT / 'pytest.ini')
    paths = [Path(value) for value in config['pytest']['testpaths'].split()]
    for native in contexts.NATIVE314_FILES:
        assert any(Path(native).is_relative_to(path) for path in paths), native


def test_whole_state_capture_is_an_explicit_root_fixture():
    assert contexts.context('tests/test_mesh_whole_state.py::test_complete_registry_related_stores_unknown_and_modes_preserved') == 'root'


@pytest.mark.parametrize('path', ('tests/test_mesh_host_rpc.py', 'tests/test_mesh_host_observation.py',
                                 'tests/test_mesh_runtime_history.py', 'tests/test_mesh_closure_rpc.py',
                                 'tests/test_mesh_closure_proof.py', 'tests/test_mesh_closure_host.py',
                                 'tests/test_mesh_successor_receiver.py', 'tests/test_mesh_successor_host.py',
                                 'tests/test_mesh_successor_distributed.py', 'tests/test_mesh_successor_maintenance.py',
                                 'tests/test_mesh_physical_normal_inputs.py'))
def test_physical_rpc_and_history_checks_are_not_skipped_in_standard_context(path):
    assert contexts.context(path+'::test_required_native_boundary') == 'root'


def test_ssh_retirement_runs_in_root_context_not_a_skipped_standard_suite():
    assert contexts.context('tests/test_mesh_ssh_retirement.py::test_wait_keeps_late_effect_and_readonly_repeat') == 'root'


def test_sender_retirement_runs_in_root_context_not_a_skipped_standard_suite():
    assert contexts.context('tests/test_mesh_sender_retirement.py::test_exact_effective_sender_arguments_required') == 'root'


def test_coverage_still_rejects_missing_duplicate_and_extra_tests(capsys):
    from scripts import ci_full_pytest as full
    expected = {name: ['fixture::test_case', 'fixture::test_case'] for name in contexts.CONTEXTS}
    actual = dict(expected, native314=['fixture::test_case', 'fixture::test_extra'])
    with pytest.raises(ValueError, match='native314'):
        full.audit_coverage(expected, actual)
    import json
    detail = json.loads(capsys.readouterr().out)
    assert detail['missing'] == ['fixture::test_case']
    assert detail['extra'] == ['fixture::test_extra']
    assert detail['incomplete'] is False
    full.audit_coverage(expected, expected)


def test_collection_evidence_survives_workspace_cleanup(tmp_path, monkeypatch):
    import json
    from scripts import ci_full_pytest as full
    monkeypatch.setenv('FC_NATIVE_DIAGNOSTICS_DIR', str(tmp_path))
    collection = {name: ['fixture::test_case'] for name in contexts.CONTEXTS}
    with full.workspace():
        full.retain_collection('inventory', collection)
    assert json.loads((tmp_path / 'collections/inventory.json').read_text()) == collection


def test_docker_fixture_python_matches_native_contract_without_changing_runtime_base():
    import json
    contract = json.loads((android.ROOT / 'deploy/control-ha/rehearsal-maintenance.json').read_text())
    dockerfile = (android.ROOT / 'Dockerfile.control').read_text()
    assert 'FROM python:' + contract['python'] + '-slim-bookworm AS tests\n' in dockerfile
    assert 'FROM python:3.14-slim-bookworm AS test-python314\n' in dockerfile
    assert 'FROM python:3.13-slim AS base\n' in dockerfile
    assert 'FROM base AS runtime\n' in dockerfile


def test_addressed_recorder_does_not_replace_full_docker_gate():
    dockerfile = (android.ROOT / 'Dockerfile.control').read_text()
    addressed = next(line for line in dockerfile.splitlines() if '--recorder-qualification' in line)
    full = next(line for line in dockerfile.splitlines() if 'touch /tmp/tests-passed' in line)
    assert addressed.startswith('RUN --network=none ')
    assert '--unprivileged-user runner' in addressed and 'ci_full_pytest.py' in addressed
    assert dockerfile.index(addressed) < dockerfile.index(full)
    assert '--recorder-qualification' not in full


def test_failed_build_emits_bounded_native_diagnostics(tmp_path, monkeypatch, capsys):
    from scripts import ci_full_pytest as full
    monkeypatch.setenv('FC_NATIVE_DIAGNOSTICS_DIR', str(tmp_path))
    (tmp_path / 'fc-ha-maintenance-error-fixture.log').write_text('ORIGINAL_FAILURE\n' + 'x' * 8192)
    full.emit_native_failures()
    output = capsys.readouterr().out
    assert 'ORIGINAL_FAILURE' in output and '"incomplete": true' in output
    assert len(output) < 4500


def test_native_diagnostics_use_private_uid_directory(tmp_path, monkeypatch, capsys):
    from scripts import ci_full_pytest as full
    from scripts.control_ha_maintenance_fixture import retain_failure
    environment = {'FC_NATIVE_DIAGNOSTICS_DIR': str(tmp_path), 'PATH': 'unchanged'}
    scoped = full.diagnostic_environment(environment, os.geteuid(), os.getegid())
    assert scoped['PATH'] == 'unchanged' and environment['FC_NATIVE_DIAGNOSTICS_DIR'] == str(tmp_path)
    folder = Path(scoped['FC_NATIVE_DIAGNOSTICS_DIR'])
    assert folder.stat().st_mode & 0o777 == 0o700
    monkeypatch.setenv('FC_NATIVE_DIAGNOSTICS_DIR', str(folder))
    path = Path(retain_failure(b'ORIGINAL_NATIVE_FAILURE', 'exit-1'))
    assert path.parent == folder and path.stat().st_mode & 0o777 == 0o600
    monkeypatch.setenv('FC_NATIVE_DIAGNOSTICS_DIR', str(tmp_path))
    full.emit_native_failures()
    assert 'ORIGINAL_NATIVE_FAILURE' in capsys.readouterr().out


def test_inventory_failure_keeps_collection_diagnostics(tmp_path):
    import inspect
    from scripts import ci_full_pytest
    source = inspect.getsource(ci_full_pytest)
    launcher = tmp_path / 'launcher.py'
    launcher.write_text(source.replace("ROOT = Path(__file__).resolve().parents[1]",
        'ROOT = Path(' + repr(str(android.ROOT)) + ')').replace(
        "command('inventory', inventory) + ['--collect-only']",
        "[sys.executable, '-c', \"print('COLLECTION_FAILURE_DETAIL'); raise SystemExit(2)\"]"))
    result = subprocess.run([sys.executable, str(launcher), '--python314', sys.executable],
        capture_output=True, text=True, timeout=20)
    assert result.returncode != 0
    assert 'COLLECTION_FAILURE_DETAIL' in result.stdout


@pytest.mark.parametrize('nodeid,expected', [
    ('tests/test_profile_store.py::test_owner[one]', 'root'),
    ('tests/test_profile_snapshot.py::test_snapshot', 'root'),
    ('tests/test_restricted_maintenance.py::test_owner', 'root'),
    ('tests/test_gateway_credential_publication.py::IsolatedRootTests::test_owner', 'root'),
    ('tests/test_gateway_credential_publication.py::PublicationTests::test_owner', 'standard'),
    ('tests/test_profile_snapshot_launcher.py::test_executable', 'snapshot314'),
    ('messenger/tests/test_control_ha_mailbox_links.py::test_native_link', 'native314'),
    ('tests/test_control_ha_legacy_support.py::test_invalid_budget', 'native314'),
    ('tests/test_control_ha_support_terminal.py::test_census', 'native314'),
    ('tests/test_device_identity.py::test_private', 'standard'),
])
def test_explicit_context_partition(nodeid, expected):
    assert contexts.context(nodeid) == expected


def test_umask_changes_are_isolated_without_changing_test_permissions(tmp_path):
    (tmp_path / 'test_masks.py').write_text('import os\n'
        'def test_first():\n    os.umask(0o077)\n'
        'def test_second():\n    assert os.umask(0o022) == 0o022\n')
    subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'scripts.ci_pytest_context',
                    str(tmp_path / 'test_masks.py')], cwd=android.ROOT,
                   env=dict(os.environ), check=True, capture_output=True,
                   umask=0o022, timeout=20)


def test_android_historical_snapshot_matches_the_committed_transition(tmp_path):
    relative = 'clients/android/app/src/main/python/fc_rns_transport.py'
    target = tmp_path / relative
    target.parent.mkdir(parents=True)
    shutil.copyfile(android.source('bridge95'), target)
    subprocess.run(['git', 'apply', '--include=' + relative,
                    str(android.ROOT / 'tests/fixtures/mobile_bootstrap/beta95-to-beta96.patch')],
                   cwd=tmp_path, check=True, capture_output=True)
    assert target.read_bytes() == android.source('bridge96').read_bytes()
    assert hashlib.sha256(android.source('bridge103').read_bytes()).hexdigest() == android.SOURCES['bridge103'][1]


def test_android_fixture_rejects_substitution(tmp_path, monkeypatch):
    monkeypatch.setattr(android, 'ROOT', tmp_path)
    relative, expected = android.SOURCES['bridge95']
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_bytes(b'substituted source')
    with pytest.raises(ValueError, match='fixture mismatch'):
        android.source('bridge95')


def test_root_entrypoint_refuses_unprivileged_execution(tmp_path, monkeypatch, capsys):
    from scripts import ci_root_pytest as root
    monkeypatch.setattr(root.os, 'geteuid', lambda: 1000)
    monkeypatch.setattr(root.sys, 'argv', ['ci_root_pytest.py', '--collection', str(tmp_path / 'collection.json')])
    with pytest.raises(SystemExit) as result:
        root.main()
    assert result.value.code == 2
    assert 'require isolated UID 0' in capsys.readouterr().err
    assert not (tmp_path / 'collection.json').exists()


def test_root_entrypoint_is_scoped_and_does_not_use_shared_tmp(monkeypatch, tmp_path):
    from scripts import ci_root_pytest as root
    from contextlib import contextmanager
    calls = []
    @contextmanager
    def temporary(**options):
        assert options == dict(prefix='fc-root-fixtures-', dir='/var/lib')
        yield str(tmp_path)
    monkeypatch.setattr(root.os, 'geteuid', lambda: 0)
    monkeypatch.setattr(root, 'trusted_file', lambda path: True)
    monkeypatch.setattr(root.tempfile, 'TemporaryDirectory', temporary)
    monkeypatch.setattr(root.tempfile, 'tempdir', None)
    monkeypatch.setenv('TMPDIR', '/synthetic/previous')
    monkeypatch.setattr(root.sys, 'argv', ['ci_root_pytest.py', '--collection', str(tmp_path / 'collection.json')])
    monkeypatch.setattr(pytest, 'main', lambda args: calls.append(args) or 0)
    previous = os.umask(0o022)
    try:
        with pytest.raises(SystemExit) as result:
            root.main()
        assert result.value.code == 0
        expected = [*sorted(contexts.ROOT_FILES), contexts.ROOT_CLASS.removesuffix('::')]
        assert calls[0][-len(expected):] == expected
        assert '--basetemp=' + str(tmp_path) + '/pytest' in calls[0]
        assert os.environ['TMPDIR'] == '/synthetic/previous'
        assert root.tempfile.tempdir is None
    finally:
        os.umask(previous)


def test_fixture_acl_cleanup_is_bounded_and_does_not_follow_links(tmp_path):
    from scripts.ci_fixture_permissions import remove_acls
    entries = [(1, 7, 0xffffffff), (2, 7, 123457), (4, 5, 0xffffffff),
               (16, 7, 0xffffffff), (32, 5, 0xffffffff)]
    acl = struct.pack('<I', 2) + b''.join(struct.pack('<HHI', *entry) for entry in entries)
    outside = tmp_path / 'outside'
    outside.mkdir()
    os.setxattr(outside, 'system.posix_acl_access', acl)
    root = tmp_path / 'fixture'
    root.mkdir()
    os.setxattr(root, 'system.posix_acl_default', acl)
    child = root / 'child'
    child.mkdir()
    assert 'system.posix_acl_access' in os.listxattr(child)
    (root / 'outside').symlink_to(outside, target_is_directory=True)
    remove_acls(root)
    assert not {'system.posix_acl_access', 'system.posix_acl_default'} & set(os.listxattr(root))
    assert not {'system.posix_acl_access', 'system.posix_acl_default'} & set(os.listxattr(child))
    assert os.getxattr(outside, 'system.posix_acl_access') == acl
    with pytest.raises(ValueError, match='real directory'):
        remove_acls(root / 'outside')
