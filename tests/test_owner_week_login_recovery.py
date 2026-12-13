import ast
import copy
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from scripts import owner_week_login_sandbox as login


def test_pinned_loginctl_does_not_split_comma_properties(tmp_path):
    image = os.environ.get('FC_TEST_PUBLICATION_IMAGE')
    if not image:
        pytest.skip('Pinned networkless image required')
    library = tmp_path / 'trace.so'
    source = Path(__file__).parent / 'fixtures/owner_week_sandbox/loginctl_property_trace.c'
    subprocess.run(['cc', '-shared', '-fPIC', '-o', str(library), str(source), '-ldl'], check=True)
    prefix = ['docker', 'run', '--rm', '--network', 'none', '--read-only', '-v', str(library) + ':/trace.so:ro',
              '-e', 'LD_PRELOAD=/trace.so', '--entrypoint', '/usr/bin/loginctl', image, 'show-user', '993']
    for arguments, expected in [(['-p', 'Sessions,Linger,State'], ['Sessions,Linger,State']),
        (['-p', 'Sessions', '-p', 'Linger', '-p', 'State'], ['Sessions', 'Linger', 'State'])]:
        result = subprocess.run(prefix + arguments, capture_output=True, timeout=20)
        traced = [line.partition('=')[2] for line in result.stderr.decode().splitlines() if line.startswith('PROPERTY_ARGUMENT=')]
        assert traced == expected
        assert result.returncode != 0


@pytest.fixture(scope='module')
def baseline():
    source = subprocess.check_output(['git', 'show', 'c4cfb9b6a5f84643ab8910b638bc67610e3f6a18:scripts/owner_week_login_sandbox.py'])
    tree = ast.parse(source)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ('functional_acceptance', 'readback')]
    namespace = dict(login.__dict__)
    exec(compile(tree, '<accepted-baseline>', 'exec'), namespace)
    return namespace


def test_original_accepts_duplicate_empty_receipts(baseline):
    attempt = dict(status='PASS', before={'status': 'PASS'}, after={'status': 'PASS'},
        routes={node: dict(record=None, independent_receiver=None, chain={'gateway': node}) for node in login.core.NODES})
    outcome = dict(login=dict(status='PASS', attempts=[attempt, attempt], ended=[{'status': 'PASS'}] * 2,
        repeated=[{'status': 'PASS'}] * 2), predecessor_before=dict.fromkeys(login.core.NODES),
        predecessor_after=dict.fromkeys(login.core.NODES))
    assert baseline['functional_acceptance'](outcome) == 'PASS'
    assert login.functional_acceptance(outcome) == 'NOT_ACCEPTED'


def test_original_comma_property_readback_refuses_empty_success(baseline, tmp_path, monkeypatch):
    marker = tmp_path / 'marker.json'
    marker.write_text('{"settings_sha256":"test"}')
    baseline.update(MARKER=marker, JOURNAL=tmp_path / 'journal',
        as_user=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=b'{}'))
    calls = []
    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
    monkeypatch.setattr(login.sandbox, 'run', run)
    monkeypatch.setattr(login.sandbox, 'unit_state', lambda *args, **kwargs: {})
    with pytest.raises(login.core.Rejected, match='LOGIN_PAM_SESSION_COUNT'):
        baseline['readback']()
    assert calls == [['loginctl', 'show-user', '993', '-p', 'Sessions,Linger,State']]


def test_original_total_count_rejects_user_plus_manager(baseline, tmp_path, monkeypatch):
    marker = tmp_path / 'marker.json'
    marker.write_text('{"settings_sha256":"test"}')
    baseline.update(MARKER=marker, JOURNAL=tmp_path / 'journal',
        as_user=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=b'{}'))
    monkeypatch.setattr(login.sandbox, 'run', lambda *args, **kwargs:
        SimpleNamespace(returncode=0, stdout=b'Sessions=1 2\nLinger=no\nState=active\n'))
    monkeypatch.setattr(login.sandbox, 'unit_state', lambda *args, **kwargs: {})
    with pytest.raises(login.core.Rejected, match='LOGIN_PAM_SESSION_COUNT'):
        baseline['readback']()


