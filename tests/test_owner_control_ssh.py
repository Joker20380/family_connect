import copy
import hashlib
import os

import pytest

from scripts import owner_control_ssh as adapter


@pytest.fixture
def route(monkeypatch):
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: b'')
    monkeypatch.setattr(adapter, 'checked_socket', lambda binding: None)
    arguments = ['-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                 '-o', 'ConnectTimeout=8', '-o', 'IdentitiesOnly=yes', '-i', '/key',
                 '-o', 'UserKnownHostsFile=/pins', 'family-restricted@185.10.158.212', 'restricted-sync']
    config = dict(schema=1, issued_at=100, expires_at=200, ssh={'path': '/run/family-connect-ssh-original'},
                  proxy={'path': '/var/lib/fc-profile-control/owner-control-test/owner_control_stream.py'},
                  bindings=[{'path': '/usr/bin/python3.14'}],
                  routes=[dict(argv=arguments, uid=0, files=[],
                               socket={'path': '/run/fc-mesh-owner-control-20261202/nl1.sock', 'gid': 982})])
    return config, arguments


def test_exact_route_preserves_real_target_pins_and_forced_command(route):
    config, arguments = route
    result = adapter.command(config, arguments, 0, 150)
    assert result[-len(arguments):] == arguments
    assert result[:5] == ['/run/family-connect-ssh-original', '-F', '/dev/null', '-o', 'ConnectionAttempts=1']
    assert ('ProxyCommand=/usr/bin/python3.14 -I -S /var/lib/fc-profile-control/owner-control-test/owner_control_stream.py '
            '/run/fc-mesh-owner-control-20261202/nl1.sock 200') in result


@pytest.mark.parametrize('now', [99, 200, 201])
def test_lease_fails_closed(route, now):
    with pytest.raises(ValueError, match='LEASE'):
        adapter.command(*route, 0, now)


def test_day_window_retains_absolute_expiry_and_upper_bound(route):
    config, arguments = route
    config['expires_at'] = config['issued_at'] + 86400
    assert adapter.command(config, arguments, 0, config['expires_at'] - 1)
    with pytest.raises(ValueError, match='LEASE'):
        adapter.command(config, arguments, 0, config['expires_at'])
    config['expires_at'] += 1
    with pytest.raises(ValueError, match='LEASE'):
        adapter.command(config, arguments, 0, config['issued_at'])


@pytest.mark.parametrize('suffix', [['-p', '2222'], ['-o', 'StrictHostKeyChecking=no'], ['shell']])
def test_unlisted_arguments_refused_before_network(route, suffix):
    config, arguments = route
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(config, arguments + suffix, 0, 150)


def test_wrong_uid_and_duplicate_route_refuse(route):
    config, arguments = route
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(config, arguments, 65534, 150)
    config['routes'].append(copy.deepcopy(config['routes'][0]))
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(config, arguments, 0, 150)


def test_changed_dependency_and_missing_socket_refuse(route, monkeypatch):
    config, arguments = route
    def refuse(binding):
        raise ValueError('FILE_CHANGED')
    monkeypatch.setattr(adapter, 'checked_file', refuse)
    with pytest.raises(ValueError, match='FILE_CHANGED'):
        adapter.command(config, arguments, 0, 150)
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: b'')
    monkeypatch.setattr(adapter, 'checked_socket', lambda binding: (_ for _ in ()).throw(FileNotFoundError()))
    with pytest.raises(FileNotFoundError):
        adapter.command(config, arguments, 0, 150)


def test_pin_bytes_mode_and_symlink_checked(tmp_path):
    path = tmp_path / 'pins'
    path.write_bytes(b'host key\n')
    path.chmod(0o600)
    binding = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   uid=os.geteuid(), gid=os.getegid(), mode=0o600)
    assert adapter.checked_file(binding) == b'host key\n'
    path.write_bytes(b'other key\n')
    with pytest.raises(ValueError, match='FILE_CHANGED'):
        adapter.checked_file(binding)
    path.chmod(0o666)
    with pytest.raises(ValueError, match='FILE_TYPE_MODE'):
        adapter.checked_file(binding)
    link = tmp_path / 'link'
    link.symlink_to(path)
    with pytest.raises(ValueError, match='FILE_TYPE_MODE'):
        adapter.checked_file(dict(binding, path=str(link)))


def test_exec_once_preserves_lost_response_without_retry(route, monkeypatch):
    config, arguments = route
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: __import__('json').dumps(config).encode())
    monkeypatch.setattr(adapter.time, 'time', lambda: 150)
    monkeypatch.setattr(adapter.os, 'geteuid', lambda: 0)
    calls = []
    def exec_once(path, values):
        calls.append((path, values))
        raise ConnectionError('response lost after dispatch')
    monkeypatch.setattr(adapter.os, 'execv', exec_once)
    with pytest.raises(ConnectionError):
        adapter.main(['--config', '/config', '--sha256', 'digest', '--', *arguments])
    assert len(calls) == 1


@pytest.mark.parametrize('arguments', [[], ['--help'], ['--sha256', 'hash', '--config', '/config', '--'],
                                    ['--config', '/config', '--sha256', 'hash', 'shell']])
def test_fixed_cli_rejects_malformed_arguments_before_access(arguments, monkeypatch):
    monkeypatch.setattr(adapter, 'checked_file', lambda binding: pytest.fail('must not read'))
    assert adapter.main(arguments) == 255
