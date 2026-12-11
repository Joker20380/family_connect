"""Pinned archive TLS listener and real renewal-node/ProductionController bindings."""
import argparse
from contextlib import contextmanager, redirect_stdout
import fcntl
import inspect
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import re
import signal
import secrets
import socket
import sqlite3
import struct
import stat
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts import mesh_normal_target as target
from scripts.mesh_runtime_history import History, MAX_BATCH_BYTES, MAX_BATCH_RECORDS, directory as history_directory

MAX_RPC = 2 * 1024 * 1024
CAPTURE_MODULE = None
READ_ACTIONS = frozenset(('inspect', 'public-gateway', 'public-authority', 'public-directory',
                          'stopped', 'readback', 'rollback-readback', 'recovery-evidence'))


def send(connection, value):
    raw = target.canonical(value)
    target.require(len(raw) <= MAX_RPC, 'TARGET_RPC_SIZE')
    connection.sendall(struct.pack('!I', len(raw)) + raw)


def receive(connection):
    def exact(size):
        chunks = bytearray()
        while len(chunks) < size:
            chunk = connection.recv(size - len(chunks))
            target.require(chunk, 'TARGET_RPC_EOF')
            chunks.extend(chunk)
        return bytes(chunks)
    size = struct.unpack('!I', exact(4))[0]
    target.require(0 < size <= MAX_RPC, 'TARGET_RPC_SIZE')
    return json.loads(exact(size))


def process_identity():
    return dict(pid=os.getpid(), start_ticks=Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19],
                boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                invocation_id=os.environ.get('INVOCATION_ID', ''))


def invocation():
    process = process_identity()
    return process['invocation_id'] or target.digest(target.canonical(process))[:32]


def gated_dispatch(node, request, gate):
    from node import dispatch
    inspect.signature(dispatch).bind(node, request)
    with gate.operation(), capture_module().external_operation():
        return dispatch(node, request)


def capture_module(root=None):
    global CAPTURE_MODULE
    if root is not None:
        specification = importlib.util.spec_from_file_location('successor_capture_gate', root / 'gate_runtime.py')
        CAPTURE_MODULE = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(CAPTURE_MODULE)
    if CAPTURE_MODULE is None:
        from control import capture_gate
        return capture_gate
    return CAPTURE_MODULE


def first_intent(root, receipt, kind, request_sha256=None):
    path = root / 'records/first-effect-intent.json'
    value = dict(effect_id=receipt['effect_id'], operation=receipt['operation'], kind=kind,
                 request_sha256=request_sha256, process=process_identity(), at=time.time())
    try:
        target.save(path, value)
        return target.digest(target.read(path))
    except FileExistsError:
        target.first_effect_status(root, receipt['effect_id'])
        return None


def first_result(root, receipt, kind, intent_pin, observed):
    if intent_pin is not None:
        target.save(root / 'records/first-effect-result.json', dict(effect_id=receipt['effect_id'],
                    intent_sha256=intent_pin, kind=kind, observed=observed, at=time.time()))


def check_runtime(config):
    from node import construct, dispatch
    from production_controller import ProductionController
    from production_transport import SshNode
    target.require(callable(dispatch) and callable(construct) and callable(ProductionController) and
                   callable(SshNode) and callable(capture_module().Gate), 'TARGET_RUNTIME_IMPORT')
    inspect.signature(dispatch).bind(None, {})
    target.tls_context(config)
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_pem_private_key
    node, source = construct(Path(config['root']) / 'config/node.json')
    try:
        target.require(source == json.loads(target.read(Path(config['root']) / 'config/node.json'))['source_sha256'],
                       'TARGET_SIGNER_SOURCE')
        _, issuer = node.validator.delegation_parser(json.loads(node.read('issuer.json')[0]),
                                                    node.validator.anchor, int(time.time()))
        key = load_pem_private_key(node.read('issuer.key')[0], None)
        target.require(key.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo) ==
                       issuer.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo),
                       'TARGET_SIGNER_KEY_MISMATCH')
    finally:
        os.close(node.pinned_archive_descriptor)
    target.command([config['python'], '-I', '-B', str(Path(config['root']) / 'publisher.py'),
                    '--root', config['root'], 'check'], target.Budget(time.time() + 30))


def serve_api(config, mapping, receipt):
    from control.friends import http_lifecycle
    import friends_http
    bind_gateway_routes(config)
    root = Path(config['root'])
    state = Path(config['target_root'])
    os.environ['FC_FRIENDS_RESTRICTED_DIR'] = str(state / config['restricted_dir'])
    reload_requested = threading.Event()
    signal.signal(signal.SIGHUP, lambda signum, frame: reload_requested.set())
    original = http_lifecycle.DrainingHTTPServer
    listener_prefix = 'api-listener-' + invocation()
    target.save(root / 'records' / (listener_prefix + '-intent.json'),
                dict(effect_id=receipt['effect_id'], process=process_identity(), at=time.time()))
    intent = target.digest(target.read(root / 'records' / (listener_prefix + '-intent.json')))

    class ReloadableTLS(original):
        def __init__(self, address, handler):
            self.context = target.tls_context(config)
            super().__init__((config['tls']['bind'], config['tls']['port']), handler)
            database = state / mapping['root'] / 'access.db'
            with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as connection:
                schema_version = connection.execute('PRAGMA schema_version').fetchone()[0]
            target.save(root / 'records' / (listener_prefix + '-result.json'),
                        dict(effect_id=receipt['effect_id'], intent_sha256=intent, kind='API_START_AND_TLS_LISTEN',
                             observed=dict(listener=list(self.socket.getsockname()),
                                           socket_inode=os.fstat(self.socket.fileno()).st_ino,
                                           process=process_identity(), database_inode=database.stat().st_ino,
                                           database_schema_version=schema_version)))

        def get_request(self):
            connection, address = super().get_request()
            try:
                if reload_requested.is_set():
                    reload_requested.clear()
                    try:
                        self.context = target.tls_context(config)
                    except Exception:
                        target.save(root / 'records' / ('tls-refused-' + str(time.time_ns()) + '.json'),
                                    dict(result='RELOAD_REFUSED_OLD_CONTEXT_RETAINED', process=process_identity()))
                return self.context.wrap_socket(connection, server_side=True), address
            except BaseException:
                connection.close()
                raise

    http_lifecycle.DrainingHTTPServer = ReloadableTLS
    class LoadHandler(friends_http.Handler):
        def do_GET(self):
            if self.path != '/status/server-load.json':
                self.reply(404, dict(error='not-found'))
                return
            sample = target.load_observation(config)
            self.reply(200 if sample['current'] else 503,
                       sample['public'] if sample['current'] else dict(error='unavailable'))

    friends_http.Handler = LoadHandler
    os.environ['FC_FRIENDS_RESTRICTED_DIR'] = str(state / config['restricted_dir'])
    sys.argv = ['friends-http', '--root', str(state / mapping['root']), '--port', '8443',
                '--notices-export', str(state / mapping['notices_export']),
                '--local-gateway', mapping['physical_gateway'], '--capture-gate', str(root / 'gate')]
    friends_http.main()


