"""The stand of SERVER-LIST-20261226 in one process: from a list signed with a test key to the settings of a third server in the program.

Nothing here touches a server, a release key or a phone. The chain is the one of the real stand (step F of the task):

1. a list and a catalogue of schema 4 are signed offline with a test key (`scripts/sign_server_list.py`, `scripts/sign_server_catalog.py`);
2. the list is installed where nginx serves it (`deploy/server-list/install.py`) and the catalogue is installed on the settings server
   by the root-only operation `install-server-catalog`;
3. the settings server (`deploy/friends/access-api.py`, the real handler) serves `/status/servers.json` and
   `/friends/server-configuration/<id>`; the third server is asked to register the device over the pinned SSH channel (faked here);
4. the Linux program fetches, verifies and keeps the list (`provisioning/server_list_store.py`), asks the settings of the third
   server with the purpose `server:<id>` (`provisioning/friends_owner.py`) and applies its TCP profile through the driver.

The other programs judge the same signed documents by the shared vectors (step A); the real stand connects them to a real third server.
"""
import base64
import http.server
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from control.friends.access import Access
from control.friends.gateway_routing import administer, canonical, digest
from provisioning import server_list
from provisioning.friends_owner import FriendsOwner
from provisioning.server_list_store import ServerListStore

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'tests/vectors/server-list-v1.json').read_bytes())
#: The test key of the stand: never a release key. Its anchor differs from the anchor of the vectors.
SEED = bytes(range(100, 132))
THIRD = 'de-frankfurt-1'


def sign(script, key, source, output):
    done = subprocess.run([sys.executable, str(ROOT / 'scripts' / script), '--key', str(key), '--input', str(source), '--output', str(output)],
                          capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT)))
    assert done.returncode == 0, done.stderr
    return json.loads(output.read_bytes())


@pytest.fixture
def stand(tmp_path, monkeypatch):
    # 1. The operator's desk: the test key, the list and the catalogue signed offline.
    desk = tmp_path / 'desk'
    desk.mkdir(mode=0o700)
    key = desk / 'test-key'
    key.write_bytes(SEED)
    key.chmod(0o600)
    anchor = Ed25519PrivateKey.from_private_bytes(SEED).public_key().public_bytes_raw()
    (desk / 'list.json').write_bytes(base64.b64decode(VECTORS['lists'][0]['envelope']['payload']))
    (desk / 'catalogue.json').write_bytes(base64.b64decode(VECTORS['configurations'][0]['reply']['catalog']['payload']))
    signed_list = sign('sign_server_list.py', key, desk / 'list.json', desk / 'servers.json')
    signed_catalogue = sign('sign_server_catalog.py', key, desk / 'catalogue.json', desk / 'catalogue.signed.json')
    # 2. The settings server: its database, the anchor, the catalogue installed by the operation.
    root = tmp_path / 'friends-access'
    root.mkdir(mode=0o700)
    access = Access(root / 'access.db')
    access.initialize()
    catalogues = root / 'server-catalog'
    catalogues.mkdir(mode=0o700)
    (catalogues / 'anchor.pub').write_bytes(base64.b64encode(anchor))
    (catalogues / 'anchor.pub').chmod(0o600)
    raw = canonical(signed_catalogue)
    (catalogues / (digest(raw) + '.catalog.json')).write_bytes(raw)
    (catalogues / (digest(raw) + '.catalog.json')).chmod(0o600)
    installed = administer(access, root, dict(schema=1, action='install-server-catalog', operation_id='stand-01',
                                              catalog_sha256=digest(raw), previous_sha256=None))
    assert installed['result'] == 'SERVER_CATALOG_INSTALLED' and THIRD in installed['servers']
    # The public list where nginx reads it.
    spec = importlib.util.spec_from_file_location('list_installer', ROOT / 'deploy/server-list/install.py')
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    anchor_file = tmp_path / 'gateway-routing-anchor.pub'
    anchor_file.write_bytes(base64.b64encode(anchor))
    published = tmp_path / 'state-product-https/config/server-list/servers.json'
    assert installer.install(desk / 'servers.json', published, anchor_file, app=ROOT).sequence == 3
    # 3. The settings application, the real handler, with the third server behind a faked SSH channel.
    spec = importlib.util.spec_from_file_location('stand_http', ROOT / 'deploy/friends/access-api.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'ROOT', root)
    monkeypatch.setattr(module, 'access', access)
    registrations = []

    def ssh(command, *, input, capture_output, timeout):
        record = json.loads(input)
        assert command[-2:] == ['root@192.0.2.40', 'register'] and 'StrictHostKeyChecking=yes' in command
        registrations.append(record['public_key'])
        return SimpleNamespace(returncode=0, stdout=canonical(dict(public_key=record['public_key'], address='10.91.4.7/32', transport='amneziawg-3.1')))
    monkeypatch.setattr(module, 'subprocess', SimpleNamespace(run=ssh, TimeoutExpired=TimeoutError))

    class Ingress(module.Handler):
        """nginx of the stand: the public list on GET, the settings application on POST."""
        def do_GET(self):
            if self.path != '/status/servers.json':
                self.reply(404, {'error': 'not-found'})
                return
            raw = published.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Ingress)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    address = 'http://127.0.0.1:' + str(server.server_port)
    try:
        yield SimpleNamespace(access=access, anchor=anchor, address=address, registrations=registrations, desk=desk,
                              signed_list=signed_list, published=published, root=tmp_path)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def https_of(stand):
    """The program speaks HTTPS to the settings server; on this stand the HTTPS container is stood in for by a forwarder in the process."""
    def forward(request):
        with httpx.Client(base_url=stand.address, timeout=5) as raw:
            reply = raw.request(request.method, request.url.path, content=request.content,
                                headers={name: value for name, value in request.headers.items() if name.lower() not in ('host', 'content-length')})
        return httpx.Response(reply.status_code, content=reply.content, headers={'Content-Type': reply.headers.get('Content-Type', '')})
    return lambda: httpx.Client(base_url='https://stand.invalid', transport=httpx.MockTransport(forward))


