import base64
import json
import os
from pathlib import Path
import time

import pytest

from scripts import mesh_ssh_retirement as ssh
from test_mesh_receiver_entrypoint import installed, sha
from test_mesh_receiver_retirement import legacy

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned isolated receiver fixture')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode() + b'\n'


@pytest.fixture
def pam(legacy, monkeypatch):
    directory = legacy['directory']
    receiver = ssh.process_read(legacy['process'].pid)
    leader = dict(receiver, pid=999991, ppid=1, executable='/usr/sbin/sshd')
    receiver['ppid'] = leader['pid']
    processes = [leader, receiver]
    session = dict(Id='42', Leader=str(leader['pid']), Name='root', User='0', RemoteHost='127.0.0.1',
                   Service='sshd', Scope='session-42.scope', Remote='yes')
    key = directory / 'authorized_keys'
    encoded = base64.b64encode(b'fixture-public-key').decode()
    entry = legacy['entry']
    line = f'restrict,command="{entry["python"]["path"]} {entry["entrypoint"]} register" ssh-ed25519 {encoded}'
    key.write_text(line + '\n')
    fingerprint = 'SHA256:' + base64.b64encode(bytes.fromhex(ssh.digest(b'fixture-public-key'))).decode().rstrip('=')
    plan = dict(schema='fc-mesh-ssh-retirement-plan-v1', operation=legacy['plan']['operation'], participant='NL1',
                manifest_sha256='a'*64, source_sha256=sha(Path(ssh.__file__)),
                entrypoint_plan=legacy['plan']['entrypoint_plan'], expires_at=int(time.time())+15,
                principal='root', authorized_key=dict(path=str(key), sha256=sha(key),
                    line_sha256=ssh.digest(line.encode()), fingerprint=fingerprint),
                journal='/var/log/journal/'+'a'*32+'/system.journal',
                sshd=entry['python'], sessions=[dict(session='42', receiver=receiver)])
    plan['sshd'] = dict(path=entry['python']['path'], sha256=entry['python']['sha256'])
    leader['executable'] = entry['python']['path']
    path = directory / 'ssh-plan.json'; path.write_bytes(canonical(plan))
    root = directory / 'ssh-retirement'
    original_process_read = ssh.process_read

    def process_read(pid):
        if legacy['process'].poll() is not None:
            raise ProcessLookupError()
        if pid != receiver['pid']:
            return dict(next(item for item in processes if item['pid'] == pid))
        result = original_process_read(pid)
        result['ppid'] = leader['pid']
        return result

    def scope_read(observed, budget):
        budget.remaining()
        active = legacy['process'].poll() is None
        return dict(identity=[1, 2], group='/user.slice/user-0.slice/session-42.scope',
                    processes=processes if active else [], empty=not active)

    monkeypatch.setattr(ssh, 'process_read', process_read)
    monkeypatch.setattr(ssh, 'session_read', lambda *args: dict(session))
    monkeypatch.setattr(ssh, 'scope_read', scope_read)
    monkeypatch.setattr(ssh, 'authentication_read', lambda *args: dict(fingerprint=fingerprint))
    monkeypatch.setattr(ssh.os, 'pidfd_open', lambda pid: os.open('/dev/null', os.O_RDONLY))
    monkeypatch.setattr(ssh.select, 'select', lambda *args: ([], [], []))
    return dict(legacy=legacy, plan=plan, path=path, root=root, processes=processes,
                session=session, receiver=receiver, leader=leader, key=key)


def prepare(value):
    return ssh.prepare(value['root'], value['path'], sha(value['path']))


def finish(value):
    process = value['legacy']['process']
    process.communicate(b'accepted late state', timeout=3)
    assert process.returncode == 0
    assert (value['legacy']['directory'] / 'effect').read_bytes() == b'accepted late state'


def test_wait_keeps_late_effect_and_readonly_repeat(pam):
    prepare(pam)
    assert ssh.observe(pam['root'], sha(pam['path']))['result'] == 'RETIRING'
    finish(pam)
    result = ssh.retire(pam['root'], sha(pam['path']))
    assert result['result'] == 'SESSIONS_QUIESCENT'
    assert result['downstream_effects'] == 'NOT_ATTESTED'
    assert result['historical_outcomes'] == 'UNKNOWN' and not result['activation_permitted']
    before = {path.name: path.read_bytes() for path in pam['root'].iterdir()}
    assert ssh.retire(pam['root'], sha(pam['path'])) == result
    assert before == {path.name: path.read_bytes() for path in pam['root'].iterdir()}


