"""deploy/server-list/install.py: the signed public list goes where nginx reads it, only when it verifies and is newer."""
import base64
import importlib.util
import json
from pathlib import Path
import stat

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'tests/vectors/server-list-v1.json').read_bytes())
spec = importlib.util.spec_from_file_location('list_installer', ROOT / 'deploy/server-list/install.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


def envelope(name):
    return next(sample['envelope'] for sample in VECTORS['lists'] if sample['name'] == name)


@pytest.fixture
def stand(tmp_path):
    anchor = tmp_path / 'anchor.pub'
    anchor.write_bytes(VECTORS['anchor'].encode())
    destination = tmp_path / 'config' / 'server-list' / 'servers.json'

    def source(name, raw=None):
        path = tmp_path / (name + '.json')
        path.write_bytes(raw if raw is not None else json.dumps(envelope(name)).encode())
        return path
    return anchor, destination, source


def test_the_list_is_installed_readable_and_only_replaced_by_a_newer_one(stand):
    anchor, destination, source = stand
    listed = installer.install(source('three-servers'), destination, anchor, app=ROOT)
    assert [server.ident for server in listed.servers] == ['nl-amsterdam-1', 'nl-amsterdam-2', 'de-frankfurt-1'] and listed.sequence == 3
    assert stat.S_IMODE(destination.stat().st_mode) == 0o644, 'the list is public'
    assert json.loads(destination.read_bytes()) == envelope('three-servers')
    for name in ('three-servers', 'same-sequence-same-list'):
        with pytest.raises(ValueError):
            installer.install(source(name), destination, anchor, app=ROOT)
    assert json.loads(destination.read_bytes()) == envelope('three-servers')
    assert installer.install(source('one-server'), destination, anchor, app=ROOT).sequence == 4
    assert json.loads(destination.read_bytes()) == envelope('one-server')
    with pytest.raises(ValueError):
        installer.install(source('three-servers'), destination, anchor, app=ROOT), 'the older list never comes back'
    assert not destination.with_suffix('.pending').exists()


def test_a_list_of_another_key_or_a_damaged_one_is_not_installed(stand):
    anchor, destination, source = stand
    other = Ed25519PrivateKey.from_private_bytes(bytes([9]) * 32)
    raw = base64.b64decode(envelope('three-servers')['payload'])
    foreign = dict(payload=envelope('three-servers')['payload'], signature=base64.b64encode(other.sign(b'family-connect/server-list/v1\0' + raw)).decode())
    for wrong in (json.dumps(foreign).encode(), b'{', b'x' * 16385, json.dumps(VECTORS['configurations'][0]['reply']['catalog']).encode()):
        with pytest.raises(ValueError):
            installer.install(source('wrong', wrong), destination, anchor, app=ROOT)
    assert not destination.exists() and not destination.parent.exists() or not any(destination.parent.iterdir())
