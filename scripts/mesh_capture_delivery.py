"""Bounded private snapshot delivery; never captures, admits or activates a writer."""
import argparse
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import time
import uuid

SOURCES = ('control/mesh_host_rpc.py', 'scripts/mesh_host_rpc.py', 'scripts/mesh_http_retirement.py',
           'scripts/mesh_whole_state.py', 'scripts/mesh_state_projection.py',
           'deploy/friends/restricted/nl-control-state-contract.json')
SCHEMA = 'fc-mesh-capture-delivery-v1'
CHUNK = 128 * 1024
MAX_BYTES = 512 * 1024 * 1024
MAX_OBJECTS = 100016


def bootstrap():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args, unused = parser.parse_known_args()
    raw = args.config.read_bytes()
    if len(raw) > 1024*1024 or hashlib.sha256(raw).hexdigest() != args.sha256:
        raise ValueError('DELIVERY_BOOTSTRAP_CONFIG')
    config = json.loads(raw)
    root = Path(__file__).resolve().parents[1]
    if {item['path'] for item in config['dependencies']} != {str(root/name) for name in SOURCES}:
        raise ValueError('DELIVERY_BOOTSTRAP_DEPENDENCIES')
    bindings = [dict(path=str(args.config), sha256=args.sha256), config['python'],
        dict(path=str(Path(__file__).resolve()), sha256=config['source_sha256']), *config['dependencies']]
    for binding in bindings:
        path = Path(binding['path'])
        if not path.is_absolute() or path != path.resolve():
            raise ValueError('DELIVERY_BOOTSTRAP_PATH')
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('DELIVERY_BOOTSTRAP_PARENT')
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or
                info.st_nlink != 1 or info.st_size > 64*1024*1024 or
                hashlib.sha256(path.read_bytes()).hexdigest() != binding['sha256']):
            raise ValueError('DELIVERY_BOOTSTRAP_PIN')
    if any((root/name/'__init__.py').exists() or (root/name/'__init__.py').is_symlink()
           for name in ('control', 'scripts')):
        raise ValueError('DELIVERY_BOOTSTRAP_INITIALIZER')


if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    if '--help' not in sys.argv:
        bootstrap()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import mesh_host_rpc as rpc
from scripts import mesh_whole_state as whole
from scripts.mesh_host_rpc import Peer, load
from scripts.mesh_http_retirement import Budget, require, sync_directory


def pin(path):
    return dict(path=str(Path(path).resolve()), sha256=rpc.digest(Path(path).read_bytes()))


def dependencies():
    root = Path(__file__).resolve().parents[1]
    return [pin(root/name) for name in SOURCES]


def relative(name):
    require(type(name) is str and 0 < len(name.encode()) <= 4096 and '\x00' not in name,
            'DELIVERY_OBJECT_NAME')
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and str(path) == name and name != '.',
            'DELIVERY_OBJECT_PATH')
    return path


def stable(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def record(path, *, checksum=None):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve(), 'DELIVERY_SOURCE_PATH')
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not info.st_mode & 0o7022 and
            info.st_size <= MAX_BYTES, 'DELIVERY_SOURCE_FILE')
    return dict(kind='file', uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode),
                size=info.st_size, sha256=checksum or rpc.digest(path.read_bytes()))


