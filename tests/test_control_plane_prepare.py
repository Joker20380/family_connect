import importlib.util
import json
import os
from pathlib import Path
import stat

import pytest

from control_plane import prepare_local


def test_local_panel_services_have_restart_policy():
    compose = (prepare_local.BASE / 'compose.yaml').read_text()
    for service in ('postgres', 'console'):
        assert f'  {service}:\n    restart: unless-stopped\n' in compose


def test_panel_access_logs_exclude_metadata_search_terms_and_peer_addresses():
    for name in ('compose.yaml', 'Dockerfile'):
        source = (prepare_local.BASE / name).read_text()
        assert '--access-logformat' in source
        assert '%(m)s %(U)s %(s)s %(D)s' in source
        assert not any(atom in source for atom in ('%(r)s', '%(q)s', '%(h)s', '%(f)s'))


def test_context_contains_fleet_runtime_without_private_state_or_binaries():
    names = {path.relative_to(prepare_local.REPOSITORY).as_posix() for path in prepare_local.source_paths()}
    assert {'fleet/contracts.py', 'fleet/health.py', 'fleet/runtime/roles.py',
        'fleet/inventory/deployable-gateway-v2.json', 'fleet/templates/firewall.nft.in',
        'fleet/templates/forwarding.conf', 'fleet/templates/configuration.schema.json',
        'fleet/requirements.lock', 'fleet/operator_probe.patch',
        'control_plane/apps/console/server_inventory.py', 'control_plane/static/console/fonts/roboto-latin-400.woff2',
        'control_plane/static/console/fonts/roboto-LICENSE.txt'} <= names
    assert all('.local' not in name.split('/') and 'state-client-build' not in name.split('/')
        and '.env' not in name.split('/') and not name.endswith(('.key', '.db', '.sqlite3', '.deb')) for name in names)
    assert all(path.is_file() for path in prepare_local.source_paths())


@pytest.mark.parametrize('mask', [0o022, 0o077])
def test_source_context_readable_without_exposing_private_configuration(tmp_path, monkeypatch, mask):
    path = Path(__file__).resolve().parents[1] / 'control_plane/prepare_local.py'
    spec = importlib.util.spec_from_file_location('prepare_local', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base = tmp_path / 'control_plane'
    base.mkdir()
    source = base / 'apps' / 'demo.py'
    source.parent.mkdir()
    source.write_text('value = 1\n')
    source.chmod(0o600)
    (base / 'Dockerfile').write_text('FROM scratch\n')
    monkeypatch.setattr(module, 'BASE', base)
    monkeypatch.setattr(module, 'REPOSITORY', tmp_path)
    monkeypatch.setattr(module, 'source_paths', lambda: [source])
    previous = os.umask(mask)
    try:
        module.prepare()
        original_env = (base / '.env').read_bytes()
        module.prepare()
    finally:
        os.umask(previous)
    assert (base / '.env').read_bytes() == original_env
    assert stat.S_IMODE((base / '.env').stat().st_mode) == 0o600
    assert stat.S_IMODE((base / '.local').stat().st_mode) == 0o700
    assert stat.S_IMODE(source.stat().st_mode) == 0o600
    context = base / '.local/build-context'
    for staged in [context, *context.rglob('*')]:
        assert stat.S_IMODE(staged.stat().st_mode) == (0o755 if staged.is_dir() else 0o644)
    manifest = json.loads((context / 'source-manifest.json').read_text())
    assert set(manifest) == {'Dockerfile', 'control_plane/apps/demo.py'}
    assert not (context / '.env').exists()
