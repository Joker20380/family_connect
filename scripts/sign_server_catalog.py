"""Offline-only signing of the catalogue of the servers of the signed list (schema 4).

The catalogue holds the TCP and AWG templates and the address network of every server; the
templates carry placeholders for the device credentials and the address, never a profile or a
server private key. Its sequence must be above every catalogue of schema 4 signed before: a
program refuses an older one. Does not sign application updates or the public list.
"""
import argparse
import base64
import json
import os
from pathlib import Path

if __package__:
    from . import signing_key
else:
    import signing_key


def main():
    from provisioning.server_list import CATALOG_DOMAIN, check_catalog
    parser = argparse.ArgumentParser(description=__doc__)
    signing_key.arguments(parser)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', type=Path, help='the catalogue signed last; the new sequence must be above its own')
    args = parser.parse_args()
    raw = args.input.read_bytes()
    sequence, _digest, servers = check_catalog(raw)
    if args.previous:
        earlier, _, _ = check_catalog(base64.b64decode(json.loads(args.previous.read_bytes())['payload'], validate=True))
        if sequence <= earlier:
            raise SystemExit('The sequence must be above ' + str(earlier))
    key = signing_key.load(args)
    envelope = json.dumps({'payload': base64.b64encode(raw).decode(),
                           'signature': base64.b64encode(key.sign(CATALOG_DOMAIN + raw)).decode()}, separators=(',', ':')).encode()
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as output:
        output.write(envelope)
        output.flush()
        os.fsync(output.fileno())
    print('Catalogue of the servers signed offline; sequence', sequence, 'servers', ' '.join(sorted(servers)))


if __name__ == '__main__':
    main()
