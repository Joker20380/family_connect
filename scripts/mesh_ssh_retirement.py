"""Wait-only retirement of authenticated legacy PAM sessions; never whole-cohort admission."""
import argparse
import base64
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import select
import shlex
import time

from control.capture_receiver import pinned
from scripts.mesh_http_retirement import Budget, command, digest, read, require, save, sync_directory
from scripts.mesh_receiver_retirement import admission_read, process_matches, process_read
from scripts.mesh_whole_state import RECEIVERS

CGROUP_ROOT = Path('/sys/fs/cgroup')
PROC_ROOT = Path('/proc')
SESSION_FIELDS = ('Id', 'Leader', 'Name', 'User', 'RemoteHost', 'Service', 'Scope', 'Remote')
MAILBOX_SCHEMA = 'fc-mesh-mailbox-ssh-retirement-plan-v1'
CLOCK_SCHEMA = 'fc-mesh-ssh-birth-clock-v1'


def clock_context(budget):
    identifier = int(command('/usr/bin/systemctl', 'show', 'systemd-journald.service',
                             '-p', 'MainPID', '--value', budget=budget).strip())
    require(identifier > 1, 'AUTHENTICATION_CLOCK_JOURNALD_PID')
    journal = process_read(identifier)
    require(journal['uid'] == ['0']*4 and journal['gid'] == ['0']*4, 'AUTHENTICATION_CLOCK_JOURNALD_IDENTITY')
    namespaces, offsets = [], []
    for selected in ('self', '1', str(identifier)):
        root = PROC_ROOT/selected
        info = (root/'ns/time').stat()
        namespaces.append([info.st_dev, info.st_ino])
        values = [line.split() for line in (root/'timens_offsets').read_text().splitlines()]
        require(len(values) == 2 and all(len(value) == 3 for value in values), 'AUTHENTICATION_CLOCK_NAMESPACE_OFFSETS')
        offsets.append({value[0]: [int(value[1]), int(value[2])] for value in values})
    require(all(value == namespaces[0] for value in namespaces) and
            all(value == {'monotonic': [0, 0], 'boottime': [0, 0]} for value in offsets),
            'AUTHENTICATION_CLOCK_NAMESPACE_MISMATCH')
    boot = (PROC_ROOT/'sys/kernel/random/boot_id').read_text().strip()
    require(journal['boot'] == boot, 'AUTHENTICATION_CLOCK_BOOT')
    process_matches(process_read(identifier), journal)
    budget.remaining()
    return dict(boot=boot, time_namespace=namespaces[0], offsets=offsets[0],
                journald={key: journal[key] for key in ('pid', 'start', 'boot', 'executable')})


def clock_sample(budget):
    context = clock_context(budget)
    before = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    boot = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    after = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    require(context == clock_context(budget) and 0 <= before <= after and after-before <= 10**9,
            'AUTHENTICATION_CLOCK_SAMPLE_CHANGED')
    require(boot >= before, 'AUTHENTICATION_CLOCK_DOMAINS')
    budget.remaining()
    return dict(schema=CLOCK_SCHEMA, context=context, monotonic_before_ns=before,
                boottime_ns=boot, monotonic_after_ns=after, ticks_per_second=os.sysconf('SC_CLK_TCK'))


def clock_anchor_read(binding):
    require(isinstance(binding, dict) and set(binding) == {'path', 'sha256'} and
            re.fullmatch('[a-f0-9]{64}', binding['sha256']), 'AUTHENTICATION_CLOCK_ANCHOR_BINDING')
    raw = read(binding['path'])
    require(digest(raw) == binding['sha256'], 'AUTHENTICATION_CLOCK_ANCHOR_PIN')
    value = json.loads(raw)
    require(isinstance(value, dict) and set(value) == {'schema', 'context', 'monotonic_before_ns',
            'boottime_ns', 'monotonic_after_ns', 'ticks_per_second'} and value['schema'] == CLOCK_SCHEMA,
            'AUTHENTICATION_CLOCK_ANCHOR_SCHEMA')
    require(all(type(value[name]) is int and value[name] >= 0 for name in
            ('monotonic_before_ns', 'boottime_ns', 'monotonic_after_ns', 'ticks_per_second')) and
            value['ticks_per_second'] > 0 and value['monotonic_before_ns'] <= value['monotonic_after_ns'] and
            value['monotonic_after_ns']-value['monotonic_before_ns'] <= 10**9 and
            value['boottime_ns'] >= value['monotonic_before_ns'], 'AUTHENTICATION_CLOCK_ANCHOR_VALUES')
    return value


