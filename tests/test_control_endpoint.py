from pathlib import Path
import base64
import json
import ssl
import ast
import importlib.util
import hashlib

import httpx
import pytest

from provisioning import control_endpoint, readiness_relay
from provisioning.friends_owner import FriendsOwner


def test_control_preview_includes_endpoint_dependency():
    from scripts.package_control import FILES

    assert 'provisioning/control_endpoint.py' in FILES


def test_system_component_and_candidate_bind_endpoint_dependency():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('endpoint_mesh_installer', root / 'clients/linux/install-mesh-bundle.py')
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    assert 'provisioning/control_endpoint.py' in installer.COMMON
    assert 'lib/provisioning/control_endpoint.py' in installer.FILES
    spec = importlib.util.spec_from_file_location('endpoint_candidate_runtime', root / 'packaging/linux/candidate_runtime.py')
    candidate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    assert 'provisioning/control_endpoint.py' in candidate.REQUIRED


def test_system_reference_pins_complete_python_closure():
    root = Path(__file__).resolve().parents[1]
    reference = json.loads((root / 'packaging/linux/system-reference.json').read_text())
    spec = importlib.util.spec_from_file_location('endpoint_reference_installer', root / 'clients/linux/install-mesh-bundle.py')
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    sources = {'install.py': 'clients/linux/install-mesh-bundle.py'}
    sources.update({'lib/' + name: name for name in installer.COMMON})
    sources.update({'lib/' + name: ('clients/desktop/' if name in ('backend.py', 'profile_config.py')
                                   else 'clients/linux/') + name for name in installer.MODULES})
    for target, source in sources.items():
        assert reference['source_files'][target] == hashlib.sha256((root / source).read_bytes()).hexdigest(), target
    native = json.loads((root / 'packaging/linux/native-reference.json').read_text())
    assert reference['native_source_digest'] == native['native_source_digest']


def test_legacy_six_file_load_does_not_require_new_package():
    root = Path(__file__).resolve().parents[1]
    tree = ast.parse((root / 'clients/desktop/backend.py').read_text())
    functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
                 and node.name in ('server_load', 'server_loads')]
    assert len(functions) == 2
    for function in functions:
        assert not any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(function))
        assert control_endpoint.url('/status/server-load.json') in [
            node.value for node in ast.walk(function) if isinstance(node, ast.Constant)]


@pytest.mark.parametrize('path', [
    '/friends/challenge', '/friends/activate', '/friends/restricted-readiness',
    '/friends/restricted-readiness/ack', '/friends/device/subscription',
    '/status/server-load.json',
])
def test_build_bound_origin(path):
    assert control_endpoint.url(path) == 'https://185.10.158.212:8443' + path


@pytest.mark.parametrize('path', [
    None, '', '//185.251.89.19/friends/challenge',
    'https://185.251.89.19:8443/friends/challenge', '/friends/../challenge',
    '/friends//challenge', '/friends/challenge?next=ru', '/friends/challenge#ru',
    '/friends/challenge\r\nHost: elsewhere', '/friends/challenge/', '/admin',
])
def test_no_arbitrary_origin_or_path(path):
    with pytest.raises(ValueError):
        control_endpoint.url(path)


def test_owner_uses_nl_tls_without_identity_creation_or_redirect(tmp_path):
    owner = FriendsOwner(tmp_path / 'identity', tmp_path / 'anchor.pub')
    with owner.http_factory() as client:
        assert client.base_url == httpx.URL(control_endpoint.ORIGIN)
        assert client.follow_redirects is False
    assert not (tmp_path / 'identity').exists()


def test_relay_uses_same_tls_owner_once_without_fallback(monkeypatch):
    calls = []

    def unavailable(host, port, **kwargs):
        calls.append((host, port, kwargs))
        raise OSError('synthetic unavailable')

    monkeypatch.setattr(readiness_relay.http.client, 'HTTPSConnection', unavailable)
    result = readiness_relay.ReadinessRelay().respond('/friends/restricted-readiness/challenge', b'{}')
    assert b'503' in result
    assert len(calls) == 1
    host, port, options = calls[0]
    assert (host, port) == ('185.10.158.212', 8443)
    assert options['context'].verify_mode == ssl.CERT_REQUIRED
    assert options['context'].check_hostname


def test_all_candidate_clients_share_origin_without_changing_public_release():
    root = Path(__file__).resolve().parents[1]
    for path in ['clients/android/app/src/main/java/com/familyconnect/app/ControlEndpoint.java',
                 'clients/windows/Core/ControlEndpoint.cs']:
        assert control_endpoint.ORIGIN in (root / path).read_text()
    for path in ['clients/android/app/src/main/java/com/familyconnect/app/FriendsAccessAndroid.java',
                 'clients/android/app/src/main/java/com/familyconnect/app/ServerLoad.java',
                 'clients/windows/Core/FriendsAccessClient.cs', 'clients/windows/ServerLoad.cs']:
        assert 'ControlEndpoint.' in (root / path).read_text()
    envelope = json.loads((root / 'updates/android-friends-v2.json').read_text())
    public = json.loads(base64.b64decode(envelope['payload'], validate=True))
    assert public['version_code'] == 126
    assert public['sha256'] == '4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134'
