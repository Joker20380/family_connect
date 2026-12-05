"""Public synthetic contracts only: these tests do not run nginx or allocate a stand."""

import base64
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import shutil
import subprocess
import tarfile
import zipfile

import pytest


def module(name):
    path = Path(__file__).resolve().parent / 'fixtures' / (name + '.py')
    specification = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(loaded)
    return loaded


compat = module('mesh_ru_tls_compat')
capsule = module('mesh_ru_tls_capsule')
copy_capsule = module('mesh_ru_tls_capsule_copy')


def synthetic_readback():
    locations = [dict(name='location', args=list(selector), children=[dict(name='proxy_pass',
                  args=['http://127.0.0.1:18086'])]) for selector in compat.LOCATIONS]
    locations.append(dict(name='location', args=['=', compat.LOAD_ROUTE], children=[dict(
        name='alias', args=['/etc/fc/server-load/snapshot.json'])]))
    locations.append(dict(name='location', args=['~', '^/v2/registration/(challenge|complete)$'], children=[dict(
        name='proxy_pass', args=['http://127.0.0.1:18082'])]))
    locations.extend(dict(name='location', args=['=', '/synthetic-static-' + str(index)], children=[dict(
        name='return', args=['200'])]) for index in range(71))
    return dict(status='CURRENT_DISK_AND_PROCESS_BINDINGS_OBSERVED_NOT_EFFECTIVE_CONFIG_PROOF',
                vhosts_8443=[dict(children=locations)], includes=[],
                config_files=[dict(sha256=compat.CONFIG_SHA256)])


def test_actual_scoped_contract_preserves_other_locations_without_replacement():
    value = synthetic_readback()
    original = copy.deepcopy(value)
    result = compat.route_contract(value)
    assert value == original
    assert result['untouched_locations'] == 72
    assert len(result['friends_routes']) == 24
    assert len(result['friends_locations']) == 6
    assert result['load_route'] == '/status/server-load.json'
    assert result['production_replacement_generated'] is False
    assert result['production_files_written'] is False
    assert result['loaded_config_proven'] is False


@pytest.mark.parametrize('change', ['include', 'duplicate', 'extra', 'v2', 'old-api', 'load', 'config'])
def test_contract_refuses_different_inventory(change):
    value = synthetic_readback()
    locations = value['vhosts_8443'][0]['children']
    if change == 'include':
        value['includes'] = ['unobserved']
    elif change == 'duplicate':
        locations[1] = copy.deepcopy(locations[0])
    elif change == 'extra':
        locations.append(copy.deepcopy(locations[-1]))
    elif change == 'v2':
        locations[7]['children'][0]['args'] = ['http://127.0.0.1:18086']
    elif change == 'old-api':
        locations[0]['children'][0]['args'] = ['http://127.0.0.1:18084']
    elif change == 'load':
        locations[6]['children'][0]['args'] = ['/historical/snapshot.json']
    else:
        value['config_files'][0]['sha256'] = '0' * 64
    with pytest.raises(ValueError):
        compat.route_contract(value)


@pytest.mark.parametrize('case_index', range(7))
def test_rendered_nginx_is_finite_numeric_verified_and_never_retries(case_index):
    raw = compat.configuration(Path('/var/lib/fc-mesh-ru-compat/synthetic'), case_index).decode()
    assert 'listen 127.0.0.1:' + str(18443 + case_index * 2) + ' ssl;' in raw
    assert raw.count('proxy_ssl_verify on;') == 7
    assert raw.count('proxy_ssl_name 127.0.0.2;') == 7
    assert raw.count('proxy_next_upstream off;') == 7
    assert raw.count('proxy_next_upstream_tries 1;') == 7
    assert raw.count('proxy_pass https://127.0.0.2:') == 7
    assert 'location = /status/server-load.json' in raw
    assert 'location / { return 404; }' in raw
    assert '185.' not in raw and 'proxy_ssl_verify off' not in raw and 'resolver ' not in raw
    assert 'retry' not in raw and 'backup' not in raw