def authentication_birth_bound(plan, leader, budget):
    if 'clock_anchor' not in plan:
        return dict(minimum_us=int(leader['start'])*1000000//os.sysconf('SC_CLK_TCK'),
                    clock_domain='LEGACY_STRICT_UNCONVERTED')
    anchor = clock_anchor_read(plan['clock_anchor'])
    current = clock_sample(budget)
    require(anchor['context'] == current['context'] and leader['boot'] == current['context']['boot'] and
            anchor['ticks_per_second'] == current['ticks_per_second'], 'AUTHENTICATION_CLOCK_CONTEXT_CHANGED')
    info = (PROC_ROOT/str(leader['pid'])/'ns/time').stat()
    require([info.st_dev, info.st_ino] == current['context']['time_namespace'], 'AUTHENTICATION_CLOCK_LEADER_NAMESPACE')
    lower = max(0, anchor['boottime_ns']-anchor['monotonic_after_ns'])
    upper = anchor['boottime_ns']-anchor['monotonic_before_ns']
    current_lower = max(0, current['boottime_ns']-current['monotonic_after_ns'])
    current_upper = current['boottime_ns']-current['monotonic_before_ns']
    require(current['monotonic_before_ns'] >= anchor['monotonic_after_ns'] and
            max(lower, current_lower) <= min(upper, current_upper), 'AUTHENTICATION_CLOCK_SUSPEND_OR_EPOCH_CHANGE')
    ticks = anchor['ticks_per_second']
    require(int(leader['start'])*10**9//ticks >= anchor['boottime_ns'], 'AUTHENTICATION_CLOCK_ANCHOR_AFTER_BIRTH')
    birth_upper = ((int(leader['start'])+1)*10**9+ticks-1)//ticks-lower
    budget.remaining()
    return dict(minimum_us=(birth_upper+999)//1000, maximum_us=current['monotonic_after_ns']//1000,
                clock_domain='MONOTONIC_FROM_PINNED_PREBIRTH_BOOTTIME_INTERVAL',
                anchor=plan['clock_anchor'], offset_ns=[lower, upper], observation=current)


def session_read(session, budget):
    raw = command('/usr/bin/loginctl', 'show-session', session, '--all', budget=budget)
    values = dict(line.split('=', 1) for line in raw.splitlines())
    require(all(name in values for name in SESSION_FIELDS), 'PAM_SESSION_PROPERTIES')
    result = {name: values[name] for name in SESSION_FIELDS}
    require(result['Id'] == session and result['Service'] == 'sshd' and result['Remote'] == 'yes'
            and result['Scope'] == 'session-' + session + '.scope', 'NOT_SSH_PAM_SESSION')
    return result


def scope_read(session, budget):
    group = '/user.slice/user-' + session['User'] + '.slice/' + session['Scope']
    path = CGROUP_ROOT / group.lstrip('/')
    if not path.exists():
        budget.remaining()
        return None
    require(not path.is_symlink() and not list(path.glob('*/cgroup.procs')), 'UNEXPECTED_SESSION_SUBGROUP')
    before = path.stat()
    members = (path / 'cgroup.procs').read_text().split()
    require(len(members) <= 64, 'PAM_SESSION_SIZE')
    processes = []
    for member in members:
        budget.remaining()
        try:
            observed = process_read(int(member))
        except (FileNotFoundError, ProcessLookupError):
            continue
        require(observed['cgroup'] == '0::' + group, 'PROCESS_LEFT_PAM_SCOPE')
        processes.append(observed)
    events = (path / 'cgroup.events').read_text()
    after = path.stat()
    require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino), 'PAM_SCOPE_REPLACED')
    budget.remaining()
    return dict(identity=[before.st_dev, before.st_ino], group=group, processes=processes,
                empty='populated 0' in events and not processes)


def key_read(binding, entry, *, mailbox=False):
    raw = read(binding['path'])
    require(digest(raw) == binding['sha256'], 'AUTHORIZED_KEYS_CHANGED')
    matches = [line for line in raw.decode().splitlines() if digest(line.encode()) == binding['line_sha256']]
    require(len(matches) == 1, 'FORCED_KEY_LINE_MISSING')
    line = matches[0]
    match = re.fullmatch(r'(?:from="[0-9.]+",)?restrict,command="([^"\\]+)" ssh-ed25519 ([A-Za-z0-9+/=]+)(?: .*)?', line)
    require(match is not None, 'EXPLICIT_RESTRICTED_ED25519_COMMAND_REQUIRED')
    tokens = shlex.split(match[1])
    arguments = ['-B', entry['entrypoint']] if mailbox else [entry['entrypoint'], 'register']
    require(len(tokens) == 3 and tokens[1:] == arguments and
            str(Path(tokens[0]).resolve(strict=True)) == entry['python']['path'], 'FORCED_COMMAND_BYPASS')
    fingerprint = 'SHA256:' + base64.b64encode(bytes.fromhex(digest(base64.b64decode(match[2], validate=True)))).decode().rstrip('=')
    require(fingerprint == binding['fingerprint'], 'FORCED_KEY_FINGERPRINT')
    return dict(sha256=digest(raw), line_sha256=binding['line_sha256'], fingerprint=fingerprint)