class Snapshot:
    def __init__(self, path, expected):
        config = json.loads(rpc.pinned(dict(path=str(path), sha256=expected)))
        require(os.geteuid() == 0 and set(config) == {'schema', 'operation', 'manifest_sha256',
            'expires_at', 'source', 'target', 'generation', 'source_sha256', 'dependencies',
            'python', 'plan', 'capture'} and config['schema'] == SCHEMA, 'DELIVERY_CONFIG_FIELDS')
        require(config['source_sha256'] == pin(__file__)['sha256'] and config['dependencies'] == dependencies() and
                config['python']['path'] == str(Path(sys.executable).resolve()), 'DELIVERY_RUNTIME_BINDING')
        for binding in [config['python'], *config['dependencies']]:
            rpc.pinned(binding)
        require(config['source'] == dict(role='RU', machine_id=rpc.MACHINE.read_text().strip()) and
                set(config['target']) == {'role', 'machine_id'} and config['target']['role'] == 'NL1' and
                rpc.hex_value(config['target']['machine_id'], 32) and
                config['source']['machine_id'] != config['target']['machine_id'] and
                type(config['generation']) is int and config['generation'] > 0, 'DELIVERY_HOST_SCOPE')
        require(set(config['plan']) == set(config['capture']) == {'path', 'sha256'} and
                rpc.hex_value(config['capture']['sha256']), 'DELIVERY_CAPTURE_BINDING')
        self.plan_path = Path(config['plan']['path'])
        self.plan = whole.plan_read(self.plan_path, config['plan']['sha256'])
        require(self.plan['schema'] == 'fc-mesh-whole-state-plan-v2' and
                all(self.plan[key] == config[key] for key in ('operation', 'manifest_sha256', 'expires_at')) and
                self.plan['projection']['target']['machine_id'] == config['target']['machine_id'],
                'DELIVERY_PLAN_SCOPE')
        self.root = rpc.private(config['capture']['path'], directory=True)
        self.receipt = json.loads(whole.read_receipt(self.root/'capture.json'))
        require(rpc.digest(whole.read_receipt(self.root/'capture.json')) == config['capture']['sha256'] and
                self.receipt['plan_sha256'] == config['plan']['sha256'] and
                rpc.digest(whole.read_receipt(self.root/'intent.json')) == self.receipt['source_manifest_sha256'],
                'DELIVERY_SEALED_CAPTURE')
        self.config, self.config_sha256 = config, expected
        self.budget = Budget(config['expires_at'])
        self.identity = {key: config[key] for key in
            ('operation', 'manifest_sha256', 'expires_at', 'source', 'target', 'generation')}
        self.identity.update(plan_sha256=config['plan']['sha256'], capture_sha256=config['capture']['sha256'])

    def objects(self):
        values = {'plan.json': record(self.plan_path, checksum=self.config['plan']['sha256']),
                  'capture.json': record(self.root/'capture.json', checksum=self.config['capture']['sha256']),
                  'intent.json': record(self.root/'intent.json', checksum=self.receipt['source_manifest_sha256'])}
        for role, checksum in self.receipt['proofs'].items():
            require(role in ('http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'), 'DELIVERY_PROOF_ROLE')
            name = 'proofs/'+role+'.json'
            values[name] = record(self.root/name, checksum=checksum)
        for name, value in self.receipt['payload'].items():
            if value['kind'] == 'file':
                relative(name)
                values['payload/'+name] = {key: value[key] for key in ('kind', 'uid', 'gid', 'mode', 'size', 'sha256')}
        for name, value in self.receipt['derived_history'].items():
            require(relative(name).name == name, 'DELIVERY_DERIVED_NAME')
            values['derived-history/'+name] = dict(record(self.root/'derived-history'/name,
                checksum=value['sha256']), mtime_ns=value['mtime_ns'])
        require(len(values) <= MAX_OBJECTS and sum(value['size'] for value in values.values()) <= MAX_BYTES,
                'DELIVERY_CAPACITY')
        self.budget.remaining()
        return values

    def describe(self):
        whole.verify(self.plan_path, self.config['plan']['sha256'], self.root, self.config['capture']['sha256'])
        values = self.objects()
        return dict(self.identity, result='CAPTURE_EXPORT_READY', schema=SCHEMA,
            metadata={name: values[name] for name in ('plan.json', 'capture.json', 'intent.json')},
            object_count=len(values), byte_count=sum(value['size'] for value in values.values()),
            activation_permitted=False)

    def chunk(self, payload):
        require(type(payload) is dict and set(payload) == {'name', 'offset'}, 'DELIVERY_CHUNK_REQUEST')
        name, offset = payload['name'], payload['offset']
        relative(name)
        values = self.objects()
        require(name in values and type(offset) is int and 0 <= offset < max(1, values[name]['size']) and
                offset % CHUNK == 0, 'DELIVERY_CHUNK_SCOPE')
        expected = values[name]
        path = self.plan_path if name == 'plan.json' else self.root/name
        require(path.resolve() == path, 'DELIVERY_CHUNK_SYMLINK')
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == expected['size'] and
                    (before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode)) ==
                    (expected['uid'], expected['gid'], expected['mode']), 'DELIVERY_CHUNK_METADATA')
            raw = os.pread(stream.fileno(), min(CHUNK, before.st_size-offset), offset)
            require(len(raw) == min(CHUNK, before.st_size-offset) and
                    stable(before) == stable(os.fstat(stream.fileno())) == stable(path.lstat()),
                    'DELIVERY_CHUNK_CHANGED')
        self.budget.remaining()
        return dict(self.identity, result='CAPTURE_CHUNK', name=name, offset=offset, record=expected,
                    sha256=rpc.digest(raw), data=base64.b64encode(raw).decode(), activation_permitted=False)


