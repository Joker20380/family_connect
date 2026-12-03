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
