"""The catalogue of the servers of the signed list (schema 4) on the settings server.

The catalogue is signed offline and installed by the root-only local CLI, like the selection
catalogue of schema 3; it is served only in the authenticated reply to
`/friends/server-configuration/<id>`. The two built-in servers keep `gateway_selection` and
schema 3: a request for them under this path is refused. Files under `server-catalog/` are
`<digest>.catalog.json` and `anchor.pub`, 0600 in a 0700 directory of the process owner.
"""
import base64
from pathlib import Path

from provisioning import server_list
from .access import Rejected
from .gateway_routing import canonical, digest, operation, parse, private_read, require

DIRECTORY = 'server-catalog'


def listed(target):
    """A server of the signed list: the form of an identifier, not one of the two built-in servers."""
    return type(target) is str and server_list.IDENT.fullmatch(target) is not None and target not in server_list.BUILT_IN


def current(database):
    if database.execute("SELECT 1 FROM sqlite_master WHERE name='server_catalog_events'").fetchone() is None:
        return None
    return database.execute('SELECT * FROM server_catalog_events ORDER BY sequence DESC LIMIT 1').fetchone()


def load(root, sha256):
    """The installed catalogue by its digest: the envelope, its servers by identifier, and (sequence, hash)."""
    require(isinstance(sha256, str) and len(sha256) == 64 and all(character in '0123456789abcdef' for character in sha256))
    directory = Path(root) / DIRECTORY
    raw = private_read(directory, sha256 + '.catalog.json', 16384)
    require(digest(raw) == sha256)
    anchor = base64.b64decode(private_read(directory, 'anchor.pub', 128).strip(), validate=True)
    envelope = parse(raw.decode())
    verified = server_list.verify_catalog(envelope, anchor)
    payload = parse(base64.b64decode(envelope['payload'], validate=True).decode())
    servers = {gateway['gateway_id']: gateway for gateway in payload['gateways']}
    return envelope, servers, verified


def install(access, root, request):
    """Operator transaction: a newer signed catalogue replaces the one before; the evidence is append-only."""
    require(set(request) == {'schema', 'action', 'operation_id', 'catalog_sha256', 'previous_sha256'})
    operation_id = operation(request['operation_id'])
    _envelope, servers, (sequence, _hash) = load(root, request['catalog_sha256'])
    request_hash = digest(canonical(request))
    with access.db() as database:
        previous = current(database)
        if previous is None:
            require(request['previous_sha256'] is None)
            database.execute('CREATE TABLE IF NOT EXISTS server_catalog_events ('
                             'operation_id TEXT PRIMARY KEY, request_sha256 TEXT NOT NULL, '
                             'catalog_sha256 TEXT NOT NULL, sequence INTEGER NOT NULL UNIQUE)')
            for action in ('UPDATE', 'DELETE'):
                database.execute(f'CREATE TRIGGER IF NOT EXISTS server_catalog_no_{action.lower()} '
                                 f'BEFORE {action} ON server_catalog_events BEGIN '
                                 "SELECT RAISE(ABORT, 'append-only'); END")
        replay = database.execute('SELECT request_sha256 FROM server_catalog_events WHERE operation_id=?', (operation_id,)).fetchone()
        if replay is not None:
            require(replay['request_sha256'] == request_hash)
            return dict(result='UNCHANGED', operation_id=operation_id)
        if previous is not None:
            require(previous['catalog_sha256'] == request['previous_sha256'] and sequence > previous['sequence'])
        database.execute('INSERT INTO server_catalog_events VALUES (?, ?, ?, ?)',
                         (operation_id, request_hash, request['catalog_sha256'], sequence))
    return dict(result='SERVER_CATALOG_INSTALLED', operation_id=operation_id, sequence=sequence,
                catalog_sha256=request['catalog_sha256'], servers=sorted(servers), built_in_servers='UNCHANGED')


def status(access, root):
    """Read-only: which catalogue serves the servers of the list now."""
    with access.db() as database:
        selected = current(database)
        if selected is None:
            return dict(result='NO_SERVER_CATALOG', servers=[])
        _envelope, servers, (sequence, _hash) = load(root, selected['catalog_sha256'])
        require(sequence == selected['sequence'])
        return dict(result='SERVER_CATALOG_CONFIGURED', sequence=sequence, catalog_sha256=selected['catalog_sha256'], servers=sorted(servers))


def configuration(access, root, target, device):
    """The installed catalogue and the host of `target` for an active device; the device proof comes before this."""
    require(listed(target))
    with access.db() as database:
        record = database.execute('SELECT d.revoked, i.revoked AS invite_revoked FROM devices d '
                                  'JOIN invites i ON i.device=d.device WHERE d.device=?', (device,)).fetchone()
        if record is None or record['revoked'] or record['invite_revoked']:
            raise Rejected()
        selected = current(database)
        require(selected is not None)
        envelope, servers, (sequence, _hash) = load(root, selected['catalog_sha256'])
        require(sequence == selected['sequence'] and target in servers)
        return envelope, servers[target]['tcp']['server']
