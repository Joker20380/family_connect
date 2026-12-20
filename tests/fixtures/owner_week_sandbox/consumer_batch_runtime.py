"""Exact derived reader on isolated SSH/user-systemd, not UID993/full admission."""

import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

spec = importlib.util.spec_from_file_location('baseline_reader', '/baseline_runner.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_consumer_batch_reader as batch


def read():
    started = time.monotonic_ns()
    data = json.loads((base.ROOT/'input.json').read_bytes())
    scope = base.namespace(data)
    variant = sys.argv[2]
    fault = sys.argv[3] if len(sys.argv) > 3 else None
    source = (base.ROOT/'derived-reader.py').read_text() if variant == 'batch' else data['reader']
    events = []
    changes = []
    show_count = 0
    original_run = scope['run']

    def run(arguments, *args, **kwargs):
        nonlocal show_count
        begin = time.monotonic_ns()
        try:
            if arguments[:2] == ['systemctl', 'show']:
                show_count += 1
                if variant == 'batch' and show_count == 2:
                    if fault == 'config':
                        path = Path(data['observation']['controller_binding']['path'])
                        path.write_bytes(path.read_bytes()+b' ')
                        changes.append('real config write between samples')
                    if fault == 'unit':
                        base.write('/root/.config/systemd/user/family-connect-credential-renewal.service',
                                   b'[Service]\nType=oneshot\nExecStart=/usr/bin/true\n', 0o644)
                        base.control('daemon-reload')
                        changes.append('real unit reload between samples')
                    if fault == 'identity':
                        base.control('start', '--no-block', 'family-connect-credential-renewal.service')
                        changes.append('real new writer PID/InvocationID between samples')
                    if fault == 'identity-completed':
                        base.control('start', 'family-connect-credential-renewal.service')
                        changes.append('real completed invocation between samples')
                    if fault == 'timeout':
                        subprocess.run(['/usr/bin/sleep', '2'], timeout=.01, check=True)
                if fault == 'missing':
                    arguments = [value if value != 'family-connect-credential-renewal.service'
                                 else 'missing-reader.service' for value in arguments]
            result = original_run(arguments, *args, **kwargs)
            if fault == 'malformed' and arguments[:2] == ['systemctl', 'show']:
                result += '\nMALFORMED\n'
            return result
        finally:
            events.append(dict(name='systemd', start=begin, finish=time.monotonic_ns(), argv=arguments))

    scope['run'] = run
    original_binding = scope['binding']

    def binding(path):
        begin = time.monotonic_ns()
        try:
            return original_binding(path)
        finally:
            events.append(dict(name='file_binding', start=begin, finish=time.monotonic_ns()))

    scope['binding'] = binding

    class Clock:
        def __getattr__(self, name):
            return getattr(time, name)

        def sleep(self, seconds):
            begin = time.monotonic_ns()
            time.sleep(seconds)
            events.append(dict(name='writer_wait', start=begin, finish=time.monotonic_ns()))

    scope['time'] = Clock()
    begin = time.monotonic_ns()
    error = None
    try:
        exec(compile(source, '<source-bound-consumer-reader>', 'exec'), scope)
        finish = time.monotonic_ns()
        verified = time.monotonic_ns()
        encoded = json.dumps(scope['observation']).encode()
        serialized = time.monotonic_ns()
        if fault == 'lost-response':
            os._exit(73)
        os.write(1, encoded)
    except BaseException as failure:
        error = str(failure)
        finish = verified = serialized = time.monotonic_ns()
    os.write(2, ('PHASES '+json.dumps(dict(started=started, reader_start=begin, reader_finish=finish,
        verified=verified, serialized=serialized, written=time.monotonic_ns(), events=events,
        samples=scope.get('consumer_samples', []), changes=changes, error=error))+'\n').encode())
    if error:
        raise RuntimeError(error)


def main():
    data, stage, units = base.prepare()
    assert data['reader'] == acceptance.CONSUMERS_READBACK
    base.control('start', *base.namespace(data)['CR_TIMERS'])
    render_started = time.monotonic_ns()
    source = batch.derive(data['fixture_remote'], acceptance.CONSUMERS_READBACK,
                          acceptance.CONSUMER_UNITS_READBACK)
    render_finished = time.monotonic_ns()
    base.write(base.ROOT/'derived-reader.py', source.encode())
    agent = subprocess.Popen(['/usr/bin/ssh-agent', '-D', '-a', '/tmp/auth/agent.sock'], stdout=subprocess.DEVNULL)
    results = []
    idle_observation = None
    try:
        for unused in range(100):
            if Path('/tmp/auth/agent.sock').exists():
                break
            time.sleep(.02)
        environment = dict(os.environ, SSH_AUTH_SOCK='/tmp/auth/agent.sock')
        subprocess.run(['/usr/bin/ssh-add', '/tmp/auth/retained-key'], env=environment, check=True)
        argv = ['/usr/bin/ssh', '-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=/tmp/auth/known_hosts', '-o', 'GlobalKnownHostsFile=/dev/null',
            '-o', 'IdentitiesOnly=yes', '-i', '/tmp/auth/client.pub', '-o', 'ConnectTimeout=5',
            '-o', 'ControlMaster=no', 'root@127.0.0.1']
        fault = os.environ.get('READER_FAULT')
        cases = [('fault', 'batch')] if fault else [(load, variant) for load in ('idle', 'active')
            for variant in ('baseline', 'batch', 'batch', 'baseline', 'baseline', 'batch')]
        for index, (load, variant) in enumerate(cases):
            if load == 'active' or fault in ('busy', 'failed'):
                if fault in ('busy', 'failed'):
                    base.write(units/'family-connect-credential-renewal.service',
                        ('[Service]\nType=oneshot\nExecStart='+('/usr/bin/false' if fault == 'failed' else '/usr/bin/sleep 30')+'\n').encode(), 0o644)
                    base.control('daemon-reload')
                    fresh = base.namespace(data)['cr_snapshot']()
                    stage['pre'] = fresh
                    base.write(Path(data['plan']['paths']['audit'])/'consumers/staged.json',
                               base.namespace(data)['canonical'](stage))
                base.write(units/'reader-writer.timer',
                    b'[Timer]\nOnActiveSec=0.1\nUnit=family-connect-credential-renewal.service\n', 0o644)
                base.control('daemon-reload')
                base.control('restart', 'reader-writer.timer')
                limit = time.monotonic()+2
                while base.control('show', 'family-connect-credential-renewal.service', '-p', 'MainPID', '--value').strip() == '0' and fault != 'failed':
                    assert time.monotonic() < limit
                    time.sleep(.02)
                if fault == 'failed':
                    while base.control('show', 'family-connect-credential-renewal.service', '-p', 'ActiveState', '--value').strip() != 'failed':
                        assert time.monotonic() < limit
                        time.sleep(.02)
            before = base.control('show', 'family-connect-credential-renewal.service', '-p', 'MainPID',
                                  '-p', 'InvocationID', '-p', 'ExecMainStartTimestampMonotonic', '-p', 'ExecMainExitTimestampMonotonic')
            command = 'env XDG_RUNTIME_DIR=/run/user/0 HOME=/root /usr/bin/python3 -I /reader_runner.py read '+variant
            if fault:
                command += ' '+fault
            begin = time.monotonic_ns()
            result = subprocess.run([*argv, command], env=environment, capture_output=True, timeout=35)
            ssh_finished = time.monotonic_ns()
            if variant == 'batch' and result.returncode == 0:
                batch.verify(json.loads(result.stdout), source)
            finish = time.monotonic_ns()
            prefix = str(index)+'-'+load+'-'+variant
            (base.ROOT/(prefix+'.stdout')).write_bytes(result.stdout)
            (base.ROOT/(prefix+'.stderr')).write_bytes(result.stderr)
            phases = [json.loads(line[7:]) for line in result.stderr.decode().splitlines() if line.startswith('PHASES ')]
            results.append(dict(load=load, variant=variant, begin=begin, finish=finish, ssh_finished=ssh_finished,
                local_sample_verification_ns=finish-ssh_finished, exit=result.returncode,
                phases=phases, writer_before=before, writer_after=base.control('show',
                'family-connect-credential-renewal.service', '-p', 'MainPID', '-p', 'InvocationID',
                '-p', 'ExecMainStartTimestampMonotonic', '-p', 'ExecMainExitTimestampMonotonic')))
            if not fault:
                assert result.returncode == 0, result.stderr.decode()[-1500:]
                if load == 'idle':
                    observed = json.loads(result.stdout)
                    for field in ('observed_at', 'monotonic_ns', 'unit_samples'):
                        observed.pop(field, None)
                    if idle_observation is None:
                        idle_observation = observed
                    else:
                        assert observed == idle_observation, 'IDLE_FACT_PREDICATES_CHANGED'
            elif fault == 'identity':
                assert result.returncode == 0 and len(phases[0]['samples']) > 2
            else:
                assert result.returncode != 0 and not result.stdout
        base.save(base.ROOT/'measurements.json', dict(results=results, fault=fault, production_connections=0,
            production_mutations=0, scope='EXACT_READER_USER_SYSTEMD_LOOPBACK_SSH_NOT_FULL_BOUNDARY',
            source_render_ns=render_finished-render_started,
            sources={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in
                (Path(batch.__file__), Path(acceptance.__file__), Path(__file__), Path('/baseline_runner.py'))},
            doubles=['malformed output injection', 'sleep subprocess timeout injection'] if fault in ('malformed', 'timeout') else []))
    finally:
        agent.terminate()
        base.save(base.ROOT/'agent-exit.json', dict(exit=agent.wait(timeout=5)))


if __name__ == '__main__':
    read() if len(sys.argv) > 1 else main()
