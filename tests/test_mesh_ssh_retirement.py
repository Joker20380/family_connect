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