@pytest.mark.parametrize('field,value,reason', [('Name', 'other', 'SESSION_PRINCIPAL'),
    ('Leader', '123456', 'SESSION_LEADER'), ('User', '1000', 'SESSION_PRINCIPAL')])
def test_foreign_session_refused(pam, field, value, reason):
    pam['session'][field] = value
    with pytest.raises(ValueError, match=reason):
        prepare(pam)
    assert not pam['root'].exists()


def test_unrelated_member_refused_without_signals(pam):
    pam['processes'].append(dict(pam['receiver'], pid=111111, ppid=1))
    with pytest.raises(ValueError, match='SHARED_OR_UNATTRIBUTED_PAM_SCOPE'):
        prepare(pam)
    assert pam['legacy']['process'].poll() is None


def test_sibling_of_receiver_in_same_authenticated_scope_is_not_owned(pam):
    pam['processes'].append(dict(pam['receiver'], pid=111111, ppid=pam['leader']['pid']))
    with pytest.raises(ValueError, match='SHARED_NON_RECEIVER_BRANCH'):
        prepare(pam)
    assert pam['legacy']['process'].poll() is None and not pam['root'].exists()


def test_native_descendant_in_same_scope_is_owned(pam):
    child = dict(pam['receiver'], pid=111111, ppid=pam['receiver']['pid'])
    processes = {item['pid']: item for item in [*pam['processes'], child]}
    ssh.lineage(processes, pam['leader'], pam['receiver'], pam['leader']['executable'])


def test_shell_between_ssh_and_receiver_requires_its_own_profile(pam):
    shell = dict(pam['receiver'], pid=111111, ppid=pam['leader']['pid'], executable='/bin/bash')
    receiver = dict(pam['receiver'], ppid=shell['pid'])
    processes = {item['pid']: item for item in [pam['leader'], shell, receiver]}
    with pytest.raises(ValueError, match='UNBOUND_SSH_ANCESTOR'):
        ssh.lineage(processes, pam['leader'], receiver, pam['leader']['executable'])


def test_process_starttime_substitution_refused(pam):
    pam['plan']['sessions'][0]['receiver'] = dict(pam['receiver'], start='1')
    pam['path'].write_bytes(canonical(pam['plan']))
    with pytest.raises(ValueError, match='LEGACY_PROCESS_BINDING_CHANGED'):
        prepare(pam)


def test_scope_reuse_refused(pam, monkeypatch):
    prepare(pam)
    finish(pam)
    monkeypatch.setattr(ssh, 'scope_read', lambda *args: dict(identity=[1, 3], processes=[], empty=True))
    with pytest.raises(ValueError, match='SSH_SCOPE_REPLACED'):
        ssh.retire(pam['root'], sha(pam['path']))
    assert not (pam['root'] / 'sessions-quiescent.json').exists()


@pytest.mark.parametrize('change', ['pid_reused', 'scope_escape'])
def test_lifetime_or_domain_change_refused(pam, monkeypatch, change):
    prepare(pam)
    original = ssh.process_read
    def changed(pid):
        value = original(pid)
        value['start' if change == 'pid_reused' else 'cgroup'] = 'changed'
        return value
    monkeypatch.setattr(ssh, 'process_read', changed)
    with pytest.raises(ValueError, match='SSH_PID_REUSED|SSH_WORKLOAD_ESCAPED_SCOPE'):
        ssh.retire(pam['root'], sha(pam['path']))


def test_late_readback_cannot_receive_terminal_acceptance(pam, monkeypatch):
    prepare(pam)
    finish(pam)
    original = ssh.scope_read
    def late(*args):
        result = original(*args)
        monkeypatch.setattr(time, 'time', lambda: pam['plan']['expires_at'] + 1)
        return result
    monkeypatch.setattr(ssh, 'scope_read', late)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        ssh.retire(pam['root'], sha(pam['path']))
    assert not (pam['root'] / 'sessions-quiescent.json').exists()


def test_replacement_after_wait_intent_does_not_signal(pam):
    prepare(pam)
    ssh.save(pam['root'] / 'wait-intent.json', dict(at=time.time(), plan_sha256=sha(pam['path']), mode='wait-only'))
    finish(pam)
    result = ssh.retire(pam['root'], sha(pam['path']))
    assert result['signals_sent'] is False
    assert not list(pam['root'].glob('signal-*'))