def qualify(path, expected, identity):
    snapshot = Snapshot(path, expected)
    require(identity['machine_id'] == snapshot.config['source']['machine_id'] and identity['role'] == 'RU' and
            identity['boot_id'] == rpc.BOOT.read_text().strip() and
            identity['generation'] == snapshot.config['generation'], 'DELIVERY_LOCAL_QUALIFICATION')
    snapshot.describe()
    return dict(result='LOCAL_RUNTIME_QUALIFIED', identity=identity, bindings_sha256=expected, unresolved=[])


def authorize(path, expected, payload):
    snapshot = Snapshot(path, expected)
    require(type(payload) is dict and set(payload) == {'identity', 'request'}, 'DELIVERY_AUTHORIZATION_FIELDS')
    identity, request = payload['identity'], payload['request']
    require(identity['machine_id'] == snapshot.config['source']['machine_id'] and identity['role'] == 'RU' and
            identity['generation'] == snapshot.config['generation'] and identity['boot_id'] == rpc.BOOT.read_text().strip() and
            request['purpose'] == rpc.PURPOSE and request['target'] == identity['machine_id'] and
            request['boot_id'] == identity['boot_id'] and request['generation'] == identity['generation'] and
            request['config_sha256'] == identity['config_sha256'] and
            request['controller'] == snapshot.config['target']['machine_id'] and request['action'] == 'observe' and
            type(request['payload']) is dict and set(request['payload']) == {'name', 'value'} and
            request['payload']['name'] in ('capture-info', 'capture-chunk'), 'DELIVERY_RECIPIENT_AUTHORIZATION')
    return dict(result='AUTHORIZED', identity=identity, request_sha256=rpc.digest(rpc.canonical(request)),
                admission_sha256=expected)


def bindings(path, expected):
    snapshot = Snapshot(path, expected)
    def profile(action, result=()):
        arguments = [snapshot.config['python']['path'], '-I', '-B', str(Path(__file__).resolve()),
            '--config', str(path), '--sha256', expected, action]
        return dict(argv=arguments, pins=[snapshot.config['python'], pin(__file__), pin(path)],
                    timeout=60, mutating=False, terminal_results=list(result))
    return dict(qualification=profile('qualify'), authorization=profile('authorize'), actions={},
        observations={'capture-info': profile('describe', ('CAPTURE_EXPORT_READY',)),
                      'capture-chunk': profile('chunk', ('CAPTURE_CHUNK',))})