def test_the_program_learns_the_third_server_from_the_list_and_gets_its_settings(stand, monkeypatch):
    factory = https_of(stand)
    # 4. The Linux program: the list is fetched, verified with the anchor of the stand and kept.
    store = ServerListStore(stand.root / 'program/server-list', stand.anchor, http_factory=factory)
    assert store.load() is None
    listed = store.refresh()
    assert [server.ident for server in listed.servers] == ['nl-amsterdam-1', 'nl-amsterdam-2', THIRD]
    third = listed.find(THIRD)
    assert (third.name_ru, third.name_en, third.country) == ('Франкфурт', 'Frankfurt', 'de')
    assert store.load().digest == listed.digest and store.refresh() is None, 'the same list again changes nothing'
    # The anchor of the vectors is another key: the list of the stand is nothing to a program with it.
    other = ServerListStore(stand.root / 'program/other', base64.b64decode(VECTORS['anchor']), http_factory=factory)
    assert other.refresh() is None and other.load() is None
    # The program is activated with an invitation and asks the settings of the third server with its own purpose.
    identity = stand.root / 'program/private/identity'
    identity.parent.mkdir(mode=0o700, parents=True)
    anchor_file = stand.root / 'program/update.pub'
    anchor_file.write_bytes(base64.b64encode(stand.anchor))
    owner = FriendsOwner(identity, anchor_file, http_factory=factory)
    owner.activate(stand.access.invite())
    made = owner.configuration(THIRD)
    assert (made.ident, made.country, made.sequence, made.address) == (THIRD, 'de', 7, '10.91.4.7/32')
    assert 'Endpoint = 192.0.2.40:' in made.awg and '"server":"192.0.2.40"' in made.tcp.replace(' ', '')
    assert (identity / 'friends.server-configuration.json').is_file() and not (identity / 'friends.configuration.json').exists()
    assert stand.registrations == [identity_public_key(identity)], 'the third server registered the device once, over SSH'
    # Started again, the program keeps the settings and asks the server for nothing new.
    again = FriendsOwner(identity, anchor_file, http_factory=factory)
    assert again.configuration(THIRD).catalog_hash == made.catalog_hash and len(stand.registrations) == 1
    # The TCP profile of the third server goes through the driver of the program.
    sys.path.insert(0, str(ROOT / 'clients/desktop'))
    import backend
    monkeypatch.setattr(backend, 'operation_directory', lambda: stand.root / 'operations')

    class Driver(backend.LinuxTCP):
        known = []
        live = False

        def profiles(self):
            return [(ident, ident) for ident in self.known]

        def active(self, ident):
            return self.live

        def import_profile(self, profile):
            parsed = backend.parse_tcp(Path(profile).read_text())
            assert parsed['server'] == '192.0.2.40'
            self.known = ['fctcpstand0001']
            return self.known[0]

        def connect(self, ident):
            self.live = True

        def disconnect(self, ident):
            self.live = False

        def healthy(self, ident):
            return self.live
    driver = Driver()
    assert again.connect(THIRD, driver) == dict(profile='fctcpstand0001', country='de', transport='tcp', sequence=7) and driver.live
    # A server the list names but the catalogue does not is a fault of ours, not of the device: the program sees a temporary failure.
    with pytest.raises(Exception) as failure:
        again.configuration('fi-helsinki-1')
    assert 'service_unavailable' in str(failure.value)
    # The private files of the program hold the settings, never the test key or the files of the desk.
    for path in (stand.root / 'program').rglob('*'):
        if path.is_file():
            assert SEED not in path.read_bytes() and base64.b64encode(SEED) not in path.read_bytes()


def identity_public_key(path):
    from device_identity.friends import load_friends_identity
    return load_friends_identity(path, create=False).wireguard_public_key


def test_the_signed_documents_of_the_stand_are_what_every_program_checks(stand):
    """The list and the catalogue signed on the desk pass the same checks the vectors fix for every program."""
    listed = server_list.verify_list(stand.signed_list, stand.anchor)
    assert listed.sequence == 3 and len(listed.servers) == 3
    with pytest.raises(ValueError):
        server_list.verify_list(stand.signed_list, base64.b64decode(VECTORS['anchor']))
    assert json.loads(stand.published.read_bytes()) == stand.signed_list
    catalogue = json.loads((stand.desk / 'catalogue.signed.json').read_bytes())
    sequence, _digest = server_list.verify_catalog(catalogue, stand.anchor)
    assert sequence == 7
    # An older list signed with the same key is refused where it is installed, so the programs never see it.
    spec = importlib.util.spec_from_file_location('list_installer_again', ROOT / 'deploy/server-list/install.py')
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    anchor_file = stand.root / 'gateway-routing-anchor.pub'
    with pytest.raises(ValueError):
        installer.install(stand.desk / 'servers.json', stand.published, anchor_file, app=ROOT)
