import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from scripts import mesh_cohort_retirement as cohort
from scripts.run_serialized_renewal import run_serialized, TIMER

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='isolated root-owned retirement fixture')


def write(path, value):
    raw = value if isinstance(value, bytes) else cohort.canonical(value)+b'\n'
    path.write_bytes(raw)
    path.chmod(0o600)
    return cohort.digest(raw)


def file_pin(path):
    return cohort.runtime_file_read(path)


@pytest.fixture
def installed(tmp_path, monkeypatch):
    machine = tmp_path/'machine-id'
    write(machine, b'a'*32+b'\n')
    monkeypatch.setattr(cohort, 'MACHINE', machine)
    root = tmp_path/'operation'
    root.mkdir(mode=0o700)
    systemd = tmp_path/'systemd'
    systemd.mkdir()
    source = tmp_path/'installed'
    source.mkdir()
    groups = tmp_path/'cgroup'
    groups.mkdir()
    monkeypatch.setattr(cohort, 'SYSTEMD', systemd)
    monkeypatch.setattr(cohort, 'CGROUP', groups)
    monkeypatch.setattr(cohort, 'SCOPE', (source,))
    state = source/'renewal-state'
    state.mkdir(mode=0o700)
    write(state/'operation.lock', b'')
    runtime = source/'node.py'
    write(runtime, b'import time\ntime.sleep(30)\n')
    files = []
    for name in ('run_serialized_renewal.py', 'controller-fleet.json', 'node-fleet.json', 'gateway-routes.json'):
        path = source/name
        content = b'raise SystemExit(0)\n' if name.endswith('.py') else dict(schema=1, role='RU', state=str(state))
        write(path, content)
        files.append(dict(file_pin(path), kind='python' if name.endswith('.py') else 'config'))
    units, runtime_files = {}, [file_pin(runtime)]
    for name in sorted(cohort.UNIT_NAMES):
        fragment = systemd/name
        write(fragment, b'[Unit]\nDescription=synthetic fixture\n')
        runtime_files.append(file_pin(fragment))
        values = dict.fromkeys(cohort.sender_unit_read.__globals__['PROPERTIES'], '')
        values.update(LoadState='loaded', NeedDaemonReload='no', FragmentPath=str(fragment),
                      MainPID='' if name.endswith('.timer') else '0',
                      ActiveState='active' if name.endswith('.timer') else 'inactive', SubState='waiting',
                      RefuseManualStart='no', Conditions=[], ExecStart=[], ControlGroup='/system.slice/'+name)
        units[name] = values
    current_units = json.loads(json.dumps(units))
    calls = []

    def unit_read(name, budget):
        budget.remaining()
        values = json.loads(json.dumps(current_units[name]))
        fence = cohort.unit_fence(root, name)
        if fence.exists():
            values.update(RefuseManualStart='yes', DropInPaths=str(fence),
                          Conditions=[['ConditionPathExists', False, True, str(root/'permanent.json')]])
        return values

    def command(*args, budget):
        budget.remaining()
        calls.append(args)
        if 'stop' in args:
            current_units[args[-1]].update(ActiveState='inactive', SubState='dead')
        return ''

    monkeypatch.setattr(cohort, 'unit_read', unit_read)
    monkeypatch.setattr(cohort, 'command', command)
    node = next(item for item in files if Path(item['path']).name == 'node-fleet.json')
    renewal = dict(config=node['path'], config_sha256=node['sha256'], state=str(state),
                   pins={name: [path.stat().st_dev, path.stat().st_ino]
                         for name, path in (('.', state), ('operation.lock', state/'operation.lock'))})
    config = dict(participant='RU', source_sha256=cohort.digest(Path(cohort.__file__).read_bytes()),
                  runtime=runtime_files, files=files, units=units, processes=[], renewal=[renewal])
    plan = dict(schema=cohort.SCHEMA, operation='synthetic-cohort-operation', manifest_sha256='a'*64,
                expires_at=int(time.time())+120, source_sha256=config['source_sha256'],
                participants={'RU': dict(machine_id=cohort.MACHINE.read_text().strip(),
                                         boot_id=cohort.BOOT.read_text().strip())}, steps={'cohort': config})
    pin = write(root/'plan.json', plan)
    return dict(root=root, plan=plan, config=config, pin=pin, calls=calls, units=current_units,
                source=source, runtime=runtime, state=state)


