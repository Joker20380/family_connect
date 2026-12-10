"""Main-operated, loopback-only RU nginx compatibility qualification.

No production changes, authority issuance, API dispatch, retry, or rollback
permission. The upstream is a byte recorder, NOT the successor API. An existing
successful successor-check issue receipt supplies the previously signed bytes.
Only a separate full native/backend acceptance may establish business continuity.

CLI: --plan PATH --plan-sha256 PIN run|status. The root-owned plan schema is
fc-ru-tls-compat-plan-v1: operation, source_sha256, created_at, expires_at (<=600s),
root (/var/lib/fc-mesh-ru-compat/OP), machine_id, boot_id, network_namespace,
readback {path,sha256}, capsule {inventory:{path,sha256},files:{remote:pin}},
api_archive pin, exchange {intent,receipt,request,response} pins. Explicit null
exchange permits TLS/route-only qualification using labelled public test bytes;
it NEVER establishes signed-existing-identity passthrough. A later separate plan
may bind an actual exchange; no incomplete intent is reused. The capsule
inventory is produced by mesh_ru_tls_capsule.py; no guessed loader or image.
Status never creates directories, certificates, processes or receipts. Repeating
run after an intent only observes; an incomplete run remains UNKNOWN.
Optional mode=python-ip and adapter={script:pin,python:pin} selects the separately
pinned UNIX adapter. Omitted mode remains direct nginx, including its negative
IP-SAN verdict. Each mode needs a NEW operation, never an old UNKNOWN intent.
"""

import argparse
import ast
import base64
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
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
import subprocess
import sys
import threading
import time
import zipfile


API_SHA256 = '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'
DEVICE_SHA256 = '38e29e640c913c1331164aa36fde0ca95b1d13ee057ae92c3d31ec7b993151d3'
READBACK_SHA256 = '8d6ce66fab1cee834907e4d2456ef376758c4ef693e2f52bc15294392b587770'
CONFIG_SHA256 = 'a8ffa2c3f5cf2a63ad6a7fc73aee07a77f9083ad89bf28521ed1dc81e9b1a427'
NGINX_SHA256 = 'b98d977f4936e1be05f2ecffb10143c232b24c286d66882952b105fdce08f083'
ELF_INVENTORY_SHA256 = 'f38d83b883b043e04a2b81696fa9f9c6cfb794146937f677aae25e44199de7a5'
EXPECTED_LIBRARIES = {
    '/usr/lib/libcrypto.so.3': 'b737ff6c1e585ba6be514d17c84e2d8347921558c13db2fdb5513578797d8413',
    '/usr/lib/libssl.so.3': '3bb7fa63a3d6fb71884976bcda01c2fb2cf4145774cfa480ee8a509103c7093a',
    '/usr/lib/libpcre2-8.so.0.16.0': 'c5e37308ec7231b700cebdcf2b49cc0572a4b4631e03da9921fc33e4bc970f6e',
    '/usr/lib/libz.so.1.3.2': 'a1e2c03dcdedba98a06a00cadfb67a0e0b1cd93986860ec0c5ce66e789c44e57',
}
LOCATIONS = (
    ('=', '/friends/device/technical-metadata/v1'),
    ('~', '^/friends/restricted-readiness(/(challenge|ack-challenge|ack))?$'),
    ('=', '/friends/device/diagnostics'),
    ('~', '^/friends/gateway-configuration/nl-amsterdam-(1|2)$'),
    ('=', '/friends/device/subscription'),
    ('~', '^/friends/(challenge|activate|configuration/(ru|nl)|chat/(challenge|register)|'
     'referral/(issue|claim)|device/(status|support)|notices/(publish|device/(role|publish|list|edit)))$'),
)
ROUTES = tuple('/friends/' + suffix for suffix in (
    'challenge', 'activate', 'restricted-readiness', 'restricted-readiness/challenge',
    'restricted-readiness/ack-challenge', 'restricted-readiness/ack', 'configuration/ru',
    'configuration/nl', 'gateway-configuration/nl-amsterdam-1', 'gateway-configuration/nl-amsterdam-2',
    'chat/challenge', 'chat/register', 'referral/issue', 'referral/claim', 'device/status',
    'device/subscription', 'device/support', 'device/diagnostics', 'device/technical-metadata/v1',
    'notices/publish', 'notices/device/role', 'notices/device/publish', 'notices/device/list', 'notices/device/edit'))
LOAD_ROUTE = '/status/server-load.json'
CASES = ('correct-ip-san', 'wrong-ip-san', 'wrong-ip-deceptive-cn', 'dns-literal-not-ip-san',
         'expired-ip-san', 'untrusted-ip-san', 'consumed-response-lost')
LIMIT = 16 * 1024 * 1024
BASE = Path('/var/lib/fc-mesh-ru-compat')