def elf_fixture(interpreter=b'/lib/actual-loader.so\0', dependency=b'libactual.so\0', tag=1):
    raw = bytearray(1024)
    raw[:64] = struct.pack('<16sHHIQQQIHHHHHH', b'\x7fELF\x02\x01' + bytes(10), 3, 62, 1,
                          0, 64, 0, 0, 64, 56, 3, 0, 0, 0)
    struct.pack_into('<IIQQQQQQ', raw, 64, 1, 5, 0, 4096, 0, 1024, 1024, 4096)
    struct.pack_into('<IIQQQQQQ', raw, 120, 3, 4, 256, 4352, 0, len(interpreter), len(interpreter), 1)
    struct.pack_into('<IIQQQQQQ', raw, 176, 2, 4, 320, 4416, 0, 48, 48, 8)
    raw[256:256 + len(interpreter)] = interpreter
    struct.pack_into('<QQQQQQ', raw, 320, 5, 4608, tag, 0, 0, 0)
    raw[512:512 + len(dependency)] = dependency
    return bytes(raw)


def test_elf_derives_loader_and_needed_names_without_guessing():
    assert capsule.elf(elf_fixture()) == dict(interpreter='/lib/actual-loader.so', needed=['libactual.so'])


@pytest.mark.parametrize('tag', [15, 29])
def test_elf_rpath_refuses_instead_of_using_host_fallback(tag):
    with pytest.raises(ValueError, match='RPATH'):
        capsule.elf(elf_fixture(tag=tag))


@pytest.mark.parametrize('dependency', [b'../../unrelated\0', b'/usr/lib/host.so\0', b'bad\nname\0'])
def test_elf_needed_name_is_not_an_arbitrary_path(dependency):
    with pytest.raises(ValueError, match='ELF_NEEDED_NAME'):
        capsule.elf(elf_fixture(dependency=dependency))


@pytest.mark.parametrize('raw', [b'', b'not ELF' * 20, elf_fixture()[:90], b'\x7fELF\x01\x01' + bytes(1024)])
def test_elf_truncation_or_unsupported_class_refuses(raw):
    with pytest.raises(ValueError):
        capsule.elf(raw)


def test_stability_excludes_atime_but_not_immutable_binding(tmp_path):
    path = tmp_path / 'public'
    path.write_bytes(b'public synthetic data')
    before = path.stat()
    path.read_bytes()
    after = path.stat()
    assert capsule.stable(before) == capsule.stable(after)
    assert compat.stable(before) == compat.stable(after)


def successful_records():
    checksum = compat.digest(b'signed-existing-bytes')
    records = [dict(method='POST', route=route, body_sha256=checksum) for route in compat.ROUTES]
    records.append(dict(method='GET', route=compat.LOAD_ROUTE, body_sha256=compat.digest(b'')))
    requests = [dict(status=200, sha256=checksum) for ignored in range(25)]
    requests.extend(dict(status=status) for status in (404, 405, 400))
    return checksum, requests, records


def test_positive_requires_all_24_bytes_and_load_not_listener():
    checksum, requests, records = successful_records()
    assert compat.case_verdict('correct-ip-san', requests, records, checksum)
    assert not compat.case_verdict('correct-ip-san', requests, [], checksum)
    records[0]['body_sha256'] = '0' * 64
    assert not compat.case_verdict('correct-ip-san', requests, records, checksum)


@pytest.mark.parametrize('name', compat.CASES[1:6])
def test_negative_requires_tls_rejection_before_any_upstream_request(name):
    assert compat.case_verdict(name, [dict(status=502)], [], 'a' * 64)
    assert not compat.case_verdict(name, [dict(status=200)], [], 'a' * 64)
    assert not compat.case_verdict(name, [dict(status=502)], [dict(body_sha256='a' * 64)], 'a' * 64)


