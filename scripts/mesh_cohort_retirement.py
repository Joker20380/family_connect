"""Finite configured renewal/directory admissions; never a global root-launch audit.

The immutable operation plan contains steps.cohort with participant, source_sha256,
runtime (path/sha256/uid/gid/mode bindings), files (the same plus kind), units
(systemd readbacks), processes (process_read bindings), and renewal (RenewalState
bindings). kind is python or config. Runtime modules are never replaced. Config
originals remain available for independent read-only reconciliation; canonical
configs become deliberately invalid, permanent admission tombstones.
"""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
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

from control.capture_renewal import RenewalState, unique
from scripts.mesh_http_retirement import Budget, command, digest, read, require, save, sync_directory
from scripts.mesh_receiver_retirement import process_read, process_matches
from scripts.mesh_sender_retirement import runtime_file_read, unit_read as sender_unit_read, profile
from scripts.mesh_static_close import store_bytes

MACHINE = Path('/etc/machine-id')
BOOT = Path('/proc/sys/kernel/random/boot_id')
PROC = Path('/proc')
CGROUP = Path('/sys/fs/cgroup')
SYSTEMD = Path('/etc/systemd/system')
SCHEMA = 'fc-mesh-transfer-operation-v1'
STEP = 'cohort'
SCOPE = (Path('/var/lib/fc-profile-control'),)
UNIT_NAMES = {'family-connect-restricted-directory-sync.service',
              'family-connect-restricted-directory-sync.timer',
              'family-connect-credential-renewal.service',
              'family-connect-credential-renewal.timer'}
FILE_KEYS = {'path', 'sha256', 'uid', 'gid', 'mode'}


def unit_read(name, budget):
    value = sender_unit_read(name, budget)
    if name.endswith('.service'):
        object_name = ''.join(character if character.isascii() and character.isalnum() else
                              '_'+format(ord(character), '02x') for character in name)
        for field in ('ExecStart', 'ExecStartPre'):
            raw = json.loads(command('/usr/bin/busctl', '--json=short', 'get-property',
                'org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/'+object_name,
                'org.freedesktop.systemd1.Service', field, budget=budget))
            require(raw['type'] == 'a(sasbttttuii)' and isinstance(raw['data'], list) and
                    len(raw['data']) <= 32 and (field != 'ExecStart' or len(raw['data']) == 1) and
                    all(isinstance(item, list) and len(item) == 10 and
                        isinstance(item[0], str) and item[0].startswith('/') and
                        isinstance(item[1], list) and item[1] and
                        all(isinstance(argument, str) for argument in item[1]) and type(item[2]) is bool
                        for item in raw['data']), 'COHORT_EXECUTION_PROFILE')
            value[field] = [item[:3] for item in raw['data']]
    budget.remaining()
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def parsed(path):
    return json.loads(read(path), object_pairs_hook=unique)


def secure_directory(path):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve() and '..' not in path.parts and
            re.fullmatch('/[a-zA-Z0-9_./-]+', str(path)),
            'COHORT_DIRECTORY_PATH')
    for parent in (path, *path.parents):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
                'COHORT_DIRECTORY_OWNER')
    return path


def load(root, expected, step=STEP, *, plan_path=None, history=False):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    root = secure_directory(root)
    path = Path(plan_path) if plan_path is not None else root/'plan.json'
    raw = read(path)
    require(digest(raw) == expected, 'OPERATION_PLAN_PIN')
    plan = json.loads(raw, object_pairs_hook=unique)
    require(plan['schema'] == SCHEMA and re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and
            all(re.fullmatch('[a-f0-9]{64}', plan[name]) for name in ('manifest_sha256', 'source_sha256')),
            'OPERATION_SCHEMA')
    require(type(plan['expires_at']) is int and (history or 0 < plan['expires_at']-time.time() <= 600),
            'OPERATION_ABSOLUTE_DEADLINE')
    config = plan['steps'][step]
    module = 'mesh_cohort_retirement.py' if step == STEP else 'mesh_closure_proof.py'
    require(config['source_sha256'] == digest(Path(__file__).with_name(module).read_bytes()),
            'OPERATION_STEP_SOURCE')
    require(plan['source_sha256'] == config['source_sha256'], 'OPERATION_COMPONENT_SOURCE')
    if not history:
        participant = config.get('participant', {'cohort': 'RU', 'chat': 'NL1'}.get(
            config.get('role'), config.get('role')))
        pins = plan['participants'][participant]
        require(MACHINE.read_text().strip() == pins['machine_id'] and
                BOOT.read_text().strip() == pins['boot_id'], 'OPERATION_MACHINE_BOOT')
    budget = Budget(plan['expires_at'])
    if not history:
        budget.remaining()
    return plan, config, budget