def file_metadata(value):
    require(type(value) is dict and set(value) in (
        {'kind', 'uid', 'gid', 'mode', 'size', 'sha256'},
        {'kind', 'uid', 'gid', 'mode', 'size', 'sha256', 'mtime_ns'}) and value['kind'] == 'file' and
        all(type(value[key]) is int and 0 <= value[key] < 2**32 for key in ('uid', 'gid')) and
        type(value['mode']) is int and 0 < value['mode'] <= 0o777 and not value['mode'] & 0o022 and
        type(value['size']) is int and 0 <= value['size'] <= MAX_BYTES and rpc.hex_value(value['sha256']) and
        ('mtime_ns' not in value or type(value['mtime_ns']) is int and value['mtime_ns'] >= 0),
        'DELIVERY_FILE_RECORD')
    return value


def received_identity(value, expected):
    require(type(value) is dict and all(value.get(key) == item for key, item in expected.items()) and
            value.get('activation_permitted') is False, 'DELIVERY_RESPONSE_BINDING')


def file_matches(path, expected, budget):
    require(path == path.resolve(), 'DELIVERY_TARGET_SYMLINK')
    whole.projection.metadata(path, {key: expected[key] for key in ('kind', 'uid', 'gid', 'mode')})
    value = whole.projection.file_record(path, {key: expected[key] for key in ('kind', 'uid', 'gid', 'mode')}, budget)
    require(value['sha256'] == expected['sha256'] and value['size'] == expected['size'] and
            ('mtime_ns' not in expected or path.stat().st_mtime_ns == expected['mtime_ns']), 'DELIVERY_TARGET_CHANGED')


def receive_file(fetch, identity, name, expected, target, scratch, budget):
    relative(name)
    file_metadata(expected)
    if target.exists() or target.is_symlink():
        file_matches(target, expected, budget)
        return
    partial = scratch/rpc.digest(name.encode())
    descriptor = os.open(partial, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'r+b') as output:
        before = os.fstat(output.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= expected['size'] and
                before.st_uid in (0, expected['uid']) and not before.st_mode & 0o022, 'DELIVERY_PARTIAL_BINDING')
        checksum = hashlib.sha256()
        offset = 0
        while offset < expected['size']:
            budget.remaining()
            value = fetch('capture-chunk', dict(name=name, offset=offset))
            received_identity(value, identity)
            require(value['result'] == 'CAPTURE_CHUNK' and value['name'] == name and value['offset'] == offset and
                    value['record'] == expected, 'DELIVERY_CHUNK_RESPONSE')
            raw = base64.b64decode(value['data'], validate=True)
            require(len(raw) == min(CHUNK, expected['size']-offset) and rpc.digest(raw) == value['sha256'],
                    'DELIVERY_CHUNK_INTEGRITY')
            retained = max(0, min(len(raw), before.st_size-offset))
            require(os.pread(output.fileno(), retained, offset) == raw[:retained], 'DELIVERY_PARTIAL_CONFLICT')
            output.seek(offset+retained)
            output.write(raw[retained:])
            output.flush()
            os.fsync(output.fileno())
            checksum.update(raw)
            offset += len(raw)
        require(checksum.hexdigest() == expected['sha256'], 'DELIVERY_FILE_HASH')
        os.fchown(output.fileno(), expected['uid'], expected['gid'])
        os.fchmod(output.fileno(), expected['mode'])
        if 'mtime_ns' in expected:
            os.utime(output.fileno(), ns=(expected['mtime_ns'], expected['mtime_ns']))
        os.fsync(output.fileno())
    budget.remaining()
    require(not target.exists() and not target.is_symlink(), 'DELIVERY_TARGET_APPEARED')
    os.replace(partial, target)
    sync_directory(target.parent)
    sync_directory(scratch)
    file_matches(target, expected, budget)


def prepared_path(path, raw):
    return path.with_name('.'+path.name+'.'+rpc.digest(raw)+'.prepared')


