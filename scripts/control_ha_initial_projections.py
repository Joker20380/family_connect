"""Read-only semantic boundary for the pinned support worker's two projections."""
from copy import deepcopy
import ipaddress
import re

from scripts.control_ha_initial import require

NAMES = frozenset(('support-bindings', 'support-threads'))
STATES = ('verified', 'revoked', 'unregistered', 'support_not_enrolled')


def business(anchor, current):
    expected = {name:value for name,value in anchor['records'].items() if name not in NAMES}
    observed = {name:value for name,value in current['records'].items() if name not in NAMES}
    introduced = {}
    if 'inbox' not in expected and 'inbox' in observed:
        require(not any(name.startswith('message:') for name in expected) and current['startup_inbox'] == {},
                'INITIAL_INBOX_MIGRATION_SCOPE')
        introduced['inbox'] = observed.pop('inbox')
    require(expected == observed, 'INITIAL_EXISTING_DATA_CHANGED')
    return introduced


def hexadecimal(value, length):
    return type(value) is str and re.fullmatch('[0-9a-f]{'+str(length)+'}', value) is not None


def device(value):
    require(type(value) is dict and set(value) == {'pseudonym', 'device', 'public', 'state'},
            'INITIAL_PROJECTION_DEVICE_SCHEMA')
    require(hexadecimal(value['pseudonym'], 64) and hexadecimal(value['device'], 32) and
            value['state'] in STATES and (value['public'] is None or hexadecimal(value['public'], 128)) and
            (value['state'] != 'verified' or value['public'] is not None), 'INITIAL_PROJECTION_DEVICE')


def snapshot(value, public, *, now=None):
    require(type(value) is dict and set(value) ==
            {'schema', 'sequence', 'expires_at', 'sender_public', 'node', 'devices'}, 'INITIAL_PROJECTION_SCHEMA')
    require(type(value['schema']) is int and value['schema'] == 1 and type(value['sequence']) is int and
            1 <= value['sequence'] <= 2**53-1 and type(value['expires_at']) is int and value['expires_at'] > 0 and
            value['sender_public'] == public, 'INITIAL_PROJECTION_SENDER_SEQUENCE')
    node = value['node']
    require(type(node) is dict and set(node) == {'host', 'port', 'public_key', 'expires_at'} and
            type(node['expires_at']) is int and node['expires_at'] == value['expires_at'] and
            type(node['port']) is int and 1 <= node['port'] <= 65535 and hexadecimal(node['public_key'], 128) and
            type(node['host']) is str and str(ipaddress.IPv4Address(node['host'])) == node['host'],
            'INITIAL_PROJECTION_NODE')
    if now is not None:
        require(now < value['expires_at'] <= now+120, 'INITIAL_PROJECTION_EXPIRED')
    require(type(value['devices']) is list and len(value['devices']) <= 550, 'INITIAL_PROJECTION_DEVICE_LIMIT')
    pseudonyms, devices, addresses = set(), set(), set()
    from messenger.codec import address
    for item in value['devices']:
        device(item)
        require(item['pseudonym'] not in pseudonyms and item['device'] not in devices,
                'INITIAL_PROJECTION_AMBIGUOUS')
        pseudonyms.add(item['pseudonym'])
        devices.add(item['device'])
        if item['public'] is not None:
            selected = address(bytes.fromhex(item['public']))
            require(selected not in addresses, 'INITIAL_PROJECTION_AMBIGUOUS')
            addresses.add(selected)


def threads(value, public):
    require(type(value) is dict and len(value) <= 10000, 'INITIAL_THREAD_SCHEMA')
    devices, identities = set(), set()
    for pseudonym, pin in value.items():
        require(type(pin) is dict and set(pin) == {'pseudonym', 'device', 'public', 'state', 'blocked'},
                'INITIAL_THREAD_SCHEMA')
        device({name: member for name, member in pin.items() if name != 'blocked'})
        require(pin['pseudonym'] == pseudonym and pin['state'] == 'verified' and pin['public'] != public and
                pin['blocked'] in (None, 'identity_changed', 'revoked'), 'INITIAL_THREAD_PIN')
        require(pin['device'] not in devices and pin['public'] not in identities, 'INITIAL_THREAD_AMBIGUOUS')
        devices.add(pin['device'])
        identities.add(pin['public'])


def validate(value, public):
    require(type(value) is dict and set(value) <= NAMES, 'INITIAL_PROJECTION_SET')
    if 'support-bindings' in value:
        snapshot(value['support-bindings'], public)
    if 'support-threads' in value:
        threads(value['support-threads'], public)


def advance(prior, document, public):
    validate(prior, public)
    snapshot(document, public)
    previous = prior.get('support-bindings')
    if previous is not None:
        require(document['sequence'] >= previous['sequence'], 'INITIAL_PROJECTION_SEQUENCE_ROLLBACK')
        if document['sequence'] == previous['sequence']:
            require(document == previous, 'INITIAL_PROJECTION_SEQUENCE_CONFLICT')
            return deepcopy(prior)
    pinned = deepcopy(prior.get('support-threads', {}))
    for item in document['devices']:
        pseudonym = item['pseudonym']
        require(not any(other != pseudonym and (pin['device'] == item['device'] or
                    item['public'] is not None and pin['public'] == item['public'])
                    for other, pin in pinned.items()), 'INITIAL_PROJECTION_AMBIGUOUS')
        original = pinned.get(pseudonym)
        if original is not None:
            if original['device'] != item['device'] or original['public'] != item['public']:
                original['blocked'] = 'identity_changed'
            elif item['state'] == 'revoked':
                original['blocked'] = 'revoked'
        elif item['state'] == 'verified' and item['public'] != public:
            pinned[pseudonym] = dict(item, blocked=None)
    threads(pinned, public)
    return {'support-bindings': deepcopy(document), 'support-threads': pinned}


def verify(anchor, observed, publications, public, *, active=None, now=None, require_applied=False):
    validate(anchor, public)
    validate(observed, public)
    require(type(publications) is list and len(publications) <= 256, 'INITIAL_PROJECTION_HISTORY_LIMIT')
    expected = deepcopy(anchor)
    pending = None
    for publication in publications:
        require(publication['accepted_before'] == expected, 'INITIAL_PROJECTION_ACCEPTED_HISTORY')
        pending = expected
        expected = advance(expected, publication['snapshot'], public)
    require(observed == expected or not require_applied and pending is not None and observed == pending,
            'INITIAL_PROJECTION_UNWITNESSED_CHANGE')
    if active is not None:
        require(publications and active == publications[-1]['snapshot'], 'INITIAL_PROJECTION_SOURCE')
        snapshot(active, public, now=now)
        if require_applied:
            require(observed.get('support-bindings') == active, 'INITIAL_PROJECTION_NOT_APPLIED')
    return expected