def test_real_file_fences_keep_originals_and_modules(installed):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)
    first = cohort.fence(root, pin)
    assert first['result'] == 'COHORT_FENCED'
    assert first['activation_permitted'] is False
    assert cohort.fence(root, pin) == first
    for item in installed['config']['files']:
        assert cohort.digest(cohort.read(cohort.original(root, item))) == item['sha256']
        assert Path(item['path']).read_bytes() == cohort.closed_bytes(installed['plan'], item)
        assert cohort.original(root, item).stat().st_mode & 0o777 == 0o600
    cohort.check_file(installed['config']['runtime'][0])
    blocked = subprocess.run([sys.executable, installed['source']/'run_serialized_renewal.py'], capture_output=True)
    assert blocked.returncode != 0 and b'PERMANENTLY_CLOSED' in blocked.stderr
    result = cohort.settle(root, pin)
    assert result['result'] == 'COHORT_QUIESCENT' and result['downstream_effects'] == 'NOT_ATTESTED'
    assert cohort.settle(root, pin) == result
    assert not any('start' in args for args in installed['calls'])


def test_serializer_finally_cannot_restart_permanent_timer(installed):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)

    def control(action, unit, *args):
        if action == 'show':
            return 'LoadState=loaded\nActiveState='+('active' if unit == TIMER else 'inactive')+'\nMainPID=0\n'
        if action == 'start':
            assert cohort.unit_fence(root, unit).exists() and (root/'permanent.json').exists()
            raise RuntimeError('PERMANENT_START_REFUSED')
        return ''

    with pytest.raises(RuntimeError, match='PERMANENT_START_REFUSED'):
        run_serialized(lambda: cohort.fence(root, pin), control=control)
    assert cohort.observe(root, pin)['result'] == 'COHORT_QUIESCENT'


@pytest.mark.parametrize('which', ['file', 'unit', 'marker', 'runtime', 'original'])
def test_completed_fences_cannot_be_repaired_silently(installed, which):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)
    cohort.fence(root, pin)
    paths = dict(file=Path(installed['config']['files'][0]['path']), marker=root/'permanent.json',
                 unit=cohort.unit_fence(root, next(iter(installed['units']))), runtime=installed['runtime'],
                 original=cohort.original(root, installed['config']['files'][0]))
    write(paths[which], b'foreign bytes\n')
    with pytest.raises((ValueError, json.JSONDecodeError)):
        cohort.fence(root, pin)
    with pytest.raises((ValueError, json.JSONDecodeError)):
        cohort.observe(root, pin)
    assert not (root/'cohort-settled.json').exists()


def test_loaded_manual_process_is_not_closed_by_replacing_launcher(installed):
    process = subprocess.Popen([sys.executable, str(installed['runtime'])])
    try:
        installed['config']['processes'] = [cohort.process_read(process.pid)]
        pin = write(installed['root']/'plan.json', installed['plan'])
        cohort.prepare(installed['root'], pin)
        cohort.fence(installed['root'], pin)
        result = cohort.observe(installed['root'], pin)
        assert result['result'] == 'RETIRING' and result['outstanding_workloads']
        process.terminate()
        process.wait(timeout=3)
        assert cohort.settle(installed['root'], pin)['result'] == 'COHORT_QUIESCENT'
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=3)


def test_unknown_matching_manual_process_refuses_prepare(installed):
    process = subprocess.Popen([sys.executable, str(installed['runtime'])])
    try:
        with pytest.raises(ValueError, match='UNCONFIGURED_LAUNCHER'):
            cohort.prepare(installed['root'], installed['pin'])
    finally:
        process.terminate()
        process.wait(timeout=3)