def binding(plan, expected, result, **extra):
    return dict(schema='fc-mesh-cohort-retirement-v1', operation=plan['operation'],
                manifest_sha256=plan['manifest_sha256'], plan_sha256=expected,
                source_sha256=plan['source_sha256'],
                expires_at=plan['expires_at'], result=result,
                effect_id=digest((expected+':'+result).encode()), activation_permitted=False, **extra)


@contextmanager
def controller(root, expected):
    path = root/'cohort-controller.lock'
    if not path.exists():
        try:
            save(path, dict(plan_sha256=expected))
        except FileExistsError:
            pass
    require(parsed(path) == dict(plan_sha256=expected), 'COHORT_CONTROLLER_OWNER')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def check_file(item):
    expected = {key: item[key] for key in FILE_KEYS}
    require(runtime_file_read(Path(item['path'])) == expected, 'COHORT_FILE_PIN')


def validate(config):
    require(config['participant'] in ('OWNER', 'RU', 'NL1', 'NL2') and
            0 < len(config['files']) <= 32 and 0 < len(config['runtime']) <= 1024 and
            0 < len(config['units']) <= 16 and len(config['processes']) <= 128 and
            0 < len(config['renewal']) <= 4, 'COHORT_FINITE_SCOPE')
    paths = [item['path'] for item in config['files']]
    require(len(paths) == len(set(paths)), 'COHORT_DUPLICATE_ADMISSION')
    for item in config['files']:
        path = Path(item['path'])
        require(set(item) == FILE_KEYS | {'kind'} and item['kind'] in ('python', 'config') and
                any(parent in path.parents for parent in SCOPE), 'COHORT_FILE_SCOPE')
        require(path.name in ('run_serialized_renewal.py', 'controller-fleet.json',
                              'node-fleet.json', 'gateway-routes.json') or
                path.name.startswith('fc-mesh-launch-'), 'COHORT_CANONICAL_ADMISSION_ONLY')
        require((item['kind'] == 'python') == (path.suffix == '.py'), 'COHORT_FILE_KIND')
    require(not set(paths) & {item['path'] for item in config['runtime']},
            'RECONCILIATION_RUNTIME_MUST_SURVIVE')
    for name in config['units']:
        require(name in UNIT_NAMES or re.fullmatch(r'fc-mesh-cohort-[a-z0-9-]+\.(service|timer)', name),
                'COHORT_UNIT_SCOPE')
    for renewal in config['renewal']:
        require(renewal['config'] in paths and next(item for item in config['files']
                if item['path'] == renewal['config'])['kind'] == 'config', 'RENEWAL_CONFIG_FENCE_REQUIRED')
    if config['participant'] == 'RU':
        require({Path(path).name for path in paths} >= {'run_serialized_renewal.py', 'controller-fleet.json',
                'node-fleet.json', 'gateway-routes.json'} and set(config['units']) == UNIT_NAMES,
                'RU_RENEWAL_DIRECTORY_ADMISSIONS_REQUIRED')


def original(root, item):
    return root/'originals'/digest(item['path'].encode())


