import copy
import base64
import json

import pytest

from scripts import server_relay_service as relay


def configuration(now=1000000):
    value = dict(schema=relay.SCHEMA, operation='relay-fixture-20261221',
        issued_at=now, expires_at=now+28*86400, uid=61020, gid=61020,
        ru=dict(address='127.0.0.1', port=2222, account='fc-relay-test'),
        routes={role: dict(address='127.0.0.1', port=22, listen_port=port)
                for role, port in (('NL1', 44012), ('NL2', 44096))},
        lifecycle=dict(rotation_owner='operator-test', alert_route='independent-test',
                       alert_at=now+21*86400, overlap_seconds=86400), files={})
    for name in ('ssh', 'key', 'known_hosts', 'python', 'launcher'):
        value['files'][name] = dict(path='/opt/relay/'+name, sha256='a'*64, uid=0,
            gid=61020 if name == 'key' else 0,
            mode=0o440 if name == 'key' else 0o755 if name in ('ssh', 'python') else 0o644)
    return value


def test_exact_transport_only_argv_and_login_independent_service():
    config = configuration()
    relay.validate(config, 1000001)
    command = relay.command(config)
    assert command[-1] == 'fc-relay-test@127.0.0.1'
    assert command.count('-R') == 2
    assert 'IdentityAgent=none' in command and 'ForwardAgent=no' in command
    assert '-NT' in command and 'ControlPath=none' in command
    assert '-F' in command and '/dev/null' in command
    assert not any('restricted-sync' in item or 'acquire' in item for item in command)
    unit = relay.unit(config, '/opt/relay/config.json', 'b'*64)
    for expected in ('WantedBy=multi-user.target', 'User=61020', 'RestartPreventExitStatus=78',
                     'KillMode=control-group', 'ProtectSystem=strict', 'ProtectHome=yes',
                     'UnsetEnvironment=SSH_AUTH_SOCK', 'StartLimitBurst=3', '--sha256 '+ 'b'*64):
        assert expected in unit
    assert 'RuntimeMaxSec=' not in unit
    assert 'ExecStartPre=' not in unit


@pytest.mark.parametrize('now', [999999, 1000000+28*86400])
def test_original_window_survives_restart(now):
    with pytest.raises(ValueError, match='LEASE'):
        relay.validate(configuration(), now)


@pytest.mark.parametrize('path,value', [
    (('schema',), 'other'), (('operation',), 'bad\nExecStart=/bin/sh'),
    (('uid',), 0), (('gid',), True), (('expires_at',), 1000000+32*86400),
    (('ru', 'account'), 'root'), (('ru', 'address'), 'localhost'),
    (('ru', 'port'), True), (('routes', 'NL2', 'listen_port'), 44012),
    (('routes', 'NL2', 'address'), '127.0.0.1;sh'),
    (('files', 'key', 'uid'), 61020), (('files', 'key', 'mode'), 0o644),
    (('files', 'key', 'path'), '/opt/../key'), (('files', 'ssh', 'sha256'), 'bad'),
    (('lifecycle', 'alert_at'), 1000000+27*86400),
    (('lifecycle', 'overlap_seconds'), 86401),
    (('lifecycle', 'rotation_owner'), ''),
])
def test_refuse_changed_scope_identity_endpoint_and_lifecycle(path, value):
    config = configuration()
    target = config
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        relay.validate(config, 1000001)


def test_no_arbitrary_rpc_or_environment_fields():
    for key in ('command', 'environment', 'agent', 'renewal'):
        config = configuration()
        config[key] = '/bin/true'
        with pytest.raises(ValueError, match='SCHEMA'):
            relay.validate(config, 1000001)
    config = configuration()
    config['routes']['NL3'] = copy.deepcopy(config['routes']['NL1'])
    with pytest.raises(ValueError, match='EXACT_ROLES'):
        relay.validate(config, 1000001)


@pytest.mark.parametrize('path', ['/tmp/config%u', '/tmp/config\nExecStart=sh', '/tmp/config x'])
def test_no_systemd_specifier_or_argument_injection(path):
    with pytest.raises(ValueError, match='PATH'):
        relay.unit(configuration(), path, 'b'*64)


def test_plain_json_cannot_claim_qualification():
    config = json.loads(json.dumps(configuration()))
    config['qualified'] = True
    with pytest.raises(ValueError, match='SCHEMA'):
        relay.validate(config, 1000001)


def test_exact_expiring_transport_policy_not_general_ssh_access():
    public = 'ssh-ed25519 '+base64.b64encode(b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20'+bytes(32)).decode()
    result = relay.ru_policy(configuration(), '127.0.0.1', public, '/opt/relay/authorized_keys')
    assert 'from="127.0.0.1"' in result['authorized_key']
    assert 'expiry-time=' in result['authorized_key']
    assert result['authorized_key'].count('permitlisten=') == 2
    assert 'AllowUsers fc-relay-test@127.0.0.1' in result['sshd_match']
    for value in ('MaxSessions 0', 'AllowTcpForwarding remote', 'AllowStreamLocalForwarding no',
                  'PermitOpen none', 'AllowAgentForwarding no', 'Match all'):
        assert value in result['sshd_match']
    with pytest.raises(ValueError):
        relay.ru_policy(configuration(), '127.0.0.1\nMatch all', public, '/opt/relay/authorized_keys')
    with pytest.raises(ValueError):
        relay.ru_policy(configuration(), '127.0.0.1', public+' injected', '/opt/relay/authorized_keys')
