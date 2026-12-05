import json
import os
from pathlib import Path
import tempfile
import time

import pytest

from scripts import mesh_sender_retirement as sender

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root sender/cgroup fixture')


@pytest.fixture
def installed(monkeypatch):
    with tempfile.TemporaryDirectory(prefix='fc-sender-test-', dir='/run') as temporary:
        directory = Path(temporary)
        root = directory/'operation'
        base = directory/'installed'
        systemd = directory/'systemd'
        systemd.mkdir()
        groups = directory/'cgroups'
        groups.mkdir()
        monkeypatch.setattr(sender, 'SYSTEMD_ROOT', systemd)
        monkeypatch.setattr(sender, 'CGROUP_ROOT', groups)
        monkeypatch.setattr(sender.static, 'BASE', base)
        sources = {}
        for name in sender.LAUNCHERS:
            path = base/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'isolated installed sender bytes\n')
            path.chmod(0o644)
            if name == sender.static.LEGACY_PAID:
                os.chown(path, 1000, 1000)
                path.chmod(0o664)
            sources[name] = sender.digest(path.read_bytes())
        monkeypatch.setattr(sender.static, 'SOURCES', sources)
        states, calls = {}, []
        for unit in sender.UNITS:
            fragment = systemd/unit
            fragment.write_text('[Unit]\nDescription=isolated sender unit\n')
            value = dict.fromkeys(sender.PROPERTIES, '')
            value.update(LoadState='loaded', NeedDaemonReload='no', RefuseManualStart='no',
                         ActiveState='inactive', MainPID='0', FragmentPath=str(fragment),
                         Conditions=[], KillMode='control-group', InvocationID='a'*32)
            if unit in sender.SERVICES:
                arguments = sender.launch_arguments()[unit]
                value['ExecStart'] = [arguments[0], arguments, False]
            else:
                value['Triggers'] = unit.removesuffix('.timer')+'.service'
            states[unit] = value
        def unit_read(unit, budget):
            budget.remaining()
            value = dict(states[unit])
            paths = list((systemd/(unit+'.d')).glob('*.conf'))
            if paths:
                value.update(DropInPaths=' '.join(map(str, paths)), RefuseManualStart='yes',
                             Conditions=[['ConditionPathExists', False, True, str(root/'closed.json')]])
            return value
        monkeypatch.setattr(sender, 'unit_read', unit_read)
        monkeypatch.setattr(sender, 'command', lambda *args, **kwargs: calls.append(args) or '')
        runtime = directory/'runtime-input'
        runtime.write_bytes(b'isolated runtime inputs')
        monkeypatch.setattr(sender, 'runtime_read', lambda: dict(sha256=sender.digest(runtime.read_bytes())))
        yield dict(root=root, directory=directory, states=states, calls=calls)


def prepared(installed):
    return sender.prepare(installed['root'], 'sender-test-operation', 'a'*64, int(time.time())+60)['plan_sha256']


def test_committed_runtime_contract_covers_observed_packages_and_optional_support():
    raw = sender.INPUT_CONTRACT.read_bytes()
    assert sender.digest(raw) == sender.INPUT_CONTRACT_SHA256
    bindings = json.loads(raw)['imports']
    assert len(bindings) >= 86
    assert {'RNS', 'cryptography', 'device_identity', 'messenger', 'messenger.admission',
            'messenger.support', 'control.friends.support', 'control.friends.chat_publishers',
            'control.friends.pseudonyms'} <= set(bindings)
    replaced = {str(sender.static.BASE/name) for name in sender.static.SOURCES | sender.static.ALTERNATE_SOURCES}
    assert not replaced.intersection(entry['path'] for entry in bindings.values())
    assert all(set(entry) == {'path', 'sha256', 'uid', 'gid', 'mode'} for entry in bindings.values())


@pytest.mark.parametrize('action,terminal', [('prepare', 'plan.json'),
    ('fence', 'units-fenced.json'), ('settle', 'quiescent.json')])
@pytest.mark.parametrize('completed', [False, True])
def test_terminal_io_crosses_absolute_deadline(installed, monkeypatch, action, terminal, completed):
    root = installed['root']
    deadline = int(time.time()) + 60
    def invoke():
        if action == 'prepare':
            return sender.prepare(root, 'sender-test-operation', 'a'*64, deadline)
        return getattr(sender, action)(root, pin)
    if action != 'prepare':
        pin = sender.prepare(root, 'sender-test-operation', 'a'*64, deadline)['plan_sha256']
    if action == 'settle':
        sender.fence(root, pin)
    if completed:
        invoke()
    calls = installed['calls'][:]
    original = sender.read if completed else sender.save
    def late_io(path, *args):
        result = original(path, *args)
        if path == root/terminal:
            monkeypatch.setattr(sender.time, 'time', lambda: deadline + 1)
        return result
    monkeypatch.setattr(sender, 'read' if completed else 'save', late_io)
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        invoke()
    durable = (root/terminal).read_bytes()
    after_calls = installed['calls'][:]
    if completed or action != 'fence':
        assert after_calls == calls
    with pytest.raises(ValueError, match='SENDER_DEADLINE|RETIREMENT_DEADLINE_EXCEEDED'):
        invoke()
    assert (root/terminal).read_bytes() == durable
    assert installed['calls'] == after_calls
    assert json.loads((root/'controller.lock').read_bytes())['expires_at'] == deadline