def test_pending_renewal_and_lock_never_become_settled(installed):
    import fcntl
    root, pin = installed['root'], installed['pin']
    with (installed['state']/'operation.lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(OSError, match='RENEWAL_OPERATION_RUNNING'):
            cohort.prepare(root, pin)
    write(installed['state']/'owner.json', {'state': 'UNKNOWN'})
    with pytest.raises(OSError, match='UNSETTLED'):
        cohort.prepare(root, pin)
    assert not (root/'cohort-fence-intent.json').exists()


def test_expired_history_is_read_only_even_after_boot_change(installed, monkeypatch):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)
    cohort.fence(root, pin)
    cohort.settle(root, pin)
    before = {str(path): path.read_bytes() for path in root.rglob('*') if path.is_file()}
    monkeypatch.setattr(cohort.time, 'time', lambda: installed['plan']['expires_at']+1)
    for action in (cohort.prepare, cohort.fence, cohort.settle, cohort.observe):
        with pytest.raises(ValueError, match='DEADLINE'):
            action(root, pin)
    result = cohort.observe(root, pin, history=True)
    assert result['result'] == 'HISTORICAL_ONLY' and result['live_fences'] == 'NOT_ATTESTED'
    assert before == {str(path): path.read_bytes() for path in root.rglob('*') if path.is_file()}


def test_lost_response_after_file_replace_recovers_without_replay(installed, monkeypatch):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)
    original = cohort.os.replace

    def lost_response(source, target):
        original(source, target)
        raise RuntimeError('controller died after replace')

    monkeypatch.setattr(cohort.os, 'replace', lost_response)
    with pytest.raises(RuntimeError, match='controller died'):
        cohort.fence(root, pin)
    assert (root/'cohort-fence-intent.json').exists() and not (root/'cohort-fenced.json').exists()
    monkeypatch.setattr(cohort.os, 'replace', original)
    assert cohort.fence(root, pin)['result'] == 'COHORT_FENCED'


def test_post_save_deadline_retains_receipt_but_refuses_success(installed, monkeypatch):
    root, pin = installed['root'], installed['pin']
    original = cohort.save

    def late_save(path, value):
        original(path, value)
        if path.name == 'cohort-prepared.json':
            monkeypatch.setattr(cohort.time, 'time', lambda: installed['plan']['expires_at']+1)

    monkeypatch.setattr(cohort, 'save', late_save)
    with pytest.raises(ValueError, match='DEADLINE'):
        cohort.prepare(root, pin)
    assert (root/'cohort-prepared.json').exists()


@pytest.mark.parametrize('field', ['machine_id', 'boot_id'])
def test_machine_boot_pin_refuses_before_mutation(installed, field):
    installed['plan']['participants']['RU'][field] = 'foreign'
    pin = write(installed['root']/'plan.json', installed['plan'])
    with pytest.raises(ValueError, match='MACHINE_BOOT'):
        cohort.prepare(installed['root'], pin)
    assert not (installed['root']/'cohort-controller.lock').exists()


@pytest.mark.parametrize('identifier', ['', '0'])
def test_inactive_timer_without_mainpid_is_quiescent(installed, identifier):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)
    cohort.fence(root, pin)
    for name, value in installed['units'].items():
        if name.endswith('.timer'):
            value['MainPID'] = identifier
    result = cohort.settle(root, pin)
    assert result['result'] == 'COHORT_QUIESCENT' and result['outstanding_workloads'] == []


@pytest.mark.parametrize('suffix,changes', [('.timer', {'MainPID': '123'}),
    ('.timer', {'Job': '123'}), ('.timer', {'ActiveState': 'active'}),
    ('.service', {'MainPID': ''}), ('.service', {'MainPID': '123'})])
