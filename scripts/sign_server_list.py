"""Offline-only signing of the public list of servers that the programs offer.

The list names the servers and their places; it holds no address, key or credential.
Its sequence must be above every list signed before: a program refuses an older one.
Does not sign application updates or the templates of the servers.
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
    from provisioning.server_list import LIST_DOMAIN, check_list
    parser = argparse.ArgumentParser(description=__doc__)
    signing_key.arguments(parser)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', type=Path, help='the list signed last; the new sequence must be above its own')
    args = parser.parse_args()
    raw = args.input.read_bytes()
    listed = check_list(raw)
    if args.previous:
        earlier = check_list(base64.b64decode(json.loads(args.previous.read_bytes())['payload'], validate=True))
        if listed.sequence <= earlier.sequence:
            raise SystemExit('The sequence must be above ' + str(earlier.sequence))
    key = signing_key.load(args)
    envelope = json.dumps({'payload': base64.b64encode(raw).decode(),
                           'signature': base64.b64encode(key.sign(LIST_DOMAIN + raw)).decode()}, separators=(',', ':')).encode()
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as output:
        output.write(envelope)
        output.flush()
        os.fsync(output.fileno())
    print('List of servers signed offline; sequence', listed.sequence, 'servers', ' '.join(server.ident for server in listed.servers))


if __name__ == '__main__':
    main()
