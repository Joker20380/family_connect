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
