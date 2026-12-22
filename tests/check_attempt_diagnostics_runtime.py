"""Run authenticated diagnostics regressions against an exact serving candidate ZIP."""
import argparse
import ast
import hashlib
import http.client
import json
from pathlib import Path
import sys
import tempfile
import threading
import types
import fcntl
from contextlib import contextmanager


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    archive = args.archive.resolve()
    if hashlib.sha256(archive.read_bytes()).hexdigest() != args.expected_sha256:
        parser.error('Candidate archive pin mismatch')
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(archive))
    from control.friends import access, diagnostics, support_ids
    from device_identity.device import DeviceIdentity
    diagnostics.validate(args.report.read_text())
    # Reuse only the two enrollment/proof fixture functions. The helper module's
    # operator administration imports are intentionally absent from a serving ZIP.
    source = ast.parse((root / 'tests/test_support_ids.py').read_bytes())
    helper = types.ModuleType('test_support_ids')
    helper.DeviceIdentity, helper.support_ids = DeviceIdentity, support_ids
    selected = [node for node in source.body if isinstance(node, ast.FunctionDef) and node.name in {'proof', 'enroll'}]
    assert len(selected) == 2
    exec(compile(ast.Module(body=selected, type_ignores=[]), 'test_support_ids.fixture', 'exec'), helper.__dict__)
    sys.modules[helper.__name__] = helper
    import pytest
    code = pytest.main(['-q', str(root / 'tests/test_online_diagnostics.py')])
    modules = ('control.friends.diagnostics', 'control.friends.access', 'control.friends.referrals',
               'control.friends.support_ids', 'device_identity.device')
    for name in modules:
        assert sys.modules[name].__file__.startswith(str(archive) + '/'), name
    # Exercise retained capture admission and non-daemon retention termination.
    entered, exited = threading.Event(), threading.Event()
    class Gate:
        @contextmanager
        def operation(self):
            entered.set()
            try:
                yield
            finally:
                exited.set()
    with tempfile.TemporaryDirectory() as temporary:
        worker = diagnostics.start_retention(Path(temporary) / 'absent.sqlite', capture_gate=Gate())
        try:
            assert entered.wait(2) and exited.wait(2)
            assert not worker.worker.daemon
        finally:
            worker.set()
            worker.join()
        assert not worker.worker.is_alive()
    assert sys.modules['control.friends.http_lifecycle'].__file__.startswith(str(archive) + '/')
    import friends_http
    from control.capture_gate import Gate as RuntimeGate, GateError, initialize
    from control.friends.http_lifecycle import DrainingHTTPServer
    assert friends_http.__file__.startswith(str(archive) + '/')
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        initialize(directory / 'gate')
        retained = directory / 'gate/pending' / ('a' * 32)
        retained.write_bytes(b'prior uncertain operation; preserve\n')
        retained.chmod(0o600)
        friends_http.ROOT = directory
        friends_http.access = access.Access(directory / 'access.db')
        friends_http.access.initialize()
        friends_http.capture_gate = RuntimeGate(directory / 'gate')
        server = DrainingHTTPServer(('127.0.0.1', 0), friends_http.Handler)
        thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=.02))
        thread.start()
        def post(path, value):
            connection = http.client.HTTPConnection(*server.server_address, timeout=3)
            try:
                connection.request('POST', path, json.dumps(value), {'Content-Type': 'application/json'})
                response = connection.getresponse()
                raw = response.read(65537)
                assert len(raw) <= 65536
                return response.status, json.loads(raw)
            finally:
                connection.close()
        try:
            for legacy in (True, False):
                device, support = helper.enroll(friends_http.access)
                report = json.loads(args.report.read_text())
                if legacy:
                    report.pop('attempt')
                    report['version_code'] = 126
                raw = json.dumps(report, separators=(',', ':'))
                status, response = post('/friends/challenge', dict(public_identity=device.public_identity,
                    wireguard_public_key=device.wireguard_public_key, purpose='diagnostics:' + hashlib.sha256(raw.encode()).hexdigest(), invitation=''))
                assert status == 200
                payload = dict(proof=device.prove_transport_key(response['challenge']), report=raw)
                assert post('/friends/device/diagnostics', payload)[0] == 200
                assert post('/friends/device/diagnostics', payload)[0] == 403
                assert diagnostics.read(directory / 'diagnostics.sqlite', support, int(__import__('time').time()))['report'] == report
            assert post('/friends/device/diagnostics', {})[0] == 403
            with (directory / 'gate/operations.lock').open('rb') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                assert post('/friends/device/diagnostics', {})[0] == 503
            assert list((directory / 'gate/pending').iterdir()) == [retained]
            with pytest.raises(GateError, match='UNSETTLED_OPERATION'):
                with friends_http.capture_gate.drain(1):
                    raise AssertionError('Historical uncertainty cannot qualify a capture')
        finally:
            server.shutdown()
            thread.join(3)
            server.server_close()
        assert not thread.is_alive()
        assert retained.read_bytes() == b'prior uncertain operation; preserve\n'
    print(json.dumps(dict(candidate_sha256=args.expected_sha256, pytest_exit=code,
                         exact_runtime_modules=True, java_report=True, capture_retention_join=True,
                         http_old_new_acceptance_replay_and_capture_gate=True,
                         graceful_http_drain_preserves_uncertain_history=True)))
    raise SystemExit(code)


if __name__ == '__main__':
    main()
