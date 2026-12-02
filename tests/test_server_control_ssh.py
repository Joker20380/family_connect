import copy
import hashlib
import json
import os
import socket
import threading

import pytest

from scripts import server_control_ssh as adapter
from scripts import server_control_stream as stream


@pytest.fixture
def route(monkeypatch):
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: b'')
    arguments = ['-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                 '-o', 'ConnectTimeout=8', '-o', 'IdentitiesOnly=yes', '-i', '/key',
                 '-o', 'UserKnownHostsFile=/pins', 'family-restricted@185.10.158.212', 'restricted-sync']
    config = dict(schema=1, transport='nl-originated-loopback-v1', issued_at=100, expires_at=200,
                  ssh={'path': '/run/family-connect-ssh-original'}, bindings=[],
                  proxy={'path': '/var/lib/fc-profile-control/server-control-test/server_control_stream.py'},
                  interpreter={'path': '/usr/bin/python3.14'},
                  routes=[dict(argv=arguments, uid=0, files=[], node='NL1')])
    return config, arguments


def test_real_target_identity_pins_and_fixed_loopback_carrier(route):
    config, arguments = route
    result = adapter.command(config, arguments, 0, 150)
    assert result[-len(arguments):] == arguments
    assert result[:5] == ['/run/family-connect-ssh-original', '-F', '/dev/null', '-o', 'ConnectionAttempts=1']
    assert result[6].endswith('server_control_stream.py 40212 200')


@pytest.mark.parametrize('now', [99, 200, 201])
def test_expired_or_future_grant_refuses(route, now):
    with pytest.raises(ValueError, match='GRANT'):
        adapter.command(*route, 0, now)


def test_unbounded_grant_refuses(route):
    config, arguments = route
    config['expires_at'] = 32 * 86400
    with pytest.raises(ValueError, match='GRANT'):
        adapter.command(config, arguments, 0, 150)


@pytest.mark.parametrize('uid', [1, 993, 994])
def test_wrong_uid_refuses(route, uid):
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(*route, uid, 150)


@pytest.mark.parametrize('suffix', [['-p', '22'], ['-o', 'StrictHostKeyChecking=no'], ['shell']])
def test_unlisted_arguments_refuse(route, suffix):
    config, arguments = route
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(config, arguments + suffix, 0, 150)


def test_wrong_endpoint_duplicate_and_swapped_identity_refuse(route):
    config, arguments = route
    config['routes'][0]['node'] = 'NL2'
    with pytest.raises(ValueError, match='SECURITY'):
        adapter.command(config, arguments, 0, 150)
    config['routes'][0]['node'] = 'NL1'
    config['routes'].append(copy.deepcopy(config['routes'][0]))
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(config, arguments, 0, 150)
    config['routes'].pop()
    config['routes'][0]['uid'] = 994
    with pytest.raises(ValueError, match='SECURITY'):
        adapter.command(config, arguments, 994, 150)


def test_load_route_uses_same_real_root_identity_and_nl2_pin(route):
    config, arguments = route
    arguments[-2:] = ['root@185.10.158.196', 'load']
    config['routes'][0].update(uid=994, node='NL2')
    result = adapter.command(config, arguments, 994, 150)
    assert result[-len(arguments):] == arguments and result[6].endswith('40196 200')


def test_changed_dependency_refuses_before_exec(route, monkeypatch):
    def refuse(binding):
        raise ValueError('FILE_CHANGED')
    monkeypatch.setattr(adapter, 'checked_file', refuse)
    with pytest.raises(ValueError, match='FILE_CHANGED'):
        adapter.command(*route, 0, 150)


def test_file_hash_mode_owner_symlink(tmp_path):
    path = tmp_path / 'pins'
    path.write_bytes(b'host key\n')
    path.chmod(0o600)
    binding = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   uid=os.geteuid(), gid=os.getegid(), mode=0o600)
    assert adapter.checked_file(binding) == b'host key\n'
    with pytest.raises(ValueError, match='OWNERSHIP'):
        adapter.checked_file(dict(binding, uid=os.geteuid() + 1))
    path.write_bytes(b'other key\n')
    with pytest.raises(ValueError, match='CHANGED'):
        adapter.checked_file(binding)
    path.chmod(0o666)
    with pytest.raises(ValueError, match='TYPE_MODE'):
        adapter.checked_file(binding)
    link = tmp_path / 'link'
    link.symlink_to(path)
    with pytest.raises(ValueError, match='TYPE_MODE'):
        adapter.checked_file(dict(binding, path=str(link)))