def authentication_read(plan, session, leader, budget):
    journal = plan['journal']
    require(re.fullmatch(r'/var/log/journal/[a-f0-9]{32}/system\.journal', journal), 'JOURNAL_SCOPE')
    raw = command('/usr/bin/journalctl', '--file=' + journal, '--no-pager', '-o', 'json', '-n', '64',
                  '_BOOT_ID=' + leader['boot'].replace('-', ''), '_PID=' + str(leader['pid']), budget=budget)
    lifetime = authentication_birth_bound(plan, leader, budget)
    accepted = []
    for line in raw.splitlines():
        record = json.loads(line)
        match = re.fullmatch(r'Accepted publickey for (\S+) from (\S+) port (\d+) ssh2: ED25519 (SHA256:[A-Za-z0-9+/]+)',
                             record.get('MESSAGE', ''))
        if match is None:
            continue
        require(record.get('_BOOT_ID') == leader['boot'].replace('-', '') and
                record.get('_PID') == str(leader['pid']) and record.get('_EXE') == leader['executable'] and
                record.get('_UID') == '0' and int(record['__MONOTONIC_TIMESTAMP']) >= lifetime['minimum_us'] and
                ('maximum_us' not in lifetime or int(record['__MONOTONIC_TIMESTAMP']) <= lifetime['maximum_us']),
                'AUTHENTICATION_LIFETIME')
        require(match[1] == session['Name'] == plan['principal'] and match[2] == session['RemoteHost'] and
                match[4] == plan['authorized_key']['fingerprint'], 'FOREIGN_AUTHENTICATION')
        accepted.append(dict(cursor=record['__CURSOR'], record_sha256=digest(line.encode()),
                             peer=match[2], port=int(match[3]), fingerprint=match[4],
                             loaded_forced_command='NOT_ATTESTED_BY_ACCEPTED_PUBLICKEY', lifetime=lifetime))
    require(len(accepted) == 1, 'UNIQUE_LIVE_AUTHENTICATION_REQUIRED')
    return accepted[0]


def load_plan(path, expected):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    raw = read(path)
    require(digest(raw) == expected, 'SSH_PLAN_PIN')
    plan = json.loads(raw)
    require(raw == json.dumps(plan, sort_keys=True, separators=(',', ':')).encode() + b'\n',
            'CANONICAL_PLAN_REQUIRED')
    fields = {'schema', 'operation', 'participant', 'manifest_sha256', 'source_sha256',
                         'entrypoint_plan', 'expires_at', 'principal', 'authorized_key', 'journal',
                         'sshd', 'sessions'}
    require(set(plan) in (fields, fields | {'clock_anchor'}), 'SSH_PLAN_FIELDS')
    if 'clock_anchor' in plan:
        clock_anchor_read(plan['clock_anchor'])
    require(plan['schema'] in ('fc-mesh-ssh-retirement-plan-v1', MAILBOX_SCHEMA) and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and plan['participant'] in RECEIVERS and
            re.fullmatch('[a-f0-9]{64}', plan['manifest_sha256']) and
            plan['source_sha256'] == digest(Path(__file__).read_bytes()), 'SSH_PLAN_BINDING')
    require(plan['schema'] != MAILBOX_SCHEMA or plan['participant'] == 'NL1', 'MAILBOX_PARTICIPANT')
    require(type(plan['expires_at']) is int and 0 < plan['expires_at'] - time.time() <= 600,
            'SSH_ABSOLUTE_DEADLINE')
    require(plan['principal'] == 'root' and isinstance(plan['sessions'], list) and
            0 < len(plan['sessions']) <= 8 and all(re.fullmatch('[a-zA-Z0-9]{1,24}', value['session'])
                for value in plan['sessions']) and len({value['session'] for value in plan['sessions']}) ==
            len(plan['sessions']), 'EXPLICIT_ROOT_RECEIVER_SESSIONS_REQUIRED')
    return plan


