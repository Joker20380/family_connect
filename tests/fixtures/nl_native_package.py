"""Exercise the delivered worker in a disposable, loopback-only network namespace."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import ssl
import struct
import subprocess
import threading


def attribute(kind, raw):
    length = len(raw) + 4
    return struct.pack('HH', length, kind) + raw + b'\0' * (-length % 4)


def netlink(kind, flags, raw):
    with socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, socket.NETLINK_ROUTE) as channel:
        channel.settimeout(3)
        channel.bind((0, 0))
        channel.send(struct.pack('IHHII', len(raw) + 16, kind, flags | 5, 1, 0) + raw)
        reply = channel.recv(8192)
        assert struct.unpack_from('H', reply, 4)[0] == 2
        assert struct.unpack_from('i', reply, 16)[0] == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--cert', type=Path, required=True)
    parser.add_argument('--key', type=Path, required=True)
    parser.add_argument('--identity', type=Path, required=True)
    args = parser.parse_args()
    assert os.geteuid() == 0 and socket.if_nameindex() == [(1, 'lo')]
    binary = args.package / 'fc-mesh'
    manifest = json.loads((args.package / 'build.json').read_text())
    assert hashlib.sha256(binary.read_bytes()).hexdigest() == manifest['files']['fc-mesh']['sha256']
    version = json.loads(subprocess.check_output([binary, '--version'], timeout=5))
    assert version['source_manifest'] == manifest['source_digest']
    vector = json.loads(args.identity.read_text())
    assert vector['test_only'] is True
    link = struct.pack('BxHiII', 0, 0, 0, 1, 1)
    link += attribute(3, b'fcproof0\0') + attribute(18, attribute(1, b'dummy\0'))
    netlink(16, 0x600, link)
    index = socket.if_nametoindex('fcproof0')
    try:
        address = socket.inet_aton('185.10.158.212')
        netlink(20, 0x600, struct.pack('BBBBI', 2, 32, 0, 0, index) +
                attribute(1, address) + attribute(2, address))
        observed = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *unused):
                pass

            def do_POST(self):
                assert self.headers['Host'] == '185.10.158.212:8443'
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                assert body['public_identity'] == vector['public_identity_b64']
                assert body['wireguard_public_key'] == vector['wireguard_public_key']
                observed.append(self.path)
                self.send_response(403)
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'{}')

        server = ThreadingHTTPServer(('185.10.158.212', 8443), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.cert, args.key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            for mode in ('normal', 'materials'):
                command = dict(schema=1, id=1, action='fetch' if mode == 'normal' else 'refresh',
                               identity=vector['rns_private_b64'], wireguard_public=vector['wireguard_public_key'],
                               anchor=vector['anchor_b64'], underlying_index=index, budget_ms=3000)
                if mode == 'normal':
                    command.update(country='nl', wireguard_private=vector['wg_private_b64'])
                else:
                    command['attempt'] = dict(challenge_id='a' * 32, fetch_id='b' * 32)
                process = subprocess.Popen([binary, '--' + mode + '-stdio'], stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           env=os.environ | {'SSL_CERT_FILE': str(args.cert), 'SSL_CERT_DIR': '/nonexistent'})
                try:
                    raw = json.dumps(command).encode()
                    stdout, stderr = process.communicate(struct.pack('!I', len(raw)) + raw, timeout=8)
                    assert len(stdout) >= 4 and struct.unpack('!I', stdout[:4])[0] == len(stdout) - 4
                    reply = json.loads(stdout[4:])
                    assert process.returncode == 0 and not stderr and not reply['ok'], reply
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait(timeout=2)
            assert observed == ['/friends/challenge', '/friends/restricted-readiness/challenge'], observed
            print(json.dumps(dict(result='PASS', binary_sha256=manifest['files']['fc-mesh']['sha256'],
                                  source_digest=version['source_manifest'], observed=observed,
                                  synthetic_only=True, installed=False)))
        finally:
            server.shutdown()
            thread.join(3)
            server.server_close()
            assert not thread.is_alive()
    finally:
        netlink(17, 0, struct.pack('BxHiII', 0, 0, index, 0, 0))


if __name__ == '__main__':
    main()