@pytest.mark.parametrize('code,stdout,reason', [
    (1, b'', 'COMMAND_ERROR'), (0, b'', 'EMPTY_RESPONSE'),
    (0, b'Linger=no\nState=active\n', 'MISSING_PROPERTY'),
    (0, b'Linger=no\nLinger=yes\n', 'MALFORMED_RESPONSE'),
    (0, b'not-a-property\n', 'MALFORMED_RESPONSE')])
def test_loginctl_distinct_diagnostics(monkeypatch, code, stdout, reason):
    monkeypatch.setattr(login.sandbox, 'run', lambda *args, **kwargs: SimpleNamespace(returncode=code, stdout=stdout))
    observations = []
    with pytest.raises(login.core.Rejected, match=reason):
        login.login_properties('user', 993, login.USER_PROPERTIES, observations)
    assert observations[0]['returncode'] == code and observations[0]['parse'] == reason
    assert observations[0]['argv'] == ['loginctl', 'show-user', '993', '-p', 'Sessions', '-p', 'Linger', '-p', 'State']


def sessions_fixture(manager_class='manager-early'):
    user = dict(Sessions='1 2', Linger='no', State='active')
    sessions = {'1': dict(Class='user', Id='1', User='993', Name='fc-login', Service='sshd', Remote='yes', Leader='100', State='active'),
        '2': dict(Class=manager_class, Id='2', User='993', Name='fc-login', Service='systemd-user', Remote='no', Leader='200', State='active')}
    manager = dict(read_returncode=0, ActiveState='active', SubState='running', MainPID='200', InvocationID='a' * 32)
    return user, sessions, manager


def fake_bind(session, manager, sshd):
    cgroup = '/user.slice/session-' + session['Id'] + '.scope' if session['Class'] == 'user' else '/user.slice/user@993.service'
    return dict(pid=int(session['Leader']), starttime='99', cgroup=cgroup, ancestors=[80, 200], uids=[993] * 4)


@pytest.mark.parametrize('manager_class', ['manager', 'manager-early'])
@pytest.mark.parametrize('reverse', [False, True])
def test_one_user_plus_service_session(manager_class, reverse):
    user, sessions, manager = sessions_fixture(manager_class)
    if reverse:
        user['Sessions'] = '2 1'
        sessions = dict(reversed(list(sessions.items())))
    result = login.validate_sessions(user, sessions, manager, {}, fake_bind)
    assert result['session']['Id'] == '1' and result['manager_sessions'][0]['Class'] == manager_class


@pytest.mark.parametrize('defect', ['two_users', 'only_manager', 'foreign_uid', 'unknown_class', 'missing',
    'wrong_service', 'remote_no', 'bad_leader', 'closed', 'linger', 'extra', 'no_session'])
def test_session_ambiguity_and_missing_fail_closed(defect):
    user, sessions, manager = sessions_fixture()
    if defect == 'two_users':
        sessions['2'] = dict(sessions['1'], Id='2')
    elif defect == 'only_manager':
        del sessions['1']
        user['Sessions'] = '2'
    elif defect == 'foreign_uid':
        sessions['1']['User'] = '994'
    elif defect == 'unknown_class':
        sessions['2']['Class'] = 'background'
    elif defect == 'missing':
        del sessions['1']['Leader']
    elif defect == 'wrong_service':
        sessions['1']['Service'] = 'runuser'
    elif defect == 'remote_no':
        sessions['1']['Remote'] = 'no'
    elif defect == 'bad_leader':
        sessions['1']['Leader'] = '-1'
    elif defect == 'closed':
        sessions['1']['State'] = 'closing'
    elif defect == 'linger':
        user['Linger'] = 'yes'
    elif defect == 'extra':
        user['Sessions'] += ' 3'
    else:
        user['Sessions'] = ''
    with pytest.raises(login.core.Rejected):
        login.validate_sessions(user, sessions, manager, {}, fake_bind)