def fences(plan):
    mailbox = plan['schema'] == MAILBOX_SCHEMA
    if mailbox:
        from scripts.mesh_mailbox_entrypoint import admission_read as mailbox_admission
        admission = mailbox_admission(plan)
    else:
        admission = admission_read(plan)
    entry = json.loads(read(plan['entrypoint_plan']['path']))
    key = key_read(plan['authorized_key'], entry, mailbox=mailbox)
    with ExitStack() as stack:
        pinned(stack, plan['sshd']['path'], plan['sshd']['sha256'], 32 * 1024 * 1024)
    result = dict(admission=admission, key=key)
    if 'clock_anchor' in plan:
        clock_anchor_read(plan['clock_anchor'])
        result['clock_anchor'] = plan['clock_anchor']
    return result


def lineage(processes, leader, receiver, executable):
    ancestors = set()
    current = receiver
    while current['pid'] != leader['pid']:
        require(current['pid'] not in ancestors and current['ppid'] in processes,
                'SHARED_OR_UNATTRIBUTED_PAM_SCOPE')
        ancestors.add(current['pid'])
        current = processes[current['ppid']]
        require(current['executable'] == executable and current['uid'] == current['gid'] == ['0'] * 4,
                'UNBOUND_SSH_ANCESTOR')
    ancestors.add(leader['pid'])
    for observed in processes.values():
        current, visited = observed, set()
        while current['pid'] not in ancestors:
            require(current['pid'] not in visited and current['ppid'] in processes,
                    'SHARED_OR_UNATTRIBUTED_PAM_SCOPE')
            visited.add(current['pid'])
            current = processes[current['ppid']]
        require(not visited or current['pid'] == receiver['pid'], 'SHARED_NON_RECEIVER_BRANCH')


