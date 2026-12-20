"""Networkless real user-manager/SSH fixture, not UID993 or full admission."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/code')
from scripts import owner_week_full_login as full


def route_module():
    assert Path('/.dockerenv').exists() and os.geteuid() == 1000
    assert set(os.listdir('/sys/class/net')) == {'lo'} and not Path('/dev/kvm').exists()
    specification = importlib.util.spec_from_file_location('fixture_route', '/frozen-route.py')
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    module.HOSTS = dict(RU='127.0.0.1', NL1='127.0.0.1', NL2='127.0.0.1')
    return module


def child(filename):
    request = json.loads(Path(filename).read_text())
    route = route_module()
    plan = request['plan']
    route.HOSTS['RU'] = request.get('target', '127.0.0.1')
    assert route.HOSTS['RU'] in ('127.0.0.1', '127.0.0.2')
    result = dict(scope='SOURCE_SYSTEMD_SSH_NOT_FULL_ADMISSION', uid=os.getuid(), gid=os.getgid(),
        environment={name: os.environ.get(name) for name in
            ('HOME', 'PATH', 'XDG_RUNTIME_DIR', 'SSH_AUTH_SOCK')}, argv=route._ssh_argv(plan, 'RU'))
    effective = subprocess.run([result['argv'][0], '-G', *result['argv'][1:]], capture_output=True, check=True)
    result['ssh_options'] = [line for line in effective.stdout.decode().splitlines() if line.split()[0] in
        ('identityagent', 'identityfile', 'hostname', 'userknownhostsfile', 'identitiesonly')]
    try:
        metadata = Path(os.environ['SSH_AUTH_SOCK']).lstat()
        result['agent_socket'] = dict(uid=metadata.st_uid, gid=metadata.st_gid, mode=metadata.st_mode,
            device=metadata.st_dev, inode=metadata.st_ino)
    except (OSError, KeyError) as error:
        result['agent_socket'] = dict(unavailable=type(error).__name__)
    try:
        result['observation'] = route.remote_json(plan, 'RU', 'print(json.dumps(dict(uid=os.getuid())))', {},
            evidence_dir=request['evidence'], timeout=8)
        result['outcome'] = 'OBSERVED'
    except Exception as error:
        result.update(outcome='UNKNOWN', reason=str(error))
    Path(request['evidence'], 'child.json').write_text(json.dumps(result, indent=2))
    return 0 if result['outcome'] == 'OBSERVED' else 1


def main():
    route = route_module()
    agent = '/tmp/auth/agent.sock'
    agent_process = subprocess.Popen(['/usr/bin/ssh-agent', '-D', '-a', agent], stdout=subprocess.DEVNULL)
    foreign_process = None
    try:
        for unused in range(100):
            if Path(agent).exists():
                break
            time.sleep(.02)
        environment = dict(os.environ, SSH_AUTH_SOCK=agent)
        manager = subprocess.run(['systemctl', '--user', 'show-environment'], capture_output=True, check=True)
        names = ('HOME', 'PATH', 'XDG_RUNTIME_DIR', 'SSH_AUTH_SOCK')
        Path('/evidence/runner-manager.json').write_text(json.dumps(dict(uid=os.getuid(), gid=os.getgid(),
            runner_environment={name: environment.get(name) for name in names},
            manager_environment={line.split('=',1)[0]:line.split('=',1)[1] for line in manager.stdout.decode().splitlines()
                if line.split('=',1)[0] in names}), indent=2))
        subprocess.run(['/usr/bin/ssh-add', '/tmp/auth/retained-key'], env=environment, check=True)
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', '/tmp/auth/foreign-key'], check=True)
        foreign_process = subprocess.Popen(['/usr/bin/ssh-agent', '-D', '-a', '/tmp/auth/foreign.sock'], stdout=subprocess.DEVNULL)
        for unused in range(100):
            if Path('/tmp/auth/foreign.sock').exists():
                break
            time.sleep(.02)
        subprocess.run(['/usr/bin/ssh-add', '/tmp/auth/foreign-key'],
            env=dict(environment, SSH_AUTH_SOCK='/tmp/auth/foreign.sock'), check=True)
        local = dict(agent_socket=agent, nl_admin_identity='/tmp/auth/client.pub')
        for name, path in dict(ssh_binding='/usr/bin/ssh', pins_binding='/tmp/auth/known_hosts',
                public_identity_binding='/tmp/auth/client.pub').items():
            local[name] = route.local_binding(path)
        summary = []
        for label in ('implicit', 'explicit', 'missing-agent', 'foreign-agent', 'inaccessible-agent', 'wrong-target', 'host-key-mismatch'):
            explicit = label != 'implicit'
            directory = Path('/evidence')/label
            directory.mkdir()
            context = directory/'full-login-v4'
            context.mkdir()
            plan = dict(operation='source-auth-'+label, local=dict(local, root=str(directory/'native-plan')))
            if label == 'missing-agent':
                plan['local']['agent_socket'] = '/tmp/auth/absent.sock'
            if label == 'foreign-agent':
                plan['local']['agent_socket'] = '/tmp/auth/foreign.sock'
            if label == 'inaccessible-agent':
                Path(agent).chmod(0)
            if label == 'host-key-mismatch':
                pins = directory/'wrong-known-hosts'
                pins.write_text('127.0.0.1 '+Path('/tmp/auth/client.pub').read_text())
                plan['local']['pins_binding'] = route.local_binding(str(pins))
            filename = context/'request.json'
            filename.write_text(json.dumps(dict(plan=plan, evidence=str(directory),
                target='127.0.0.2' if label == 'wrong-target' else '127.0.0.1')))
            argv = full.controller_argv(plan)
            if not explicit:
                argv.remove('--setenv=SSH_AUTH_SOCK='+agent)
            launch = subprocess.run(argv, env=environment, capture_output=True)
            assert launch.returncode == 0, launch.stderr
            unit = 'fc-full-login-'+plan['operation']+'.service'
            for unused in range(200):
                state = subprocess.run(['systemctl', '--user', 'show', unit, '-p', 'MainPID', '-p',
                    'ExecMainCode', '-p', 'ExecMainStatus', '-p', 'Result', '-p', 'InvocationID'],
                    capture_output=True, check=True).stdout.decode()
                if 'MainPID=0\n' in state:
                    break
                time.sleep(.025)
            (directory/'systemd.txt').write_text(state)
            journal = subprocess.run(['journalctl', '--user', '-u', unit, '-n', '30', '--no-pager'], capture_output=True)
            (directory/'journal.txt').write_bytes(journal.stdout+journal.stderr)
            result = json.loads((directory/'child.json').read_text())
            Path(agent).chmod(0o600)
            assert result['outcome'] == ('OBSERVED' if label == 'explicit' else 'UNKNOWN'), result
            assert 'MainPID=0\n' in state
            subprocess.run(['systemctl', '--user', 'stop', unit], check=True)
            summary.append(dict(case=label, outcome=result['outcome'], reason=result.get('reason'),
                agent_in_child=result['environment']['SSH_AUTH_SOCK'], process_exit=state))
        Path('/evidence/summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary))
    finally:
        agent_process.terminate()
        agent_process.wait(timeout=5)
        if foreign_process is not None:
            foreign_process.terminate()
            foreign_process.wait(timeout=5)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--full-login-controller':
        raise SystemExit(child(sys.argv[2]))
    main()