def bind_gateway_routes(config):
    binding = config.get('successor_receiver')
    if binding is None:
        return
    contract = json.loads(target.pinned(binding['plan']))
    target.require('endpoints' in contract, 'TARGET_RECEIVER_ROUTES_MISSING')
    from control.friends import gateway_dispatch
    original = gateway_dispatch.registration_command
    roles = {'185.251.89.19': 'RU', '185.10.158.212': 'NL1', '185.10.158.196': 'NL2'}
    def registration_command(host, local_gateway):
        target.require(host in roles and local_gateway in roles, 'TARGET_UNMAPPED_LOGICAL_GATEWAY')
        command = original(host, local_gateway)
        if host == local_gateway:
            target.require(roles[host] == 'NL1', 'TARGET_LOCAL_RECEIVER_ROLE')
            return command
        route = contract['endpoints'][roles[host]]['route']
        target.require(route['user'] == 'root' and route['command'] == 'register' and route['port'] == 22,
                       'TARGET_RECEIVER_ROUTE_PROTOCOL')
        for name in ('identity', 'known_hosts'):
            target.pinned(route[name])
        return ['/usr/bin/ssh', '-F', '/dev/null', '-i', route['identity']['path'], '-o', 'IdentitiesOnly=yes',
                '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'UserKnownHostsFile=' + route['known_hosts']['path'], 'root@' + route['host'], 'register']
    gateway_dispatch.registration_command = registration_command


def execute_rpc(node, request, gate, root, receipt, *, budget=None):
    if budget is not None:
        budget.remaining()
    if request['action'] in READ_ACTIONS:
        return gated_dispatch(node, request, gate)
    history = History(root, 'coordinator', receipt['effect_id'])
    with history.database() as connection:
        history.checkpoint(connection)
        history.assert_active(connection, [target.within(root / 'records/cycles' / request['operation_id'],
                                                        root / 'records/cycles')])
    request_pin = target.digest(target.canonical(request))
    intent_path = root / 'records' / ('rpc-' + request_pin + '-intent.json')
    result_path = root / 'records' / ('rpc-' + request_pin + '-result.json')
    if intent_path.exists():
        intent = json.loads(target.read(intent_path))
        target.require(intent['request_sha256'] == request_pin and intent['effect_id'] == receipt['effect_id'],
                       'TARGET_RPC_INTENT_CHANGED')
        target.require(result_path.exists(), 'TARGET_RPC_UNKNOWN_NO_REPLAY')
        completed = json.loads(target.read(result_path))
        target.require(completed['intent_sha256'] == target.digest(target.read(intent_path)), 'TARGET_RPC_RESULT_CHANGED')
        return completed['value']
    target.save(intent_path, dict(request=request, request_sha256=request_pin, effect_id=receipt['effect_id'],
                                 action=request['action'], process=process_identity(), at=time.time()))
    first = first_intent(root, receipt, 'SIGNER_DISPATCH', request_pin)
    value = gated_dispatch(node, request, gate)
    if budget is not None:
        budget.remaining()
    target.save(result_path, dict(intent_sha256=target.digest(target.read(intent_path)), value=value,
                                 at=time.time(), process=process_identity()))
    first_result(root, receipt, 'SIGNER_DISPATCH', first,
                 dict(action=request['action'], request_path=str(intent_path), request_sha256=request_pin,
                      result_path=str(result_path), result_sha256=target.digest(target.read(result_path)),
                      process=process_identity()))
    return value


def serve_signer_locked(config, receipt):
    from node import construct
    root = Path(config['root'])
    node, source = construct(root / 'config/node.json')
    gate = capture_module().Gate(root / 'gate')
    stopping = threading.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda signum, frame: stopping.set())
    socket_path = root / 'records/signer.sock'
    if socket_path.exists():
        info = socket_path.lstat()
        target.require(stat.S_ISSOCK(info.st_mode) and info.st_uid == 0, 'TARGET_SIGNER_SOCKET_TYPE')
        with socket.socket(socket.AF_UNIX) as probe:
            try:
                probe.connect(str(socket_path))
            except ConnectionRefusedError:
                socket_path.unlink()
                target.sync_directory(socket_path.parent)
            else:
                raise ValueError('TARGET_SIGNER_ALREADY_LIVE')
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(socket_path))
        os.chmod(root / 'records/signer.sock', 0o600)
        server.listen(4)
        server.settimeout(.2)
        while not stopping.is_set():
            try:
                connection, _ = server.accept()
            except TimeoutError:
                continue
            with connection:
                try:
                    connection.settimeout(20)
                    _, uid, _ = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                    target.require(uid == 0, 'TARGET_SIGNER_PEER')
                    request = receive(connection)
                    target.require(request['expected_source_sha256'] == source, 'TARGET_SIGNER_SOURCE')
                    cycle = target.within(root / 'records/cycles' / request['operation_id'], root / 'records/cycles')
                    cycle_intent = json.loads(target.read(cycle / 'intent.json'))
                    target.require(cycle_intent['effect_id'] == receipt['effect_id'] and
                                   cycle_intent['operation_id'] == request['operation_id'], 'TARGET_SIGNER_OPERATION')
                    active = json.loads(target.read(root / 'activation.json'))
                    target.require(cycle_intent['admission_sha256'] == active['admission_sha256'] and
                                   cycle_intent['transfer_operation'] == receipt['operation'], 'TARGET_CYCLE_ADMISSION')
                    cycle_budget = cycle_deadline(config, cycle_intent, request['action'])
                    target.require(request['action'] != 'online', 'TARGET_ONLINE_RUNTIME_NOT_QUALIFIED')
                    value = execute_rpc(node, request, gate, root, receipt, budget=cycle_budget)
                    cycle_budget.remaining()
                    send(connection, dict(ok=True, value=value))
                except Exception:
                    try:
                        send(connection, dict(ok=False, result='UNKNOWN_NO_AUTOMATIC_RETRY'))
                    except OSError:
                        pass


