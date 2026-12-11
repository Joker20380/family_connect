"""Join live finite retirement, PID1 witnesses and independent effect readbacks.

No local component receipt is a closure proof. Receiver roles require live PAM,
receiver, admission-gate and engine observations. Chat requires PAM, gate and a
read-only locked membership snapshot. Cohort requires static, sender, cohort and all four
downstream proofs. prepare must precede producer completion; attest seals the
already-running mesh_receiver_jobs witness only after live producer quiescence.
finalize changes only six proof hash slots in a pinned whole-state plan template.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

if __package__ in (None, ''):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control.capture_gate import Gate
from control.capture_receiver import close_admission
from scripts import mesh_cohort_retirement as cohort
from scripts import mesh_receiver_jobs as job_witness
from scripts import mesh_receiver_retirement as receiver
from scripts import mesh_receiver_entrypoint as receiver_entrypoint
from scripts import mesh_mailbox_entrypoint as mailbox_entrypoint
from scripts import mesh_sender_retirement as sender
from scripts import mesh_ssh_retirement as ssh
from scripts import mesh_static_close as static
from scripts import mesh_whole_state as whole
from scripts import mesh_http_proof as http_proof
from scripts import mesh_http_retirement as http
from scripts.mesh_http_retirement import Budget, command, digest, read, require, save

TERMINALS = {'cohort': 'cohort-settled.json', 'sender': 'quiescent.json',
             'static': 'closed.json', 'receiver': 'local-quiescent.json',
             'ssh': 'sessions-quiescent.json', 'mailbox': 'sessions-quiescent.json'}
MODULES = {'cohort': cohort, 'sender': sender, 'static': static,
           'receiver': receiver, 'ssh': ssh, 'mailbox': ssh}
REQUIRED = {'cohort': {'static', 'sender', 'cohort'}, 'chat': {'mailbox'},
            'RU': {'receiver', 'ssh'}, 'NL1': {'receiver', 'ssh'}, 'NL2': {'receiver', 'ssh'}}
RESULTS = {'cohort': 'COHORT_QUIESCENT', 'sender': 'SENDER_UNITS_QUIESCENT',
           'static': 'STATIC_ADMISSION_CLOSED', 'receiver': 'RETIRING',
           'ssh': 'SESSIONS_QUIESCENT', 'mailbox': 'SESSIONS_QUIESCENT'}
ALLOWED_STEPS = {'cohort': {'prepare', 'fence', 'settle'}, 'sender': {'fence', 'settle'},
                 'static': {'close'}, 'receiver': {'prepare', 'fence', 'retire'}, 'ssh': {'prepare', 'retire'},
                 'mailbox': {'prepare', 'fence', 'retire'}, 'proof': {'prepare', 'attest'}, 'http': {'retire', 'attest'}}


def participant(role):
    return {'cohort': 'RU', 'chat': 'NL1'}.get(role, role)


def shared(plan, other):
    require(all(plan[name] == other[name] for name in ('operation', 'manifest_sha256', 'expires_at')),
            'CLOSURE_COMPONENT_OPERATION')


def config_read(root, expected, *, plan_path=None, history=False, step='closure'):
    plan, config, budget = cohort.load(root, expected, step, plan_path=plan_path, history=history)
    if step == 'closure':
        require(config['role'] in REQUIRED and re.fullmatch('[a-zA-Z0-9._:-]{1,128}', config['fence_id']),
                'CLOSURE_ROLE_FENCE')
        require({item['kind'] for item in config['components']} == REQUIRED[config['role']] and
                len(config['components']) == len(REQUIRED[config['role']]), 'CLOSURE_COMPONENT_SET')
        require(config['effective_bindings_sha256'] == digest(cohort.canonical({key: value for key, value
                in config.items() if key != 'effective_bindings_sha256'})), 'CLOSURE_EFFECTIVE_BINDINGS_PIN')
    return plan, config, budget


def component_plan(plan, item):
    root = Path(item['root'])
    cohort.secure_directory(root if root.exists() else root.parent)
    path = Path(item.get('plan_path', root/'plan.json'))
    raw = read(path)
    require(digest(raw) == item['plan_sha256'], 'CLOSURE_COMPONENT_PLAN_PIN')
    value = cohort.parsed(path)
    intent = value.get('intent', value)
    shared(plan, intent)
    module = MODULES[item['kind']]
    source = intent['steps']['cohort']['source_sha256'] if item['kind'] == 'cohort' else intent['source_sha256']
    require(source == digest(Path(module.__file__).read_bytes()), 'CLOSURE_COMPONENT_SOURCE')
    return value


@contextmanager
def component_runtime(item):
    binding = item.get('runtime_contract')
    if binding is None:
        yield
        return
    require(item['kind'] == 'sender' and set(binding) == {'path', 'sha256'}, 'COMPONENT_RUNTIME_SCOPE')
    require(digest(read(binding['path'])) == binding['sha256'], 'COMPONENT_RUNTIME_CONTRACT_PIN')
    original = sender.INPUT_CONTRACT, sender.INPUT_CONTRACT_SHA256
    try:
        sender.INPUT_CONTRACT, sender.INPUT_CONTRACT_SHA256 = Path(binding['path']), binding['sha256']
        yield
    finally:
        sender.INPUT_CONTRACT, sender.INPUT_CONTRACT_SHA256 = original


def live_components(plan, config, budget):
    result = {}
    for item in config['components']:
        component_plan(plan, item)
        root = Path(item['root'])
        require((root/TERMINALS[item['kind']]).exists(), 'PRODUCER_TERMINAL_REQUIRED')
        with component_runtime(item):
            current = MODULES[item['kind']].observe(root, item['plan_sha256'])
        require(current['result'] == RESULTS[item['kind']] and current['activation_permitted'] is False,
                'PRODUCER_NOT_QUIESCENT')
        if item['kind'] == 'receiver':
            require(current['local_workloads'] == 'QUIESCENT', 'RECEIVER_LOCAL_ONLY')
        for field in ('outstanding_workloads', 'outstanding_pids', 'outstanding_units', 'changing_units'):
            require(not current.get(field), 'PRODUCER_OUTSTANDING')
        result[item['kind']] = dict(plan_sha256=item['plan_sha256'],
            terminal_sha256=digest(read(root/TERMINALS[item['kind']])))
        budget.remaining()
    return result


def gates_hold(plan, config, stack, budget):
    if config['role'] == 'cohort':
        require(config['gates'] == [], 'COHORT_GATE_SCOPE')
        return []
    require(0 < len(config['gates']) <= 4, 'CLOSURE_GATE_REQUIRED')
    paths = []
    for binding in config['gates']:
        gate = Gate(binding['path'])
        require({name: list(value) for name, value in gate.pins.items()} == binding['pins'],
                'CLOSURE_GATE_IDENTITY')
        marker = Path(binding['path'])/'receiver-closed.json'
        closed = cohort.parsed(marker)
        require(closed['operation'] == plan['operation'] and closed['manifest_sha256'] == plan['manifest_sha256']
                and digest(read(marker)) == binding['closed_sha256'], 'CLOSURE_GATE_PERMANENT_MARKER')
        stack.enter_context(gate.drain(min(5, budget.remaining())))
        paths.append(str(marker))
    expected = set()
    for item in config['components']:
        if item['kind'] not in ('receiver', 'ssh', 'mailbox'):
            continue
        component = component_plan(plan, item)
        entry = cohort.parsed(component['entrypoint_plan']['path'])
        policy = cohort.parsed(entry['policy']['path'])
        expected.add(str(Path(policy['capture_gate'])/'receiver-closed.json'))
    require(set(paths) == expected, 'CLOSURE_GATES_MUST_MATCH_RECEIVERS')
    return paths


def launch_census(plan, config, budget):
    tokens = set()
    for item in config['components']:
        if item['kind'] in ('receiver', 'ssh', 'mailbox'):
            component = component_plan(plan, item)
            entry = cohort.parsed(component['entrypoint_plan']['path'])
            tokens.update(entry[name]['path'] for name in ('native', 'launcher', 'binding'))
            tokens.add(entry['entrypoint'])
    if tokens:
        found = cohort.census(dict(files=[dict(path=path) for path in tokens], runtime=[], same_files=True), budget)
        allowed = [engine_live(name, item, config, budget, sealed=False) for name, item in
                   config['readbacks'].items() if name in ('awg', 'xray')]
        if config['paid_watch'] is not None:
            allowed.append(config['paid_watch']['process'])
        for item in found:
            matches = [process for process in allowed if process['pid'] == item['pid']]
            if matches:
                receiver.process_matches(item, matches[0])
            else:
                require(item['state'] == 'Z', 'UNACCOUNTED_CONFIGURED_RECEIVER')


def witness_ready(plan, config, budget):
    if config['role'] in ('chat', 'cohort'):
        require(config['witness'] is None, 'CLOSURE_WITNESS_SCOPE')
        return None
    binding = config['witness']
    root = cohort.secure_directory(Path(binding['root']))
    ready = cohort.parsed(root/'ready.json')
    shared(plan, ready)
    unit_sets = ({'family-connect-friends-awg.service', 'family-connect-friends-tcp.service'},
                 {'fc-mesh-downstream-'+name+'-'+participant(config['role']).lower()+'.service'
                  for name in ('awg', 'tcp')})
    require(ready['source_sha256'] == digest(Path(job_witness.__file__).read_bytes()) and
            ready['units'] == binding['units'] and set(ready['units']) in unit_sets and
            ready['boot'] == cohort.BOOT.read_text().strip() and
            plan['expires_at']-600 <= ready['observed_at'] <= time.time(), 'CLOSURE_WITNESS_BINDING')
    process = receiver.process_read(ready['pid'])
    receiver.process_matches(process, binding['process'])
    require(process['state'] != 'Z', 'CLOSURE_WITNESS_NOT_ALIVE')
    for item in binding['runtime']:
        cohort.check_file(item)
    require(process['executable'] in {item['path'] for item in binding['runtime']} and
            digest(Path(job_witness.__file__).read_bytes()) in {item['sha256'] for item in binding['runtime']},
            'WITNESS_RUNTIME_PINS_REQUIRED')
    argv = (cohort.PROC/str(process['pid'])/'cmdline').read_bytes().split(b'\0')[:-1]
    words = [os.fsdecode(value) for value in argv]
    scripts = {item['path'] for item in binding['runtime'] if item['sha256'] == ready['source_sha256']}
    require(not {'-c', '--command'}.intersection(words) and
            (bool(scripts.intersection(words)) or ['-m', 'scripts.mesh_receiver_jobs'] == words[1:3] or
             ['-B', '-m', 'scripts.mesh_receiver_jobs'] == words[1:4]), 'WITNESS_ACTUAL_EXECUTION')
    for flag, value in (('--root', str(root)), ('--operation', plan['operation']),
                        ('--manifest-sha256', plan['manifest_sha256']), ('--expires-at', str(plan['expires_at']))):
        require(words.count(flag) == 1 and words[words.index(flag)+1] == value, 'WITNESS_ACTUAL_ARGUMENTS')
    require([words[index+1] for index, word in enumerate(words) if word == '--unit'] == ready['units'],
            'WITNESS_ACTUAL_UNITS')
    require(not (root/'terminal.json').exists() and not (root/'refused.json').exists() and
            not (root/'seal-request.json').exists(), 'WITNESS_MUST_PRECEDE_PRODUCERS')
    budget.remaining()
    return dict(ready_sha256=digest(read(root/'ready.json')), process=process,
                observed_at=ready['observed_at'])


def prepare(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path)
    with cohort.controller(root, plan_sha256):
        if (root/'closure-prepared.json').exists():
            saved = cohort.parsed(root/'closure-prepared.json')
            require(saved['plan_sha256'] == plan_sha256, 'CLOSURE_PREPARE_OWNER')
            budget.remaining()
            return saved
        witness = witness_ready(plan, config, budget)
        for name, item in config['readbacks'].items():
            if name in ('awg', 'xray'):
                process = engine_live(name, item, config, budget, sealed=False)
                receiver.process_matches(process, item['process'])
        for item in config['components']:
            component_plan(plan, item)
            require(not (Path(item['root'])/TERMINALS[item['kind']]).exists(),
                    'WITNESS_MUST_PRECEDE_PRODUCERS')
        receipt = cohort.binding(plan, plan_sha256, 'CLOSURE_WITNESSES_READY',
                                 witness=witness, observed_at=time.time())
        budget.remaining()
        save(root/'closure-prepared.json', receipt)
        budget.remaining()
        return receipt


def witness_seal(root, plan, config, prepared, budget):
    if prepared['witness'] is None:
        return None
    witness = Path(config['witness']['root'])
    require(digest(read(witness/'ready.json')) == prepared['witness']['ready_sha256'], 'WITNESS_READY_CHANGED')
    intent = root/'closure-producers.json'
    require(intent.exists(), 'PRODUCERS_NOT_FINISHED')
    request = dict(operation=plan['operation'], manifest_sha256=plan['manifest_sha256'])
    if not (witness/'seal-request.json').exists():
        receiver.process_matches(receiver.process_read(prepared['witness']['process']['pid']),
                                 prepared['witness']['process'])
        budget.remaining()
        save(witness/'seal-request.json', request)
    require(cohort.parsed(witness/'seal-request.json') == request, 'WITNESS_SEAL_REQUEST_CHANGED')
    while not (witness/'terminal.json').exists():
        require(not (witness/'refused.json').exists(), 'WITNESS_REFUSED')
        receiver.process_matches(receiver.process_read(prepared['witness']['process']['pid']),
                                 prepared['witness']['process'])
        time.sleep(min(.05, budget.remaining()))
    terminal = cohort.parsed(witness/'terminal.json')
    shared(plan, terminal)
    require(terminal['schema'] == 'fc-mesh-systemd-jobs-v1' and
            terminal['source_sha256'] == digest(Path(job_witness.__file__).read_bytes()) and
            terminal['result'] == 'OBSERVED_JOBS_DRAINED' and
            terminal['activation_permitted'] is False and terminal['units'] == config['witness']['units'] and
            cohort.parsed(intent)['observed_at'] <= terminal['observed_at'] < plan['expires_at'] and
            terminal['observed_at'] <= time.time(), 'WITNESS_TERMINAL_BINDING')
    raw = read(witness/'events.jsonl')
    require(digest(raw) == terminal['events_sha256'], 'WITNESS_EVENTS_CHANGED')
    events = [json.loads(line) for line in raw.splitlines()]
    require(events and len(events) <= 8192 and any(event['event'] == 'Snapshot' for event in events) and
            events[-1]['event'] == 'Snapshot' and not events[-1]['active'] and
            events[0]['at'] <= prepared['witness']['observed_at'], 'WITNESS_EVENT_COVERAGE')
    pending, completed = {}, {}
    previous = plan['expires_at']-600
    for event in events:
        require(previous <= event['at'] <= terminal['observed_at'], 'WITNESS_EVENT_TIME')
        previous = event['at']
        if event['event'] == 'Snapshot':
            require({str(key): value for key, value in pending.items()} == event['active'],
                    'WITNESS_SNAPSHOT_GAP')
            continue
        key = str(event['job'])
        require(event['unit'] in terminal['units'] and key not in completed, 'WITNESS_JOB_REUSED')
        if event['event'] in ('JobNew', 'ListJobs'):
            require(key not in pending or pending[key] == event['unit'], 'WITNESS_JOB_CHANGED')
            pending[key] = event['unit']
        else:
            require(event['event'] == 'JobRemoved' and key in pending and
                    pending.pop(key) == event['unit'] and event['result'] == 'done', 'WITNESS_UNKNOWN_JOB_OUTCOME')
            completed[key] = dict(unit=event['unit'], result='done')
    require(not pending and completed == terminal['outcomes'], 'WITNESS_UNSETTLED_JOBS')
    required_units = config['witness'].get('required_successful_units', [])
    require(set(required_units) <= {value['unit'] for value in completed.values()},
            'WITNESS_REQUIRED_EFFECT_JOBS_MISSING')
    budget.remaining()
    return digest(read(witness/'terminal.json'))


def readbacks(config, budget):
    bindings = config['readbacks']
    role = config['role']
    require(set(bindings) == ({'awg', 'xray'} if role in whole.RECEIVERS else
                             {'mailbox'} if role == 'chat' else set()), 'INDEPENDENT_READBACK_SET')
    result = {}
    for name, binding in bindings.items():
        budget.remaining()
        if name == 'mailbox':
            value = mailbox_read(binding, budget)
        else:
            process = engine_live(name, binding, config, budget)
            cohort.check_file(binding['executable'])
            executable = binding['executable']['path']
            if name == 'awg':
                require(re.fullmatch('[a-zA-Z0-9_-]{1,15}', binding['interface']), 'AWG_INTERFACE')
                raw = engine_command(binding, [executable, 'show', binding['interface'], 'allowed-ips'], budget)
                value = {}
                for line in raw.splitlines():
                    fields = line.split()
                    require(len(fields) == 2 and fields[0] not in value, 'INVALID_AWG_READBACK')
                    value[fields[0]] = fields[1]
            else:
                raw = engine_command(binding, [executable, 'api', 'inbounduser', '--server=127.0.0.1:18085',
                              '-tag=friends'], budget)
                require(len(raw) <= 2*1024*1024, 'XRAY_READBACK_LIMIT')
                data = json.loads(raw, object_pairs_hook=cohort.unique)
                require(type(data) is dict and not set(data)-{'users'} and
                        type(data.get('users', [])) is list, 'INVALID_XRAY_READBACK')
                value, identities = {}, set()
                for user in data.get('users', []):
                    require(type(user.get('email')) is str and user['email'] and user['email'] not in value and
                            type(user.get('account')) is dict and type(user['account'].get('id')) is str and
                            user['account']['id'] and user['account']['id'] not in identities,
                            'INVALID_XRAY_USER')
                    value[user['email']] = user
                    identities.add(user['account']['id'])
            cohort.check_file(binding['executable'])
            receiver.process_matches(engine_live(name, binding, config, budget), process)
        checksum = digest(cohort.canonical(value))
        require(checksum == binding['expected_sha256'], 'INDEPENDENT_EFFECT_READBACK_MISMATCH')
        result[name] = dict(sha256=checksum, process={key: item for key, item in process.items()
                            if key != 'state'}) if binding.get('witnessed_restart') else checksum
    budget.remaining()
    return result


def engine_profile(unit, budget):
    actual = receiver.unit_read(unit, budget)
    value = {key: item for key, item in actual.items() if key not in
             ('ActiveState', 'SubState', 'MainPID', 'InvocationID', 'Job', 'ExecStart', 'ExecStartPre')}
    object_name = ''.join(character if character.isascii() and character.isalnum() else
                          '_'+format(ord(character), '02x') for character in unit)
    for field in ('ExecStart', 'ExecStartPre'):
        raw = json.loads(command('/usr/bin/busctl', '--json=short', 'get-property',
            'org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/'+object_name,
            'org.freedesktop.systemd1.Service', field, budget=budget))
        require(raw['type'] == 'a(sasbttttuii)' and all(len(item) == 10 for item in raw['data']),
                'ENGINE_EXEC_PROFILE')
        value[field] = [item[:3] for item in raw['data']]
    return value


def engine_live(name, binding, config, budget, *, sealed=True):
    engine = 'awg' if name == 'awg' else 'tcp'
    require(binding['unit'] in ('family-connect-friends-'+engine+'.service',
            'fc-mesh-downstream-'+engine+'-'+participant(config['role']).lower()+'.service'), 'ENGINE_UNIT_SCOPE')
    actual = receiver.unit_read(binding['unit'], budget)
    require(actual['ActiveState'] == 'active' and
            actual['SubState'] == 'running' and actual['Job'] == '' and actual['MainPID'] != '0' and
            actual['NeedDaemonReload'] == 'no', 'ENGINE_LIVE_UNIT_CHANGED')
    process = receiver.process_read(int(actual['MainPID']))
    restart = binding.get('witnessed_restart')
    if restart is None:
        require(actual == binding['properties'], 'ENGINE_LIVE_UNIT_CHANGED')
        receiver.process_matches(process, binding['process'])
        return process
    require(engine_profile(binding['unit'], budget) == restart['profile'], 'ENGINE_STATIC_PROFILE_CHANGED')
    require(restart['files'] and config['witness'] is not None, 'WITNESSED_ENGINE_RUNTIME_REQUIRED')
    pinned_paths = {item['path'] for item in restart['files']} | {binding['executable']['path']}
    require(process['executable'] in pinned_paths and actual['FragmentPath'] in pinned_paths,
            'WITNESSED_ENGINE_EXECUTABLE_AND_UNIT_PINS')
    for item in restart['files']:
        cohort.check_file(item)
    before = binding['process']
    require(all(process[key] == before[key] for key in ('boot', 'uid', 'gid', 'argv_sha256', 'executable',
            'cgroup', 'ppid')), 'ENGINE_RESTART_IDENTITY_CHANGED')
    if (process['pid'], process['start']) != (before['pid'], before['start']):
        try:
            previous = receiver.process_read(before['pid'])
        except (FileNotFoundError, ProcessLookupError):
            previous = None
        require(previous is None or previous['state'] == 'Z' and previous['start'] == before['start'],
                'PREVIOUS_ENGINE_NOT_RETIRED')
        if sealed:
            witness = Path(config['witness']['root'])
            terminal = cohort.parsed(witness/'terminal.json')
            require(terminal['result'] == 'OBSERVED_JOBS_DRAINED' and
                    any(value == dict(unit=binding['unit'], result='done') for value in terminal['outcomes'].values()),
                    'ENGINE_RESTART_WITHOUT_SUCCESSFUL_WITNESS')
            age = float(Path('/proc/uptime').read_text().split()[0])-int(process['start'])/os.sysconf('SC_CLK_TCK')
            require(cohort.parsed(witness/'ready.json')['observed_at']-1 <= time.time()-age <=
                    terminal['observed_at']+1, 'ENGINE_RESTART_OUTSIDE_WITNESS')
    return process


def engine_command(binding, arguments, budget):
    namespace = binding.get('namespace')
    if namespace is None:
        return command(*arguments, budget=budget)
    receiver.process_matches(receiver.process_read(binding['process']['pid']), binding['process'])
    require(set(namespace) == {'net', 'mnt', 'nsenter'}, 'ENGINE_NAMESPACE_FIELDS')
    cohort.check_file(namespace['nsenter'])
    require(namespace['nsenter']['path'] == '/usr/bin/nsenter', 'ENGINE_NSENTER_PATH')
    descriptor_root = Path('/proc')/str(binding['process']['pid'])/'ns'
    prefix = ['/usr/bin/nsenter']
    for kind in ('net', 'mnt'):
        info = (descriptor_root/kind).stat()
        require([info.st_dev, info.st_ino] == namespace[kind], 'ENGINE_NAMESPACE_CHANGED')
        prefix.append(('--net=' if kind == 'net' else '--mount=')+str(descriptor_root/kind))
    physical = Path(arguments[0]).stat()
    visible = Path('/proc', str(binding['process']['pid']), 'root', arguments[0].lstrip('/')).stat()
    require((physical.st_dev, physical.st_ino) == (visible.st_dev, visible.st_ino),
            'ENGINE_NAMESPACE_EXECUTABLE_MISMATCH')
    return command(*prefix, '--', *arguments, budget=budget)


def mailbox_read(binding, budget):
    from messenger.membership import validate
    root = cohort.secure_directory(Path(binding['root']))
    lock = root/'.members.lock'
    read(lock)
    descriptor = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(descriptor)
        require(stat.S_ISREG(info.st_mode) and info.st_size == 0 and
                [info.st_dev, info.st_ino] == binding['lock'], 'MAILBOX_LOCK_IDENTITY')
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        value = {name: cohort.parsed(root/name) for name in ('members.json', 'settings.json', 'bootstrap.json')}
        members, settings, bootstrap = (value[name] for name in ('members.json', 'settings.json', 'bootstrap.json'))
        require(type(members.get('expires_at')) is int and members['expires_at'] > 0, 'MAILBOX_EXPIRY')
        validate(members, min(time.time(), members['expires_at']-1))
        require(str(ipaddress.IPv4Address(bootstrap['server'])) == bootstrap['server'] and
                type(bootstrap['port']) is int and 1 <= bootstrap['port'] <= 65535 and
                bootstrap['public_key'] == settings['public_key'], 'MAILBOX_BOOTSTRAP_BINDING')
        require(value == {name: cohort.parsed(root/name) for name in value}, 'MAILBOX_READBACK_CHANGED')
        budget.remaining()
        return value
    finally:
        os.close(descriptor)


def paid_watch(config, budget):
    if config['role'] not in whole.RECEIVERS:
        require(config['paid_watch'] is None, 'PAID_WATCH_SCOPE')
        return None
    binding = config['paid_watch']
    require(binding['unit'] in ('family-connect-paid-watch.service',
            'fc-mesh-transfer-paid-'+participant(config['role']).lower()+'.service'), 'PAID_WATCH_UNIT')
    for item in binding['runtime']:
        cohort.check_file(item)
    actual = receiver.unit_read(binding['unit'], budget)
    require(actual == binding['properties'] and actual['ActiveState'] == 'active' and
            actual['SubState'] == 'running' and actual['Job'] == '' and actual['MainPID'] != '0',
            'PAID_WATCH_NOT_PRESERVED')
    health = dict(line.split('=', 1) for line in command('/usr/bin/systemctl', 'show', binding['unit'],
        '-p', 'Result,ExecMainStatus,NRestarts', budget=budget).splitlines())
    require(health == binding['health'] and health['Result'] == 'success' and health['ExecMainStatus'] == '0',
            'PAID_WATCH_HEALTH_UNKNOWN')
    receiver.process_matches(receiver.process_read(int(actual['MainPID'])), binding['process'])
    return digest(cohort.canonical(dict(unit=actual, health=health)))


def downstream(plan, config, budget, *, read_only=False):
    bindings = config.get('downstream', {})
    require(set(bindings) == ({'RU', 'NL1', 'NL2', 'chat'} if config['role'] == 'cohort' else set()),
            'CLOSURE_DOWNSTREAM_REQUIRED')
    resolved = json.loads(json.dumps(bindings))
    for role, binding in resolved.items():
        if 'rpc' in binding:
            from scripts.mesh_closure_rpc import deliver, fetch
            if read_only:
                raw, unused = fetch(plan, role, binding, budget)
                require(read(binding['path']) == raw, 'DOWNSTREAM_DELIVERED_PROOF_CHANGED')
                binding['sha256'] = digest(raw)
            else:
                binding['sha256'], unused = deliver(plan, role, binding, budget)
            continue
        if binding['sha256'] is None:
            producer = binding['producer']
            require(Path(binding['path']) == Path(producer['root'])/'proof.json', 'DOWNSTREAM_PRODUCER_PATH')
            raw = read(binding['path'])
            value = json.loads(raw)
            require(value['plan_sha256'] == producer['plan_sha256'], 'DOWNSTREAM_PRODUCER_PLAN')
            with entered(producer.get('namespace'), budget):
                child_plan, child_config, unused = config_read(Path(producer['root']), producer['plan_sha256'])
                shared(plan, child_plan)
                require(child_config['role'] == role, 'DOWNSTREAM_PRODUCER_ROLE')
                observed = observe(Path(producer['root']), producer['plan_sha256'])
                require(dict(observed, observed_at=value['observed_at']) == value, 'DOWNSTREAM_LIVE_CHANGED')
            binding['sha256'] = digest(raw)
    return whole.proofs_read(dict(plan, proofs=resolved), budget) if resolved else {}


@contextmanager
def entered(namespace, budget):
    if namespace is None:
        yield
        return
    process = namespace['process']
    receiver.process_matches(receiver.process_read(process['pid']), process)
    with ExitStack() as stack:
        targets, original = {}, {}
        for kind in ('mnt', 'net'):
            source = Path('/proc', str(process['pid']), 'ns', kind)
            descriptor = os.open(source, os.O_RDONLY | os.O_CLOEXEC)
            stack.callback(os.close, descriptor)
            info = os.fstat(descriptor)
            require([info.st_dev, info.st_ino] == namespace[kind], 'PARTICIPANT_NAMESPACE_CHANGED')
            targets[kind] = descriptor
            original[kind] = os.open('/proc/self/ns/'+kind, os.O_RDONLY | os.O_CLOEXEC)
            stack.callback(os.close, original[kind])
        receiver.process_matches(receiver.process_read(process['pid']), process)
        try:
            for kind in ('mnt', 'net'):
                budget.remaining()
                os.setns(targets[kind], 0)
            yield
        finally:
            for kind in ('net', 'mnt'):
                os.setns(original[kind], 0)


def attest(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path)
    with cohort.controller(root, plan_sha256), ExitStack() as stack:
        prepared = cohort.parsed(root/'closure-prepared.json')
        require(prepared['plan_sha256'] == plan_sha256, 'CLOSURE_PREPARE_OWNER')
        gates_hold(plan, config, stack, budget)
        components = live_components(plan, config, budget)
        launch_census(plan, config, budget)
        producers = root/'closure-producers.json'
        if not producers.exists():
            save(producers, dict(operation=plan['operation'], plan_sha256=plan_sha256,
                                 components=components, observed_at=time.time()))
        require(cohort.parsed(producers)['components'] == components and
                cohort.parsed(producers)['plan_sha256'] == plan_sha256, 'CLOSURE_PRODUCERS_CHANGED')
        witness = witness_seal(root, plan, config, prepared, budget)
        effects = readbacks(config, budget)
        watch = paid_watch(config, budget)
        peers = downstream(plan, config, budget)
        require(live_components(plan, config, budget) == components and readbacks(config, budget) == effects and
                paid_watch(config, budget) == watch, 'CLOSURE_FINAL_READBACK_CHANGED')
        launch_census(plan, config, budget)
        proof = dict(schema='fc-mesh-retirement-closure-v1', operation=plan['operation'],
            manifest_sha256=plan['manifest_sha256'], source_sha256=config['source_sha256'],
            plan_sha256=plan_sha256, participant=participant(config['role']), expires_at=plan['expires_at'],
            observed_at=time.time(), result='CLOSED', outstanding_workloads=[], admission_fenced=True,
            boot_fenced=True, manual_fenced=True, legacy_admission_closed=True, late_effects_closed=True,
            fence_id=config['fence_id'], effective_bindings_sha256=config['effective_bindings_sha256'],
            activation_permitted=False, components=components, witness_sha256=witness,
            readbacks=effects, paid_watch_sha256=watch, downstream=peers,
            scope='FINITE_PINNED_LAUNCHERS_NOT_GLOBAL_ROOT_AUDIT',
            effect_id=digest((plan_sha256+':'+config['role']+':CLOSED').encode()))
        if config['role'] in whole.RECEIVERS:
            proof.update(receiver_sha256=whole.RECEIVERS[config['role']][0],
                         paid_archive_sha256=whole.RECEIVERS[config['role']][1],
                         actions=['register', 'prepare', 'reconcile'], paid_watch_preserved=True)
        if config['role'] == 'chat':
            proof['actions'] = ['chat-sync']
        destination = root/'proof.json'
        if destination.exists():
            previous = cohort.parsed(destination)
            require(dict(previous, observed_at=proof['observed_at']) == proof, 'CLOSURE_PROOF_CHANGED')
            proof = previous
        else:
            budget.remaining()
            save(destination, proof)
        budget.remaining()
        return proof


def proof_reader(plan, config, role, binding):
    route = config.get('live', {}).get(role, {})
    if 'rpc' in route:
        require(set(route) == {'rpc'}, 'LIVE_RPC_READER_SCHEMA')
        if 'rpc' in binding:
            require(route['rpc'] == binding['rpc'], 'LIVE_RPC_CAPTURE_BINDING')
        else:
            require(plan.get('controller') == config.get('participant') == 'NL1' and
                    set(plan['participants']) == {'RU', 'NL1', 'NL2'} and
                    len({value['machine_id'] for value in plan['participants'].values()}) == 3,
                    'LIVE_RPC_INDEPENDENT_READER_SCOPE')
            return dict(binding, rpc=route['rpc'])
    return binding


def finalize(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path, step='finalize')
    with cohort.controller(root, plan_sha256):
        template = config['template']
        raw = read(template['path'])
        require(digest(raw) == template['sha256'], 'CAPTURE_TEMPLATE_PIN')
        candidate = whole.plan_read(Path(template['path']), template['sha256'])
        shared(plan, candidate)
        require(set(candidate['proofs']) == set(config['proofs']) == {'http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'},
                'FINAL_CAPTURE_PROOF_SET')
        remote = {}
        for role, binding in candidate['proofs'].items():
            require(config['proofs'][role] == {'path': binding['path']} and binding['sha256'] is None,
                    'CAPTURE_ONLY_NULL_PROOF_HASH_SLOTS')
            reader = proof_reader(plan, config, role, binding)
            if 'rpc' in reader:
                remote[role] = reader
            else:
                binding['sha256'] = digest(read(binding['path']))
        if remote:
            from scripts.mesh_closure_rpc import batch
            delivered = batch(dict(candidate, participants=plan['participants']), remote, budget, delivery=True)
            for role, (checksum, unused) in delivered.items():
                candidate['proofs'][role]['sha256'] = checksum
        actual = whole.proofs_read(candidate, budget)
        output = Path(config['output'])
        cohort.secure_directory(output.parent)
        intent = cohort.binding(plan, plan_sha256, 'CAPTURE_PLAN_FINALIZE_INTENT',
                                template_sha256=template['sha256'], proofs=actual)
        if not (root/'finalize-intent.json').exists():
            save(root/'finalize-intent.json', intent)
        require(cohort.parsed(root/'finalize-intent.json') == intent, 'CAPTURE_FINALIZE_INTENT_CHANGED')
        if not output.exists():
            budget.remaining()
            save(output, candidate)
        require(cohort.parsed(output) == candidate, 'CAPTURE_PLAN_ALREADY_DIFFERS')
        checksum = digest(read(output))
        whole.plan_read(output, checksum)
        require(whole.proofs_read(candidate, budget) == actual, 'FINAL_CAPTURE_PROOFS_CHANGED')
        receipt = cohort.binding(plan, plan_sha256, 'CAPTURE_PLAN_FINALIZED',
            capture_plan_sha256=checksum, capture_plan=str(output), proofs=actual)
        if not (root/'finalized.json').exists():
            save(root/'finalized.json', receipt)
        require(cohort.parsed(root/'finalized.json') == receipt, 'CAPTURE_FINALIZATION_CHANGED')
        budget.remaining()
        return receipt


def observe(root, plan_sha256, *, plan_path=None, history=False):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path, history=history)
    proof = cohort.parsed(root/'proof.json') if (root/'proof.json').exists() else None
    require(proof is None or proof['plan_sha256'] == plan_sha256, 'CLOSURE_HISTORY_OWNER')
    if history:
        return cohort.binding(plan, plan_sha256, 'HISTORICAL_ONLY', proof=proof, live_fences='NOT_ATTESTED')
    with ExitStack() as stack:
        gates_hold(plan, config, stack, budget)
        current = live_components(plan, config, budget)
        launch_census(plan, config, budget)
        effects = readbacks(config, budget)
        watch = paid_watch(config, budget)
        peers = downstream(plan, config, budget, read_only=True)
        require(proof is not None and proof['result'] == 'CLOSED' and proof['activation_permitted'] is False and
                proof['source_sha256'] == config['source_sha256'] and
                proof['effective_bindings_sha256'] == config['effective_bindings_sha256'] and
                proof['components'] == current and proof['readbacks'] == effects and
                proof['paid_watch_sha256'] == watch and proof['downstream'] == peers, 'CLOSURE_NOT_ATTESTED')
        prepared = cohort.parsed(root/'closure-prepared.json')
        if prepared['witness'] is not None:
            witness = Path(config['witness']['root'])
            require((witness/'terminal.json').exists() and (witness/'seal-request.json').exists(),
                    'CLOSURE_SEALED_WITNESS_REQUIRED')
            require(witness_seal(root, plan, config, prepared, budget) == proof['witness_sha256'],
                    'CLOSURE_WITNESS_CHANGED')
        budget.remaining()
        return dict(proof, observed_at=time.time())


def status(root, plan_sha256, *, plan_path=None, history=False):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path, history=history, step='finalize')
    saved = cohort.parsed(root/'finalized.json')
    require(saved['plan_sha256'] == plan_sha256, 'CAPTURE_FINALIZATION_OWNER')
    if history:
        return cohort.binding(plan, plan_sha256, 'HISTORICAL_ONLY', receipt=saved, live_fences='NOT_ATTESTED')
    candidate = whole.plan_read(Path(saved['capture_plan']), saved['capture_plan_sha256'])
    shared(plan, candidate)
    require(whole.proofs_read(candidate, budget) == saved['proofs'], 'FINAL_CAPTURE_PROOFS_CHANGED')
    budget.remaining()
    return saved


def http_observe(plan, binding):
    static_close = binding.get('static_close')
    return http_proof.attest(Path(binding['root']), binding['plan_sha256'], plan['operation'],
        plan['manifest_sha256'], plan['expires_at'], binding['retirement_sha256'],
        static_close=None if static_close is None else (Path(static_close['root']), static_close['plan_sha256']))


def admission_fence(plan, item):
    component = component_plan(plan, item)
    raw = read(component['entrypoint_plan']['path'])
    require(digest(raw) == component['entrypoint_plan']['sha256'], 'ADMISSION_ENTRYPOINT_PLAN_PIN')
    entry = json.loads(raw)
    if item['kind'] == 'mailbox':
        from scripts.mesh_mailbox_entrypoint import render
    else:
        from scripts.mesh_receiver_entrypoint import render
    require(read(entry['entrypoint']) == render(entry), 'MANDATORY_ENTRYPOINT_NOT_INSTALLED')
    policy_path = Path(entry['policy']['path'])
    require(digest(read(policy_path)) == entry['policy']['sha256'], 'ADMISSION_POLICY_PIN')
    policy = cohort.parsed(policy_path)
    return close_admission(Gate(policy['capture_gate']), policy_path, entry['policy']['sha256'],
                           plan['operation'], plan['manifest_sha256'])


def entry_plan_preflight(plan, kind, budget):
    binding = plan['entrypoint_plan']
    require(set(binding) == {'path', 'sha256'}, 'CLOSURE_ENTRY_PLAN_FIELDS')
    raw = read(binding['path'])
    require(digest(raw) == binding['sha256'], 'CLOSURE_ENTRY_PLAN_PIN')
    entry = json.loads(raw)
    require(entry['operation'] == plan['operation'] and entry['participant'] == plan['participant'],
            'CLOSURE_ENTRY_OPERATION_PARTICIPANT')
    if kind == 'mailbox':
        mailbox_entrypoint.validate(entry)
        rendered = mailbox_entrypoint.render(entry)
    else:
        require(set(entry) == {'schema', 'operation', 'participant', 'entrypoint', 'native', 'paid',
                'launcher', 'binding', 'policy', 'python'} and entry['schema'] == 1,
                'CLOSURE_RECEIVER_ENTRY_FIELDS')
        require((entry['native']['sha256'], entry['paid']['sha256']) == whole.RECEIVERS[plan['participant']],
                'CLOSURE_INSTALLED_RECEIVER_PINS')
        paths = []
        for role in ('native', 'paid', 'launcher', 'binding', 'policy', 'python'):
            item = entry[role]
            require(set(item) == {'path', 'sha256'}, 'CLOSURE_ENTRY_ROLE_FIELDS')
            paths.append(item['path'])
            with ExitStack() as stack:
                receiver.pinned(stack, item['path'], item['sha256'], 32 * 1024 * 1024)
            budget.remaining()
        require(len(paths) == len(set(paths)) and entry['entrypoint'] not in paths, 'CLOSURE_ENTRY_OVERLAP')
        native_binding = json.loads(read(entry['binding']['path']))
        policy = json.loads(read(entry['policy']['path']))
        require(set(native_binding) == {'schema', 'kind', 'capture_gate', 'entry_path', 'entry_sha256',
                'libraries'} and native_binding['schema'] == 1 and native_binding['kind'] == 'awg-register' and
                native_binding['entry_path'] == entry['native']['path'] and
                native_binding['entry_sha256'] == entry['native']['sha256'] and
                native_binding['libraries'] == [entry['paid']], 'CLOSURE_ENTRY_NATIVE_BINDING')
        require(set(policy) == {'schema', 'generation', 'capture_gate'} and policy['schema'] == 1 and
                re.fullmatch('[a-zA-Z0-9_-]{1,80}', policy['generation']) and
                policy['capture_gate'] == native_binding['capture_gate'], 'CLOSURE_ENTRY_POLICY_BINDING')
        rendered = receiver_entrypoint.render(entry)
    require(read(entry['entrypoint']) == rendered, 'CLOSURE_ENTRY_WRAPPER_CHANGED')
    budget.remaining()
    return binding


def sequence_child_preflight(plan, config, item, budget):
    root = Path(item['root'])
    cohort.secure_directory(root if root.exists() else root.parent)
    path = Path(item.get('plan_path', root/'plan.json'))
    raw = read(path)
    require(digest(raw) == item['plan_sha256'], 'CLOSURE_SEQUENCE_PLAN_PIN')
    child = json.loads(raw)
    kind = item['kind']
    if kind == 'http':
        binding = config['live']['http']
        require(binding['root'] == str(root) and binding['plan_sha256'] == item['plan_sha256'] and
                binding['retirement_sha256'] == digest(read(http.__file__)), 'CLOSURE_HTTP_SOURCE_BINDING')
        require(set(child) == {'schema', 'unit', 'archive', 'archive_sha256', 'before', 'files',
                'argv_sha256', 'gate', 'boot', 'process_start', 'activation_permitted'} and
                child['schema'] == 1 and child['activation_permitted'] is False and
                child['archive_sha256'] == http.ARCHIVE_SHA256, 'CLOSURE_HTTP_PLAN_SCOPE')
    else:
        shared(plan, child.get('intent', child))
        if kind == 'proof':
            child, child_config, unused = config_read(root, item['plan_sha256'], plan_path=path)
            role = child_config['role']
            live = config['live'][role]
            require(live['root'] == str(root) and live['plan_sha256'] == item['plan_sha256'] and
                    live.get('namespace') == item.get('namespace'), 'CLOSURE_PROOF_SEQUENCE_BINDING')
            for component in child_config['components']:
                require(any(all(candidate.get(key) == component.get(key) for key in
                    ('kind', 'root', 'plan_sha256', 'plan_path', 'runtime_contract')) and
                    candidate.get('namespace') == item.get('namespace') for candidate in config['sequence']),
                    'CLOSURE_PROOF_COMPONENT_NOT_IN_SEQUENCE')
                value = component_plan(plan, component)
                intent = value.get('intent', value)
                owner = intent['steps']['cohort']['participant'] if component['kind'] == 'cohort' else intent['participant']
                require(owner == participant(role), 'CLOSURE_PROOF_COMPONENT_PARTICIPANT')
        elif kind == 'cohort':
            child, child_config, unused = cohort.load(root, item['plan_sha256'], plan_path=path)
            cohort.validate(child_config)
        elif kind == 'sender':
            require(path == root/'plan.json', 'CLOSURE_SENDER_PLAN_PATH')
            child, unused = sender.load(root, item['plan_sha256'])
        elif kind == 'static':
            child = static.load_plan(path, item['plan_sha256'])
            live = config['live']['http']
            require(child['http_retirement'] == dict(root=live['root'], plan_sha256=live['plan_sha256'],
                    source_sha256=live['retirement_sha256']), 'CLOSURE_STATIC_HTTP_BINDING')
        else:
            require(kind in ('receiver', 'ssh', 'mailbox'), 'CLOSURE_COMPONENT_KIND')
            child = (receiver if kind == 'receiver' else ssh).load_plan(path, item['plan_sha256'])
            require(kind == 'receiver' or (child['schema'] == ssh.MAILBOX_SCHEMA) == (kind == 'mailbox'),
                    'CLOSURE_SSH_SCHEMA_KIND')
            entry_plan_preflight(child, kind, budget)
    budget.remaining()
    return child


def source_graph_preflight(plan, config, budget):
    checked = set()
    remote = {}
    for item in config['sequence']:
        budget.remaining()
        identity = digest(cohort.canonical({key: value for key, value in item.items() if key != 'action'}))
        if identity in checked:
            continue
        if 'rpc' in item:
            from scripts.mesh_closure_rpc import ROLES
            require(item.get('role') in ROLES, 'CLOSURE_REMOTE_PARTICIPANT')
            remote.setdefault(ROLES[item['role']], []).append(item)
            checked.add(identity)
            continue
        with entered(item.get('namespace'), budget), component_runtime(item):
            sequence_child_preflight(plan, config, item, budget)
        checked.add(identity)
    if remote:
        from scripts.mesh_closure_step_rpc import preflight as remote_preflight

        def verify_host(items):
            for item in items:
                budget.remaining()
                remote_preflight(plan, item, budget)

        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(verify_host, items) for items in remote.values()]
            for future in futures:
                future.result()
    budget.remaining()


def live_status(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path, step='finalize')
    controller = config.get('participant', 'OWNER')
    require(controller in ('OWNER', 'RU', 'NL1') and
            set(config['live']) == {'http', 'cohort', 'RU', 'NL1', 'NL2', 'chat'} and
            plan['participants'][controller]['machine_id'] == cohort.MACHINE.read_text().strip() and
            plan['participants'][controller]['boot_id'] == cohort.BOOT.read_text().strip(),
            'LIVE_PARTICIPANT_BINDINGS')
    template = config['template']
    candidate = whole.plan_read(Path(template['path']), template['sha256'])
    shared(plan, candidate)
    originals = {}
    for role, binding in candidate['proofs'].items():
        require(config['proofs'][role] == {'path': binding['path']} and binding['sha256'] is None,
                'LIVE_CAPTURE_TEMPLATE_BINDING')
        originals[role] = cohort.parsed(binding['path'])
        binding['sha256'] = digest(read(binding['path']))
    whole.proofs_read(candidate, budget)
    proofs, remote = {}, {}
    for role, binding in config['live'].items():
        if 'rpc' in binding:
            reader = proof_reader(plan, config, role, candidate['proofs'][role])
            require(reader.get('rpc') == binding['rpc'], 'LIVE_RPC_CAPTURE_BINDING')
            remote[role] = reader
            continue
        with entered(binding.get('namespace'), budget):
            if role == 'http':
                current = http_observe(plan, binding)
            else:
                child, child_config, unused = config_read(Path(binding['root']), binding['plan_sha256'])
                shared(plan, child)
                require(child_config['role'] == role and child['participants'][participant(role)] ==
                        plan['participants'][participant(role)], 'LIVE_ROLE_PARTICIPANT')
                current = observe(Path(binding['root']), binding['plan_sha256'])
            require(dict(current, observed_at=originals[role]['observed_at']) == originals[role],
                    'LIVE_FENCE_DIFFERS_FROM_CAPTURE_PROOF')
            proofs[role] = current
        budget.remaining()
    if remote:
        from scripts.mesh_closure_rpc import batch
        for role, (raw, current) in batch(dict(candidate, participants=plan['participants']), remote, budget).items():
            require(json.loads(raw) == originals[role], 'LIVE_FENCE_DIFFERS_FROM_CAPTURE_PROOF')
            proofs[role] = current
    return cohort.binding(plan, plan_sha256, 'LIVE_FENCES_OBSERVED', proofs=proofs,
                          participants=plan['participants'], observed_at=time.time())


def sequence_preflight(plan, config, budget):
    sequence = config['sequence']
    require(0 < len(sequence) <= 64, 'CLOSURE_SEQUENCE_LIMIT')
    prepared_roles = set()
    mutation_started = False
    for item in sequence:
        require(item['kind'] in ALLOWED_STEPS and item['action'] in ALLOWED_STEPS[item['kind']], 'CLOSURE_SEQUENCE_ACTION')
        if item['kind'] == 'proof' and item['action'] == 'prepare':
            require(not mutation_started, 'ALL_WITNESSES_BEFORE_PRODUCERS')
            if 'rpc' in item:
                from scripts.mesh_closure_step_rpc import route
                route(plan, item)
                prepared_roles.add(item['role'])
            else:
                with entered(item.get('namespace'), budget):
                    child, child_config, unused = config_read(Path(item['root']), item['plan_sha256'])
                    shared(plan, child)
                    prepared_roles.add(child_config['role'])
        elif item['action'] not in ('prepare',):
            require(prepared_roles == set(REQUIRED), 'ALL_FIVE_WITNESS_PREPARATIONS_REQUIRED')
            mutation_started = True
    source_graph_preflight(plan, config, budget)


def preflight(root, plan_sha256, *, plan_path=None):
    plan, config, budget = config_read(Path(root), plan_sha256, plan_path=plan_path, step='finalize')
    sequence_preflight(plan, config, budget)
    budget.remaining()
    return cohort.binding(plan, plan_sha256, 'CLOSURE_SOURCE_GRAPH_VERIFIED_NOT_CLOSED')


def execute_step(plan, config, item, budget):
    with entered(item.get('namespace'), budget), component_runtime(item):
        child_root = Path(item['root'])
        cohort.secure_directory(child_root if child_root.exists() else child_root.parent)
        child_path = Path(item.get('plan_path', child_root/'plan.json'))
        raw = read(child_path)
        require(digest(raw) == item['plan_sha256'], 'CLOSURE_SEQUENCE_PLAN_PIN')
        child = json.loads(raw)
        if item['kind'] == 'http' and item['action'] == 'attest':
            result = http_observe(plan, config['live']['http'])
            target = child_root/'proof.json'
            if target.exists():
                sealed = cohort.parsed(target)
                require(dict(result, observed_at=sealed['observed_at']) == sealed,
                        'HTTP_SEALED_PROOF_CHANGED')
                result = sealed
            else:
                budget.remaining()
                save(target, result)
        elif item['kind'] == 'http':
            require(item['action'] == 'retire' and child['activation_permitted'] is False, 'HTTP_SEQUENCE_SCOPE')
            terminal = child_root/'local-retired.json'
            static_binding = config['live']['http'].get('static_close')
            static_close = None
            if terminal.exists() and static_binding is not None and (Path(static_binding['root'])/'closed.json').exists():
                static_close = (Path(static_binding['root']), static_binding['plan_sha256'])
            result = http.retire_bounded(child_root, item['plan_sha256'], child, terminal, budget,
                                         read_only=terminal.exists(), static_close=static_close)
        else:
            shared(plan, child.get('intent', child))
            if item['action'] == 'fence' and item['kind'] in ('receiver', 'mailbox'):
                action = lambda *unused: admission_fence(plan, item)
            elif item['kind'] == 'proof':
                action = prepare if item['action'] == 'prepare' else attest
            else:
                action = getattr(MODULES[item['kind']], item['action'])
            if item['action'] == 'prepare' and item['kind'] in ('receiver', 'ssh', 'mailbox'):
                result = action(child_root, child_path, item['plan_sha256'])
            else:
                result = action(child_root, item['plan_sha256'])
        require(isinstance(result, dict), 'CLOSURE_SEQUENCE_RESULT')
        budget.remaining()
        return result


def run(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = config_read(root, plan_sha256, plan_path=plan_path, step='finalize')
    sequence_preflight(plan, config, budget)
    sequence = config['sequence']
    with cohort.controller(root, plan_sha256):
        for index, item in enumerate(sequence):
            prefix = root/('step-'+str(index).zfill(2))
            intent_path = Path(str(prefix)+'-intent.json')
            result_path = Path(str(prefix)+'-result.json')
            intent = dict(operation=plan['operation'], plan_sha256=plan_sha256, step=item)
            if not intent_path.exists():
                budget.remaining()
                save(intent_path, intent)
            require(cohort.parsed(intent_path) == intent, 'CLOSURE_SEQUENCE_INTENT_CHANGED')
            if 'rpc' in item:
                from scripts.mesh_closure_step_rpc import execute as remote_execute
                result = remote_execute(plan, item, prefix, budget)
            else:
                require(Path(item['root']) != root, 'SEPARATE_COMPONENT_OPERATION_ROOT')
                result = execute_step(plan, config, item, budget)
            if not result_path.exists():
                save(result_path, dict(operation=plan['operation'], plan_sha256=plan_sha256,
                                       step=item, result=result))
            saved = cohort.parsed(result_path)
            require(saved['step'] == item and saved['plan_sha256'] == plan_sha256,
                    'CLOSURE_SEQUENCE_RESULT_OWNER')
            budget.remaining()
        binding = config['live']['http']
        if 'rpc' in binding:
            from scripts.mesh_closure_rpc import deliver
            template = whole.plan_read(Path(config['template']['path']), config['template']['sha256'])
            reader = proof_reader(plan, config, 'http', template['proofs']['http'])
            require(binding['rpc'] == reader.get('rpc'), 'RPC_HTTP_PROOF_BINDING')
            shared(plan, template)
            unused, proof = deliver(dict(template, participants=plan['participants']), 'http', reader, budget)
        else:
            with entered(binding.get('namespace'), budget):
                proof = http_observe(plan, binding)
        output = Path(config['proofs']['http']['path'])
        cohort.secure_directory(output.parent)
        if not output.exists():
            save(output, proof)
        require(dict(cohort.parsed(output), observed_at=proof['observed_at']) == proof, 'HTTP_PROOF_OUTPUT_CHANGED')
        budget.remaining()
    live_status(root, plan_sha256, plan_path=plan_path)
    return finalize(root, plan_sha256, plan_path=plan_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'attest', 'observe', 'finalize', 'status', 'live-status', 'preflight', 'run'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--history', action='store_true')
    args = parser.parse_args()
    require(not args.history or args.action in ('observe', 'status'), 'HISTORY_NEVER_MUTATES')
    options = dict(plan_path=args.plan)
    if args.action in ('observe', 'status'):
        options['history'] = args.history
    print(json.dumps(globals()[args.action.replace('-', '_')](args.root, args.plan_sha256, **options), sort_keys=True))


if __name__ == '__main__':
    main()
