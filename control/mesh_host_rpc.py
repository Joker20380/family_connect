"""Host-local authenticated RPC journal; transport loss never authorizes reexecution."""
from contextlib import contextmanager
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import selectors
import shutil
import signal
import sqlite3
import stat
import subprocess
import tempfile
import time
import zlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

PURPOSE = 'family-connect/physical-host-rpc/v2'
LIMIT = 1024 * 1024
JOURNAL_LAYOUT = 2
ACTIVE_LIMIT = 32
ARCHIVE_BATCH = 16
BOOT = Path('/proc/sys/kernel/random/boot_id')
MACHINE = Path('/etc/machine-id')
FAILURE_STAGES = frozenset({'lock_acquisition', 'authorization', 'observation_handler',
                            'result_validation', 'transport', 'unknown'})


@contextmanager
def failure_stage(stage):
    try:
        yield
    except Exception as error:
        if not hasattr(error, '_host_rpc_stage'):
            try:
                error._host_rpc_stage = stage
            except Exception:
                pass
        raise


def failure_diagnostic(error):
    stage = getattr(error, '_host_rpc_stage', 'unknown')
    if type(stage) is not str or stage not in FAILURE_STAGES:
        stage = 'unknown'
    if isinstance(error, BlockingIOError) and error.errno in (errno.EAGAIN, errno.EACCES):
        category = 'lock_contention' if stage == 'lock_acquisition' else 'would_block'
    elif isinstance(error, (TimeoutError, subprocess.TimeoutExpired)):
        category = 'timeout'
    elif isinstance(error, subprocess.CalledProcessError):
        category = 'subprocess_failure'
    elif isinstance(error, PermissionError):
        category = 'permission_denied'
    elif isinstance(error, ValueError):
        category = 'validation_failure'
    else:
        category = 'unknown'
    return dict(event='HOST_RPC_FAILURE', time_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                stage=stage, category=category)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def refusal_reason(error):
    reason = str(error)
    if isinstance(error, subprocess.CalledProcessError):
        raw = error.stderr or b''
        if isinstance(raw, bytes):
            raw = raw.decode('utf-8', errors='replace')
        lines = raw[-8192:].splitlines()
        match = re.fullmatch(r'(?:(?:ValueError|RuntimeError|AssertionError): |HOST_RPC_REFUSED:)'
                             r'([A-Z][A-Z0-9_]{1,95})', lines[-1] if lines else '')
        reason = match.group(1) if match else ''
    return reason if re.fullmatch(r'[A-Z][A-Z0-9_]{1,95}', reason) else 'HOST_RPC_COMPONENT_EXCEPTION'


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
        require(set(config) - {'observations', 'reconciliations'} == {'schema', 'root', 'machine_id', 'role', 'generation', 'controller',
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
        require(type(config['actions']) is dict and len(config['actions']) <= 16 and
                (config['actions'] or config.get('observations')) and
                all(re.fullmatch('[a-z][a-z-]{1,39}', name) and name not in ('status', 'qualify', 'result', 'observe', 'reconcile')
                    for name in config['actions']), 'HOST_RPC_ACTIONS')
        self.observations = config.get('observations', {})
        self.reconciliations = config.get('reconciliations', {})
        require(type(self.reconciliations) is dict and
                set(self.reconciliations) <= set(config['actions']), 'HOST_RPC_RECONCILIATION_BINDING')
        require(type(self.observations) is dict and len(self.observations) <= 16 and
                all(re.fullmatch('[a-z][a-z-]{1,39}', name) and name not in config['actions']
                    for name in self.observations), 'HOST_RPC_OBSERVATIONS')
        profiles = [(config['qualification'], False), (config['authorization'], False)]
        profiles.extend((action, True) for action in (*config['actions'].values(), *self.observations.values()))
        profiles.extend((action, True) for action in self.reconciliations.values())
        for action, terminal_required in profiles:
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
                    bool(action['terminal_results']) == terminal_required, 'HOST_RPC_TERMINAL_CONTRACT')
        require(config['qualification']['mutating'] is False and config['authorization']['mutating'] is False,
                'HOST_RPC_READ_ONLY_QUALIFIER')
        require(all(action['mutating'] for action in config['actions'].values()), 'HOST_RPC_BUSINESS_ACTIONS_ONLY')
        require(all(not action['mutating'] for action in self.observations.values()), 'HOST_RPC_OBSERVATION_READ_ONLY')
        require(all(not action['mutating'] and action['terminal_results'] == ['PROVEN_COMPLETED']
                    for action in self.reconciliations.values()), 'HOST_RPC_RECONCILIATION_READ_ONLY')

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
        require(marker == dict(config_sha256=self.pin, schema=PURPOSE, journal_layout=JOURNAL_LAYOUT),
                'HOST_RPC_JOURNAL_BINDING')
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
            connection.execute('BEGIN')
            require(connection.execute('SELECT value FROM binding').fetchone() == (self.pin,),
                    'HOST_RPC_JOURNAL_BINDING')
            count, expected = connection.execute('SELECT (SELECT coalesce(max(rowid),0) FROM requests),'
                                                '(SELECT requests FROM checkpoint)').fetchone()
            require(count == expected, 'HOST_RPC_JOURNAL_COUNT')
            count, floor, pending, archived, proof = connection.execute(
                'SELECT requests,high_water,pending,archived,floor_proof FROM checkpoint').fetchone()
            require(verified(document(proof), self.config['receipt_public']) == self.floor(count, floor, pending, archived),
                    'HOST_RPC_FLOOR_INTEGRITY')
            unresolved = connection.execute("SELECT id FROM requests INDEXED BY request_pending "
                "WHERE state NOT IN ('COMPLETED','ARCHIVED') LIMIT 2").fetchall()
            require(unresolved == ([] if pending is None else [(pending,)]), 'HOST_RPC_UNRESOLVED_INTEGRITY')
            latest = connection.execute('SELECT coalesce(max(position),0) FROM archives').fetchone()[0]
            require(latest == archived, 'HOST_RPC_ARCHIVE_CHECKPOINT')
            connection.execute('COMMIT')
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
            connection.execute('CREATE TABLE checkpoint(requests INTEGER NOT NULL, archived INTEGER NOT NULL, '
                               'scrub INTEGER NOT NULL, high_water INTEGER NOT NULL, pending TEXT, floor_proof BLOB NOT NULL)')
            connection.execute('INSERT INTO checkpoint VALUES (0,0,0,0,NULL,?)',
                               (canonical(signed(self.floor(0, 0, None, 0), self.key)),))
            connection.execute('CREATE TABLE requests(id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, '
                               'request BLOB, state TEXT NOT NULL, response BLOB, archive_position INTEGER)')
            connection.execute('CREATE INDEX request_state ON requests(state)')
            connection.execute("CREATE INDEX request_pending ON requests(id) WHERE state NOT IN ('COMPLETED','ARCHIVED')")
            connection.execute('CREATE TABLE archives(position INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, '
                               'sha256 TEXT NOT NULL, payload BLOB NOT NULL)')
            connection.commit()
        finally:
            connection.close()
        sync(self.root)
        atomic(self.root/'initialized.json', canonical(dict(config_sha256=self.pin, schema=PURPOSE,
                                                          journal_layout=JOURNAL_LAYOUT)))
        return dict(result='INACTIVE_HOST_PREPARED', **self.identity())

    def response(self, request, result):
        require(len(canonical(result)) <= LIMIT // 2, 'HOST_RPC_RESULT_BOUNDS')
        return signed(dict(purpose=PURPOSE, request_sha256=digest(canonical(request)),
                           request_id=request['id'], identity=self.identity(), result=result), self.key)

    def floor(self, count, sequence, pending, archived):
        require(type(count) is int and count >= 0 and type(sequence) is int and 0 <= sequence < 2**63,
                'HOST_RPC_FLOOR_SHAPE')
        require(type(archived) is int and 0 <= archived <= count and
                (pending is None or hex_value(pending)), 'HOST_RPC_FLOOR_SHAPE')
        return dict(purpose=PURPOSE+'/floor', config_sha256=self.pin, requests=count, high_water=sequence,
                    pending=pending, archived=archived)

    def recorded(self, connection, request_id):
        row = connection.execute('SELECT state,response,sha256,request,archive_position FROM requests WHERE id=?',
                                 (request_id,)).fetchone()
        if row is None:
            return None
        state, response, checksum, raw, position = row
        if state == 'ARCHIVED':
            require(raw is None and response is None and type(position) is int,
                    'HOST_RPC_ARCHIVE_BINDING')
            archived = self.unarchive(connection, position, request_id)
            raw, response, state = canonical(archived['request']), canonical(archived['response']), 'COMPLETED'
        else:
            require(position is None, 'HOST_RPC_ACTIVE_ARCHIVE_CONFLICT')
        request = document(raw)
        require(request['id'] == request_id and digest(raw) == checksum and
                request['config_sha256'] == self.pin and state in ('EXECUTING', 'COMPLETED'),
                'HOST_RPC_RECORD_BINDING')
        if state == 'EXECUTING':
            require(response is None, 'HOST_RPC_UNSETTLED_RESPONSE')
        else:
            response = document(response)
            body = verified(response, self.config['receipt_public'])
            expected_identity = dict(self.identity(), boot_id=request['boot_id'])
            if 'reconciliation' in body:
                settlement = body['reconciliation']
                require(set(settlement) == {'request', 'proof'}, 'HOST_RPC_RECONCILIATION_RECORD')
                fresh = verified(settlement['request'], self.config['controller']['public'])
                proof = settlement['proof']
                require(set(fresh) == set(request) and fresh['purpose'] == PURPOSE and
                        fresh['id'] != request_id and hex_value(fresh['id']) and fresh['action'] == 'reconcile' and
                        fresh['payload'] == request_id and fresh['sequence'] == 0 and
                        all(fresh[name] == request[name] for name in ('controller', 'target', 'generation', 'config_sha256')) and
                        type(fresh['issued_at']) is int and type(fresh['deadline']) is int and
                        0 < fresh['deadline']-fresh['issued_at'] <= 90 and
                        fresh['issued_at']-5 <= proof['observed_at'] <= fresh['deadline'],
                        'HOST_RPC_RECONCILIATION_REQUEST')
                expected_identity = dict(expected_identity, boot_id=fresh['boot_id'])
                self.reconciliation_proof(request, proof, expected_identity)
                require(body['result'] == proof['value'], 'HOST_RPC_RECONCILIATION_VALUE')
            require(body['purpose'] == PURPOSE and body['request_sha256'] == checksum and
                    body['request_id'] == request_id and body['identity'] == expected_identity, 'HOST_RPC_RESPONSE_BINDING')
        return state, response, checksum

    def unarchive(self, connection, position, request_id):
        row = connection.execute('SELECT id,sha256,payload FROM archives WHERE position=?',
                                 (position,)).fetchone()
        require(row is not None and row[0] == request_id and len(row[2]) <= 2 * LIMIT and
                digest(row[2]) == row[1], 'HOST_RPC_ARCHIVE_INTEGRITY')
        decompressor = zlib.decompressobj()
        raw = decompressor.decompress(row[2], 2 * LIMIT + 1)
        require(len(raw) <= 2 * LIMIT and decompressor.eof and not decompressor.unused_data and
                not decompressor.unconsumed_tail, 'HOST_RPC_ARCHIVE_BOUNDS')
        value = json.loads(raw, object_pairs_hook=unique)
        require(canonical(value) == raw and set(value) == {'request', 'response', 'config_sha256'} and
                value['config_sha256'] == self.pin and value['request']['id'] == request_id,
                'HOST_RPC_ARCHIVE_BINDING')
        return value

    def history(self, connection):
        archived, scrub = connection.execute('SELECT archived,scrub FROM checkpoint').fetchone()
        if archived:
            position = scrub % archived + 1
            row = connection.execute('SELECT id FROM archives WHERE position=?', (position,)).fetchone()
            require(row is not None, 'HOST_RPC_ARCHIVE_INTEGRITY')
            request_id = row[0]
            require(connection.execute('SELECT state,archive_position FROM requests WHERE id=?',
                    (request_id,)).fetchone() == ('ARCHIVED', position), 'HOST_RPC_ARCHIVE_REPLAY_INDEX')
            self.recorded(connection, request_id)
            connection.execute('UPDATE checkpoint SET scrub=?', (position,))
        active = connection.execute("SELECT id FROM requests WHERE state='COMPLETED' ORDER BY rowid LIMIT ?",
                                    (ACTIVE_LIMIT,)).fetchall()
        if len(active) < ACTIVE_LIMIT:
            return
        require(shutil.disk_usage(self.root).free >= 64 * LIMIT, 'HOST_RPC_DISK_RESERVE')
        records = []
        for (request_id,) in active[:ARCHIVE_BATCH]:
            state, response, checksum = self.recorded(connection, request_id)
            raw = connection.execute('SELECT request FROM requests WHERE id=?', (request_id,)).fetchone()[0]
            value = canonical(dict(request=document(raw), response=response, config_sha256=self.pin))
            require(state == 'COMPLETED' and len(value) <= 2 * LIMIT, 'HOST_RPC_UNSETTLED_ARCHIVE')
            payload = zlib.compress(value)
            require(len(payload) <= 2 * LIMIT, 'HOST_RPC_ARCHIVE_BOUNDS')
            records.append((request_id, digest(payload), payload))
        connection.execute('BEGIN IMMEDIATE')
        try:
            for offset, (request_id, checksum, payload) in enumerate(records, 1):
                position = archived + offset
                connection.execute('INSERT INTO archives VALUES (?,?,?,?)',
                                   (position, request_id, checksum, payload))
                self.unarchive(connection, position, request_id)
                changed = connection.execute("UPDATE requests SET request=NULL,response=NULL,state='ARCHIVED',"
                    "archive_position=? WHERE id=? AND state='COMPLETED'", (position, request_id))
                require(changed.rowcount == 1, 'HOST_RPC_ARCHIVE_CONCURRENT_CHANGE')
            count, floor, pending = connection.execute('SELECT requests,high_water,pending FROM checkpoint').fetchone()
            connection.execute('UPDATE checkpoint SET archived=?,floor_proof=?',
                (archived+len(records), canonical(signed(self.floor(count, floor, pending, archived+len(records)), self.key))))
            connection.commit()
        except BaseException:
            connection.rollback()
            raise

    def authenticate(self, envelope):
        require(len(canonical(envelope)) <= LIMIT, 'HOST_RPC_DOCUMENT_BOUNDS')
        request = verified(envelope, self.config['controller']['public'])
        require(set(request) == {'purpose', 'id', 'controller', 'target', 'generation', 'config_sha256',
                                'boot_id', 'issued_at', 'deadline', 'action', 'payload', 'sequence'}, 'HOST_RPC_REQUEST')
        require(request['purpose'] == PURPOSE and hex_value(request['id']) and
                request['controller'] == self.config['controller']['machine_id'] and
                request['target'] == self.config['machine_id'] and request['generation'] == self.config['generation']
                and request['config_sha256'] == self.pin, 'HOST_RPC_REQUEST_BINDING')
        require(type(request['issued_at']) is int and type(request['deadline']) is int and
                0 < request['deadline'] - request['issued_at'] <= 90 and
                request['issued_at'] - 5 <= time.time() <= request['deadline'], 'HOST_RPC_REQUEST_EXPIRED')
        require(request['action'] in {'status', 'qualify', 'result', *self.config['actions']} or
                request['action'] == 'observe' and self.observations or
                request['action'] == 'reconcile' and self.reconciliations, 'HOST_RPC_ACTION')
        mutating = request['action'] in self.config['actions'] and self.config['actions'][request['action']]['mutating']
        require(type(request['sequence']) is int and 0 <= request['sequence'] < 2**63 and
                (request['sequence'] > 0 if mutating else request['sequence'] == 0), 'HOST_RPC_SEQUENCE')
        require(request['boot_id'] == self.identity()['boot_id'] or
                request['boot_id'] is None and request['action'] in ('status', 'qualify', 'result'),
                'HOST_RPC_STALE_BOOT')
        return request

    def invoke(self, action, payload):
        file_limit = 2 * LIMIT
        for binding in action['pins']:
            file_limit = max(file_limit, len(pinned(binding)))
        request = canonical(payload)
        require(len(request) <= LIMIT, 'HOST_RPC_HANDLER_INPUT')

        def limits():
            resource.setrlimit(resource.RLIMIT_FSIZE, (file_limit, file_limit))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        child = subprocess.Popen(action['argv'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C.UTF-8'},
                                 start_new_session=True, preexec_fn=limits)
        deadline = time.monotonic() + action['timeout']
        output, errors = bytearray(), bytearray()
        offset = 0
        try:
            with selectors.DefaultSelector() as selector:
                for stream, event, buffer in ((child.stdin, selectors.EVENT_WRITE, None),
                        (child.stdout, selectors.EVENT_READ, output), (child.stderr, selectors.EVENT_READ, errors)):
                    os.set_blocking(stream.fileno(), False)
                    selector.register(stream, event, buffer)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(action['argv'], action['timeout'])
                    for selected, event in selector.select(remaining):
                        stream = selected.fileobj
                        if event & selectors.EVENT_WRITE:
                            try:
                                offset += os.write(stream.fileno(), request[offset:offset+65536])
                            except BrokenPipeError:
                                offset = len(request)
                            if offset == len(request):
                                selector.unregister(stream)
                                stream.close()
                        else:
                            chunk = os.read(stream.fileno(), 65536)
                            if not chunk:
                                selector.unregister(stream)
                                stream.close()
                            else:
                                require(len(selected.data)+len(chunk) <= LIMIT, 'HOST_RPC_HANDLER_OUTPUT')
                                selected.data.extend(chunk)
                child.wait(timeout=max(.001, deadline-time.monotonic()))
        except BaseException:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
            raise
        finally:
            for stream in (child.stdin, child.stdout, child.stderr):
                stream.close()
        if child.returncode != 0:
            raise subprocess.CalledProcessError(child.returncode, action['argv'], stderr=bytes(errors))
        return document(bytes(output))

    def local_qualification(self):
        value = self.invoke(self.config['qualification'], self.identity())
        require(set(value) == {'identity', 'result', 'bindings_sha256', 'unresolved'} and
                value['identity'] == self.identity() and value['result'] == 'LOCAL_RUNTIME_QUALIFIED' and
                hex_value(value['bindings_sha256']) and value['unresolved'] == [], 'HOST_RPC_LOCAL_QUALIFICATION')
        return value

    def qualify(self):
        value = self.local_qualification()
        atomic(self.root/'qualified.json', canonical(value))
        return value

    def reconciliation_proof(self, request, proof, identity):
        require(request['action'] in self.reconciliations and type(proof) is dict and set(proof) == {
            'result', 'identity', 'request_sha256', 'observed_at', 'evidence_sha256', 'value'} and
            len(canonical(proof)) <= LIMIT//4 and proof['result'] == 'PROVEN_COMPLETED' and
            proof['identity'] == identity and proof['request_sha256'] == digest(canonical(request)) and
            type(proof['observed_at']) in (int, float) and hex_value(proof['evidence_sha256']) and
            type(proof['value']) is dict and
            proof['value'].get('result') in self.config['actions'][request['action']]['terminal_results'],
            'HOST_RPC_RECONCILIATION_PROOF')

    def reconcile(self, connection, envelope, request):
        require(hex_value(request['payload']), 'HOST_RPC_RECONCILIATION_ID')
        original_id = request['payload']
        existing = self.recorded(connection, original_id)
        require(existing is not None, 'HOST_RPC_RECONCILIATION_MISSING')
        if existing[0] == 'COMPLETED':
            return self.response(request, dict(state='COMPLETED', response=existing[1], replay_permitted=False))
        require(connection.execute('SELECT pending FROM checkpoint').fetchone()[0] == original_id,
                'HOST_RPC_RECONCILIATION_NOT_PENDING')
        original = document(connection.execute('SELECT request FROM requests WHERE id=?', (original_id,)).fetchone()[0])
        require(original['action'] in self.reconciliations, 'HOST_RPC_RECONCILIATION_UNSUPPORTED')
        self.local_qualification()
        self.authorize(request)
        require(shutil.disk_usage(self.root).free >= 64*LIMIT, 'HOST_RPC_DISK_RESERVE')
        started = time.time()
        proof = self.invoke(self.reconciliations[original['action']], dict(identity=self.identity(), request=original))
        self.reconciliation_proof(original, proof, self.identity())
        require(started <= proof['observed_at'] <= time.time(), 'HOST_RPC_RECONCILIATION_STALE')
        self.authenticate(envelope)
        answer = self.response(original, proof['value'])['body']
        answer['reconciliation'] = dict(request=envelope, proof=proof)
        answer = signed(answer, self.key)
        connection.execute('BEGIN IMMEDIATE')
        try:
            count, floor, pending, archived = connection.execute(
                'SELECT requests,high_water,pending,archived FROM checkpoint').fetchone()
            require(pending == original_id, 'HOST_RPC_RECONCILIATION_OWNER_CHANGED')
            changed = connection.execute("UPDATE requests SET state='COMPLETED',response=? WHERE id=? AND state='EXECUTING'",
                                         (canonical(answer), original_id))
            require(changed.rowcount == 1, 'HOST_RPC_RECONCILIATION_CONCURRENT_CHANGE')
            connection.execute('UPDATE checkpoint SET pending=NULL,floor_proof=?',
                (canonical(signed(self.floor(count, floor, None, archived), self.key)),))
            self.recorded(connection, original_id)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        return self.response(request, dict(state='COMPLETED', response=answer, replay_permitted=False))

    def qualify_local(self):
        descriptor = os.open(private(self.root/'execution.lock'), os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.connection() as connection:
                require(connection.execute('SELECT pending FROM checkpoint').fetchone()[0]
                        is None, 'HOST_RPC_UNRESOLVED_OPERATION')
                return self.qualify()
        finally:
            os.close(descriptor)

    def authorize(self, request):
        with failure_stage('authorization'):
            authorization = self.invoke(self.config['authorization'], dict(identity=self.identity(), request=request))
            require(set(authorization) == {'result', 'identity', 'request_sha256', 'admission_sha256'} and
                    authorization['result'] == 'AUTHORIZED' and authorization['identity'] == self.identity() and
                    authorization['request_sha256'] == digest(canonical(request)) and
                    hex_value(authorization['admission_sha256']), 'HOST_RPC_AUTHORITY_NOT_ADMITTED')

    def observe(self, envelope, request):
        payload = request['payload']
        require(type(payload) is dict and set(payload) == {'name', 'value'} and
                payload['name'] in self.observations, 'HOST_RPC_OBSERVATION_BINDING')
        with failure_stage('lock_acquisition'):
            descriptor = os.open(private(self.root/'execution.lock'), os.O_RDONLY | os.O_NOFOLLOW)
        try:
            with failure_stage('lock_acquisition'):
                fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
            with failure_stage('authorization'):
                self.authorize(request)
            action = self.observations[payload['name']]
            with failure_stage('observation_handler'):
                result = self.invoke(action, payload['value'])
            with failure_stage('result_validation'):
                require(type(result) is dict and len(canonical(result)) <= LIMIT // 4 and
                        result.get('result') in action['terminal_results'], 'HOST_RPC_OBSERVATION_RESULT')
            with failure_stage('authorization'):
                self.authenticate(envelope)
            with failure_stage('result_validation'):
                return self.response(request, result)
        finally:
            os.close(descriptor)

    def dispatch(self, envelope):
        with failure_stage('authorization'):
            request = self.authenticate(envelope)
        action, payload = request['action'], request['payload']
        with self.connection() as connection:
            if action == 'observe':
                return self.observe(envelope, request)
            if action == 'result':
                require(hex_value(payload), 'HOST_RPC_RESULT_ID')
                row = self.recorded(connection, payload)
                return self.response(request, dict(state='NOT_FOUND' if row is None else row[0],
                    response=None if row is None else row[1],
                    original_sha256=None if row is None else row[2], replay_permitted=False))
            if action == 'status':
                require(payload is None, 'HOST_RPC_STATUS_PAYLOAD')
                count = int(connection.execute('SELECT pending FROM checkpoint').fetchone()[0] is not None)
                floor = connection.execute('SELECT high_water FROM checkpoint').fetchone()[0]
                pending = connection.execute('SELECT pending FROM checkpoint').fetchone()[0]
                return self.response(request, dict(unresolved=count, pending=pending, high_water=floor, replay_permitted=False))
            descriptor = os.open(private(self.root/'execution.lock'), os.O_RDONLY | os.O_NOFOLLOW)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if action == 'reconcile':
                    return self.reconcile(connection, envelope, request)
                if action == 'qualify':
                    require(payload is None, 'HOST_RPC_QUALIFICATION_PAYLOAD')
                    require(connection.execute('SELECT pending FROM checkpoint').fetchone()[0]
                            is None, 'HOST_RPC_UNRESOLVED_OPERATION')
                    return self.response(request, self.qualify())
                raw = canonical(request)
                existing = self.recorded(connection, request['id'])
                if existing is not None:
                    require(existing[2] == digest(raw), 'HOST_RPC_ID_REUSE')
                    if existing[0] == 'COMPLETED':
                        return existing[1]
                    return self.response(request, dict(state='UNKNOWN', replay_permitted=False))
                count, floor = connection.execute('SELECT requests,high_water FROM checkpoint').fetchone()
                require(request['sequence'] > floor, 'HOST_RPC_SEQUENCE_RETIRED_NO_REPLAY')
                require(connection.execute('SELECT pending FROM checkpoint').fetchone()[0]
                        is None, 'HOST_RPC_UNRESOLVED_OPERATION')
                qualified = document(private(self.root/'qualified.json').read_bytes())
                require(qualified['identity'] == self.identity(), 'HOST_RPC_REQUALIFICATION_REQUIRED')
                self.authorize(request)
                require(shutil.disk_usage(self.root).free >= 64 * LIMIT, 'HOST_RPC_DISK_RESERVE')
                self.history(connection)
                self.authenticate(envelope)
                connection.execute('BEGIN IMMEDIATE')
                try:
                    connection.execute('INSERT INTO requests VALUES (?,?,?,?,NULL,NULL)',
                                       (request['id'], digest(raw), raw, 'EXECUTING'))
                    archived = connection.execute('SELECT archived FROM checkpoint').fetchone()[0]
                    connection.execute('UPDATE checkpoint SET requests=?,high_water=?,pending=?,floor_proof=?',
                        (count+1, request['sequence'], request['id'], canonical(signed(
                            self.floor(count+1, request['sequence'], request['id'], archived), self.key))))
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
                connection.execute('BEGIN IMMEDIATE')
                try:
                    connection.execute('UPDATE requests SET state=?,response=? WHERE id=?',
                                       ('COMPLETED', canonical(answer), request['id']))
                    connection.execute('UPDATE checkpoint SET pending=NULL,floor_proof=?',
                        (canonical(signed(self.floor(count+1, request['sequence'], None, archived), self.key)),))
                    connection.commit()
                except BaseException:
                    connection.rollback()
                    raise
                return answer
            finally:
                os.close(descriptor)