def test_disappearing_session_preserves_first_observation(monkeypatch):
    saved = []
    replies = iter([SimpleNamespace(returncode=0, stdout=b'Sessions=1\nLinger=no\nState=active\n'),
                    SimpleNamespace(returncode=1, stdout=b'')])
    monkeypatch.setattr(login.sandbox, 'run', lambda *args, **kwargs: next(replies))
    monkeypatch.setattr(login.sandbox, 'save', lambda path, value: saved.append(copy.deepcopy(value)))
    with pytest.raises(login.core.Rejected, match='COMMAND_ERROR'):
        login.pam_observation({})
    assert saved[0]['status'] == 'UNKNOWN' and saved[0]['first_refusal'] == 'LOGINCTL_COMMAND_ERROR'
    assert saved[0]['commands'][0]['properties']['Sessions'] == '1'


def test_ready_wait_never_dispatches(monkeypatch, tmp_path):
    observed = dict(status='PASS', observation={'process': {'pid': 42}})
    monkeypatch.setattr(login, 'readback', lambda: observed)
    monkeypatch.setattr(Path, 'read_bytes', lambda path: b'{}')
    calls = []
    def chain(spec, node, process):
        calls.append(node)
        if node == 'nl2':
            raise login.core.Rejected('LOGIN_LISTENER')
        return {'gateway': node}
    monkeypatch.setattr(login, 'route_chain', chain)
    monkeypatch.setattr(login.sandbox, 'run', lambda *args, **kwargs: pytest.fail('readiness dispatched'))
    result = login.forwarding_ready()
    assert result['status'] == 'WAITING' and calls == ['nl1', 'nl2']


def test_ready_wrong_binding_is_not_waited_away(monkeypatch):
    monkeypatch.setattr(login, 'readback', lambda: dict(status='PASS', observation={'process': {}}))
    monkeypatch.setattr(Path, 'read_bytes', lambda path: b'{}')
    def broken(*args):
        raise login.core.Rejected('LOGIN_FORWARD_GENERATION')
    monkeypatch.setattr(login, 'route_chain', broken)
    with pytest.raises(login.core.Rejected, match='GENERATION'):
        login.forwarding_ready()


def test_logout_read_failure_not_exit_and_no_runuser(monkeypatch):
    monkeypatch.setitem(login.CLOSED_SESSIONS, 1, dict(acknowledged=True, returncode=0))
    calls, saved = [], []
    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=1, stdout=b'')
    monkeypatch.setattr(login.sandbox, 'run', run)
    monkeypatch.setattr(login.sandbox, 'save', lambda path, value: saved.append(value.copy()))
    monkeypatch.setattr(login, 'as_user', lambda *args, **kwargs: pytest.fail('logout created a session'))
    with pytest.raises(login.core.Rejected, match='LOGOUT_LIST_ERROR'):
        login.logout_observation(1, {}, {'Id': '1'})
    assert calls == [['loginctl', 'list-sessions', '--no-legend', '--no-pager']]
    assert saved[0]['status'] == 'UNKNOWN'


def test_ended_does_not_consume_pidfd_before_complete(monkeypatch):
    monkeypatch.setattr(login, 'guest_scope', lambda: None)
    monkeypatch.setattr(Path, 'is_file', lambda path: True)
    monkeypatch.setitem(login.OWNER_PIDFDS, 1, 987)
    monkeypatch.setattr(login, 'logout_observation', lambda *args: {'status': 'WAITING'})
    monkeypatch.setattr(login.os, 'close', lambda descriptor: pytest.fail('consumed early'))
    with pytest.raises(login.core.Rejected, match='LOGOUT_NOT_COMPLETE'):
        login.guest_action('login-ended', dict(attempt=1, process={}, session={}))
    assert login.OWNER_PIDFDS[1] == 987