def test_observe_crosses_deadline_during_final_readback(installed, monkeypatch):
    pin = prepared(installed)
    root = installed['root']
    sender.fence(root, pin)
    deadline = json.loads(sender.read(root/'plan.json'))['intent']['expires_at']
    original = sender.fences_read
    count = 0
    def late_read(*args):
        nonlocal count
        result = original(*args)
        count += 1
        if count == 2:
            monkeypatch.setattr(sender.time, 'time', lambda: deadline + 1)
        return result
    monkeypatch.setattr(sender, 'fences_read', late_read)
    calls = installed['calls'][:]
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        sender.observe(root, pin)
    assert installed['calls'] == calls
    assert not (root/'quiescent.json').exists()


@pytest.mark.parametrize('action,terminal', [('fence', 'units-fenced.json'),
                                           ('settle', 'quiescent.json')])
def test_terminal_fsync_crosses_monotonic_budget(installed, monkeypatch, action, terminal):
    root = installed['root']
    pin = prepared(installed)
    if action == 'settle':
        sender.fence(root, pin)
    original = sender.os.fsync
    expired = time.monotonic() + 120
    def late_fsync(descriptor):
        original(descriptor)
        if os.readlink('/proc/self/fd/'+str(descriptor)) == str(root/terminal):
            monkeypatch.setattr(sender.time, 'monotonic', lambda: expired)
    monkeypatch.setattr(sender.os, 'fsync', late_fsync)
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        getattr(sender, action)(root, pin)
    assert json.loads((root/terminal).read_bytes())['plan_sha256'] == pin


def test_fence_only_stops_timers_and_never_restarts_or_signals_senders(installed):
    pin = prepared(installed)
    root = installed['root']
    sender.fence(root, pin)
    assert installed['calls'] == [('/usr/bin/systemctl', 'daemon-reload'),
        *[('/usr/bin/systemctl', 'stop', '--no-block', timer) for timer in sender.TIMERS]]
    assert sender.prepare(root, 'sender-test-operation', 'a'*64,
                          json.loads(sender.read(root/'plan.json'))['intent']['expires_at'])['plan_sha256'] == pin
    result = sender.settle(root, pin)
    assert result['result'] == 'SENDER_UNITS_QUIESCENT'
    assert result['manual_paths'] == result['downstream_effects'] == 'NOT_ATTESTED'
    assert result['history'] == 'PRESERVED_NOT_REPLAYED'
    assert not result['activation_permitted'] and not result['sender_signals_sent']
    before = {path: path.read_bytes() for path in root.iterdir()}
    calls = installed['calls'][:]
    assert sender.fence(root, pin)['sender_signals_sent'] is False
    assert sender.settle(root, pin) == result
    assert before == {path: path.read_bytes() for path in root.iterdir()}
    assert calls == installed['calls']


def test_normal_exit_between_readbacks_remains_retiring(installed, monkeypatch):
    pin = prepared(installed)
    root = installed['root']
    sender.fence(root, pin)
    original = sender.fences_read
    reads = 0
    def transition(*args):
        nonlocal reads
        values = original(*args)
        reads += 1
        if reads == 1:
            values[sender.SERVICES[0]]['ActiveState'] = 'deactivating'
        return values
    monkeypatch.setattr(sender, 'fences_read', transition)
    result = sender.observe(root, pin)
    assert result['result'] == 'RETIRING'
    assert result['changing_units'] == [sender.SERVICES[0]]
    assert not (root/'quiescent.json').exists()
    assert sender.settle(root, pin)['result'] == 'SENDER_UNITS_QUIESCENT'


