"""Finite, stateless UNIX-to-numeric-IP HTTPS compatibility transport.

No API imports, certificate issuance, persistent requests, retries, redirects or
fallbacks. Deployment/admission are deliberately outside this executable. The
root-owned config pins this source, the interpreter and the existing CA. Its
socket directory must be supplied by the service manager, not captured state.
Only the selected nginx worker credentials may connect. A failed response never
proves that an upstream write did not happen. Nothing here authorizes rollback.
"""

import argparse
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import signal
import socket
import ssl
import stat
import struct
import sys
import threading
import time


ROUTES = frozenset('/friends/' + suffix for suffix in (
    'challenge', 'activate', 'restricted-readiness', 'restricted-readiness/challenge',
    'restricted-readiness/ack-challenge', 'restricted-readiness/ack', 'configuration/ru',
    'configuration/nl', 'gateway-configuration/nl-amsterdam-1', 'gateway-configuration/nl-amsterdam-2',
    'chat/challenge', 'chat/register', 'referral/issue', 'referral/claim', 'device/status',
    'device/subscription', 'device/support', 'device/diagnostics', 'device/technical-metadata/v1',
    'notices/publish', 'notices/device/role', 'notices/device/publish', 'notices/device/list', 'notices/device/edit'))
LARGE_ROUTES = frozenset('/friends/' + suffix for suffix in (
    'notices/publish', 'notices/device/publish', 'notices/device/list', 'notices/device/edit'))