def require(condition, code):
    if not condition:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stable(info):
    return tuple(getattr(info, field) for field in ('st_dev', 'st_ino', 'st_mode', 'st_uid',
                 'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def read(path, maximum=LIMIT):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve(), 'INPUT_PATH')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_uid == 0 and not before.st_mode & 0o022 and
                before.st_nlink == 1 and before.st_size <= maximum, 'INPUT_BINDING')
        raw = stream.read(maximum + 1)
        require(len(raw) == before.st_size and stable(before) == stable(os.fstat(stream.fileno())), 'INPUT_CHANGED')
    return raw


def pinned(binding):
    require(set(binding) == {'path', 'sha256'} and re.fullmatch('[a-f0-9]{64}', binding['sha256']), 'PIN_SCHEMA')
    raw = read(binding['path'])
    require(digest(raw) == binding['sha256'], 'PIN_CHANGED')
    return raw


def load(path):
    return json.loads(read(path))


def synchronize(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save(path, value, mode=0o600):
    raw = value if isinstance(value, bytes) else canonical(value) + b'\n'
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    synchronize(path.parent)
    return digest(raw)


def directory(path):
    path.mkdir(mode=0o700)
    require(path == path.resolve(), 'OUTPUT_PATH')
    synchronize(path.parent)
    return path


class Budget:
    def __init__(self, expiry):
        self.expiry = expiry
        self.end = time.monotonic() + max(0, expiry - time.time())

    def remaining(self, maximum=10):
        value = min(self.expiry - time.time(), self.end - time.monotonic(), maximum)
        require(value > 0, 'DEADLINE')
        return value


def route_contract(readback):
    require(readback['status'] == 'CURRENT_DISK_AND_PROCESS_BINDINGS_OBSERVED_NOT_EFFECTIVE_CONFIG_PROOF' and
            len(readback['vhosts_8443']) == 1 and not readback['includes'] and
            len(readback['config_files']) == 1 and readback['config_files'][0]['sha256'] == CONFIG_SHA256,
            'INGRESS_GENERATION')
    locations = [node for node in readback['vhosts_8443'][0]['children'] if node['name'] == 'location']
    selected, preserved = [], []
    for location in locations:
        selector = tuple(location.get('args', ()))
        if selector in LOCATIONS or selector == ('=', LOAD_ROUTE):
            selected.append(location)
            directives = [node for node in location['children'] if node['name'] in ('proxy_pass', 'alias')]
            expected = ('alias', ['/etc/fc/server-load/snapshot.json']) if selector == ('=', LOAD_ROUTE) else (
                'proxy_pass', ['http://127.0.0.1:18086'])
            require(len(directives) == 1 and (directives[0]['name'], directives[0]['args']) == expected,
                    'SCOPED_UPSTREAM_CHANGED')
        else:
            preserved.append(location)
    require(len(locations) == 79 and len(selected) == 7 and len(preserved) == 72 and
            {tuple(node['args']) for node in selected} == set(LOCATIONS) | {('=', LOAD_ROUTE)}, 'LOCATION_COVERAGE')
    for route in ROUTES:
        matches = [selector for selector in LOCATIONS if
                   (route == selector[1] if selector[0] == '=' else re.fullmatch(selector[1], route))]
        require(len(matches) == 1, 'ROUTE_COVERAGE')
    legacy = [node for node in preserved if '/v2/' in ' '.join(node.get('args', []))]
    require(len(legacy) == 1 and any(node['name'] == 'proxy_pass' and
            node.get('args') == ['http://127.0.0.1:18082'] for node in legacy[0]['children']), 'LEGACY_V2_CHANGED')
    return dict(result='SCOPED_EDIT_CONTRACT_ONLY_NOT_PRODUCTION_CONFIG', friends_routes=list(ROUTES),
                friends_locations=[list(selector) for selector in LOCATIONS], load_route=LOAD_ROUTE,
                selected_sha256=digest(canonical(selected)), untouched_locations=72,
                untouched_locations_sha256=digest(canonical(preserved)), legacy_v2_sha256=digest(canonical(legacy[0])),
                source_config_sha256=CONFIG_SHA256, production_files_written=False,
                production_replacement_generated=False, loaded_config_proven=False)


def capsule_contract(capsule):
    require(capsule['inventory']['sha256'] == ELF_INVENTORY_SHA256, 'EXACT_ELF_INVENTORY')
    inventory = json.loads(pinned(capsule['inventory']))
    require(inventory['schema'] == 'fc-ru-nginx-elf-capsule-v1' and
            inventory['result'] == 'OBSERVED_NOT_EXECUTED', 'ELF_INVENTORY')
    files = inventory['files']
    require(5 <= len(files) <= 32 and set(files) == set(capsule['files']), 'ELF_CLOSURE')
    expected = dict(EXPECTED_LIBRARIES, **{'/usr/sbin/nginx': NGINX_SHA256})
    require(all(files.get(name, {}).get('sha256') == checksum for name, checksum in expected.items()), 'ELF_GENERATION')
    require(inventory['loader'] in files and files['/usr/sbin/nginx']['elf']['interpreter'] == inventory['interpreter'],
            'ELF_LOADER')
    require(len({Path(name).name for name in files}) == len(files), 'ELF_BASENAME_COLLISION')
    needed = {name for item in files.values() for name in item['elf']['needed']}
    require(set(inventory['aliases']) == needed and all(target in files for target in inventory['aliases'].values()),
            'ELF_ALIASES')
    total = 0
    for name, item in files.items():
        require(re.fullmatch(r'/(?:usr/)?(?:lib|sbin)/[A-Za-z0-9_./+-]+', name) and '..' not in Path(name).parts,
                'ELF_PATH')
        raw = pinned(capsule['files'][name])
        require(digest(raw) == item['sha256'] and len(raw) == item['bytes'], 'ELF_COPY_CHANGED')
        total += len(raw)
    require(total <= 64 * 1024 * 1024, 'ELF_CLOSURE_SIZE')
    for name, target in inventory['aliases'].items():
        require(re.fullmatch(r'[A-Za-z0-9_.+-]+', name), 'ELF_ALIAS_NAME')
        matches = [path for path in files if Path(path).name == name]
        require(not matches or matches == [target], 'ELF_ALIAS_COLLISION')
    return inventory


def make_plan(operation, copy_root, inventory_path, readback_path, api_archive, exchange=None, seconds=180,
              mode='direct', adapter=None):
    """Return a pinned plan in Main's allocated container; never write or execute."""
    def reference(path):
        path = Path(path).resolve()
        return dict(path=str(path), sha256=digest(read(path)))
    inventory = reference(inventory_path)
    require(inventory['sha256'] == ELF_INVENTORY_SHA256, 'EXACT_ELF_INVENTORY')
    files = json.loads(pinned(inventory))['files']
    created = time.time()
    value = dict(schema='fc-ru-tls-compat-plan-v1', operation=operation,
                 source_sha256=digest(read(Path(__file__).resolve())), created_at=created,
                 expires_at=created + seconds, root=str(BASE / operation),
                 machine_id=Path('/etc/machine-id').read_text().strip(),
                 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                 network_namespace=os.readlink('/proc/self/ns/net'),
                 readback=reference(readback_path), api_archive=reference(api_archive), exchange=exchange,
                 capsule=dict(inventory=inventory, files={name: reference(Path(copy_root) / 'rootfs' / name.lstrip('/'))
                                                         for name in files}))
    if mode != 'direct' or adapter is not None:
        value.update(mode=mode, adapter=adapter)
    validate_plan(value, digest(canonical(value)))
    capsule_contract(value['capsule'])
    require(value['api_archive']['sha256'] == API_SHA256 and value['readback']['sha256'] == READBACK_SHA256,
            'ACCEPTED_INPUT_PINS')
    return value


def signed_exchange(exchange, archive_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    values = {name: json.loads(pinned(exchange[name])) for name in ('intent', 'receipt', 'request', 'response')}
    intent, receipt, request, response = (values[name] for name in ('intent', 'receipt', 'request', 'response'))
    require(receipt['intent_sha256'] == exchange['intent']['sha256'] and
            receipt['value']['result'] == 'ACTUAL_HTTPS_SAME_IDENTITY_RETAINED' and
            receipt['effect_id'] == intent['effect_id'] and receipt['admission_sha256'] == intent['admission_sha256'],
            'EXISTING_IDENTITY_PROVENANCE')
    observations = receipt['value']['observations']
    require(len(observations) == 2 and observations[0] == observations[1], 'EXISTING_IDENTITY_COUNTERS')
    for name in ('request', 'response'):
        require(Path(exchange[name]['path']).parent == Path(exchange['receipt']['path']).parent and
                receipt['evidence'].get(Path(exchange[name]['path']).name) == exchange[name]['sha256'], 'EXCHANGE_RECEIPT')
    require(Path(exchange['intent']['path']).parent == Path(exchange['receipt']['path']).parent and
            Path(exchange['request']['path']).name.removesuffix('.request.json') ==
            Path(exchange['response']['path']).name.removesuffix('.response.json'), 'EXCHANGE_PAIR')
    require(request['method'] == 'POST' and request['route'] == '/friends/restricted-readiness' and
            response['status'] == 200 and intent['created_at'] <= request['at'] <= response['at'] <= receipt['at'] <=
            intent['expires_at'], 'ACCEPTED_EXCHANGE')
    actual_response = json.loads(base64.b64decode(response['raw_base64'], validate=True))
    require(actual_response['device'] == observations[0]['device'], 'ACCEPTED_DEVICE')
    proof = request['body']
    fields = {'schema_version', 'public_identity', 'wireguard_public_key', 'challenge', 'audience', 'transport', 'signature'}
    require(set(proof) == fields and type(proof['schema_version']) is int and proof['schema_version'] == 1 and
            proof['transport'] == 'wireguard' and proof['audience'] == 'family-connect/enrollment/v1', 'SIGNED_PROOF_SCHEMA')
    for field, size in [('public_identity', 64), ('wireguard_public_key', 32), ('challenge', 32), ('signature', 64)]:
        require(len(base64.b64decode(proof[field], validate=True)) == size, 'SIGNED_PROOF_ENCODING')
    with zipfile.ZipFile(archive_path) as archive:
        source = archive.read('device_identity/device.py')
    require(digest(source) == DEVICE_SHA256, 'ACCEPTED_SIGNATURE_SOURCE')
    domains = [ast.literal_eval(node.value) for node in ast.parse(source).body if isinstance(node, ast.Assign) and
               any(isinstance(target, ast.Name) and target.id == 'BINDING_DOMAIN' for target in node.targets)]
    require(len(domains) == 1 and isinstance(domains[0], bytes), 'ACCEPTED_SIGNATURE_DOMAIN')
    public = base64.b64decode(proof['public_identity'], validate=True)
    require(hashlib.sha256(public).digest()[:16].hex() == observations[0]['device'], 'EXISTING_DEVICE_REFERENCE')
    Ed25519PublicKey.from_public_bytes(public[32:]).verify(base64.b64decode(proof['signature']),
        domains[0] + canonical({key: value for key, value in proof.items() if key != 'signature'}))
    body = canonical(proof)
    require(len(body) <= 8192, 'REQUEST_BODY_BOUND')
    return body, dict(request_sha256=exchange['request']['sha256'], receipt_sha256=exchange['receipt']['sha256'],
                     body_sha256=digest(body), method='POST', route=request['route'],
                     signature_verified=True, original_sidecar_canonical_serialization=True,
                     challenge_replayed_to_business_api=False)


def validate_plan(plan, checksum):
    require(plan['schema'] == 'fc-ru-tls-compat-plan-v1' and
            re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', plan['operation']), 'PLAN_SCHEMA')
    require(all(type(plan[field]) in (int, float) and math.isfinite(plan[field]) for field in ('created_at', 'expires_at')) and
            0 < plan['expires_at'] - plan['created_at'] <= 600, 'PLAN_WINDOW')
    require(Path(plan['root']) == BASE / plan['operation'] and re.fullmatch('[a-f0-9]{64}', checksum), 'PLAN_ROOT')
    require(plan['source_sha256'] == digest(read(Path(__file__).resolve())), 'FIXTURE_SOURCE_PIN')
    mode = plan.get('mode', 'direct')
    require(mode in ('direct', 'python-ip'), 'PROXY_MODE')
    if mode == 'python-ip':
        require(set(plan['adapter']) == {'script', 'python'} and
                len(os.fsencode(Path(plan['root']) / 's6.sock')) <= 100, 'ADAPTER_BINDING')
        for item in plan['adapter'].values():
            pinned(item)
    else:
        require(plan.get('adapter') is None, 'DIRECT_MODE_HAS_NO_ADAPTER')
    return dict(operation=plan['operation'], plan_sha256=checksum, source_sha256=plan['source_sha256'],
                transport_mode=mode,
                production_qualified=False, old_writer_reopen_permitted=False,
                scope='EXACT_NGINX_SYNTHETIC_TLS_AND_RECORDED_SIGNED_BYTES_NOT_BUSINESS_ACCEPTANCE')


def status(plan, checksum):
    binding = validate_plan(plan, checksum)
    root = Path(plan['root'])
    if not (root / 'intent.json').exists():
        return dict(binding, result='NOT_ATTEMPTED', replay_permitted=False)
    intent_raw = read(root / 'intent.json')
    intent = json.loads(intent_raw)
    require(all(intent.get(key) == value for key, value in binding.items()), 'INTENT_BINDING')
    if not (root / 'result.json').exists():
        return dict(binding, result='UNKNOWN', replay_permitted=False,
                    intent_sha256=digest(intent_raw), observation_mode='READ_ONLY_NO_REPLAY')
    result = load(root / 'result.json')
    require(result['intent_sha256'] == digest(intent_raw) and all(result.get(key) == value for key, value in binding.items()),
            'RESULT_BINDING')
    for name, pin in result['evidence'].items():
        require(re.fullmatch('[a-zA-Z0-9_.+-]+(?:/[a-zA-Z0-9_.+-]+)*', name) and '..' not in Path(name).parts,
                'EVIDENCE_PATH')
        require(digest(read(root / name)) == pin, 'EVIDENCE_CHANGED')
    return dict(result, replay_permitted=False, observation_mode='READ_ONLY_NO_REPLAY')


def certificates(root):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'ISOLATED COMPAT TEST CA')])
    ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=5))
          .not_valid_after(now + timedelta(hours=1)).add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
          .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False,
              data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True,
              encipher_only=False, decipher_only=False), critical=True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
          .sign(ca_key, hashes.SHA256()))
    save(root / 'ca.pem', ca.public_bytes(serialization.Encoding.PEM))
    records = {}
    for name in ('ingress',) + CASES:
        key = ec.generate_private_key(ec.SECP256R1())
        wrong = name in ('wrong-ip-san', 'wrong-ip-deceptive-cn')
        address = '127.0.0.1' if name == 'ingress' else ('127.0.0.3' if wrong else '127.0.0.2')
        names = [x509.DNSName('127.0.0.2')] if name == 'dns-literal-not-ip-san' else [x509.IPAddress(ipaddress.ip_address(address))]
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, '127.0.0.2')]) if name == 'wrong-ip-deceptive-cn' else x509.Name([])
        signer = ec.generate_private_key(ec.SECP256R1()) if name == 'untrusted-ip-san' else ca_key
        expired = name == 'expired-ip-san'
        cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(ca_name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=5))
                .not_valid_after(now + timedelta(minutes=-1 if expired else 20))
                .add_extension(x509.SubjectAlternativeName(names), critical=True)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=False,
                    data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False,
                    encipher_only=False, decipher_only=False), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False)
                .sign(signer, hashes.SHA256()))
        save(root / (name + '.pem'), cert.public_bytes(serialization.Encoding.PEM))
        save(root / (name + '.key'), key.private_bytes(serialization.Encoding.PEM,
             serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        records[name] = dict(sha256=digest(cert.public_bytes(serialization.Encoding.DER)), common_name_present=bool(subject),
                             san_kind='DNS' if name == 'dns-literal-not-ip-san' else 'IP', san=address,
                             expired=expired, trusted=name != 'untrusted-ip-san')
    return records


def configuration(root, index, mode='direct'):
    tls = root / 'tls'
    folder = root / CASES[index]
    front_port, back_port = 18443 + index * 2, 18444 + index * 2
    verify = f'''proxy_pass https://127.0.0.2:{back_port};
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 2;
        proxy_ssl_trusted_certificate {tls}/ca.pem;
        proxy_ssl_name 127.0.0.2;
        proxy_ssl_server_name on;'''
    require(mode in ('direct', 'python-ip'), 'PROXY_MODE')
    if mode == 'python-ip':
        verify = 'proxy_pass http://bounded_ip_adapter;'
    common = verify + '''
        proxy_next_upstream off;
        proxy_next_upstream_tries 1;
        proxy_http_version 1.1;
        proxy_set_header Host 127.0.0.2;
        proxy_set_header Connection close;
        proxy_set_header X-Forwarded-For "";
        proxy_connect_timeout 2s;
        proxy_send_timeout 3s;
        proxy_read_timeout 3s;
        proxy_cache off;
        proxy_max_temp_file_size 0;
        proxy_request_buffering on;
        proxy_buffering off;'''
    locations = '\n'.join('location ' + ' '.join(selector) + ' {\n' +
                          'if ($request_method != POST) { return 405; }\n' + common + '\n}' for selector in LOCATIONS)
    upstream = ('upstream bounded_ip_adapter { server unix:' + str(root / ('s' + str(index) + '.sock')) + '; }'
                if mode == 'python-ip' else '')
    return f'''user root root;
daemon off;
master_process off;
pid {folder}/nginx.pid;
error_log {folder}/error.log warn;
events {{ worker_connections 64; }}
http {{
    {upstream}
    access_log off;
    client_max_body_size 8k;
    client_body_buffer_size 8k;
    client_body_timeout 3s;
    client_header_timeout 3s;
    send_timeout 3s;
    client_body_temp_path {folder}/body;
    proxy_temp_path {folder}/proxy;
    fastcgi_temp_path {folder}/fastcgi;
    uwsgi_temp_path {folder}/uwsgi;
    scgi_temp_path {folder}/scgi;
    server {{
        listen 127.0.0.1:{front_port} ssl;
        ssl_certificate {tls}/ingress.pem;
        ssl_certificate_key {tls}/ingress.key;
        if ($args != "") {{ return 400; }}
        {locations}
        location = {LOAD_ROUTE} {{
            if ($request_method != GET) {{ return 405; }}
            {common}
        }}
        location / {{ return 404; }}
    }}
}}
'''.encode()


class Recorder(HTTPServer):
    def __init__(self, root, index):
        self.records, self.failures, self.lost = [], [], CASES[index] == 'consumed-response-lost'
        self.folder = root / CASES[index]
        self.stop_event = threading.Event()
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.load_cert_chain(root / 'tls' / (CASES[index] + '.pem'), root / 'tls' / (CASES[index] + '.key'))
        super().__init__(('127.0.0.2', 18444 + index * 2), Handler)
        self.timeout = 0.1
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(4)
        try:
            return self.context.wrap_socket(connection, server_side=True), address
        except Exception as error:
            self.failures.append(type(error).__name__)
            connection.close()
            raise

    def handle_error(self, request, client_address):
        self.failures.append('HANDLER_FAILURE')

    def loop(self):
        while not self.stop_event.is_set():
            self.handle_request()

    def finish(self):
        self.stop_event.set()
        self.thread.join(5)
        self.server_close()
        require(not self.thread.is_alive(), 'RECORDER_NOT_DRAINED')


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, format, *args):
        pass

    def do_POST(self):
        self.consume()

    def do_GET(self):
        self.consume()

    def consume(self):
        require(len(self.server.records) < 32 and self.headers.get('Transfer-Encoding') is None, 'RECORDER_BOUND')
        length = int(self.headers.get('Content-Length', '0'))
        require(0 <= length <= 8192, 'RECORDER_BODY_BOUND')
        body = self.rfile.read(length)
        require(len(body) == length, 'RECORDER_TRUNCATED')
        record = dict(method=self.command, route=self.path, body_sha256=digest(body), bytes=len(body),
                      at=time.time(), body_base64=base64.b64encode(body).decode())
        save(self.server.folder / ('upstream-' + str(len(self.server.records)) + '.json'), record)
        self.server.records.append(record)
        self.close_connection = True
        if self.server.lost:
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        if self.path == LOAD_ROUTE:
            payload = canonical(dict(schema=1, gateways=dict(ru=dict(fixture=True), nl=dict(fixture=True)),
                                     nodes={name: dict(fixture=True) for name in ('nl-amsterdam-1', 'nl-amsterdam-2')},
                                     fixture='SYNTHETIC_ROUTE_BYTES_NOT_CURRENT_LOAD'))
        else:
            payload = body
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(payload)


def process_maps(pid, expected):
    raw = Path('/proc/' + str(pid) + '/maps').read_text()
    require(len(raw) < 131072, 'PROCESS_MAP_BOUND')
    mapped = set()
    for line in raw.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and 'x' in fields[1] and fields[5].startswith('/'):
            mapped.add(str(Path(fields[5]).resolve()))
    require(mapped == set(expected), 'EXECUTED_ELF_CLOSURE_MISMATCH')
    return {name: digest(read(name)) for name in sorted(mapped)}


def listening(pid, port):
    descriptors = Path('/proc/' + str(pid) + '/fd')
    sockets = set()
    for path in descriptors.iterdir():
        try:
            value = os.readlink(path)
        except FileNotFoundError:
            continue
        if value.startswith('socket:['):
            sockets.add(value[8:-1])
    rows = Path('/proc/' + str(pid) + '/net/tcp').read_text().splitlines()[1:]
    return any(row.split()[1] == '0100007F:' + format(port, '04X') and row.split()[3] == '0A' and
               row.split()[9] in sockets for row in rows)


def exchange_request(root, index, method, route, body, budget):
    connection = http.client.HTTPSConnection('127.0.0.1', 18443 + index * 2, timeout=budget.remaining(5),
                    context=ssl.create_default_context(cafile=root / 'tls/ca.pem'))
    try:
        connection.request(method, route, body=body, headers={'Content-Type': 'application/json', 'Connection': 'close'})
        response = connection.getresponse()
        raw = response.read(65537)
        require(len(raw) <= 65536, 'RESPONSE_BOUND')
        return dict(status=response.status, sha256=digest(raw), bytes=len(raw), at=time.time())
    finally:
        connection.close()


def case_verdict(name, requests, records, body_sha256):
    if name == 'correct-ip-san':
        expected = [('POST', route, body_sha256) for route in ROUTES] + [('GET', LOAD_ROUTE, digest(b''))]
        observed = [(item['method'], item['route'], item['body_sha256']) for item in records]
        return observed == expected and len(requests) == 28 and all(item['status'] == 200 for item in requests[:25]) and (
            all(item['sha256'] == body_sha256 for item in requests[:24]) and
            [item['status'] for item in requests[25:]] == [404, 405, 400])
    if name == 'consumed-response-lost':
        return len(requests) == 1 and requests[0]['status'] == 502 and len(records) == 1 and (
            records[0]['body_sha256'] == body_sha256 and records[0]['route'] == '/friends/restricted-readiness')
    return len(requests) == 1 and requests[0]['status'] == 502 and not records


def adapter_configuration(root, index, binding):
    return dict(schema='fc-ru-tls-adapter-v1', source_sha256=binding['script']['sha256'], python=binding['python'],
                ca=dict(path=str(root / 'tls/ca.pem'), sha256=digest(read(root / 'tls/ca.pem'))),
                upstream=dict(ip='127.0.0.2', port=18444 + index * 2), socket=str(root / ('s' + str(index) + '.sock')),
                identity=dict(uid=0, gid=0), peer=dict(uid=0, gid=0),
                limits=dict(headers=16384, response=65536, seconds=2, workers=2))


def adapter_process(root, index, binding, budget):
    folder = root / CASES[index]
    config = adapter_configuration(root, index, binding)
    checksum = save(folder / 'adapter-config.json', config)
    arguments = [binding['python']['path'], '-I', '-B', binding['script']['path'], '--config',
                 str(folder / 'adapter-config.json'), '--config-sha256', checksum, 'serve']
    save(folder / 'adapter-intent.json', dict(argv=arguments, config_sha256=checksum,
         source_sha256=binding['script']['sha256'], created_at=time.time(), expires_at=budget.expiry,
         business_dispatch=False, retry_permitted=False))
    with open(folder / 'adapter.log', 'xb') as log:
        os.chmod(folder / 'adapter.log', 0o600)
        process = subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                   env={'LC_ALL': 'C'}, start_new_session=True, cwd=folder)
    return process, config, checksum


