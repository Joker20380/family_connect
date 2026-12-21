"""Bounded out-of-band observation and explicit transport-only recovery, never RPC retry."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import time
from urllib.parse import urlsplit

if __package__:
    from . import server_relay_service as relay
else:
    import server_relay_service as relay


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def observe(unit):
    require(re.fullmatch(r'fc-[a-z0-9-]+\.service', unit), 'UNIT_SCOPE')
    result = subprocess.run(['systemctl', 'show', unit, '--property=Id,ActiveState,SubState,Result,MainPID,NRestarts,InvocationID,ControlGroup,FragmentPath,DropInPaths,Restart,RestartUSec,StartLimitIntervalUSec,StartLimitBurst,ExecMainStatus,User,Group,ExecStart'],
        check=True, capture_output=True, timeout=5)
    fields = dict(line.split('=', 1) for line in result.stdout.decode().splitlines())
    require(fields['Id'] == unit, 'UNIT_IDENTITY')
    return dict(observed_at_ns=time.time_ns(), properties=fields)


def alert(unit, operation, endpoint, *, test_loopback=False):
    require(re.fullmatch(r'[a-z0-9-]{16,96}', operation), 'OPERATION')
    target = urlsplit(endpoint)
    require(not target.username and not target.password and not target.fragment and not target.query, 'ALERT_TARGET')
    if test_loopback:
        require(target.scheme == 'http' and target.hostname == '127.0.0.1', 'TEST_ENDPOINT_ONLY')
        connection = http.client.HTTPConnection(target.hostname, target.port, timeout=5)
    else:
        require(target.scheme == 'https' and target.hostname is not None, 'TLS_REQUIRED')
        connection = http.client.HTTPSConnection(target.hostname, target.port, timeout=5, context=ssl.create_default_context())
    event = dict(schema='fc-server-relay-alert-v1', operation=operation, unit=unit, observation=observe(unit),
                 event_id=os.urandom(16).hex(), application_rpc_replayed=False)
    raw = json.dumps(event, sort_keys=True, separators=(',', ':')).encode()
    try:
        connection.request('POST', target.path or '/', raw, {'Content-Type': 'application/json'})
        response = connection.getresponse()
        acknowledgement = json.loads(response.read(4097))
        require(response.status == 200 and acknowledgement == dict(event_id=event['event_id'],
            sha256=hashlib.sha256(raw).hexdigest()), 'ALERT_ACK_UNKNOWN')
    finally:
        connection.close()
    return dict(result='ALERT_ACKNOWLEDGED', event_id=event['event_id'], sha256=hashlib.sha256(raw).hexdigest(),
                observation=event['observation'])


def owned_processes(uid):
    require(type(uid) is int and uid > 0, 'PROCESS_UID')
    found = []
    for path in Path('/proc').glob('[0-9]*/status'):
        try:
            fields = dict(line.split(':', 1) for line in path.read_text().splitlines())
            if uid in [int(value) for value in fields['Uid'].split()]:
                found.append(int(path.parent.name))
        except FileNotFoundError:
            continue
    return sorted(found)


def recover(unit, admission, intent_path):
    require(set(admission) == {'scope', 'operation', 'issued_at', 'expires_at', 'unit', 'expected',
        'config', 'grant', 'public_key', 'source_address', 'unit_file', 'unit_dropins'}, 'RECOVERY_SCHEMA')
    require(admission['scope'] == 'ISOLATED_NOT_PRODUCTION_ADMISSION', 'RECOVERY_PRODUCTION_NOT_ADMITTED')
    require(os.geteuid() == 0, 'RECOVERY_UID')
    require(admission['unit'] == unit and 0 < admission['expires_at']-admission['issued_at'] <= 30 and
            admission['issued_at'] <= time.time() < admission['expires_at'], 'RECOVERY_WINDOW')
    before = observe(unit)['properties']
    require(before == admission['expected'] and before['MainPID'] == '0' and before['ActiveState'] == 'failed' and
            before['SubState'] == 'failed' and before['Result'] in ('start-limit-hit', 'exit-code') and
            before['NRestarts'] == '3' and before['ExecMainStatus'] == '255' and
            before['Restart'] == 'on-failure' and before['RestartUSec'] == '10s' and
            before['StartLimitBurst'] == '3' and before['StartLimitIntervalUSec'] == '5min', 'RECOVERY_PRESTATE')
    config = json.loads(relay.checked_file(admission['config']))
    require(config['operation'] == admission['operation'], 'RECOVERY_OPERATION')
    relay.validate(config, time.time())
    for binding in config['files'].values():
        relay.checked_file(binding)
    expected_unit = relay.unit(config, admission['config']['path'], admission['config']['sha256'])
    require(relay.checked_file(admission['unit_file']).decode() == expected_unit, 'RECOVERY_UNIT')
    expected_exec = next(line.removeprefix('ExecStart=') for line in expected_unit.splitlines() if line.startswith('ExecStart='))
    actual_exec = re.findall(r'argv\[\]=(.*?)\s*; ignore_errors=', before['ExecStart'])
    require(actual_exec == [expected_exec], 'RECOVERY_EFFECTIVE_EXEC')
    require(before['FragmentPath'] == admission['unit_file']['path'] and
            before['DropInPaths'].split() == [entry['path'] for entry in admission['unit_dropins']], 'RECOVERY_UNIT_ORIGIN')
    for entry in admission['unit_dropins']:
        require(re.fullmatch(r'\[Unit\]\nOnFailure=fc-[a-z0-9-]+\.service\n',
                            relay.checked_file(entry).decode()), 'RECOVERY_DROPIN_SCOPE')
    require(before['User'] == str(config['uid']) and before['Group'] == str(config['gid']), 'RECOVERY_UNIT_IDENTITY')
    public = relay.checked_file(admission['public_key']).decode().split()
    expected_grant = relay.ru_policy(config, admission['source_address'], ' '.join(public[:2]), admission['grant']['path'])
    require(relay.checked_file(admission['grant']).decode() == expected_grant['authorized_key'], 'RECOVERY_GRANT')
    require(not owned_processes(config['uid']), 'RECOVERY_OWNED_PROCESSES')
    if before['ControlGroup']:
        group = Path('/sys/fs/cgroup') / before['ControlGroup'].lstrip('/')
        require(not (group/'cgroup.procs').exists() or not (group/'cgroup.procs').read_text().strip(), 'RECOVERY_CHILDREN')
    require(observe(unit)['properties'] == before and time.time() < admission['expires_at'], 'RECOVERY_CHANGED')
    intent_path = relay.absolute(str(intent_path))
    parent = intent_path.parent.stat()
    require(parent.st_uid == 0 and not parent.st_mode & 0o022, 'RECOVERY_INTENT_CUSTODY')
    descriptor = os.open(intent_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(json.dumps(dict(admission=admission, outcome='UNKNOWN', replay='FORBIDDEN'), sort_keys=True).encode())
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(intent_path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    require(time.time() < min(admission['expires_at'],config['expires_at']), 'RECOVERY_EXPIRED_AFTER_INTENT')
    subprocess.run(['systemctl', 'reset-failed', unit], check=True, timeout=5)
    require(time.time() < min(admission['expires_at'],config['expires_at']), 'RECOVERY_EXPIRED_BEFORE_START')
    subprocess.run(['systemctl', 'start', unit], check=True, timeout=10)
    return dict(result='START_DISPATCHED_REQUIRES_INDEPENDENT_READBACK', observation=observe(unit))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--unit', required=True)
    parser.add_argument('--operation', required=True)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--test-loopback', action='store_true')
    args = parser.parse_args()
    print(json.dumps(alert(args.unit, args.operation, args.endpoint, test_loopback=args.test_loopback), sort_keys=True))


if __name__ == '__main__':
    main()