def test_prepare_loss_rebinds_still_live_session(pam):
    original = prepare(pam)
    (pam['root'] / 'prepared.json').unlink()
    assert prepare(pam) == original


def test_prepare_loss_after_exit_cannot_fabricate_provenance(pam):
    prepare(pam)
    (pam['root'] / 'prepared.json').unlink()
    finish(pam)
    with pytest.raises(ValueError, match='NONEMPTY_LEGACY_SESSION_REQUIRED'):
        prepare(pam)
    assert not (pam['root'] / 'prepared.json').exists()


def test_expired_operation_keeps_original_unknown_and_closed(pam, monkeypatch):
    prepare(pam)
    closed = pam['legacy']['gate'].directory / 'receiver-closed.json'
    before = closed.read_bytes()
    monkeypatch.setattr(time, 'time', lambda: pam['plan']['expires_at'] + 1)
    with pytest.raises(ValueError, match='SSH_ABSOLUTE_DEADLINE'):
        ssh.retire(pam['root'], sha(pam['path']))
    assert pam['legacy']['process'].poll() is None and closed.read_bytes() == before
    assert not (pam['root'] / 'sessions-quiescent.json').exists()


def test_completed_repeat_does_not_recreate_removed_lock(pam):
    prepare(pam);finish(pam)
    ssh.retire(pam['root'], sha(pam['path']))
    (pam['root'] / 'controller.lock').unlink()
    with pytest.raises(FileNotFoundError):
        ssh.retire(pam['root'], sha(pam['path']))
    assert not (pam['root'] / 'controller.lock').exists()


def test_completed_repeat_checks_deadline_after_receipt_read(pam, monkeypatch):
    prepare(pam)
    finish(pam)
    ssh.retire(pam['root'], sha(pam['path']))
    completed = pam['root'] / 'sessions-quiescent.json'
    before = completed.read_bytes()
    original = ssh.read

    def delayed(path):
        value = original(path)
        if Path(path) == completed:
            monkeypatch.setattr(time, 'time', lambda: pam['plan']['expires_at'] + 1)
        return value

    monkeypatch.setattr(ssh, 'read', delayed)
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        ssh.retire(pam['root'], sha(pam['path']))
    assert completed.read_bytes() == before
    assert (pam['legacy']['directory'] / 'effect').read_bytes() == b'accepted late state'


def test_completed_repeat_rejects_receipt_from_another_plan(pam):
    prepare(pam)
    finish(pam)
    receipt = ssh.retire(pam['root'], sha(pam['path']))
    completed = pam['root'] / 'sessions-quiescent.json'
    receipt['plan_sha256'] = 'b' * 64
    completed.write_bytes(canonical(receipt))
    before = completed.read_bytes()
    with pytest.raises(ValueError, match='SSH_COMPLETED_RECEIPT_BINDING'):
        ssh.retire(pam['root'], sha(pam['path']))
    assert completed.read_bytes() == before


def test_canonical_plan_check_precedes_operation_directory(pam):
    pam['path'].write_text(json.dumps(pam['plan']))
    with pytest.raises(ValueError, match='CANONICAL_PLAN_REQUIRED'):
        prepare(pam)
    assert not pam['root'].exists()


def test_foreign_manual_dispatch_is_not_canonical_force(pam):
    raw = pam['key'].read_text().replace(' register"', ' paid-watch"')
    pam['key'].write_text(raw)
    pam['plan']['authorized_key'].update(sha256=sha(pam['key']), line_sha256=ssh.digest(raw.rstrip('\n').encode()))
    pam['path'].write_bytes(canonical(pam['plan']))
    with pytest.raises(ValueError, match='FORCED_COMMAND_BYPASS'):
        prepare(pam)


@pytest.mark.parametrize('target', ['key', 'entrypoint', 'closed'])
def test_changed_persistent_fence_refused(pam, target):
    prepare(pam)
    finish(pam)
    path = (pam['key'] if target == 'key' else Path(pam['legacy']['entry']['entrypoint'])
            if target == 'entrypoint' else pam['legacy']['gate'].directory / 'receiver-closed.json')
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError):
        ssh.retire(pam['root'], sha(pam['path']))
    assert not (pam['root'] / 'sessions-quiescent.json').exists()


