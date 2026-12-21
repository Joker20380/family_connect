"""Extended service outage/alert/recovery/rotation tests, no application RPC producer."""
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
import os
from pathlib import Path
import sys
import subprocess
import time

sys.path.insert(0, '/code')
from scripts import server_relay_service as relay
from scripts import server_relay_lifecycle_v1 as lifecycle
spec = importlib.util.spec_from_file_location('fixture', '/code/tests/fixtures/server_relay_runtime.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
ROOT, UNIT = fixture.ROOT, fixture.UNIT


def endpoint():
    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers['Content-Length'])
            assert 0 < length < 8192
            raw = self.rfile.read(length)
            value = json.loads(raw)
            receipt = dict(event=value, sha256=hashlib.sha256(raw).hexdigest(), received_at_ns=time.time_ns())
            path = Path('/evidence')/('alert-delivery-'+value['event_id']+'.json')
            with path.open('x') as stream:
                json.dump(receipt, stream)
                stream.flush()
                os.fsync(stream.fileno())
            if self.path == '/lost':
                self.close_connection = True
                return
            answer = json.dumps(dict(event_id=value['event_id'], sha256=receipt['sha256'])).encode()
            self.send_response(200)
            self.send_header('Content-Length', str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)
        def log_message(self, *args):
            pass
    HTTPServer(('127.0.0.1', 18765), Receiver).serve_forever()


def wait(predicate, seconds=45):
    deadline = time.monotonic()+seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError('LIFECYCLE_WAIT_EXPIRED')


def admission(config):
    now = time.time()
    return dict(scope='ISOLATED_NOT_PRODUCTION_ADMISSION', operation=config['operation'], issued_at=now,
        expires_at=now+30, unit=UNIT, expected=lifecycle.observe(UNIT)['properties'],
        config=fixture.binding(ROOT/'config.json'), grant=fixture.binding(ROOT/'authorized_keys'),
        public_key=fixture.binding(ROOT/'key.pub', (ROOT/'key.pub').stat().st_mode & 0o777), source_address='127.0.0.1',
        unit_file=fixture.binding('/etc/systemd/system/'+UNIT),
        unit_dropins=[fixture.binding('/etc/systemd/system/'+UNIT+'.d/alert.conf')])


