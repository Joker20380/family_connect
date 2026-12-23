"""Issue a device-bound Windows TCP activation offline; existing server peer only.

This does not provision a gateway peer. Input and output contain a VPN credential;
use private local paths, never CI or Git. The device private key is not requested.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import sys
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'clients' / 'desktop'))
from profile_config import parse_tcp

DOMAIN = b'family-connect/windows-tcp-activation/v1\0'
# Activation version 3: HTTP/2 over TLS and HTTP/3 over QUIC. Older Windows clients
# reject the unknown version and fields, so issue it only to a client that supports it.
HTTP = {'vless-xhttp-h2-v1': 'h2', 'vless-xhttp-h3-v1': 'h3'}


def issue(request, profile, sequence, signing_key, now):
    if not isinstance(request, str) or not re.fullmatch(r'FC1-[0-9A-F]{64}', request):
        raise ValueError('Invalid device code')
    device = bytes.fromhex(request[4:])
    if not any(device):
        raise ValueError('Invalid device key')
    if type(sequence) is not int or not 1 <= sequence <= 9007199254740991:
        raise ValueError('Invalid profile sequence')
    if type(now) is not int or not 0 <= now < 253402214399:
        raise ValueError('Invalid clock')
    p = parse_tcp(profile)
    if p['type'] not in ('vless-reality-v1', 'vless-xhttp-tls-v1') and p['type'] not in HTTP:
        raise ValueError('Profile type is not supported by Windows activation')
    import ipaddress
    address = ipaddress.IPv4Address(p['server'])
    if address.is_loopback or address.packed[0] == 0 or address.packed[0] >= 224:
        raise ValueError('Invalid gateway address')
    if p['id'] == '00000000-0000-0000-0000-000000000000' or (p['type']=='vless-reality-v1' and not any(base64.urlsafe_b64decode(p['public_key']+'='))):
        raise ValueError('Invalid credential')
    grant = dict(version=1, devicePublicKey=base64.b64encode(device).decode(),
                 sequence=sequence, expiresAt=now+86400, server=p['server'], port=p['port'],
                 id=p['id'], publicKey=p.get('public_key',''), serverName=p['server_name'], shortId=p.get('short_id',''))
    if p['type']=='vless-xhttp-tls-v1':
        grant.update(version=2, xhttpPath=p['path'])
    elif p['type'] in HTTP:
        grant.update(version=3, xhttpPath=p['path'], xhttpMode=p['mode'], http=HTTP[p['type']])
    raw = json.dumps(grant, sort_keys=True, separators=(',', ':')).encode()
    return dict(payload=base64.b64encode(raw).decode(),
                signature=base64.b64encode(signing_key.sign(DOMAIN+raw)).decode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--key', type=Path, required=True)
    parser.add_argument('--profile', type=Path, required=True)
    parser.add_argument('--request', required=True)
    parser.add_argument('--sequence', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        with args.profile.open('rb') as file:
            raw = file.read(16385)
        if len(raw)>16384:
            raise ValueError('Profile too large')
        key = Ed25519PrivateKey.from_private_bytes(args.key.read_bytes())
        envelope = issue(args.request, raw.decode(), args.sequence, key, int(time.time()))
        with args.output.open('x', encoding='utf-8') as file:
            json.dump(envelope, file, sort_keys=True)
    except (ValueError, OSError, UnicodeError):
        parser.exit(1, 'Cannot issue TCP activation; check inputs and use a new private output path.\n')
    print('TCP activation saved. Deliver privately to its Windows device; gateway unchanged.')


if __name__ == '__main__':
    main()
