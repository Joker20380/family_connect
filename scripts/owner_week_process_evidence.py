"""Passive Linux execution observations; never dispatches or replays work."""

import hashlib
import json
import os
import re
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


def read_process(directory, allowed, boot_id, *, clock=time.monotonic_ns, on_state=None):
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
    second_image = executable(directory / 'exe')
    second_group = (directory / 'cgroup').read_text().strip()
    second_argv = (directory / 'cmdline').read_bytes()
    second_invocation = invocation_id(directory)
    second = stat_identity((directory / 'stat').read_text())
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
    return dict(pid=int(directory.name), ppid=first['ppid'], starttime=first['starttime'], argv=decoded,
                boot_id=boot_id, invocation_id=invocation, cgroup=group,
                clock_ticks_per_second=os.sysconf('SC_CLK_TCK'), observed_monotonic_ns=finished,
                observation_start_ns=started, executable=image, fork_no_exec=first['fork_no_exec'],
                exec_evidence='LINUX_PROC_STABLE_V1', memory_sha256=hashlib.sha256(
                    repr(first['memory']).encode()).hexdigest())


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def sample(directories, allowed, boot_id, *, clock=time.monotonic_ns):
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
            row = read_process(directory, allowed, boot_id, clock=clock, on_state=states.append)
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


def validate_journal(report):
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
        require(event['kind'] == 'OBSERVED_STATE_CHANGE', 'PROCESS_TRANSITION_UNRESOLVED')
        actual.append(tuple(event[name] for name in ('before_sha256', 'after_sha256', 'pid', 'boot_id', 'observed_monotonic_ns')))
        previous = event
    require(actual == expected, 'PROCESS_TRANSITION_MISSING_OR_FOREIGN')


def transition_key(entry):
    return (entry['boot_id'], entry['pid'], entry['starttime'], tuple(entry['argv']), entry['ppid'],
            entry['invocation_id'], entry['cgroup'], entry['fork_no_exec'], entry['memory_sha256'],
            tuple(sorted(entry['executable'].items())))


def validate(report, launcher_argv, controller_argv, service):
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