def closed_bytes(plan, item):
    marker = dict(schema='fc-mesh-permanent-admission-closed-v1', operation=plan['operation'],
                  manifest_sha256=plan['manifest_sha256'], path=item['path'],
                  recovery='PINNED_READ_ONLY_ORIGINAL', activation_permitted=False)
    if item['kind'] == 'python':
        return b'raise SystemExit("FC_MESH_ADMISSION_PERMANENTLY_CLOSED")\n'
    return canonical(marker)+b'\n'


def unit_fence(root, name):
    return SYSTEMD/(name+'.d')/'99-fc-mesh-cohort.conf'


def unit_bytes(root):
    return ('[Unit]\nRefuseManualStart=yes\nConditionPathExists=!'+str(root/'permanent.json')+'\n').encode()


def groups(config, budget):
    result = {}
    for name, before in config['units'].items():
        group = before['ControlGroup'] or '/system.slice/'+name
        require(group == '/system.slice/'+name, 'COHORT_CGROUP_SCOPE')
        path = CGROUP/group.lstrip('/')
        if not path.exists():
            result[name] = dict(populated=False, processes=[])
            continue
        require(path.is_dir() and not any(part.is_symlink() for part in (path, *path.parents)),
                'COHORT_CGROUP_PATH')
        stamp = path.stat()
        members = [path/'cgroup.procs', *path.glob('*/**/cgroup.procs')]
        require(len(members) <= 64, 'COHORT_CGROUP_LIMIT')
        processes = []
        for member in members:
            budget.remaining()
            require(not any(part.is_symlink() for part in (member, *member.parents)), 'COHORT_CGROUP_SYMLINK')
            identifiers = member.read_text().split()
            require(len(identifiers) <= 128, 'COHORT_PROCESS_LIMIT')
            for identifier in identifiers:
                try:
                    current = process_read(int(identifier))
                except (FileNotFoundError, ProcessLookupError):
                    continue
                require(current['cgroup'].splitlines() == ['0::'+group] or
                        current['cgroup'].startswith('0::'+group+'/'), 'COHORT_PROCESS_ESCAPED')
                processes.append(current)
        events = dict(line.split() for line in (path/'cgroup.events').read_text().splitlines())
        require(events.get('populated') in ('0', '1') and
                (stamp.st_dev, stamp.st_ino) == (path.stat().st_dev, path.stat().st_ino),
                'COHORT_CGROUP_REPLACED')
        result[name] = dict(populated=events['populated'] == '1', processes=processes)
    return result


def census(config, budget):
    inputs = config['files']+[item for item in config['runtime'] if item['path'].endswith(('.py', '.pyz'))]
    tokens = {os.fsencode(item['path']) for item in inputs}
    found = []
    for index, path in enumerate(PROC.iterdir()):
        require(index < 131072, 'COHORT_PROC_LIMIT')
        if not path.name.isdigit():
            continue
        budget.remaining()
        try:
            argv = (path/'cmdline').read_bytes().split(b'\0')
            matches = tokens.intersection(argv)
            if matches and config.get('same_files'):
                same = False
                for token in matches:
                    native = Path(os.fsdecode(token)).stat()
                    visible = (path/'root'/os.fsdecode(token).lstrip('/')).stat()
                    same |= (native.st_dev, native.st_ino) == (visible.st_dev, visible.st_ino)
                if not same:
                    continue
            if matches:
                found.append(process_read(int(path.name)))
        except (FileNotFoundError, ProcessLookupError):
            continue
    require(len(found) <= 128, 'COHORT_CENSUS_LIMIT')
    return found


def retained(root, config, stack):
    for item in config['runtime']:
        check_file(item)
    for item in config['files']:
        require(digest(read(original(root, item))) == item['sha256'], 'COHORT_ORIGINAL_CHANGED')
        if Path(item['path']).name == 'node-fleet.json':
            native = parsed(original(root, item))
            if 'source_files' in native:
                require(digest(canonical(native['source_files'])) == native['source_sha256'],
                        'RECONCILIATION_SOURCE_MANIFEST')
                for name, checksum in native['source_files'].items():
                    require('/' not in name and name.endswith('.py'), 'RECONCILIATION_SOURCE_PATH')
                    module = str(Path(item['path']).parent/'renewal'/name)
                    require(any(value['path'] == module and value['sha256'] == checksum
                                for value in config['runtime']), 'RECONCILIATION_MODULE_NOT_PINNED')
    states = []
    for renewal in config['renewal']:
        item = next(item for item in config['files'] if item['path'] == renewal['config'])
        current = dict(renewal, config=str(original(root, item)))
        guard = stack.enter_context(RenewalState(current).hold())
        states.append(guard)
    return states


