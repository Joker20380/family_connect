"""One reviewed operator operation; unchanged RU runtime, no automatic recovery."""
import argparse
import base64
import contextlib
import fcntl
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import select
import stat
import sys
import time


LIMIT = 1048576
SOURCE = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
SERIALIZER = '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
API = '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'
FIXTURE_API = '24713376b3e91a39041f651cc99f849497c1a9d373464ace8828cf5e60b5fbe9'
SLOTS = ('RU', 'NL', 'NL2')
READS = {'inspect', 'public-authority', 'public-gateway', 'stopped', 'readback', 'public-directory'}
WRITES = {'acquire', 'quiesce', 'prepare', 'stage', 'promote', 'commit-decision',
          'resume', 'cleanup', 'publish-directory'}
ORDER = ('acquire', 'quiesce', 'stage', 'promote', 'commit-decision', 'resume', 'cleanup')
TIMERS = ('family-connect-credential-renewal.timer', 'family-connect-restricted-directory-sync.timer')
SERVICES = ('family-connect-credential-renewal.service', 'family-connect-restricted-directory-sync.service')


class Refused(RuntimeError):
    pass


def require(condition, cause):
    if not condition:
        raise Refused(cause)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def process_start(pid):
    require(type(pid) is int and pid > 0, 'PROCESS_ID')
    return Path('/proc', str(pid), 'stat').read_text().rsplit(')', 1)[1].split()[19]


def private_read(path, limit=LIMIT):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.geteuid()
                and info.st_mode & 0o077 == 0 and info.st_size <= limit, 'PRIVATE_FILE_BINDING')
        with os.fdopen(os.dup(descriptor), 'rb') as stream:
            raw = stream.read(limit + 1)
        require(len(raw) <= limit, 'MESSAGE_LIMIT')
        return raw
    finally:
        os.close(descriptor)


def read_json(path):
    return json.loads(private_read(path))


def durable(path, value):
    path = Path(path)
    raw = canonical(value)
    require(len(raw) <= LIMIT, 'RECEIPT_LIMIT')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(os.dup(descriptor), 'wb') as stream:
            stream.write(raw)
            stream.flush()
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def folder(path):
    path = Path(path)
    path.mkdir(mode=0o700, parents=False, exist_ok=True)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and info.st_mode & 0o777 == 0o700, 'PRIVATE_DIRECTORY_BINDING')
    return path


