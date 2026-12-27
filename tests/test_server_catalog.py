"""The settings server serves the servers of the signed list: the catalogue of schema 4, the purpose `server:<id>`, the new path."""
import base64
import copy
import http.client
import importlib.util
import json
import sqlite3
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from control.friends import transport_policy
from control.friends.access import Access, Rejected
from control.friends.gateway_routing import administer, canonical, digest
from control.friends.server_catalog import configuration, current, install, listed, status
from device_identity.friends import load_friends_identity
from provisioning import server_list
from provisioning.server_list import CATALOG_DOMAIN

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'tests/vectors/server-list-v1.json').read_bytes())
ANCHOR = base64.b64decode(VECTORS['anchor'])
CATALOGUE = VECTORS['configurations'][0]['reply']['catalog']
#: The seed of the vectors (`tests/server_list_vectors.py`), a test key that signs nothing of a release.
SIGNER = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))


def sign(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return dict(payload=base64.b64encode(raw).decode(), signature=base64.b64encode(SIGNER.sign(CATALOG_DOMAIN + raw)).decode())


def payload_of(envelope):
    return json.loads(base64.b64decode(envelope['payload']))


@pytest.fixture
def stand(tmp_path):
    access = Access(tmp_path / 'access.db')
    access.initialize()
    identity = load_friends_identity(tmp_path / 'identity', create=True)
    challenge = access.challenge(identity.public_identity, identity.wireguard_public_key, 'activate', access.invite())
    access.complete(identity.prove_transport_key(challenge['challenge']), 'activate')
    directory = tmp_path / 'server-catalog'
    directory.mkdir(mode=0o700)
    (directory / 'anchor.pub').write_bytes(base64.b64encode(ANCHOR))
    (directory / 'anchor.pub').chmod(0o600)

    def put(envelope):
        raw = canonical(envelope)
        path = directory / (digest(raw) + '.catalog.json')
        path.write_bytes(raw)
        path.chmod(0o600)
        return digest(raw)

    def request(sha256, previous=None, operation_id='server-catalog-01'):
        return dict(schema=1, action='install-server-catalog', operation_id=operation_id, catalog_sha256=sha256, previous_sha256=previous)
    return SimpleNamespace(access=access, identity=identity, root=tmp_path, directory=directory, put=put, request=request)


def test_listed_is_the_form_without_the_built_in_servers():
    assert listed('de-frankfurt-1') and listed('fi-helsinki-12')
    assert not listed('nl-amsterdam-1') and not listed('nl-amsterdam-2') and not listed('nl') and not listed('DE-frankfurt-1') and not listed(None)


def test_install_status_and_configuration(stand):
    sha256 = stand.put(CATALOGUE)
    assert administer(stand.access, stand.root, dict(schema=1, action='server-catalog-status')) == dict(result='NO_SERVER_CATALOG', servers=[])
    with pytest.raises(ValueError):
        configuration(stand.access, stand.root, 'de-frankfurt-1', stand.identity.reference)
    result = administer(stand.access, stand.root, stand.request(sha256))
    assert result == dict(result='SERVER_CATALOG_INSTALLED', operation_id='server-catalog-01', sequence=7, catalog_sha256=sha256,
                          servers=['de-frankfurt-1', 'nl-amsterdam-1', 'nl-amsterdam-2'], built_in_servers='UNCHANGED')
    assert administer(stand.access, stand.root, stand.request(sha256))['result'] == 'UNCHANGED'
    with pytest.raises(ValueError):
        administer(stand.access, stand.root, dict(stand.request(sha256), previous_sha256='0' * 64))
    assert status(stand.access, stand.root)['sequence'] == 7
    envelope, host = configuration(stand.access, stand.root, 'de-frankfurt-1', stand.identity.reference)
    assert envelope == CATALOGUE and host == '192.0.2.40'
    for action in ('UPDATE server_catalog_events SET sequence=99', 'DELETE FROM server_catalog_events'):
        with pytest.raises(sqlite3.IntegrityError), stand.access.db() as database:
            database.execute(action)


@pytest.mark.parametrize('target', ['nl-amsterdam-1', 'nl-amsterdam-2', 'nl', 'ru', '../de-frankfurt-1', 'DE-frankfurt-1', 'de-frankfurt-0', 'fi-helsinki-1'])
def test_built_in_unknown_and_wrong_names_are_refused(stand, target):
    administer(stand.access, stand.root, stand.request(stand.put(CATALOGUE)))
    with pytest.raises(ValueError):
        configuration(stand.access, stand.root, target, stand.identity.reference)
    if target != 'fi-helsinki-1':
        with pytest.raises(Rejected):
            stand.access.challenge(stand.identity.public_identity, stand.identity.wireguard_public_key, 'server:' + target)


def test_a_revoked_device_gets_no_catalogue(stand):
    administer(stand.access, stand.root, stand.request(stand.put(CATALOGUE)))
    with stand.access.db() as database:
        database.execute('UPDATE devices SET revoked=1 WHERE device=?', (stand.identity.reference,))
    with pytest.raises(Rejected):
        configuration(stand.access, stand.root, 'de-frankfurt-1', stand.identity.reference)
    with pytest.raises(Rejected):
        stand.access.challenge(stand.identity.public_identity, stand.identity.wireguard_public_key, 'server:de-frankfurt-1')


def test_only_a_newer_catalogue_replaces_the_installed_one(stand):
    first = stand.put(CATALOGUE)
    administer(stand.access, stand.root, stand.request(first))
    older = stand.put(sign(dict(payload_of(CATALOGUE), sequence=6)))
    same = stand.put(sign(dict(payload_of(CATALOGUE), gateways=payload_of(CATALOGUE)['gateways'][:1])))
    for sha256 in (older, same):
        with pytest.raises(ValueError):
            administer(stand.access, stand.root, stand.request(sha256, first, 'server-catalog-02'))
    with stand.access.db() as database:
        assert current(database)['catalog_sha256'] == first
    newer_payload = dict(payload_of(CATALOGUE), sequence=8, gateways=payload_of(CATALOGUE)['gateways'][2:])
    newer = stand.put(sign(newer_payload))
    result = administer(stand.access, stand.root, stand.request(newer, first, 'server-catalog-03'))
    assert result['result'] == 'SERVER_CATALOG_INSTALLED' and result['sequence'] == 8 and result['servers'] == ['de-frankfurt-1']
    envelope, host = configuration(stand.access, stand.root, 'de-frankfurt-1', stand.identity.reference)
    assert payload_of(envelope)['sequence'] == 8 and host == '192.0.2.40'
    # A damaged file, another key or a schema of the built-in servers: nothing is served.
    (stand.directory / (newer + '.catalog.json')).write_bytes(canonical(CATALOGUE))
    with pytest.raises(ValueError):
        configuration(stand.access, stand.root, 'de-frankfurt-1', stand.identity.reference)


def test_a_catalogue_of_another_key_or_schema_is_not_installed(stand):
    other = Ed25519PrivateKey.from_private_bytes(bytes([5]) * 32)
    raw = base64.b64decode(CATALOGUE['payload'])
    foreign = dict(payload=CATALOGUE['payload'], signature=base64.b64encode(other.sign(CATALOG_DOMAIN + raw)).decode())
    three = sign(dict(payload_of(CATALOGUE), schema=3, gateways=[{key: value for key, value in gateway.items() if key != 'network'}
                                                                 for gateway in payload_of(CATALOGUE)['gateways'][:2]]))
    for envelope in (foreign, three):
        with pytest.raises(ValueError):
            administer(stand.access, stand.root, stand.request(stand.put(envelope)))
    with stand.access.db() as database:
        assert current(database) is None


def test_the_purpose_of_a_listed_server_is_bound_to_a_registered_device(stand):
    for purpose in ('server:de-frankfurt-1', 'server:fi-helsinki-12'):
        challenge = stand.access.challenge(stand.identity.public_identity, stand.identity.wireguard_public_key, purpose)
        proof = stand.identity.prove_transport_key(challenge['challenge'])
        with pytest.raises(Rejected):
            stand.access.complete(proof, 'server:nl-amsterdam-3')
        assert stand.access.complete(proof, purpose)['device'] == stand.identity.reference
    stranger = load_friends_identity(stand.root / 'stranger', create=True)
    with pytest.raises(Rejected):
        stand.access.challenge(stranger.public_identity, stranger.wireguard_public_key, 'server:de-frankfurt-1')


def test_the_http_request_of_a_listed_server(stand, monkeypatch):
    administer(stand.access, stand.root, stand.request(stand.put(CATALOGUE)))
    spec = importlib.util.spec_from_file_location('server_http', ROOT / 'deploy/friends/access-api.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'ROOT', stand.root)
    monkeypatch.setattr(module, 'access', stand.access)
    commands = []

    def register(command, *, input, capture_output, timeout):
        record = json.loads(input)
        assert 'StrictHostKeyChecking=yes' in command and command[-1] == 'register' and command[-2] == 'root@192.0.2.40'
        assert all(value not in ' '.join(command) for value in record.values())
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout=canonical(dict(public_key=record['public_key'], address='10.91.4.7/32', transport='amneziawg-3.1')))
    monkeypatch.setattr(module, 'subprocess', SimpleNamespace(run=register, TimeoutExpired=TimeoutError))
    assert module.listed_path('/friends/server-configuration/de-frankfurt-1') and not module.listed_path('/friends/server-configuration/nl-amsterdam-1')
    assert not module.listed_path('/friends/server-configuration/DE-frankfurt-1') and not module.listed_path('/friends/gateway-configuration/de-frankfurt-1')
    # The paid-transport enforcement is on for the built-in three; a listed server is not a node of it and is served all the same.
    enforcement = stand.root / 'transport-enforcement.json'
    enforcement.write_text(json.dumps(dict(schema=1, profile=transport_policy.PROFILE, enabled=True, hosts={
        '185.251.89.19': 'gateway-ru', '185.10.158.212': 'nl-amsterdam-1', '185.10.158.196': 'nl-amsterdam-2'})))
    enforcement.chmod(0o600)
    assert transport_policy.enabled(stand.root)
    server = ThreadingHTTPServer(('127.0.0.1', 0), module.Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    def post(path, body):
        client = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
        try:
            client.request('POST', path, canonical(body), {'Content-Type': 'application/json'})
            reply = client.getresponse()
            return reply.status, json.loads(reply.read())
        finally:
            client.close()

    def proof(purpose):
        status_, challenge = post('/friends/challenge', dict(public_identity=stand.identity.public_identity,
                                                             wireguard_public_key=stand.identity.wireguard_public_key, purpose=purpose, invitation=''))
        assert status_ == 200
        return stand.identity.prove_transport_key(challenge['challenge'])
    try:
        # The built-in servers and wrong names are not served under the new path.
        for wrong in ('nl-amsterdam-1', 'nl-amsterdam-2', 'DE-frankfurt-1', 'de-frankfurt-0', ''):
            assert post('/friends/server-configuration/' + wrong, {})[0] == 404
        # A proof for another purpose does not open the server.
        assert post('/friends/server-configuration/de-frankfurt-1', proof('gateway:nl-amsterdam-1')) == (400, {'error': 'stale-proof'})
        assert post('/friends/server-configuration/de-frankfurt-1', proof('server:fi-helsinki-1')) == (400, {'error': 'stale-proof'})
        # A server the catalogue does not name is ours to fix: 503, never a refusal.
        assert post('/friends/server-configuration/fi-helsinki-1', proof('server:fi-helsinki-1')) == (503, {'error': 'unavailable'})
        for _ in range(2):
            status_, reply = post('/friends/server-configuration/de-frankfurt-1', proof('server:de-frankfurt-1'))
            assert status_ == 200
            assert set(reply) == {'device', 'country', 'address', 'tcp_id', 'catalog', 'gateway_id'}
            assert reply['country'] == 'de' and reply['gateway_id'] == 'de-frankfurt-1' and reply['address'] == '10.91.4.7/32'
            made = server_list.verify_configuration(reply, ANCHOR, stand.identity.reference, 'de-frankfurt-1',
                                                    stand.identity._wireguard_key.private_bytes_raw())
            assert made.sequence == 7 and 'Endpoint = 192.0.2.40:' in made.awg and '"server":"192.0.2.40"' in made.tcp.replace(' ', '')
        # The second answer came from the saved issue: the server was asked once.
        assert len(commands) == 1
        # The reply of the built-in servers is not changed by this: schema 3 keeps its own request.
        assert post('/friends/gateway-configuration/de-frankfurt-1', {})[0] == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_registration_goes_over_ssh_for_every_server_but_the_local_gateway(monkeypatch):
    spec = importlib.util.spec_from_file_location('server_http_register', ROOT / 'deploy/friends/access-api.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    commands = []

    def run(command, *, input, capture_output, timeout):
        commands.append(command)
        record = json.loads(input)
        return SimpleNamespace(returncode=0, stdout=canonical(dict(public_key=record['public_key'], address='10.91.0.9/32', transport='amneziawg-3.1')))
    monkeypatch.setattr(module, 'subprocess', SimpleNamespace(run=run))
    record = dict(device='a' * 32, public_key='k', tcp_id='t')
    assert module.register(False, '192.0.2.40', record) == '10.91.0.9/32' and commands[-1][-2:] == ['root@192.0.2.40', 'register']
    assert module.register(True, '192.0.2.40', record) == '10.91.0.9/32' and commands[-1][0] == '/usr/bin/python3' and 'root@' not in ' '.join(commands[-1])


def test_the_signing_script_signs_the_catalogue_the_programs_accept(tmp_path):
    import os
    import subprocess
    import sys
    seed = bytes(range(1, 33))
    key = tmp_path / 'key'
    key.write_bytes(seed)
    key.chmod(0o600)
    anchor = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes_raw()
    payload = base64.b64decode(CATALOGUE['payload'])
    source = tmp_path / 'catalogue.json'
    source.write_bytes(payload)

    def sign(output, *more):
        return subprocess.run([sys.executable, str(ROOT / 'scripts/sign_server_catalog.py'), '--key', str(key), '--input', str(source),
                               '--output', str(output), *more], capture_output=True, text=True, cwd=ROOT,
                              env=dict(os.environ, PYTHONPATH=str(ROOT)))
    done = sign(tmp_path / 'signed.json')
    assert done.returncode == 0 and 'de-frankfurt-1' in done.stdout, done.stderr
    assert (tmp_path / 'signed.json').stat().st_mode & 0o777 == 0o600
    sequence, _digest = server_list.verify_catalog(json.loads((tmp_path / 'signed.json').read_bytes()), anchor)
    assert sequence == 7
    assert sign(tmp_path / 'signed.json').returncode != 0, 'a signed catalogue is never written over'
    assert sign(tmp_path / 'again.json', '--previous', str(tmp_path / 'signed.json')).returncode != 0, 'the same sequence is not signed twice'
    assert not (tmp_path / 'again.json').exists()
    source.write_bytes(payload.replace(b'"sequence":7', b'"sequence":8'))
    assert sign(tmp_path / 'next.json', '--previous', str(tmp_path / 'signed.json')).returncode == 0
    source.write_bytes(payload.replace(b'"schema":4', b'"schema":3'))
    assert sign(tmp_path / 'wrong.json').returncode != 0 and not (tmp_path / 'wrong.json').exists()
