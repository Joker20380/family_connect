"""The public list on Linux: fetched, kept, read again; a failure leaves the list of before; the load of every server."""
import base64
import json
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from provisioning import server_list_store
from provisioning.server_list import LIST_DOMAIN
from provisioning.server_list_store import ServerListStore, verified_loads

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'tests/vectors/server-list-v1.json').read_bytes())
ANCHOR = base64.b64decode(VECTORS['anchor'])
LISTS = {sample['name']: sample['envelope'] for sample in VECTORS['lists']}
SIGNER = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))


def signed(sequence, *idents):
    servers = [dict(id=ident, country=ident[:2], name=dict(ru=ident, en=ident), place=[50, 8]) for ident in idents]
    raw = json.dumps(dict(schema=1, sequence=sequence, servers=servers), sort_keys=True, separators=(',', ':')).encode()
    return dict(payload=base64.b64encode(raw).decode(), signature=base64.b64encode(SIGNER.sign(LIST_DOMAIN + raw)).decode())


@pytest.fixture
def stand(tmp_path):
    answers = {}

    def route(request):
        assert request.method == 'GET' and request.headers['Cache-Control'] == 'no-cache'
        answer = answers[request.url.path]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, httpx.Response):
            return answer
        return httpx.Response(200, json=answer)
    factory = lambda: httpx.Client(base_url='https://pilot.invalid', transport=httpx.MockTransport(route))
    return tmp_path / 'family-connect', answers, factory


def test_fetched_kept_and_read_again(stand):
    directory, answers, factory = stand
    store = ServerListStore(directory, ANCHOR, http_factory=factory)
    assert store.load() is None and store.floor() == (0, None)
    answers['/status/servers.json'] = LISTS['three-servers']
    listed = store.refresh()
    assert listed is not None and listed.sequence == 3 and [server.ident for server in listed.servers] == ['nl-amsterdam-1', 'nl-amsterdam-2', 'de-frankfurt-1']
    assert listed.find('de-frankfurt-1').name_ru == 'Франкфурт' and listed.find('de-frankfurt-1').latitude == 50.11
    assert (directory / 'server-list.json').stat().st_mode & 0o777 == 0o600 and store.floor() == (3, listed.digest)
    assert store.load() == listed
    # The same list again changes nothing.
    assert store.refresh() is None and store.load() == listed
    answers['/status/servers.json'] = LISTS['one-server']
    newer = store.refresh()
    assert newer is not None and newer.sequence == 4 and [server.ident for server in newer.servers] == ['de-frankfurt-1']
    assert ServerListStore(directory, ANCHOR, http_factory=factory).load() == newer


@pytest.mark.parametrize('answer', [
    LISTS['three-servers'],                       # older than the floor
    signed(4, 'nl-amsterdam-1'),                  # another list of the same sequence
    signed(5, 'nl-amsterdam-1', 'NL-amsterdam-2'),  # a newer list with a wrong name
    dict(LISTS['one-server'], signature=LISTS['three-servers']['signature']),  # another signature
    dict(payload='x' * 20000, signature='x'),     # too large
    'not a list',
    httpx.Response(500, text='x'),
    httpx.Response(200, content=b'{'),
    httpx.ConnectError('no network'),
    httpx.ReadTimeout('slow'),
], ids=['older', 'same-sequence-other-list', 'wrong-name', 'other-signature', 'too-large', 'text', 'http-500', 'broken-json', 'no-network', 'timeout'])
def test_a_failed_fetch_leaves_the_list_of_before(stand, answer):
    directory, answers, factory = stand
    store = ServerListStore(directory, ANCHOR, http_factory=factory)
    answers['/status/servers.json'] = LISTS['one-server']
    before = store.refresh()
    files = {name: (directory / name).read_bytes() for name in ('server-list.json', 'server-list.floor.json')}
    answers['/status/servers.json'] = answer
    assert store.refresh() is None
    assert {name: (directory / name).read_bytes() for name in files} == files and store.load() == before