@pytest.mark.parametrize('pending', [None, 'session', 'manager', 'owner', 'cgroup', 'agent', 'listener'])
def test_passive_logout_observes_every_resource_without_consuming_pidfd(monkeypatch, pending):
    monkeypatch.setitem(login.CLOSED_SESSIONS, 1, dict(acknowledged=True, returncode=0))
    monkeypatch.setitem(login.OWNER_PIDFDS, 1, 987)
    monkeypatch.setattr(login.select, 'poll', lambda: SimpleNamespace(register=lambda *args: None,
        poll=lambda *args: [] if pending == 'owner' else [(987, 1)]))
    monkeypatch.setattr(login, 'previous_process_gone', lambda previous: pending != 'owner')
    monkeypatch.setattr(login.sandbox, 'run', lambda *args, **kwargs:
        SimpleNamespace(returncode=0, stdout=b'1 993 fc-login\n' if pending == 'session' else b''))
    monkeypatch.setattr(login.sandbox, 'unit_state', lambda *args, **kwargs:
        dict(read_returncode=0, MainPID='20' if pending == 'manager' else '0',
             ActiveState='active' if pending == 'manager' else 'inactive', SubState='running' if pending == 'manager' else 'dead'))
    def read_text(path):
        if str(path).endswith('cgroup.procs'):
            return '42' if pending == 'cgroup' else ''
        if str(path) == '/proc/net/tcp':
            return 'header\n' + ('0: 0100007F:CBF4 0:0 0A\n' if pending == 'listener' else '')
        pytest.fail('unexpected read ' + str(path))
    def lstat(path):
        assert str(path) == login.AGENT
        if pending == 'agent':
            return object()
        raise FileNotFoundError()
    monkeypatch.setattr(Path, 'read_text', read_text)
    monkeypatch.setattr(Path, 'read_bytes', lambda path: b'{"ports":{"nl1":52212,"nl2":52196}}')
    monkeypatch.setattr(Path, 'lstat', lstat)
    monkeypatch.setattr(login.sandbox, 'save', lambda *args: None)
    monkeypatch.setattr(login, 'as_user', lambda *args: pytest.fail('created session'))
    monkeypatch.setattr(login.os, 'close', lambda descriptor: pytest.fail('consumed pidfd'))
    result = login.logout_observation(1, {'cgroup': '/test'}, {'Id': '1'})
    assert result['status'] == ('PASS' if pending is None else 'WAITING')
    assert login.OWNER_PIDFDS[1] == 987


def test_lost_ack_journal_stays_unknown_without_replay(tmp_path, monkeypatch):
    calls = []
    def request(action, **fields):
        calls.append(action)
        if action == 'stage':
            raise TimeoutError('response lost after dispatch')
        assert action == 'login-readback'
        return {'status': 'UNKNOWN'}
    with pytest.raises(TimeoutError):
        login.rehearse(SimpleNamespace(request=request), {}, tmp_path, {})
    result = json.loads((tmp_path / 'login-stage-0.result.json').read_bytes())
    assert calls == ['stage', 'login-readback']
    assert result['status'] == 'UNKNOWN' and result['acknowledged'] is False and result['dispatched'] is True
    with pytest.raises(FileExistsError):
        login.rehearse(SimpleNamespace(request=request), {}, tmp_path, {})
    assert calls == ['stage', 'login-readback']


