"""Exact reader body on isolated user-systemd fixtures, not full native admission."""

import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/code')
from scripts import owner_week_native_plan as native
from scripts import owner_week_timer_coordination as timers

ROOT = Path('/evidence')
INPUT = Path('/inputs')
os.umask(0o077)
assert Path('/.dockerenv').exists() and os.geteuid() == 0
assert set(os.listdir('/sys/class/net')) == {'lo'} and not Path('/dev/kvm').exists()


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())


def control(*arguments):
    return subprocess.check_output(['/usr/bin/systemctl', '--user', *arguments], text=True, timeout=20)


def write(path, raw, mode=0o600, uid=0, gid=0):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    path.chmod(mode)
    os.chown(path, uid, gid)


def namespace(data):
    scope = {}
    exec(data['common'], scope)
    scope['P'] = dict(plan=data['plan'], installed=False,
        manifest_sha256=hashlib.sha256(scope['canonical'](data['observation']['records']['manifest'])).hexdigest())
    exec(data['fixture_remote'], scope)
    original = scope['run']
    def run(arguments, *args, **kwargs):
        if arguments[0] == 'systemctl':
            arguments = [arguments[0], '--user', *arguments[1:]]
        return original(arguments, *args, **kwargs)
    scope['run'] = run
    return scope


def read():
    started = time.monotonic_ns()
    data = json.loads((ROOT/'input.json').read_bytes())
    scope = namespace(data)
    events = []
    samples = []
    class TimedClock:
        def __getattr__(self, name):
            return getattr(time, name)

        def sleep(self, seconds):
            begin = time.monotonic_ns()
            time.sleep(seconds)
            events.append(dict(name='writer_wait', start=begin, finish=time.monotonic_ns(), argument=seconds))
    scope['time'] = TimedClock()
    fault = sys.argv[2] if len(sys.argv)>2 else None
    changed = [False]
    for name in ('binding', 'cr_state', 'cr_validate_unit', 'cr_manifest', 'cr_dir', 'run'):
        original = scope[name]
        def wrapped(*args, _name=name, _original=original, **kwargs):
            begin = time.monotonic_ns()
            result = _original(*args, **kwargs)
            if not changed[0] and _name == 'cr_state' and fault == 'config':
                changed[0] = True
                path = data['observation']['controller_binding']['path']
                subprocess.run(['/usr/bin/python3','-c',
                    'import sys;open(sys.argv[1],"ab").write(b" ")',path],check=True)
            if not changed[0] and _name == 'cr_validate_unit' and fault == 'unit':
                changed[0] = True
                unit = Path('/root/.config/systemd/user')/args[0]
                write(unit, b'[Service]\nType=oneshot\nExecStart=/usr/bin/true\n',0o644)
                control('daemon-reload')
            finish = time.monotonic_ns()
            events.append(dict(name=_name, start=begin, finish=finish,
                argument=str(args[0]) if args else None))
            if _name == 'cr_validate_unit' and args[0] in {unit.replace('.timer','.service') for unit in scope['CR_TIMERS']}:
                samples.append(dict(unit=args[0], start=begin, finish=finish,
                    state={key:result.get(key) for key in ('ActiveState','SubState','MainPID','InvocationID','Result','ExecMainStatus')}))
            return result
        scope[name] = wrapped
    begin = time.monotonic_ns()
    exec(compile(data['reader'], '<exact-consumers-readback>', 'exec'), scope)
    finish = time.monotonic_ns()
    serialized = json.dumps(scope['observation']).encode()
    encoded = time.monotonic_ns()
    os.write(1, serialized)
    written = time.monotonic_ns()
    os.write(2, ('PHASES ' + json.dumps(dict(started=started, reader_start=begin, reader_finish=finish,
        serialized=encoded, written=written, events=events, samples=samples)) + '\n').encode())


def prepare():
    data = json.loads((INPUT/'reader-input.private.json').read_bytes())
    profile = copy.deepcopy(data['profile'])
    profile['RU']['boot_id'] = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    for name, bound in profile['RU']['configurations'].items():
        write(bound['path'], (INPUT/(name+'.bytes')).read_bytes())
    assert Path('/etc/fc-fixture-role').read_bytes() == b'RU'
    data['fixture_remote'] = native.disposable_layout(data['unbound_remote'], profile) + native.SWITCH_GUARD + timers.REMOTE
    observation = data['observation']
    manifest = observation['records']['manifest']
    plan_sha = hashlib.sha256(json.dumps(data['plan'], sort_keys=True, separators=(',',':'), ensure_ascii=False).encode()).hexdigest()
    assert plan_sha == manifest['plan_sha256']
    data['plan']['_sha256'] = plan_sha
    stage = copy.deepcopy(observation['records']['staged'])
    for bound in manifest['files'].values():
        write(bound['path'], base64.b64decode(bound['bytes_b64']), bound['mode'], bound['uid'], bound['gid'])
    for bound in stage['load_view_files']:
        source = manifest['files'][manifest['roots']['load']+'/'+Path(bound['path']).name]
        write(bound['path'], base64.b64decode(source['bytes_b64']), bound['mode'], bound['uid'], bound['gid'])
    for name in ('controller_binding','application_binding'):
        bound = stage[name]
        write(bound['path'], (INPUT/(name+'.bytes')).read_bytes(), bound['mode'], bound['uid'], bound['gid'])
    for path in [*data['plan']['carriers']['roots'].values(), data['plan']['predecessor']['load_view']]:
        Path(path).mkdir(parents=True,exist_ok=True)
    units = Path('/root/.config/systemd/user')
    units.mkdir(parents=True)
    for unit in stage['pre']:
        write(units/unit, b'[Service]\nType=oneshot\nExecStart=/usr/bin/sleep 3\n', 0o644)
    for unit in ('family-connect-credential-renewal','family-connect-restricted-directory-sync'):
        write(units/(unit+'.timer'), ('[Timer]\nOnActiveSec=100\nUnit='+unit+'.service\n').encode(), 0o644)
    control('daemon-reload')
    scope = namespace(data)
    stage['pre'] = scope['cr_snapshot']()
    audit = Path(data['plan']['paths']['audit'])/'consumers'
    for name, value in observation['records'].items():
        write(audit/(name+'.json'), scope['canonical'](stage if name=='staged' else value))
    save(ROOT/'input.json',data)
    return data, stage, units


