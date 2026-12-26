"""The servers a program offers, learned from signed documents instead of its own code.

Two documents, both signed offline with the key that already signs the invited-test templates:

* the public list (`/status/servers.json`): which servers exist, what they are called and where
  they are. It holds no address, key or credential, so anyone may read it. A program that has
  never fetched one offers the servers it was built with.
* the server catalogue (schema 4): the templates of every server of the list, sent only in the
  authenticated reply to `/friends/server-configuration/<id>`.

A program keeps the highest sequence it has verified and refuses an older document, and a
different document with the same sequence. Nothing here authorizes a device or applies a VPN.
"""
import base64
import hashlib
import ipaddress
import json
import re
import unicodedata
import uuid
from dataclasses import dataclass

from clients.desktop import profile_config

LIST_DOMAIN = b'family-connect/server-list/v1\0'
CATALOG_DOMAIN = b'family-connect/invited-test/v1\0'
MAX_SEQUENCE = 9007199254740991
MAX_SERVERS = 16
#: Two letters of the country, a place, a number: `nl-amsterdam-1`, `de-frankfurt-12`.
IDENT = re.compile(r'[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?')
#: What every program offers before it has seen a list.
BUILT_IN = ('nl-amsterdam-1', 'nl-amsterdam-2')


def require(ok):
    if not ok:
        raise ValueError('Invalid server document')


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: require(False), parse_float=_decimal)


def _decimal(token):
    # Plain decimal notation with at most six places, so that every program reads the same number.
    require(re.fullmatch(r'-?(0|[1-9][0-9]{0,2})(\.[0-9]{1,6})?', token) is not None)
    return float(token)


def fields(value, names):
    require(type(value) is dict and set(value) == set(names.split()))


def ident(value):
    require(type(value) is str and IDENT.fullmatch(value) is not None)
    return value


def _name(value):
    require(type(value) is str and 1 <= len(value) <= 40 and value == value.strip() and '  ' not in value)
    require(unicodedata.normalize('NFC', value) == value)
    # Letters, digits, a space, a hyphen and a full stop: nothing that could draw a control, a link or another script's look-alike mark.
    require(all(unicodedata.category(character) in ('Lu', 'Ll', 'Lt', 'Lo', 'Nd') or character in ' -.' for character in value))
    return value


def _number(value, limit):
    require(type(value) in (int, float) and not isinstance(value, bool) and -limit <= value <= limit)
    return float(value)


def _envelope(envelope, anchor, domain):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    require(type(anchor) is bytes and len(anchor) == 32)
    fields(envelope, 'payload signature')
    require(type(envelope['payload']) is str and type(envelope['signature']) is str)
    require(len(json.dumps(envelope).encode()) <= 16384)
    raw = base64.b64decode(envelope['payload'], validate=True)
    require(0 < len(raw) <= 8192 and base64.b64encode(raw).decode() == envelope['payload'])
    signature = base64.b64decode(envelope['signature'], validate=True)
    require(len(signature) == 64 and base64.b64encode(signature).decode() == envelope['signature'])
    Ed25519PublicKey.from_public_bytes(anchor).verify(signature, domain + raw)
    return raw


def _sequence(value, raw, floor, previous_hash):
    require(type(floor) is int and 0 <= floor <= MAX_SEQUENCE)
    sequence = value['sequence']
    require(type(sequence) is int and max(1, floor) <= sequence <= MAX_SEQUENCE)
    digest = hashlib.sha256(raw).hexdigest()
    if previous_hash is not None:
        require(type(previous_hash) is str and re.fullmatch('[0-9a-f]{64}', previous_hash))
        require(sequence != floor or digest == previous_hash)
    return sequence, digest


@dataclass(frozen=True)
class Server:
    ident: str
    country: str
    name_ru: str
    name_en: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class ServerList:
    sequence: int
    digest: str
    servers: tuple

    def find(self, target):
        return next((server for server in self.servers if server.ident == target), None)


def check_list(raw, floor=0, previous_hash=None):
    """The payload of a public list, already authenticated."""
    try:
        require(type(raw) is bytes and 0 < len(raw) <= 8192)
        value = parse(raw.decode('utf-8'))
        fields(value, 'schema sequence servers')
        require(type(value['schema']) is int and value['schema'] == 1)
        sequence, digest = _sequence(value, raw, floor, previous_hash)
        require(type(value['servers']) is list and 1 <= len(value['servers']) <= MAX_SERVERS)
        servers = []
        for item in value['servers']:
            fields(item, 'id country name place')
            target = ident(item['id'])
            require(all(server.ident != target for server in servers))
            require(type(item['country']) is str and item['country'] == target[:2])
            fields(item['name'], 'ru en')
            require(type(item['place']) is list and len(item['place']) == 2)
            servers.append(Server(target, item['country'], _name(item['name']['ru']), _name(item['name']['en']),
                                  _number(item['place'][0], 90), _number(item['place'][1], 180)))
        return ServerList(sequence, digest, tuple(servers))
    except Exception:
        raise ValueError('Invalid server list') from None


def verify_list(envelope, anchor, *, floor=0, previous_hash=None):
    """A public list as it was fetched. Raises on anything but a list this program may show."""
    try:
        return check_list(_envelope(envelope, anchor, LIST_DOMAIN), floor, previous_hash)
    except Exception:
        raise ValueError('Invalid server list') from None


