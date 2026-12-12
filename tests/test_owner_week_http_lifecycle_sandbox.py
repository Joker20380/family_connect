import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import zipfile

import pytest

from scripts import owner_week_http_lifecycle_sandbox as lifecycle
from scripts import owner_week_http_sandbox as native


def lifetime_fixture(actual, properties, previous, monkeypatch):
    actual.update(starttime='200', read_starttime='200', final_starttime='200', boot_id='boot',
        invocation_id=properties['InvocationID'], effective_invocation=properties['InvocationID'], alive=True, stable_unit=True,
        cgroup=['0::/unit'], effective_interpreter_sha256=actual['interpreter_sha256'], effective_archive_sha256=native.HTTP_SHA,
        archive_executed=True, effective_sockets=copy.deepcopy(actual['sockets']), mounts=['/usr/bin/ssh', '/run/family-connect-http-ssh-original',
        '/run/fc-mesh-owner-control-20261202/nl1.sock', '/run/fc-mesh-owner-control-20261202/nl2.sock'],
        namespace=dict(method='NS_GET_MNTNS_ID', identifier=200, boot_id='boot', inode=7),
        controller_namespace=dict(method='NS_GET_MNTNS_ID', identifier=1, boot_id='boot'))
    properties.update(ActiveState='active', SubState='running', ControlGroup='/unit', members=[actual['pid']])
    previous['identity'].update(starttime='100', namespace=dict(method='NS_GET_MNTNS_ID', identifier=100, boot_id='boot', inode=7))
    monkeypatch.setattr(lifecycle, 'STATE', dict(old_completed=dict(processes_exited=True)))


@pytest.mark.parametrize('lost', ['life-release', 'life-finish'])
def test_lost_ack_never_repeats_dispatched_mutation(tmp_path, monkeypatch, lost):
    records = {node: [] for node in native.NODES}
    calls = []
    class Endpoint:
        def __init__(self, node=None): self.node = node
        def request(self, action, **arguments):
            calls.append(action)
            if action == 'http-readback': return dict(records=copy.deepcopy(records[self.node]))
            if action == 'life-register':
                records[arguments['node']].append(dict(returncode=0))
                return dict(status=200)
            if action == 'life-flight': records['nl1'].append(dict(returncode=0))
            if action == 'life-barrier': return dict(token='barrier')
            if action == 'life-child-exit': return dict(exited=True)
            if action == lost: raise TimeoutError('ACK_LOST_AFTER_DISPATCH')
            return {}
    result = lifecycle.rehearse(Endpoint(), {node.upper(): Endpoint(node) for node in native.NODES}, tmp_path)
    assert calls.count(lost) == 1
    assert result['status'] != 'PASS'