@pytest.mark.parametrize('point', ['dropin', 'reload', 'timer'])
def test_replacement_controller_after_lost_fence_response(installed, monkeypatch, point):
    pin = prepared(installed)
    root = installed['root']
    original_store, original_command = sender.static.store_bytes, sender.command
    def store(path, raw):
        original_store(path, raw)
        if point == 'dropin':
            raise RuntimeError('lost after durable dropin')
    def command(*args, **options):
        original_command(*args, **options)
        if (point == 'reload' and 'daemon-reload' in args) or (point == 'timer' and 'stop' in args):
            raise RuntimeError('lost command response')
    monkeypatch.setattr(sender.static, 'store_bytes', store)
    monkeypatch.setattr(sender, 'command', command)
    with pytest.raises(RuntimeError, match='lost'):
        sender.fence(root, pin)
    assert (root/'closed.json').exists() and not (root/'quiescent.json').exists()
    before = {path: (path.read_bytes(), path.stat().st_ino) for path in sender.SYSTEMD_ROOT.glob('*/*.conf')}
    monkeypatch.setattr(sender.static, 'store_bytes', original_store)
    monkeypatch.setattr(sender, 'command', original_command)
    sender.fence(root, pin)
    assert all((path.read_bytes(), path.stat().st_ino) == value for path, value in before.items())
    assert sender.settle(root, pin)['result'] == 'SENDER_UNITS_QUIESCENT'
    assert all('stop' not in call or call[-1] in sender.TIMERS for call in installed['calls'])


@pytest.mark.parametrize('field,value', [('ActiveState', 'active'), ('MainPID', '245'), ('Job', '42 /job/42')])
def test_ssh_exit_does_not_finish_parent_or_pending_pid1_job(installed, field, value):
    pin = prepared(installed)
    sender.fence(installed['root'], pin)
    installed['states'][sender.SERVICES[1]][field] = value
    result = sender.observe(installed['root'], pin)
    assert result['result'] == 'RETIRING' and result['outstanding_units'] == [sender.SERVICES[1]]
    assert not (installed['root']/'quiescent.json').exists()


def test_descendant_after_main_exit_prevents_early_completion(installed):
    pin = prepared(installed)
    sender.fence(installed['root'], pin)
    group = sender.CGROUP_ROOT/'system.slice'/sender.SERVICES[0]
    child = group/'late-child'
    child.mkdir(parents=True)
    (group/'cgroup.procs').write_text('')
    (child/'cgroup.procs').write_text('')
    (group/'cgroup.events').write_text('populated 1\nfrozen 0\n')
    assert sender.observe(installed['root'], pin)['result'] == 'RETIRING'
    (group/'cgroup.events').write_text('populated 0\nfrozen 0\n')
    assert sender.settle(installed['root'], pin)['result'] == 'SENDER_UNITS_QUIESCENT'
    (group/'cgroup.events').write_text('populated 1\nfrozen 0\n')
    with pytest.raises(ValueError, match='SENDER_COMPLETED_REPOPULATED'):
        sender.settle(installed['root'], pin)


@pytest.mark.parametrize('fault', ['missing-fence', 'changed-input', 'foreign-condition', 'boot', 'deadline'])
def test_completed_repeat_revalidates_permanent_fences(installed, monkeypatch, fault):
    pin = prepared(installed)
    root = installed['root']
    sender.fence(root, pin)
    sender.settle(root, pin)
    plan = json.loads(sender.read(root/'plan.json'))
    if fault == 'missing-fence':
        sender.fence_path(sender.SERVICES[0], plan).unlink()
    elif fault == 'changed-input':
        (sender.SYSTEMD_ROOT/sender.SERVICES[0]).write_text('changed')
    elif fault == 'foreign-condition':
        original = sender.unit_read
        def unit_read(unit, budget):
            value = original(unit, budget)
            value['Conditions'] = []
            return value
        monkeypatch.setattr(sender, 'unit_read', unit_read)
    elif fault == 'boot':
        boot = installed['directory']/'other-boot'
        boot.write_text('replacement boot')
        monkeypatch.setattr(sender, 'BOOT', boot)
    else:
        monkeypatch.setattr(sender.time, 'time', lambda: plan['intent']['expires_at']+1)
    calls = installed['calls'][:]
    with pytest.raises((ValueError, FileNotFoundError)):
        sender.settle(root, pin)
    assert installed['calls'] == calls and (root/'closed.json').exists()


def test_changed_generation_and_wrong_legacy_metadata_refuse(installed):
    path = sender.static.BASE/sender.static.LEGACY_PAID
    path.chmod(0o660)
    with pytest.raises(ValueError):
        prepared(installed)
    assert not (installed['root']/'plan.json').exists()
    path.chmod(0o664)
    path.write_bytes(b'another installed generation')
    with pytest.raises(ValueError):
        prepared(installed)
    assert not (installed['root']/'closed.json').exists() and not installed['calls']