def test_lost_response_requires_one_actual_consumption_and_never_retries():
    record = dict(body_sha256='a' * 64, route='/friends/restricted-readiness')
    assert compat.case_verdict('consumed-response-lost', [dict(status=502)], [record], 'a' * 64)
    assert not compat.case_verdict('consumed-response-lost', [dict(status=502)], [], 'a' * 64)
    assert not compat.case_verdict('consumed-response-lost', [dict(status=502)], [record, record], 'a' * 64)
    assert not compat.case_verdict('consumed-response-lost', [dict(status=200)], [record], 'a' * 64)


def test_generated_tls_certificates_cover_ip_cn_expiry_and_trust(tmp_path):
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    records = compat.certificates(tmp_path)
    certs = {name: x509.load_pem_x509_certificate((tmp_path / (name + '.pem')).read_bytes()) for name in records}
    ca = x509.load_pem_x509_certificate((tmp_path / 'ca.pem').read_bytes())
    assert certs['correct-ip-san'].subject.get_attributes_for_oid(NameOID.COMMON_NAME) == []
    assert str(certs['correct-ip-san'].extensions.get_extension_for_class(x509.SubjectAlternativeName).value[0].value) == '127.0.0.2'
    assert certs['wrong-ip-deceptive-cn'].subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value == '127.0.0.2'
    assert str(certs['wrong-ip-deceptive-cn'].extensions.get_extension_for_class(x509.SubjectAlternativeName).value[0].value) == '127.0.0.3'
    assert isinstance(certs['dns-literal-not-ip-san'].extensions.get_extension_for_class(x509.SubjectAlternativeName).value[0], x509.DNSName)
    assert records['expired-ip-san']['expired'] is True
    for name in ('correct-ip-san', 'untrusted-ip-san'):
        cert = certs[name]
        if name == 'untrusted-ip-san':
            with pytest.raises(InvalidSignature):
                ca.public_key().verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(cert.signature_hash_algorithm))
        else:
            ca.public_key().verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(cert.signature_hash_algorithm))


@pytest.mark.parametrize('name,address,valid', [
    ('ingress', '127.0.0.1', True),
    ('correct-ip-san', '127.0.0.2', True),
    ('consumed-response-lost', '127.0.0.2', True),
    ('wrong-ip-san', '127.0.0.2', False),
    ('wrong-ip-deceptive-cn', '127.0.0.2', False),
    ('dns-literal-not-ip-san', '127.0.0.2', False),
    ('expired-ip-san', '127.0.0.2', False),
    ('untrusted-ip-san', '127.0.0.2', False),
])
def test_actual_openssl_strict_server_ip_verification(tmp_path, name, address, valid):
    executable = shutil.which('openssl')
    if executable is None:
        pytest.skip('actual OpenSSL executable required for strict certificate qualification')
    compat.certificates(tmp_path)
    completed = subprocess.run([executable, 'verify', '-x509_strict', '-purpose', 'sslserver',
                                '-verify_ip', address, '-CAfile', str(tmp_path / 'ca.pem'),
                                str(tmp_path / (name + '.pem'))], capture_output=True, timeout=5)
    assert (completed.returncode == 0) is valid, completed.stdout + completed.stderr
    if not valid:
        assert b'Missing Authority Key Identifier' not in completed.stderr
        assert b'Missing Subject Key Identifier' not in completed.stderr
        assert b'CA cert does not include key usage' not in completed.stderr
        assert b'Path length given without key usage' not in completed.stderr


def test_certificate_profile_declares_correct_ca_and_tls_usages(tmp_path):
    from cryptography import x509
    from cryptography.x509.oid import ExtendedKeyUsageOID
    compat.certificates(tmp_path)
    ca = x509.load_pem_x509_certificate((tmp_path / 'ca.pem').read_bytes())
    leaf = x509.load_pem_x509_certificate((tmp_path / 'ingress.pem').read_bytes())
    authority_usage = ca.extensions.get_extension_for_class(x509.KeyUsage)
    assert authority_usage.critical and authority_usage.value.key_cert_sign and authority_usage.value.crl_sign
    assert not authority_usage.value.digital_signature
    leaf_usage = leaf.extensions.get_extension_for_class(x509.KeyUsage)
    assert leaf_usage.critical and leaf_usage.value.digital_signature
    assert not leaf_usage.value.key_cert_sign and not leaf_usage.value.crl_sign
    assert leaf.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value == x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH])
    assert leaf.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier).value.key_identifier == (
        ca.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value.digest)


