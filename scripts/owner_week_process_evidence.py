"""Passive Linux execution observations; never dispatches or replays work."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

PF_FORKNOEXEC = 0x40
_IMAGE_DIGESTS = {}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def stat_identity(raw):
    fields = raw.rsplit(')', 1)[1].split()
    return dict(ppid=int(fields[1]), starttime=fields[19], fork_no_exec=bool(int(fields[6]) & PF_FORKNOEXEC),
                memory=fields[23:26] + fields[42:49])


def invocation_id(directory):
    with (directory / 'environ').open('rb') as stream:
        environment = stream.read(1048577)
    require(len(environment) <= 1048576, 'PROCESS_ENVIRONMENT_BOUND')
    values = [part.split(b'=', 1)[1].decode() for part in environment.split(b'\0')
              if part.startswith(b'INVOCATION_ID=')]
    require(len(values) <= 1, 'PROCESS_INVOCATION_AMBIGUOUS')
    return values[0] if values else ''


def executable(path):
    with open(path, 'rb') as stream:
        before = os.fstat(stream.fileno())
        identity = (before.st_dev, before.st_ino, before.st_size, before.st_ctime_ns, before.st_mtime_ns)
        digest = _IMAGE_DIGESTS.get(identity)
        if digest is None:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_ctime_ns), 'PROCESS_EXECUTABLE_CHANGED')
    require(len(_IMAGE_DIGESTS) < 32 or identity in _IMAGE_DIGESTS, 'PROCESS_EXECUTABLE_BOUND')
    _IMAGE_DIGESTS[identity] = digest
    return dict(device=before.st_dev, inode=before.st_ino, size=before.st_size, sha256=digest)


def native_consumer_snapshot(directory, configuration):
    require(set(configuration) == {'operation', 'candidate_sha256', 'native_plan_sha256', 'wrapper_sha256', 'sockets'} and
            set(configuration['sockets']) == {'nl1', 'nl2'}, 'PROCESS_NATIVE_CONFIGURATION')
    root = directory / 'root'
    wrapper = root / 'usr/bin/ssh'
    before = wrapper.stat()
    image = executable(wrapper)
    after = wrapper.stat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    require(stat.S_ISREG(before.st_mode) and all(getattr(before, field) == getattr(after, field) for field in fields),
            'PROCESS_NATIVE_WRAPPER_CHANGED')
    sockets = {}
    for node, source in configuration['sockets'].items():
        require(type(source) is str and source.startswith('/run/') and '..' not in Path(source).parts,
                'PROCESS_NATIVE_SOCKET_PATH')
        target = '/run/fc-mesh-owner-control-20261202/' + node + '.sock'
        actual = (root / target.lstrip('/')).stat()
        expected = Path(source).stat()
        require(stat.S_ISSOCK(actual.st_mode) and stat.S_ISSOCK(expected.st_mode), 'PROCESS_NATIVE_SOCKET_TYPE')
        fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid')
        sockets[node] = dict(source=source, target=target,
            actual={name: getattr(actual, name) for name in fields},
            host={name: getattr(expected, name) for name in fields})
    return dict(operation=configuration['operation'], candidate_sha256=configuration['candidate_sha256'],
        native_plan_sha256=configuration['native_plan_sha256'], mount_namespace=os.readlink(directory / 'ns/mnt'),
        wrapper=dict(image, uid=before.st_uid, gid=before.st_gid, mode=stat.S_IMODE(before.st_mode)), sockets=sockets)


def read_process(directory, allowed, boot_id, *, clock=time.monotonic_ns, on_state=None, native_consumer=None):
    started = clock()
    first = stat_identity((directory / 'stat').read_text())
    state = dict(pid=int(directory.name), ppid=first['ppid'], starttime=first['starttime'],
                 fork_no_exec=first['fork_no_exec'], boot_id=boot_id, cgroup=None,
                 argv_kind='UNOBSERVED', observation_start_ns=started, observed_monotonic_ns=clock())
    if on_state is not None:
        on_state(state)
    group = (directory / 'cgroup').read_text().strip()
    state['cgroup'] = group
    argv = (directory / 'cmdline').read_bytes()
    decoded = [part.decode() for part in argv.split(b'\0') if part]
    relevant = decoded in allowed or group == '0::/system.slice/family-connect-credential-renewal.service' or any(
        part.endswith('.py') and part in decoded for command in allowed for part in command)
    if not relevant:
        return None
    state['argv_kind'] = allowed.index(decoded) if decoded in allowed else 'UNAPPROVED'
    image = executable(directory / 'exe')
    invocation = invocation_id(directory)
    state.update(executable=image, invocation_id=invocation)
    consumer = native_consumer_snapshot(directory, native_consumer) if native_consumer is not None else None
    second_image = executable(directory / 'exe')
    second_group = (directory / 'cgroup').read_text().strip()
    second_argv = (directory / 'cmdline').read_bytes()
    second_invocation = invocation_id(directory)
    second = stat_identity((directory / 'stat').read_text())
    if native_consumer is not None:
        require(consumer == native_consumer_snapshot(directory, native_consumer), 'PROCESS_NATIVE_NAMESPACE_CHANGED')
    if on_state is not None and (first != second or argv != second_argv or image != second_image or
                                group != second_group or invocation != second_invocation):
        after_argv = [part.decode() for part in second_argv.split(b'\0') if part]
        on_state(dict(pid=int(directory.name), ppid=second['ppid'], starttime=second['starttime'],
            fork_no_exec=second['fork_no_exec'], boot_id=boot_id, cgroup=second_group,
            invocation_id=second_invocation, executable=second_image,
            argv_kind=allowed.index(after_argv) if after_argv in allowed else 'UNAPPROVED',
            observation_start_ns=started, observed_monotonic_ns=clock()))
    require(first == second and argv == second_argv and image == second_image and group == second_group and
            invocation == second_invocation,
            'PROCESS_UNSTABLE_SNAPSHOT')
    require(decoded in allowed, 'PROCESS_UNAPPROVED_EXECUTION')
    finished = clock()
    result = dict(pid=int(directory.name), ppid=first['ppid'], starttime=first['starttime'], argv=decoded,
                boot_id=boot_id, invocation_id=invocation, cgroup=group,
                clock_ticks_per_second=os.sysconf('SC_CLK_TCK'), observed_monotonic_ns=finished,
                observation_start_ns=started, executable=image, fork_no_exec=first['fork_no_exec'],
                exec_evidence='LINUX_PROC_STABLE_V1', memory_sha256=hashlib.sha256(
                    repr(first['memory']).encode()).hexdigest())
    if consumer is not None:
        result['native_consumer'] = consumer
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def sample(directories, allowed, boot_id, *, clock=time.monotonic_ns, native_consumer=None):
    batch = dict(schema='process-batch-v2', observations=[], events=[], fatal=False)
    iterator = iter(directories)
    while True:
        try:
            directory = next(iterator)
        except StopIteration:
            break
        except Exception as error:
            batch['fatal'] = True
            batch['events'].append(dict(kind='SCAN_FAILED', outcome='UNKNOWN', reason=type(error).__name__,
                boot_id=boot_id, observed_monotonic_ns=clock()))
            break
        if not directory.name.isdigit():
            continue
        states = []
        try:
            row = read_process(directory, allowed, boot_id, clock=clock, on_state=states.append, native_consumer=native_consumer)
            if row is not None:
                batch['observations'].append(row)
        except Exception as error:
            batch['events'].append(dict(kind='UNRESOLVED_READ' if states else 'DISCOVERY_GAP', outcome='UNKNOWN',
                reason=str(error) if type(error) is ValueError and str(error).startswith('PROCESS_') else type(error).__name__,
                states=states, pid=int(directory.name), boot_id=boot_id, observed_monotonic_ns=clock()))
            if not isinstance(error, (FileNotFoundError, ProcessLookupError, ValueError, PermissionError)):
                batch['fatal'] = True
                break
        if len(batch['events']) + len(batch['observations']) >= 4096:
            batch['events'].append(dict(kind='OVERFLOW', outcome='UNKNOWN', boot_id=boot_id,
                                       observed_monotonic_ns=clock()))
            batch['fatal'] = True
            break
    return batch


def append_event(journal, event):
    require(len(journal) < 4096, 'PROCESS_EVENT_OVERFLOW')
    journal.append(dict(event, sequence=len(journal) + 1,
                        previous_sha256=digest(journal[-1]) if journal else '0' * 64))


def retain_batch(processes, journal, batch):
    require(batch.get('schema') == 'process-batch-v2', 'PROCESS_BATCH_SCHEMA')
    for entry in batch['observations']:
        key = transition_key(entry)
        previous = [row for row in processes.values() if row['pid'] == entry['pid']]
        if previous and transition_key(previous[-1]) == key:
            continue
        processes[(len(processes), key)] = entry
        if previous:
            append_event(journal, dict(kind='OBSERVED_STATE_CHANGE', before_sha256=digest(previous[-1]),
                after_sha256=digest(entry), boot_id=entry['boot_id'], pid=entry['pid'],
                observed_monotonic_ns=entry['observed_monotonic_ns']))
        require(len(processes) <= 4096, 'ISSUANCE_PROCESS_OBSERVATION_BOUND')
    for event in batch['events']:
        append_event(journal, event)


def validate_journal(report, resolve=None):
    observation = report['timer_observation']
    journal = observation['process_journal']
    require(journal == report['process_journal'], 'PROCESS_JOURNAL_DIVERGENCE')
    require(journal.get('schema') == 'process-journal-v2' and journal.get('complete') is True and
            type(journal.get('sample_count')) is int and journal['sample_count'] > 0, 'PROCESS_JOURNAL_INCOMPLETE')
    events = journal['events']
    require(type(events) is list and len(events) <= 4096 and journal['sha256'] == digest(events), 'PROCESS_JOURNAL_DIGEST')
    previous = None
    expected = []
    by_pid = {}
    for row in report['runtime_processes']:
        key = transition_key(row)
        prior = by_pid.get(row['pid'])
        if prior is not None and transition_key(prior) == key:
            continue
        if prior is not None:
            expected.append((digest(prior), digest(row), row['pid'], row['boot_id'], row['observed_monotonic_ns']))
        by_pid[row['pid']] = row
    actual = []
    for index, event in enumerate(events, 1):
        require(type(event.get('sequence')) is int and event['sequence'] == index and
                event['previous_sha256'] == (digest(previous) if previous else '0' * 64), 'PROCESS_EVENT_CHAIN')
        if event['kind'] == 'OBSERVED_STATE_CHANGE':
            actual.append(tuple(event[name] for name in ('before_sha256', 'after_sha256', 'pid', 'boot_id', 'observed_monotonic_ns')))
        else:
            require(resolve is not None and resolve(event), 'PROCESS_TRANSITION_UNRESOLVED')
        previous = event
    require(actual == expected, 'PROCESS_TRANSITION_MISSING_OR_FOREIGN')


def transition_key(entry):
    return (entry['boot_id'], entry['pid'], entry['starttime'], tuple(entry['argv']), entry['ppid'],
            entry['invocation_id'], entry['cgroup'], entry['fork_no_exec'], entry['memory_sha256'],
            tuple(sorted(entry['executable'].items())))


def validate_snapshots(report, launcher_argv, controller_argv, service):
    observation = report['timer_observation']
    rows = report['runtime_processes']
    require(rows == observation['runtime_processes'], 'PROCESS_OBSERVATION_DIVERGENCE')
    require(rows and len(rows) <= 4096, 'PROCESS_OBSERVATION_BOUND')
    validate_journal(report)
    require(type(observation.get('expected_executable')) is dict, 'PROCESS_EXECUTABLE_REFERENCE_UNKNOWN')
    expected = observation['expected_executable']
    require(set(expected) == {'device', 'inode', 'size', 'sha256'} and
            all(type(expected[name]) is int and expected[name] >= (0 if name == 'device' else 1)
                for name in ('device', 'inode', 'size')) and
            type(expected['sha256']) is str and re.fullmatch('[a-f0-9]{64}', expected['sha256']),
            'PROCESS_EXECUTABLE_REFERENCE')
    samples = observation['samples']
    final = samples[-1]['units'][service]
    boot_id = report['initial_snapshots']['RU']['boot_id']
    start = int(final['ExecMainStartTimestampMonotonic']) * 1000
    end = int(final['ExecMainExitTimestampMonotonic']) * 1000
    invocation = final['InvocationID']
    require(type(invocation) is str and re.fullmatch('[a-f0-9]{32}', invocation), 'PROCESS_INVOCATION_INVALID')
    group = '0::/system.slice/' + service
    groups = {}
    pids = {}
    for row in rows:
        require(row.get('exec_evidence') == 'LINUX_PROC_STABLE_V1' and type(row.get('fork_no_exec')) is bool,
                'PROCESS_EXEC_EVIDENCE_UNKNOWN')
        require(row['boot_id'] == boot_id and row['invocation_id'] == invocation and invocation and
                row['cgroup'] == group, 'PROCESS_FOREIGN_INVOCATION')
        require(row['argv'] in (launcher_argv, controller_argv) and row['executable'] == expected,
                'PROCESS_EXECUTABLE_MISMATCH')
        require(type(row['pid']) is int and type(row['ppid']) is int and row['pid'] > 1 and
                type(row['clock_ticks_per_second']) is int and row['clock_ticks_per_second'] > 0 and
                type(row['starttime']) is str and re.fullmatch('[1-9][0-9]*', row['starttime']) and
                type(row['memory_sha256']) is str and re.fullmatch('[a-f0-9]{64}', row['memory_sha256']) and
                type(row['observation_start_ns']) is int and type(row['observed_monotonic_ns']) is int,
                'PROCESS_IDENTITY_INVALID')
        require(start <= row['observation_start_ns'] <= row['observed_monotonic_ns'] <= end,
                'PROCESS_OUTSIDE_INVOCATION')
        born = int(row['starttime']) * 1000000000 // row['clock_ticks_per_second']
        require(start - 20000000 <= born <= row['observation_start_ns'], 'PROCESS_STARTTIME_MISMATCH')
        identity = (row['pid'], row['starttime'])
        require(row['pid'] not in pids or pids[row['pid']] == identity, 'PROCESS_PID_REUSED')
        pids[row['pid']] = identity
        groups.setdefault(identity, []).append(row)
    executed = []
    for history in groups.values():
        require(all(left['observed_monotonic_ns'] <= right['observation_start_ns'] for left, right in
                    zip(history, history[1:])), 'PROCESS_OBSERVATION_ORDER')
        post = {}
        for row in history:
            if not row['fork_no_exec']:
                post.setdefault(transition_key(row), row)
        require(len(post) <= 1 and not (post and history[-1]['fork_no_exec']), 'PROCESS_MULTIPLE_EXECUTIONS')
        require(post, 'PROCESS_PREEXEC_FUTURE_UNKNOWN')
        executed.extend(post.values())
    parents = [row for row in executed if row['argv'] == launcher_argv]
    children = [row for row in executed if row['argv'] == controller_argv]
    require(len(parents) == 1, 'ISSUANCE_SERIALIZED_LAUNCHER_NOT_OBSERVED')
    require(len(children) == 1, 'ISSUANCE_SCHEDULED_CONTROLLER_NOT_OBSERVED')
    parent, child = parents[0], children[0]
    require(parent['ppid'] == 1 and child['ppid'] == parent['pid'] and
            parent['observed_monotonic_ns'] <= child['observation_start_ns'], 'PROCESS_PARENT_CHILD')
    active = [sample['units'][service] for sample in samples
              if sample['units'][service]['MainPID'] != '0']
    require(all(start <= sample['monotonic_ns'] <= end for sample in samples
                if sample['units'][service]['MainPID'] != '0'), 'PROCESS_SYSTEMD_TIME')
    require(active and all(value['MainPID'] == str(parent['pid']) and value['ExecMainPID'] == str(parent['pid']) and
            value['InvocationID'] == invocation and value['ControlGroup'] == '/system.slice/' + service
            for value in active) and final['ExecMainPID'] == str(parent['pid']), 'PROCESS_SYSTEMD_BINDING')
    for row in rows:
        if row['fork_no_exec']:
            origin = parent if row['argv'] == launcher_argv else child
            require(row['ppid'] == origin['pid'] and row['observation_start_ns'] >= origin['observed_monotonic_ns'],
                    'PROCESS_UNPROVEN_INHERITED_ARGV')
    transactions = observation['transactions']
    require(transactions and all(value['operation_id'] == report['operation'] and value['boot_id'] == boot_id and
            child['observed_monotonic_ns'] <= value['monotonic_ns'] <= end for value in transactions) and
            all(left['monotonic_ns'] < right['monotonic_ns'] for left, right in zip(transactions, transactions[1:])) and
            transactions[-1]['state'] == 'COMMITTED' and transactions[-1]['commit_decided'] is True,
            'ISSUANCE_OPERATION_CAUSAL_BINDING')
    return parent, child


def resolve_lifecycle_event(event, value, nodes, kinds, parents, prefix):
    if event.get('kind') not in ('DISCOVERY_GAP', 'UNRESOLVED_READ') or event.get('boot_id') != value['boot']:
        return False
    matches = [node for node in nodes if node['pid'] == event.get('pid')]
    if len(matches) != 1:
        return False
    node = matches[0]
    states = event.get('states', [])
    if any(state.get('pid') != node['pid'] or state.get('boot_id') != value['boot'] for state in states):
        return False
    ticks = value.get('clock_ticks_per_second')
    if states and (type(ticks) is not int or ticks <= 0):
        return False
    if node['born'] is not None and any(not isinstance(state.get('starttime'), str) or
            not state['starttime'].isdigit() or abs(int(state['starttime']) * 1000000000 // ticks - node['born']) > 20000000
            for state in states):
        return False
    lower = min([state['observation_start_ns'] for state in states] or [event['observed_monotonic_ns']])
    upper = event['observed_monotonic_ns']
    if not value['ready_ns'] <= lower <= upper <= value['close_before_ns']:
        return False
    if node['pid'] not in kinds:
        return node['seed'] is not None or node['parent'] is not None
    if event.get('reason') == 'PROCESS_UNAPPROVED_EXECUTION':
        inherited = states and all(state.get('fork_no_exec') is True for state in states)
        executor = node['pid'] in parents and len(node['execs']) == 2 and states and all(
            state.get('executable') == prefix['executable'] for state in states) and (
            node['execs'][0]['ns'] + 1000 <= lower <= upper <= node['execs'][1]['ns'] - 1000)
        return kinds[node['pid']] == 'HELPER_FD_BOUND' or bool(executor or inherited and
            all(entry['ns'] >= upper + 1000 for entry in node['execs']))
    if not states:
        return node['exit'] is not None and node['exit'] <= upper + 1000
    if event.get('reason') in ('FileNotFoundError', 'ProcessLookupError') and node['exit'] is not None:
        return node['exit'] <= upper + 1000
    transitions = [entry['ns'] for entry in node['execs']] + [node['exit']]
    return any(stamp is not None and lower - 1000 <= stamp <= upper + 1000 for stamp in transitions)


def validate(report, launcher_argv, controller_argv, service):
    from scripts import owner_week_lifecycle_reader as lifecycle
    observation = report['timer_observation']
    value = report['process_lifecycle']
    require(value == observation['process_lifecycle'], 'LIFECYCLE_REPORT_DIVERGENCE')
    value = lifecycle.unpack(value)
    require(value['operation'] == report['sandbox_operation'] and
            value['boot'] == report['initial_snapshots']['RU']['boot_id'], 'LIFECYCLE_OPERATION_BOOT')
    require(value['ready_ns'] <= report['activations'][0]['ready_monotonic_ns'] and
            value['close_before_ns'] >= observation['samples'][-1]['monotonic_ns'], 'LIFECYCLE_INVOCATION_COVERAGE')
    rows = report['runtime_processes']
    require(rows == observation['runtime_processes'], 'PROCESS_OBSERVATION_DIVERGENCE')
    post = [row for row in rows if row['fork_no_exec'] is False]
    parents = {row['pid'] for row in post if row['argv'] == launcher_argv}
    children = {row['pid'] for row in post if row['argv'] == controller_argv}
    require(len(parents) == len(children) == 1 and not parents & children, 'LIFECYCLE_EXPECTED_EXECUTIONS')
    expected = observation['expected_executable']
    catalog = observation['executable_catalog']
    paths = [launcher_argv[0], '/usr/bin/systemctl', '/usr/bin/ssh', '/usr/lib/systemd/systemd-executor']
    require([entry['path'] for entry in catalog] == paths and catalog[0]['executable'] == expected,
            'LIFECYCLE_EXECUTABLE_CATALOG')
    reconciled = lifecycle.reconcile(value, list(parents), [entry['executable'] for entry in catalog[:3]],
        python_pids=list(parents | children), python_identity=expected,
        interpreter_map={entry['executable']['sha256']: entry['interpreter'] for entry in catalog}, launcher_prefix=catalog[3])
    kinds = {row['pid']: row['kind'] for row in reconciled['relevant']}
    nodes = lifecycle.graph(value)
    invocation = observation['samples'][-1]['units'][service]['InvocationID']
    for row in rows:
        require(type(row['fork_no_exec']) is bool and row['exec_evidence'] == 'LINUX_PROC_STABLE_V1',
                'PROCESS_EXEC_EVIDENCE_UNKNOWN')
        require(row['boot_id'] == value['boot'] and row['invocation_id'] == invocation and
                row['cgroup'] == '0::/system.slice/' + service and row['executable'] == expected and
                row['argv'] in (launcher_argv, controller_argv), 'PROCESS_FOREIGN_INVOCATION')
        matching = [node for node in nodes if node['pid'] == row['pid']]
        require(len(matching) == 1 and row['pid'] in kinds, 'LIFECYCLE_PROC_IDENTITY_UNKNOWN')
        node = matching[0]
        require(node['born'] - 1000 <= row['observation_start_ns'] <= row['observed_monotonic_ns'] <= node['exit'] + 1000,
                'LIFECYCLE_PROC_OUTSIDE_LIFETIME')
        preceding = [event for event in node['execs'] if event['ns'] <= row['observation_start_ns'] - 1000]
        following = [event for event in node['execs'] if event['ns'] >= row['observed_monotonic_ns'] + 1000]
        require((row['fork_no_exec'] and (not node['execs'] or following)) or
                (row['fork_no_exec'] is False and len(preceding) == (2 if node['pid'] in parents and len(node['execs']) == 2 else 1)),
                'LIFECYCLE_PROC_EXEC_CONTRADICTION')
    validate_journal(report, lambda event: resolve_lifecycle_event(event, value, nodes, kinds, parents, catalog[3]))
    filtered = dict(report, runtime_processes=post)
    journal = []
    retain_batch({}, journal, dict(schema='process-batch-v2', observations=post, events=[]))
    filtered['process_journal'] = dict(report['process_journal'], events=journal, sha256=digest(journal))
    filtered['timer_observation'] = dict(observation, runtime_processes=post, process_journal=filtered['process_journal'])
    return validate_snapshots(filtered, launcher_argv, controller_argv, service)