def test_missing_timer_pid_does_not_hide_other_work(installed, suffix, changes):
    root, pin = installed['root'], installed['pin']
    cohort.prepare(root, pin)
    cohort.fence(root, pin)
    name = next(name for name in installed['units'] if name.endswith(suffix))
    installed['units'][name].update(changes)
    result = cohort.observe(root, pin)
    assert result['result'] == 'RETIRING' and name in result['outstanding_workloads']
    assert not (root/'cohort-settled.json').exists()


@pytest.mark.parametrize('name', sorted(name for name in cohort.UNIT_NAMES if name.endswith('.service')))
def test_typed_execution_profile_preserves_argv_across_runtime_completion(monkeypatch, name):
    import copy
    original = dict(ExecStart='unprintable lifecycle', ExecStartPre='unprintable lifecycle', Conditions=[])
    start = ['/usr/bin/python3', ['/usr/bin/python3', '-B', '/installed/source', 'pid=100 ; status=literal'], False]
    before = ['/usr/bin/test', ['/usr/bin/test', '-r', '/installed/config'], True]
    records = dict(ExecStart=[start+[0, 0, 0, 0, 0, 0, 0]], ExecStartPre=[before+[0, 0, 0, 0, 0, 0, 0]])
    monkeypatch.setattr(cohort, 'sender_unit_read', lambda *args: dict(original))
    calls = []
    def command(*args, **kwargs):
        calls.append(args)
        assert args[0] == '/usr/bin/busctl' and args[-2] == 'org.freedesktop.systemd1.Service'
        return json.dumps(dict(type='a(sasbttttuii)', data=records[args[-1]]))
    monkeypatch.setattr(cohort, 'command', command)
    initial = cohort.unit_read(name, cohort.Budget(time.time()+5))
    assert initial['ExecStart'] == [start] and initial['ExecStartPre'] == [before]
    for selected in records.values():
        selected[0][3:] = [11, 12, 21, 22, 400, 1, 0]
    original.update(ExecStart='new pid and stop time', ExecStartPre='new pid and stop time')
    finished = cohort.unit_read(name, cohort.Budget(time.time()+5))
    assert finished == initial and cohort.profile(finished) == cohort.profile(initial)
    for field in ('ExecStart', 'ExecStartPre'):
        for index, replacement in ((0, '/other/executable'), (1, ['/other/argv']), (2, not records[field][0][2])):
            saved = copy.deepcopy(records[field][0][index])
            records[field][0][index] = replacement
            assert cohort.profile(cohort.unit_read(name, cohort.Budget(time.time()+5))) != cohort.profile(initial)
            records[field][0][index] = saved
    assert calls[0][-1] == 'ExecStart' and calls[1][-1] == 'ExecStartPre'


def test_timer_reader_does_not_invent_service_execution_or_mainpid(monkeypatch):
    value = dict(MainPID='', ActiveState='inactive', ExecStart='', ExecStartPre='')
    monkeypatch.setattr(cohort, 'sender_unit_read', lambda *args: dict(value))
    monkeypatch.setattr(cohort, 'command', lambda *args, **kwargs: pytest.fail('timer service-property lookup'))
    assert cohort.unit_read('family-connect-credential-renewal.timer', cohort.Budget(time.time()+5)) == value


@pytest.mark.parametrize('data', [[], [['/bin/true', ['/bin/true'], False]],
    [['/bin/true', ['/bin/true'], 0, 0, 0, 0, 0, 0, 0, 0]],
    [['relative', ['/bin/true'], False, 0, 0, 0, 0, 0, 0, 0]],
    [['/bin/true', [], False, 0, 0, 0, 0, 0, 0, 0]]])
def test_malformed_typed_execution_refuses(monkeypatch, data):
    monkeypatch.setattr(cohort, 'sender_unit_read', lambda *args: {})
    monkeypatch.setattr(cohort, 'command', lambda *args, **kwargs: json.dumps(dict(type='a(sasbttttuii)', data=data)))
    with pytest.raises(ValueError, match='COHORT_EXECUTION_PROFILE'):
        cohort.unit_read('family-connect-credential-renewal.service', cohort.Budget(time.time()+5))