def serve_signer(config, receipt):
    descriptor = os.open(Path(config['root']) / 'records/signer.lock',
                         os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        serve_signer_locked(config, receipt)
    finally:
        os.close(descriptor)


def cycle_deadline(config, intent, action):
    created, expires = intent['created_at'], intent['expires_at']
    seconds = config.get('cycle_seconds', 600)
    target.require(type(created) in (float, int) and type(expires) in (float, int) and
                   0 < expires - created <= seconds <= 600 and created <= time.time(), 'TARGET_CYCLE_DEADLINE')
    budget = target.Budget(expires + (120 if action in READ_ACTIONS else 0))
    budget.remaining()
    return budget


class CoordinatorOutput(io.StringIO):
    def write(self, text):
        super().write(text[:max(0, MAX_RPC + 1 - self.tell())])
        return len(text)


class CoordinatorDiagnostic:
    REASONS = frozenset(('CONTROLLER_CONFIG', 'NODE_CONFIG_SCHEMA', 'SOURCE_IDENTITY_MISMATCH',
        'API_IDENTITY_MISMATCH', 'TRUST_ROOT_CHANGED', 'ROOT_REQUIRED', 'NODE_ROLE', 'SSH_CONFIG',
        'GATEWAY_SET_REQUIRED', 'GATEWAY_SET_BINDING', 'GATEWAY_BINDING', 'RU_NL_MISMATCH',
        'ADMISSION_MODE_MISMATCH', 'STALE_NODE_STATE', 'STALE_OPERATION', 'SCHEDULED_SCOPE',
        'SCHEDULED_SCOPE_CHANGED', 'MAINTENANCE_REQUIRED', 'MAINTENANCE_APPROVAL_REQUIRED',
        'OFFLINE_AUTHORITY_RENEWAL_REQUIRED', 'TARGET_SIGNER_RESULT_UNKNOWN',
        'TARGET_COORDINATOR_OPERATION', 'TARGET_COORDINATOR_ROUTE', 'TARGET_CYCLE_DEADLINE',
        'TARGET_PHYSICAL_MAINTENANCE_REQUIRED', 'TARGET_PHYSICAL_MAINTENANCE_ROUTE',
        'TARGET_PHYSICAL_MAINTENANCE_RESULT_SIZE', 'TARGET_PIN_CHANGED', 'UNKNOWN'))
    ACTIONS = READ_ACTIONS | frozenset(('acquire', 'quiesce', 'prepare', 'stage', 'promote',
        'commit-decision', 'resume', 'cleanup', 'fence', 'restore', 'rollback', 'publish-directory',
        'authority-request', 'finalize-fenced-rollback', 'rollback-registry-overlay'))
    STAGES = frozenset(('config', 'construct', 'controller-initialization', 'signer-connect',
        'signer-send', 'signer-receive', 'signer-rejection', 'public-authority', 'public-gateway',
        'inspect', 'admission-validation', 'decision', 'read', 'repeated-read', 'transaction-save',
        'subsequent-mutations', 'UNKNOWN'))

    def __init__(self):
        self.started = time.monotonic()
        self.first = None
        self.reads = 0
        self.codes = {}

    @contextmanager
    def step(self, stage, role='UNKNOWN', action='UNKNOWN'):
        try:
            yield
        except BaseException as error:
            if self.first is None:
                self.first = (stage, role, action, error)
            raise

    def wrap(self, function, stage):
        code = getattr(function, '__code__', None)
        if code is not None:
            self.codes[code] = stage
        def observed(*arguments, **keywords):
            current = stage
            if stage == 'read':
                self.reads += 1
                current = 'repeated-read' if self.reads > 1 else 'read'
            with self.step(current):
                return function(*arguments, **keywords)
        return observed

    def emit(self, error, output, operation, receipt, rejected):
        try:
            cause = error.__context__ if error.__context__ is not None else error
            stage, role, action = 'UNKNOWN', 'UNKNOWN', 'UNKNOWN'
            if self.first is not None:
                stage, role, action, cause = self.first
            else:
                trace = cause.__traceback__
                while trace is not None:
                    stage = self.codes.get(trace.tb_frame.f_code, stage)
                    trace = trace.tb_next
            if isinstance(cause, SystemExit) and cause.__context__ is not None:
                cause = cause.__context__
            reason = 'UNKNOWN'
            output.seek(0)
            raw = output.read(8193)
            if len(raw.encode('utf-8')) <= 8192:
                try:
                    value = json.loads(raw)
                except (ValueError, RecursionError):
                    value = None
                if type(value) is dict:
                    candidate = value.get('cause') if value.get('result') == 'FAIL_CLOSED' else value.get('result')
                    if type(candidate) is str and candidate in self.REASONS:
                        reason = candidate
            if cause.args and type(cause.args[0]) is str and cause.args[0] in self.REASONS:
                reason = cause.args[0]
            types = (rejected, SystemExit, ValueError, TypeError, RuntimeError, KeyError, OSError,
                     FileNotFoundError, PermissionError, ConnectionRefusedError, BrokenPipeError,
                     TimeoutError, json.JSONDecodeError, subprocess.CalledProcessError, subprocess.TimeoutExpired)
            names = {kind: kind.__name__ for kind in types}
            names[rejected] = 'Rejected'
            event = dict(event='COORDINATOR_FAILURE', utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                operation_id=operation if type(operation) is str and
                    re.fullmatch(r'scheduled-[0-9]{1,12}-[a-f0-9]{16}', operation) else 'UNKNOWN',
                effect_id=receipt.get('effect_id') if type(receipt.get('effect_id')) is str and
                    re.fullmatch(r'[a-f0-9]{64}', receipt['effect_id']) else 'UNKNOWN',
                stage=stage if stage in self.STAGES else 'UNKNOWN',
                role=role if role in ('RU', 'NL', 'NL2') else 'UNKNOWN',
                action=action if type(action) is str and action in self.ACTIONS else 'UNKNOWN',
                reason=reason, exception_type=names.get(type(cause), 'UNKNOWN'),
                exit_code=error.code if type(error.code) is int and 0 <= error.code <= 255 else 'UNKNOWN',
                elapsed_ms=max(0, min(2147483647, int((time.monotonic() - self.started) * 1000))))
            sys.stderr.write(json.dumps(event, sort_keys=True) + '\n')
            sys.stderr.flush()
        except BaseException:
            pass


def coordinate_cycle(config, receipt, operation):
    import runtime_controller
    root = Path(config['root'])
    cycle_intent = json.loads(target.read(root / 'records/cycles' / operation / 'intent.json'))
    native_ssh = runtime_controller.SshNode
    settings = json.loads(target.read(root / 'config/coordinator.json'))
    cleaned = {}
    rpc_files = {}
    diagnostic = CoordinatorDiagnostic()

    def completed(role, action, value):
        if action == 'cleanup':
            target.require(value['operation_id'] == operation and value['result'] == 'CLEANED',
                           'TARGET_COORDINATOR_CLEANUP_READBACK')
            cleaned[role] = value
        return value

    class DeadlineSshNode:
        def __init__(self, *arguments, **keywords):
            self.node = native_ssh(*arguments, **keywords)
            self.role = 'NL' if keywords.get('forced') == settings['ssh'] else 'NL2'
            target.require(self.role == 'NL' or keywords.get('forced') == settings['secondary']['ssh'],
                           'TARGET_COORDINATOR_ROUTE')

        def call(self, action, operation_id, payload=None):
            with diagnostic.step(action if action in ('public-gateway', 'inspect') else
                                 'subsequent-mutations' if action not in READ_ACTIONS else 'UNKNOWN', self.role, action):
                return self.dispatch(action, operation_id, payload)

        def dispatch(self, action, operation_id, payload=None):
            target.require(operation_id == operation, 'TARGET_COORDINATOR_OPERATION')
            budget = cycle_deadline(config, cycle_intent, action)
            binding = config.get('successor_receiver')
            physical = json.loads(target.pinned(binding['plan'])) if binding else {}
            if physical.get('schema') == 'fc-mesh-successor-distributed-v2':
                target.pinned(binding['script'])
                target.pinned(physical['python'])
                role = 'NL1' if self.role == 'NL' else 'NL2'
                target.require(role in physical.get('maintenance', {}), 'TARGET_PHYSICAL_MAINTENANCE_REQUIRED')
                route = physical['maintenance'][role]['route']
                target.require(self.node.route == dict(key=route['key']['path'], known_hosts=route['known_hosts']['path'],
                    target=route['target']), 'TARGET_PHYSICAL_MAINTENANCE_ROUTE')
                request = dict(schema=1, role='NL', action=action, operation_id=operation_id,
                    expected_source_sha256=self.node.expected_source_sha256, payload=payload)
                completed_rpc = subprocess.run([physical['python']['path'], '-I', '-B', binding['script']['path'],
                    '--plan', binding['plan']['path'], '--plan-sha256', binding['plan']['sha256'], 'renewal'],
                    input=target.canonical(dict(role=role, request=request,
                        cycle=str(root/'records/cycles'/operation/'intent.json'))), capture_output=True,
                    timeout=min(120, budget.remaining()), check=True)
                target.require(len(completed_rpc.stdout) <= MAX_RPC, 'TARGET_PHYSICAL_MAINTENANCE_RESULT_SIZE')
                value = json.loads(completed_rpc.stdout)
            else:
                value = self.node.call(action, operation_id, payload)
            budget.remaining()
            return completed(self.role, action, value)

    class SocketNode:
        def __init__(self, node, source):
            self.source = source

        def call(self, action, operation_id, payload=None):
            with diagnostic.step(action if action in ('public-authority', 'inspect') else
                                 'subsequent-mutations' if action not in READ_ACTIONS else 'UNKNOWN', 'RU', action):
                return self.dispatch(action, operation_id, payload)

        def dispatch(self, action, operation_id, payload=None):
            target.require(operation_id == operation, 'TARGET_COORDINATOR_OPERATION')
            budget = cycle_deadline(config, cycle_intent, action)
            with socket.socket(socket.AF_UNIX) as connection:
                connection.settimeout(min(120, budget.remaining()))
                with diagnostic.step('signer-connect', 'RU', action):
                    connection.connect(str(root / 'records/signer.sock'))
                request = dict(schema=1, role='RU', action=action, operation_id=operation_id,
                               expected_source_sha256=self.source, payload=payload)
                with diagnostic.step('signer-send', 'RU', action):
                    send(connection, request)
                with diagnostic.step('signer-receive', 'RU', action):
                    response = receive(connection)
                with diagnostic.step('signer-rejection', 'RU', action):
                    target.require(response['ok'] is True, 'TARGET_SIGNER_RESULT_UNKNOWN')
                budget.remaining()
                if action not in READ_ACTIONS:
                    request_pin = target.digest(target.canonical(request))
                    for suffix in ('intent', 'result'):
                        path = root / 'records' / ('rpc-' + request_pin + '-' + suffix + '.json')
                        rpc_files[str(path)] = target.digest(target.read(path))
                return completed('RU', action, response['value'])

    runtime_controller.LocalNode = SocketNode
    runtime_controller.SshNode = DeadlineSshNode
    sys.argv = ['runtime_controller', '--config', str(root / 'config/coordinator.json'), '--mode', 'scheduled',
                '--operation', operation]
    output = CoordinatorOutput()
    original = {name: getattr(runtime_controller, name) for name in
                ('construct', 'ProductionController', 'parse', 'read_private', 'require')}
    class ObservedController(original['ProductionController']):
        pass
    for name, stage in (('__init__', 'controller-initialization'), ('read', 'read'),
                        ('check_admission', 'admission-validation'), ('decision', 'decision'),
                        ('save', 'transaction-save')):
        setattr(ObservedController, name, diagnostic.wrap(getattr(original['ProductionController'], name), stage))
    runtime_controller.ProductionController = ObservedController
    for name, stage in (('construct', 'construct'), ('parse', 'config'), ('read_private', 'config')):
        setattr(runtime_controller, name, diagnostic.wrap(original[name], stage))
    def controller_require(condition, reason):
        with diagnostic.step('config' if reason == 'CONTROLLER_CONFIG' else 'UNKNOWN'):
            return original['require'](condition, reason)
    runtime_controller.require = controller_require
    try:
        with redirect_stdout(output):
            runtime_controller.main()
    except SystemExit as error:
        if error.code not in (None, 0):
            diagnostic.emit(error, output, operation, receipt, runtime_controller.Rejected)
        raise
    finally:
        for name, value in original.items():
            setattr(runtime_controller, name, value)
    raw = output.getvalue().encode()
    target.require(len(raw) <= MAX_RPC, 'TARGET_COORDINATOR_RESULT_SIZE')
    value = json.loads(raw)
    target.require(value['result'] in ('NOOP', 'COMMITTED'), 'TARGET_COORDINATOR_UNSETTLED')
    if value['result'] == 'COMMITTED':
        target.require(value['operation_id'] == operation, 'TARGET_COORDINATOR_OPERATION')
        transaction = target.read(Path(settings['coordinator_state']) / 'transaction.json')
        record = json.loads(transaction)
        target.require(record['operation_id'] == operation and record['state'] == 'COMMITTED' and
                       record['commit_decided'] is True, 'TARGET_COORDINATOR_COMMIT_READBACK')
        value['transaction_sha256'] = target.digest(transaction)
        target.require(set(cleaned) == {'RU', 'NL', 'NL2'}, 'TARGET_COORDINATOR_CLEANUP_READBACK')
    else:
        target.require(not cleaned and not rpc_files, 'TARGET_NOOP_WITH_EFFECTS')
    value['history_settlement'] = dict(schema='fc-mesh-cycle-settlement-v1', operation_id=operation,
                                      cleaned=cleaned, rpc_files=rpc_files)
    return value


def retained_cycles(root):
    protected = set()
    marker = root / 'initial-publications.json'
    if marker.exists():
        protected.update(Path(value['path']) for value in json.loads(target.read(marker))['publications'].values())
    first = root / 'records/first-effect-result.json'
    if first.exists():
        observed = json.loads(target.read(first))['observed']
        request = json.loads(target.read(observed['request_path']))['request']
        protected.add(root / 'records/cycles' / request['operation_id'])
    return protected


def cycle_record(root, cycle, effect_id):
    intent_raw = target.read(cycle / 'intent.json')
    intent = json.loads(intent_raw)
    target.require(intent['effect_id'] == effect_id and intent['operation_id'] == cycle.name,
                   'TARGET_CYCLE_BINDING')
    target.require((cycle / 'result.json').exists(), 'TARGET_CYCLE_UNKNOWN_NO_REPLAY')
    terminal = json.loads(target.read(cycle / 'result.json'))
    value = terminal['value']
    target.require(terminal['intent_sha256'] == target.digest(intent_raw) and
                   value['result'] in ('NOOP', 'COMMITTED'), 'TARGET_CYCLE_UNSETTLED')
    proof = value.get('history_settlement')
    if proof is None:
        return None
    target.require(proof['schema'] == 'fc-mesh-cycle-settlement-v1' and
                   proof['operation_id'] == cycle.name, 'TARGET_CYCLE_SETTLEMENT')
    files = list(cycle.iterdir())
    if value['result'] == 'COMMITTED':
        target.require(set(proof['cleaned']) == {'RU', 'NL', 'NL2'} and all(
            item['result'] == 'CLEANED' and item['operation_id'] == cycle.name
            for item in proof['cleaned'].values()), 'TARGET_CYCLE_SETTLEMENT')
    else:
        target.require(not proof['cleaned'] and not proof['rpc_files'], 'TARGET_NOOP_WITH_EFFECTS')
    for spelling, checksum in proof['rpc_files'].items():
        path = target.within(spelling, root / 'records')
        target.require(path.parent == root / 'records' and re.fullmatch(r'rpc-[a-f0-9]{64}-(intent|result)\.json', path.name)
                       and target.digest(target.read(path)) == checksum, 'TARGET_CYCLE_RPC_BINDING')
        files.append(path)
    return dict(path=cycle, files=files, settlement=value)


def rotate_history(history, connection, folder, maximum, records):
    entries = sorted(folder.iterdir())
    history.assert_active(connection, entries)
    if len(entries) < maximum:
        return
    protected = retained_cycles(history.root)
    protected.add(entries[-1])
    selected = [record for record in records if record is not None and record['path'] not in protected]
    target.require(selected, 'TARGET_HISTORY_NO_SETTLED_RECORDS')
    batch = []
    raw_bytes = 0
    encoded_bytes = 512
    for record in selected[:MAX_BATCH_RECORDS]:
        sizes = {str(path.relative_to(history.root)): path.stat().st_size for path in record['files']}
        header = dict(name=str(record['path'].relative_to(history.root)), settlement=record['settlement'],
                      files={name: dict(sha256='0' * 64, data='') for name in sizes})
        overhead = len(target.canonical(header)) + 1
        encoded = overhead + sum(4 * ((size + 2) // 3) for size in sizes.values())
        if raw_bytes + sum(sizes.values()) > MAX_BATCH_BYTES // 2 or encoded_bytes + encoded > MAX_BATCH_BYTES:
            break
        batch.append(record)
        raw_bytes += sum(sizes.values())
        encoded_bytes += encoded
    target.require(batch, 'TARGET_HISTORY_RECORD_TOO_LARGE')
    history.archive(connection, batch)
    target.require(len(list(folder.iterdir())) < maximum, 'TARGET_HISTORY_ACTIVE_LIMIT')


def maintenance_lock(root, *, exclusive):
    descriptor = os.open(root / 'records/maintenance.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def publish(config, receipt, role):
    root = Path(config['root'])
    maintenance = None
    if role != 'paid':
        try:
            maintenance = maintenance_lock(root, exclusive=False)
        except BlockingIOError:
            return
    lock = os.open(root / 'records' / (role + '.lock'), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = root / 'records/publications' / role
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.sync_directory(folder.parent)
        history = History(root, role, receipt['effect_id'])
        with history.database() as connection:
            history.recover(connection)
            target.publication_history(root, role, receipt['effect_id'])
            maximum = config.get('max_publications', 10000)
            target.require(type(maximum) is int and 0 < maximum <= 100000, 'TARGET_PUBLICATION_HISTORY_LIMIT')
            records = [dict(path=cycle, files=list(cycle.iterdir()),
                            settlement=json.loads(target.read(cycle / 'result.json')))
                       for cycle in sorted(folder.iterdir())]
            rotate_history(history, connection, folder, maximum, records)
        cycle = folder / ('publication-' + str(time.time_ns()) + '-' + secrets.token_hex(4))
        cycle.mkdir(mode=0o700)
        target.sync_directory(folder)
        active = json.loads(target.read(root / 'activation.json'))
        now = time.time()
        target.save(cycle / 'intent.json', dict(role=role, created_at=now, expires_at=now + 60,
                    effect_id=receipt['effect_id'], transfer_operation=receipt['operation'],
                    admission_sha256=active['admission_sha256'], process=process_identity(),
                    runtime_identity=target.runtime_identity(config), business_replay=False))
        def limits():
            resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024, 2 * 1024 * 1024))

        with capture_module().Gate(root / 'gate').operation(), capture_module().external_operation():
            with (cycle / 'stdout').open('xb') as output, (cycle / 'stderr').open('xb') as errors:
                process = subprocess.Popen([config['python'], '-I', '-B', str(root / 'publisher.py'),
                    '--root', str(root), '--cycle', str(cycle), role], stdout=output, stderr=errors,
                    preexec_fn=limits)
                target.save(cycle / 'child.json', dict(pid=process.pid, parent=process_identity(), at=time.time()))
                code = process.wait(timeout=62)
            target.Budget(now + 60).remaining()
            target.require(code == 0, 'TARGET_PUBLICATION_UNKNOWN_NO_REPLAY')
            native = target.read(cycle / 'native-result.json')
            value = json.loads(native)
            target.require(value['intent_sha256'] == target.digest(target.read(cycle / 'intent.json')) and
                           value['value']['result'] in (role.upper() + '_PUBLISHED', 'SKIPPED_MAINTENANCE'),
                           'TARGET_PUBLICATION_NATIVE_RESULT')
            target.save(cycle / 'result.json', dict(intent_sha256=value['intent_sha256'],
                        native_result_sha256=target.digest(native), value=value['value'],
                        effect_id=receipt['effect_id'], at=time.time(), process=process_identity()))
    finally:
        os.close(lock)
        if maintenance is not None:
            os.close(maintenance)


def coordinate(config, receipt):
    root = Path(config['root'])
    maintenance = maintenance_lock(root, exclusive=True)
    descriptor = os.open(root / 'records/coordinator.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if config.get('publishers') is not None:
            for role in ('chat', 'directory'):
                history = History(root, role, receipt['effect_id'])
                with history.database() as connection:
                    history.recover(connection)
                target.publication_history(root, role, receipt['effect_id'])
        cycles = root / 'records/cycles'
        if not cycles.exists():
            cycles.mkdir(mode=0o700)
            target.sync_directory(cycles.parent)
        maximum = config.get('max_cycles', 1440)
        target.require(type(maximum) is int and 0 < maximum <= 10000,
                       'TARGET_CYCLE_BUDGET_EXHAUSTED')
        history = History(root, 'coordinator', receipt['effect_id'])
        with history.database() as connection:
            history.recover(connection)
            records = [cycle_record(root, cycle, receipt['effect_id']) for cycle in sorted(cycles.iterdir())]
            rotate_history(history, connection, cycles, maximum, records)
        operation = 'scheduled-' + str(int(time.time())) + '-' + secrets.token_hex(8)
        cycle = cycles / operation
        cycle.mkdir(mode=0o700)
        target.sync_directory(cycles)
        seconds = config.get('cycle_seconds', 600)
        target.require(type(seconds) is int and 1 <= seconds <= 600, 'TARGET_CYCLE_DEADLINE')
        created_at = time.time()
        active = json.loads(target.read(root / 'activation.json'))
        target.save(cycle / 'intent.json', dict(effect_id=receipt['effect_id'], operation_id=operation,
                    transfer_operation=receipt['operation'], process=process_identity(), at=created_at,
                    created_at=created_at, expires_at=created_at + seconds,
                    admission_sha256=active['admission_sha256'], runtime_identity=target.runtime_identity(config),
                    business_replay=False))
        budget = target.Budget(created_at + seconds)
        value = coordinate_cycle(config, receipt, operation)
        budget.remaining()
        target.save(cycle / 'result.json', dict(intent_sha256=target.digest(target.read(cycle / 'intent.json')), value=value))
    finally:
        os.close(descriptor)
        os.close(maintenance)


def load_record(history, cycle):
    target.within(cycle, history.root / 'records/publications/load')
    history_directory(cycle)
    if not (cycle / 'intent.json').exists():
        target.require(not (cycle / 'result.json').exists(), 'TARGET_LOAD_RESULT_WITHOUT_INTENT')
        return None
    intent = json.loads(target.read(cycle / 'intent.json'))
    target.require(intent['effect_id'] == history.effect_id and intent['sample_id'] == cycle.name,
                   'TARGET_LOAD_HISTORY_BINDING')
    if not (cycle / 'result.json').exists():
        return None
    files = {path.name: target.read(path) for path in cycle.iterdir()}
    settlement = json.loads(files['result.json'])
    history.load_settlement(cycle.name, settlement, files)
    return dict(path=cycle, files=list(cycle.iterdir()), settlement=settlement)


def sample_load(config, receipt):
    root = Path(config['root'])
    lock = os.open(root / 'records/load.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = root / 'records/publications/load'
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.sync_directory(folder.parent)
        history = History(root, 'load', receipt['effect_id'])
        with history.database() as connection:
            history.recover(connection)
            maximum = config.get('max_publications', 10000)
            target.require(type(maximum) is int and 0 < maximum <= 100000, 'TARGET_PUBLICATION_HISTORY_LIMIT')
            records = [load_record(history, cycle) for cycle in sorted(folder.iterdir())]
            rotate_history(history, connection, folder, maximum, records)
            cycle = folder / ('load-sample-' + invocation())
            history.assert_active(connection, [cycle])
        cycle.mkdir(mode=0o700)
        target.sync_directory(folder)
        sample_load_cycle(config, receipt, cycle)
    finally:
        os.close(lock)


def sample_load_cycle(config, receipt, cycle):
    settings = config['load_publisher']
    for name in ('script', 'config'):
        target.pinned(settings[name])
    identity = settings['identity']
    account = target.pwd.getpwnam(identity['name'])
    target.require((account.pw_uid, account.pw_gid) == (identity['uid'], identity['gid']), 'TARGET_LOAD_IDENTITY')
    executable = target.load_interpreter(config)
    def drop_identity():
        target.drop_load_identity(identity)
        os.umask(0o022)
        resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024, 2 * 1024 * 1024))

    target.save(cycle / 'intent.json', dict(effect_id=receipt['effect_id'], sample_id=cycle.name,
                identity=identity, process=process_identity(), at=time.time(),
                runtime_identity=target.runtime_identity(config), business_replay=False))
    with (cycle / 'stdout').open('xb') as output, (cycle / 'stderr').open('xb') as errors:
        completed = subprocess.run([executable, '-I', '-B', settings['script']['path'], '--config', settings['config']['path'],
            '--config-sha256', settings['config']['sha256'], '--output', settings['output'], 'sample'],
            stdout=output, stderr=errors, timeout=40, check=True, preexec_fn=drop_identity)
        os.fsync(output.fileno())
        os.fsync(errors.fileno())
    observed = target.load_observation(config)
    target.save(cycle / 'result.json', dict(effect_id=receipt['effect_id'], result='LOAD_SAMPLE_COMPLETED',
                intent_sha256=target.digest(target.read(cycle / 'intent.json')), exit_code=completed.returncode,
                stdout_sha256=target.digest(target.read(cycle / 'stdout')),
                stderr_sha256=target.digest(target.read(cycle / 'stderr')), value=observed, at=time.time()))


def run(args):
    history = args.action != 'initialize-gate'
    plan, config, mapping, budget = target.load(args.plan, args.plan_sha256, history=history,
                                               stage_only=args.action in ('namespace-check', 'load-check'))
    root = Path(config['root'])
    if args.action == 'load-check':
        receipt = json.loads(target.read(root / 'staged.json'))
        target.require(receipt == target.result(plan, args.plan_sha256, config, 'STAGED_INACTIVE',
                       receipt['pins'], package=True), 'TARGET_STAGE_BINDING')
        target.verify_files(root, receipt, budget)
        identity = target.runtime_identity(config)
        observed = target.load_preflight(config, budget)
        budget.remaining()
        print(json.dumps(dict(result='LOAD_SANDBOX_OBSERVED', operation=plan['operation'],
              plan_sha256=args.plan_sha256, effect_id=receipt['effect_id'], process=process_identity(),
              identity=identity, load=observed, business_effect=False)))
        return
    if args.action == 'namespace-check':
        receipt = json.loads(target.read(root / 'staged.json'))
        target.require(receipt == target.result(plan, args.plan_sha256, config, 'STAGED_INACTIVE',
                       receipt['pins'], package=True), 'TARGET_STAGE_BINDING')
        target.verify_files(root, receipt, budget)
        identity = target.runtime_identity(config)
        sys.path.insert(0, str(root / 'application/friends-http.pyz'))
        module = importlib.import_module('control.friends.chat_sync')
        expected = str(root / 'application/friends-http.pyz/control/friends/chat_sync.py')
        target.require(module.__file__ == expected, 'TARGET_API_IMPORT_PROVENANCE')
        output = target.command([config['python'], '-I', '-B', str(root / 'publisher.py'),
                                 '--root', str(root), 'namespace-check'], budget)
        budget.remaining()
        print(json.dumps(dict(result='RUNTIME_NAMESPACE_OBSERVED', operation=plan['operation'],
              plan_sha256=args.plan_sha256, effect_id=receipt['effect_id'], process=process_identity(),
              identity=identity, api_module=expected, publisher=json.loads(output), business_effect=False)))
        return
    receipt = target.staged_receipt(plan, args.plan_sha256, config, budget)
    archive = 'friends-http.pyz' if args.action == 'api' else 'native-api.pyz'
    sys.path[:0] = [str(root / 'application'), str(root / 'application' / archive)]
    capture_module(root)
    os.environ['FC_FRIENDS_RESTRICTED_DIR'] = str(Path(config['target_root']) / config['restricted_dir'])
    if args.action == 'check':
        check_runtime(config)
        return
    intent = json.loads(target.read(root / 'activation-intent.json'))
    target.require(intent['effect_id'] == receipt['effect_id'], 'TARGET_ACTIVATION_BINDING')
    if args.action == 'initialize-gate':
        target.admission_read(intent['admission_path'], intent['admission_sha256'], plan, args.plan_sha256,
                              receipt['effect_id'], budget, receipt)
    if args.action == 'initialize-gate':
        capture_module().initialize(root / 'gate')
        target.sync_directory(root)
        return
    activation = json.loads(target.read(root / 'activation.json'))
    target.require(activation['effect_id'] == receipt['effect_id'] and
                   activation['admission_sha256'] == intent['admission_sha256'], 'TARGET_ACTIVATION_BINDING')
    target.admission_read(intent['admission_path'], intent['admission_sha256'], plan, args.plan_sha256,
                          receipt['effect_id'], budget, receipt, admitted_at=activation['admitted_at'])
    publications = target.initial_publications(config, receipt)
    if args.action == 'coordinator' or (root / 'activated.json').exists():
        target.require(publications['result'] == 'CONFIRMED', 'TARGET_INITIAL_PUBLICATIONS_MISSING')
    if args.action == 'reload-tls':
        observed = target.units(config, budget, inactive=False)
        target.require(observed['api']['ActiveState'] == 'active' and int(observed['api']['MainPID']) > 1,
                       'TARGET_API_NOT_LIVE')
        target.tls_context(config)
        target.command(['/usr/bin/systemctl', 'reload', target.unit_name('api', config)], budget)
        certificate = target.tls_probe(config, budget)
        target.save(root / 'records' / ('tls-reload-' + str(time.time_ns()) + '.json'),
                    dict(effect_id=receipt['effect_id'], certificate_sha256=certificate,
                         invocation=observed['api']['InvocationID'], result='ACTUAL_TLS_LISTENER_VERIFIED'))
        return
    identity = target.runtime_identity(config)
    if args.action in ('api', 'signer'):
        target.save(root / 'records' / (args.action + '-start-' + invocation() + '.json'),
                    dict(effect_id=receipt['effect_id'], process=process_identity(), business_replay=False,
                         runtime_identity=identity))
    if args.action == 'api':
        serve_api(config, mapping, receipt)
    elif args.action == 'signer':
        serve_signer(config, receipt)
    elif args.action in ('chat', 'directory', 'paid'):
        publish(config, receipt, args.action)
    elif args.action == 'load':
        sample_load(config, receipt)
    else:
        coordinate(config, receipt)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--plan-sha256')
    parser.add_argument('--binding', type=Path)
    parser.add_argument('action', choices=('check', 'initialize-gate', 'api', 'signer', 'coordinator',
                                         'reload-tls', 'chat', 'paid', 'directory', 'load', 'namespace-check', 'load-check'))
    args = parser.parse_args()
    try:
        if args.binding is not None:
            target.require(args.plan is None and args.plan_sha256 is None, 'TARGET_BINDING_ARGUMENTS')
            binding = json.loads(target.read(target.absolute(args.binding)))
            args.plan, args.plan_sha256 = Path(binding['plan_path']), binding['plan_sha256']
        target.require(args.plan is not None and args.plan_sha256 is not None, 'TARGET_PLAN_REQUIRED')
        run(args)
    except Exception as error:
        reason = str(error)
        reason = reason if re.fullmatch(r'[A-Z][A-Z0-9_]{0,95}', reason) else 'PRECONDITION_OR_RUNTIME_EXCEPTION'
        print(json.dumps(dict(result='UNKNOWN_OR_REFUSED', automatic_retry=False,
                              reason=reason, exception_type=type(error).__name__[:64])))
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