def main():
    data, stage, units = prepare()
    agent = subprocess.Popen(['/usr/bin/ssh-agent','-D','-a','/tmp/auth/agent.sock'], stdout=subprocess.DEVNULL)
    results = []
    try:
        for unused in range(100):
            if Path('/tmp/auth/agent.sock').exists():
                break
            time.sleep(.02)
        environment = dict(os.environ,SSH_AUTH_SOCK='/tmp/auth/agent.sock')
        subprocess.run(['/usr/bin/ssh-add','/tmp/auth/retained-key'],env=environment,check=True)
        argv = ['/usr/bin/ssh','-F','/dev/null','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
            '-o','UserKnownHostsFile=/tmp/auth/known_hosts','-o','GlobalKnownHostsFile=/dev/null',
            '-o','IdentitiesOnly=yes','-i','/tmp/auth/client.pub','-o','ConnectTimeout=5',
            '-o','ControlMaster=no','root@127.0.0.1',
            'env XDG_RUNTIME_DIR=/run/user/0 HOME=/root /usr/bin/python3 -I /reader_runner.py read']
        for label in ('idle-1','active','idle-2'):
            if label == 'active':
                write(units/'reader-writer.timer', b'[Timer]\nOnActiveSec=0.1\nUnit=family-connect-credential-renewal.service\n',0o644)
                control('daemon-reload')
                control('start','reader-writer.timer')
                deadline = time.monotonic()+2
                while control('show','family-connect-credential-renewal.service','-p','MainPID','--value').strip()=='0':
                    assert time.monotonic()<deadline
                    time.sleep(.02)
            begin = time.monotonic_ns()
            result = subprocess.run(argv,env=environment,capture_output=True,timeout=30)
            finish = time.monotonic_ns()
            (ROOT/(label+'.stdout')).write_bytes(result.stdout)
            (ROOT/(label+'.stderr')).write_bytes(result.stderr)
            assert result.returncode==0, result.stderr.decode()[-1500:]
            observed = json.loads(result.stdout)
            phases = json.loads(next(line[7:] for line in result.stderr.decode().splitlines() if line.startswith('PHASES ')))
            results.append(dict(label=label,begin=begin,finish=finish,phases=phases,exit=result.returncode,
                source_sha256=hashlib.sha256(data['reader'].encode()).hexdigest(),
                observation_sha256=hashlib.sha256(result.stdout).hexdigest(),
                writer_final=control('show','family-connect-credential-renewal.service','-p','MainPID','-p','InvocationID','-p','ExecMainStartTimestampMonotonic','-p','ExecMainExitTimestampMonotonic')))
        failures = []
        for fault, reason in [('config','CONTROLLER_CONFIG_CHANGED'),('unit','EXEC_START_CHANGED')]:
            result = subprocess.run([*argv[:-1],argv[-1]+' '+fault],env=environment,capture_output=True,timeout=30)
            (ROOT/(fault+'.stderr')).write_bytes(result.stderr)
            assert result.returncode != 0 and not result.stdout
            assert reason.encode() in result.stderr
            if fault == 'config':
                bound = stage['controller_binding']
                write(bound['path'],(INPUT/'controller_binding.bytes').read_bytes(),bound['mode'],bound['uid'],bound['gid'])
            failures.append(dict(fault=fault,exit=result.returncode,observation='UNKNOWN',next_effect=False))
        save(ROOT/'measurements.json',dict(scope='SOURCE_EXACT_READER_USER_SYSTEMD_NOT_FULL_UID993_ADMISSION',
            workload='NO_EXTERNAL_WORKLOAD; timer-triggered sleep writer',results=results,
            failures=failures,
            qualification_source_proofs='NOT_IN_THIS_STAGE_CONSUMERS_READER',production_connections=0,production_mutations=0))
    finally:
        agent.terminate()
        save(ROOT/'agent-exit.json',dict(exit=agent.wait(timeout=5)))


if __name__ == '__main__':
    if len(sys.argv)>1:
        read()
    else:
        main()
