"""Loopback-only XHTTP/TLS acceptance using a supplied Xray binary. No phone/TUN or live keys."""
import argparse
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import signal
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time

from clients.desktop.profile_config import tcp_config
from scripts.xhttp_gateway_config import direct_config, origin_config

PROFILE = dict(type='vless-xhttp-tls-v1', server='192.0.2.1', port=443,
    id='00000000-0000-4000-8000-000000000001', server_name='edge.example.com',
    path='/fc_test_only_path_1234/', mode='packet-up')
# Every supported HTTP tunnel variant: the original HTTP/2 packet-up contract, then
# HTTP/2 over TLS and HTTP/3 over QUIC with the core terminating TLS itself.
VARIANTS = (('vless-xhttp-tls-v1', 'packet-up'), ('vless-xhttp-h2-v1', 'stream-one'),
            ('vless-xhttp-h2-v1', 'packet-up'), ('vless-xhttp-h3-v1', 'stream-one'),
            ('vless-xhttp-h3-v1', 'packet-up'))


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


def run(*args, env=None):
    p = subprocess.run(args, capture_output=True, env=env, timeout=20)
    if p.returncode: raise RuntimeError('Lab subprocess failed: '+Path(args[0]).name)
    return p.stdout


@contextmanager
def process(binary, config, root, name, env, listen, datagram=False, capture=False):
    path = root/(name+'.json'); path.write_text(json.dumps(config)); path.chmod(0o600)
    run(str(binary), 'run', '-test', '-config', str(path), env=env)
    p = subprocess.Popen([str(binary), 'run', '-config', str(path)], env=env,
                         stdout=subprocess.PIPE if capture else subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic()+5
        while True:
            if p.poll() is not None: raise RuntimeError('Xray lab process exited')
            try:
                if datagram:
                    # A QUIC listener has no TCP port to poll: it is ready once a second
                    # bind of the same UDP port is refused by the kernel.
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                        probe.bind(('127.0.0.1', listen))
                    raise OSError('not listening yet')
                with socket.create_connection(('127.0.0.1', listen), timeout=.1): break
            except OSError as error:
                if datagram and error.errno == 98: break
                if time.monotonic() >= deadline: raise RuntimeError('Xray lab start timeout')
                time.sleep(.05)
        yield p
    finally:
        if p.poll() is None:
            p.terminate()
            try: p.wait(timeout=5)
            except subprocess.TimeoutExpired: p.kill(); p.wait(timeout=5)


def supplied(configs, label, profile):
    """A client configuration built by another implementation (the Windows client), for the same profile."""
    client = json.loads(json.dumps(configs[label]))
    outbound, = client['outbounds']
    target, = outbound['settings']['vnext']
    user, = target['users']
    stream = outbound['streamSettings']
    # It must describe this profile and nothing else: a different address, identity, name or
    # path would make the transfer below prove something about another configuration.
    if (target['address'], target['port'], user['id']) != (profile['server'], profile['port'], profile['id']) \
            or stream['network'] != 'xhttp' or stream['security'] != 'tls' or 'sockopt' not in stream \
            or stream['tlsSettings']['serverName'] != profile['server_name'] \
            or stream['xhttpSettings'] != {'host':profile['server_name'], 'path':profile['path'], 'mode':profile['mode']}:
        raise RuntimeError('Supplied client configuration does not describe the lab profile: '+label)
    return client


def check(binary, client_binary=None, client_configs=None):
    class Echo(BaseHTTPRequestHandler):
        def do_POST(self):
            data = self.rfile.read(int(self.headers['Content-Length']))
            response = data
            self.send_response(200); self.send_header('Content-Length', str(len(response)))
            self.end_headers(); self.wfile.write(response)
        def log_message(self, *args): pass
    echo = ThreadingHTTPServer(('127.0.0.1', 0), Echo)
    thread = threading.Thread(target=echo.serve_forever, daemon=True); thread.start()
    results = {}
    try:
        with tempfile.TemporaryDirectory(prefix='fc-xhttp-lab-') as folder:
            root = Path(folder)
            run('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                '-subj', '/CN=Family Connect disposable lab', '-keyout', str(root/'key.pem'),
                '-out', str(root/'cert.pem'), '-addext', 'subjectAltName=DNS:edge.example.com')
            (root/'key.pem').chmod(0o600)
            payload = b'Family Connect synthetic XHTTP traffic\n'*32768
            (root/'payload').write_bytes(payload)
            env = {**os.environ, 'SSL_CERT_FILE':str(root/'cert.pem')}
            certificate = {'certificateFile':str(root/'cert.pem'), 'keyFile':str(root/'key.pem')}
            for kind, mode in VARIANTS:
                label = kind.split('-')[2]+'/'+mode
                profile = {**PROFILE, 'type':kind, 'mode':mode}
                server_port, socks_port = port(), port()
                quic = kind == 'vless-xhttp-h3-v1'
                if kind == 'vless-xhttp-tls-v1':
                    server = origin_config(profile, server_port)
                    stream = server['inbounds'][0]['streamSettings']; stream['security'] = 'tls'
                    stream['tlsSettings'] = {'alpn':['h2'], 'certificates':[certificate]}
                else:
                    server = direct_config([{**profile, 'port':server_port}], listen='127.0.0.1')
                    server['inbounds'][0]['streamSettings']['tlsSettings']['certificates'] = [certificate]
                # Test-only overrides: isolated local echo destination allowed.
                server.pop('routing'); server['outbounds'] = [{'protocol':'freedom'}]
                with process(binary, server, root, 'origin', env, server_port, datagram=quic):
                    for case in ('valid', 'wrong-name', 'untrusted-cert', 'wrong-id', 'wrong-path'):
                        client = supplied(client_configs, label, profile) if client_configs else tcp_config(profile, 'fctcp12345678')
                        client['inbounds'] = [{'listen':'127.0.0.1','port':socks_port,
                            'protocol':'socks','settings':{'auth':'noauth','udp':False}}]
                        outbound = client['outbounds'][0]
                        target = outbound['settings']['vnext'][0]; target['address']='127.0.0.1'; target['port']=server_port
                        stream = outbound['streamSettings']; stream.pop('sockopt')
                        if case == 'wrong-name': stream['tlsSettings']['serverName']='wrong.example.com'
                        if case == 'wrong-id': target['users'][0]['id']='00000000-0000-4000-8000-000000000002'
                        if case == 'wrong-path': stream['xhttpSettings']['path']='/fc_other_test_path_1234/'
                        client_env = {**env, 'SSL_CERT_FILE':'/dev/null'} if case == 'untrusted-cert' else env
                        transfer = ['curl','--silent','--show-error','--fail','--max-time','6',
                            '--noproxy','', '--proxy',f'socks5h://127.0.0.1:{socks_port}',
                            '--data-binary','@'+str(root/'payload'),f'http://127.0.0.1:{echo.server_port}/echo']
                        with process(client_binary or binary, client, root, case, client_env, socks_port,
                                     capture=bool(client_binary) and case == 'valid') as running:
                            p = subprocess.run(transfer, capture_output=True, timeout=10)
                            if case == 'valid' and client_binary and p.returncode == 0 and p.stdout == payload:
                                # Android network change: the bridge closes every outer socket of the
                                # session; the same session must carry traffic again without a restart.
                                running.send_signal(signal.SIGUSR1)
                                closed = running.stdout.readline().decode().strip()
                                if not closed.startswith('Network change closed outer sockets: ') or int(closed.rsplit(' ', 1)[1]) < 1:
                                    raise RuntimeError('XHTTP acceptance failed: '+label+' network change closed nothing')
                                for attempt in range(1, 4):
                                    again = subprocess.run(transfer, capture_output=True, timeout=10)
                                    if again.returncode == 0 and again.stdout == payload: break
                                else: raise RuntimeError('XHTTP acceptance failed: '+label+' no recovery after network change')
                                results[label+' network-change recovered on attempt'] = attempt
                        success = p.returncode == 0 and p.stdout == payload
                        results[label+' '+case] = success if case == 'valid' else not success
                        if not results[label+' '+case]: raise RuntimeError('XHTTP acceptance failed: '+label+' '+case)
            results['payload_bytes_each_direction'] = len(payload)
            if client_configs: results['client_configurations'] = 'supplied'
            results['xray_sha256'] = hashlib.sha256(binary.read_bytes()).hexdigest()
    finally:
        echo.shutdown(); echo.server_close(); thread.join(timeout=2)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--xray', required=True, type=Path)
    parser.add_argument('--client-binary', type=Path, help='Optional host-built Android bridge test driver')
    parser.add_argument('--client-configs', type=Path, help='Optional JSON of client configurations per variant, built by '
                        'another implementation (Windows: clients/windows/Tests --windows-http-configs)')
    args = parser.parse_args()
    if args.client_binary and args.client_configs: parser.error('--client-binary renders its own configuration')
    configs = json.loads(args.client_configs.read_text(encoding='utf-8')) if args.client_configs else None
    if configs is not None and set(configs) != {kind.split('-')[2]+'/'+mode for kind, mode in VARIANTS}:
        parser.error('--client-configs must hold exactly the supported variants')
    print(json.dumps(check(args.xray.resolve(), args.client_binary.resolve() if args.client_binary else None, configs), indent=2))
