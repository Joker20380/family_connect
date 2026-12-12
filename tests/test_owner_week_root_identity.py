import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import owner_week_root_sandbox as native
from scripts import owner_week_service_sandbox as sandbox


class RootIdentityTests(unittest.TestCase):
    def test_rejection_flushes_raw_identity_before_imports_or_dispatch(self):
        class Output(io.StringIO):
            flushed = False

            def flush(self):
                self.flushed = True

        for consumer in native.CLIENTS:
            output = Output()
            with self.subTest(consumer=consumer), patch.object(native, 'imports') as imports, \
                    patch.object(os, 'getuid', return_value=0), patch.object(os, 'geteuid', return_value=0), \
                    patch.object(os, 'getgid', return_value=0), patch.object(os, 'getegid', return_value=0), \
                    patch.object(os, 'getgroups', return_value=[123]), patch.object(sys, 'stderr', output):
                with self.assertRaisesRegex(native.core.Rejected, 'ROOT_CLIENT_IDENTITY'):
                    native.client(consumer, 'positive')
                imports.assert_not_called()
            event = json.loads(output.getvalue())
            self.assertTrue(output.flushed)
            self.assertEqual(event, dict(event='ROOT_CLIENT_IDENTITY', consumer=consumer, pid=os.getpid(),
                                        uid=0, euid=0, gid=0, egid=0, groups=[123]))

    def test_failed_unit_without_client_json_keeps_properties_exit_and_journal(self):
        for start_code in (0, 1):
            with self.subTest(start_code=start_code), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                key = folder / 'key'
                key.write_bytes(b'fixture')
                properties = dict(User='root', Group='', SupplementaryGroups='', PrivateUsers='no')
                spec = dict(operation='test', consumers=dict(renewal=dict(properties=properties,
                            transition=dict(override_b64=''))))
                generation = dict(paths=dict(sockets={}))
                state = 'User=root\nGroup=\nSupplementaryGroups=\nPrivateUsers=no\nExecMainCode=1\nExecMainStatus=1\n'
                journal = '{"event":"ROOT_CLIENT_IDENTITY","uid":0,"groups":[123]}\n'
                calls = []

                def run(arguments, **kwargs):
                    calls.append(arguments)
                    if arguments[:2] == ['systemctl', 'show']:
                        for name in (*properties, 'ExecMainCode', 'ExecMainStatus', 'Result'):
                            self.assertIn(name, arguments[-1].split(','))
                        return subprocess.CompletedProcess(arguments, 0, state.encode())
                    if arguments[0] == 'journalctl':
                        return subprocess.CompletedProcess(arguments, 0, journal.encode())
                    return subprocess.CompletedProcess(arguments, start_code if arguments[1] == 'start' else 0, b'')

                original_read = Path.read_bytes

                def read(path):
                    if str(path) == '/opt/fc-test/root.json':
                        return json.dumps(spec).encode()
                    if str(path) == '/opt/fc-test/new.json':
                        return json.dumps(generation).encode()
                    return original_read(path)

                with patch.object(native, 'KEY', str(key)), patch.object(native, 'PRIVATE', str(folder)), \
                        patch.object(Path, 'read_bytes', read), patch.object(sandbox, 'guest_boundary', return_value='RU'), \
                        patch.object(sandbox, 'put'), patch.object(sandbox, 'save'), patch.object(sandbox, 'run', run), \
                        patch.object(sandbox, 'route_chain', return_value={}), \
                        patch.object(native.time, 'monotonic', side_effect=[0, 31]):
                    result = native.qualify('renewal')
                self.assertEqual(result['cases'], {})
                self.assertEqual(result['first_failure'], dict(mode='positive', start_returncode=start_code,
                                                              unit=state, journal=journal))
                result['first_failure'] = 'ROOT_NATIVE_CLIENT_FAILED:renewal:nl1'
                persisted = json.loads(json.dumps(result))
                self.assertEqual(persisted['unit_failure'], dict(mode='positive', start_returncode=start_code,
                                                               unit=state, journal=journal))
                self.assertTrue(result['binding_restored'])
                self.assertEqual(sum(arguments[1] == 'start' for arguments in calls), 1)
                self.assertIn(['systemctl', 'stop', 'fc-native-renewal-qualification.service'], calls)

    @unittest.skipUnless(os.geteuid() == 0, 'real credential changes require an isolated root environment')
    def test_real_child_credentials(self):
        cases = [('empty', [], None, True), ('root', [0], None, True),
                 ('foreign', [0, 123], None, False),
                 ('uid', [], 'os.setresuid(123, 0, 0)', False),
                 ('euid', [], 'os.setresuid(0, 123, 0)', False),
                 ('gid', [], 'os.setresgid(123, 0, 0)', False),
                 ('egid', [], 'os.setresgid(0, 123, 0)', False)]
        for name, groups, change, accepted in cases:
            code = '\n'.join(['import os, subprocess', 'from scripts.owner_week_root_sandbox import client_identity',
                              'os.setgroups(' + repr(groups) + ')', change or 'pass',
                              "subprocess.run(['id', '-G'], check=True)",
                              "client_identity('renewal')"])
            with self.subTest(case=name):
                child = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, timeout=10)
                event = json.loads(child.stderr.splitlines()[0])
                self.assertEqual(child.returncode == 0, accepted)
                self.assertEqual(event['groups'], groups)
                self.assertEqual([event[field] for field in ('uid', 'euid', 'gid', 'egid')],
                                 [123 if field == name else 0 for field in ('uid', 'euid', 'gid', 'egid')])
                self.assertNotEqual(event['pid'], os.getpid())
                if accepted:
                    self.assertEqual(child.stdout.split(), [b'0'])
                print(json.dumps(dict(case=name, accepted=accepted, actual=event,
                                      id_groups=child.stdout.decode().strip())), flush=True)


if __name__ == '__main__':
    unittest.main()