def test_exec_once_no_rpc_replay_on_lost_reply(route, monkeypatch):
    config, arguments = route
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: json.dumps(config).encode())
    monkeypatch.setattr(adapter.time, 'time', lambda: 150)
    monkeypatch.setattr(adapter.os, 'geteuid', lambda: 0)
    calls = []
    def lost_reply(path, values):
        calls.append(values)
        raise ConnectionError('lost reply after effect')
    monkeypatch.setattr(adapter.os, 'execv', lost_reply)
    with pytest.raises(ConnectionError):
        adapter.main(['--config', '/config', '--sha256', 'hash', '--', *arguments])
    assert len(calls) == 1


def test_tunnel_fixed_endpoints_nonroot_identity_and_absolute_expiry(monkeypatch):
    config = dict(schema=1, transport='nl-originated-loopback-v1', issued_at=100, expires_at=200,
                  ssh={'path': '/usr/bin/ssh'}, bindings=[], node='NL1', uid=900,
                  key={'path': '/key'}, known_hosts={'path': '/pins'})
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: json.dumps(config).encode())
    command = adapter.tunnel_command(config, 900, 150)
    assert command[-3:] == ['-R', '127.0.0.1:40212:127.0.0.1:22', 'fc-mesh-nl1@185.251.89.19']
    assert 'StrictHostKeyChecking=yes' in command and 'ExitOnForwardFailure=yes' in command
    with pytest.raises(ValueError, match='IDENTITY'):
        adapter.tunnel_command(config, 0, 150)
    monkeypatch.setattr(adapter.os, 'geteuid', lambda: 900)
    monkeypatch.setattr(adapter.time, 'time', lambda: 150)
    alarms, calls = [], []
    monkeypatch.setattr(adapter.signal, 'alarm', alarms.append)
    monkeypatch.setattr(adapter.os, 'execv', lambda path, values: calls.append(values))
    adapter.main(['--config', '/config', '--sha256', 'hash', '--tunnel'])
    assert alarms == [50] and calls == [command]
    monkeypatch.setattr(adapter.time, 'time', lambda: 201)
    assert adapter.main(['--config', '/config', '--sha256', 'hash', '--tunnel']) == 78
    assert calls == [command] and alarms == [50]


@pytest.mark.parametrize('arguments', [[], ['1', '200'], ['40212', '0'], ['40196', 'bad'],
                                      ['40212', '99999999999'], ['40212', '200', 'extra']])
def test_stream_refuses_unapproved_or_expired_endpoint_without_connect(arguments, monkeypatch):
    monkeypatch.setattr(stream.time, 'time', lambda: 150)
    monkeypatch.setattr(stream.socket, 'socket', lambda *args: pytest.fail('must not connect'))
    assert stream.main(arguments) == 255


def test_real_stream_lost_reply_after_effect_does_not_reconnect_or_replay(monkeypatch):
    original_socket = socket.socket
    with original_socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(3)
        effects, connections, replies = [], [], []
        def server():
            connection, address = listener.accept()
            with connection:
                connection.settimeout(3)
                effects.append(connection.recv(65536))
        worker = threading.Thread(target=server)
        worker.start()
        class RoutedSocket(original_socket):
            def connect(self, address):
                assert address == ('127.0.0.1', 40212)
                connections.append(address)
                return super().connect(listener.getsockname())
        messages = iter([b'committed-effect', b''])
        monkeypatch.setattr(stream.socket, 'socket', RoutedSocket)
        monkeypatch.setattr(stream.os, 'read', lambda descriptor, size: next(messages))
        monkeypatch.setattr(stream.os, 'write', lambda descriptor, data: replies.append(bytes(data)))
        monkeypatch.setattr(stream.signal, 'alarm', lambda seconds: None)
        monkeypatch.setattr(stream.time, 'time', lambda: 150)
        assert stream.main(['40212', '200']) == 0
        worker.join(timeout=3)
        assert not worker.is_alive()
        assert effects == [b'committed-effect'] and len(connections) == 1 and replies == []