def _network(value):
    require(type(value) is str)
    network = ipaddress.IPv4Network(value)
    # A /16 of the private 10.0.0.0/8, as the two first servers have: 10.83.0.0/16.
    require(str(network) == value and network.prefixlen == 16 and value.startswith('10.') and 0 < int(value.split('.')[1]) < 255)
    return network


def check_catalog(raw, floor=0, previous_hash=None):
    """The payload of a server catalogue, already authenticated: {id: (tcp, awg, network)}."""
    require(type(raw) is bytes and 0 < len(raw) <= 8192)
    value = parse(raw.decode('utf-8'))
    fields(value, 'schema sequence access gateways')
    require(type(value['schema']) is int and value['schema'] == 4 and value['access'] == 'invite-test')
    sequence, digest = _sequence(value, raw, floor, previous_hash)
    gateways = value['gateways']
    require(type(gateways) is list and 1 <= len(gateways) <= MAX_SERVERS)
    profiles = {}
    sample = base64.b64encode(bytes([1]) * 32).decode()
    for gateway in gateways:
        fields(gateway, 'country tcp awg gateway_id network')
        target = ident(gateway['gateway_id'])
        require(target not in profiles and type(gateway['country']) is str and gateway['country'] == target[:2])
        network = _network(gateway['network'])
        tcp = gateway['tcp']
        fields(tcp, 'type server port id public_key server_name short_id')
        require(tcp['id'] == 'DEVICE_CREDENTIAL')
        parsed = profile_config.parse_tcp(json.dumps({**tcp, 'id': '11111111-1111-4111-8111-111111111111'}))
        host = ipaddress.IPv4Address(parsed['server'])
        require(not host.is_loopback and 0 < int(str(host).split('.')[0]) < 224)
        require(any(base64.urlsafe_b64decode(parsed['public_key'] + '=')))
        awg = gateway['awg']
        require(type(awg) is str and len(awg.encode()) <= 8192)
        require(awg.count('LOCAL_DEVICE_KEY') == awg.count('ASSIGNED_ADDRESS') == 1)
        require(re.search(r'(?m)^PrivateKey = LOCAL_DEVICE_KEY$', awg) and re.search(r'(?m)^Address = ASSIGNED_ADDRESS$', awg))
        address = str(network.network_address + 2) + '/32'
        parts = profile_config.parse(awg.replace('LOCAL_DEVICE_KEY', sample).replace('ASSIGNED_ADDRESS', address),
                                     allow_awg=True, allow_awg31=True)
        face = parts['Interface']
        require({'HeaderProtectionKey', 'ContentPaddingAddition'} <= set(face))
        require(int(face['Jc']) >= 1 and int(face['Jmin']) >= 1 and int(face['Jmax']) >= 1)
        endpoint = parts['Peer']['Endpoint'].rsplit(':', 1)[0]
        # One server, one address: both ways of a server lead to it, and no two servers share one.
        require(endpoint == parsed['server'] and all(other[0]['server'] != endpoint for other in profiles.values()))
        profiles[target] = (tcp, awg, network)
    return sequence, digest, profiles


@dataclass(frozen=True)
class ServerConfiguration:
    ident: str
    country: str
    sequence: int
    catalog_hash: str
    address: str
    # These contain device credentials: callers must keep them out of logs and IPC.
    tcp: str
    awg: str

    def __repr__(self):
        return f'ServerConfiguration(ident={self.ident!r}, sequence={self.sequence})'


def verify_catalog(envelope, anchor, *, floor=0, previous_hash=None):
    """Only the sequence and the hash of a catalogue, to keep as a floor."""
    try:
        sequence, digest, _profiles = check_catalog(_envelope(envelope, anchor, CATALOG_DOMAIN), floor, previous_hash)
        return sequence, digest
    except Exception:
        raise ValueError('Invalid server catalogue') from None


def verify_configuration(reply, anchor, device, target, wireguard_key, *, floor=0, previous_hash=None):
    """The reply to `/friends/server-configuration/<target>`, turned into the two profiles of this device."""
    try:
        ident(target)
        fields(reply, 'device country address tcp_id catalog gateway_id')
        require(reply['device'] == device and reply['gateway_id'] == target and reply['country'] == target[:2])
        sequence, digest, profiles = check_catalog(_envelope(reply['catalog'], anchor, CATALOG_DOMAIN), floor, previous_hash)
        require(target in profiles)
        tcp, awg, network = profiles[target]
        address = reply['address']
        require(type(address) is str)
        interface = ipaddress.IPv4Interface(address)
        require(str(interface) == address and interface.network.prefixlen == 32 and interface.ip in network)
        require(interface.ip not in (network.network_address, network.network_address + 1, network.broadcast_address))
        credential = reply['tcp_id']
        require(type(credential) is str and str(uuid.UUID(credential)) == credential and uuid.UUID(credential).int != 0)
        require(type(wireguard_key) is bytes and len(wireguard_key) == 32)
        tcp = json.dumps({**tcp, 'id': credential}, separators=(',', ':'))
        awg = profile_config.validate(awg.replace('LOCAL_DEVICE_KEY', base64.b64encode(wireguard_key).decode())
                                      .replace('ASSIGNED_ADDRESS', address), allow_awg=True, allow_awg31=True)
        return ServerConfiguration(target, target[:2], sequence, digest, address, tcp, awg)
    except Exception:
        raise ValueError('Invalid server configuration') from None
