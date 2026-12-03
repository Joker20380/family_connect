"""Bounded local retirement of an already isolated legacy receiver; no transfer admission."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import time

from control.capture_receiver import pinned
from scripts.mesh_http_retirement import Budget, command, digest, read, require, save, sync_directory
from scripts.mesh_receiver_entrypoint import render
from scripts.mesh_whole_state import RECEIVERS

PROPERTIES = ('LoadState', 'ActiveState', 'SubState', 'MainPID', 'InvocationID', 'ControlGroup',
              'ExecStart', 'FragmentPath', 'DropInPaths', 'NeedDaemonReload', 'Restart',
              'KillMode', 'SendSIGKILL', 'TimeoutStopUSec', 'ProtectControlGroups',
              'NoNewPrivileges', 'User', 'Group', 'Job', 'ReadWritePaths', 'BindPaths',
              'BindReadOnlyPaths', 'ProtectSystem', 'EnvironmentFiles', 'MemoryMax',
              'CPUQuotaPerSecUSec', 'TasksMax', 'ExecStartPre', 'WorkingDirectory')
STATIC = ('ExecStart', 'FragmentPath', 'Restart', 'KillMode', 'SendSIGKILL', 'TimeoutStopUSec',
          'ProtectControlGroups', 'NoNewPrivileges', 'User', 'Group', 'ReadWritePaths',
          'BindPaths', 'BindReadOnlyPaths', 'ProtectSystem', 'EnvironmentFiles', 'MemoryMax',
          'CPUQuotaPerSecUSec', 'TasksMax', 'ExecStartPre', 'WorkingDirectory')
SYSTEMD_ROOT = Path('/etc/systemd/system')
CGROUP_ROOT = Path('/sys/fs/cgroup')


def unit_read(unit, budget):
    raw = command('/usr/bin/systemctl', 'show', '--all', unit, '-p', ','.join(PROPERTIES), budget=budget)
    value = dict(line.split('=', 1) for line in raw.splitlines())
    for property_name in ('EnvironmentFiles', 'ExecStartPre'):
        if property_name not in value:
            value[property_name] = command('/usr/bin/systemctl', 'show', unit, '-p',
                property_name, '--value', budget=budget).strip()
    require(set(value) == set(PROPERTIES), 'LEGACY_UNIT_PROPERTIES_MISSING_' +
            ','.join(sorted(set(PROPERTIES)-set(value))))
    value['ExecStart'] = value['ExecStart'].split(' ; start_time=')[0]
    return value


def process_read(pid):
    root = Path('/proc') / str(pid)
    before = (root/'stat').read_text().rsplit(')', 1)[1].split()
    status = dict(line.split(':', 1) for line in (root/'status').read_text().splitlines())
    result = dict(pid=pid, start=before[19], boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                  ppid=int(before[1]), session=int(before[3]), state=before[0],
                  uid=status['Uid'].split(), gid=status['Gid'].split(),
                  argv_sha256=digest((root/'cmdline').read_bytes()),
                  executable=str((root/'exe').resolve(strict=True)),
                  cgroup=(root/'cgroup').read_text().strip())
    require((root/'stat').read_text().rsplit(')', 1)[1].split()[19] == result['start'], 'PID_REUSED')
    return result


def process_matches(actual, expected):
    keys = ('pid', 'start', 'boot', 'uid', 'gid', 'argv_sha256', 'executable', 'cgroup', 'session', 'ppid')
    require(all(actual[key] == expected[key] for key in keys), 'LEGACY_PROCESS_BINDING_CHANGED')


def group_read(group, budget):
    path = CGROUP_ROOT / group.lstrip('/')
    require(group.startswith('/system.slice/fc-mesh-legacy-') and '..' not in path.parts and
            not path.is_symlink(), 'DEDICATED_LEGACY_DOMAIN_REQUIRED')
    info = path.stat()
    paths = [path/'cgroup.procs', *path.glob('*/**/cgroup.procs')]
    require(len(paths) <= 16, 'LEGACY_DOMAIN_SIZE')
    result = []
    for member in paths:
        budget.remaining()
        members = member.read_text().split()
        require(len(members) <= 64, 'LEGACY_PROCESS_COUNT')
        for value in members:
            try:
                result.append(process_read(int(value)))
            except (FileNotFoundError, ProcessLookupError):
                continue
    budget.remaining()
    return dict(identity=[info.st_dev, info.st_ino], events=(path/'cgroup.events').read_text(),
                processes=result)


def admission_read(plan):
    raw = read(plan['entrypoint_plan']['path'])
    require(digest(raw) == plan['entrypoint_plan']['sha256'], 'ENTRYPOINT_PLAN_CHANGED')
    entry = json.loads(raw)
    require(entry['participant'] == plan['participant'] and
            (entry['native']['sha256'], entry['paid']['sha256']) == RECEIVERS[plan['participant']],
            'LEGACY_RECEIVER_PINS')
    require(read(entry['entrypoint']) == render(entry), 'MANDATORY_ENTRYPOINT_CHANGED')
    for role in ('native', 'paid', 'launcher', 'binding', 'policy', 'python'):
        with ExitStack() as stack:
            pinned(stack, entry[role]['path'], entry[role]['sha256'], 32 * 1024 * 1024)
    policy = json.loads(read(entry['policy']['path']))
    closed_path = Path(policy['capture_gate'])/'receiver-closed.json'
    closed_raw = read(closed_path)
    closed = json.loads(closed_raw)
    require(closed['operation'] == plan['operation'] and closed['manifest_sha256'] == plan['manifest_sha256']
            and closed['policy_sha256'] == entry['policy']['sha256'] and
            closed['generation'] == policy['generation'], 'DURABLE_CLOSE_BINDING')
    return dict(entrypoint_sha256=digest(read(entry['entrypoint'])), closed_sha256=digest(closed_raw),
                closed_path=str(closed_path), generation=policy['generation'])


def load_plan(path, expected, *, expired=False):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    raw = read(path)
    require(digest(raw) == expected, 'LEGACY_PLAN_PIN')
    plan = json.loads(raw)
    require(set(plan) == {'schema', 'operation', 'participant', 'manifest_sha256', 'source_sha256',
                         'entrypoint_plan', 'unit', 'processes', 'expires_at', 'term_after',
                         'termination'}, 'LEGACY_PLAN_FIELDS')
    require(plan['schema'] == 'fc-mesh-legacy-local-plan-v1' and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and plan['participant'] in RECEIVERS and
            re.fullmatch('[a-f0-9]{64}', plan['manifest_sha256']) and
            plan['source_sha256'] == digest(Path(__file__).read_bytes()), 'LEGACY_PLAN_BINDING')
    require(re.fullmatch(r'fc-mesh-legacy-[a-z0-9-]+\.service', plan['unit']), 'DEDICATED_UNIT_ONLY')
    require(type(plan['expires_at']) is int and type(plan['term_after']) is int and
            plan['term_after'] <= plan['expires_at'] and
            (expired or 0 < plan['expires_at'] - time.time() <= 600), 'LEGACY_ABSOLUTE_DEADLINE')
    require(plan['termination'] in ('wait-only', 'qualified-stdin-sigterm'), 'LEGACY_TERMINATION_MODE')
    require(isinstance(plan['processes'], list) and 0 < len(plan['processes']) <= 64,
            'NONEMPTY_KNOWN_COHORT_REQUIRED')
    return plan


def fence_bytes(closed_path):
    require(re.fullmatch(r'/[a-zA-Z0-9_./-]+', closed_path), 'CONDITION_PATH')
    return ('[Unit]\nRefuseManualStart=yes\nConditionPathExists=!' + closed_path + '\n').encode()


def unit_file(path):
    raw = read(path)
    info = Path(path).stat()
    return dict(sha256=digest(raw), uid=info.st_uid, gid=info.st_gid, mode=info.st_mode,
                nlink=info.st_nlink, size=info.st_size)


def prepare(root, plan_path, expected):
    plan = load_plan(plan_path, expected)
    budget = Budget(plan['expires_at'])
    admission = admission_read(plan)
    if root.exists():
        require(digest(read(root/'plan.json')) == expected, 'PREPARE_REPEAT_PLAN_CHANGED')
        result = json.loads(read(root/'prepared.json'))
        require(result['admission'] == admission, 'PREPARE_REPEAT_FENCE_CHANGED')
        budget.remaining()
        return result
    before = unit_read(plan['unit'], budget)
    require(before['ActiveState'] == 'active' and int(before['MainPID']) > 1 and before['Job'] == '' and
            before['NeedDaemonReload'] == 'no' and before['Restart'] == 'no' and
            before['ProtectControlGroups'] == 'yes' and before['NoNewPrivileges'] == 'yes' and
            before['SendSIGKILL'] == 'no' and before['KillMode'] in ('mixed', 'control-group'),
            'LEGACY_DOMAIN_LIFECYCLE')
    group = group_read(before['ControlGroup'], budget)
    actual = {value['pid']: value for value in group['processes']}
    expected_processes = {value['pid']: value for value in plan['processes']}
    require(len(expected_processes) == len(plan['processes']) and set(actual) == set(expected_processes),
            'SHARED_OR_UNCLASSIFIED_DOMAIN')
    for pid, value in actual.items():
        process_matches(value, expected_processes[pid])
    require(int(before['MainPID']) in actual and os.getpid() not in actual, 'LEGACY_MAIN_BINDING')
    entry = json.loads(read(plan['entrypoint_plan']['path']))
    main = actual[int(before['MainPID'])]
    argv = (Path('/proc')/str(main['pid'])/'cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
    require(len(argv) == 3 and argv[1] in (entry['entrypoint'], entry['native']['path']) and
            argv[2] == 'register' and str(Path(argv[0]).resolve()) == entry['python']['path'] and
            main['executable'] == entry['python']['path'] and main['uid'] == main['gid'] == ['0']*4,
            'EXACT_LEGACY_REGISTER_REQUIRED')
    require(all(value['pid'] == int(before['MainPID']) or value['ppid'] in actual
                for value in actual.values()), 'UNPROVEN_LEGACY_ORIGIN')
    require(root.is_absolute() and not any(member.is_symlink() for member in root.parents), 'RETIREMENT_ROOT')
    files = {path: unit_file(path) for path in [before['FragmentPath'], *before['DropInPaths'].split()]}
    root.mkdir(mode=0o700)
    with (root/'plan.json').open('xb') as output:
        os.chmod(root/'plan.json', 0o600)
        output.write(read(plan_path)); output.flush(); os.fsync(output.fileno())
    sync_directory(root)
    save(root/'prepared.json', dict(plan_sha256=expected, admission=admission, unit=before, group=group,
                                   unit_files=files, observed_at=time.time(), result='PREPARED',
                                   activation_permitted=False))
    budget.remaining()
    return json.loads(read(root/'prepared.json'))


def fence_check(plan, prepared, budget):
    require(admission_read(plan) == prepared['admission'], 'ADMISSION_FENCE_CHANGED')
    path = SYSTEMD_ROOT/(plan['unit']+'.d')/'90-legacy-retirement.conf'
    require(read(path) == fence_bytes(prepared['admission']['closed_path']), 'LEGACY_BOOT_FENCE_LOST')
    unit = unit_read(plan['unit'], budget)
    require(set(unit['DropInPaths'].split()) == set(prepared['unit']['DropInPaths'].split()) | {str(path)} and
            all(unit_file(name) == checksum for name, checksum in prepared['unit_files'].items()),
            'LEGACY_UNIT_FILES_CHANGED')
    require(unit['NeedDaemonReload'] == 'no' and str(path) in unit['DropInPaths'].split() and
            all(unit[key] == prepared['unit'][key] for key in STATIC), 'LEGACY_EFFECTIVE_BINDINGS_CHANGED')
    return unit


def observe(root, expected):
    require(digest(read(root/'plan.json')) == expected, 'LEGACY_STORED_PLAN_PIN')
    plan = load_plan(root/'plan.json', expected, expired=True)
    prepared = json.loads(read(root/'prepared.json'))
    budget = Budget(plan['expires_at'])
    unit = fence_check(plan, prepared, budget)
    group_path = CGROUP_ROOT/prepared['unit']['ControlGroup'].lstrip('/')
    require(unit['MainPID'] == '0' and unit['ActiveState'] in ('inactive', 'failed') and unit['Job'] == '',
            'LEGACY_LOCAL_WORKLOAD_REMAINS')
    require(not group_path.exists() or 'populated 0' in (group_path/'cgroup.events').read_text(),
            'LEGACY_DESCENDANTS_REMAIN')
    for process in plan['processes']:
        try:
            current = process_read(process['pid'])
        except (FileNotFoundError, ProcessLookupError):
            continue
        require(current['boot'] != process['boot'] or current['start'] != process['start'],
                'LEGACY_PROCESS_ESCAPED_DOMAIN')
    budget.remaining()
    result = dict(schema='fc-mesh-legacy-local-retirement-v1', operation=plan['operation'],
                  participant=plan['participant'], manifest_sha256=plan['manifest_sha256'],
                  source_sha256=plan['source_sha256'], plan_sha256=expected,
                  result='RETIRING', local_workloads='QUIESCENT', downstream_effects='NOT_ATTESTED',
                  historical_outcomes='PRESERVED_UNKNOWN', activation_permitted=False,
                  unit=plan['unit'], admission=prepared['admission'], expires_at=plan['expires_at'])
    if (root/'local-quiescent.json').exists():
        require(json.loads(read(root/'local-quiescent.json')) == result, 'LOCAL_TERMINAL_CHANGED')
    return result


def retire(root, expected):
    plan = load_plan(root/'plan.json', expected)
    budget = Budget(plan['expires_at'])
    descriptor = os.open(root/'controller.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prepared = json.loads(read(root/'prepared.json'))
        require(prepared['plan_sha256'] == expected, 'PREPARED_PLAN_BINDING')
        if (root/'local-quiescent.json').exists():
            return observe(root, expected)
        require(admission_read(plan) == prepared['admission'], 'ADMISSION_FENCE_CHANGED')
        fence = SYSTEMD_ROOT/(plan['unit']+'.d')/'90-legacy-retirement.conf'
        intended = fence_bytes(prepared['admission']['closed_path'])
        before = unit_read(plan['unit'], budget)
        require(all(before[key] == prepared['unit'][key] for key in STATIC) and
                all(unit_file(name) == binding for name, binding in prepared['unit_files'].items()) and
                set(before['DropInPaths'].split()) <= set(prepared['unit']['DropInPaths'].split()) | {str(fence)} and
                before['InvocationID'] in ('', prepared['unit']['InvocationID']), 'FENCE_PRESTATE_CHANGED')
        require(before['NeedDaemonReload'] == 'no' or fence.exists() and read(fence) == intended,
                'FENCE_UNLOADED_PRESTATE')
        if not (root/'fence-intent.json').exists():
            save(root/'fence-intent.json', dict(path=str(fence), sha256=digest(intended)))
        else:
            require(json.loads(read(root/'fence-intent.json')) == dict(path=str(fence), sha256=digest(intended)),
                    'FENCE_INTENT_CHANGED')
        if not fence.exists():
            require(not (root/'fenced.json').exists(), 'PERSISTENT_FENCE_REMOVED')
            fence.parent.mkdir(mode=0o755, exist_ok=True)
            output = os.open(fence, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o644)
            with os.fdopen(output, 'wb') as stream:
                stream.write(intended); stream.flush(); os.fsync(stream.fileno())
            sync_directory(fence.parent)
        require(read(fence) == intended, 'FENCE_BYTES_CHANGED')
        if not (root/'fenced.json').exists():
            command('/usr/bin/systemctl', 'daemon-reload', budget=budget)
            fence_check(plan, prepared, budget)
            save(root/'fenced.json', dict(at=time.time(), sha256=digest(intended)))
        while True:
            unit = fence_check(plan, prepared, budget)
            if unit['MainPID'] == '0':
                require(unit['InvocationID'] in ('', prepared['unit']['InvocationID']),
                        'LEGACY_INVOCATION_CHANGED')
                group_path = CGROUP_ROOT/prepared['unit']['ControlGroup'].lstrip('/')
                if (unit['ActiveState'] not in ('inactive', 'failed') or unit['Job'] != '' or
                        group_path.exists() and 'populated 0' not in (group_path/'cgroup.events').read_text()):
                    time.sleep(min(.05, budget.remaining()))
                    continue
                result = observe(root, expected)
                budget.remaining()
                save(root/'local-quiescent.json', result)
                budget.remaining()
                return result
            require(unit['InvocationID'] == prepared['unit']['InvocationID'] and
                    unit['ControlGroup'] == prepared['unit']['ControlGroup'] and
                    unit['MainPID'] == prepared['unit']['MainPID'], 'LEGACY_INVOCATION_CHANGED')
            try:
                group = group_read(unit['ControlGroup'], budget)
            except FileNotFoundError:
                current = unit_read(plan['unit'], budget)
                require(current['MainPID'] == '0' and current['InvocationID'] in
                        ('', prepared['unit']['InvocationID']), 'LIVE_DOMAIN_DISAPPEARED')
                continue
            require(group['identity'] == prepared['group']['identity'], 'LEGACY_CGROUP_REPLACED')
            if plan['termination'] == 'qualified-stdin-sigterm' and time.time() >= plan['term_after']:
                require(len(plan['processes']) == 1 and len(group['processes']) == 1,
                        'STDIN_TERMINATION_REQUIRES_SINGLE_QUALIFIED_PROCESS')
                target = plan['processes'][0]
                process_matches(group['processes'][0], target)
                require(target['executable'] == json.loads(read(plan['entrypoint_plan']['path']))['python']['path'],
                        'STDIN_INTERPRETER_BINDING')
                if not (root/'signal-intent.json').exists():
                    with ExitStack() as stack:
                        handle = os.pidfd_open(target['pid'])
                        stack.callback(os.close, handle)
                        process_matches(process_read(target['pid']), target)
                        require(not select.select([handle], [], [], 0)[0], 'LEGACY_ALREADY_EXITED')
                        save(root/'signal-intent.json', dict(process=target, signal='SIGTERM', at=time.time()))
                        budget.remaining()
                        signal.pidfd_send_signal(handle, signal.SIGTERM)
                        save(root/'signal-sent.json', dict(at=time.time(), process=target))
                elif not (root/'signal-sent.json').exists():
                    raise ValueError('SIGNAL_DELIVERY_UNKNOWN_READBACK_REQUIRED')
            time.sleep(min(.05, budget.remaining()))
    except Exception as error:
        name = 'refusal-' + str(time.time_ns()) + '.json'
        save(root/name, dict(result='REFUSED', reason=str(error), observed_at=time.time(),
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
              retire(args.root, args.plan_sha256) if args.action == 'retire' else
              observe(args.root, args.plan_sha256))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