def test_systemd_unprintable_conditions_require_typed_bus_readback(monkeypatch):
    replies = iter(['LoadState=loaded\nNeedDaemonReload=no\nConditions=[unprintable]\n',
                    json.dumps(dict(type='a(sbbsi)', data=[['ConditionPathExists', False, True, '/root/fence', 0]])),
                    json.dumps(dict(type='a(sasbttttuii)', data=[['/usr/bin/python3',
                        ['/usr/bin/python3', '-B', '/installed/source'], False, 0, 0, 0, 0, 0, 0, 0]]))])
    calls = []
    def command(*args, **options):
        calls.append(args)
        return next(replies)
    monkeypatch.setattr(sender, 'command', command)
    result = sender.unit_read(sender.SERVICES[0], sender.Budget(time.time()+5))
    assert result['Conditions'] == [['ConditionPathExists', False, True, '/root/fence']]
    assert result['ExecStart'] == ['/usr/bin/python3', ['/usr/bin/python3', '-B', '/installed/source'], False]
    assert calls[1][4].endswith('/family_2dconnect_2dchat_2dsync_2eservice')


def test_changed_runtime_after_fence_never_settles(installed):
    pin = prepared(installed)
    sender.fence(installed['root'], pin)
    (installed['directory']/'runtime-input').write_bytes(b'changed imports or configuration')
    with pytest.raises(ValueError, match='SENDER_RUNTIME_INPUT_CHANGED'):
        sender.settle(installed['root'], pin)
    assert not (installed['root']/'quiescent.json').exists()


def test_replaceable_dropin_parent_refuses_before_close(installed):
    parent = sender.SYSTEMD_ROOT/(sender.SERVICES[0]+'.d')
    parent.mkdir(mode=0o775)
    parent.chmod(0o775)
    with pytest.raises(ValueError, match='SENDER_OPERATION_PARENT'):
        prepared(installed)
    assert not (installed['root']/'closed.json').exists()


def test_completed_repeat_revalidates_dropin_parent(installed):
    pin = prepared(installed)
    sender.fence(installed['root'], pin)
    sender.settle(installed['root'], pin)
    (sender.SYSTEMD_ROOT/(sender.SERVICES[0]+'.d')).chmod(0o775)
    with pytest.raises(ValueError, match='SENDER_OPERATION_PARENT'):
        sender.settle(installed['root'], pin)


@pytest.mark.parametrize('fault', ['extra-argument', 'ignored-error', 'interpreter'])
def test_exact_effective_sender_arguments_required(installed, fault):
    launch = installed['states'][sender.SERVICES[0]]['ExecStart']
    if fault == 'extra-argument':
        launch[1].append('--unexpected')
    elif fault == 'ignored-error':
        launch[2] = True
    else:
        launch[0] = '/unbound/interpreter'
    with pytest.raises(ValueError, match='SENDER_EXECUTION_PROFILE'):
        prepared(installed)
    assert not (installed['root']/'closed.json').exists()


@pytest.mark.parametrize('fault', [None, 'bytes', 'write-mode', 'owner', 'link'])
def test_installed_runtime_read_pins_large_interpreter_imports_and_commands(tmp_path, monkeypatch, fault):
    base = tmp_path/'installed'
    (base/'friends-access').mkdir(parents=True)
    monkeypatch.setattr(sender.static, 'BASE', base)
    interpreter = tmp_path/'interpreter'
    interpreter.write_bytes(b'isolated interpreter input' * 100000)
    interpreter.chmod(0o755)
    spelling = tmp_path/'venv-python'
    spelling.symlink_to(interpreter)
    imported = tmp_path/'module.py'
    imported.write_bytes(b'imported generation')
    commands = tmp_path/'commands.json'
    commands.write_bytes(b'private command configuration')
    contract = dict(schema='fc-mesh-installed-sender-inputs-v1', participant='RU',
        imports={'module.py': sender.runtime_file_read(imported)},
        interpreters={str(spelling): dict(link=str(interpreter), binding=sender.runtime_file_read(interpreter))},
        commands=sender.runtime_file_read(commands))
    location = tmp_path/'contract.json'
    location.write_text(json.dumps(contract))
    monkeypatch.setattr(sender, 'INPUT_CONTRACT', location)
    monkeypatch.setattr(sender, 'INPUT_CONTRACT_SHA256', sender.digest(location.read_bytes()))
    if fault == 'bytes':
        imported.write_bytes(b'other generation')
    elif fault == 'write-mode':
        commands.chmod(0o664)
    elif fault == 'owner':
        os.chown(imported, 1000, 1000)
    elif fault == 'link':
        spelling.unlink()
        spelling.symlink_to(imported)
    if fault:
        with pytest.raises(ValueError, match='SENDER_RUNTIME|INSTALLED_SENDER|INTERPRETER_LINK'):
            sender.runtime_read()
        return
    result = sender.runtime_read()
    assert result['bindings'][str(interpreter)]['sha256'] == sender.digest(interpreter.read_bytes())
    assert result['configs'] == dict.fromkeys(sender.CONFIG_NAMES)
    config = base/'friends-access'/sender.CONFIG_NAMES[0]
    config.write_text('private configuration')
    assert sender.runtime_read()['configs'][config.name]['sha256'] == sender.digest(config.read_bytes())
    assert 'private configuration' not in json.dumps(sender.runtime_read())
