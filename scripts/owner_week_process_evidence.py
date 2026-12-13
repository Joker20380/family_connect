"""Passive Linux execution observations; never dispatches or replays work."""

import hashlib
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


def read_process(directory, allowed, boot_id, *, clock=time.monotonic_ns):
    started = clock()
    first = stat_identity((directory / 'stat').read_text())
    argv = (directory / 'cmdline').read_bytes()
    decoded = [part.decode() for part in argv.split(b'\0') if part]
    if decoded not in allowed:
        return None
    image = executable(directory / 'exe')
    group = (directory / 'cgroup').read_text().strip()
    invocation = invocation_id(directory)
    second_image = executable(directory / 'exe')
    second_group = (directory / 'cgroup').read_text().strip()
    second_argv = (directory / 'cmdline').read_bytes()
    second_invocation = invocation_id(directory)
    second = stat_identity((directory / 'stat').read_text())
    require(first == second and argv == second_argv and image == second_image and group == second_group and
            invocation == second_invocation,
            'PROCESS_UNSTABLE_SNAPSHOT')
    finished = clock()
    return dict(pid=int(directory.name), ppid=first['ppid'], starttime=first['starttime'], argv=decoded,
                boot_id=boot_id, invocation_id=invocation, cgroup=group,
                clock_ticks_per_second=os.sysconf('SC_CLK_TCK'), observed_monotonic_ns=finished,
                observation_start_ns=started, executable=image, fork_no_exec=first['fork_no_exec'],
                exec_evidence='LINUX_PROC_STABLE_V1', memory_sha256=hashlib.sha256(
                    repr(first['memory']).encode()).hexdigest())


def transition_key(entry):
    return (entry['boot_id'], entry['pid'], entry['starttime'], tuple(entry['argv']), entry['ppid'],
            entry['invocation_id'], entry['cgroup'], entry['fork_no_exec'], entry['memory_sha256'],
            tuple(sorted(entry['executable'].items())))


def validate(report, launcher_argv, controller_argv, service):
    observation = report['timer_observation']
    rows = report['runtime_processes']
    require(rows == observation['runtime_processes'], 'PROCESS_OBSERVATION_DIVERGENCE')
    require(rows and len(rows) <= 4096, 'PROCESS_OBSERVATION_BOUND')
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