def retained_readback(root, config, budget):
    result = {}
    for renewal in config['renewal']:
        state = Path(renewal['state'])
        ledger = parsed(state/'completed.json') if (state/'completed.json').exists() else {}
        require(isinstance(ledger, dict) and len(ledger) <= 8192, 'RENEWAL_LEDGER_LIMIT')
        if (state/'archive').exists():
            require({path.name for path in (state/'archive').iterdir()} == set(ledger),
                    'RENEWAL_UNACCOUNTED_ARCHIVE')
        for operation, record in ledger.items():
            budget.remaining()
            require(re.fullmatch('[a-z0-9-]{8,100}', operation) and
                    record.get('result') in ('CLEANED', 'CLEANED_FENCED_ROLLBACK'), 'RENEWAL_HISTORY_UNKNOWN')
            require((state/'archive'/operation).is_dir() and not (state/'archive'/operation).is_symlink(),
                    'RENEWAL_ARCHIVE_MISSING')
            archive = state/'archive'/operation
            manifest = parsed(archive/'archive-manifest.json')
            require(digest(canonical(manifest)) == record['manifest_sha256'] and
                    isinstance(manifest, dict) and len(manifest) <= 128, 'RENEWAL_ARCHIVE_MANIFEST')
            require({path.name for path in archive.iterdir()} == set(manifest) | {'archive-manifest.json'},
                    'RENEWAL_ARCHIVE_UNKNOWN_FILES')
            for name, checksum in manifest.items():
                require(name not in ('.', '..') and '/' not in name and
                        digest(read(archive/name)) == checksum, 'RENEWAL_ARCHIVE_CONTENT')
        result[str(state)] = digest(canonical(ledger))
    budget.remaining()
    return result