def adapter_observation(process, config, checksum, binding):
    executable = Path('/proc/' + str(process.pid) + '/exe').resolve(strict=True)
    require(str(executable) == binding['python']['path'] and digest(read(executable)) == binding['python']['sha256'],
            'ADAPTER_EXECUTABLE_BINDING')
    socket_path = Path(config['socket'])
    rows = Path('/proc/' + str(process.pid) + '/net/unix').read_text().splitlines()[1:]
    inodes = {row.split()[6] for row in rows if len(row.split()) == 8 and row.split()[7] == str(socket_path) and
              row.split()[3] == '00010000' and row.split()[4] == '0001'}
    descriptors = Path('/proc/' + str(process.pid) + '/fd')
    require(any(os.readlink(path) in {'socket:[' + inode + ']' for inode in inodes} for path in descriptors.iterdir()),
            'ADAPTER_SOCKET_PROCESS_BINDING')
    return dict(pid=process.pid, start_ticks=Path('/proc/' + str(process.pid) + '/stat').read_text().rsplit(')', 1)[1].split()[19],
                executable_sha256=binding['python']['sha256'], source_sha256=binding['script']['sha256'],
                config_sha256=checksum, socket_inode=socket_path.stat().st_ino)


def run_case(root, index, executable, library, expected_maps, body, budget, *, adapter=None):
    name = CASES[index]
    folder = directory(root / name)
    for subdirectory in ('body', 'proxy', 'fastcgi', 'uwsgi', 'scgi'):
        directory(folder / subdirectory)
    config_sha = save(folder / 'nginx.conf', configuration(root, index, 'python-ip' if adapter else 'direct'))
    argv = [str(executable), '--library-path', str(library), str(library / 'nginx'), '-p', str(folder) + '/',
            '-c', str(folder / 'nginx.conf')]
    save(folder / 'intent.json', dict(case=name, argv=argv, config_sha256=config_sha, created_at=time.time(),
                                    expires_at=budget.expiry, business_dispatch=False, retry_permitted=False))
    budget.remaining()
    recorder = Recorder(root, index)
    process, requests, executed = None, [], None
    proxy, proxy_observed = None, None
    recorder.thread.start()
    try:
        if adapter is not None:
            proxy, proxy_config, proxy_pin = adapter_process(root, index, adapter, budget)
            start = time.monotonic()
            while not Path(proxy_config['socket']).exists():
                require(proxy.poll() is None, 'ADAPTER_START_FAILED')
                require(time.monotonic() - start < 5, 'ADAPTER_LISTEN_DEADLINE')
                budget.remaining()
                time.sleep(0.02)
            proxy_observed = adapter_observation(proxy, proxy_config, proxy_pin, adapter)
        with open(folder / 'process.log', 'xb') as log:
            os.chmod(folder / 'process.log', 0o600)
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                       env={'LC_ALL': 'C'}, start_new_session=True, cwd=folder)
            start = time.monotonic()
            while not listening(process.pid, 18443 + index * 2):
                require(process.poll() is None, 'NGINX_START_FAILED')
                require(time.monotonic() - start < 5, 'NGINX_LISTEN_DEADLINE')
                budget.remaining()
                time.sleep(0.02)
            executed = dict(pid=process.pid, start_ticks=Path('/proc/' + str(process.pid) + '/stat').read_text().rsplit(')', 1)[1].split()[19],
                            mapped_files=process_maps(process.pid, expected_maps))
            selected = [('POST', route, body) for route in ROUTES] + [('GET', LOAD_ROUTE, None),
                         ('POST', '/v2/registration/complete', body), ('GET', ROUTES[0], None),
                         ('POST', ROUTES[0] + '?forbidden=1', body)] if index == 0 else [
                         ('POST', '/friends/restricted-readiness', body)]
            for request_index, (method, route, payload) in enumerate(selected):
                budget.remaining()
                save(folder / ('request-' + str(request_index) + '.intent.json'), dict(
                    method=method, route=route, body_sha256=digest(payload or b''), at=time.time(), no_retry=True))
                response = exchange_request(root, index, method, route, payload, budget)
                save(folder / ('request-' + str(request_index) + '.result.json'), response)
                requests.append(response)
                budget.remaining()
    finally:
        if process is not None:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGQUIT)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=3)
            save(folder / 'process-exit.json', dict(returncode=process.returncode, at=time.time()))
        if proxy is not None:
            if proxy.poll() is None:
                os.killpg(proxy.pid, signal.SIGTERM)
                try:
                    proxy.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proxy.pid, signal.SIGKILL)
                    proxy.wait(timeout=3)
            save(folder / 'adapter-exit.json', dict(returncode=proxy.returncode, at=time.time()))
        recorder.finish()
        save(folder / 'upstream.json', dict(records=recorder.records, tls_failures=recorder.failures,
                                          business_api=False, response_lost=recorder.lost))
    budget.remaining()
    passed = process.returncode == 0 and (proxy is None or proxy.returncode == 0) and case_verdict(
        name, requests, recorder.records, digest(body))
    value = dict(case=name, result='PASS' if passed else 'FAIL', requests=len(requests),
                 consumed=len(recorder.records), executed=executed, adapter_executed=proxy_observed, body_sha256=digest(body),
                 business_completion='UNKNOWN_CONSUMED_WITHOUT_RESPONSE' if recorder.lost and recorder.records else 'NOT_A_BUSINESS_ENDPOINT')
    save(folder / 'result.json', value)
    budget.remaining()
    return value


