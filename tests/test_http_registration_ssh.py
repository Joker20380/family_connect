import copy
import json

import pytest

from scripts import http_registration_ssh as adapter


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setattr(adapter.binding, 'checked_file', lambda item: b'')
    monkeypatch.setattr(adapter.binding, 'checked_socket', lambda item: None)
    return dict(schema=1, purpose='http-registration-continuity', issued_at=100,
                stop_dispatch_at=170, expires_at=200, ssh={'path': adapter.ORIGINAL},
                proxy={'path': '/var/lib/fc-profile-control/owner-control-test/owner_control_stream.py'},
                bindings=[{'path': name} for name in [adapter.KEY, adapter.PINS, '/usr/bin/python3.14']],
                routes=[dict(host=host, argv=adapter.registration(host),
                             socket={'path': '/run/fc-mesh-owner-control-20261202/' + socket, 'gid': 982})
                        for host, socket in adapter.HOSTS.items()])


@pytest.mark.parametrize('host', list(adapter.HOSTS))
def test_exact_registration_preserves_target_key_pins_and_request(config, host):
    arguments = adapter.registration(host)
    command = adapter.command(config, arguments, 0, 150)
    assert command[-len(arguments):] == arguments
    assert command[:5] == [adapter.ORIGINAL, '-F', '/dev/null', '-o', 'ConnectionAttempts=1']
    assert adapter.HOSTS[host] in command[6]
    assert command[6].endswith(' 200')


@pytest.mark.parametrize('now', [99, 170, 199, 200, 201])
def test_registration_cannot_start_outside_dispatch_window(config, now):
    with pytest.raises(ValueError, match='WINDOW_CLOSED'):
        adapter.command(config, adapter.registration('185.10.158.212'), 0, now)


def test_day_window_preserves_dispatch_drain_margin_and_upper_bound(config):
    config['expires_at'] = config['issued_at'] + 86400
    config['stop_dispatch_at'] = config['expires_at'] - 30
    arguments = adapter.registration('185.10.158.212')
    assert adapter.command(config, arguments, 0, config['stop_dispatch_at'] - 1)
    for now in [config['stop_dispatch_at'], config['expires_at']]:
        with pytest.raises(ValueError, match='WINDOW_CLOSED'):
            adapter.command(config, arguments, 0, now)
    config['expires_at'] += 1
    config['stop_dispatch_at'] += 1
    with pytest.raises(ValueError, match='WINDOW_CLOSED'):
        adapter.command(config, arguments, 0, config['issued_at'])


@pytest.mark.parametrize('arguments', [
    ['-i', '/chat-key', 'root@185.10.158.212', 'chat-sync'],
    ['-i', '/paid-key', 'root@185.10.158.196', 'reconcile'],
    ['-N', 'root@185.10.158.212'],
])
def test_unselected_commands_unchanged_even_after_expiry(config, arguments):
    assert adapter.command(config, arguments, 0, 300) == [adapter.ORIGINAL, *arguments]


@pytest.mark.parametrize('change', ['key', 'pins', 'host', 'timeout', 'proxy', 'verb'])
def test_selected_command_cannot_fall_back_to_direct_ssh(config, change):
    arguments = adapter.registration('185.10.158.212')
    if change == 'key':
        arguments[1] = '/other-key'
    elif change == 'pins':
        arguments[-3] = 'UserKnownHostsFile=/other-pins'
    elif change == 'host':
        arguments[-2] = 'root@127.0.0.1'
    elif change == 'timeout':
        arguments[7] = 'ConnectTimeout=6'
    elif change == 'proxy':
        arguments += ['-o', 'ProxyCommand=unsafe']
    else:
        arguments[-1] = 'shell'
    with pytest.raises(ValueError, match='UNAPPROVED'):
        adapter.command(config, arguments, 0, 150)


@pytest.mark.parametrize('change', ['duplicate', 'missing', 'socket', 'uid', 'window', 'dependency'])
def test_configuration_contract_refuses_drift(config, change):
    uid = 0
    if change == 'duplicate':
        config['routes'][1] = copy.deepcopy(config['routes'][0])
    elif change == 'missing':
        config['routes'].pop()
    elif change == 'socket':
        config['routes'][0]['socket']['path'] = '/run/other.sock'
    elif change == 'uid':
        uid = 994
    elif change == 'window':
        config['stop_dispatch_at'] = 200
    else:
        config['bindings'].pop()
    with pytest.raises(ValueError):
        adapter.command(config, adapter.registration('185.10.158.212'), uid, 150)


def test_dependency_failure_does_not_dispatch(config, monkeypatch):
    def reject(item):
        raise ValueError('FILE_CHANGED')
    monkeypatch.setattr(adapter.binding, 'checked_file', reject)
    with pytest.raises(ValueError, match='FILE_CHANGED'):
        adapter.command(config, adapter.registration('185.10.158.212'), 0, 150)


def test_response_loss_has_one_exec_no_fallback_or_replay(config, monkeypatch):
    monkeypatch.setattr(adapter.binding, 'checked_file', lambda item: json.dumps(config).encode())
    monkeypatch.setattr(adapter.os, 'geteuid', lambda: 0)
    monkeypatch.setattr(adapter.time, 'time', lambda: 150)
    calls = []
    def lost_response(path, arguments):
        calls.append((path, arguments))
        raise ConnectionError('lost acknowledgement')
    monkeypatch.setattr(adapter.os, 'execv', lost_response)
    with pytest.raises(ConnectionError):
        adapter.main(['--config', '/config', '--sha256', 'pinned', '--',
                      *adapter.registration('185.10.158.212')])
    assert len(calls) == 1


@pytest.mark.parametrize('arguments', [[], ['--help'], ['--config', '/config', '--sha256', 'pin', 'shell']])
def test_malformed_cli_refuses_before_read(arguments, monkeypatch):
    monkeypatch.setattr(adapter.binding, 'checked_file', lambda item: pytest.fail('must not read'))
    assert adapter.main(arguments) == 255
