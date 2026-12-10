"""Archive only signature-verified completed RPC observations; retain all uncertainty."""
import base64
from contextlib import contextmanager
import fcntl
import itertools
import os
from pathlib import Path
import stat

from control import mesh_host_rpc as rpc
from scripts.mesh_runtime_history import History, MAX_BATCH_BYTES

ACTIVE_LIMIT = 32
UNRESOLVED_LIMIT = 256


class Outbound(History):
    def __init__(self, peer):
        existing = list(itertools.islice(peer.root.iterdir(), 17))
        rpc.require({path.name for path in existing} <= {'records', 'counter.json', 'counter.lock',
                    'dispatch.lock', 'outbound.lock'}, 'RPC_OUTBOUND_LEGACY_OR_UNKNOWN_LAYOUT')
        self.binding = {name: peer.config[name] for name in
            ('target', 'role', 'generation', 'config_sha256', 'receipt_public', 'controller')}
        self.controller_public = peer.key.public_key().public_bytes_raw().hex()
        effect = rpc.digest(rpc.canonical(dict(binding=self.binding, public=self.controller_public)))
        super().__init__(peer.root, 'rpc', effect)

    def settlement(self, value):
        rpc.require(set(value) == {'request', 'response'}, 'RPC_OUTBOUND_SETTLEMENT')
        request = rpc.verified(value['request'], self.controller_public)
        response = rpc.verified(value['response'], self.binding['receipt_public'])
        identity = response['identity']
        rpc.require(request['purpose'] == response['purpose'] == rpc.PURPOSE and
                    request['controller'] == self.binding['controller'] and
                    request['target'] == identity['machine_id'] == self.binding['target'] and
                    request['generation'] == identity['generation'] == self.binding['generation'] and
                    request['config_sha256'] == identity['config_sha256'] == self.binding['config_sha256'] and
                    identity['role'] == self.binding['role'] and rpc.hex_value(request['id']) and
                    response['request_id'] == request['id'] and
                    response['request_sha256'] == rpc.digest(rpc.canonical(request)) and
                    (request['boot_id'] is None or request['boot_id'] == identity['boot_id']),
                    'RPC_OUTBOUND_RESPONSE_BINDING')
        result = response['result']
        if request['action'] == 'reconcile':
            rpc.require(type(result) is dict and set(result) == {'state', 'response', 'replay_permitted'} and
                        result['state'] == 'COMPLETED' and result['replay_permitted'] is False,
                        'RPC_OUTBOUND_RECONCILIATION_UNPROVEN')
            original = rpc.verified(result['response'], self.binding['receipt_public'])
            rpc.require(original['purpose'] == rpc.PURPOSE and original['request_id'] == request['payload'] and
                        all(original['identity'][name] == identity[name] for name in
                            ('machine_id', 'role', 'generation', 'config_sha256')),
                        'RPC_OUTBOUND_RECONCILIATION_BINDING')
            return
        rpc.require(isinstance(result, dict) and (request['action'] in ('status', 'qualify', 'result') or
                    isinstance(result.get('result'), str) and result['result'] and 'state' not in result),
                    'RPC_OUTBOUND_UNRESOLVED')

    def unpack(self, row):
        value = super().unpack(row)
        for record in value['records']:
            files = record['files']
            prefix = record['name']+'/'
            rpc.require(set(files) == {prefix+'request.json', prefix+'response.json'}, 'RPC_OUTBOUND_ARCHIVE_FILES')
            for name in ('request', 'response'):
                raw = base64.b64decode(files[prefix+name+'.json']['data'], validate=True)
                rpc.require(raw == rpc.canonical(record['settlement'][name]), 'RPC_OUTBOUND_ARCHIVE_SETTLEMENT')
        return value

    def completed(self, directory):
        files = list(itertools.islice(directory.iterdir(), 4))
        if {path.name for path in files} != {'request.json', 'response.json'}:
            return None
        value = {name: rpc.document(rpc.private(directory/(name+'.json')).read_bytes())
                 for name in ('request', 'response')}
        if value['request']['body']['action'] not in ('status', 'qualify', 'result', 'reconcile') and 'state' in value['response']['body']['result']:
            return None
        self.settlement(value)
        rpc.require(directory.name == value['request']['body']['id'], 'RPC_OUTBOUND_DIRECTORY_BINDING')
        return dict(path=directory, files=files, settlement=value)

    @contextmanager
    def session(self, request_id):
        rpc.require(rpc.hex_value(request_id), 'RPC_OUTBOUND_REQUEST_ID')
        descriptor = os.open(self.root/'outbound.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            rpc.private(self.root/'outbound.lock')
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            records = self.root/'records/publications/rpc'
            records.mkdir(mode=0o700, parents=True, exist_ok=True)
            rpc.private(records, directory=True)
            rpc.sync(records.parent)
            with self.database() as connection:
                self.recover(connection)
                directories = list(itertools.islice(records.iterdir(), UNRESOLVED_LIMIT+1))
                rpc.require(len(directories) <= UNRESOLVED_LIMIT, 'RPC_OUTBOUND_UNRESOLVED_LIMIT')
                for directory in directories:
                    info = directory.lstat()
                    rpc.require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid() and
                                not info.st_mode & 0o077, 'RPC_OUTBOUND_PRIVATE_DIRECTORY')
                    rpc.require(rpc.hex_value(directory.name), 'RPC_OUTBOUND_DIRECTORY_NAME')
                if len(directories) >= ACTIVE_LIMIT:
                    batch, total = [], 0
                    for directory in sorted(directories):
                        record = self.completed(directory)
                        if record is None:
                            continue
                        size = sum(path.stat().st_size for path in record['files'])
                        if batch and total+size > MAX_BATCH_BYTES//8:
                            break
                        batch.append(record)
                        total += size
                        if len(batch) == 16:
                            break
                    if batch:
                        self.archive(connection, batch)
                        directories = [path for path in directories if path.exists()]
                rpc.require(len(directories) < UNRESOLVED_LIMIT, 'RPC_OUTBOUND_UNRESOLVED_LIMIT')
                path = records/request_id
                self.assert_active(connection, [path])
                rpc.require(not path.exists(), 'RPC_OUTBOUND_REPLAY_REFUSED')
                yield path
        finally:
            os.close(descriptor)