def test_login_properties_are_not_a_comma_joined_selector(monkeypatch):
    def command(*args, budget):
        assert args == ('/usr/bin/loginctl', 'show-session', '42', '--all')
        return '\n'.join(f'{key}={value}' for key, value in dict(Id='42', Leader='21', Name='root',
            User='0', RemoteHost='127.0.0.1', Service='sshd', Scope='session-42.scope', Remote='yes').items())
    monkeypatch.setattr(ssh, 'command', command)
    assert ssh.session_read('42', ssh.Budget(time.time()+5))['Leader'] == '21'


@pytest.mark.parametrize('field,value', [('_PID', '9'), ('_EXE', '/tmp/sshd'), ('_UID', '1000'),
    ('__MONOTONIC_TIMESTAMP', '0'), ('MESSAGE', 'Accepted publickey for other from 127.0.0.1 port 42 ssh2: ED25519 SHA256:abc')])
def test_authentication_is_a_trusted_lifetime_not_just_message(pam, monkeypatch, field, value):
    leader = pam['leader']
    record = dict(_PID=str(leader['pid']), _EXE=leader['executable'], _UID='0',
                  _BOOT_ID=leader['boot'].replace('-', ''), __MONOTONIC_TIMESTAMP=str(10**18),
                  __CURSOR='fixture', MESSAGE='Accepted publickey for root from 127.0.0.1 port 42 ssh2: ED25519 '+pam['plan']['authorized_key']['fingerprint'])
    record[field] = value
    monkeypatch.setattr(ssh, 'command', lambda *args, **kwargs: json.dumps(record))
    from importlib import util
    spec = util.spec_from_file_location('unpatched_ssh_profile', ssh.__file__)
    original = util.module_from_spec(spec);spec.loader.exec_module(original)
    original.command = ssh.command
    with pytest.raises(ValueError, match='AUTHENTICATION'):
        original.authentication_read(pam['plan'], pam['session'], leader, ssh.Budget(time.time()+5))


@pytest.fixture
def birth_clock(tmp_path, monkeypatch):
    namespace = tmp_path/'proc/42/ns/time'
    namespace.parent.mkdir(parents=True)
    namespace.touch()
    info = namespace.stat()
    context = dict(boot='a'*32, time_namespace=[info.st_dev, info.st_ino],
                   offsets=dict(monotonic=[0, 0], boottime=[0, 0]),
                   journald=dict(pid=24, start=12, boot='a'*32, executable='/usr/lib/systemd/systemd-journald'))
    anchor = dict(schema=ssh.CLOCK_SCHEMA, context=context, monotonic_before_ns=100*10**9,
                  boottime_ns=8708*10**9+1000, monotonic_after_ns=100*10**9+2000,
                  ticks_per_second=100)
    current = dict(anchor, monotonic_before_ns=120*10**9,
                   boottime_ns=8728*10**9+1000, monotonic_after_ns=120*10**9+2000)
    path = tmp_path/'anchor.json'
    path.write_bytes(canonical(anchor))
    plan = dict(clock_anchor=dict(path=str(path), sha256=sha(path)), journal='/var/log/journal/'+'a'*32+'/system.journal',
                principal='root', authorized_key=dict(fingerprint='SHA256:abc'))
    leader = dict(pid=42, start=870900, boot='a'*32, executable='/usr/lib/openssh/sshd-session')
    session = dict(Name='root', RemoteHost='127.0.0.1')
    record = dict(_PID='42', _EXE=leader['executable'], _UID='0', _BOOT_ID='a'*32,
                  __MONOTONIC_TIMESTAMP='101020000', __CURSOR='fixture',
                  MESSAGE='Accepted publickey for root from 127.0.0.1 port 42 ssh2: ED25519 SHA256:abc')
    monkeypatch.setattr(ssh, 'PROC_ROOT', tmp_path/'proc')
    monkeypatch.setattr(ssh, 'clock_sample', lambda budget: current)
    monkeypatch.setattr(ssh, 'command', lambda *args, **kwargs: json.dumps(record))
    monkeypatch.setattr(ssh.os, 'sysconf', lambda name: 100)
    return dict(plan=plan, anchor=anchor, current=current, path=path, leader=leader, session=session, record=record)


def authenticate_clock(value):
    return ssh.authentication_read(value['plan'], value['session'], value['leader'], ssh.Budget(time.time()+5))


def test_prebirth_anchor_accepts_existing_suspend_offset_without_mutation(birth_clock):
    before = birth_clock['path'].read_bytes()
    lifetime = authenticate_clock(birth_clock)['lifetime']
    assert lifetime['minimum_us'] == 101010001
    assert lifetime['maximum_us'] == 120000002
    assert lifetime['offset_ns'] == [8608*10**9-1000, 8608*10**9+1000]
    assert lifetime['anchor'] == birth_clock['plan']['clock_anchor']
    assert birth_clock['path'].read_bytes() == before