def run(plan, checksum):
    binding = validate_plan(plan, checksum)
    root = Path(plan['root'])
    if (root / 'intent.json').exists():
        return status(plan, checksum)
    require(os.geteuid() == 0 and Path('/.dockerenv').exists(), 'MAIN_ALLOCATED_CONTAINER_REQUIRED')
    require(Path('/etc/machine-id').read_text().strip() == plan['machine_id'] and
            Path('/proc/sys/kernel/random/boot_id').read_text().strip() == plan['boot_id'] and
            os.readlink('/proc/self/ns/net') == plan['network_namespace'], 'ISOLATED_PROCESS_BINDING')
    require(plan['created_at'] <= time.time() < plan['expires_at'], 'PLAN_EXPIRED_OR_FUTURE')
    budget = Budget(plan['expires_at'])
    require(plan['readback']['sha256'] == READBACK_SHA256, 'EXACT_RU_READBACK')
    contract = route_contract(json.loads(pinned(plan['readback'])))
    inventory = capsule_contract(plan['capsule'])
    require(plan['api_archive']['sha256'] == API_SHA256, 'ACCEPTED_API_PIN')
    pinned(plan['api_archive'])
    if plan['exchange'] is None:
        body = b'{"fixture":"PUBLIC_TLS_ROUTE_PROBE_NOT_AN_IDENTITY_OR_BUSINESS_REQUEST"}'
        signature = dict(signature_verified=False, body_sha256=digest(body),
                         result='EXISTING_SIGNED_IDENTITY_PASSTHROUGH_NOT_TESTED')
    else:
        body, signature = signed_exchange(plan['exchange'], plan['api_archive']['path'])
    budget.remaining()
    require(BASE.is_dir() and BASE == BASE.resolve() and BASE.stat().st_uid == 0 and
            not BASE.stat().st_mode & 0o077, 'PRIVATE_PARENT_REQUIRED')
    directory(root)
    save(root / 'intent.json', dict(binding, created_at=time.time(), expires_at=plan['expires_at'],
                                  inputs=plan, result='UNKNOWN_UNTIL_DURABLE_RESULT'))
    budget.remaining()
    save(root / 'route-contract.json', contract)
    save(root / 'signed-byte-provenance.json', signature)
    save(root / 'test-toolchain.json', dict(python=str(Path(sys.executable).resolve()),
         python_sha256=digest(read(Path(sys.executable).resolve())), python_version=sys.version,
         python_ssl_version=ssl.OPENSSL_VERSION, role='TEST_CA_AND_RECORDER_NOT_UPSTREAM_VERIFIER'))
    library = directory(root / 'elf')
    for remote, pin in plan['capsule']['files'].items():
        save(library / Path(remote).name, pinned(pin), mode=0o500)
    for alias, remote in inventory['aliases'].items():
        destination = library / alias
        if not destination.exists():
            destination.symlink_to(Path(remote).name)
    synchronize(library)
    tls = directory(root / 'tls')
    save(root / 'synthetic-certificates.json', certificates(tls))
    expected_maps = {str(library / Path(remote).name) for remote in inventory['files']}
    results = [run_case(root, index, library / Path(inventory['loader']).name, library, expected_maps, body, budget)
               for index in range(len(CASES))] if plan.get('mode', 'direct') == 'direct' else [
                   run_case(root, index, library / Path(inventory['loader']).name, library, expected_maps, body, budget,
                            adapter=plan['adapter']) for index in range(len(CASES))]
    budget.remaining()
    value = dict(binding, result='ISOLATED_MATRIX_PASS' if all(item['result'] == 'PASS' for item in results) else
                 ('DIRECT_NGINX_IP_TLS_NOT_QUALIFIED' if plan.get('mode', 'direct') == 'direct' else
                  'PYTHON_IP_ADAPTER_NOT_QUALIFIED'), cases=results, signature=signature,
                 intent_sha256=digest(read(root / 'intent.json')), at=time.time(),
                 business_api_tested=False, current_load_freshness_qualified=False,
                 signed_existing_identity_passthrough=signature['signature_verified'] and results[0]['result'] == 'PASS',
                 other_72_runtime_behaviour_tested=False, old_gate_reopen_permitted=False,
                 evidence={str(path.relative_to(root)): digest(read(path)) for path in root.rglob('*')
                           if path.is_file() and not path.is_symlink()})
    save(root / 'result.json', value)
    budget.remaining()
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('run', 'status'))
    arguments = parser.parse_args()
    try:
        raw = pinned(dict(path=str(arguments.plan), sha256=arguments.plan_sha256))
        plan = json.loads(raw)
        result = run(plan, arguments.plan_sha256) if arguments.action == 'run' else status(plan, arguments.plan_sha256)
        print(json.dumps(result, sort_keys=True))
        return 0 if result['result'] in ('ISOLATED_MATRIX_PASS', 'DIRECT_NGINX_IP_TLS_NOT_QUALIFIED',
                                       'PYTHON_IP_ADAPTER_NOT_QUALIFIED', 'NOT_ATTEMPTED') else 1
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) and re.fullmatch('[A-Z_]{1,80}', str(error)) else 'BOUNDED_PRECONDITION_OR_OS_FAILURE'
        print(json.dumps(dict(result='UNKNOWN_OR_REFUSED', reason=reason, error_type=type(error).__name__,
                              replay_permitted=False, production_qualified=False), sort_keys=True))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