def test_another_key_and_damaged_files_offer_no_list(stand):
    directory, answers, factory = stand
    store = ServerListStore(directory, ANCHOR, http_factory=factory)
    answers['/status/servers.json'] = LISTS['three-servers']
    assert ServerListStore(directory, bytes(32), http_factory=factory).refresh() is None and not directory.exists()
    assert store.refresh() is not None
    (directory / 'server-list.json').write_bytes(b'{"payload":"' + b'A' * 40 + b'","signature":"' + b'A' * 88 + b'"}')
    assert store.load() is None
    assert store.refresh() is not None and store.load() is not None, 'the same list is taken again after a damaged file'
    # A lost floor is no reason to refuse the saved list: the list itself still verifies.
    (directory / 'server-list.floor.json').unlink()
    assert store.load() is not None and store.floor() == (0, None)


def sample(country, gateway_id=None, **changes):
    value = dict(country=country, observed_at=1000, cpu_percent=30, rx_mbps=80, tx_mbps=75, capacity_mbps=100)
    if gateway_id is not None:
        value['gateway_id'] = gateway_id
    value.update(changes)
    return value


def test_the_load_of_every_server_of_the_document():
    document = dict(schema=1, gateways={'nl': sample('nl'), 'ru': sample('ru', cpu_percent=10, rx_mbps=1, tx_mbps=2)},
                    nodes={'nl-amsterdam-2': sample('nl', 'nl-amsterdam-2', cpu_percent=20, rx_mbps=1, tx_mbps=1),
                           'de-frankfurt-1': sample('de', 'de-frankfurt-1', cpu_percent=60, rx_mbps=1, tx_mbps=1),
                           'de-berlin-1': sample('nl', 'de-berlin-1'),  # under another country
                           'fi-helsinki-1': sample('fi', 'fi-helsinki-2'),  # named for another server
                           'DE-berlin-2': sample('de', 'DE-berlin-2'),  # not the form of an identifier
                           'se-stockholm-1': sample('se', 'se-stockholm-1', observed_at=900),  # stale
                           'no-oslo-1': 'x'})
    loads = verified_loads(json.dumps(document).encode(), 1010)
    assert set(loads) == {'nl', 'ru', 'nl-amsterdam-2', 'de-frankfurt-1'}
    assert loads['de-frankfurt-1']['percent'] == 60 and loads['de-frankfurt-1']['country'] == 'de-frankfurt-1'
    assert loads['nl-amsterdam-2']['percent'] == 20 and loads['nl']['percent'] == 80 and loads['ru']['percent'] == 10
    assert verified_loads(json.dumps(dict(schema=1, gateways={})).encode(), 1010) == {}
    for wrong in (dict(schema=2, gateways={}), dict(schema=1, gateways={}, nodes=[]), dict(schema=1, gateways=[])):
        with pytest.raises(ValueError):
            verified_loads(json.dumps(wrong).encode(), 1010)
    with pytest.raises(ValueError):
        verified_loads(b' ' * 8193, 1010)


def test_the_loads_are_fetched_from_the_same_server(stand):
    directory, answers, factory = stand
    store = ServerListStore(directory, ANCHOR, http_factory=factory)
    import time
    answers['/status/server-load.json'] = dict(schema=1, gateways={}, nodes={'de-frankfurt-1': sample('de', 'de-frankfurt-1', observed_at=time.time(), cpu_percent=5, rx_mbps=1, tx_mbps=1)})
    assert store.loads()['de-frankfurt-1']['percent'] == 5
    answers['/status/server-load.json'] = httpx.Response(503, text='x')
    with pytest.raises(ValueError):
        store.loads()
    assert server_list_store.LOAD_PATH == '/status/server-load.json' and server_list_store.LIST_PATH == '/status/servers.json'
