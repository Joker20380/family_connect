"""Execute rendered login children; isolate only agent/systemd and environment boundaries."""

from contextlib import redirect_stdout, redirect_stderr
import io
import json
import os
from pathlib import Path
import shlex
import socket
import subprocess
import sys
import tempfile

from scripts import owner_week_command_acceptance as acceptance

HOST_POPEN = subprocess.Popen
HOST_SOCKET = socket.socket


class LoginChildOS:
    def __init__(self, home, monkeypatch, defect=None):
        self.home = home
        self.monkeypatch = monkeypatch
        self.defect = defect
        self.calls = []
        self.children = []
        self.process = None
        self.agent_directory = tempfile.TemporaryDirectory(prefix='fcl-')
        self.agent_path = self.agent_directory.name+'/agent'
        self.agent = HOST_SOCKET(socket.AF_UNIX)
        self.agent.bind(self.agent_path)
        self.owner = None
        self.launcher = dict(LoadState='not-found', ActiveState='inactive', SubState='dead', MainPID='0')
        home.mkdir(mode=0o700)

    def close(self):
        if self.process is not None:
            self.process.terminate()
            self.process.wait(timeout=5)
        self.agent.close()
        self.agent_directory.cleanup()

    def namespace(self, path):
        result = dict(__name__='_offline_real_login_child', __file__=str(path))
        exec(compile(path.read_bytes(), str(path), 'exec'), result)
        return result

    def bind(self, path):
        namespace = self.namespace(path)
        self.bound = namespace
        package = namespace['PLAN_DIR']/'owner-package'
        self.config = json.loads((package/'owner.json').read_bytes())
        command = [sys.executable, '-c', 'import time; time.sleep(120)',
            str(package/'continuity_transport.py'), str(package/'owner.json'), namespace['CONFIG_SHA']]
        self.process = HOST_POPEN(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.owner = dict(Id=namespace['OWNER_UNIT'], LoadState='loaded', ActiveState='active', SubState='running',
            MainPID=str(self.process.pid), InvocationID='a'*32, ExecStart=shlex.join(command), ExecMainStatus='0')
        self.launcher['Id'] = namespace['LAUNCHER_UNIT']

    def os_command(self, argv, **options):
        self.calls.append(argv)
        output = b''
        if argv == ['/usr/bin/ssh-add', '-L']:
            assert options['env']['SSH_AUTH_SOCK'] == self.agent_path
            output = Path(self.config['key']['path']).read_bytes()
        elif argv[:2] == ['/usr/bin/ssh-add', '-T']:
            assert argv[2] == self.config['key']['path'] and options['env']['SSH_AUTH_SOCK'] == self.agent_path
        elif argv == ['loginctl', 'show-user', str(os.geteuid()), '--property=Linger', '--value']:
            output = b'no\n'
        elif argv[:3] == ['systemctl', '--user', 'show']:
            assert argv[3] in (self.bound['OWNER_UNIT'], self.bound['LAUNCHER_UNIT'])
            value = self.owner if argv[3] == self.bound['OWNER_UNIT'] else self.launcher
            output = ''.join(key+'='+value[key]+'\n' for key in argv[-1].split(',') if key in value).encode()
        elif argv[:3] == ['systemd-analyze', '--user', 'verify']:
            assert argv[3] == str(self.bound['r2_paths']()['unit'])
            if self.defect == 'unit-verify':
                return subprocess.CompletedProcess(argv, 1, b'', b'offline unit verification refusal\n')
        elif argv == ['systemctl', '--user', 'daemon-reload']:
            if self.defect == 'owner-drift':
                self.owner['InvocationID'] = 'b'*32
        elif argv == ['systemctl', '--user', 'enable', '--now', self.bound['LAUNCHER_UNIT']]:
            paths = self.bound['r2_paths']()
            paths['enablement'].parent.mkdir(mode=0o700, exist_ok=True)
            paths['enablement'].symlink_to(paths['unit'])
            if self.defect == 'enable':
                return subprocess.CompletedProcess(argv, 1, b'', b'offline enable failure after link\n')
            self.launcher.update(LoadState='loaded', ActiveState='active', SubState='exited',
                FragmentPath=str(paths['unit']), UnitFileState='enabled', InvocationID='c'*32)
            line = next(line for line in paths['unit'].read_text().splitlines() if line.startswith('ExecStart='))
            words = shlex.split(line.removeprefix('ExecStart='))
            assert words[:2] == ['/usr/bin/python3', '-I'] and words[2] == str(paths['script'])
            child = self.namespace(paths['script'])
            output = io.StringIO()
            with redirect_stdout(output):
                assert child['main'](words[3:]) == 0
            self.children.append(json.loads(output.getvalue()))
            output = b''
        else:
            raise AssertionError(('UNEXPECTED_LOGIN_OS_COMMAND', argv))
        return subprocess.CompletedProcess(argv, 0, output, b'')

    def run(self, argv, **options):
        assert argv[:2] == ['/usr/bin/python3', '-I']
        install = argv[-1] == '--install'
        if not install:
            assert argv == ['/usr/bin/python3', '-I', '-c', acceptance.LOGIN_READBACK]
        with self.monkeypatch.context() as patch:
            patch.setenv('HOME', str(self.home))
            patch.setenv('XDG_CONFIG_HOME', str(self.home/'.config'))
            patch.setenv('SSH_AUTH_SOCK', self.agent_path)
            patch.setattr(subprocess, 'run', self.os_command)
            if self.owner is None:
                assert install
                self.bind(Path(argv[2]))
            output, errors = io.StringIO(), io.StringIO()
            prior_umask = os.umask(0o077)
            try:
                with redirect_stdout(output), redirect_stderr(errors):
                    if install:
                        code = self.namespace(Path(argv[2]))['main'](['--install'])
                    else:
                        patch.setattr(sys, 'stdin', io.StringIO(options['input'].decode()))
                        exec(compile(acceptance.LOGIN_READBACK, '<actual-independent-login-reader>', 'exec'), {})
                        code = 0
            except Exception as error:
                errors.write(type(error).__name__+':'+str(error))
                code = 1
            finally:
                os.umask(prior_umask)
            result = subprocess.CompletedProcess(argv, code, output.getvalue().encode(), errors.getvalue().encode())
            self.children.append(dict(argv=argv, returncode=code, stdout=result.stdout, stderr=result.stderr))
            return result