@pytest.fixture
def complete_report():
    operation = 'preview-sandbox-qualified-new'
    paths = dict(owner_unit='owner.service', sockets={node: '/run/' + node for node in login.core.NODES},
        socket_units={node: node + '.socket' for node in login.core.NODES})
    expected = dict(operation=operation, issued_at=100, expires_at=604900, forward_expires_at=604899,
        runtime_sha256='e' * 64, ports={'nl1': 52212, 'nl2': 52196}, paths=paths)
    report = dict(status='PASS', binding=expected, attempts=[], repeated=[], ended=[])
    journal = {}
    for number in (1, 2):
        user, sessions, manager = sessions_fixture()
        sessions = {str(int(key) + 2 * number): dict(value, Id=str(int(key) + 2 * number)) for key, value in sessions.items()}
        user['Sessions'] = ' '.join(sessions)
        manager['InvocationID'] = str(number) * 32
        pam = dict(status='PASS', user=user, result=login.validate_sessions(user, sessions, manager, {}, fake_bind))
        pam.update(manager_process=dict(pid=200, starttime=str(80 + number)), sshd=dict(ActiveState='active', MainPID='80'))
        process = dict(pid=500 + number, starttime=str(200 + number), boot_id='a' * 8 + '-' + 'b' * 27,
            invocation=str(number + 3) * 32, uid=993, cgroup='/user.slice/user-993.slice/user@993.service/app.slice/owner.service',
            namespace={'inode': 42, 'device': 4}, config_sha256='c' * 64,
            **{name: expected[name] for name in ('operation', 'issued_at', 'expires_at', 'forward_expires_at', 'runtime_sha256')})
        process['unit'] = dict(MainPID=str(process['pid']), InvocationID=process['invocation'], ActiveState='active',
            SubState='running', ControlGroup=process['cgroup'], Id=paths['owner_unit'], ExecStart=
            '/home/fc-login/owner/owner-package/continuity_transport.py /home/fc-login/owner/owner-package/owner.json ' + 'c' * 64)
        authority_paths = dict(private=str(login.HOME / 'authority'), public=str(login.HOME / 'identity.pub'),
            plan=str(login.PACKAGE / 'plan.json'), config=str(login.PACKAGE / 'owner-package/owner.json'))
        authority = {name: dict(uid=993, gid=993, mode=0o400, sha256='c' * 64, path=authority_paths[name]) for name in authority_paths}
        observed = dict(status='PASS', process=process, authority=authority,
            agent=dict(uid=993, inode=77, device=4, signature_valid=True), launcher=dict(ActiveState='active', UnitFileState='enabled'),
            watchdog_sha256='f' * 64)
        invocation = str(number + 6) * 32
        observed['launcher']['InvocationID'] = invocation
        intent = dict(operation=operation, invocation=invocation, replay='FORBIDDEN', dispatched=False,
            **{name: expected[name] for name in ('issued_at', 'expires_at', 'forward_expires_at')})
        journal['launch-' + invocation + '.intent.json'] = intent
        journal['launch-' + invocation + '.dispatch.json'] = dict(intent, dispatched=True)
        journal['launch-' + invocation + '.result.json'] = dict(status='PASS', acknowledged=True, returncode=0,
            operation=operation, invocation=invocation, process=copy.deepcopy(process))
        before = dict(status='PASS', acknowledged=True, observation=observed, user_manager=manager, pam=pam,
            session=pam['result']['session'], journal=copy.deepcopy(journal))
        routes = {}
        for node in login.core.NODES:
            source = next(link[2] for link in login.sandbox.LINKS['RU'] if link[0] == node)
            record = dict(node=node.upper(), generation='new', action='fixture-read-only',
                connection=source + ' ' + str(40000 + number) + ' ' + login.sandbox.GATEWAYS[node] + ' 22', at=number)
            chain = dict(gateway=node, owner=process, socket=dict(inode=42, device=4), listener_inode='123',
                session=dict(pid=20 + number, start='66', expires_at=604899, descriptors=['socket:[123]']),
                forward=dict(operation=operation, generation='new', ancestors=[20 + number], watchdog_sha256='f' * 64),
                owner_client=dict(pid=600 + number, starttime='33'), socket_unit=dict(Id=paths['socket_units'][node],
                    ActiveState='active', Listen=paths['sockets'][node] + ' (Stream)'),
                proxy_unit=dict(ExecStart='proxy 127.0.0.1:' + str(expected['ports'][node])))
            routes[node] = dict(record=record, independent_receiver=copy.deepcopy(record), chain=chain,
                receiver_delta=dict(before=[], after=[json.dumps(record)]))
        report['attempts'].append(dict(status='PASS', attempt=number, before=before, after=copy.deepcopy(before), routes=routes,
            ssh_open=dict(status='DISPATCHED_NOT_YET_VERIFIED', pid=700 + number, starttime='11')))
        report['repeated'].append(dict(status='PASS', attempt=number, observation=copy.deepcopy(before),
            replies=[dict(status='PRESERVED', dispatched=False)] * 2))
        report['ended'].append(dict(status='PASS', attempt=number, process=process, session=before['session'],
            ssh_close=dict(acknowledged=True, returncode=0, pid=700 + number, starttime='11'), list_returncode=0, remaining_sessions=[],
            manager=dict(read_returncode=0, MainPID='0', ActiveState='inactive'),
            **{name: True for name in ('session_absent', 'pidfd_exited', 'old_process_gone', 'cgroup_empty',
                'manager_stopped', 'agent_socket_absent', 'listeners_absent')}))
    predecessor = {node: dict(report['attempts'][0]['routes'][node]['record'], generation='old') for node in login.core.NODES}
    report['final_receivers'] = {node: [predecessor[node], report['attempts'][0]['routes'][node]['record'],
        report['attempts'][1]['routes'][node]['record'], predecessor[node]] for node in login.core.NODES}
    return dict(login=report, predecessor_before=predecessor, predecessor_after=copy.deepcopy(predecessor))