def prepare(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = load(root, plan_sha256, plan_path=plan_path)
    validate(config)
    with controller(root, plan_sha256):
        if (root/'cohort-prepared.json').exists():
            receipt = parsed(root/'cohort-prepared.json')
            require(receipt['plan_sha256'] == plan_sha256, 'COHORT_PREPARE_OWNER')
            budget.remaining()
            return receipt
        if plan_path is not None and Path(plan_path) != root/'plan.json':
            if not (root/'plan.json').exists():
                store_bytes(root/'plan.json', read(plan_path))
            require(parsed(root/'plan.json') == plan, 'COHORT_PLAN_COPY')
            require(digest(read(root/'plan.json')) == plan_sha256, 'COHORT_STORED_PLAN_PIN')
        for item in config['runtime']+config['files']:
            budget.remaining()
            check_file(item)
        actual = {name: unit_read(name, budget) for name in config['units']}
        require(actual == config['units'], 'COHORT_UNIT_PRESTATE')
        for values in actual.values():
            for path in [values['FragmentPath'], *values['DropInPaths'].split()]:
                require(path in {item['path'] for item in config['runtime']}, 'UNIT_FILE_PIN_REQUIRED')
        observed = census(config, budget)
        require({item['pid'] for item in observed} <= {item['pid'] for item in config['processes']},
                'COHORT_UNCONFIGURED_LAUNCHER')
        for process in config['processes']:
            process_matches(process_read(process['pid']), process)
        original_dir = root/'originals'
        original_dir.mkdir(mode=0o700, exist_ok=True)
        secure_directory(original_dir)
        for item in config['files']:
            target = original(root, item)
            if not target.exists():
                store_bytes(target, read(item['path']))
            require(digest(read(target)) == item['sha256'], 'COHORT_ORIGINAL_PIN')
        with ExitStack() as stack:
            retained(root, config, stack)
            retained_readback(root, config, budget)
            group = groups(config, budget)
            receipt = binding(plan, plan_sha256, 'COHORT_PREPARED', groups=group, observed_at=time.time())
            budget.remaining()
            save(root/'cohort-prepared.json', receipt)
        budget.remaining()
        return receipt


def fence_read(root, plan, config, budget):
    require(parsed(root/'permanent.json') == dict(operation=plan['operation'],
            manifest_sha256=plan['manifest_sha256']), 'COHORT_PERMANENT_MARKER')
    for item in config['files']:
        require(read(item['path']) == closed_bytes(plan, item), 'COHORT_MANUAL_RPC_FENCE_LOST')
    units = {}
    for name, before in config['units'].items():
        require(read(unit_fence(root, name)) == unit_bytes(root), 'COHORT_BOOT_FENCE_LOST')
        current = unit_read(name, budget)
        require(profile(current) == profile(before) and current['RefuseManualStart'] == 'yes' and
                current['DropInPaths'].split() == before['DropInPaths'].split()+[str(unit_fence(root, name))] and
                ['ConditionPathExists', False, True, str(root/'permanent.json')] in current['Conditions'],
                'COHORT_EFFECTIVE_FENCE_CHANGED')
        units[name] = current
    return units


def fence(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = load(root, plan_sha256, plan_path=plan_path)
    validate(config)
    with controller(root, plan_sha256), ExitStack() as stack:
        require(parsed(root/'cohort-prepared.json')['plan_sha256'] == plan_sha256, 'COHORT_NOT_PREPARED')
        retained(root, config, stack)
        retained_readback(root, config, budget)
        intent = binding(plan, plan_sha256, 'FENCE_INTENT')
        if not (root/'cohort-fence-intent.json').exists():
            save(root/'cohort-fence-intent.json', intent)
        require(parsed(root/'cohort-fence-intent.json') == intent, 'COHORT_INTENT_CHANGED')
        marker = root/'permanent.json'
        if not marker.exists():
            require(not (root/'cohort-fenced.json').exists(), 'COHORT_PERMANENT_MARKER_REMOVED')
            save(marker, dict(operation=plan['operation'], manifest_sha256=plan['manifest_sha256']))
        for name in config['units']:
            path = unit_fence(root, name)
            path.parent.mkdir(mode=0o755, exist_ok=True)
            secure_directory(path.parent)
            if not path.exists():
                require(not (root/'cohort-fenced.json').exists(), 'COHORT_UNIT_FENCE_REMOVED')
                budget.remaining()
                store_bytes(path, unit_bytes(root))
            require(read(path) == unit_bytes(root), 'COHORT_FOREIGN_FENCE')
        if not (root/'cohort-fenced.json').exists():
            command('/usr/bin/systemctl', 'daemon-reload', budget=budget)
        for item in config['files']:
            path = Path(item['path'])
            secure_directory(path.parent)
            current = read(path)
            closed = closed_bytes(plan, item)
            if current != closed:
                require(not (root/'cohort-fenced.json').exists(), 'COHORT_COMPLETED_FENCE_REMOVED')
                check_file(item)
                temporary = path.with_name('.'+path.name+'.mesh-'+plan_sha256[:16])
                if not temporary.exists():
                    store_bytes(temporary, closed)
                require(read(temporary) == closed and read(path) == current, 'COHORT_REPLACEMENT_RACE')
                budget.remaining()
                os.replace(temporary, path)
                sync_directory(path.parent)
            budget.remaining()
        units = fence_read(root, plan, config, budget)
        for name, current in units.items():
            if not name.endswith('.timer'):
                continue
            intent_path = root/('stop-'+name+'.json')
            if current['ActiveState'] not in ('inactive', 'failed'):
                require(not intent_path.exists(), 'TIMER_STOP_OUTCOME_UNKNOWN')
                save(intent_path, dict(unit=name, plan_sha256=plan_sha256))
                command('/usr/bin/systemctl', '--no-block', 'stop', name, budget=budget)
        receipt = binding(plan, plan_sha256, 'COHORT_FENCED', observed_at=time.time(),
                          reconciliation='ORIGINAL_MODULES_AND_CONFIGS_RETAINED', whole_closure='NOT_ATTESTED',
                          retained_configs={item['path']: str(original(root, item)) for item in config['files']
                                            if item['kind'] == 'config'})
        if not (root/'cohort-fenced.json').exists():
            budget.remaining()
            save(root/'cohort-fenced.json', receipt)
        receipt = parsed(root/'cohort-fenced.json')
        budget.remaining()
        return receipt


def observe(root, plan_sha256, *, plan_path=None, history=False):
    root = Path(root)
    plan, config, budget = load(root, plan_sha256, plan_path=plan_path, history=history)
    if history:
        receipts = {name: parsed(root/name) for name in ('cohort-prepared.json', 'cohort-fenced.json',
                    'cohort-settled.json') if (root/name).exists()}
        require(all(item['plan_sha256'] == plan_sha256 for item in receipts.values()), 'COHORT_HISTORY_OWNER')
        return binding(plan, plan_sha256, 'HISTORICAL_ONLY', receipts=receipts, live_fences='NOT_ATTESTED')
    validate(config)
    with ExitStack() as stack:
        retained(root, config, stack)
        history_snapshot = retained_readback(root, config, budget)
        units = fence_read(root, plan, config, budget)
        group = groups(config, budget)
        remaining = [name for name, current in units.items() if
                     current['MainPID'] not in (('', '0') if name.endswith('.timer') else ('0',)) or
                     current['Job'] or current['ActiveState'] not in ('inactive', 'failed') or
                     group[name]['populated'] or group[name]['processes']]
        for process in config['processes']:
            try:
                current = process_read(process['pid'])
            except (FileNotFoundError, ProcessLookupError):
                continue
            require(current['boot'] == process['boot'] and current['start'] == process['start'],
                    'COHORT_PID_REUSED_UNKNOWN')
            if current['state'] != 'Z':
                remaining.append('pid:'+str(current['pid']))
        remaining += ['launcher:'+str(item['pid']) for item in census(config, budget) if item['state'] != 'Z']
        require(units == fence_read(root, plan, config, budget), 'COHORT_CHANGING_UNITS')
        require(retained_readback(root, config, budget) == history_snapshot, 'RENEWAL_HISTORY_CHANGED')
        budget.remaining()
        return binding(plan, plan_sha256, 'COHORT_QUIESCENT' if not remaining else 'RETIRING',
                       participant=config['participant'], outstanding_workloads=sorted(set(remaining)),
                       observed_at=time.time(), downstream_effects='NOT_ATTESTED', renewal_history=history_snapshot)


def settle(root, plan_sha256, *, plan_path=None):
    root = Path(root)
    plan, config, budget = load(root, plan_sha256, plan_path=plan_path)
    with controller(root, plan_sha256):
        while True:
            result = observe(root, plan_sha256, plan_path=plan_path)
            if result['result'] == 'COHORT_QUIESCENT':
                if not (root/'cohort-settled.json').exists():
                    budget.remaining()
                    save(root/'cohort-settled.json', result)
                saved = parsed(root/'cohort-settled.json')
                require(saved['plan_sha256'] == plan_sha256 and saved['result'] == 'COHORT_QUIESCENT',
                        'COHORT_SETTLEMENT_OWNER')
                budget.remaining()
                return saved
            time.sleep(min(.05, budget.remaining()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'fence', 'observe', 'settle'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--history', action='store_true')
    args = parser.parse_args()
    require(not args.history or args.action == 'observe', 'HISTORY_NEVER_MUTATES')
    options = dict(plan_path=args.plan)
    if args.action == 'observe':
        options['history'] = args.history
    result = globals()[args.action](args.root, args.plan_sha256, **options)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
