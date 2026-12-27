"""Public synthetic vectors of the list of servers and its catalogue; the signing seed is never a release key."""
import base64
import copy
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from provisioning.server_list import CATALOG_DOMAIN, LIST_DOMAIN


def build():
    earlier = json.loads((Path(__file__).parent / 'vectors/friends-selection-v3.json').read_text())
    signing = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))

    def sign(payload, domain):
        raw = payload if type(payload) is bytes else json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
        return dict(payload=base64.b64encode(raw).decode(), signature=base64.b64encode(signing.sign(domain + raw)).decode())

    servers = [dict(id='nl-amsterdam-1', country='nl', name=dict(ru='Амстердам 1', en='Amsterdam 1'), place=[52.37, 4.9]),
               dict(id='nl-amsterdam-2', country='nl', name=dict(ru='Амстердам 2', en='Amsterdam 2'), place=[52.37, 4.9]),
               dict(id='de-frankfurt-1', country='de', name=dict(ru='Франкфурт', en='Frankfurt'), place=[50.11, 8.68])]
    listed = dict(schema=1, sequence=3, servers=servers)
    lists = [dict(name='three-servers', valid=True, floor=0, envelope=sign(listed, LIST_DOMAIN),
                  ids=[server['id'] for server in servers]),
             dict(name='one-server', valid=True, floor=3, envelope=sign(dict(listed, sequence=4, servers=servers[2:]), LIST_DOMAIN),
                  ids=['de-frankfurt-1']),
             dict(name='same-sequence-same-list', valid=True, floor=3, envelope=sign(listed, LIST_DOMAIN),
                  ids=[server['id'] for server in servers], previous_hash='SAME'),
             dict(name='older', valid=False, floor=4, envelope=sign(listed, LIST_DOMAIN)),
             dict(name='same-sequence-other-list', valid=False, floor=3, previous_hash='0' * 64, envelope=sign(listed, LIST_DOMAIN)),
             dict(name='signed-for-the-catalogue', valid=False, floor=0, envelope=sign(listed, CATALOG_DOMAIN))]

    def damaged(name, change):
        value = copy.deepcopy(listed)
        change(value)
        lists.append(dict(name=name, valid=False, floor=0, envelope=sign(value, LIST_DOMAIN)))

    damaged('no-servers', lambda value: value.update(servers=[]))
    damaged('seventeen-servers', lambda value: value.update(servers=[dict(servers[0], id='nl-amsterdam-%d' % number) for number in range(1, 18)]))
    damaged('twice-the-same', lambda value: value['servers'].append(dict(servers[0])))
    damaged('country-of-another', lambda value: value['servers'][2].update(country='nl'))
    damaged('unknown-schema', lambda value: value.update(schema=2))
    damaged('unknown-field', lambda value: value['servers'][0].update(address='192.0.2.1'))
    damaged('name-with-a-link', lambda value: value['servers'][0]['name'].update(en='a://b'))
    damaged('name-with-a-control', lambda value: value['servers'][0]['name'].update(ru='Амстердам\u202e1'))
    damaged('name-too-long', lambda value: value['servers'][0]['name'].update(en='A' * 41))
    damaged('place-beyond-the-pole', lambda value: value['servers'][0].update(place=[91, 0]))
    damaged('place-as-text', lambda value: value['servers'][0].update(place=['52', '4']))
    for wrong in ('NL-amsterdam-1', 'nl-amsterdam-0', 'nl-amsterdam-100', 'nl-a-1', 'nl_amsterdam_1', '../nl-amsterdam-1', 'nl-amsterdam-1 '):
        damaged('id ' + repr(wrong), lambda value, wrong=wrong: value['servers'][0].update(id=wrong))
    raw = json.dumps(listed, ensure_ascii=False, separators=(',', ':')).encode()
    lists.append(dict(name='place-with-an-exponent', valid=False, floor=0,
                      envelope=sign(raw.replace(b'[52.37,4.9]', b'[5.237e1,4.9]', 1), LIST_DOMAIN)))
    lists.append(dict(name='a-key-twice', valid=False, floor=0,
                      envelope=sign(raw[:-1] + b',"schema":1}', LIST_DOMAIN)))
    lists.append(dict(name='changed-after-signing', valid=False, floor=0,
                      envelope=dict(sign(listed, LIST_DOMAIN), payload=base64.b64encode(raw.replace(b'Frankfurt', b'Frankfurd')).decode())))

    old = json.loads(base64.b64decode(earlier['cases'][0]['reply']['catalog']['payload']))['gateways']
    gateways = [dict(old[0], network='10.83.0.0/16'), dict(old[1], network='10.83.0.0/16')]
    third = copy.deepcopy(old[1])
    third.update(gateway_id='de-frankfurt-1', country='de', network='10.91.0.0/16')
    third['tcp']['server'] = '192.0.2.40'
    third['awg'] = third['awg'].replace(old[1]['tcp']['server'], '192.0.2.40')
    gateways.append(third)
    catalog = dict(schema=4, sequence=7, access='invite-test', gateways=gateways)
    base = dict(device=earlier['device'], tcp_id=earlier['cases'][0]['reply']['tcp_id'])

    def reply(target, address, payload=catalog):
        return dict(base, country=target[:2], gateway_id=target, address=address, catalog=sign(payload, CATALOG_DOMAIN))

    cases = [dict(name='de-frankfurt-1', target='de-frankfurt-1', valid=True, floor=0, reply=reply('de-frankfurt-1', '10.91.4.7/32')),
             dict(name='nl-amsterdam-2', target='nl-amsterdam-2', valid=True, floor=7, reply=reply('nl-amsterdam-2', '10.83.0.2/32')),
             dict(name='another-server-asked', target='nl-amsterdam-1', valid=False, floor=0, reply=reply('de-frankfurt-1', '10.91.4.7/32')),
             dict(name='address-of-another-network', target='de-frankfurt-1', valid=False, floor=0, reply=reply('de-frankfurt-1', '10.83.4.7/32')),
             dict(name='address-of-the-server', target='de-frankfurt-1', valid=False, floor=0, reply=reply('de-frankfurt-1', '10.91.0.1/32')),
             dict(name='older', target='de-frankfurt-1', valid=False, floor=8, reply=reply('de-frankfurt-1', '10.91.4.7/32')),
             dict(name='same-sequence-other-catalogue', target='de-frankfurt-1', valid=False, floor=7, previous_hash='0' * 64,
                  reply=reply('de-frankfurt-1', '10.91.4.7/32')),
             dict(name='country-of-another', target='de-frankfurt-1', valid=False, floor=0,
                  reply=dict(reply('de-frankfurt-1', '10.91.4.7/32'), country='nl'))]

    def spoiled(name, change):
        value = copy.deepcopy(catalog)
        change(value)
        cases.append(dict(name=name, target='de-frankfurt-1', valid=False, floor=0, reply=reply('de-frankfurt-1', '10.91.4.7/32', value)))

    spoiled('schema-of-the-two-servers', lambda value: value.update(schema=3))
    spoiled('server-not-in-the-catalogue', lambda value: value.update(gateways=value['gateways'][:2]))
    spoiled('two-servers-one-address', lambda value: value['gateways'][2]['tcp'].update(server=old[0]['tcp']['server']))
    spoiled('two-ways-two-addresses', lambda value: value['gateways'][2]['tcp'].update(server='192.0.2.41'))
    spoiled('network-not-private', lambda value: value['gateways'][2].update(network='11.91.0.0/16'))
    spoiled('network-too-wide', lambda value: value['gateways'][2].update(network='10.0.0.0/8'))
    spoiled('no-network', lambda value: value['gateways'][2].pop('network'))
    spoiled('country-of-another-in-the-catalogue', lambda value: value['gateways'][2].update(country='nl'))
    spoiled('credential-in-the-template', lambda value: value['gateways'][2]['tcp'].update(id='11111111-1111-4111-8111-111111111111'))
    spoiled('seventeen-servers', lambda value: value.update(gateways=value['gateways'] * 6))
    return dict(schema=1, anchor=base64.b64encode(signing.public_key().public_bytes_raw()).decode(),
                device=earlier['device'], wireguard_key=earlier['wireguard_key'], lists=lists, configurations=cases)


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1, sort_keys=True) + '\n'


if __name__ == '__main__':
    (Path(__file__).parent / 'vectors/server-list-v1.json').write_text(text())