@pytest.mark.parametrize('inactive', [False, True])
def test_recycled_namespace_number_not_lifetime_identity(monkeypatch, inactive):
    monkeypatch.setattr(lifecycle.os, 'readlink', lambda path: 'parent-ns')
    settings = {name: '' for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'Environment', 'WorkingDirectory',
        'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'MemoryMax', 'TasksMax')}
    spec = dict(operation='new', wrapper_sha256='wrapper', interpreter_sha256='python', properties=settings)
    actual = dict(pid=20, mount_namespace='different' if inactive else 'recycled', wrapper_sha256='wrapper',
        parent_wrapper_sha256='wrapper', interpreter_sha256='python', archive_sha256=native.HTTP_SHA, sockets={})
    properties = dict(settings, **lifecycle.STOP, MainPID='20', InvocationID='new',
        ActiveState='inactive' if inactive else 'active', SubState='dead' if inactive else 'running',
        ControlGroup='' if inactive else '/unit', members=[] if inactive else [20])
    previous = dict(identity=dict(pid=10, mount_namespace='recycled'), unit=dict(InvocationID='old'))
    lifetime_fixture(actual, properties, previous, monkeypatch)
    if inactive:
        properties.update(ActiveState='inactive', SubState='dead', ControlGroup='', members=[])
        with pytest.raises(Exception): lifecycle.verify_process(actual, spec, dict(operation='new'), properties, {}, previous)
    else:
        lifecycle.verify_process(actual, spec, dict(operation='new'), properties, {}, previous)


@pytest.mark.parametrize('defect', ['active', 'pid', 'child', 'failed', 'pending', 'valid'])
def test_rebind_requires_completed_old_unit_and_exact_pending(defect):
    stopped = dict(ActiveState='inactive', MainPID='0', Result='success', ExecMainStatus='0', members=[])
    original = {'historical': {'sha256': 'unchanged'}}
    current = copy.deepcopy(original)
    if defect == 'active': stopped['ActiveState'] = 'deactivating'
    if defect == 'pid': stopped['MainPID'] = '12'
    if defect == 'child': stopped['members'] = [13]
    if defect == 'failed': stopped['ExecMainStatus'] = '1'
    if defect == 'pending': current['new'] = {}
    if defect == 'valid':
        lifecycle.verify_rebind(stopped, current, original)
    else:
        with pytest.raises(Exception): lifecycle.verify_rebind(stopped, current, original)
    assert original == {'historical': {'sha256': 'unchanged'}}


@pytest.mark.parametrize('defect', ['wrapper', 'socket', 'generation', 'pid', 'namespace', 'invocation', 'stop', 'valid',
    'inactive', 'missing-member', 'pid-reuse', 'process-lost', 'boot', 'old-alive', 'controller-namespace', 'mount', 'interpreter'])
def test_new_process_proofs_reject_foreign_and_stale(defect, monkeypatch):
    monkeypatch.setattr(lifecycle.os, 'readlink', lambda path: 'parent-ns')
    settings = {name: '' for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'Environment', 'WorkingDirectory',
        'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'MemoryMax', 'TasksMax')}
    spec = dict(operation='new', wrapper_sha256='new-wrapper', interpreter_sha256='python', properties=settings)
    actual = dict(pid=20, mount_namespace='new-ns', wrapper_sha256='new-wrapper', parent_wrapper_sha256='new-wrapper',
        interpreter_sha256='python', archive_sha256=native.HTTP_SHA, sockets={'nl1': dict(inode=20, device=1)})
    properties = dict(settings, **lifecycle.STOP, MainPID='20', InvocationID='new-invocation')
    previous = dict(identity=dict(pid=10, mount_namespace='old-ns'), unit=dict(InvocationID='old-invocation'))
    lifetime_fixture(actual, properties, previous, monkeypatch)
    sockets = copy.deepcopy(actual['sockets'])
    generation = dict(operation='new')
    if defect == 'wrapper': actual['parent_wrapper_sha256'] = 'foreign'
    if defect == 'socket': actual['sockets']['nl1']['inode'] = 30
    if defect == 'generation': generation['operation'] = 'old'
    if defect == 'pid': actual['pid'] = 10; properties['MainPID'] = '10'; actual.update(starttime='100', read_starttime='100', final_starttime='100'); properties['members'] = [10]
    if defect == 'namespace': actual['namespace']['identifier'] = 100
    if defect == 'invocation': properties['InvocationID'] = 'old-invocation'
    if defect == 'stop': properties['SendSIGKILL'] = 'yes'
    if defect == 'inactive': properties['ActiveState'] = 'inactive'
    if defect == 'missing-member': properties['members'] = []
    if defect == 'pid-reuse': actual['final_starttime'] = '201'
    if defect == 'process-lost': actual['alive'] = False
    if defect == 'boot': actual['boot_id'] = 'other-boot'
    if defect == 'old-alive': lifecycle.STATE['old_completed']['processes_exited'] = False
    if defect == 'controller-namespace': actual['namespace']['identifier'] = 1
    if defect == 'mount': actual['mounts'] = []
    if defect == 'interpreter': actual['effective_interpreter_sha256'] = 'other'
    if defect == 'valid': lifecycle.verify_process(actual, spec, generation, properties, sockets, previous)
    else:
        with pytest.raises(Exception): lifecycle.verify_process(actual, spec, generation, properties, sockets, previous)


def test_partial_switch_cannot_be_replayed(monkeypatch):
    monkeypatch.setattr(lifecycle, 'STATE', dict(proofs={'old': {}}, stage='STARTING_new'))
    with pytest.raises(Exception, match='HTTP_SWITCH_NOT_READY'):
        lifecycle.start('new')
    with pytest.raises(Exception, match='HTTP_START_REPLAY_FORBIDDEN'):
        lifecycle.start('old')


def test_finish_does_not_repeat_unknown_systemctl_stop(tmp_path, monkeypatch):
    from scripts import owner_week_service_sandbox as sandbox
    calls = []
    def dispatched(arguments):
        calls.append(arguments)
        assert (tmp_path / 'life-old-stop.intent.json').exists()
        raise TimeoutError('LOST_STOP_ACK')
    monkeypatch.setattr(lifecycle, 'STATE', dict(current_generation='old'))
    monkeypatch.setattr(lifecycle, 'TEST', tmp_path)
    monkeypatch.setattr(sandbox, 'run', dispatched)
    with pytest.raises(TimeoutError): lifecycle.stop_once()
    lifecycle.stop_once()
    assert len(calls) == 1 and lifecycle.STATE['stop_attempts']['old']['acknowledged'] is False


def test_observation_survives_failure_without_accepted_proof(tmp_path, monkeypatch):
    monkeypatch.setattr(lifecycle, 'TEST', tmp_path)
    monkeypatch.setattr(native, 'ROOT', tmp_path)
    monkeypatch.setattr(lifecycle, 'STATE', dict(proofs={}))
    with pytest.raises(FileNotFoundError): lifecycle.observe_process('old', {}, {})
    observation = json.loads((tmp_path / 'life-old-observation.json').read_bytes())
    assert observation['status'] == observation['unit'] == 'UNKNOWN'
    assert 'first_failure' in observation and not lifecycle.STATE['proofs']
    assert not (tmp_path / 'life-old-proof.json').exists()


def test_namespace_descriptor_uses_kernel_id_or_live_fstat():
    with open('/proc/self/ns/mnt', 'rb') as descriptor:
        value = lifecycle.namespace_identity(descriptor.fileno())
        assert value['boot_id'] and value['identifier']
        assert value == lifecycle.namespace_identity(descriptor.fileno())


def test_namespace_fallback_is_live_descriptor(monkeypatch):
    def unsupported(*arguments): raise OSError(lifecycle.errno.ENOTTY, 'unsupported')
    monkeypatch.setattr(lifecycle.fcntl, 'ioctl', unsupported)
    with open('/proc/self/ns/mnt', 'rb') as descriptor:
        value = lifecycle.namespace_identity(descriptor.fileno())
        assert value['method'] == 'held-fstat'
        assert value['identifier'] == [os.fstat(descriptor.fileno()).st_dev, os.fstat(descriptor.fileno()).st_ino]


def test_pidfd_observes_exit_without_retaining_process():
    process = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(.1)'])
    descriptor = os.pidfd_open(process.pid)
    try:
        assert not lifecycle.exited(descriptor)
        process.wait(timeout=2)
        assert lifecycle.exited(descriptor)
    finally:
        os.close(descriptor)
        if process.poll() is None: process.terminate(); process.wait(timeout=2)


@pytest.mark.parametrize('defect', ['old-forwarding', 'receiver', 'after', 'unknown', 'valid'])
def test_generation_is_bound_to_actual_owner_flow_not_spec_label(defect):
    chain = dict(port=44, listener_inode='22', session={}, owner={}, forward=dict(operation='new-operation', generation='new'),
        gateway='nl1', owner_client=dict(pid=20, starttime='30'))
    dispatch = dict(status='PASS', before=copy.deepcopy(chain), after=copy.deepcopy(chain),
        flows=[dict(connection='10.1.1.1 555 185.10.158.212 22', owner_client=chain['owner_client'])])
    record = dict(node='nl1', operation='arbitrary-label', connection='10.1.1.1 555 185.10.158.212 22')
    if defect == 'old-forwarding': dispatch['before']['forward']['generation'] = 'old'
    if defect == 'receiver': record['connection'] = 'wrong'
    if defect == 'after': dispatch['after']['listener_inode'] = 'other'
    if defect == 'unknown': dispatch['status'] = 'UNKNOWN'
    if defect == 'valid': lifecycle.verify_dispatch(record, dispatch, dict(chains=dict(nl1=chain)), 'new-operation', 'nl1', 'new')
    else:
        with pytest.raises(Exception): lifecycle.verify_dispatch(record, dispatch, dict(chains=dict(nl1=chain)), 'new-operation', 'nl1', 'new')


@pytest.mark.parametrize('functional', ['PASS', 'UNKNOWN', 'FAIL', 'NOT_RUN'])
def test_functional_result_does_not_hide_retained_unknown_authority(functional):
    from scripts import owner_week_service_sandbox as sandbox
    outcome = dict(status='TRANSPORT_QUALIFIED_NATIVE_HTTP_LIFECYCLE_PASS', process_cleanup=True,
        selected_native_consumer='http-lifecycle', native_consumers={'http-lifecycle': functional},
        http_lifecycle=dict(status=functional), diagnostic_roles=list(sandbox.ROLES),
        packet_evidence=dict(status='PASS', captures=sorted(sandbox.CAPTURES), frames_per_capture=6),
        flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=False, unknown_images_retained=True)
    result = sandbox.final_classification(0, outcome, cleanup)
    assert result['http_lifecycle_functional_acceptance'] == functional
    assert result['runtime_cleanup'] == result['transport_qualification'] == 'PASS'
    assert result['overall_acceptance'] == result['test_authority_removal'] == 'NOT_ACCEPTED'
    assert result['launcher_exit_code'] == 1 and sandbox.preserve_unknown_images(outcome)


def test_pinned_runtime_loopback_pending_and_admission(tmp_path):
    archive = os.environ.get('FC_TEST_HTTP_RUNTIME')
    if not archive or not Path(archive).is_file(): pytest.skip('installed archive required')
    assert hashlib.sha256(Path(archive).read_bytes()).hexdigest() == native.HTTP_SHA
    with zipfile.ZipFile(archive) as source:
        assert b'capture_output=True,timeout=15' in source.read('friends_http.py')
        for name in ('control/capture_gate.py', 'control/friends/http_lifecycle.py'):
            assert source.read(name) == Path(name).read_bytes()
    program = r'''
import json,sys,subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler
sys.path.insert(0,sys.argv[1])
from control import capture_gate
from control.friends import http_lifecycle
root=Path(sys.argv[2]);gate=capture_gate.initialize(root/'gate')
assert capture_gate.__file__.startswith(sys.argv[1]+'/')
assert http_lifecycle.__file__.startswith(sys.argv[1]+'/')
with gate.drain(.1):pass
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_POST(self):
  status=200
  try:
   with gate.operation():
    if self.path=='/external-register-failure':
     with capture_gate.external_operation():subprocess.run(['/usr/bin/false'],check=True)
  except Exception:status=503
  self.send_response(status);self.send_header('Content-Length','0');self.end_headers()
original=http_lifecycle.DrainingHTTPServer.server_activate
def activated(server):
 original(server);(root/'port').write_text(str(server.server_port))
http_lifecycle.DrainingHTTPServer.server_activate=activated
http_lifecycle.serve(('127.0.0.1',0),Handler,())
'''
    process = subprocess.Popen([sys.executable, '-I', '-c', program, archive, str(tmp_path)], stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 5
        while not (tmp_path / 'port').exists():
            assert process.poll() is None, process.stderr.read().decode()
            assert time.monotonic() < deadline
            time.sleep(.01)
        port = int((tmp_path / 'port').read_text())
        from control.capture_gate import Gate, GateError, Busy
        gate = Gate(tmp_path / 'gate')
        def post(path):
            connection = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
            try: connection.request('POST', path); return connection.getresponse().status
            finally: connection.close()
        with gate.drain(.2): assert post('/ok') == 503
        with gate.operation():
            isolated = subprocess.run([sys.executable, '-I', '-c',
                "import sys;sys.path.insert(0,sys.argv[1]);from control.capture_gate import Gate;\nwith Gate(sys.argv[2]).drain(.05):pass",
                archive, str(tmp_path / 'gate')], capture_output=True, timeout=2)
            assert b'DRAIN_TIMEOUT' in isolated.stderr
        assert post('/external-register-failure') == 503
        baseline = {path.name: path.read_bytes() for path in (tmp_path / 'gate/pending').iterdir()}
        assert len(baseline) == 1
        assert post('/ok') == 200
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=5) == 0
        with pytest.raises(ConnectionRefusedError): socket.create_connection(('127.0.0.1', port), timeout=.2)
        assert baseline == {path.name: path.read_bytes() for path in (tmp_path / 'gate/pending').iterdir()}
        with pytest.raises(GateError, match='UNSETTLED_OPERATION'), gate.drain(.1): pass
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
            process.wait(timeout=5)
        process.stderr.close()
