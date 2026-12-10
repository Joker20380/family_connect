"""Host-local authenticated RPC journal; transport loss never authorizes reexecution."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import sqlite3
import stat
import subprocess
import tempfile
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

PURPOSE = 'family-connect/physical-host-rpc/v2'
LIMIT = 1024 * 1024
BOOT = Path('/proc/sys/kernel/random/boot_id')
MACHINE = Path('/etc/machine-id')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    value = {}
    for name, item in pairs:
        require(name not in value, 'HOST_RPC_DUPLICATE_FIELD')
        value[name] = item
    return value


def document(raw):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT, 'HOST_RPC_DOCUMENT_BOUNDS')
    value = json.loads(raw, object_pairs_hook=unique)
    require(canonical(value) == raw, 'HOST_RPC_CANONICAL_DOCUMENT')
    return value


def hex_value(value, length=64):
    return type(value) is str and re.fullmatch('[a-f0-9]{' + str(length) + '}', value) is not None


def private(path, *, directory=False):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve(), 'HOST_RPC_PATH')
    for parent in path.parents:
        info = parent.stat()
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o022, 'HOST_RPC_PARENT')
    info = path.lstat()
    require((stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)) and
            info.st_uid == os.geteuid() and not info.st_mode & 0o077 and
            (directory or info.st_nlink == 1), 'HOST_RPC_PRIVATE_PATH')
    return path


def pinned(binding):
    require(set(binding) == {'path', 'sha256'} and hex_value(binding['sha256']), 'HOST_RPC_PIN')
    path = Path(binding['path'])
    require(path.is_absolute() and path == path.resolve(), 'HOST_RPC_PIN_PATH')
    for candidate in (path, *path.parents):
        info = candidate.lstat()
        require(info.st_uid == 0 and not info.st_mode & 0o022 and not stat.S_ISLNK(info.st_mode),
                'HOST_RPC_PIN_OWNER')
    info = path.stat()
    require(path.is_file() and info.st_nlink == 1 and info.st_size <= 64 * LIMIT, 'HOST_RPC_PIN_FILE')
    raw = path.read_bytes()
    require(len(raw) <= 64 * LIMIT and digest(raw) == binding['sha256'], 'HOST_RPC_SOURCE_CHANGED')
    return raw


def signed(body, key):
    return dict(body=body, signature=key.sign(canonical(body)).hex())


def verified(value, public):
    require(type(value) is dict and set(value) == {'body', 'signature'} and
            hex_value(value['signature'], 128), 'HOST_RPC_SIGNATURE_SHAPE')
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(
        bytes.fromhex(value['signature']), canonical(value['body']))
    return value['body']


def sync(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def atomic(path, raw):
    descriptor, temporary = tempfile.mkstemp(prefix='.rpc-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        sync(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Host:
    def __init__(self, config, config_sha256):
        require(digest(canonical(config)) == config_sha256, 'HOST_RPC_CONFIG_PIN')
        require(set(config) == {'schema', 'root', 'machine_id', 'role', 'generation', 'controller',
                               'receipt_key', 'receipt_public', 'qualification', 'authorization', 'actions'}, 'HOST_RPC_CONFIG')
        require(config['schema'] == PURPOSE and config['role'] in ('RU', 'NL1', 'NL2') and
                hex_value(config['machine_id'], 32) and
                config['machine_id'] == MACHINE.read_text().strip() and
                type(config['generation']) is int and config['generation'] > 0, 'HOST_RPC_LOCAL_IDENTITY')
        require(set(config['controller']) == {'machine_id', 'public'} and
                hex_value(config['controller']['machine_id'], 32) and hex_value(config['controller']['public']) and
                hex_value(config['receipt_public']) and config['receipt_public'] != config['controller']['public'],
                'HOST_RPC_DISTINCT_IDENTITIES')
        self.config, self.pin = config, config_sha256
        self.root = private(config['root'], directory=True)
        self.key = Ed25519PrivateKey.from_private_bytes(private(config['receipt_key']).read_bytes())
        require(self.key.public_key().public_bytes_raw().hex() == config['receipt_public'], 'HOST_RPC_RECEIPT_KEY')
        require(type(config['actions']) is dict and 0 < len(config['actions']) <= 16 and
                all(re.fullmatch('[a-z][a-z-]{1,39}', name) and name not in ('status', 'qualify', 'result')
                    for name in config['actions']), 'HOST_RPC_ACTIONS')
        for action in (config['qualification'], config['authorization'], *config['actions'].values()):
            require(set(action) == {'argv', 'pins', 'timeout', 'mutating', 'terminal_results'} and
                    type(action['mutating']) is bool and type(action['timeout']) is int and
                    1 <= action['timeout'] <= 60 and type(action['argv']) is list and
                    1 <= len(action['argv']) <= 32 and all(type(item) is str and '\x00' not in item
                        for item in action['argv']) and type(action['pins']) is list and
                    1 <= len(action['pins']) <= 64, 'HOST_RPC_ACTION_BINDING')
            require(action['argv'][0] in {item['path'] for item in action['pins']}, 'HOST_RPC_EXECUTABLE_PIN')
            require(type(action['terminal_results']) is list and
                    len(action['terminal_results']) <= 16 and
                    len(action['terminal_results']) == len(set(action['terminal_results'])) and
                    all(type(value) is str and re.fullmatch('[A-Z][A-Z0-9_]{1,63}', value)
                        and value not in ('UNKNOWN', 'PENDING', 'EXECUTING', 'RECOVERY_REQUIRED')
                        for value in action['terminal_results']) and
                    bool(action['terminal_results']) == action['mutating'], 'HOST_RPC_TERMINAL_CONTRACT')
        require(config['qualification']['mutating'] is False and config['authorization']['mutating'] is False,
                'HOST_RPC_READ_ONLY_QUALIFIER')

    def identity(self):
        boot = BOOT.read_text().strip()
        require(re.fullmatch('[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', boot) is not None,
                'HOST_RPC_LOCAL_BOOT')
        return dict(machine_id=self.config['machine_id'], role=self.config['role'],
                    generation=self.config['generation'], config_sha256=self.pin,
                    boot_id=boot)

    @contextmanager
    def connection(self):
        marker = document(private(self.root/'initialized.json').read_bytes())
        require(marker == dict(config_sha256=self.pin, schema=PURPOSE), 'HOST_RPC_JOURNAL_BINDING')
        path = private(self.root/'requests.sqlite3')
        require(path.stat().st_size >= 4096, 'HOST_RPC_JOURNAL_MISSING')
        journal = self.root/'requests.sqlite3-journal'
        if journal.exists() or journal.is_symlink():
            private(journal)
        connection = sqlite3.connect(path, timeout=1, isolation_level=None)
        try:
            connection.execute('PRAGMA synchronous=FULL')
            connection.execute('PRAGMA journal_mode=DELETE')
            connection.execute('PRAGMA cache_size=-2048')
            require(connection.execute('SELECT value FROM binding').fetchone() == (self.pin,),
                    'HOST_RPC_JOURNAL_BINDING')
            count, expected = connection.execute('SELECT (SELECT count(*) FROM requests),'
                                                '(SELECT requests FROM checkpoint)').fetchone()
            require(count == expected, 'HOST_RPC_JOURNAL_COUNT')
            yield connection
        finally:
            connection.close()

    def prepare(self):
        require(not any(self.root.iterdir()), 'HOST_RPC_FRESH_STATE_REQUIRED')
        for name in ('requests.sqlite3', 'execution.lock'):
            descriptor = os.open(self.root/name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
        connection = sqlite3.connect(self.root/'requests.sqlite3', isolation_level=None)
        try:
            connection.execute('PRAGMA synchronous=FULL')
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('CREATE TABLE binding(value TEXT NOT NULL)')
            connection.execute('INSERT INTO binding VALUES (?)', (self.pin,))
            connection.execute('CREATE TABLE checkpoint(requests INTEGER NOT NULL)')
            connection.execute('INSERT INTO checkpoint VALUES (0)')
            connection.execute('CREATE TABLE requests(id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, '
                               'request BLOB NOT NULL, state TEXT NOT NULL, response BLOB)')
            connection.commit()
        finally:
            connection.close()
        sync(self.root)
        atomic(self.root/'initialized.json', canonical(dict(config_sha256=self.pin, schema=PURPOSE)))
        return dict(result='INACTIVE_HOST_PREPARED', **self.identity())

    def response(self, request, result):
        require(len(canonical(result)) <= LIMIT // 2, 'HOST_RPC_RESULT_BOUNDS')
        return signed(dict(purpose=PURPOSE, request_sha256=digest(canonical(request)),
                           request_id=request['id'], identity=self.identity(), result=result), self.key)

    def recorded(self, connection, request_id):
        row = connection.execute('SELECT state,response,sha256,request FROM requests WHERE id=?',
                                 (request_id,)).fetchone()
        if row is None:
            return None
        state, response, checksum, raw = row
        request = document(raw)
        require(request['id'] == request_id and digest(raw) == checksum and
                request['config_sha256'] == self.pin and state in ('EXECUTING', 'COMPLETED'),
                'HOST_RPC_RECORD_BINDING')
        if state == 'EXECUTING':
            require(response is None, 'HOST_RPC_UNSETTLED_RESPONSE')
        else:
            response = document(response)
            body = verified(response, self.config['receipt_public'])
            require(body['purpose'] == PURPOSE and body['request_sha256'] == checksum and
                    body['request_id'] == request_id and body['identity'] == dict(self.identity(),
                        boot_id=request['boot_id']), 'HOST_RPC_RESPONSE_BINDING')
        return state, response, checksum

    def authenticate(self, envelope):
        require(len(canonical(envelope)) <= LIMIT, 'HOST_RPC_DOCUMENT_BOUNDS')
        request = verified(envelope, self.config['controller']['public'])
        require(set(request) == {'purpose', 'id', 'controller', 'target', 'generation', 'config_sha256',
                                'boot_id', 'issued_at', 'deadline', 'action', 'payload'}, 'HOST_RPC_REQUEST')
        require(request['purpose'] == PURPOSE and hex_value(request['id']) and
                request['controller'] == self.config['controller']['machine_id'] and
                request['target'] == self.config['machine_id'] and request['generation'] == self.config['generation']
                and request['config_sha256'] == self.pin, 'HOST_RPC_REQUEST_BINDING')
        require(type(request['issued_at']) is int and type(request['deadline']) is int and
                0 < request['deadline'] - request['issued_at'] <= 90 and
                request['issued_at'] - 5 <= time.time() <= request['deadline'], 'HOST_RPC_REQUEST_EXPIRED')
        require(request['action'] in {'status', 'qualify', 'result', *self.config['actions']}, 'HOST_RPC_ACTION')
        require(request['boot_id'] == self.identity()['boot_id'] or
                request['boot_id'] is None and request['action'] in ('status', 'qualify', 'result'),
                'HOST_RPC_STALE_BOOT')
        return request

    def invoke(self, action, payload):
        def limits():
            resource.setrlimit(resource.RLIMIT_FSIZE, (2 * LIMIT, 2 * LIMIT))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        for binding in action['pins']:
            pinned(binding)
        with tempfile.TemporaryFile(dir=self.root) as output, tempfile.TemporaryFile(dir=self.root) as errors:
            child = subprocess.Popen(action['argv'], stdin=subprocess.PIPE, stdout=output, stderr=errors,
                                     env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C.UTF-8'},
                                     start_new_session=True, preexec_fn=limits)
            try:
                child.communicate(canonical(payload), timeout=action['timeout'])
            except BaseException:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()
                raise
            if child.returncode != 0:
                errors.seek(0)
                raise subprocess.CalledProcessError(child.returncode, action['argv'],
                                                     stderr=errors.read(LIMIT))
            output.seek(0)
            return document(output.read(LIMIT + 1))

    def qualify(self):
        value = self.invoke(self.config['qualification'], self.identity())
        require(set(value) == {'identity', 'result', 'bindings_sha256', 'unresolved'} and
                value['identity'] == self.identity() and value['result'] == 'LOCAL_RUNTIME_QUALIFIED' and
                hex_value(value['bindings_sha256']) and value['unresolved'] == [], 'HOST_RPC_LOCAL_QUALIFICATION')
        atomic(self.root/'qualified.json', canonical(value))
        return value

    def dispatch(self, envelope):
        request = self.authenticate(envelope)
        action, payload = request['action'], request['payload']
        with self.connection() as connection:
            if action == 'result':
                require(hex_value(payload), 'HOST_RPC_RESULT_ID')
                row = self.recorded(connection, payload)
                return self.response(request, dict(state='NOT_FOUND' if row is None else row[0],
                    response=None if row is None else row[1],
                    original_sha256=None if row is None else row[2], replay_permitted=False))
            if action == 'status':
                require(payload is None, 'HOST_RPC_STATUS_PAYLOAD')
                count = connection.execute("SELECT count(*) FROM requests WHERE state != 'COMPLETED'").fetchone()[0]
                return self.response(request, dict(unresolved=count, replay_permitted=False))
            descriptor = os.open(private(self.root/'execution.lock'), os.O_RDONLY | os.O_NOFOLLOW)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if action == 'qualify':
                    require(payload is None, 'HOST_RPC_QUALIFICATION_PAYLOAD')
                    require(connection.execute("SELECT count(*) FROM requests WHERE state != 'COMPLETED'").fetchone()[0]
                            == 0, 'HOST_RPC_UNRESOLVED_OPERATION')
                    return self.response(request, self.qualify())
                if not self.config['actions'][action]['mutating']:
                    return self.response(request, self.invoke(self.config['actions'][action], payload))
                raw = canonical(request)
                existing = self.recorded(connection, request['id'])
                if existing is not None:
                    require(existing[2] == digest(raw), 'HOST_RPC_ID_REUSE')
                    if existing[0] == 'COMPLETED':
                        return existing[1]
                    return self.response(request, dict(state='UNKNOWN', replay_permitted=False))
                require(connection.execute("SELECT count(*) FROM requests WHERE state != 'COMPLETED'").fetchone()[0]
                        == 0, 'HOST_RPC_UNRESOLVED_OPERATION')
                qualified = document(private(self.root/'qualified.json').read_bytes())
                require(qualified['identity'] == self.identity(), 'HOST_RPC_REQUALIFICATION_REQUIRED')
                authorization = self.invoke(self.config['authorization'],
                                            dict(identity=self.identity(), request=request))
                require(set(authorization) == {'result', 'identity', 'request_sha256', 'admission_sha256'} and
                        authorization['result'] == 'AUTHORIZED' and authorization['identity'] == self.identity() and
                        authorization['request_sha256'] == digest(raw) and hex_value(authorization['admission_sha256']),
                        'HOST_RPC_AUTHORITY_NOT_ADMITTED')
                require(shutil.disk_usage(self.root).free >= 64 * LIMIT, 'HOST_RPC_DISK_RESERVE')
                self.authenticate(envelope)
                connection.execute('BEGIN IMMEDIATE')
                try:
                    connection.execute('INSERT INTO requests VALUES (?,?,?,?,NULL)',
                                       (request['id'], digest(raw), raw, 'EXECUTING'))
                    connection.execute('UPDATE checkpoint SET requests=requests+1')
                    connection.commit()
                except BaseException:
                    connection.rollback()
                    raise
                result = self.invoke(self.config['actions'][action], payload)
                require(type(result) is dict and
                        len(canonical(result)) <= LIMIT // 4 and
                        result.get('result') in self.config['actions'][action]['terminal_results'],
                        'HOST_RPC_UNSETTLED_RESULT')
                answer = self.response(request, result)
                connection.execute('UPDATE requests SET state=?,response=? WHERE id=?',
                                   ('COMPLETED', canonical(answer), request['id']))
                return answer
            finally:
                os.close(descriptor)