def bind_session(plan, target, budget, stack):
    session = session_read(target['session'], budget)
    require(session['Name'] == plan['principal'] and session['User'] == '0', 'SESSION_PRINCIPAL')
    scope = scope_read(session, budget)
    require(scope is not None and not scope['empty'], 'NONEMPTY_LEGACY_SESSION_REQUIRED')
    processes = {item['pid']: item for item in scope['processes']}
    require(int(session['Leader']) in processes and target['receiver']['pid'] in processes and
            os.getpid() not in processes, 'SESSION_LEADER_RECEIVER_OR_OWN_CONTROLLER')
    leader = processes[int(session['Leader'])]
    require(leader['executable'] == plan['sshd']['path'] and leader['uid'] == leader['gid'] == ['0'] * 4,
            'SSH_LEADER_EXECUTABLE')
    auth = authentication_read(plan, session, leader, budget)
    receiver = processes[target['receiver']['pid']]
    process_matches(receiver, target['receiver'])
    entry = json.loads(read(plan['entrypoint_plan']['path']))
    argv = (PROC_ROOT / str(receiver['pid']) / 'cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
    mailbox = plan['schema'] == MAILBOX_SCHEMA
    shape = (len(argv) == 3 and argv[1] == '-B' and
             argv[2] in (entry['entrypoint'], entry['native']['path'])) if mailbox else (
             len(argv) == 3 and argv[1] in (entry['entrypoint'], entry['native']['path']) and argv[2] == 'register')
    require(shape and receiver['executable'] == entry['python']['path'] and
            receiver['uid'] == receiver['gid'] == ['0'] * 4 and
            str(Path(argv[0]).resolve()) == entry['python']['path'],
            'EXACT_LEGACY_MAILBOX_REQUIRED' if mailbox else 'EXACT_LEGACY_REGISTER_REQUIRED')
    lineage(processes, leader, receiver, plan['sshd']['path'])
    for observed in processes.values():
        handle = os.pidfd_open(observed['pid'])
        stack.callback(os.close, handle)
        process_matches(process_read(observed['pid']), observed)
        require(not select.select([handle], [], [], 0)[0], 'SESSION_CHANGED_DURING_BIND')
    budget.remaining()
    return dict(session=session, scope=scope, authentication=auth, receiver=receiver)


def prepare(root, path, expected):
    plan = load_plan(path, expected)
    budget = Budget(plan['expires_at'])
    binding = fences(plan)
    if root.exists():
        require(digest(read(root / 'plan.json')) == expected, 'SSH_PREPARE_REPEAT_PLAN')
        if (root / 'prepared.json').exists():
            previous = json.loads(read(root / 'prepared.json'))
            require(previous['fences'] == binding, 'SSH_PREPARE_REPEAT_FENCES')
            budget.remaining()
            return previous
    with ExitStack() as stack:
        sessions = [bind_session(plan, target, budget, stack) for target in plan['sessions']]
        require(fences(plan) == binding, 'SSH_FENCE_CHANGED_DURING_BIND')
        budget.remaining()
        require(root.is_absolute() and root == root.resolve(), 'SSH_OPERATION_PATH')
        if not root.exists():
            root.mkdir(mode=0o700)
            sync_directory(root.parent)
            save(root / 'plan.json', plan)
        if not (root / 'controller.lock').exists():
            save(root / 'controller.lock', dict(plan_sha256=expected))
        result = dict(schema='fc-mesh-ssh-prepared-v1', operation=plan['operation'],
                      boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                      plan_sha256=expected, fences=binding, sessions=sessions,
                      activation_permitted=False, signals_sent=False)
        save(root / 'prepared.json', result)
        budget.remaining()
        return result


def observe(root, expected):
    plan = load_plan(root / 'plan.json', expected)
    budget = Budget(plan['expires_at'])
    prepared = json.loads(read(root / 'prepared.json'))
    require(prepared['plan_sha256'] == expected and prepared['boot'] ==
            Path('/proc/sys/kernel/random/boot_id').read_text().strip(), 'SSH_PREPARED_LIFETIME')
    require(fences(plan) == prepared['fences'], 'SSH_PERSISTENT_FENCE_CHANGED')
    remaining = []
    for bound in prepared['sessions']:
        scope = scope_read(bound['session'], budget)
        if scope is not None:
            require(scope['identity'] == bound['scope']['identity'], 'SSH_SCOPE_REPLACED')
            remaining.extend(item['pid'] for item in scope['processes'])
            require(scope['empty'] or bool(scope['processes']), 'SSH_UNCLASSIFIED_POPULATED_SCOPE')
        for observed in bound['scope']['processes']:
            try:
                current = process_read(observed['pid'])
            except (FileNotFoundError, ProcessLookupError):
                continue
            require(current['boot'] == observed['boot'] and current['start'] == observed['start'], 'SSH_PID_REUSED')
            require(current['cgroup'] == observed['cgroup'], 'SSH_WORKLOAD_ESCAPED_SCOPE')
            if current['state'] != 'Z':
                remaining.append(current['pid'])
    require(fences(plan) == prepared['fences'], 'SSH_FINAL_FENCE_CHANGED')
    budget.remaining()
    result = dict(schema='fc-mesh-ssh-local-retirement-v1', operation=plan['operation'],
                  participant=plan['participant'], manifest_sha256=plan['manifest_sha256'],
                  source_sha256=plan['source_sha256'], plan_sha256=expected,
                  result='RETIRING' if remaining else 'SESSIONS_QUIESCENT',
                  outstanding_pids=sorted(set(remaining)), downstream_effects='NOT_ATTESTED',
                  historical_outcomes='UNKNOWN', full_launch_coverage='NOT_ATTESTED',
                  activation_permitted=False, signals_sent=False, observed_at=time.time())
    if plan['schema'] == MAILBOX_SCHEMA:
        result['schema'] = 'fc-mesh-mailbox-ssh-local-retirement-v1'
    if (root / 'sessions-quiescent.json').exists():
        require(not remaining, 'SSH_COMPLETED_SCOPE_REPOPULATED')
    return result


def retire(root, expected):
    plan = load_plan(root / 'plan.json', expected)
    budget = Budget(plan['expires_at'])
    descriptor = os.open(root / 'controller.lock', os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (root / 'sessions-quiescent.json').exists():
            current = observe(root, expected)
            result = json.loads(read(root / 'sessions-quiescent.json'))
            require({name: value for name, value in result.items() if name != 'observed_at'} ==
                    {name: value for name, value in current.items() if name != 'observed_at'},
                    'SSH_COMPLETED_RECEIPT_BINDING')
            budget.remaining()
            return result
        if not (root / 'wait-intent.json').exists():
            save(root / 'wait-intent.json', dict(at=time.time(), plan_sha256=expected, mode='wait-only'))
        while True:
            result = observe(root, expected)
            budget.remaining()
            if result['result'] == 'SESSIONS_QUIESCENT':
                save(root / 'sessions-quiescent.json', result)
                budget.remaining()
                return result
            time.sleep(min(.05, budget.remaining()))
    except Exception as error:
        save(root / ('refusal-' + str(time.time_ns()) + '.json'), dict(result='REFUSED', reason=str(error),
             activation_permitted=False, historical_outcomes='UNKNOWN', admission='REMAINS_CLOSED'))
        raise
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'retire', 'observe'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--plan-sha256', required=True)
    args = parser.parse_args()
    result = (prepare(args.root, args.plan, args.plan_sha256) if args.action == 'prepare' else
              retire(args.root, args.plan_sha256) if args.action == 'retire' else observe(args.root, args.plan_sha256))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