def test_complete_offline_receipts_are_structurally_accepted_not_physical(complete_report):
    assert login.functional_acceptance(complete_report) == 'PASS'


def test_predecessor_transport_envelope_is_not_a_receiver_record(complete_report):
    for name in ('predecessor_before', 'predecessor_after'):
        for node in login.core.NODES:
            complete_report[name][node] = dict(complete_report[name][node], chain={'transport': 'separate-proof'})
    assert login.functional_acceptance(complete_report) == 'PASS'


def test_extra_receiver_dispatch_is_not_accepted(complete_report):
    complete_report['login']['final_receivers']['nl1'].append({'generation': 'new'})
    assert login.functional_acceptance(complete_report) == 'NOT_ACCEPTED'


@pytest.mark.parametrize('defect', ['unfinished', 'lost_ack', 'changed_prior', 'reused_launcher'])
def test_final_launch_journal_is_independently_checked(complete_report, defect):
    attempt = complete_report['login']['attempts'][1]
    before = attempt['before']
    journal = before['journal']
    terminal = next(name for name in journal if name.endswith('.result.json'))
    if defect == 'unfinished':
        del journal[terminal]
    elif defect == 'lost_ack':
        journal[terminal]['acknowledged'] = False
    elif defect == 'changed_prior':
        journal[terminal]['process']['pid'] += 1
    else:
        before['observation']['launcher']['InvocationID'] = '7' * 32
    attempt['after'] = copy.deepcopy(before)
    assert login.functional_acceptance(complete_report) == 'NOT_ACCEPTED'


@pytest.mark.parametrize('defect', ['duplicate', 'bool_attempt', 'missing_process', 'same_session', 'same_manager', 'same_owner',
    'foreign_operation', 'changed_authority', 'extended_expiry', 'null_record', 'no_independent', 'wrong_gateway',
    'wrong_generation', 'old_forward', 'wrong_socket', 'missing_delta', 'replay', 'not_ended', 'missing_pidfd', 'bad_agent'])
def test_incomplete_or_contradictory_receipts_never_pass(complete_report, defect):
    report = complete_report['login']
    first, second = report['attempts']
    process = second['before']['observation']['process']
    route = second['routes']['nl1']
    if defect == 'duplicate':
        report['attempts'][1] = copy.deepcopy(first)
    elif defect == 'bool_attempt':
        first['attempt'] = True
    elif defect == 'missing_process':
        del second['before']['observation']['process']
    elif defect == 'same_session':
        second['before']['session'] = first['before']['session']
    elif defect == 'same_manager':
        second['before']['user_manager']['InvocationID'] = first['before']['user_manager']['InvocationID']
    elif defect == 'same_owner':
        process['invocation'] = first['before']['observation']['process']['invocation']
    elif defect == 'foreign_operation':
        process['operation'] = 'foreign'
    elif defect == 'changed_authority':
        second['before']['observation']['authority']['private']['sha256'] = 'd' * 64
    elif defect == 'extended_expiry':
        process['expires_at'] += 1
    elif defect == 'null_record':
        route.update(record=None, independent_receiver=None)
    elif defect == 'no_independent':
        route['independent_receiver'] = None
    elif defect == 'wrong_gateway':
        route['record']['node'] = 'NL2'
    elif defect == 'wrong_generation':
        route['record']['generation'] = 'old'
    elif defect == 'old_forward':
        route['chain']['forward']['generation'] = 'old'
    elif defect == 'wrong_socket':
        route['chain']['socket_unit']['Id'] = 'foreign.socket'
    elif defect == 'missing_delta':
        route['receiver_delta']['after'] = []
    elif defect == 'replay':
        report['repeated'][1]['replies'][0]['dispatched'] = True
    elif defect == 'not_ended':
        report['ended'][1]['session_absent'] = False
    elif defect == 'missing_pidfd':
        report['ended'][0]['pidfd_exited'] = False
    else:
        second['before']['observation']['agent']['signature_valid'] = False
    assert login.functional_acceptance(complete_report) == 'NOT_ACCEPTED'
