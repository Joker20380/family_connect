"""Installs a signed public list of servers for /status/servers.json.

The list was signed offline (`scripts/sign_server_list.py`); this script only checks it with the
anchor key and against the list published before, then puts it where nginx reads it (0644: the
list is public and holds no address, key or credential). An older list, or another list of the
same sequence, is refused: the programs would refuse it too.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import sys

ROOT = Path('/opt/apps/family_connect')
PUBLISHED = ROOT / 'state-product-https/config/server-list/servers.json'
ANCHOR = ROOT / 'friends-access/gateway-routing/anchor.pub'
APP = ROOT / 'friends-access/app'


def verify(raw, anchor, published):
    from provisioning import server_list
    if len(raw) > 16384:
        raise ValueError('Oversized list')
    listed = server_list.verify_list(json.loads(raw), anchor)
    if published is not None:
        before = server_list.verify_list(json.loads(published), anchor)
        # The programs keep the highest sequence they have seen: a list below it would never be shown.
        if listed.sequence <= before.sequence:
            raise ValueError('The sequence must be above ' + str(before.sequence))
    return listed


def install(source, destination, anchor_path, *, app=None):
    if app is not None:
        sys.path.insert(0, str(app))
    anchor = base64.b64decode(anchor_path.read_bytes().strip(), validate=True)
    raw = source.read_bytes()
    published = destination.read_bytes() if destination.exists() else None
    listed = verify(raw, anchor, published)
    # The list is public: the web server reads it, whatever the umask of the operator.
    if not destination.parent.exists():
        destination.parent.mkdir(mode=0o755, parents=True)
        os.chmod(destination.parent, 0o755)
    temporary = destination.with_suffix('.pending')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        os.fchmod(descriptor, 0o644)
        with os.fdopen(descriptor, 'wb') as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    return listed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('list', type=Path, help='the signed list, as sign_server_list.py wrote it')
    parser.add_argument('--anchor', type=Path, default=ANCHOR)
    parser.add_argument('--destination', type=Path, default=PUBLISHED)
    parser.add_argument('--app', type=Path, default=APP, help='the installed HTTP application, for provisioning.server_list')
    args = parser.parse_args()
    listed = install(args.list, args.destination, args.anchor, app=args.app)
    print('Public list of servers installed; sequence', listed.sequence, 'servers', ' '.join(server.ident for server in listed.servers))


if __name__ == '__main__':
    main()
