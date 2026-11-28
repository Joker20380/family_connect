"""Explicit disposable API35/NVIDIA candidate: real TLS, enrollment and metadata authentication."""
import argparse
import base64
import datetime
import hashlib
import http.server
import ipaddress
import json
import os
import queue
from pathlib import Path
import secrets
import ssl
import sqlite3
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from control.friends.access import Access, Rejected
from control.friends.referrals import RateLimited
from control.friends import technical_metadata as metadata
from tests.fixtures.basic_metadata_schema import migrate_disposable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--apk', type=Path, required=True)
    parser.add_argument('--tests', type=Path, required=True)
    parser.add_argument('--traffic-peer', type=Path)
    args = parser.parse_args()
    assert args.serial.startswith('emulator-') and args.serial[9:].isdigit()
    os.umask(0o077)
    args.out.mkdir(parents=True, exist_ok=False)
    adb = ['adb', '-s', args.serial]
    def run(*command, seconds=30):
        try:
            return subprocess.check_output(command, text=True, stderr=subprocess.STDOUT, timeout=seconds).strip()
        except subprocess.CalledProcessError as error:
            with (args.out / 'command-refusals.jsonl').open('a') as stream:
                stream.write(json.dumps(dict(command=list(command), status=error.returncode, output=error.output[:4096])) + '\n')
            raise
    assert run(*adb, 'shell', 'getprop', 'ro.kernel.qemu') == '1'
    assert run(*adb, 'shell', 'getprop', 'ro.build.version.sdk') == '35'
    renderer = run(*adb, 'shell', 'dumpsys', 'SurfaceFlinger')
    assert any('GLES:' in line and 'NVIDIA' in line and 'SwiftShader' not in line for line in renderer.splitlines())
    access = Access(args.out / 'access.sqlite')
    access.initialize()
    path = args.out / 'metadata.sqlite'
    migrate_disposable(path)
    invitation = access.invite()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'disposable-metadata')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(hours=2))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('185.251.89.19'))]), False)
            .sign(key, hashes.SHA256()))
    (args.out / 'key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    (args.out / 'cert.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    observations = []
    faults = []
    refusals = []
    fault = 'none'
    control_token = secrets.token_hex(32)
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *unused):
            pass
        def do_POST(self):
            nonlocal fault
            self.connection.settimeout(5)
            code = 200
            try:
                size = int(self.headers.get('Content-Length', '0'))
                assert 0 < size <= 8192
                value = json.loads(self.rfile.read(size))
                if self.path == '/fixture/fault' and args.traffic_peer:
                    assert value['token'] == control_token and value['mode'] in ('none', 'unavailable', 'rate', 'error')
                    fault = value['mode']
                    answer = dict(mode=fault)
                elif self.path == '/friends/challenge':
                    answer = access.challenge(**value)
                elif self.path == '/friends/activate':
                    answer = dict(device=access.complete(value, 'activate')['device'], status='active')
                elif self.path == '/friends/device/technical-metadata/v1':
                    if fault != 'none':
                        faults.append(dict(mode=fault, at=time.monotonic()))
                        if fault == 'unavailable':
                            self.close_connection = True
                            return
                        self.send_error(429 if fault == 'rate' else 500)
                        return
                    answer = metadata.request(access, path, value)
                    observations.append(dict(receipt=answer, rows=metadata.read_all(path, int(time.time()))))
                    disposition = 'revoke' if answer['consent'] == 'revoked' else 'sample'
                    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as source:
                        with sqlite3.connect(args.out / (disposition + '.sqlite')) as snapshot:
                            source.backup(snapshot)
                else:
                    raise ValueError('unsupported fixture route')
            except RateLimited:
                code, answer = 429, {}
            except Rejected:
                code, answer = 403, {}
                refusals.append(dict(route=self.path, category='AUTH_OR_FLOOR_REFUSED'))
            except Exception as error:
                code, answer = 400, {}
                observations.append(dict(refused=type(error).__name__, route=self.path))
            raw = json.dumps(answer).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(args.out / 'cert.pem', args.out / 'key.pem')
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    nonce = secrets.token_hex(16)
    chain = 'FC_META_' + nonce[:12]
    remote = '/data/local/tmp/fc-metadata-' + nonce + '.json'
    input_path = args.out / 'input.json'
    input_path.write_text(json.dumps(dict(ca=base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode(), invitation=invitation,
                                         traffic=bool(args.traffic_peer), control_token=control_token)))
    created, routed = False, False
    peer = None
    peer_log = None
    route = []
    try:
        run(*adb, 'root')
        run(*adb, 'wait-for-device')
        assert run(*adb, 'shell', 'id', '-u') == '0'
        if args.traffic_peer:
            direct = run(*adb, 'shell', 'ip', 'route', 'get', '185.251.89.19').split()
            interface = direct[direct.index('dev') + 1]
            assert interface in ('wlan0', 'eth0')
            route = ['-o', interface]
            profile = 'private_key='+'02'*32+'\nlisten_port=51821\njc=3\njmin=40\njmax=80\ns1=16\ns2=16\ns3=16\ns4=16\nh1=1\nh2=2\nh3=3\nh4=4\nheader_protection_key='+'03'*32+'\ncontent_padding_addition=0-32\nrandom_trailers=true\ndisable_cookies=false\ni1=<b 0x11223344><r 16>\npublic_key=a4e09292b651c278b9772c569f5fa9bb13d906b46ab68c9df9dc2b4409f8a209\nallowed_ip=10.78.0.4/32\nallowed_ip=fd78:92::4/128\n\n'
            peer_log = (args.out / 'vpn-peer.log').open('w')
            peer = subprocess.Popen([str(args.traffic_peer)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=peer_log, text=True)
            peer.stdin.write(json.dumps(dict(Config=profile, Certificate=str(args.out / 'cert.pem'), Key=str(args.out / 'key.pem'),
                                            Metadata='127.0.0.1:' + str(server.server_port))))
            peer.stdin.close()
            ready = queue.Queue()
            threading.Thread(target=lambda: ready.put(peer.stdout.readline()), daemon=True).start()
            assert ready.get(timeout=15).strip() == 'ready'
        run(*adb, 'shell', 'iptables', '-t', 'nat', '-N', chain)
        created = True
        run(*adb, 'shell', 'iptables', '-t', 'nat', '-A', chain, '-p', 'tcp', '-j', 'DNAT', '--to-destination', '10.0.2.2:' + str(server.server_port))
        run(*adb, 'shell', 'iptables', '-t', 'nat', '-I', 'OUTPUT', *route, '-d', '185.251.89.19', '-p', 'tcp', '--dport', '8443', '-j', chain)
        routed = True
        run(*adb, 'shell', 'iptables', '-t', 'nat', '-C', 'OUTPUT', *route, '-d', '185.251.89.19', '-p', 'tcp', '--dport', '8443', '-j', chain)
        for package in ('com.familyconnect.app.metadata.test', 'com.familyconnect.app.metadata'):
            run(*adb, 'uninstall', package)
        run(*adb, 'install', str(args.apk), seconds=60)
        run(*adb, 'install', str(args.tests), seconds=60)
        run(*adb, 'push', str(input_path), remote)
        run(*adb, 'shell', 'chmod', '644', remote)
        result = run(*adb, 'shell', 'am', 'instrument', '-w', '-e', 'class', 'com.familyconnect.app.BasicMetadataUploadRuntimeTest',
                     '-e', 'fc_metadata_input', remote, 'com.familyconnect.app.metadata.test/androidx.test.runner.AndroidJUnitRunner', seconds=90)
        (args.out / 'instrumentation.log').write_text(result)
        assert 'OK (1 test)' in result and 'FAILURES' not in result
        sample, revoke = observations
        assert sample['receipt']['consent'] == 'not_requested' and sample['receipt']['schema'] == 2
        assert revoke['receipt']['consent'] == 'revoked'
        row, = sample['rows']
        assert row['processing_mode'] == metadata.BASIC_MODE and row['policy_version'] == metadata.BASIC_POLICY
        assert set(row['observations']['profile']['values']) == {'os', 'os_version', 'app_version'}
        assert revoke['rows'][0]['observations'] == {}
        if args.traffic_peer:
            assert {row['mode'] for row in faults} == {'unavailable', 'rate', 'error'}
            assert refusals == [dict(route='/friends/device/technical-metadata/v1', category='AUTH_OR_FLOOR_REFUSED')]
            final, = metadata.read_all(path, int(time.time()))
            assert final['consent'] == 'revoked' and final['observations'] == {} and final['consent_epoch'] == 2
            traffic = run(*adb, 'shell', 'run-as', 'com.familyconnect.app.metadata', 'cat', 'files/metadata-traffic.json')
            (args.out / 'traffic.json').write_text(traffic)
            assert all(row['completed'] >= 6 and row['failed'] == 0 for row in json.loads(traffic))
        (args.out / 'result.json').write_text(json.dumps(dict(authenticated=True, sample_and_revoke=True, vpn_traffic=bool(args.traffic_peer),
            apk_sha256=hashlib.sha256(args.apk.read_bytes()).hexdigest(), tests_sha256=hashlib.sha256(args.tests.read_bytes()).hexdigest())))
        print('AUTHENTICATED_SAMPLE_AND_REVOKE_PASS; VPN_TRAFFIC=' + str(bool(args.traffic_peer)))
    finally:
        failing = sys.exc_info()[0] is not None
        (args.out / 'observations.json').write_text(json.dumps(observations))
        (args.out / 'faults.json').write_text(json.dumps(faults))
        (args.out / 'refusals.json').write_text(json.dumps(refusals))
        failures = []
        commands = [('am', 'force-stop', 'com.familyconnect.app.metadata')]
        if routed:
            commands.append(('iptables', '-t', 'nat', '-D', 'OUTPUT', *route, '-d', '185.251.89.19', '-p', 'tcp', '--dport', '8443', '-j', chain))
        if created:
            commands.extend([('iptables', '-t', 'nat', '-F', chain), ('iptables', '-t', 'nat', '-X', chain)])
        commands.append(('rm', '-f', remote))
        for command in commands:
            try:
                run(*adb, 'shell', *command)
            except Exception as error:
                failures.append(dict(action=command[0], category=type(error).__name__))
        server.shutdown()
        thread.join(5)
        server.server_close()
        if peer is not None:
            peer.terminate()
            try:
                peer.wait(timeout=5)
            except subprocess.TimeoutExpired:
                peer.kill()
                peer.wait(timeout=5)
        if peer_log is not None:
            peer_log.close()
        (args.out / 'cleanup.json').write_text(json.dumps(dict(failures=failures)))
        if failures and not failing:
            raise RuntimeError('DISPOSABLE_CLEANUP_REQUIRES_RECONCILIATION')


if __name__ == '__main__':
    main()
