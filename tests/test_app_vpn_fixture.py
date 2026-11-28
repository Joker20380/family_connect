import datetime
import http.server
import importlib.util
import json
from pathlib import Path
import socket
import ssl
import subprocess
import threading
import struct

import pytest

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'pilot/android-app-vpn'/f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request_during_incomplete_handshake(tmp_path, server_type):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = datetime.datetime.now(datetime.timezone.utc)
    certificate = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
                   .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1))
                   .not_valid_after(now+datetime.timedelta(hours=1))
                   .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]), False).sign(key, hashes.SHA256()))
    cert_path, key_path = tmp_path/'certificate.pem', tmp_path/'key.pem'
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_path, key_path)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'DIRECT')

        def log_message(self, *args):
            pass

    server = server_type(('127.0.0.1', 0), Handler, context)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    blocked = socket.create_connection(server.server_address, timeout=1)
    try:
        client = ssl.create_default_context(cafile=str(cert_path))
        with socket.create_connection(server.server_address, timeout=1) as connection:
            with client.wrap_socket(connection, server_hostname='localhost') as secure:
                secure.sendall(b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n')
                with secure.makefile('rb') as response:
                    assert b'DIRECT' in response.read()
    finally:
        blocked.close()
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
    assert not worker.is_alive()


def test_incomplete_tls_handshake_does_not_block_other_probes(tmp_path):
    request_during_incomplete_handshake(tmp_path, load('fixture').RoutingHTTPServer)


def test_collect_retains_failed_probe_and_other_receipts(tmp_path, monkeypatch):
    module = load('run')
    results = iter([subprocess.CompletedProcess([], 0, '[{"ipv4_error":"SocketTimeoutException"}]', ''),
                    subprocess.CompletedProcess([], 1, '', 'missing'),
                    subprocess.CompletedProcess([], 0, '{"ok":true}', '')])
    monkeypatch.setattr(module.subprocess, 'run', lambda *args, **kwargs: next(results))
    assert module.collect_receipts(['adb'], tmp_path, ['routing', 'absent', 'catalog']) == ['absent']
    assert json.loads((tmp_path/'routing.json').read_text())[0]['ipv4_error'] == 'SocketTimeoutException'
    assert json.loads((tmp_path/'catalog.json').read_text()) == {'ok': True}


def test_ci_retains_per_app_setup_and_service_failure_evidence():
    workflow = (ROOT/'.github/workflows/clients.yml').read_text()
    for api in (35, 27, 28, 31):
        assert (f"bash -o pipefail -c 'python3 -u pilot/android-app-vpn/run.py --serial emulator-5554 "
                f'--out "$RUNNER_TEMP/app-vpn-api{api}" 2>&1 | tee "$RUNNER_TEMP/app-vpn-api{api}-harness.log"\'') in workflow
    upload = workflow.split('name: Save per-app routing receipts', 1)[1].split('      - name:', 1)[0]
    assert 'if: always()' in upload
    for path in ('app-vpn-api*-harness.log', 'app-vpn-api*/fixture.log',
                 'app-vpn-api*/fixture/awg.log', 'app-vpn-api*/fixture/xray.log',
                 'app-vpn-api*/fixture/traffic.json', 'app-vpn-api*/service.json'):
        assert '${{ runner.temp }}/'+path in upload
    fixture_paths = {line.strip() for line in upload.splitlines() if '/fixture/' in line}
    assert fixture_paths == {'${{ runner.temp }}/app-vpn-api*/fixture/'+name
                             for name in ('awg.log', 'xray.log', 'traffic.json')}
    for name in ('failure-*.log', 'failure-diagnostics.json', 'dns-*.json', 'dns-rule-counters.txt'):
        assert '${{ runner.temp }}/app-vpn-api*/' + name in upload


@pytest.mark.parametrize('tcp', [False, True])
@pytest.mark.parametrize('kind,expected', [(1, '198.18.0.1'), (28, 'fd79:fc::2')])
def test_controlled_direct_dns_uses_real_wire_and_distinct_answers(tcp, kind, expected):
    import ipaddress
    import socketserver
    module = load('fixture')
    name = 'a-b.routing.test'
    question = b''.join(bytes([len(label)]) + label.encode() for label in name.split('.')) + b'\0'
    query = b'\x12\x34\x01\x00\x00\x01' + b'\0' * 6 + question + struct.pack('!HH', kind, 1)
    server = (socketserver.ThreadingTCPServer if tcp else socketserver.ThreadingUDPServer)(('127.0.0.1', 0), module.RoutingDNS)
    server.ipv4, server.ipv6 = '198.18.0.1', 'fd79:fc::2'
    server.routing_only = True
    received = []
    recorded = threading.Event()
    def record(*entry):
        received.append(entry)
        recorded.set()
    server.record = record
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with socket.socket(type=socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as client:
            client.settimeout(2)
            client.connect(server.server_address)
            client.sendall(struct.pack('!H', len(query)) + query if tcp else query)
            if tcp:
                with client.makefile('rb') as stream:
                    size = struct.unpack('!H', stream.read(2))[0]
                    response = stream.read(size)
            else:
                response = client.recv(512)
        assert response[:4] == b'\x12\x34\x81\x80'
        assert response.endswith(ipaddress.ip_address(expected).packed)
        assert recorded.wait(1)
        assert received == [(name, kind)]
    finally:
        server.shutdown(); server.server_close(); worker.join(timeout=2)


def test_dns_scope_does_not_make_public_names_positive():
    query = b'\x12\x34\x01\x00\x00\x01' + b'\0' * 6 + b'\x07example\x03com\0\0\x01\0\x01'
    response, name, kind = load('fixture').dns_answer(query, '198.18.0.1', 'fd79:fc::2')
    assert response[3] & 15 == 3 and response[6:8] == b'\0\0'
    assert (name, kind) == ('example.com', 1)
    legacy, _, _ = load('fixture').dns_answer(query, '198.19.1.1', 'fd79:fc::1', routing_only=False)
    assert legacy[3] & 15 == 0 and legacy[6:8] == b'\0\x01'


def test_guest_dns_cleans_only_own_rules_and_restores_previous_policy(tmp_path, monkeypatch):
    module = load('run')
    calls, settings = [], {'value': 'hostname'}
    def command(*arguments):
        calls.append(arguments)
        if arguments[:2] == ('getprop', 'ro.kernel.qemu'): return '1'
        if arguments[:2] == ('id', '-u'): return '0'
        if arguments[:2] == ('settings', 'get'): return settings['value']
        if arguments[:2] == ('settings', 'put'): settings['value'] = arguments[-1]
        return ''
    monkeypatch.setattr(module.subprocess, 'run', lambda *args, **kwargs: None)
    gate = module.GuestDNS(['adb'], tmp_path)
    monkeypatch.setattr(gate, 'command', command)
    gate.start(); gate.close()
    assert settings['value'] == 'hostname'
    deleted = [entry for entry in calls if '-D' in entry]
    assert len(deleted) == 1 and deleted[0][-1] == 'FC_ROUTING_DNS'
    assert deleted[0][deleted[0].index('--hex-string') + 1] == '|07726f7574696e67047465737400|'
    targets = [entry for entry in calls if 'DNAT' in entry]
    assert len(targets) == 1 and targets[0][targets[0].index('-p') + 1] == 'udp'
    assert not json.loads((tmp_path/'dns-cleanup.json').read_text())['failures']


def test_guest_dns_quotes_wire_match_as_one_shell_argument(tmp_path, monkeypatch):
    import shlex
    module = load('run')
    calls = []
    monkeypatch.setattr(module.subprocess, 'check_output', lambda command, **kwargs: calls.append(command) or '')
    arguments = ('iptables', '--hex-string', '|07726f7574696e67047465737400|')
    module.GuestDNS(['adb', '-s', 'emulator-5554'], tmp_path).command(*arguments)
    assert calls[0][:4] == ['adb', '-s', 'emulator-5554', 'shell']
    assert shlex.split(calls[0][4]) == list(arguments)


def test_guest_dns_partial_setup_cleanup_is_fail_closed(tmp_path, monkeypatch):
    module = load('run')
    gate = module.GuestDNS(['adb'], tmp_path)
    gate.chain, gate.previous = True, 'null'
    calls = []
    def command(*arguments):
        calls.append(arguments)
        if '-X' in arguments: raise subprocess.CalledProcessError(1, arguments)
        return 'null'
    monkeypatch.setattr(gate, 'command', command)
    with pytest.raises(RuntimeError, match='DNS_FIXTURE_CLEANUP_FAILED'):
        gate.close()
    assert ('settings', 'delete', 'global', 'private_dns_mode') in calls
    assert json.loads((tmp_path/'dns-cleanup.json').read_text())['failures'] == ['CalledProcessError']
