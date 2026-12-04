import hashlib
import json
import os
from pathlib import Path

import pytest

from scripts import continuity_transport as transport


@pytest.fixture
def config(tmp_path):
    def binding(name):
        path = tmp_path / name
        path.write_text(name)
        path.chmod(0o600)
        return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    uid=os.geteuid(), gid=os.getegid(), mode=0o600)
    return dict(schema=1, role='owner', issued_at=100, expires_at=200, ports=[48212, 48196],
                ssh=binding('ssh'), key=binding('key'), pins=binding('pins'),
                host='root@185.251.89.19', ssh_port=22,
                targets=['185.10.158.212:22', '185.10.158.196:22'],
                guard='/guard.py', guard_config='/guard.json', guard_sha256='a' * 64,
                interpreter='/usr/bin/python3.14')


def test_transport_only_has_no_application_action(config):
    command = transport.owner_command(config, 'a' * 32)
    assert 'ConnectionAttempts=1' in command
    assert 'StrictHostKeyChecking=yes' in command
    assert 'IdentitiesOnly=yes' in command
    assert command.count('-R') == 2
    assert '127.0.0.1:48212:185.10.158.212:22' in command
    assert '127.0.0.1:48196:185.10.158.196:22' in command
    assert 'register' not in command and 'restricted-sync' not in command
    assert command[-1].startswith('exec /usr/bin/python3.14 -I -S /guard.py ')


@pytest.mark.parametrize('now', [99, 200, 201])
def test_absolute_window_fails_closed(config, tmp_path, now):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(config))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match='WINDOW_CLOSED'):
        transport.read_config(path, digest, now)


def test_day_window_retains_absolute_expiry(config, tmp_path):
    config['expires_at'] = config['issued_at'] + 86400
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(config))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert transport.read_config(path, digest, config['expires_at'] - 1) == config
    with pytest.raises(ValueError, match='WINDOW_CLOSED'):
        transport.read_config(path, digest, config['expires_at'])


@pytest.mark.parametrize('change', [dict(expires_at=86501), dict(issued_at=True),
                                    dict(ports=[22, 23]), dict(ports=[48212, 48212])])
def test_invalid_contract_refused(config, tmp_path, change):
    config.update(change)
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError):
        transport.read_config(path, hashlib.sha256(path.read_bytes()).hexdigest(), 150)


def test_pins_and_metadata_must_match(config):
    Path(config['pins']['path']).write_text('replacement')
    with pytest.raises(ValueError, match='FILE_CHANGED'):
        transport.owner_command(config, 'a' * 32)
    Path(config['key']['path']).chmod(0o666)
    with pytest.raises(ValueError, match='FILE_METADATA'):
        transport.owner_command(config, 'a' * 32)


@pytest.mark.parametrize('field,value', [('host', 'root@host;command'), ('ssh_port', 0),
                                        ('targets', ['host:22', '127.0.0.1:22'])])
def test_ssh_arguments_are_not_extended(config, field, value):
    config[field] = value
    with pytest.raises(ValueError):
        transport.owner_command(config, 'a' * 32)


@pytest.mark.parametrize('diagnostic,expected', [(b'', 255),
    (b'root@host: Permission denied (publickey).', 78),
    (b'Host key verification failed.', 78), (b'CONTINUITY_REFUSED:ValueError:PORTS', 78)])
def test_no_retry_within_attempt_or_rpc_replay(config, monkeypatch, diagnostic, expected):
    calls = []
    class Exited:
        stdin = open(os.devnull, 'wb')
        def poll(self):
            return 255
        def wait(self, timeout=None):
            return 255
    def start(arguments, **options):
        calls.append(arguments)
        options['stderr'].write(diagnostic)
        return Exited()
    monkeypatch.setattr(transport.subprocess, 'Popen', start)
    monkeypatch.setattr(transport.time, 'time', lambda: 150)
    assert transport.owner(config) == expected
    assert len(calls) == 1
    assert calls[0][-2] == config['host']


def test_expired_entry_never_spawns(config, tmp_path, monkeypatch):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(config))
    monkeypatch.setattr(transport.time, 'time', lambda: 201)
    monkeypatch.setattr(transport.subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('spawn'))
    assert transport.main(['--config', str(path), '--sha256',
                           hashlib.sha256(path.read_bytes()).hexdigest()]) == 78


def test_current_process_start_parses_spaces_in_comm():
    assert transport.process_start(os.getpid()).isdigit()


def test_watchdog_refuses_unrelated_parent_before_signal(tmp_path, monkeypatch):
    tmp_path.chmod(0o700)
    monkeypatch.setattr(transport.os, 'geteuid', lambda: 0)
    monkeypatch.setattr(transport, 'session', lambda ports: (_ for _ in ()).throw(
        ValueError('SESSION_NOT_FOUND')))
    monkeypatch.setattr(transport.os, 'pidfd_open', lambda *args: pytest.fail('signal unrelated'))
    if tmp_path.stat().st_uid != 0:
        pytest.skip('root metadata required')
    with pytest.raises(ValueError, match='SESSION_NOT_FOUND'):
        transport.watchdog(dict(schema=1, role='watchdog', issued_at=100, expires_at=200,
                                ports=[48212, 48196], audit=str(tmp_path)), 'a' * 32)


@pytest.mark.parametrize('chunks,reason', [([b'heart', b'beat\n', b''], 'HEARTBEAT_EOF'),
                                         ([b'anything\n'], 'HEARTBEAT_PROTOCOL')])
def test_watchdog_stream_framing_stops_only_bound_session(tmp_path, monkeypatch, chunks, reason):
    if os.geteuid() != 0:
        pytest.skip('root metadata required')
    tmp_path.chmod(0o700)
    signals = []
    descriptor = os.open('/dev/null', os.O_RDONLY)
    monkeypatch.setattr(transport, 'session', lambda ports: (12345, '123', {'socket:[9]'}))
    monkeypatch.setattr(transport, 'process_start', lambda pid: '123')
    monkeypatch.setattr(transport.os, 'pidfd_open', lambda pid: descriptor)
    monkeypatch.setattr(transport.signal, 'pidfd_send_signal', lambda *args: signals.append(args))
    monkeypatch.setattr(transport.select, 'select', lambda *args: ([0], [], []))
    monkeypatch.setattr(transport.os, 'read', lambda *args: chunks.pop(0))
    monkeypatch.setattr(transport.time, 'time', lambda: 150)
    config = dict(schema=1, role='watchdog', issued_at=100, expires_at=200,
                  ports=[48212, 48196], audit=str(tmp_path))
    assert transport.watchdog(config, 'a' * 32) == 0
    assert len(signals) == 1 and signals[0][0] == descriptor
    record = json.loads((tmp_path / ('a' * 32 + '-stop-intent.json')).read_text())
    assert record['pid'] == 12345 and record['reason'] == reason
