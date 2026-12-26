"""The public list of servers on Linux: fetched, verified, kept in plain files of the user, and the load of its servers.

The list holds no address, key or credential, so it lives beside the other settings of the window,
not in the private identity directory. A list is kept only when it verifies with the anchor key
against the saved floor: an older list, or another list of the same sequence, leaves the list of
before. Nothing here authorizes a device or applies a VPN.
"""
import json
import math
import os
import re
import secrets
from pathlib import Path

import httpx

from . import server_list

ADDRESS = 'https://185.251.89.19:8443'
LIST_PATH = '/status/servers.json'
LOAD_PATH = '/status/server-load.json'
NAME = 'server-list.json'
FLOOR = 'server-list.floor.json'
#: An envelope is at most 16384 bytes (`server_list._envelope`); the floor record is a few dozen.
LIMIT = 16384
HEADERS = {'Accept': 'application/json', 'Cache-Control': 'no-cache'}


def _read(path, limit):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as source:
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Server list file too large')
    return raw


def _write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name('.' + path.name + '-' + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary.exists():
            temporary.unlink()


class ServerListStore:
    def __init__(self, directory, anchor, *, http_factory=None):
        server_list.require(type(anchor) is bytes and len(anchor) == 32)
        self.directory, self.anchor = Path(directory), anchor
        self.http_factory = http_factory or (lambda: httpx.Client(base_url=ADDRESS, timeout=5, follow_redirects=False))

    def floor(self):
        """The highest sequence verified so far and the digest of that list; (0, None) before the first list."""
        try:
            record = json.loads(_read(self.directory / FLOOR, 1024))
            server_list.fields(record, 'schema sequence digest')
            sequence, digest = record['sequence'], record['digest']
            server_list.require(record['schema'] == 1 and type(sequence) is int and 1 <= sequence <= server_list.MAX_SEQUENCE)
            server_list.require(type(digest) is str and re.fullmatch('[0-9a-f]{64}', digest) is not None)
            return sequence, digest
        except (OSError, ValueError, TypeError):
            return 0, None

    def load(self):
        """The saved list, or None when there is none or it does not verify against the floor."""
        try:
            envelope = json.loads(_read(self.directory / NAME, LIMIT))
            sequence, digest = self.floor()
            return server_list.verify_list(envelope, self.anchor, floor=sequence, previous_hash=digest)
        except (OSError, ValueError, TypeError):
            return None

    def refresh(self):
        """Fetch the list and keep it when it is newer than the floor; the new list, or None when nothing changed or failed."""
        sequence, digest = self.floor()
        try:
            with self.http_factory() as http:
                response = http.get(LIST_PATH, headers=HEADERS)
                server_list.require(response.status_code == 200 and len(response.content) <= LIMIT)
                envelope = json.loads(response.content)
            listed = server_list.verify_list(envelope, self.anchor, floor=sequence, previous_hash=digest)
        except Exception:
            return None
        if listed.digest == digest and self.load() is not None:
            return None
        try:
            _write(self.directory / NAME, json.dumps(envelope, separators=(',', ':')).encode())
            _write(self.directory / FLOOR, json.dumps(dict(schema=1, sequence=listed.sequence, digest=listed.digest)).encode())
        except OSError:
            return None
        return listed

    def loads(self):
        """The load of every server named in the load document, by identifier; `ru` and `nl` as before."""
        import time
        with self.http_factory() as http:
            response = http.get(LOAD_PATH, headers=HEADERS)
            server_list.require(response.status_code == 200)
            return verified_loads(response.content, time.time())


def _sample(sample, country, gateway_id, now):
    """One server of the load document, as `clients/desktop/backend.verified_server_load` reads it."""
    if not isinstance(sample, dict):
        raise ValueError('Invalid gateway sample')
    if sample['country'] != country:
        raise ValueError('Wrong gateway')
    if gateway_id is not None and sample.get('gateway_id') != gateway_id:
        raise ValueError('Wrong gateway identity')

    def number(key, minimum=0, maximum=1e12):
        value = sample[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError('Invalid load value')
        return value
    observed = number('observed_at')
    if not -15 <= now - observed <= 45:
        raise ValueError('Stale load sample')
    cpu = number('cpu_percent', 0, 100)
    rx = number('rx_mbps')
    tx = number('tx_mbps')
    capacity = sample.get('capacity_mbps')
    if capacity is not None:
        capacity = number('capacity_mbps', .001, 1e9)
    direction = sample.get('capacity_direction', 'duplex')
    if direction not in ('duplex', 'egress'):
        raise ValueError('Invalid capacity direction')
    used = tx if direction == 'egress' else max(rx, tx)
    percent = min(100, max(cpu, 100 * used / capacity)) if capacity else None
    basis = sample.get('capacity_basis', 'configured')
    return dict(country=gateway_id or country, observed_at=observed, cpu=cpu, rx=rx, tx=tx, percent=percent,
                estimated=basis in ('provider-default-estimate', 'operator-assumed-capacity'),
                capacity=capacity, direction=direction, capacity_basis=basis)


def verified_loads(payload, now):
    """Every server of the load document: `gateways.ru`, `gateways.nl` and every node whose name has the form of an identifier.

    A missing, stale or malformed server is left out, never shown as zero load. A node under another country is left out.
    """
    if len(payload) > 8192:
        raise ValueError('Invalid load sample')
    value = json.loads(payload)
    if value.get('schema') != 1:
        raise ValueError('Invalid load schema')
    gateways, nodes = value.get('gateways', {}), value.get('nodes', {})
    if not isinstance(gateways, dict) or not isinstance(nodes, dict):
        raise ValueError('Invalid node samples')
    result = {}
    for country in ('ru', 'nl'):
        if country in gateways:
            try:
                result[country] = _sample(gateways[country], country, None, now)
            except (ValueError, KeyError, TypeError):
                continue
    for gateway_id, sample in nodes.items():
        if type(gateway_id) is not str or server_list.IDENT.fullmatch(gateway_id) is None:
            continue
        try:
            result[gateway_id] = _sample(sample, gateway_id[:2], gateway_id, now)
        except (ValueError, KeyError, TypeError):
            continue
    return result
