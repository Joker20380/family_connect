import base64
import hashlib
import json
from pathlib import Path

import pytest

from provisioning import server_list
from tests import server_list_vectors

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'tests/vectors/server-list-v1.json'
VECTORS = json.loads(FILE.read_bytes())
ANCHOR = base64.b64decode(VECTORS['anchor'])


def test_the_vectors_are_the_ones_the_builder_makes():
    assert FILE.read_text() == server_list_vectors.text()


def previous(sample, envelope):
    value = sample.get('previous_hash')
    return hashlib.sha256(base64.b64decode(envelope['payload'])).hexdigest() if value == 'SAME' else value


@pytest.mark.parametrize('sample', VECTORS['lists'], ids=lambda sample: sample['name'])
def test_lists(sample):
    options = dict(floor=sample['floor'], previous_hash=previous(sample, sample['envelope']))
    if not sample['valid']:
        with pytest.raises(ValueError):
            server_list.verify_list(sample['envelope'], ANCHOR, **options)
        return
    listed = server_list.verify_list(sample['envelope'], ANCHOR, **options)
    assert [server.ident for server in listed.servers] == sample['ids']
    assert listed.find(sample['ids'][0]).country == sample['ids'][0][:2] and listed.find('ru') is None


def test_a_list_names_and_places_every_server():
    listed = server_list.verify_list(VECTORS['lists'][0]['envelope'], ANCHOR)
    third = listed.find('de-frankfurt-1')
    assert (third.name_ru, third.name_en, third.latitude, third.longitude) == ('Франкфурт', 'Frankfurt', 50.11, 8.68)
    assert listed.sequence == 3 and len(listed.digest) == 64


def test_another_key_signs_nothing():
    with pytest.raises(ValueError):
        server_list.verify_list(VECTORS['lists'][0]['envelope'], bytes(32))


@pytest.mark.parametrize('sample', VECTORS['configurations'], ids=lambda sample: sample['name'])
def test_configurations(sample):
    arguments = (sample['reply'], ANCHOR, VECTORS['device'], sample['target'], base64.b64decode(VECTORS['wireguard_key']))
    options = dict(floor=sample['floor'], previous_hash=sample.get('previous_hash'))
    if not sample['valid']:
        with pytest.raises(ValueError):
            server_list.verify_configuration(*arguments, **options)
        return
    made = server_list.verify_configuration(*arguments, **options)
    assert made.ident == sample['target'] and made.country == sample['target'][:2] and made.sequence == 7
    assert sample['reply']['tcp_id'] in made.tcp and 'DEVICE_CREDENTIAL' not in made.tcp
    assert 'Address = ' + sample['reply']['address'] in made.awg and 'LOCAL_DEVICE_KEY' not in made.awg
    assert made.tcp not in repr(made) and made.awg not in repr(made)
    assert server_list.verify_catalog(sample['reply']['catalog'], ANCHOR) == (made.sequence, made.catalog_hash)


def test_the_built_in_servers_have_the_form_of_a_server():
    assert all(server_list.IDENT.fullmatch(target) for target in server_list.BUILT_IN)
    assert not server_list.IDENT.fullmatch('ru') and not server_list.IDENT.fullmatch('nl')


def test_the_signing_script_signs_what_the_programs_accept(tmp_path):
    import os
    import subprocess
    import sys
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    seed = bytes(range(1, 33))
    key = tmp_path / 'key'
    key.write_bytes(seed)
    key.chmod(0o600)
    anchor = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes_raw()
    payload = base64.b64decode(VECTORS['lists'][0]['envelope']['payload'])
    source = tmp_path / 'list.json'
    source.write_bytes(payload)

    def sign(output, *more):
        return subprocess.run([sys.executable, str(ROOT / 'scripts/sign_server_list.py'), '--key', str(key), '--input', str(source),
                               '--output', str(output), *more], capture_output=True, text=True, cwd=ROOT,
                              env=dict(os.environ, PYTHONPATH=str(ROOT)))
    done = sign(tmp_path / 'signed.json')
    assert done.returncode == 0 and 'de-frankfurt-1' in done.stdout, done.stderr
    assert (tmp_path / 'signed.json').stat().st_mode & 0o777 == 0o600
    listed = server_list.verify_list(json.loads((tmp_path / 'signed.json').read_bytes()), anchor)
    assert listed.sequence == 3 and len(listed.servers) == 3
    assert sign(tmp_path / 'signed.json').returncode != 0, 'a signed list is never written over'
    assert sign(tmp_path / 'again.json', '--previous', str(tmp_path / 'signed.json')).returncode != 0, 'the same sequence is not signed twice'
    assert not (tmp_path / 'again.json').exists()
    source.write_bytes(payload.replace(b'"sequence":3', b'"sequence":4'))
    assert sign(tmp_path / 'next.json', '--previous', str(tmp_path / 'signed.json')).returncode == 0
    source.write_bytes(payload.replace(b'de-frankfurt-1', b'DE-frankfurt-1'))
    assert sign(tmp_path / 'wrong.json').returncode != 0 and not (tmp_path / 'wrong.json').exists()
