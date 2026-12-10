"""Bounded retirement of the exact legacy HTTP unit; never authorizes relocation activation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time

ARCHIVE_SHA256 = '58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627'
SYSTEMD_ROOT = Path('/etc/systemd/system')
CGROUP_ROOT = Path('/sys/fs/cgroup')
PROC_ROOT = Path('/proc')
PROPERTIES = ('FragmentPath', 'DropInPaths', 'ExecStart', 'User', 'Group', 'KillMode', 'SendSIGKILL',
              'TimeoutStopUSec', 'NeedDaemonReload', 'MainPID', 'InvocationID', 'ControlGroup',
              'ActiveState', 'SubState', 'Job', 'KillSignal', 'EnvironmentFiles', 'WorkingDirectory',
              'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'ReadWritePaths',
              'BindPaths', 'BindReadOnlyPaths', 'MemoryMax', 'TasksMax', 'Restart')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, *, limit=2*1024*1024):
    require(type(limit) is int and 0 < limit <= 32*1024*1024, 'INPUT_READ_BOUND')
    path = Path(path)
    require(path.is_absolute() and not any(item.is_symlink() for item in (path, *path.parents)), 'UNSAFE_PATH')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
                info.st_nlink == 1 and info.st_size <= limit, 'INPUT_BINDING')
        raw = stream.read(limit+1)
        require(len(raw) <= limit, 'INPUT_BINDING')
        return raw


def save(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def sync_directory(path):
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


class Budget:
    def __init__(self, expires_at):
        self.expires_at = expires_at
        self.monotonic_end = time.monotonic() + max(0, expires_at - time.time())

    def remaining(self):
        remaining = min(self.expires_at - time.time(), self.monotonic_end - time.monotonic())
        require(remaining > 0, 'RETIREMENT_DEADLINE_EXCEEDED')
        return remaining


def command(*args, budget=None):
    timeout = min(10, budget.remaining()) if budget is not None else 10
    result = subprocess.check_output(args, timeout=timeout, text=True, stderr=subprocess.PIPE)
    if budget is not None:
        budget.remaining()
    return result


def observed(unit, budget=None):
    raw = command('/usr/bin/systemctl', 'show', '--all', unit, '-p', ','.join(PROPERTIES), budget=budget)
    value = dict(line.split('=', 1) for line in raw.splitlines())
    if 'EnvironmentFiles' not in value:
        value['EnvironmentFiles'] = command('/usr/bin/systemctl', 'show', unit, '-p', 'EnvironmentFiles', '--value', budget=budget).strip()
    require(set(value) == set(PROPERTIES), 'UNIT_PROPERTIES')
    value['ExecStart'] = value['ExecStart'].split(' ; start_time=')[0]
    return value


def prepare(root, unit, archive):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    require(unit == 'family-connect-friends-http-candidate.service' or
            re.fullmatch(r'fc-mesh-http-retirement-[a-z0-9-]+\.service', unit), 'UNIT_SCOPE')
    require(digest(read(archive)) == ARCHIVE_SHA256, 'INSTALLED_ARCHIVE_PIN')
    before = observed(unit)
    require(before['KillMode'] == 'mixed' and before['SendSIGKILL'] == 'no' and
            before['TimeoutStopUSec'] == 'infinity' and before['NeedDaemonReload'] == 'no' and
            before['User'] in ('', 'root', '0') and before['Group'] in ('', 'root', '0'), 'INSTALLED_LIFECYCLE')
    require(before['ActiveState'] == 'active' and int(before['MainPID']) > 1 and
            re.fullmatch('[a-f0-9]{32}', before['InvocationID']) and before['Job'] == '', 'ACTIVE_INVOCATION')
    pid = before['MainPID']
    argv = Path('/proc', pid, 'cmdline').read_bytes().split(b'\0')[:-1]
    require(len(argv) >= 5 and argv[1:3] == [b'-I', str(archive).encode()] and
            b'--capture-gate' in argv and before['KillSignal'] == '15', 'ACTUAL_EXECUTION_BINDING')
    gate = Path(os.fsdecode(argv[argv.index(b'--capture-gate') + 1]))
    files = {path: digest(read(path)) for path in (before['FragmentPath'], *before['DropInPaths'].split())}
    require(root.is_absolute() and root == root.resolve() and re.fullmatch(r'[a-zA-Z0-9_./-]+', str(root)) and
            re.fullmatch('[a-z0-9-]+', root.name) and not root.exists() and
            not any(path.is_symlink() for path in root.parents), 'OPERATION_PATH')
    root.mkdir(mode=0o700)
    sync_directory(root.parent)
    plan = dict(schema=1, unit=unit, archive=str(archive), archive_sha256=ARCHIVE_SHA256,
                before=before, files=files, argv_sha256=digest(b'\0'.join(argv)), gate=str(gate),
                boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                process_start=Path('/proc', pid, 'stat').read_text().rsplit(')', 1)[1].split()[19],
                activation_permitted=False)
    save(root / 'plan.json', plan)
    return digest(read(root / 'plan.json'))


def local_stopped(plan, current):
    require(current['ActiveState'] == 'inactive' and current['MainPID'] == '0', 'RETIRED_UNIT_RESTARTED')
    cgroup = CGROUP_ROOT / plan['before']['ControlGroup'].lstrip('/')
    require(not cgroup.exists() or 'populated 0' in (cgroup / 'cgroup.events').read_text(), 'LOCAL_WORKLOAD_REMAINS')
    for process in PROC_ROOT.iterdir():
        if process.name.isdecimal():
            try:
                require(plan['archive'].encode() not in (process / 'cmdline').read_bytes().split(b'\0'), 'DETACHED_ARCHIVE_PROCESS')
            except (FileNotFoundError, ProcessLookupError):
                pass


def pending_inventory(plan):
    return {path.name: digest(read(path)) for path in sorted((Path(plan['gate']) / 'pending').iterdir())}


def retire(root, expected, seconds):
    require(os.geteuid() == 0 and type(seconds) is int and 1 <= seconds <= 120, 'BOUNDED_ROOT_REQUIRED')
    raw = read(root / 'plan.json')
    require(digest(raw) == expected, 'PLAN_PIN')
    plan = json.loads(raw)
    require(plan['activation_permitted'] is False, 'RETIREMENT_ONLY')
    terminal = root / 'local-retired.json'
    deadline_path = root / 'deadline.json'
    if not terminal.exists() and not deadline_path.exists():
        save(deadline_path, dict(plan=expected, expires_at=time.time() + seconds))
    if terminal.exists():
        budget = Budget(time.time() + seconds)
    else:
        deadline = json.loads(read(deadline_path))
        require(deadline['plan'] == expected, 'DEADLINE_OWNER')
        budget = Budget(deadline['expires_at'])
    try:
        return retire_bounded(root, expected, plan, terminal, budget)
    except (ValueError, subprocess.TimeoutExpired) as error:
        save(root / ('refusal-' + str(time.time_ns()) + '.json'),
             dict(plan=expected, cause=str(error) if isinstance(error, ValueError) else 'RETIREMENT_IO_TIMEOUT',
                  stop_repeated=False, forced_kill=False, fence_retained=(root / 'unit-fence.json').exists()))
        raise


def archive_readback(plan, static_close=None):
    if static_close is None:
        raw = read(plan['archive'])
    else:
        from scripts.mesh_static_close import original_read
        raw = original_read(*static_close, plan['archive'])
    require(digest(raw) == plan['archive_sha256'], 'ARCHIVE_CHANGED')


def retire_bounded(root, expected, plan, terminal, budget, *, read_only=False, static_close=None):
    budget.remaining()
    completed = terminal.exists()
    require(not read_only or completed, 'COMPLETED_RETIREMENT_REQUIRED')
    require(static_close is None or (read_only and completed), 'STATIC_REQUIRES_COMPLETED_HTTP')
    marker = root / 'unit-fence.json'
    dropin = SYSTEMD_ROOT / (plan['unit'] + '.d') / ('99-mesh-retirement-' + root.name + '.conf')
    content = ('[Unit]\nConditionPathExists=!' + str(marker) + '\n').encode()
    if completed:
        require(marker.is_file() and dropin.is_file(), 'COMPLETED_FENCE_MISSING')
    if not marker.exists():
        require(observed(plan['unit'], budget) == plan['before'], 'UNIT_CHANGED_BEFORE_FENCE')
        require(all(digest(read(path)) == checksum for path, checksum in plan['files'].items()), 'INSTALLED_BYTES_CHANGED')
        archive_readback(plan, static_close)
        save(marker, dict(plan=expected, boot_persistent=True, manual_python_fenced=False))
    require(json.loads(read(marker))['plan'] == expected, 'FENCE_OWNER')
    if not completed:
        dropin.parent.mkdir(mode=0o755, exist_ok=True)
    require(not dropin.parent.is_symlink(), 'DROPIN_SYMLINK')
    if not completed:
        sync_directory(dropin.parent.parent)
    if not dropin.exists():
        descriptor = os.open(dropin, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        sync_directory(dropin.parent)
    require(read(dropin) == content, 'FENCE_BYTES')
    require(all(digest(read(path)) == checksum for path, checksum in plan['files'].items()), 'INSTALLED_BYTES_CHANGED')
    archive_readback(plan, static_close)
    if not completed:
        command('/usr/bin/systemctl', 'daemon-reload', budget=budget)
    current = observed(plan['unit'], budget)
    budget.remaining()
    require(current['NeedDaemonReload'] == 'no' and str(dropin) in current['DropInPaths'].split(), 'FENCE_NOT_LOADED')
    require(set(current['DropInPaths'].split()) == set(plan['before']['DropInPaths'].split()) | {str(dropin)}, 'DROPIN_CHANGED')
    for field in set(PROPERTIES) - {'DropInPaths', 'NeedDaemonReload', 'MainPID', 'InvocationID',
                                    'ControlGroup', 'ActiveState', 'SubState', 'Job'}:
        require(current[field] == plan['before'][field], 'UNIT_BINDING_CHANGED')
    if completed:
        local_stopped(plan, current)
        result = json.loads(read(terminal))
        require(result['plan'] == expected and result['result'] == 'LOCAL_RETIRED' and
                result['activation_permitted'] is False, 'TERMINAL_OWNER')
        raw_history = read(root / 'pending-inventory.json')
        require(digest(raw_history) == result['pending_inventory_sha256'] and
                pending_inventory(plan) == json.loads(raw_history), 'HISTORY_CHANGED_AFTER_RETIREMENT')
        budget.remaining()
        return result
    intent = root / 'stop-intent.json'
    if not intent.exists():
        require(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == plan['boot'], 'BOOT_CHANGED_BEFORE_STOP')
        require(current['InvocationID'] == plan['before']['InvocationID'] and
                current['MainPID'] == plan['before']['MainPID'] and current['ActiveState'] == 'active', 'INVOCATION_CHANGED')
        require(Path('/proc', current['MainPID'], 'stat').read_text().rsplit(')', 1)[1].split()[19] ==
                plan['process_start'], 'PROCESS_REUSED')
        save(intent, dict(plan=expected, invocation=current['InvocationID'], pid=current['MainPID']))
        command('/usr/bin/systemctl', 'stop', '--no-block', plan['unit'], budget=budget)
        save(root / 'stop-accepted.json', dict(plan=expected))
    elif not (root / 'stop-accepted.json').exists() and current['ActiveState'] == 'active':
        raise ValueError('STOP_DELIVERY_UNKNOWN_READBACK_REQUIRED')
    while True:
        budget.remaining()
        current = observed(plan['unit'], budget)
        budget.remaining()
        if current['ActiveState'] == 'inactive' and current['MainPID'] == '0':
            local_stopped(plan, current)
            result = dict(plan=expected, result='LOCAL_RETIRED', activation_permitted=False,
                          downstream_effects='NOT_ATTESTED', whole_writer_cohort='NOT_ATTESTED',
                          historical_pending='PRESERVED_NOT_SETTLED', unit_fence_persistent=True)
            history = pending_inventory(plan)
            if not (root / 'pending-inventory.json').exists():
                save(root / 'pending-inventory.json', history)
            require(json.loads(read(root / 'pending-inventory.json')) == history,
                    'HISTORY_CHANGED_AFTER_RETIREMENT')
            result['pending_inventory_sha256'] = digest(read(root / 'pending-inventory.json'))
            result['pending_count'] = len(history)
            budget.remaining()
            save(terminal, result)
            return result
        time.sleep(min(.1, budget.remaining()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'retire'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--unit')
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--plan-sha256')
    parser.add_argument('--seconds', type=int, default=30)
    args = parser.parse_args()
    if args.action == 'prepare':
        require(args.unit is not None and args.archive is not None, 'PREPARE_INPUTS')
        print(json.dumps(dict(plan_sha256=prepare(args.root, args.unit, args.archive))))
    else:
        print(json.dumps(retire(args.root, args.plan_sha256, args.seconds)))


if __name__ == '__main__':
    main()