def publish_bound(path, raw):
    if path.exists() or path.is_symlink():
        require(rpc.private(path).read_bytes() == raw, 'DELIVERY_PUBLICATION_CONFLICT')
        return
    partial = prepared_path(path, raw)
    descriptor = os.open(partial, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'r+b') as output:
        rpc.private(partial)
        retained = output.read(len(raw)+1)
        require(raw.startswith(retained), 'DELIVERY_PUBLICATION_PARTIAL_CONFLICT')
        output.write(raw[len(retained):])
        output.flush()
        os.fsync(output.fileno())
    require(not path.exists() and not path.is_symlink(), 'DELIVERY_PUBLICATION_APPEARED')
    os.replace(partial, path)
    sync_directory(path.parent)


def receive_directory(target, expected, scratch):
    if target.exists() or target.is_symlink():
        whole.projection.metadata(target, expected)
        return
    partial = scratch/('directory-'+rpc.digest(str(target).encode()))
    partial.mkdir(mode=0o700, exist_ok=True)
    info = partial.lstat()
    require(stat.S_ISDIR(info.st_mode) and not partial.is_symlink() and
            info.st_uid in (0, expected['uid']) and not info.st_mode & 0o022 and
            not list(partial.iterdir()), 'DELIVERY_PARTIAL_DIRECTORY')
    os.chown(partial, expected['uid'], expected['gid'])
    os.chmod(partial, expected['mode'])
    sync_directory(partial)
    require(not target.exists() and not target.is_symlink(), 'DELIVERY_DIRECTORY_APPEARED')
    os.replace(partial, target)
    sync_directory(target.parent)
    sync_directory(scratch)


