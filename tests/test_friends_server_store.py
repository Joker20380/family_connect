"""The journal of the servers of the signed list on Linux: its own file, the shared floor, refusals before any network."""
import base64
import copy
import json
import os
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from device_identity.friends import load_friends_identity
from provisioning.friends_store import FriendsConfigurationStore, listed
from provisioning.server_list import CATALOG_DOMAIN

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'tests/vectors/server-list-v1.json').read_bytes())
ANCHOR = base64.b64decode(VECTORS['anchor'])
#: The seed of the vectors (`tests/server_list_vectors.py`), a test key that signs nothing of a release.
SIGNER = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
NAME = 'friends.server-configuration.json'


def sign(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return dict(payload=base64.b64encode(raw).decode(), signature=base64.b64encode(SIGNER.sign(CATALOG_DOMAIN + raw)).decode())


def catalogue():
    return json.loads(base64.b64decode(VECTORS['configurations'][0]['reply']['catalog']['payload']))


@pytest.fixture
def owner(tmp_path):
    path = tmp_path / 'identity'
    device = load_friends_identity(path, create=True)
    store = FriendsConfigurationStore(path, device, ANCHOR, server=True)

    def reply(target='de-frankfurt-1', address='10.91.4.7/32', catalog=None):
        value = copy.deepcopy(VECTORS['configurations'][0]['reply'])
        value.update(device=device.reference, country=target[:2], gateway_id=target, address=address)
        if catalog is not None:
            value['catalog'] = sign(catalog)
        return value
    return path, store, reply


def journal(path):
    return json.loads((path / NAME).read_bytes())


def test_listed_is_the_form_without_the_built_in_servers():
    assert listed('de-frankfurt-1') and listed('nl-amsterdam-3') and listed('fi-helsinki-12')
    assert not listed('nl-amsterdam-1') and not listed('nl-amsterdam-2') and not listed('nl') and not listed('ru')
    assert not listed('DE-frankfurt-1') and not listed('de-frankfurt-0') and not listed('de_frankfurt_1') and not listed(None)


def test_accept_keeps_the_reply_in_its_own_journal_and_resumes_from_its_floor(owner):
    path, store, reply = owner
    seen = []
    first = store.accept('de-frankfurt-1', lambda floor, digest: seen.append((floor, digest)) or reply())
    assert seen == [(0, None)] and first.sequence == 7 and first.ident == 'de-frankfurt-1' and first.country == 'de'
    assert 'DEVICE_CREDENTIAL' not in first.tcp and 'LOCAL_DEVICE_KEY' not in first.awg and 'ASSIGNED_ADDRESS' not in first.awg
    assert (path / NAME).stat().st_mode & 0o777 == 0o600 and list(journal(path)) == ['de-frankfurt-1']
    assert not (path / 'friends.configuration.json').exists() and not (path / 'friends.gateway-configuration.json').exists()
    fresh = FriendsConfigurationStore(path, load_friends_identity(path, create=False), ANCHOR, server=True)
    again = fresh.accept('de-frankfurt-1', lambda floor, digest: seen.append((floor, digest)) or reply())
    assert seen[-1] == (7, first.catalog_hash) and again.catalog_hash == first.catalog_hash


@pytest.mark.parametrize('target', ['nl-amsterdam-1', 'nl-amsterdam-2', 'nl', 'ru', 'DE-frankfurt-1', 'de-frankfurt-0', '../de-frankfurt-1'])
def test_built_in_servers_and_wrong_names_are_refused_before_any_fetch(owner, target):
    path, store, _reply = owner
    with pytest.raises(ValueError):
        store.accept(target, lambda *_: pytest.fail('nothing is fetched for a name the journal does not take'))
    assert not (path / NAME).exists()


def test_an_older_or_another_catalogue_of_the_same_sequence_leaves_the_journal(owner):
    path, store, reply = owner
    store.accept('de-frankfurt-1', lambda *_: reply())
    before = (path / NAME).read_bytes()
    older = dict(catalogue(), sequence=6)
    with pytest.raises(ValueError):
        store.accept('de-frankfurt-1', lambda *_: reply(catalog=older))
    other = catalogue()
    other['gateways'][2]['awg'] = other['gateways'][2]['awg'].replace('Jc = ', 'Jc = 1')
    with pytest.raises(ValueError):
        store.accept('de-frankfurt-1', lambda *_: reply(catalog=other))
    with pytest.raises(ValueError):
        store.accept('de-frankfurt-1', lambda *_: reply(address='10.83.4.7/32'))
    with pytest.raises(ValueError):
        store.accept('nl-amsterdam-3', lambda *_: reply('nl-amsterdam-3', '10.83.4.7/32'))
    assert (path / NAME).read_bytes() == before


def test_a_newer_catalogue_raises_the_shared_floor(owner):
    path, store, reply = owner
    store.accept('de-frankfurt-1', lambda *_: reply())
    newer = dict(catalogue(), sequence=8)
    accepted = store.accept('de-frankfurt-1', lambda *_: reply(catalog=newer))
    assert accepted.sequence == 8
    seen = []
    with pytest.raises(ValueError):
        store.accept('de-frankfurt-1', lambda floor, digest: seen.append(floor) or reply())
    assert seen == [8] and journal(path)['de-frankfurt-1']['catalog'] == sign(newer)


def test_the_journal_holds_the_newest_servers_and_the_oldest_leaves_when_it_is_full(owner):
    path, store, reply = owner
    value = catalogue()
    template = value['gateways'][2]
    servers = []
    for number in range(1, 5):
        gateway = copy.deepcopy(template)
        host = '192.0.2.%d' % (40 + number)
        gateway.update(gateway_id='fi-helsinki-%d' % number, country='fi', network='10.%d.0.0/16' % (100 + number))
        gateway['awg'] = gateway['awg'].replace(template['tcp']['server'], host)
        gateway['tcp']['server'] = host
        servers.append(gateway)
    value['gateways'] = servers
    store.most = 3
    for number in range(1, 5):
        store.accept('fi-helsinki-%d' % number, lambda *_, n=number: reply('fi-helsinki-%d' % n, '10.%d.0.2/32' % (100 + n), value))
    assert list(journal(path)) == ['fi-helsinki-2', 'fi-helsinki-3', 'fi-helsinki-4']
    # A server asked again moves to the end, nothing else leaves.
    store.accept('fi-helsinki-2', lambda *_: reply('fi-helsinki-2', '10.102.0.2/32', value))
    assert list(journal(path)) == ['fi-helsinki-3', 'fi-helsinki-4', 'fi-helsinki-2']


def test_a_damaged_journal_is_refused_before_the_network(owner):
    path, store, reply = owner
    store.accept('de-frankfurt-1', lambda *_: reply())
    data = journal(path)
    data['nl-amsterdam-1'] = data['de-frankfurt-1']
    (path / NAME).write_bytes(json.dumps(data).encode())
    with pytest.raises(ValueError):
        store.accept('de-frankfurt-1', lambda *_: pytest.fail('nothing is fetched over a damaged journal'))
    os.chmod(path / NAME, 0o600)
