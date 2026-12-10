"""Synthetic transport checks; no stand, listener, nginx or business operation."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import socket
import ssl
import struct
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


adapter = load('mesh_ru_tls_adapter_test', ROOT / 'scripts/mesh_ru_tls_adapter.py')
compat = load('mesh_ru_tls_adapter_fixture', ROOT / 'tests/fixtures/mesh_ru_tls_compat.py')


class Connection:
    def __init__(self, raw=b'', peer=None):
        self.raw, self.sent, self.timeouts = raw, b'', []
        self.peer = peer or (123, os.getuid(), os.getgid())
        self.fragments = 4096

    def recv(self, maximum):
        size = min(maximum, self.fragments)
        value, self.raw = self.raw[:size], self.raw[size:]
        return value

    def settimeout(self, value):
        self.timeouts.append(value)

    def sendall(self, value):
        self.sent += value

    def getsockopt(self, level, option, size):
        assert (level, option, size) == (socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        return struct.pack('3i', *self.peer)


def wire(route='/friends/challenge', body=b'{"signed":"unchanged"}', method='POST', extra=b''):
    return (method + ' ' + route + ' HTTP/1.1\r\nHost: old-origin.example\r\n').encode() + (
        b'Content-Type: application/json\r\nContent-Length: ' + str(len(body)).encode() + b'\r\n' + extra + b'\r\n' + body)


def parse(raw, fragments=4096):
    connection = Connection(raw)
    connection.fragments = fragments
    return adapter.request(adapter.Reader(connection, adapter.Deadline(2)), 16384)


@pytest.fixture
def config(tmp_path):
    return dict(schema='fc-ru-tls-adapter-v1', source_sha256='a' * 64,
                python=dict(path=str(Path(sys.executable).resolve()), sha256='b' * 64),
                ca=dict(path=str(tmp_path / 'ca.pem'), sha256='c' * 64),
                upstream=dict(ip='127.0.0.2', port=18444), socket=str(tmp_path / 'a.sock'),
                identity=dict(uid=os.getuid(), gid=os.getgid()), peer=dict(uid=os.getuid(), gid=os.getgid()),
                limits=dict(headers=16384, response=65536, seconds=2, workers=2))


def test_finite_routes_equal_actual_archive_contract():
    assert adapter.ROUTES == frozenset(compat.ROUTES)
    assert len(adapter.ROUTES) == 24 and adapter.LOAD_ROUTE == compat.LOAD_ROUTE
    assert adapter.LARGE_ROUTES == frozenset('/friends/notices/' + value for value in (
        'publish', 'device/publish', 'device/list', 'device/edit'))


@pytest.mark.parametrize('route', sorted(adapter.ROUTES))
def test_every_post_preserves_bytes_and_required_headers(route):
    body = b'{ "signed": "unchanged", "unicode": "\\u0410" }\n'
    method, actual_route, fields, actual = parse(wire(route, body, extra=b'Authorization: Bearer synthetic\r\nX-FC-Probe-ID: test\r\n'), 1)
    assert (method, actual_route, actual) == ('POST', route, body)
    assert fields['authorization'] == b'Bearer synthetic'
    assert fields['x-fc-probe-id'] == b'test'


def test_load_get_has_no_business_body():
    assert parse(wire(adapter.LOAD_ROUTE, b'', 'GET'))[3] == b''


@pytest.mark.parametrize('route', [
    '/v2/registration/complete', '/friends/unknown', '/friends/challenge/../activate',
    '/friends/challenge?x=1', '/friends/%63hallenge', '/friends/challenge#part',
    '/friends/challenge\\', '/status/server-load.json?cached=1', '//friends/challenge',
])
def test_outside_exact_routes_never_passes(route):
    with pytest.raises(adapter.Refused):
        parse(wire(route))


@pytest.mark.parametrize('method,route', [
    ('GET', '/friends/challenge'), ('PUT', '/friends/activate'),
    ('POST', adapter.LOAD_ROUTE), ('HEAD', adapter.LOAD_ROUTE),
])
def test_only_post_business_and_get_load(method, route):
    with pytest.raises(adapter.Refused, match='METHOD_NOT_ALLOWED'):
        parse(wire(route, method=method))


@pytest.mark.parametrize('extra', [
    b'Content-Length: 1\r\n', b'content-type: application/json\r\n',
    b'Transfer-Encoding: chunked\r\n', b'Expect: 100-continue\r\n',
    b'Upgrade: h2c\r\n', b'Connection: upgrade\r\n', b'X: a\nb\r\n',
    b'X: a\rb\r\n', b' X: folded\r\n', b'X: \x00\r\n', b'no-colon\r\n',
])
def test_ambiguous_framing_is_refused(extra):
    with pytest.raises(adapter.Refused):
        parse(wire(extra=extra))


@pytest.mark.parametrize('length', [b'-1', b'+1', b'01', b'1.0', b'1,1', b'1000000000', b''])
def test_noncanonical_length_refuses(length):
    with pytest.raises(adapter.Refused):
        adapter.content_length({'content-length': length}, 8192, required=True)


def test_body_bounds_match_archive_without_global_32k():
    assert len(parse(wire(body=b'x' * 8192))[3]) == 8192
    with pytest.raises(adapter.Refused, match='BODY_BOUND'):
        parse(wire(body=b'x' * 8193))
    for route in adapter.LARGE_ROUTES:
        assert len(parse(wire(route, b'x' * 32768))[3]) == 32768
        with pytest.raises(adapter.Refused, match='BODY_BOUND'):
            parse(wire(route, b'x' * 32769))


@pytest.mark.parametrize('raw', [wire()[:-1], wire() + wire(), wire().replace(b'application/json', b'text/plain'),
                              wire(adapter.LOAD_ROUTE, b'x', 'GET'), b'A' * 16384])
def test_truncation_pipeline_media_and_header_bounds(raw):
    with pytest.raises(adapter.Refused):
        parse(raw)


@pytest.mark.parametrize('changes', [
    {'schema': 'other'}, {'extra': True}, {'source_sha256': 'wrong'},
    {'upstream': {'ip': 'example.com', 'port': 443}},
    {'upstream': {'ip': '0.0.0.0', 'port': 443}},
    {'upstream': {'ip': '224.0.0.1', 'port': 443}},
    {'upstream': {'ip': 'fe80::1%lo', 'port': 443}},
    {'upstream': {'ip': '127.0.0.2', 'port': True}},
    {'upstream': {'ip': '127.0.0.2', 'port': 0}},
    {'identity': {'uid': True, 'gid': 0}}, {'peer': {'uid': -1, 'gid': 0}},
    {'socket': 'relative.sock'},
])
def test_plan_schema_refuses_unbound_or_non_numeric_inputs(config, changes):
    config.update(changes)
    with pytest.raises((ValueError, OSError)):
        adapter.validate(config)


@pytest.mark.parametrize('name,value', [('headers', 32769), ('headers', True), ('response', 4194305),
    ('response', 0), ('seconds', 11), ('seconds', float('nan')), ('seconds', float('inf')),
    ('seconds', True), ('workers', 0), ('workers', 9)])
def test_resource_bounds(config, name, value):
    config['limits'][name] = value
    with pytest.raises(adapter.Refused, match='BOUNDED_LIMITS'):
        adapter.validate(config)


def test_actual_numeric_ipv4_and_ipv6_configs(config, tmp_path):
    config['socket'] = str(tmp_path.parent / 'public.sock')
    adapter.validate(config)
    config['upstream']['ip'] = '::1'
    adapter.validate(config)


@pytest.fixture(scope='module')
def certificates(tmp_path_factory):
    root = tmp_path_factory.mktemp('adapter-tls')
    compat.certificates(root)
    return root


def handshake(root, name, host):
    client_context = adapter.tls_context((root / 'ca.pem').read_bytes())
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(root / (name + '.pem'), root / (name + '.key'))
    client_input, client_output, server_input, server_output = (ssl.MemoryBIO() for ignored in range(4))
    client = client_context.wrap_bio(client_input, client_output, server_hostname=host)
    server = server_context.wrap_bio(server_input, server_output, server_side=True)
    completed = set()
    for ignored in range(20):
        for label, connection in [('client', client), ('server', server)]:
            if label not in completed:
                try:
                    connection.do_handshake()
                    completed.add(label)
                except ssl.SSLWantReadError:
                    pass
        if client_output.pending:
            server_input.write(client_output.read())
        if server_output.pending:
            client_input.write(server_output.read())
        if len(completed) == 2:
            return client, server
    pytest.fail('bounded in-memory TLS handshake did not finish')


@pytest.mark.parametrize('name', ['correct-ip-san', 'consumed-response-lost'])
def test_actual_ssl_accepts_ip_san_without_common_name(certificates, name):
    client, server = handshake(certificates, name, '127.0.0.2')
    assert client.getpeercert()['subject'] == ()
    assert client.version() in ('TLSv1.2', 'TLSv1.3')


@pytest.mark.parametrize('name', ['wrong-ip-san', 'wrong-ip-deceptive-cn', 'dns-literal-not-ip-san',
                               'expired-ip-san', 'untrusted-ip-san'])
def test_actual_ssl_rejects_bad_ip_identity_before_http(certificates, name):
    with pytest.raises(ssl.SSLCertVerificationError):
        handshake(certificates, name, '127.0.0.2')


def test_tls_context_never_disables_peer_ip_or_strict_verification(certificates):
    context = adapter.tls_context((certificates / 'ca.pem').read_bytes())
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert not context.hostname_checks_common_name
    assert context.verify_flags & ssl.VERIFY_X509_STRICT
    assert context.minimum_version >= ssl.TLSVersion.TLSv1_2


def test_deadline_is_absolute_not_per_read(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(adapter.time, 'monotonic', lambda: clock[0])
    deadline = adapter.Deadline(2)
    clock[0] = 11.5
    assert deadline.remaining() == 0.5
    clock[0] = 12.0
    with pytest.raises(TimeoutError):
        deadline.remaining()


def test_wrong_unix_peer_is_refused_before_any_upstream(config, monkeypatch):
    connection = Connection(wire(), peer=(123, config['peer']['uid'] + 1, config['peer']['gid']))
    monkeypatch.setattr(adapter, 'forward', lambda *args: pytest.fail('foreign peer must not dispatch'))
    adapter.handle(connection, config, None)
    assert connection.sent.startswith(b'HTTP/1.1 403 ')


@pytest.mark.parametrize('error', [ConnectionResetError(), TimeoutError(), ssl.SSLError('public synthetic')])
def test_unknown_after_dispatch_is_never_retried_or_called_absent(config, monkeypatch, error):
    calls = []
    connection = Connection(wire())
    def forward(*arguments):
        calls.append(arguments)
        raise error
    monkeypatch.setattr(adapter, 'forward', forward)
    adapter.handle(connection, config, None)
    assert len(calls) == 1 and connection.sent.startswith(b'HTTP/1.1 502 ')
    payload = json.loads(connection.sent.split(b'\r\n\r\n', 1)[1])
    assert payload['completion'] == 'unknown' and payload['automatic_retry'] is False
    assert b'public synthetic' not in connection.sent


def test_success_does_not_transform_signed_response_or_leak_upstream_headers(config, monkeypatch):
    connection = Connection(wire())
    payload = b'{ "signed-response" : "\\u0410" }\n'
    monkeypatch.setattr(adapter, 'forward', lambda *args: (201, {'content-type': b'application/json',
                        'cache-control': b'no-store', 'x-private': b'not-for-client'}, payload))
    adapter.handle(connection, config, None)
    assert connection.sent.startswith(b'HTTP/1.1 201 ')
    assert connection.sent.split(b'\r\n\r\n', 1)[1] == payload
    assert b'x-private' not in connection.sent


@pytest.fixture
def forwarding(monkeypatch):
    calls = []
    class Transport(Connection):
        def __enter__(self):
            return self
        def __exit__(self, *args):
            calls.append(('closed',))
        def connect(self, address):
            calls.append(('connect', address))
    transport = Transport()
    secure = Transport(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n{}')
    def create(family, kind):
        calls.append(('socket', family, kind))
        return transport
    class Context:
        failure = None
        def wrap_socket(self, connection, *, server_hostname):
            assert connection is transport
            calls.append(('tls', server_hostname))
            if self.failure:
                raise self.failure
            return secure
    monkeypatch.setattr(adapter.socket, 'socket', create)
    return calls, secure, Context()


def test_forward_uses_numeric_tls_and_unchanged_signed_bytes_once(config, forwarding):
    calls, secure, context = forwarding
    body = b'{ "signature": "untouched" }\n'
    fields = {'content-type': b'application/json; charset=utf-8', 'authorization': b'Bearer synthetic',
              'x-fc-probe-id': b'public-probe', 'x-forwarded-for': b'discard', 'host': b'old-origin',
              'cookie': b'discard'}
    assert adapter.forward(config, context, 'POST', '/friends/notices/publish', fields, body, adapter.Deadline(2)) == (
        200, {'content-type': b'application/json', 'content-length': b'2'}, b'{}')
    assert calls[:3] == [('socket', socket.AF_INET, socket.SOCK_STREAM),
                          ('connect', ('127.0.0.2', 18444)), ('tls', '127.0.0.2')]
    assert secure.sent.split(b'\r\n\r\n', 1)[1] == body
    assert b'Host: 127.0.0.2:18444\r\n' in secure.sent
    assert b'authorization: Bearer synthetic\r\n' in secure.sent
    assert b'x-fc-probe-id: public-probe\r\n' in secure.sent
    assert b'discard' not in secure.sent and b'old-origin' not in secure.sent


def test_invalid_tls_sends_zero_http_and_never_tries_another_address(config, forwarding):
    calls, secure, context = forwarding
    context.failure = ssl.SSLCertVerificationError('synthetic bad identity')
    with pytest.raises(ssl.SSLCertVerificationError):
        adapter.forward(config, context, 'POST', '/friends/challenge', {}, b'{}', adapter.Deadline(2))
    assert secure.sent == b''
    assert len([item for item in calls if item[0] == 'connect']) == 1


def test_consumed_then_response_lost_never_reconnects(config, forwarding):
    calls, secure, context = forwarding
    secure.raw = b''
    with pytest.raises(adapter.Refused, match='TRUNCATED_HTTP'):
        adapter.forward(config, context, 'POST', '/friends/challenge', {}, b'{}', adapter.Deadline(2))
    assert secure.sent.endswith(b'\r\n\r\n{}')
    assert len([item for item in calls if item[0] == 'connect']) == 1


@pytest.mark.parametrize('reply', [b'HTTP/1.1 100 Continue\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 65537\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 1\r\nContent-Length: 1\r\n\r\nx',
    b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nx'])
def test_ambiguous_or_unbounded_upstream_response_is_not_replayed(config, forwarding, reply):
    calls, secure, context = forwarding
    secure.raw = reply
    with pytest.raises(adapter.Refused):
        adapter.forward(config, context, 'POST', '/friends/challenge', {}, b'{}', adapter.Deadline(2))
    assert len([item for item in calls if item[0] == 'connect']) == 1


def test_redirect_is_returned_without_following_it(config, forwarding):
    calls, secure, context = forwarding
    secure.raw = b'HTTP/1.1 302 Found\r\nLocation: https://untrusted.invalid/\r\nContent-Length: 0\r\n\r\n'
    status, fields, body = adapter.forward(config, context, 'GET', adapter.LOAD_ROUTE, {}, b'', adapter.Deadline(2))
    assert status == 302 and body == b''
    assert len([item for item in calls if item[0] == 'connect']) == 1
    assert b'untrusted.invalid' not in adapter.response(status, fields, body)


def test_pinned_input_binding_and_atime_only_change(tmp_path, monkeypatch):
    path = tmp_path / 'public.bin'
    path.write_bytes(b'public synthetic input')
    path.chmod(0o644)
    before = path.stat()
    path.read_bytes()
    assert adapter.stable(before) == adapter.stable(path.stat())
    monkeypatch.setattr(adapter, 'read', lambda value, maximum: Path(value).read_bytes())
    assert adapter.pinned(dict(path=str(path), sha256=adapter.digest(path.read_bytes())), 100) == path.read_bytes()
    with pytest.raises(adapter.Refused, match='PIN_CHANGED'):
        adapter.pinned(dict(path=str(path), sha256='0' * 64), 100)


def test_python_proxy_mode_keeps_exact_routes_nginx_ingress_and_no_retry():
    root = Path('/var/lib/fc-mesh-ru-compat/synthetic')
    for index in range(len(compat.CASES)):
        direct = compat.configuration(root, index)
        raw = compat.configuration(root, index, 'python-ip')
        assert b'proxy_pass https://127.0.0.2:' in direct
        assert b'proxy_ssl_verify on;' in direct
        assert b'proxy_ssl_verify off' not in direct + raw
        assert b'proxy_pass http://bounded_ip_adapter;' in raw
        assert b'upstream bounded_ip_adapter { server unix:' in raw
        assert b'ssl_certificate ' in raw and b'ssl_certificate_key ' in raw
        assert raw.count(b'proxy_next_upstream off;') == 7
        assert raw.count(b'location ') == 8
        assert b'/v2/' not in raw


def test_direct_negative_mode_is_not_promoted_by_python_implementation():
    body_sha256 = 'a' * 64
    assert not compat.case_verdict('correct-ip-san', [dict(status=502)], [], body_sha256)
    assert not compat.case_verdict('wrong-ip-deceptive-cn', [dict(status=200)], [dict(body_sha256=body_sha256)], body_sha256)


def test_source_has_no_api_imports_subprocess_retry_or_business_store():
    import ast
    tree = ast.parse((ROOT / 'scripts/mesh_ru_tls_adapter.py').read_text())
    imports = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imports.update(alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names)
    assert not any(name and name.startswith(('control', 'subprocess', 'http.client', 'urllib', 'requests', 'sqlite')) for name in imports)