@contextmanager
def destination_lock(destination, expected):
    require(os.geteuid() == 0 and destination.is_absolute() and destination == destination.resolve(),
            'DELIVERY_DESTINATION')
    rpc.private(destination.parent, directory=True)
    destination.mkdir(mode=0o700, exist_ok=True)
    rpc.private(destination, directory=True)
    sync_directory(destination.parent)
    descriptor = os.open(destination/'delivery.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        rpc.private(destination/'delivery.lock')
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        intent = destination/'delivery.json'
        raw = rpc.canonical(dict(schema=SCHEMA, **expected))
        if not intent.exists():
            require({item.name for item in destination.iterdir()} <=
                    {'delivery.lock', prepared_path(intent, raw).name}, 'DELIVERY_UNBOUND_PARTIAL')
            publish_bound(intent, raw)
        require(rpc.private(intent).read_bytes() == raw,
                'DELIVERY_DESTINATION_OWNER')
        yield
    finally:
        os.close(descriptor)


def receive(fetch, expected, destination):
    require(type(expected) is dict and set(expected) == {'operation', 'manifest_sha256', 'expires_at', 'source', 'target', 'generation',
        'plan_sha256', 'capture_sha256'} and expected['target'] ==
        dict(role='NL1', machine_id=rpc.MACHINE.read_text().strip()) and
        set(expected['source']) == {'role', 'machine_id'} and rpc.hex_value(expected['source']['machine_id'], 32) and
        expected['source']['role'] == 'RU' and expected['source']['machine_id'] != expected['target']['machine_id'] and
        type(expected['generation']) is int and expected['generation'] > 0 and
        type(expected['expires_at']) is int and 0 < expected['expires_at']-time.time() <= 600 and
        type(expected['operation']) is str and 0 < len(expected['operation']) <= 200 and
        all(rpc.hex_value(expected[key]) for key in ('manifest_sha256', 'plan_sha256', 'capture_sha256')),
        'DELIVERY_TARGET_IDENTITY')
    budget = Budget(expected['expires_at'])
    destination = Path(destination)
    with destination_lock(destination, expected):
        description = fetch('capture-info', None)
        received_identity(description, expected)
        require(description['schema'] == SCHEMA and description['result'] == 'CAPTURE_EXPORT_READY' and
                set(description['metadata']) == {'plan.json', 'capture.json', 'intent.json'} and
                type(description['object_count']) is int and 9 <= description['object_count'] <= MAX_OBJECTS and
                type(description['byte_count']) is int and 0 < description['byte_count'] <= MAX_BYTES,
                'DELIVERY_DESCRIPTION')
        require(shutil.disk_usage(destination).free >= description['byte_count']+64*1024*1024,
                'DELIVERY_DISK_RESERVATION')
        capture = destination/'captured'
        scratch = destination/'partials'
        for directory in (capture, scratch):
            directory.mkdir(mode=0o700, exist_ok=True)
            rpc.private(directory, directory=True)
        for name, metadata in description['metadata'].items():
            target = destination/name if name == 'plan.json' else capture/name
            receive_file(fetch, expected, name, metadata, target, scratch, budget)
        plan_path = destination/'plan.json'
        plan = whole.plan_read(plan_path, expected['plan_sha256'])
        require(plan['schema'] == 'fc-mesh-whole-state-plan-v2' and
                all(plan[key] == expected[key] for key in ('operation', 'manifest_sha256', 'expires_at')) and
                plan['projection']['target']['machine_id'] == expected['target']['machine_id'], 'DELIVERY_RECEIVED_PLAN')
        for root in [*plan['roots'].values(), plan['projection']['target']['root']]:
            root = Path(root)
            require(destination != root and destination not in root.parents and root not in destination.parents,
                    'DELIVERY_ACTIVE_ROOT_OVERLAP')
        raw = whole.read_receipt(capture/'capture.json')
        require(rpc.digest(raw) == expected['capture_sha256'], 'DELIVERY_RECEIVED_CAPTURE')
        receipt = json.loads(raw)
        require(receipt['plan_sha256'] == expected['plan_sha256'] and
                rpc.digest(whole.read_receipt(capture/'intent.json')) == receipt['source_manifest_sha256'] and
                len(receipt['payload']) <= whole.INVENTORY_ENTRY_LIMIT, 'DELIVERY_RECEIVED_INTENT')
        for directory in ('payload', 'proofs', 'derived-history'):
            (capture/directory).mkdir(mode=0o700, exist_ok=True)
            rpc.private(capture/directory, directory=True)
        objects = {}
        for role, checksum in receipt['proofs'].items():
            require(role in plan['proofs'], 'DELIVERY_RECEIVED_PROOF')
            name = 'proofs/'+role+'.json'
            value = fetch('capture-chunk', dict(name=name, offset=0))
            received_identity(value, expected)
            file_metadata(value['record'])
            require(value['record']['sha256'] == checksum and value['record']['size'] <= 2*1024*1024,
                    'DELIVERY_PROOF_PIN')
            objects[name] = value['record']
        directories, names = [], set(objects)
        for name, value in receipt['payload'].items():
            spelling = name[:-2] if name.endswith('/.') else name
            relative(spelling)
            name = 'payload/'+spelling
            require(name not in names, 'DELIVERY_DUPLICATE_OBJECT')
            names.add(name)
            if value['kind'] == 'directory':
                require(set(value) == {'kind', 'uid', 'gid', 'mode'} and
                        all(type(value[key]) is int and 0 <= value[key] < 2**32 for key in ('uid', 'gid')) and
                        type(value['mode']) is int and 0 < value['mode'] <= 0o777 and not value['mode'] & 0o022,
                        'DELIVERY_DIRECTORY_METADATA')
                directories.append((name, value))
            else:
                objects[name] = file_metadata({key: value[key] for key in ('kind', 'uid', 'gid', 'mode', 'size', 'sha256')})
        for name, value in receipt['derived_history'].items():
            require(relative(name).name == name, 'DELIVERY_DERIVED_NAME')
            name = 'derived-history/'+name
            answer = fetch('capture-chunk', dict(name=name, offset=0))
            received_identity(answer, expected)
            metadata = file_metadata(answer['record'])
            require(metadata['sha256'] == value['sha256'] and metadata.get('mtime_ns') == value['mtime_ns'],
                    'DELIVERY_DERIVED_PIN')
            objects[name] = metadata
        total = sum(value['size'] for value in description['metadata'].values())+sum(value['size'] for value in objects.values())
        require(total == description['byte_count'] <= MAX_BYTES and len(objects)+3 == description['object_count'],
                'DELIVERY_INVENTORY_TOTAL')
        for name, metadata in sorted(directories, key=lambda item: (len(relative(item[0]).parts), item[0])):
            target = capture/name
            require(target.parent.is_dir() and target == target.resolve(), 'DELIVERY_DIRECTORY_PARENT')
            receive_directory(target, metadata, scratch)
        for name, metadata in sorted(objects.items()):
            require((capture/name).parent.is_dir(), 'DELIVERY_FILE_PARENT')
            receive_file(fetch, expected, name, metadata, capture/name, scratch, budget)
        require(not list(scratch.iterdir()), 'DELIVERY_UNRESOLVED_PARTS')
        result = whole.verify(plan_path, expected['plan_sha256'], capture, expected['capture_sha256'])
        terminal = dict(expected, result='DELIVERED_VERIFIED', activation_permitted=False,
                        object_count=description['object_count'], byte_count=total, verification=result)
        path = destination/'delivered.json'
        if path.exists():
            require(rpc.private(path).read_bytes() == rpc.canonical(terminal), 'DELIVERY_TERMINAL_CHANGED')
        else:
            publish_bound(path, rpc.canonical(terminal))
        return terminal


class RemoteSource:
    def __init__(self, peer, boot_id, expected):
        require(type(boot_id) is str and str(uuid.UUID(boot_id)) == boot_id, 'DELIVERY_PEER_BOOT')
        require(peer.config['role'] == 'RU' and peer.config['target'] == expected['source']['machine_id'] and
                peer.config['controller'] == expected['target']['machine_id'] and
                peer.config['generation'] == expected['generation'], 'DELIVERY_PEER_BINDING')
        self.peer, self.boot_id = peer, boot_id

    def __call__(self, name, payload):
        require(name in ('capture-info', 'capture-chunk'), 'DELIVERY_OBSERVATION_SCOPE')
        return self.peer.call('observe', dict(name=name, value=payload), self.boot_id)['body']['result']


def retrieve(path, expected):
    config = load(path, expected)
    require(os.geteuid() == 0 and set(config) == {'schema', 'source_sha256', 'dependencies', 'python',
        'identity', 'source_boot', 'peer', 'destination'} and config['schema'] == SCHEMA+'-target',
        'DELIVERY_RECIPIENT_CONFIG')
    require(config['source_sha256'] == pin(__file__)['sha256'] and config['dependencies'] == dependencies() and
            config['python']['path'] == str(Path(sys.executable).resolve()), 'DELIVERY_RUNTIME_BINDING')
    for binding in [config['python'], *config['dependencies']]:
        rpc.pinned(binding)
    peer = Peer(load(config['peer']['path'], config['peer']['sha256']))
    return receive(RemoteSource(peer, config['source_boot'], config['identity']),
                   config['identity'], Path(config['destination']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('action', choices=('describe', 'chunk', 'qualify', 'authorize', 'bindings', 'receive'))
    args = parser.parse_args()
    if args.action == 'bindings':
        value = bindings(args.config, args.sha256)
    else:
        payload = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
        if args.action == 'receive':
            require(payload is None, 'DELIVERY_RECIPIENT_PAYLOAD')
            value = retrieve(args.config, args.sha256)
        elif args.action in ('qualify', 'authorize'):
            value = globals()[args.action](args.config, args.sha256, payload)
        else:
            snapshot = Snapshot(args.config, args.sha256)
            require(payload is None if args.action == 'describe' else True, 'DELIVERY_DESCRIPTION_PAYLOAD')
            value = snapshot.describe() if args.action == 'describe' else snapshot.chunk(payload)
    sys.stdout.buffer.write(rpc.canonical(value))


if __name__ == '__main__':
    main()
