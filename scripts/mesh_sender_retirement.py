"""Fence the two installed RU sender units and wait for their entire cgroups; not full closure."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

from scripts.mesh_http_retirement import Budget, command, digest, read, require, save, sync_directory
from scripts.mesh_receiver_retirement import process_read
from scripts import mesh_static_close as static

SERVICES = ('family-connect-chat-sync.service', 'family-connect-paid-reconcile.service')
TIMERS = tuple(unit.removesuffix('.service') + '.timer' for unit in SERVICES)
UNITS = SERVICES + TIMERS
SYSTEMD_ROOT = Path('/etc/systemd/system')
CGROUP_ROOT = Path('/sys/fs/cgroup')
BOOT = Path('/proc/sys/kernel/random/boot_id')
PROPERTIES = ('LoadState', 'ActiveState', 'SubState', 'FragmentPath', 'DropInPaths',
              'NeedDaemonReload', 'MainPID', 'InvocationID', 'ControlGroup', 'Job',
              'RefuseManualStart', 'ExecStart', 'ExecStartPre', 'User', 'Group', 'KillMode',
              'TimeoutStopUSec', 'SendSIGKILL', 'Restart', 'EnvironmentFiles', 'WorkingDirectory',
              'BindPaths', 'BindReadOnlyPaths', 'ReadWritePaths', 'Triggers', 'Conditions',
              'ProtectControlGroups', 'NoNewPrivileges')
DYNAMIC = {'ActiveState', 'SubState', 'MainPID', 'InvocationID', 'ControlGroup', 'Job',
           'DropInPaths', 'NeedDaemonReload', 'RefuseManualStart', 'Conditions'}
LAUNCHERS = ('friends-access/chat-sync.py', static.LEGACY_PAID)
INPUT_CONTRACT = Path(__file__).resolve().parents[1]/'deploy/friends/restricted/ru-sender-inputs.json'
INPUT_CONTRACT_SHA256 = '023ad5e6fbdc06baa1bad6f01ce6052a8e4304697e57c42477202dfa64c38db2'
CONFIG_NAMES = ('chat-node.json', 'chat-publishers.json', 'chat-support.json',
                'chat-known-hosts', 'chat-sync-key')


def dependencies():
    return {name: digest(Path(__file__).with_name(name).read_bytes()) for name in
            ('mesh_static_close.py', 'mesh_http_retirement.py', 'mesh_receiver_retirement.py')}


def launch_arguments():
    interpreter = str(static.BASE/'friends-access/venv/bin/python')
    return {SERVICES[0]: [interpreter, '-B', str(static.BASE/LAUNCHERS[0])],
            SERVICES[1]: [interpreter, '-I', str(static.BASE/LAUNCHERS[1]), '--registry',
                          str(static.BASE/'friends-access/access.db'), '--commands',
                          str(static.BASE/'private-paid-transport-v2/commands.private.json')]}


def runtime_read():
    raw = INPUT_CONTRACT.read_bytes()
    require(digest(raw) == INPUT_CONTRACT_SHA256, 'SENDER_RUNTIME_CONTRACT_PIN')
    contract = json.loads(raw)
    require(set(contract) == {'schema', 'participant', 'imports', 'interpreters', 'commands'} and
            contract['schema'] == 'fc-mesh-installed-sender-inputs-v1' and contract['participant'] == 'RU',
            'SENDER_RUNTIME_CONTRACT')
    values = {}
    bindings = [*contract['imports'].values(), contract['commands']]
    for spelling, interpreter in contract['interpreters'].items():
        require(str(Path(spelling).resolve(strict=True)) == interpreter['link'] ==
                interpreter['binding']['path'], 'SENDER_INTERPRETER_LINK_CHANGED')
        bindings.append(interpreter['binding'])
    for binding in bindings:
        require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'}, 'SENDER_RUNTIME_FIELDS')
        path = Path(binding['path'])
        value = runtime_file_read(path)
        require(value == binding, 'INSTALLED_SENDER_RUNTIME_CHANGED')
        values[str(path)] = value
    configs = {}
    for name in CONFIG_NAMES:
        path = static.BASE/'friends-access'/name
        configs[name] = (dict(sha256=digest(read(path)), **static.metadata(path.lstat()))
                         if path.exists() or path.is_symlink() else None)
    return dict(contract_sha256=digest(raw), bindings=values, configs=configs)


def runtime_file_read(path):
    require(path.is_absolute() and not any(item.is_symlink() for item in (path, *path.parents)),
            'SENDER_RUNTIME_PATH')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_uid == 0 and not before.st_mode & 0o022 and
                before.st_nlink == 1 and before.st_size <= 64 * 1024 * 1024, 'SENDER_RUNTIME_METADATA')
        checksum = hashlib.sha256()
        size = 0
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            require(size <= 64 * 1024 * 1024, 'SENDER_RUNTIME_SIZE')
            checksum.update(chunk)
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
                                  value.st_ctime_ns, value.st_uid, value.st_gid, value.st_mode,
                                  value.st_nlink)
        require(identity(before) == identity(os.fstat(stream.fileno())) == identity(path.lstat()),
                'SENDER_RUNTIME_CHANGED_DURING_READ')
    return dict(path=str(path), sha256=checksum.hexdigest(), **static.metadata(before))


def unit_read(unit, budget):
    raw = command('/usr/bin/systemctl', 'show', '--all', unit, '-p', ','.join(PROPERTIES), budget=budget)
    values = dict(line.split('=', 1) for line in raw.splitlines())
    require(values.get('LoadState') == 'loaded' and values.get('NeedDaemonReload') == 'no',
            'SENDER_UNIT_NOT_LOADED')
    require(set(values) <= set(PROPERTIES), 'SENDER_UNIT_PROPERTIES')
    values = {key: values.get(key, '') for key in PROPERTIES}
    object_name = ''.join(character if character.isascii() and character.isalnum() else
                          '_'+format(ord(character), '02x') for character in unit)
    conditions = json.loads(command('/usr/bin/busctl', '--json=short', 'get-property',
        'org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/'+object_name,
        'org.freedesktop.systemd1.Unit', 'Conditions', budget=budget))
    require(conditions['type'] == 'a(sbbsi)' and all(len(item) == 5 for item in conditions['data']),
            'SENDER_CONDITIONS_READBACK')
    values['Conditions'] = [item[:4] for item in conditions['data']]
    if unit in SERVICES:
        launch = json.loads(command('/usr/bin/busctl', '--json=short', 'get-property',
            'org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/'+object_name,
            'org.freedesktop.systemd1.Service', 'ExecStart', budget=budget))
        require(launch['type'] == 'a(sasbttttuii)' and len(launch['data']) == 1 and
                len(launch['data'][0]) == 10, 'SENDER_EXECSTART_READBACK')
        values['ExecStart'] = launch['data'][0][:3]
    return values


def profile(value):
    return {key: item for key, item in value.items() if key not in DYNAMIC}


def group_read(unit, budget):
    path = CGROUP_ROOT / 'system.slice' / unit
    if not path.exists():
        return dict(identity=None, populated=False, processes=[])
    require(not path.is_symlink() and path.is_dir(), 'SENDER_CGROUP_PATH')
    before = path.stat()
    members = [path/'cgroup.procs', *path.glob('*/**/cgroup.procs')]
    require(len(members) <= 64, 'SENDER_CGROUP_COUNT')
    processes = {}
    for member in members:
        budget.remaining()
        require(not member.is_symlink() and not any(parent.is_symlink() for parent in member.parents),
                'SENDER_CGROUP_SYMLINK')
        identifiers = member.read_text().split()
        require(len(identifiers) <= 128, 'SENDER_PROCESS_COUNT')
        for identifier in identifiers:
            try:
                current = process_read(int(identifier))
            except (FileNotFoundError, ProcessLookupError):
                continue
            processes[current['pid']] = current
    events = dict(line.split() for line in (path/'cgroup.events').read_text().splitlines())
    after = path.stat()
    require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino), 'SENDER_CGROUP_REPLACED')
    return dict(identity=[before.st_dev, before.st_ino], populated=events['populated'] == '1',
                processes=list(processes.values()))


def source_read():
    values = {}
    for name in LAUNCHERS:
        binding = dict(path=str(static.BASE/name), sha256=static.SOURCES[name],
                       before=static.LEGACY_METADATA, after=static.CLOSED_METADATA)
        raw = static.file_read(binding) if name == static.LEGACY_PAID else read(binding['path'])
        require(digest(raw) == binding['sha256'], 'INSTALLED_SENDER_GENERATION_CHANGED')
        values[name] = dict(sha256=digest(raw), metadata=static.metadata(Path(binding['path']).lstat()))
    return values


def scope(root):
    require(root.is_absolute() and root.resolve() == root and
            re.fullmatch(r'/[a-zA-Z0-9_./-]+', str(root)) and static.BASE not in (root, *root.parents),
            'SENDER_OPERATION_ROOT')
    for parent in (root, *root.parents):
        if parent.exists():
            info = parent.lstat()
            require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
                    'SENDER_OPERATION_PARENT')


@contextmanager
def controller(root):
    descriptor = os.open(root/'controller.lock', os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def prepare(root, operation, manifest, expires_at):
    require(os.geteuid() == 0 and re.fullmatch('[a-z0-9-]{8,100}', operation) and
            re.fullmatch('[a-f0-9]{64}', manifest), 'SENDER_SCOPE')
    require(type(expires_at) is int and 0 < expires_at-time.time() <= 600, 'SENDER_DEADLINE')
    scope(root)
    budget = Budget(expires_at)
    intent = dict(schema='fc-mesh-sender-units-plan-v1', operation=operation, participant='RU',
                  manifest_sha256=manifest, source_sha256=digest(Path(__file__).read_bytes()),
                  expires_at=expires_at, boot=BOOT.read_text().strip(), dependencies=dependencies())
    if not root.exists():
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
    if not (root/'controller.lock').exists():
        save(root/'controller.lock', intent)
    require(json.loads(read(root/'controller.lock')) == intent, 'SENDER_PREPARE_OWNER')
    with controller(root):
        if (root/'plan.json').exists():
            plan = json.loads(read(root/'plan.json'))
            require(plan['intent'] == intent, 'SENDER_PREPARE_REPEAT')
            result = dict(plan_sha256=digest(read(root/'plan.json')), activation_permitted=False)
            budget.remaining()
            return result
        sources = source_read()
        runtime = runtime_read()
        units = {unit: unit_read(unit, budget) for unit in UNITS}
        files = {}
        for unit, value in units.items():
            scope(SYSTEMD_ROOT/(unit+'.d'))
            require(value['RefuseManualStart'] == 'no', 'SENDER_PREEXISTING_FENCE')
            paths = [value['FragmentPath'], *value['DropInPaths'].split()]
            require(paths[0] == str(SYSTEMD_ROOT/unit), 'SENDER_FRAGMENT_PATH')
            for name in paths:
                files[name] = digest(read(name))
        for unit, arguments in launch_arguments().items():
            require(units[unit]['ExecStart'] == [arguments[0], arguments, False] and
                    units[unit]['KillMode'] == 'control-group', 'SENDER_EXECUTION_PROFILE')
        for timer, service in zip(TIMERS, SERVICES):
            require(units[timer]['Triggers'].split() == [service], 'SENDER_TIMER_TARGET')
        groups = {unit: group_read(unit, budget) for unit in SERVICES}
        require(source_read() == sources and runtime_read() == runtime and
                all(digest(read(name)) == pin for name, pin in files.items()),
                'SENDER_PREPARE_INPUT_CHANGED')
        plan = dict(intent=intent, units=units, files=files, sources=sources, groups=groups, runtime=runtime)
        budget.remaining()
        save(root/'plan.json', plan)
        result = dict(plan_sha256=digest(read(root/'plan.json')), activation_permitted=False)
        budget.remaining()
        return result


def load(root, expected):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    scope(root)
    raw = read(root/'plan.json')
    require(digest(raw) == expected, 'SENDER_PLAN_PIN')
    plan = json.loads(raw)
    intent = plan['intent']
    require(intent['schema'] == 'fc-mesh-sender-units-plan-v1' and intent['participant'] == 'RU' and
            intent['source_sha256'] == digest(Path(__file__).read_bytes()) and
            intent['dependencies'] == dependencies() and
            intent['boot'] == BOOT.read_text().strip() and set(plan['units']) == set(UNITS) and
            json.loads(read(root/'controller.lock')) == intent, 'SENDER_PLAN_BINDING')
    budget = Budget(intent['expires_at'])
    budget.remaining()
    return plan, budget


def fence_path(unit, plan):
    return SYSTEMD_ROOT/(unit+'.d')/('99-mesh-sender-'+plan['intent']['operation']+'.conf')


def fence_bytes(root):
    return ('[Unit]\nRefuseManualStart=yes\nConditionPathExists=!'+str(root/'closed.json')+'\n').encode()


def inputs_read(plan):
    require(all(digest(read(name)) == pin for name, pin in plan['files'].items()), 'SENDER_UNIT_INPUT_CHANGED')
    require(runtime_read() == plan['runtime'], 'SENDER_RUNTIME_INPUT_CHANGED')


def fences_read(root, expected, plan, budget):
    require(json.loads(read(root/'closed.json')) == dict(plan_sha256=expected), 'SENDER_CLOSE_OWNER')
    inputs_read(plan)
    units = {}
    for unit in UNITS:
        path = fence_path(unit, plan)
        scope(path.parent)
        require(read(path) == fence_bytes(root), 'SENDER_PERSISTENT_FENCE_CHANGED')
        current = unit_read(unit, budget)
        before = plan['units'][unit]
        require(profile(current) == profile(before) and current['RefuseManualStart'] == 'yes' and
                set(current['DropInPaths'].split()) == set(before['DropInPaths'].split()) | {str(path)} and
                sorted(current['Conditions']) == sorted(before['Conditions'] +
                    [['ConditionPathExists', False, True, str(root/'closed.json')]]),
                'SENDER_EFFECTIVE_FENCE_CHANGED')
        units[unit] = current
    return units


def fence(root, expected):
    plan, budget = load(root, expected)
    with controller(root):
        if (root/'units-fenced.json').exists():
            fences_read(root, expected, plan, budget)
            result = json.loads(read(root/'units-fenced.json'))
            budget.remaining()
            return result
        inputs_read(plan)
        if not (root/'closed.json').exists():
            require(source_read() == plan['sources'], 'SENDER_SOURCE_CHANGED_BEFORE_FENCE')
            save(root/'closed.json', dict(plan_sha256=expected))
        require(json.loads(read(root/'closed.json')) == dict(plan_sha256=expected), 'SENDER_CLOSE_OWNER')
        for unit in UNITS:
            path = fence_path(unit, plan)
            path.parent.mkdir(mode=0o755, exist_ok=True)
            scope(path.parent)
            if not path.exists():
                static.store_bytes(path, fence_bytes(root))
            require(read(path) == fence_bytes(root), 'SENDER_FENCE_CONFLICT')
        command('/usr/bin/systemctl', 'daemon-reload', budget=budget)
        fences_read(root, expected, plan, budget)
        for timer in TIMERS:
            command('/usr/bin/systemctl', 'stop', '--no-block', timer, budget=budget)
        units = fences_read(root, expected, plan, budget)
        result = dict(plan_sha256=expected, observed_at=time.time(), units=units,
                      sender_signals_sent=False, activation_permitted=False)
        save(root/'units-fenced.json', result)
        budget.remaining()
        return result


def observe(root, expected):
    plan, budget = load(root, expected)
    require((root/'units-fenced.json').exists(), 'SENDER_FENCE_NOT_COMPLETE')
    units = fences_read(root, expected, plan, budget)
    groups = {unit: group_read(unit, budget) for unit in SERVICES}
    for unit, group in groups.items():
        for process in group['processes']:
            require(process['cgroup'].startswith('0::/system.slice/'+unit) and
                    process['cgroup'].splitlines()[0].removeprefix('0::').split('/')[2] == unit,
                    'SENDER_PROCESS_ESCAPED')
        for original in plan['groups'][unit]['processes']:
            try:
                current = process_read(original['pid'])
            except (FileNotFoundError, ProcessLookupError):
                continue
            if current['start'] == original['start'] and current['state'] != 'Z':
                require(current['cgroup'] == original['cgroup'], 'SENDER_PROCESS_ESCAPED')
    outstanding = [unit for unit in UNITS if units[unit]['ActiveState'] not in ('inactive', 'failed') or
                   units[unit]['MainPID'] not in ('', '0') or units[unit]['Job'] not in ('', '[0 /]')]
    outstanding += [unit for unit, group in groups.items() if group['populated'] or group['processes']]
    final = fences_read(root, expected, plan, budget)
    changed = [unit for unit in UNITS if final[unit] != units[unit]]
    outstanding += changed
    result = dict(schema='fc-mesh-sender-units-retirement-v1', operation=plan['intent']['operation'],
                  participant='RU', manifest_sha256=plan['intent']['manifest_sha256'],
                  source_sha256=plan['intent']['source_sha256'], plan_sha256=expected,
                  expires_at=plan['intent']['expires_at'], observed_at=time.time(),
                  result='RETIRING' if outstanding else 'SENDER_UNITS_QUIESCENT', units=units, groups=groups,
                  outstanding_units=sorted(set(outstanding)), changing_units=changed, sender_signals_sent=False,
                  manual_paths='NOT_ATTESTED', downstream_effects='NOT_ATTESTED',
                  history='PRESERVED_NOT_REPLAYED', activation_permitted=False)
    if (root/'quiescent.json').exists():
        require(not outstanding, 'SENDER_COMPLETED_REPOPULATED')
    budget.remaining()
    return result


def settle(root, expected):
    plan, budget = load(root, expected)
    with controller(root):
        if (root/'quiescent.json').exists():
            observe(root, expected)
            result = json.loads(read(root/'quiescent.json'))
            require(result['plan_sha256'] == expected and result['result'] == 'SENDER_UNITS_QUIESCENT',
                    'SENDER_TERMINAL_OWNER')
            budget.remaining()
            return result
        while True:
            result = observe(root, expected)
            save(root/('observation-'+str(time.time_ns())+'.json'), result)
            if result['result'] == 'SENDER_UNITS_QUIESCENT':
                budget.remaining()
                save(root/'quiescent.json', result)
                budget.remaining()
                return result
            time.sleep(min(.25, budget.remaining()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'fence', 'settle', 'observe'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--operation')
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--expires-at', type=int)
    parser.add_argument('--plan-sha256')
    args = parser.parse_args()
    if args.action == 'prepare':
        result = prepare(args.root, args.operation, args.manifest_sha256, args.expires_at)
    else:
        result = {'fence': fence, 'settle': settle, 'observe': observe}[args.action](args.root, args.plan_sha256)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