@pytest.fixture
def exchange_fixture(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.from_private_bytes(b'\x05' * 32)
    public = b'\x06' * 32 + key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    proof = dict(schema_version=1, public_identity=base64.b64encode(public).decode(),
                 wireguard_public_key=base64.b64encode(b'\x07' * 32).decode(),
                 challenge=base64.b64encode(b'\x08' * 32).decode(),
                 audience='family-connect/enrollment/v1', transport='wireguard')
    domain = b'synthetic-public-domain\0'
    proof['signature'] = base64.b64encode(key.sign(domain + compat.canonical(proof))).decode()
    device = hashlib.sha256(public).digest()[:16].hex()
    values = dict(intent=dict(created_at=100, expires_at=190, effect_id='a' * 64, admission_sha256='b' * 64),
                  request=dict(method='POST', route='/friends/restricted-readiness', body=proof, at=110),
                  response=dict(status=200, raw_base64=base64.b64encode(compat.canonical(dict(device=device))).decode(), at=111))
    source = b'BINDING_DOMAIN = ' + repr(domain).encode() + b'\n'
    archive_path = tmp_path / 'synthetic-public-api.zip'
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('device_identity/device.py', source)
    monkeypatch.setattr(compat, 'DEVICE_SHA256', compat.digest(source))
    bindings = {}
    def prepare():
        for name in ('intent', 'request', 'response'):
            basename = 'request-0-readiness.' + name + '.json' if name in ('request', 'response') else name + '.json'
            raw = compat.canonical(values[name])
            bindings[name] = dict(path=str(tmp_path / basename), sha256=compat.digest(raw))
        values['receipt'] = dict(intent_sha256=bindings['intent']['sha256'], effect_id='a' * 64,
            admission_sha256='b' * 64, value=dict(result='ACTUAL_HTTPS_SAME_IDENTITY_RETAINED', observations=[dict(device=device)] * 2),
            at=112, evidence={Path(bindings[name]['path']).name: bindings[name]['sha256'] for name in ('request', 'response')})
        bindings['receipt'] = dict(path=str(tmp_path / 'result.json'), sha256=compat.digest(compat.canonical(values['receipt'])))
        monkeypatch.setattr(compat, 'pinned', lambda binding: next(compat.canonical(values[name]) for name in bindings if bindings[name] is binding))
    prepare()
    return values, bindings, archive_path, prepare


def test_accepted_signed_exchange_keeps_exact_canonical_body(exchange_fixture):
    values, bindings, archive, prepare = exchange_fixture
    body, result = compat.signed_exchange(bindings, archive)
    assert body == compat.canonical(values['request']['body'])
    assert result['signature_verified']
    assert result['challenge_replayed_to_business_api'] is False


@pytest.mark.parametrize('change', ['body', 'signature', 'expired', 'before-intent', 'status', 'route', 'audience'])
def test_signed_exchange_rejects_modified_or_unaccepted_evidence(exchange_fixture, change):
    values, bindings, archive, prepare = exchange_fixture
    if change == 'body':
        values['request']['body']['challenge'] = base64.b64encode(b'\x09' * 32).decode()
    elif change == 'signature':
        values['request']['body']['signature'] = base64.b64encode(b'\x00' * 64).decode()
    elif change == 'expired':
        values['intent']['expires_at'] = 105
    elif change == 'before-intent':
        values['intent']['created_at'] = 115
    elif change == 'status':
        values['response']['status'] = 403
    elif change == 'route':
        values['request']['route'] = '/friends/activate'
    else:
        values['request']['body']['audience'] = 'different'
    prepare()
    with pytest.raises(Exception):
        compat.signed_exchange(bindings, archive)


def test_unknown_status_is_read_only_even_expired(tmp_path, monkeypatch):
    root = tmp_path / 'synthetic'
    root.mkdir()
    binding = dict(operation='synthetic', plan_sha256='a' * 64, source_sha256='b' * 64)
    intent = root / 'intent.json'
    intent.write_bytes(compat.canonical(dict(binding, expires_at=0)))
    monkeypatch.setattr(compat, 'validate_plan', lambda plan, checksum: binding)
    monkeypatch.setattr(compat, 'read', lambda path: Path(path).read_bytes())
    monkeypatch.setattr(compat, 'save', lambda *args: pytest.fail('observe must never save'))
    plan = dict(root=str(root), expires_at=0)
    result = compat.status(plan, 'a' * 64)
    assert result['result'] == 'UNKNOWN' and result['replay_permitted'] is False
    assert compat.run(plan, 'a' * 64) == result
    assert list(root.iterdir()) == [intent]


def test_terminal_status_verifies_dot_filename_and_rejects_changed_receipt(tmp_path, monkeypatch):
    root = tmp_path
    binding = dict(operation='synthetic', plan_sha256='a' * 64)
    intent = compat.canonical(binding)
    (root / 'intent.json').write_bytes(intent)
    (root / 'case.json').write_bytes(b'public')
    result = dict(binding, intent_sha256=compat.digest(intent), result='DIRECT_NGINX_IP_TLS_NOT_QUALIFIED',
                  evidence={'case.json': compat.digest(b'public')})
    (root / 'result.json').write_bytes(compat.canonical(result))
    monkeypatch.setattr(compat, 'validate_plan', lambda plan, checksum: binding)
    monkeypatch.setattr(compat, 'read', lambda path: Path(path).read_bytes())
    assert compat.status(dict(root=str(root)), 'a' * 64)['result'] == 'DIRECT_NGINX_IP_TLS_NOT_QUALIFIED'
    (root / 'case.json').write_bytes(b'changed')
    with pytest.raises(ValueError, match='EVIDENCE_CHANGED'):
        compat.status(dict(root=str(root)), 'a' * 64)


def test_budget_does_not_extend_original_deadline(monkeypatch):
    clock = [100.0]
    monotonic = [20.0]
    monkeypatch.setattr(compat.time, 'time', lambda: clock[0])
    monkeypatch.setattr(compat.time, 'monotonic', lambda: monotonic[0])
    budget = compat.Budget(110)
    assert budget.remaining() == 10
    clock[0] = 90
    monotonic[0] = 31
    with pytest.raises(ValueError, match='DEADLINE'):
        budget.remaining()


def test_readonly_copy_exact_six_files_and_tar_metadata():
    assert len(copy_capsule.FILES) == 6
    assert sum(value[1] for value in copy_capsule.FILES.values()) == 8721160
    assert copy_capsule.FILES['/usr/sbin/nginx'][0] == compat.NGINX_SHA256
    assert {name: value[0] for name, value in copy_capsule.FILES.items() if name in compat.EXPECTED_LIBRARIES} == compat.EXPECTED_LIBRARIES
    output = io.BytesIO()
    copy_capsule.emit({'rootfs/usr/sbin/nginx': b'synthetic ELF', 'copy-manifest.json': b'{}'}, output)
    output.seek(0)
    with tarfile.open(fileobj=output, mode='r:') as archive:
        assert archive.getnames() == ['copy-manifest.json', 'rootfs/usr/sbin/nginx']
        for entry in archive.getmembers():
            assert entry.isfile() and entry.uid == entry.gid == 0
            assert not entry.name.startswith('/') and '..' not in Path(entry.name).parts
            assert entry.mode in (0o500, 0o600)


def test_readonly_copy_contains_no_process_execution_or_filesystem_write():
    import ast
    tree = ast.parse(Path(copy_capsule.__file__).read_text())
    imported = {node.names[0].name for node in ast.walk(tree) if isinstance(node, ast.Import)}
    assert not {'subprocess', 'socket', 'shutil'} & imported
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    assert not any(isinstance(node.func, ast.Attribute) and node.func.attr in ('unlink', 'mkdir', 'rename', 'replace', 'execve')
                   for node in calls)
