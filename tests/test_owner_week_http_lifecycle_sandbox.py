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


@pytest.mark.parametrize('defect', ['wrapper', 'socket', 'generation', 'pid', 'namespace', 'invocation', 'stop', 'valid'])
def test_new_process_proofs_reject_foreign_and_stale(defect, monkeypatch):
    monkeypatch.setattr(lifecycle.os, 'readlink', lambda path: 'parent-ns')
    settings = {name: '' for name in ('User', 'Group', 'SupplementaryGroups', 'PrivateUsers', 'Environment', 'WorkingDirectory',
        'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'NoNewPrivileges', 'MemoryMax', 'TasksMax')}
    spec = dict(operation='new', wrapper_sha256='new-wrapper', interpreter_sha256='python', properties=settings)
    actual = dict(pid=20, mount_namespace='new-ns', wrapper_sha256='new-wrapper', parent_wrapper_sha256='new-wrapper',
        interpreter_sha256='python', archive_sha256=native.HTTP_SHA, sockets={'nl1': dict(inode=20, device=1)})
    properties = dict(settings, **lifecycle.STOP, MainPID='20', InvocationID='new-invocation')
    previous = dict(identity=dict(pid=10, mount_namespace='old-ns'), unit=dict(InvocationID='old-invocation'))
    sockets = copy.deepcopy(actual['sockets'])
    generation = dict(operation='new')
    if defect == 'wrapper': actual['parent_wrapper_sha256'] = 'foreign'
    if defect == 'socket': actual['sockets']['nl1']['inode'] = 30
    if defect == 'generation': generation['operation'] = 'old'
    if defect == 'pid': actual['pid'] = 10; properties['MainPID'] = '10'
    if defect == 'namespace': actual['mount_namespace'] = 'old-ns'
    if defect == 'invocation': properties['InvocationID'] = 'old-invocation'
    if defect == 'stop': properties['SendSIGKILL'] = 'yes'
    if defect == 'valid': lifecycle.verify_process(actual, spec, generation, properties, sockets, previous)
    else:
        with pytest.raises(Exception): lifecycle.verify_process(actual, spec, generation, properties, sockets, previous)


def test_partial_switch_cannot_be_replayed(monkeypatch):
    monkeypatch.setattr(lifecycle, 'STATE', dict(proofs={'old': {}}, stage='STARTING_new'))
    with pytest.raises(Exception, match='HTTP_SWITCH_NOT_READY'):
        lifecycle.start('new')
    with pytest.raises(Exception, match='HTTP_START_REPLAY_FORBIDDEN'):
        lifecycle.start('old')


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
