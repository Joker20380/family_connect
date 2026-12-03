import pytest

from control.friends.gateway_dispatch import HOSTS, registration_command


@pytest.mark.parametrize('local_gateway', sorted(HOSTS))
@pytest.mark.parametrize('target', sorted(HOSTS))
def test_registration_uses_physical_gateway_not_country(local_gateway, target):
    command = registration_command(target, local_gateway)
    if target == local_gateway:
        assert command == ['/usr/bin/python3', '/opt/apps/family_connect/friends-awg/awg-gateway.py', 'register']
    else:
        assert command == ['/usr/bin/ssh', '-i', '/opt/apps/family_connect/friends-awg/registration-key',
                           '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5',
                           '-o', 'StrictHostKeyChecking=yes', '-o',
                           'UserKnownHostsFile=/opt/apps/family_connect/friends-awg/known_hosts',
                           'root@' + target, 'register']


@pytest.mark.parametrize('invalid', ['127.0.0.1', '185.010.158.212', '186.246.45.246', '186.246.51.201',
                                    '185.10.158.212;true', 'nl1', None])
def test_unbound_target_or_local_placement_refused(invalid):
    with pytest.raises(ValueError, match='UNBOUND_GATEWAY_PLACEMENT'):
        registration_command(invalid, '185.10.158.212')
    with pytest.raises(ValueError, match='UNBOUND_GATEWAY_PLACEMENT'):
        registration_command('185.10.158.212', invalid)


def test_catalog_selected_successor_keeps_pinned_remote_transport():
    command = registration_command('192.0.2.21', '185.10.158.212')
    assert command[-2:] == ['root@192.0.2.21', 'register']
    assert 'StrictHostKeyChecking=yes' in command
    assert 'UserKnownHostsFile=/opt/apps/family_connect/friends-awg/known_hosts' in command
    with pytest.raises(ValueError, match='UNBOUND_GATEWAY_PLACEMENT'):
        registration_command('185.10.158.212', '192.0.2.21')


def test_actual_http_handler_on_nl1_never_registers_ru_locally(monkeypatch, tmp_path):
    import http.client
    from http.server import ThreadingHTTPServer
    import importlib.util
    import json
    from pathlib import Path
    import threading
    from types import SimpleNamespace
    import zipfile
    from control.friends import transport_policy
    from scripts.package_friends_http import build

    root = Path(__file__).resolve().parents[1]
    package = tmp_path / 'package'
    build(package)
    with zipfile.ZipFile(package / 'friends-http.pyz') as archive:
        assert archive.read('control/friends/gateway_dispatch.py') == (root / 'control/friends/gateway_dispatch.py').read_bytes()
        assert archive.read('friends_http.py') == (root / 'deploy/friends/access-api.py').read_bytes()
    spec = importlib.util.spec_from_file_location('relocated_http', root / 'deploy/friends/access-api.py')
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    runtime.LOCAL_GATEWAY = '185.10.158.212'
    runtime.access = SimpleNamespace(complete=lambda *unused: dict(device='synthetic', public_key='synthetic', tcp_id='synthetic'))
    runtime.configuration_catalog = lambda *unused: ({}, '185.251.89.19')
    monkeypatch.setattr(transport_policy, 'node_for_host', lambda *unused: None)
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert kwargs['timeout'] == 15
        return SimpleNamespace(returncode=0, stdout=b'{"public_key":"synthetic","transport":"amneziawg-3.1","address":"synthetic"}')

    monkeypatch.setattr(runtime.subprocess, 'run', run)
    server = ThreadingHTTPServer(('127.0.0.1', 0), runtime.Handler)
    worker = threading.Thread(target=server.serve_forever)
    worker.start()
    connection = http.client.HTTPConnection(*server.server_address, timeout=3)
    try:
        connection.request('POST', '/friends/configuration/ru', json.dumps({}), {'Content-Type': 'application/json'})
        response = connection.getresponse()
        assert response.status == 200 and json.loads(response.read())['country'] == 'ru'
        assert commands == [registration_command('185.251.89.19', '185.10.158.212')]
    finally:
        connection.close()
        server.shutdown()
        worker.join(3)
        server.server_close()
        assert not worker.is_alive()


def test_relocated_chat_publisher_uses_same_registry_root(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace
    from control.friends import chat_sync

    node = {'host': '185.10.158.196', 'node': 'synthetic-mailbox'}
    (tmp_path / 'chat-node.json').write_text(json.dumps(node))
    snapshot = {'sequence': 27500, 'expires_at': 2000000000, 'public_keys': []}
    registry = SimpleNamespace(access=SimpleNamespace(enrollment_repository=None), snapshot=lambda: snapshot)
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert json.loads(kwargs['input']) == snapshot and kwargs['timeout'] == 10
        return SimpleNamespace(returncode=0, stdout=json.dumps(dict(sequence=27500, expires_at=2000000000, **node)).encode())

    monkeypatch.setattr(chat_sync.subprocess, 'run', run)
    monkeypatch.setattr(chat_sync, 'ROOT', tmp_path / 'forbidden-old-root')
    result = chat_sync.synchronize(registry, root=tmp_path)
    assert result[0] == snapshot
    assert (tmp_path / 'chat-sync.lock').exists()
    assert str(tmp_path / 'chat-sync-key') in calls[0]
    assert 'UserKnownHostsFile=' + str(tmp_path / 'chat-known-hosts') in calls[0]
    assert calls[0][-2:] == ['root@185.10.158.196', 'chat-sync']


def test_real_api_constructor_binds_registry_and_notice_export(monkeypatch, tmp_path):
    import importlib.util
    from pathlib import Path
    import sys
    from control.friends import http_lifecycle

    path = Path(__file__).resolve().parents[1] / 'deploy/friends/access-api.py'
    spec = importlib.util.spec_from_file_location('relocated_constructor', path)
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    export = tmp_path / 'public/events.json'
    calls = []

    def serve(address, handler, factories):
        calls.append(address)
        assert runtime.ROOT == tmp_path
        assert runtime.access.path == tmp_path / 'access.db'
        assert runtime.NOTICES_EXPORT == export and runtime.LOCAL_GATEWAY == '185.10.158.212'
        assert handler is runtime.Handler and len(factories) == 2

    monkeypatch.setattr(http_lifecycle, 'serve', serve)
    monkeypatch.setattr(sys, 'argv', [str(path), '--root', str(tmp_path), '--local-gateway', '185.10.158.212',
                                    '--notices-export', str(export), '--port', '18084'])
    runtime.main()
    assert calls == [('127.0.0.1', 18084)]


def test_chat_timer_constructor_uses_relocated_registry(monkeypatch, tmp_path):
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / 'deploy/friends/chat-sync.py'
    spec = importlib.util.spec_from_file_location('relocated_chat_timer', path)
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    calls = []

    def synchronize(registry, *, root):
        calls.append(root)
        assert registry.access.path == tmp_path / 'access.db'
        return {}, {}

    monkeypatch.setattr(runtime, 'synchronize', synchronize)
    assert runtime.main(['--root', str(tmp_path)]) == 0
    assert calls == [tmp_path]
    with pytest.raises(SystemExit):
        runtime.main(['--root', 'relative'])