@pytest.mark.parametrize('timestamp,accepted', [(101010000, False), (101010001, True),
    (120000002, True), (120000003, False), (100000000, False)])
def test_anchor_authentication_conservative_birth_and_present_bounds(birth_clock, timestamp, accepted):
    birth_clock['record']['__MONOTONIC_TIMESTAMP'] = str(timestamp)
    if accepted:
        assert authenticate_clock(birth_clock)['cursor'] == 'fixture'
    else:
        with pytest.raises(ValueError, match='AUTHENTICATION_LIFETIME'):
            authenticate_clock(birth_clock)


def test_unanchored_plan_preserves_old_strict_refusal(birth_clock):
    del birth_clock['plan']['clock_anchor']
    with pytest.raises(ValueError, match='AUTHENTICATION_LIFETIME'):
        authenticate_clock(birth_clock)
    birth_clock['record']['__MONOTONIC_TIMESTAMP'] = '8709000000'
    assert authenticate_clock(birth_clock)['lifetime'] == dict(
        minimum_us=8709000000, clock_domain='LEGACY_STRICT_UNCONVERTED')


def test_retroactive_anchor_is_refused(birth_clock):
    birth_clock['leader']['start'] = 870800
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_ANCHOR_AFTER_BIRTH'):
        authenticate_clock(birth_clock)


@pytest.mark.parametrize('change', [-3000, 3000, 10**9])
def test_offset_interval_disjoint_after_anchor_refuses(birth_clock, change):
    birth_clock['current']['boottime_ns'] += change
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_SUSPEND_OR_EPOCH_CHANGE'):
        authenticate_clock(birth_clock)


@pytest.mark.parametrize('field,value', [('boot', 'b'*32), ('time_namespace', [1, 2]),
    ('offsets', dict(monotonic=[1, 0], boottime=[0, 0])), ('journald', {'pid': 25})])
def test_clock_context_change_refuses(birth_clock, field, value):
    birth_clock['current']['context'] = dict(birth_clock['current']['context'], **{field: value})
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_CONTEXT_CHANGED'):
        authenticate_clock(birth_clock)


def test_changed_tick_frequency_refuses(birth_clock):
    birth_clock['current']['ticks_per_second'] = 1000
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_CONTEXT_CHANGED'):
        authenticate_clock(birth_clock)


def test_foreign_leader_time_namespace_refuses(birth_clock):
    namespace = ssh.PROC_ROOT/'42/ns/time'
    namespace.rename(namespace.with_name('original'))
    namespace.touch()
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_LEADER_NAMESPACE'):
        authenticate_clock(birth_clock)


@pytest.mark.parametrize('change,reason', [('bytes', 'ANCHOR_PIN'), ('writable', 'INPUT_BINDING'),
    ('nonroot', 'INPUT_BINDING'), ('hardlink', 'INPUT_BINDING'), ('symlink', 'UNSAFE_PATH'),
    ('binding', 'ANCHOR_BINDING')])
def test_clock_anchor_file_guards(birth_clock, change, reason):
    path = birth_clock['path']
    if change == 'bytes':
        path.write_bytes(path.read_bytes()+b' ')
    elif change == 'writable':
        path.chmod(0o666)
    elif change == 'nonroot':
        os.chown(path, 1000, 1000)
    elif change == 'hardlink':
        os.link(path, path.with_name('linked'))
    elif change == 'symlink':
        saved = path.with_name('original')
        path.rename(saved)
        path.symlink_to(saved)
    else:
        birth_clock['plan']['clock_anchor']['extra'] = True
    with pytest.raises(ValueError, match=reason):
        authenticate_clock(birth_clock)


@pytest.mark.parametrize('field,value', [('ticks_per_second', True), ('ticks_per_second', 0),
    ('monotonic_after_ns', 99*10**9), ('monotonic_after_ns', 102*10**9),
    ('boottime_ns', 99*10**9), ('schema', 'other')])
def test_invalid_pinned_clock_anchor_refuses(birth_clock, field, value):
    birth_clock['anchor'][field] = value
    birth_clock['path'].write_bytes(canonical(birth_clock['anchor']))
    birth_clock['plan']['clock_anchor']['sha256'] = sha(birth_clock['path'])
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_ANCHOR'):
        authenticate_clock(birth_clock)