def main():
    if sys.argv[1:] == ['--endpoint']:
        return endpoint()
    os.umask(0o077)
    fixture.setup()
    config = fixture.config(600)
    public = ' '.join((ROOT/'key.pub').read_text().split()[:2])
    fixture.write(ROOT/'authorized_keys', relay.ru_policy(config, '127.0.0.1', public,
        str(ROOT/'authorized_keys'))['authorized_key'])
    fixture.install(config)
    dropin = Path('/etc/systemd/system')/(UNIT+'.d')
    dropin.mkdir()
    fixture.write(dropin/'alert.conf', '[Unit]\nOnFailure=fc-relay-independent-alert.service\n')
    fixture.write('/etc/systemd/system/fc-relay-test-endpoint.service', '[Service]\nExecStart=/usr/bin/python3.14 '
        '/code/tests/fixtures/server_relay_lifecycle_runtime.py --endpoint\nRestart=no\n')
    fixture.write('/etc/systemd/system/fc-relay-independent-alert.service', '[Service]\nType=oneshot\n'
        'ExecStart=/usr/bin/python3.14 /code/scripts/server_relay_lifecycle_v1.py --unit '+UNIT+
        ' --operation '+config['operation']+' --endpoint http://127.0.0.1:18765/events --test-loopback\nRestart=no\n')
    fixture.control('daemon-reload')
    fixture.control('start', 'fc-relay-test-endpoint.service', UNIT)
    wait(lambda: fixture.connected(44012) and fixture.connected(44096))
    began = time.monotonic()
    fixture.run(['nft','-f','-'], input=b'table inet fc_lifecycle {\n chain outage {\n type filter hook output priority 10; policy accept;\n meta skuid 61020 ip daddr 127.0.0.1 tcp dport 2222 counter reject with tcp reset\n }\n}\n')
    wait(lambda: lifecycle.observe(UNIT)['properties']['ActiveState'] == 'failed' and
         lifecycle.observe(UNIT)['properties']['NRestarts'] == '3', seconds=85)
    wait(lambda: any(json.loads(path.read_bytes())['event']['observation']['properties']['ActiveState'] == 'failed'
                    for path in Path('/evidence').glob('alert-delivery-*.json')))
    stopped = lifecycle.observe(UNIT)
    assert stopped['properties']['MainPID'] == '0' and fixture.listener_absent()
    assert not lifecycle.owned_processes(config['uid'])
    if stopped['properties']['ControlGroup']:
        group = Path('/sys/fs/cgroup')/stopped['properties']['ControlGroup'].lstrip('/')
        assert not (group/'cgroup.procs').exists() or not (group/'cgroup.procs').read_text().strip()
    fixture.save('outage', dict(seconds=time.monotonic()-began, state=stopped, application_rpc_submissions=0,
        listeners_absent=True, children_absent=True, restart_policy='3/300,10s unchanged'))
    fixture.save('outage-network', dict(rules=fixture.run(['nft','list','table','inet','fc_lifecycle']).stdout.decode()))
    fixture.run(['nft','delete','table','inet','fc_lifecycle'])
    before_alerts = set(Path('/evidence').glob('alert-delivery-*.json'))
    try:
        lifecycle.alert(UNIT, config['operation'], 'http://127.0.0.1:18765/lost', test_loopback=True)
        raise AssertionError('LOST_ALERT_ACK_ACCEPTED')
    except __import__('http.client', fromlist=['RemoteDisconnected']).RemoteDisconnected:
        pass
    assert len(set(Path('/evidence').glob('alert-delivery-*.json'))-before_alerts) == 1
    fixture.save('alert-lost-ack', dict(outcome='UNKNOWN', deliveries=1, retry=False))
    base = admission(config)
    negative = {}
    for case in ('expiry', 'config', 'grant', 'custody', 'pins'):
        selected = copy.deepcopy(base)
        changed = None
        if case == 'expiry':
            selected['expires_at'] = time.time()-1
        else:
            changed = ROOT/({'config':'config.json','grant':'authorized_keys','custody':'key','pins':'known_hosts'}[case])
            raw, info = changed.read_bytes(), changed.stat()
            if case == 'custody':
                changed.chmod(0o444)
            else:
                changed.write_bytes(raw+b'\n')
        try:
            lifecycle.recover(UNIT, selected, ROOT/('refused-'+case+'.intent'))
            raise AssertionError('RECOVERY_NEGATIVE_ACCEPTED')
        except ValueError as error:
            negative[case] = str(error)
        finally:
            if changed:
                changed.write_bytes(raw)
                changed.chmod(info.st_mode & 0o777)
        assert lifecycle.observe(UNIT)['properties'] == base['expected']
        assert not (ROOT/('refused-'+case+'.intent')).exists()
    fixture.save('recovery-negatives', negative)
    result = lifecycle.recover(UNIT, admission(config), ROOT/'recover.intent')
    wait(lambda: fixture.connected(44012) and fixture.connected(44096))
    fixture.save('recovery', dict(dispatch=result, independent=lifecycle.observe(UNIT), unchanged_expiry=config['expires_at'],
        application_rpc_submissions=0))
    old_invocation = lifecycle.observe(UNIT)['properties']['InvocationID']
    old_grant = (ROOT/'authorized_keys').read_bytes()
    fixture.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',str(ROOT/'rotated-key')])
    fixture.write(ROOT/'rotated-key', (ROOT/'rotated-key').read_bytes(), 0o440, 61020)
    rotated = copy.deepcopy(config)
    rotated['operation'] += '-rotation'
    rotated['files']['key'] = fixture.binding(ROOT/'rotated-key', 0o440, 61020)
    rotated['routes']['NL1']['listen_port'] = 44112
    rotated['routes']['NL2']['listen_port'] = 44196
    public = ' '.join((ROOT/'rotated-key.pub').read_text().split()[:2])
    grant = relay.ru_policy(rotated, '127.0.0.1', public, str(ROOT/'authorized_keys'))
    sshd = (ROOT/'sshd_config').read_text()
    sshd = sshd.replace('PermitListen 127.0.0.1:44012 127.0.0.1:44096',
        'PermitListen 127.0.0.1:44012 127.0.0.1:44096 127.0.0.1:44112 127.0.0.1:44196')
    fixture.write(ROOT/'sshd_config', sshd)
    fixture.run(['/usr/sbin/sshd','-t','-f',str(ROOT/'sshd_config')])
    fixture.write(ROOT/'authorized_keys', old_grant+grant['authorized_key'].encode())
    fixture.control('kill','--kill-whom=main','--signal=HUP','fc-relay-fixture-sshd.service')
    raw = json.dumps(rotated, sort_keys=True)
    fixture.write(ROOT/'rotated.json', raw)
    fixture.write('/etc/systemd/system/fc-relay-rotated.service', relay.unit(rotated,str(ROOT/'rotated.json'),relay.digest(raw.encode())))
    fixture.control('daemon-reload')
    overlap = time.monotonic()
    fixture.control('start','fc-relay-rotated.service')
    wait(lambda: fixture.connected(44112) and fixture.connected(44196))
    assert lifecycle.observe(UNIT)['properties']['InvocationID'] == old_invocation
    fixture.write(ROOT/'authorized_keys', grant['authorized_key'])
    fixture.control('stop', UNIT)
    wait(fixture.listener_absent)
    assert lifecycle.observe(UNIT)['properties']['MainPID'] == '0'
    assert fixture.connected(44112) and fixture.connected(44196)
    fixture.save('rotation', dict(old_grant_sha256=relay.digest(old_grant), new_grant_sha256=relay.digest(grant['authorized_key'].encode()),
        overlap_seconds=time.monotonic()-overlap, old_session_stopped=True, old_listeners_absent=True,
        new_route_readback=True, application_rpc_submissions=0, lost_ack_policy='UNKNOWN_READBACK_NO_REPLAY'))
    fixture.control('stop','fc-relay-rotated.service','fc-relay-test-endpoint.service')
    assert lifecycle.observe('fc-relay-rotated.service')['properties']['MainPID'] == '0'
    fixture.save('lifecycle-final',dict(result='ISOLATED_PASS', production_acceptance=False, reboot=False,
        real_alert_delivery='own HTTP test endpoint only; production recipient/TLS admission pending'))


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(json.dumps(dict(exit=error.returncode, stderr=error.stderr.decode(errors='replace')[:8192])), flush=True)
        raise