class Journal:
    def __init__(self, path, operation, plan_sha256):
        self.path = folder(path)
        self.operation = operation
        self.before_effect = None
        self.binding = dict(operation=operation, plan_sha256=plan_sha256)
        marker = self.path / 'binding.json'
        if not marker.exists():
            durable(marker, self.binding)
        require(read_json(marker) == self.binding, 'FOREIGN_OPERATION')

    def unknown(self, cause):
        marker = self.path / 'unknown.json'
        if not marker.exists():
            durable(marker, dict(self.binding, cause=cause, utc=int(time.time())))

    def clear(self):
        require(not (self.path / 'unknown.json').exists(), 'OUTCOME_UNKNOWN_NO_REPLAY')
        for intent in self.path.glob('*.intent.json'):
            terminal = intent.with_name(intent.name.replace('.intent.', '.terminal.'))
            require(terminal.exists(), 'UNFINISHED_INTENT_NO_REPLAY')
            observed = read_json(terminal)
            require(all(observed.get(key) == value for key, value in self.binding.items())
                    and observed.get('outcome') == 'APPLIED', 'TERMINAL_RECEIPT_INVALID')

    def effect(self, key, payload, callback):
        descriptor = os.open(self.path / 'dispatch.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return self._effect(key, payload, callback)
        finally:
            os.close(descriptor)

    def _effect(self, key, payload, callback):
        require(re.fullmatch('[a-zA-Z0-9_.-]{1,160}', key), 'EFFECT_KEY')
        self.clear()
        intent = self.path / (key + '.intent.json')
        require(not intent.exists(), 'EFFECT_ALREADY_ATTEMPTED')
        durable(intent, dict(self.binding, key=key, payload_sha256=sha(canonical(payload)),
                             utc=int(time.time()), pid=os.getpid(), starttime=process_start(os.getpid())))
        try:
            if self.before_effect is not None:
                self.before_effect(dict(operation=self.operation, key=key, payload_sha256=sha(canonical(payload))))
            value = callback()
            durable(self.path / (key + '.terminal.json'), dict(self.binding, outcome='APPLIED',
                result_sha256=sha(canonical(value)), utc=int(time.time())))
            return value
        except BaseException as error:
            cause = str(error)
            self.unknown(cause if re.fullmatch('[A-Z][A-Z0-9_]{1,120}', cause) else type(error).__name__)
            raise


def load_plan(path, expected, *, now=None, read_only=False):
    raw = private_read(path)
    require(sha(raw) == expected, 'REVIEWED_PLAN_HASH')
    value = json.loads(raw)
    require(value['schema'] == 1 and value['purpose'] == 'OPERATOR_ADMIN_RENEWAL'
            and re.fullmatch('operator-admin-[a-z0-9-]{16,64}', value['operation']), 'PLAN_SCOPE')
    require(set(value['nodes']) == set(SLOTS), 'PLAN_NODES')
    require(type(value['not_before']) is int and type(value['expires']) is int
            and 0 < value['expires'] - value['not_before'] <= 900, 'PLAN_WINDOW')
    moment = int(time.time()) if now is None else now
    require(read_only or value['not_before'] <= moment < value['expires'], 'STALE_OPERATION')
    require(value['source_sha256'] == SOURCE and value['serializer_sha256'] == SERIALIZER, 'PINNED_SOURCE')
    require(len(value['runtime_files']) == 14 and sha(canonical(value['runtime_files'])) == SOURCE,
            'RUNTIME14_MANIFEST')
    validate_layout(value)
    return value


def validate_layout(plan):
    verify_api_binding(plan, plan['api_sha256'])
    root = '/var/lib/fc-operator-admin/' + plan['operation']
    require(plan['remote_wrapper'] == root + '/operator_admin_renewal.py'
            and plan['remote_plan'] == root + '/plan.json', 'COMPONENT_PATH')
    sandbox = plan['scope'] == 'FRESH_TEST_ONLY'
    for slot in SLOTS:
        entry = plan['nodes'][slot]
        package = '/var/lib/fc-profile-control/' + ('mesh2-eb0b5e68e49d' if slot == 'NL2' else 'mesh2-fcb3116414571654')
        python = '/opt/apps/family_connect/' + ('friends-restricted-runtime' if slot == 'NL2' else 'friends-access') + '/venv/bin/python'
        if sandbox:
            package = '/opt/fc-native-public'
            python = '/opt/apps/family_connect/friends-access/venv/bin/python'
        require(entry['python'] == python and entry['journal'] == root + '/' + slot, 'NODE_EXECUTION_PATH')
        if not sandbox:
            require(entry['runtime'] == package + '/renewal' and entry['config'] == package + '/node-fleet.json',
                    'PRODUCTION_NODE_PATH')
    if not sandbox:
        require(plan['controller_config'] == '/var/lib/fc-profile-control/mesh2-fcb3116414571654/controller-fleet.json'
                and plan['serializer'] == '/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py',
                'PRODUCTION_COORDINATOR_PATH')


def check_time(plan):
    require(plan['not_before'] <= int(time.time()) < plan['expires'], 'STALE_OPERATION')


def verify_api_binding(plan, actual):
    require(plan['scope'] in ('PRODUCTION_REVIEW', 'FRESH_TEST_ONLY'), 'API_SCOPE')
    expected = FIXTURE_API if plan['scope'] == 'FRESH_TEST_ONLY' else API
    require(actual == plan['api_sha256'] == expected, 'API_SOURCE_CHANGED')


def bind_runtime(plan, slot):
    sys.dont_write_bytecode = True
    spec = plan['nodes'][slot]
    require(Path(sys.executable).absolute() == Path(spec['python']), 'INTERPRETER_PATH')
    if plan['scope'] == 'FRESH_TEST_ONLY':
        require(Path('/opt/fc-test/issuance-mode.json').exists()
                and str(spec['config']).startswith('/opt/fc-issuance/'), 'TEST_ONLY_BOUNDARY')
    root = Path(spec['runtime'])
    require({path.name for path in root.glob('*.py')} == set(plan['runtime_files']), 'RUNTIME14_SET')
    for name, expected in plan['runtime_files'].items():
        require(sha((root / name).read_bytes()) == expected, 'RUNTIME_SOURCE_CHANGED')
    require(sha(private_read(spec['config'])) == spec['config_sha256'], 'NODE_CONFIG_CHANGED')
    sys.path.insert(0, str(root))
    module = importlib.import_module('node')
    for name in plan['runtime_files']:
        loaded = sys.modules.get(name[:-3])
        if loaded is not None:
            require(Path(loaded.__file__).resolve() == (root / name).resolve(), 'IMPORT_ORIGIN')
    node, source = module.construct(Path(spec['config']))
    configuration = read_json(spec['config'])
    verify_api_binding(plan, configuration['api_sha256'])
    import control.friends.restricted as restricted
    origins = {configuration['api_archive'] + '/control/friends/restricted.py',
               '/proc/self/fd/' + str(node.pinned_archive_descriptor) + '/control/friends/restricted.py'}
    require(restricted.__file__ in origins, 'API_IMPORT_ORIGIN')
    require(source == SOURCE and node.role == ('RU' if slot == 'RU' else 'NL')
            and node.gateway_slot == slot, 'RUNTIME_NODE_BINDING')
    return node


def node_state(node, operations=()):
    active = sorted(path.name for path in node.state.iterdir()
                    if path.name not in {'archive', 'completed.json', 'operation.lock'})
    completed = read_json(node.state / 'completed.json') if (node.state / 'completed.json').exists() else None
    proofs = {}
    for operation in operations:
        if completed is not None and operation in completed:
            require(re.fullmatch('[a-z0-9-]{16,96}', operation), 'ARCHIVE_OPERATION')
            archive = node.state / 'archive' / operation
            manifest = read_json(archive / 'archive-manifest.json')
            require(len(manifest) <= 256 and all('/' not in name and name not in ('.', '..') for name in manifest), 'ARCHIVE_PATH')
            proofs[operation] = dict(manifest=manifest, observed={name: sha(private_read(archive / name)) for name in manifest})
    return dict(owner=(node.state / 'owner.json').exists(), active=active, completed=completed,
                inspect=node.inspect(), archive_proofs=proofs)


def export_readback(node, plan, slot):
    value = dict(schema=1, slot=slot, source=SOURCE, operation=plan['operation'],
                 utc=int(time.time()), state=node_state(node, (plan['predecessor'], plan['operation'])))
    if slot == 'RU':
        value['authority'] = node.public_authority()
        value['anchor'] = base64.b64encode(node.validator.anchor).decode()
        value['gateway_ids'] = node.gateway_ids
        value['transaction'] = read_json(Path(read_json(plan['controller_config'])['coordinator_state']) / 'transaction.json')
        value['directories'] = {selected: base64.b64encode(node.directory_destination(selected).read_bytes()).decode()
                                for selected in ('NL', 'NL2')}
    else:
        profile = node.public_gateway()
        profile.pop('profile_sha256')
        value['snapshot'] = dict(schema=1, profile=profile,
            directory=base64.b64encode(node.read_directory()[0]).decode())
    return value


def verify_terminal(state, operation=None):
    require(state['owner'] is False and not state['active'], 'PARTICIPANT_NOT_TERMINAL')
    if operation is not None:
        completed = state['completed']
        require(completed is not None and operation in completed
                and completed[operation]['result'] == 'CLEANED', 'CLEANUP_UNCONFIRMED')
        proof = state['archive_proofs'][operation]
        require(proof['manifest'] == proof['observed']
                and sha(canonical(proof['manifest'])) == completed[operation]['manifest_sha256'], 'ARCHIVE_UNCONFIRMED')


def validate_request(plan, request, slot):
    require(type(request) is dict and set(request) == {'schema', 'operation', 'target', 'source',
            'contract', 'request'}, 'BROKER_ENVELOPE')
    require(request['schema'] == 1 and request['operation'] == plan['operation']
            and request['target'] == slot and request['source'] == SOURCE, 'WIRE_BINDING')
    body = request['request']
    if request['contract'] == 'READ_ONLY_SECURITY_SNAPSHOT':
        require(body == {'schema': 1, 'operation': 'READ_ONLY_SECURITY_SNAPSHOT'}
                and slot in ('NL', 'NL2'), 'SNAPSHOT_SCOPE')
        return 'snapshot'
    require(request['contract'] == 'CREDENTIAL_RENEWAL_RPC' and type(body) is dict
            and set(body) == {'schema', 'role', 'action', 'operation_id', 'expected_source_sha256', 'payload'},
            'RPC_SCHEMA')
    require(body['schema'] == 1 and body['operation_id'] == plan['operation']
            and body['role'] == ('RU' if slot == 'RU' else 'NL')
            and body['expected_source_sha256'] == SOURCE, 'RPC_BINDING')
    action = body['action']
    require(action in READS | WRITES | {'operator-state'}, 'ACTION_FORBIDDEN')
    require(slot == 'RU' or action not in {'prepare', 'public-authority', 'publish-directory'}, 'ACTION_ROLE')
    if action in READS | {'operator-state'}:
        require(body['payload'] is None, 'READ_PAYLOAD_FORBIDDEN')
    if action in WRITES:
        check_time(plan)
    return action


def envelope(plan, slot, action, payload=None):
    return dict(schema=1, operation=plan['operation'], target=slot, source=SOURCE,
                contract='CREDENTIAL_RENEWAL_RPC', request=dict(schema=1,
                role='RU' if slot == 'RU' else 'NL', action=action, operation_id=plan['operation'],
                expected_source_sha256=SOURCE, payload=payload))


def snapshot_envelope(plan, slot):
    return dict(schema=1, operation=plan['operation'], target=slot, source=SOURCE,
                contract='READ_ONLY_SECURITY_SNAPSHOT',
                request=dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'))


class Endpoint:
    def __init__(self, node, slot, plan, journal, dispatch):
        self.node, self.slot, self.plan, self.journal, self.dispatch = node, slot, plan, journal, dispatch

    def receive(self, request):
        action = validate_request(self.plan, request, self.slot)
        if action == 'operator-state':
            return node_state(self.node, (self.plan['predecessor'], self.plan['operation']))
        if action == 'snapshot':
            profile = self.node.public_gateway()
            profile.pop('profile_sha256')
            raw, _ = self.node.read_directory()
            require(len(raw) < 65536, 'DIRECTORY_LIMIT')
            return dict(schema=1, profile=profile, directory=base64.b64encode(raw).decode())
        if action not in WRITES:
            return self.dispatch(self.node, request['request'])
        if action in ORDER:
            index = ORDER.index(action)
            if index:
                require((self.journal.path / (self.slot + '.' + ORDER[index - 1] + '.terminal.json')).exists(),
                        'ACTION_ORDER')
        if action == 'acquire':
            verify_terminal(node_state(self.node, (self.plan['predecessor'],)), self.plan['predecessor'])
        key = self.slot + '.' + action
        if action == 'publish-directory':
            key += '.' + request['request']['payload']['gateway_slot']
        return self.journal.effect(key, request, lambda: self.dispatch(self.node, request['request']))


class BoundNode:
    def __init__(self, slot, plan, exchange):
        self.slot, self.plan, self.exchange = slot, plan, exchange

    def call(self, action, operation_id, payload=None):
        require(operation_id == self.plan['operation'], 'FOREIGN_OPERATION')
        return self.exchange(envelope(self.plan, self.slot, action, payload))


def frame_read(stream, timeout):
    deadline = time.monotonic() + timeout
    raw = bytearray()
    while True:
        remaining = deadline - time.monotonic()
        require(remaining > 0 and select.select([stream], [], [], remaining)[0], 'BROKER_TIMEOUT')
        chunk = os.read(stream.fileno(), 1)
        require(chunk, 'BROKER_DISCONNECTED')
        if chunk == b'\n':
            return json.loads(raw)
        raw.extend(chunk)
        require(len(raw) <= LIMIT, 'MESSAGE_LIMIT')


class StdioChannel:
    def __init__(self, journal, reader=None, writer=None):
        self.journal = journal
        self.reader = sys.stdin.buffer if reader is None else reader
        self.writer = sys.stdout.buffer if writer is None else writer
        self.sequence = 0

    def exchange(self, request):
        def send():
            self.sequence += 1
            sequence = self.sequence
            raw = canonical(dict(type='request', sequence=sequence, body=request))
            require(len(raw) <= LIMIT, 'MESSAGE_LIMIT')
            self.writer.write(raw + b'\n')
            self.writer.flush()
            response = frame_read(self.reader, 120)
            require(set(response) == {'sequence', 'request_sha256', 'ok', 'body'}
                    and response['sequence'] == sequence and response['request_sha256'] == sha(canonical(request))
                    and response['ok'] is True, 'REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED')
            return response['body']
        if request['contract'] == 'CREDENTIAL_RENEWAL_RPC' and request['request']['action'] in WRITES:
            return self.journal.effect('dispatch-' + request['target'] + '.' + request['request']['action'], request, send)
        return send()

    def ping(self, expected):
        self.sequence += 1
        self.writer.write(canonical(dict(type='checkpoint', sequence=self.sequence, body=expected)) + b'\n')
        self.writer.flush()
        response = frame_read(self.reader, 120)
        require(response.get('ok') is True and response.get('sequence') == self.sequence
                and response.get('request_sha256') == sha(canonical(expected)), 'BROKER_LIVENESS_UNKNOWN')

    def confirm(self, expected):
        self.sequence += 1
        frame = dict(type='verify', sequence=self.sequence, body=expected)
        self.writer.write(canonical(frame) + b'\n')
        self.writer.flush()
        response = frame_read(self.reader, 120)
        require(response.get('ok') is True and response.get('verified') is True
                and response.get('sequence') == self.sequence
                and response.get('request_sha256') == sha(canonical(expected)), 'INDEPENDENT_ACCEPTANCE_MISSING')
        return response


class BorrowedLock:
    def __init__(self, original):
        self.original = original
        self.pid = os.getpid()

    @contextlib.contextmanager
    def lock(self):
        require(os.getpid() == self.pid, 'COORDINATOR_LOCK_NOT_OWNED')
        yield


class TimerHolds:
    def __init__(self, journal, control, state):
        self.journal, self.control, self.state = journal, control, state
        self.before = {}

    def acquire(self):
        for unit in SERVICES:
            value = self.state(unit, self.control)
            require(value['ActiveState'] in ('inactive', 'failed') and value['MainPID'] == '0', 'WRITER_ACTIVE')
        self.before = {unit: self.state(unit, self.control) for unit in TIMERS}
        require(all(value['ActiveState'] in ('active', 'inactive') for value in self.before.values()), 'TIMER_TRANSITION')
        durable(self.journal.path / 'holds.json', self.before)
        for index, unit in enumerate(TIMERS):
            def stop(selected=unit):
                self.control('stop', selected)
                result = self.state(selected, self.control)
                require(result['ActiveState'] == 'inactive', 'HOLD_UNCONFIRMED')
                return result
            self.journal.effect('hold-' + str(index), dict(unit=unit), stop)

    def restore(self):
        require(read_json(self.journal.path / 'holds.json') == self.before, 'FOREIGN_HOLDS')
        for index, unit in enumerate(TIMERS):
            require(self.state(unit, self.control)['ActiveState'] == 'inactive', 'HOLD_LOST')
            if self.before[unit]['ActiveState'] == 'active':
                def start(selected=unit):
                    self.control('start', selected)
                    result = self.state(selected, self.control)
                    require(result['ActiveState'] == 'active', 'RESTORE_UNCONFIRMED')
                    return result
                self.journal.effect('restore-' + str(index), dict(unit=unit), start)


def terminal_admission(controller, plan, nodes):
    record = read_json(controller.root / 'transaction.json')
    require(record['state'] == 'COMMITTED' and record['commit_decided'] is True
            and record['operation_id'] == plan['predecessor'], 'PENDING_OR_FOREIGN_COORDINATOR')
    require(not (controller.root / 'owner.json').exists(), 'COORDINATOR_OWNER')
    requests = controller.root / 'recovery-requests'
    if requests.exists():
        require(not list(requests.iterdir()), 'RECOVERY_REQUEST_REQUIRES_EXPLICIT_RECONCILIATION')
    require(not list(controller.root.glob('*.intent.json')), 'COORDINATOR_UNFINISHED_INTENT')
    for remote in nodes.values():
        verify_terminal(remote.call('operator-state', plan['operation']), plan['predecessor'])


def load_serializer(plan):
    source = Path(plan['serializer'])
    require(sha(source.read_bytes()) == SERIALIZER, 'SERIALIZER_CHANGED')
    spec = importlib.util.spec_from_file_location('operator_pinned_serializer', source)
    serializer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(serializer)
    return serializer


def cleanup_owned(plan, plan_hash, node, slot, *, check_only=False):
    root = Path(plan['remote_plan']).parent
    require(root.name == plan['operation'] and root.resolve() == root, 'CLEANUP_SCOPE')
    require({path.name for path in root.iterdir()} == {'plan.json', 'operator_admin_renewal.py', slot}, 'FOREIGN_RESOURCE')
    require(sha(private_read(root / 'plan.json')) == plan_hash
            and sha(private_read(root / 'operator_admin_renewal.py')) == plan['wrapper_sha256'], 'CLEANUP_SOURCE')
    journal = Journal(root / slot, plan['operation'], plan_hash)
    journal.clear()
    verify_terminal(node_state(node, (plan['operation'],)), plan['operation'])
    require((journal.path / (slot + '.cleanup.terminal.json')).exists(), 'NATIVE_CLEANUP_UNCONFIRMED')
    markers = []
    if slot == 'RU':
        complete = read_json(journal.path / 'complete.json')
        require(complete['operation'] == plan['operation'] and complete['result'] == 'COMMITTED_CLEANED_DIRECTORIES_VERIFIED',
                'OVERALL_COMPLETION_UNCONFIRMED')
        require(read_json(journal.path / 'independent-acceptance.json').get('verified') is True, 'INDEPENDENT_ACCEPTANCE_MISSING')
        serializer = load_serializer(plan)
        holds = read_json(journal.path / 'holds.json')
        require(set(holds) == set(TIMERS), 'FOREIGN_HOLDS')
        for unit, before in holds.items():
            require(serializer.state(unit)['ActiveState'] == before['ActiveState'], 'HOLDS_NOT_RESTORED')
        coordinator = Path(read_json(plan['controller_config'])['coordinator_state'])
        intent = read_json(coordinator / 'operator-admin-current.json')
        terminal = read_json(coordinator / 'operator-admin-current.terminal.json')
        require(intent['operation'] == terminal['operation'] == plan['operation']
                and intent['plan_sha256'] == terminal['plan_sha256'] == plan_hash
                and terminal['complete_sha256'] == sha(private_read(journal.path / 'complete.json')), 'FOREIGN_OPERATOR_LATCH')
        markers = [coordinator / 'operator-admin-current.json', coordinator / 'operator-admin-current.terminal.json']
    for path in journal.path.glob('*.intent.json'):
        identity = read_json(path)
        try:
            started = process_start(identity['pid'])
        except (FileNotFoundError, ProcessLookupError):
            continue
        require(started != identity['starttime'], 'OPERATOR_PROCESS_STILL_ACTIVE')
    names = {path.name for path in journal.path.iterdir()}
    fixed = {'binding.json', 'dispatch.lock', 'admission.json', 'holds.json', 'directory-publication.json',
             'verified.json', 'independent-acceptance.json', 'complete.json'}
    require(all(name in fixed or re.fullmatch(r'[a-zA-Z0-9_.-]+\.(intent|terminal)\.json', name) for name in names), 'FOREIGN_JOURNAL_RESOURCE')
    paths = [root / 'plan.json', root / 'operator_admin_renewal.py', *(journal.path / name for name in sorted(names)), *markers]
    hashes = {str(path): sha(private_read(path)) for path in paths}
    if not check_only:
        for path in paths:
            require(sha(private_read(path)) == hashes[str(path)], 'CLEANUP_RESOURCE_CHANGED')
            path.unlink()
        journal.path.rmdir()
        root.rmdir()
    return dict(result='CLEANUP_CHECKED' if check_only else 'OWN_COMPONENTS_REMOVED',
                operation=plan['operation'], hashes=hashes, native_authority_and_archives='UNCHANGED')


def standalone_directory(node, plan, channel, journal):
    import scheduled_evaluate as evaluator
    routes = {}
    for slot, gateway in zip(('NL', 'NL2'), evaluator.GATEWAYS):
        routes[gateway] = dict(gateway=node.gateway_ids[slot], ssh=dict(key=slot, known_hosts=slot, target=slot))
    original = evaluator.read_gateway
    def read_gateway(ssh_key, known_hosts, target):
        require(ssh_key == known_hosts == target and target in ('NL', 'NL2'), 'SNAPSHOT_TARGET')
        return channel(snapshot_envelope(plan, target))
    evaluator.read_gateway = read_gateway
    try:
        def publish():
            result = evaluator.inspect_gateways(node, routes, directory_only=True)
            durable(journal.path / 'directory-publication.json', result)
            require(result['result'] == 'DIRECTORIES_SYNCED', 'DIRECTORY_PARTIAL_OR_UNKNOWN')
            return result
        result = journal.effect('directory-publish', routes, publish)
        verification = evaluator.inspect_gateways(node, routes, directory_only=False)
        require(verification['result'] == 'NOOP', 'DIRECTORY_READBACK_FAILED')
        for gateway, value in result['gateways'].items():
            root = node.live if gateway == evaluator.GATEWAYS[0] else node.live / 'gateways' / gateway
            raw, _ = __import__('production_node').pinned(root / 'directory.json', {os.geteuid()})
            require(sha(raw) == value['directory_sha256'], 'RU_DIRECTORY_HASH')
        return dict(publication=result, readback=verification)
    finally:
        evaluator.read_gateway = original


def execute_ru(plan, plan_hash, node, journal, exchange, serializer, confirm, ping):
    from production_controller import ProductionController
    from maintenance_policy import MaintenanceAuthorization
    from credential_renewal import canonical as native_canonical, digest
    from node import dispatch
    class OneShotController(ProductionController):
        def recover(self, record, **kwargs):
            journal.unknown('NATIVE_RECOVERY_SUPPRESSED')
            raise Refused('UNKNOWN_RECONCILIATION_REQUIRED_NO_RECOVERY')
    endpoint = Endpoint(node, 'RU', plan, journal, dispatch)
    journal.before_effect = ping
    nodes = {'RU': BoundNode('RU', plan, endpoint.receive)}
    nodes.update({slot: BoundNode(slot, plan, exchange) for slot in ('NL', 'NL2')})
    config = read_json(plan['controller_config'])
    require(sha(private_read(plan['controller_config'])) == plan['controller_sha256']
            and config['node_config'] == plan['nodes']['RU']['config']
            and config['schema'] == 2, 'CONTROLLER_BINDING')
    require(not getattr(node, 'fenced_recovery', False), 'RECOVERY_MODE_FORBIDDEN')
    controller = OneShotController(Path(config['coordinator_state']), nodes, node.validator)
    original_lock = controller.operation
    with original_lock.lock():
        controller.operation = BorrowedLock(original_lock)
        require(not (controller.root / 'operator-admin-current.json').exists(), 'PREVIOUS_OPERATOR_REQUIRES_RECONCILIATION')
        terminal_admission(controller, plan, nodes)
        previous, gateway, before, changed = controller.read(plan['operation'])
        decision = controller.decision(previous, gateway, changed)
        from cryptography import x509
        before_crl = x509.load_pem_x509_crl(previous['crl'].encode()).extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
        require(before_crl == plan['before_crl'], 'MATERIAL_PRESTATE_CHANGED')
        require(decision['result'] != 'NOOP' and set(decision['due']) <= {'leaf', 'crl'}
                and decision['due'], 'NATURAL_POLICY_NOT_DUE_OR_AUTHORITY_REQUIRED')
        check_time(plan)
        journal.clear()
        durable(journal.path / 'admission.json', dict(plan_sha256=plan_hash, before_sha256=digest(native_canonical(before)),
            predecessor=plan['predecessor'], decision=decision, pid=os.getpid(), utc=int(time.time())))
        durable(controller.root / 'operator-admin-current.json', dict(operation=plan['operation'],
            plan_sha256=plan_hash, journal=str(journal.path), automatic_replay=False))
        holds = TimerHolds(journal, serializer.systemctl, serializer.state)
        holds.acquire()
        try:
            terminal_admission(controller, plan, nodes)
            now = int(time.time())
            approval = MaintenanceAuthorization(plan['operation'], digest(native_canonical(before)), now, now + 900)
            result = serializer.run_serialized(lambda: controller.run(plan['operation'], approval=approval))
            require(result['result'] == 'COMMITTED' and result.get('receipt_written') is True, 'RENEWAL_NOT_COMMITTED')
            states = {slot: remote.call('operator-state', plan['operation']) for slot, remote in nodes.items()}
            for value in states.values():
                verify_terminal(value, plan['operation'])
            after, _, _, _ = controller.read(plan['operation'])
            require(after != previous, 'NO_NEW_ISSUANCE')
            directory = standalone_directory(node, plan, exchange, journal)
            durable(journal.path / 'verified.json', dict(renewal=result, states=states, directory=directory,
                before_sha256=sha(canonical(previous)), after_sha256=sha(canonical(after))))
            from cryptography import x509
            old_crl = x509.load_pem_x509_crl(previous['crl'].encode())
            expected = dict(operation=plan['operation'], before_crl=old_crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number,
                previous_leaf_sha256=sha(previous['certificate'].encode()),
                after_sha256=sha(canonical(after)))
            acceptance = confirm(expected)
            require(acceptance.get('verified') is True, 'INDEPENDENT_ACCEPTANCE_MISSING')
            durable(journal.path / 'independent-acceptance.json', acceptance)
            holds.restore()
            durable(journal.path / 'complete.json', dict(result='COMMITTED_CLEANED_DIRECTORIES_VERIFIED',
                operation=plan['operation'], producer_only=True, independent_acceptance='REQUIRED'))
            durable(controller.root / 'operator-admin-current.terminal.json', dict(operation=plan['operation'],
                plan_sha256=plan_hash, complete_sha256=sha(private_read(journal.path / 'complete.json'))))
            return result
        except BaseException as error:
            journal.unknown(type(error).__name__)
            raise


def main():
    os.umask(0o077)
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--mode', choices=('ru', 'node', 'readback', 'cleanup-check', 'cleanup'), required=True)
    parser.add_argument('--slot', choices=SLOTS, required=True)
    args = parser.parse_args()
    require(os.geteuid() == 0, 'ROOT_OPERATOR_CHANNEL_REQUIRED')
    plan = load_plan(args.plan, args.plan_sha256, read_only=args.mode != 'ru')
    require(sha(Path(__file__).read_bytes()) == plan['wrapper_sha256'], 'WRAPPER_SOURCE_CHANGED')
    node = bind_runtime(plan, args.slot)
    if args.mode == 'readback':
        print(canonical(export_readback(node, plan, args.slot)).decode())
        return
    if args.mode in ('cleanup-check', 'cleanup'):
        print(canonical(cleanup_owned(plan, args.plan_sha256, node, args.slot, check_only=args.mode == 'cleanup-check')).decode())
        return
    journal = Journal(plan['nodes'][args.slot]['journal'], plan['operation'], args.plan_sha256)
    if args.mode == 'node':
        require(args.slot in ('NL', 'NL2'), 'NODE_TARGET')
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(len(raw) <= LIMIT, 'MESSAGE_LIMIT')
        endpoint = Endpoint(node, args.slot, plan, journal, importlib.import_module('node').dispatch)
        response = endpoint.receive(json.loads(raw))
        sys.stdout.buffer.write(canonical(response) + b'\n')
        return
    require(args.slot == 'RU', 'COORDINATOR_TARGET')
    journal.clear()
    require(not (journal.path / 'admission.json').exists(), 'OPERATOR_OPERATION_CONSUMED')
    serializer = load_serializer(plan)
    channel = StdioChannel(journal)
    try:
        result = execute_ru(plan, args.plan_sha256, node, journal, channel.exchange, serializer, channel.confirm, channel.ping)
        sys.stdout.buffer.write(canonical(dict(type='terminal', body=result)) + b'\n')
        sys.stdout.buffer.flush()
    except BaseException:
        journal.unknown('RU_PROCESS_FAILURE')
        raise


if __name__ == '__main__':
    main()