def test_anchor_observation_retains_original_budget(birth_clock):
    with pytest.raises(ValueError, match='RETIREMENT_DEADLINE_EXCEEDED'):
        ssh.authentication_birth_bound(birth_clock['plan'], birth_clock['leader'], ssh.Budget(time.time()-1))


def test_clock_sample_uses_ordered_clock_domains(monkeypatch):
    observed = []
    values = iter([100, 8608000000110, 120])
    monkeypatch.setattr(ssh, 'clock_context', lambda budget: {'identity': 'unchanged'})
    def clock_gettime_ns(domain):
        observed.append(domain)
        return next(values)
    monkeypatch.setattr(ssh.time, 'clock_gettime_ns', clock_gettime_ns)
    sample = ssh.clock_sample(ssh.Budget(time.time()+5))
    assert observed == [time.CLOCK_MONOTONIC, time.CLOCK_BOOTTIME, time.CLOCK_MONOTONIC]
    assert sample['monotonic_before_ns'] == 100 and sample['monotonic_after_ns'] == 120


def test_clock_sample_refuses_context_changed_mid_sample(monkeypatch):
    contexts = iter([{'identity': 'before'}, {'identity': 'after'}])
    monkeypatch.setattr(ssh, 'clock_context', lambda budget: next(contexts))
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_SAMPLE_CHANGED'):
        ssh.clock_sample(ssh.Budget(time.time()+5))


@pytest.mark.parametrize('change', ['namespace', 'offset', 'journal-uid', 'boot'])
def test_clock_context_requires_same_zero_offset_journald_namespace(tmp_path, monkeypatch, change):
    root = tmp_path/'proc'
    for selected in ('self', '1', '24'):
        directory = root/selected
        (directory/'ns').mkdir(parents=True)
        (directory/'timens_offsets').write_text('monotonic 0 0\nboottime 0 0\n')
        if selected == 'self':
            (directory/'ns/time').touch()
        else:
            os.link(root/'self/ns/time', directory/'ns/time')
    boot = root/'sys/kernel/random/boot_id'
    boot.parent.mkdir(parents=True)
    boot.write_text('a'*32)
    journal = dict(pid=24, start=12, boot='a'*32, executable='/usr/lib/systemd/systemd-journald',
                   uid=['0']*4, gid=['0']*4, argv_sha256='b'*64, cgroup='/system.slice/journald', session=1, ppid=1)
    monkeypatch.setattr(ssh, 'PROC_ROOT', root)
    monkeypatch.setattr(ssh, 'command', lambda *args, **kwargs: '24')
    monkeypatch.setattr(ssh, 'process_read', lambda identifier: dict(journal))
    assert ssh.clock_context(ssh.Budget(time.time()+5))['boot'] == 'a'*32
    if change == 'namespace':
        (root/'24/ns/time').unlink()
        (root/'24/ns/time').touch()
    elif change == 'offset':
        (root/'1/timens_offsets').write_text('monotonic 1 0\nboottime 0 0\n')
    elif change == 'journal-uid':
        journal['uid'] = ['1']*4
    else:
        boot.write_text('b'*32)
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_'):
        ssh.clock_context(ssh.Budget(time.time()+5))


def test_ssh_plan_accepts_only_explicit_pinned_optional_anchor(pam, birth_clock):
    pam['plan']['clock_anchor'] = birth_clock['plan']['clock_anchor']
    pam['path'].write_bytes(canonical(pam['plan']))
    assert ssh.load_plan(pam['path'], sha(pam['path']))['clock_anchor'] == pam['plan']['clock_anchor']
    pam['plan']['clock_override'] = True
    pam['path'].write_bytes(canonical(pam['plan']))
    with pytest.raises(ValueError, match='SSH_PLAN_FIELDS'):
        ssh.load_plan(pam['path'], sha(pam['path']))


def test_historical_fences_recheck_anchor_pin_without_clock_sampling(pam, birth_clock, monkeypatch):
    pam['plan']['clock_anchor'] = birth_clock['plan']['clock_anchor']
    monkeypatch.setattr(ssh, 'clock_sample', lambda budget: pytest.fail('historical clock sample'))
    assert ssh.fences(pam['plan'])['clock_anchor'] == pam['plan']['clock_anchor']
    birth_clock['path'].write_bytes(birth_clock['path'].read_bytes()+b' ')
    with pytest.raises(ValueError, match='AUTHENTICATION_CLOCK_ANCHOR_PIN'):
        ssh.fences(pam['plan'])