LOAD_ROUTE = '/status/server-load.json'
FORWARD_HEADERS = ('content-type', 'authorization', 'x-fc-probe-id')
TOKEN = re.compile(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+")


class Refused(ValueError):
    def __init__(self, code, status=400):
        super().__init__(code)
        self.code, self.status = code, status


def require(condition, code, status=400):
    if not condition:
        raise Refused(code, status)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stable(info):
    return tuple(getattr(info, name) for name in ('st_dev', 'st_ino', 'st_mode', 'st_uid',
                 'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def read(path, maximum):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve(strict=True), 'INPUT_PATH')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW), 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_uid == 0 and not before.st_mode & 0o022 and
                before.st_nlink == 1 and 0 < before.st_size <= maximum, 'INPUT_BINDING')
        raw = stream.read(maximum + 1)
        require(len(raw) == before.st_size and stable(before) == stable(os.fstat(stream.fileno())), 'INPUT_CHANGED')
    return raw


def pinned(binding, maximum):
    require(set(binding) == {'path', 'sha256'} and re.fullmatch('[a-f0-9]{64}', binding['sha256']), 'PIN_SCHEMA')
    raw = read(binding['path'], maximum)
    require(digest(raw) == binding['sha256'], 'PIN_CHANGED')
    return raw


def validate(config):
    require(set(config) == {'schema', 'source_sha256', 'python', 'ca', 'upstream', 'socket', 'identity', 'peer', 'limits'} and
            config['schema'] == 'fc-ru-tls-adapter-v1', 'CONFIG_SCHEMA')
    require(re.fullmatch('[a-f0-9]{64}', config['source_sha256']), 'SOURCE_PIN')
    for name in ('identity', 'peer'):
        require(set(config[name]) == {'uid', 'gid'} and all(type(value) is int and 0 <= value < 2**31
                for value in config[name].values()), 'IDENTITY_SCHEMA')
    upstream = config['upstream']
    require(set(upstream) == {'ip', 'port'} and type(upstream['port']) is int and
            1 <= upstream['port'] <= 65535, 'UPSTREAM_SCHEMA')
    address = ipaddress.ip_address(upstream['ip'])
    require(str(address) == upstream['ip'] and '%' not in upstream['ip'] and
            not address.is_unspecified and not address.is_multicast, 'NUMERIC_UPSTREAM_REQUIRED')
    path = Path(config['socket'])
    require(path.is_absolute() and len(os.fsencode(path)) <= 100 and path.name not in ('.', '..') and
            path.parent == path.parent.resolve(strict=True), 'SOCKET_PATH')
    limits = config['limits']
    require(set(limits) == {'headers', 'response', 'seconds', 'workers'} and
            type(limits['headers']) is int and 1024 <= limits['headers'] <= 32768 and
            type(limits['response']) is int and 8192 <= limits['response'] <= 4 * 1024 * 1024 and
            type(limits['seconds']) in (int, float) and math.isfinite(limits['seconds']) and
            1 <= limits['seconds'] <= 10 and type(limits['workers']) is int and
            1 <= limits['workers'] <= 8, 'BOUNDED_LIMITS')


def tls_context(ca):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    context.hostname_checks_common_name = False
    context.verify_flags |= ssl.VERIFY_X509_STRICT
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_verify_locations(cadata=ca.decode('ascii'))
    return context


def settings(path, checksum):
    config = json.loads(pinned(dict(path=str(path), sha256=checksum), 65536))
    validate(config)
    require(digest(read(Path(__file__).resolve(), 262144)) == config['source_sha256'], 'SOURCE_CHANGED')
    require(Path(config['python']['path']) == Path(sys.executable).resolve(), 'INTERPRETER_PATH')
    pinned(config['python'], 16 * 1024 * 1024)
    require(os.geteuid() == config['identity']['uid'] and os.getegid() == config['identity']['gid'], 'PROCESS_IDENTITY')
    parent = Path(config['socket']).parent.stat()
    require(stat.S_ISDIR(parent.st_mode) and parent.st_uid == config['identity']['uid'] and
            parent.st_gid == config['identity']['gid'] and parent.st_mode & 0o777 in (0o700, 0o750),
            'SOCKET_DIRECTORY_BINDING')
    return config, tls_context(pinned(config['ca'], 1024 * 1024))


class Deadline:
    def __init__(self, seconds):
        self.end = time.monotonic() + seconds

    def remaining(self):
        remaining = self.end - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('REQUEST_DEADLINE')
        return remaining


class Reader:
    def __init__(self, connection, deadline):
        self.connection, self.deadline, self.buffer = connection, deadline, b''

    def receive(self, size):
        self.connection.settimeout(self.deadline.remaining())
        value = self.connection.recv(size)
        require(bool(value), 'TRUNCATED_HTTP')
        return value

    def head(self, maximum):
        while b'\r\n\r\n' not in self.buffer:
            require(len(self.buffer) < maximum, 'HEADER_BOUND', 431)
            self.buffer += self.receive(min(4096, maximum - len(self.buffer)))
        raw, self.buffer = self.buffer.split(b'\r\n\r\n', 1)
        require(len(raw) + 4 <= maximum, 'HEADER_BOUND', 431)
        return raw

    def body(self, length):
        while len(self.buffer) < length:
            self.buffer += self.receive(min(65536, length - len(self.buffer)))
        require(len(self.buffer) == length, 'PIPELINING_OR_TRAILING_BYTES')
        value, self.buffer = self.buffer, b''
        return value


def headers(raw):
    lines = raw.split(b'\r\n')
    require(len(lines) <= 65 and all(b'\r' not in line and b'\n' not in line for line in lines), 'HEADER_LINES')
    output = {}
    for line in lines[1:]:
        require(b':' in line, 'HEADER_SYNTAX')
        name, value = line.split(b':', 1)
        require(TOKEN.fullmatch(name) and all(32 <= byte <= 126 or byte == 9 for byte in value), 'HEADER_SYNTAX')
        name = name.decode('ascii').lower()
        require(name not in output, 'DUPLICATE_HEADER')
        output[name] = value.strip(b' \t')
    require('transfer-encoding' not in output and 'expect' not in output and 'upgrade' not in output and
            output.get('connection', b'close').lower() in (b'close', b'keep-alive'), 'UNSUPPORTED_HTTP_FRAMING')
    return lines[0], output


def content_length(fields, maximum, *, required):
    raw = fields.get('content-length', b'0' if not required else b'')
    require(re.fullmatch(rb'0|[1-9][0-9]{0,8}', raw), 'CONTENT_LENGTH_REQUIRED')
    length = int(raw)
    require(length <= maximum, 'BODY_BOUND', 413)
    return length


def request(reader, maximum):
    line, fields = headers(reader.head(maximum))
    require(re.fullmatch(rb'[A-Z]+ /[\x21-\x7e]* HTTP/1\.[01]', line), 'REQUEST_LINE')
    method, route, version = line.decode('ascii').split(' ')
    require(not any(character in route for character in '?%#\\'), 'EXACT_ROUTE_REQUIRED')
    require(route in ROUTES or route == LOAD_ROUTE, 'ROUTE_NOT_ALLOWED', 404)
    require(method == ('GET' if route == LOAD_ROUTE else 'POST'), 'METHOD_NOT_ALLOWED', 405)
    require(bool(fields.get('host')), 'HOST_REQUIRED')
    length = content_length(fields, 32768 if route in LARGE_ROUTES else 8192, required=method == 'POST')
    if method == 'POST':
        require(length > 0 and fields.get('content-type', b'').split(b';', 1)[0].lower() == b'application/json',
                'JSON_BODY_REQUIRED', 415)
    else:
        require(length == 0, 'GET_BODY_FORBIDDEN')
    return method, route, fields, reader.body(length)


def send(connection, raw, deadline):
    connection.settimeout(deadline.remaining())
    connection.sendall(raw)
    deadline.remaining()


def forward(config, context, method, route, fields, body, deadline):
    address = ipaddress.ip_address(config['upstream']['ip'])
    authority = ('[' + str(address) + ']' if address.version == 6 else str(address)) + ':' + str(config['upstream']['port'])
    selected = b''.join(name.encode('ascii') + b': ' + fields[name] + b'\r\n' for name in FORWARD_HEADERS if name in fields)
    raw = (method + ' ' + route + ' HTTP/1.1\r\nHost: ' + authority + '\r\nConnection: close\r\nContent-Length: ' +
           str(len(body)) + '\r\n').encode('ascii') + selected + b'\r\n' + body
    family = socket.AF_INET if address.version == 4 else socket.AF_INET6
    with socket.socket(family, socket.SOCK_STREAM) as transport:
        transport.settimeout(deadline.remaining())
        transport.connect((str(address), config['upstream']['port']))
        transport.settimeout(deadline.remaining())
        with context.wrap_socket(transport, server_hostname=str(address)) as secure:
            deadline.remaining()
            send(secure, raw, deadline)
            reader = Reader(secure, deadline)
            line, response_headers = headers(reader.head(config['limits']['headers']))
            require(re.fullmatch(rb'HTTP/1\.[01] [2-5][0-9]{2}(?: [\x20-\x7e]*)?', line), 'UPSTREAM_STATUS')
            status = int(line.split(b' ')[1])
            length = content_length(response_headers, config['limits']['response'], required=True)
            payload = reader.body(length)
            deadline.remaining()
            return status, response_headers, payload


def response(status, fields, body):
    selected = b''.join(name.encode('ascii') + b': ' + fields[name] + b'\r\n'
                        for name in ('content-type', 'cache-control') if name in fields)
    return ('HTTP/1.1 ' + str(status) + ' Result\r\nConnection: close\r\nContent-Length: ' + str(len(body)) +
            '\r\n').encode('ascii') + selected + b'\r\n' + body


def handle(connection, config, context):
    deadline = Deadline(config['limits']['seconds'])
    dispatched = False
    try:
        process, uid, gid = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        require(process > 0 and (uid, gid) == (config['peer']['uid'], config['peer']['gid']), 'PEER_IDENTITY', 403)
        method, route, fields, body = request(Reader(connection, deadline), config['limits']['headers'])
        dispatched = True
        status, response_headers, payload = forward(config, context, method, route, fields, body, deadline)
        raw = response(status, response_headers, payload)
    except Exception as error:
        status = error.status if isinstance(error, Refused) and not dispatched else 502
        payload = b'{"error":"request_refused"}' if not dispatched else (
            b'{"error":"upstream_unavailable","completion":"unknown","automatic_retry":false}')
        raw = response(status, {'content-type': b'application/json', 'cache-control': b'no-store'}, payload)
    try:
        send(connection, raw, deadline)
    except (OSError, TimeoutError):
        pass


def serve(config, context, checksum, stop):
    path = Path(config['socket'])
    require(not path.exists() and not path.is_symlink(), 'SOCKET_ALREADY_EXISTS')
    slots = threading.BoundedSemaphore(config['limits']['workers'])
    workers, lock = set(), threading.Lock()
    bound = None

    def worker(connection):
        try:
            with connection:
                handle(connection, config, context)
        finally:
            with lock:
                workers.discard(threading.current_thread())
            slots.release()

    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(str(path))
            bound = path.stat()
            os.chmod(path, 0o660)
            listener.listen(16)
            listener.settimeout(0.1)
            print(json.dumps(dict(result='UNIX_READY_NOT_BUSINESS_ACCEPTANCE', pid=os.getpid(), config_sha256=checksum,
                  source_sha256=config['source_sha256'], python_sha256=config['python']['sha256'],
                  openssl=ssl.OPENSSL_VERSION, numeric_ip_verification=True, retry_permitted=False)), flush=True)
            while not stop.is_set():
                try:
                    connection, address = listener.accept()
                except TimeoutError:
                    continue
                if not slots.acquire(blocking=False):
                    connection.close()
                    continue
                thread = threading.Thread(target=worker, args=(connection,), daemon=False)
                with lock:
                    workers.add(thread)
                thread.start()
    finally:
        with lock:
            pending = tuple(workers)
        for thread in pending:
            thread.join(config['limits']['seconds'] + 1)
        if bound is not None and path.exists():
            current = path.lstat()
            require(stat.S_ISSOCK(current.st_mode) and (bound.st_dev, bound.st_ino) ==
                    (current.st_dev, current.st_ino), 'SOCKET_REPLACED')
            path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('action', choices=('check', 'serve'))
    arguments = parser.parse_args()
    try:
        config, context = settings(arguments.config, arguments.config_sha256)
        if arguments.action == 'check':
            print(json.dumps(dict(result='CONFIG_VALID_NO_CONNECTION', config_sha256=arguments.config_sha256)))
        else:
            stop = threading.Event()
            for number in (signal.SIGTERM, signal.SIGINT):
                signal.signal(number, lambda signum, frame: stop.set())
            serve(config, context, arguments.config_sha256, stop)
        return 0
    except Exception as error:
        print(json.dumps(dict(result='REFUSED', reason=error.code if isinstance(error, Refused) else
                              'BOUNDED_PRECONDITION_OR_OS_FAILURE', error_type=type(error).__name__,
                              retry_permitted=False)), flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
