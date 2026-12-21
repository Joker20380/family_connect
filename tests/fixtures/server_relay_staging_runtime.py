"""Exact staging CLI against real isolated system sshd, nft and systemd."""
import base64
import ctypes
import json
import os
from pathlib import Path
import socket
import signal
import select
import subprocess
import sys
import time

REVIEW = Path('/fixture-inputs/review-root').read_text()
sys.path.insert(0, REVIEW)
import server_relay_service as relay
import server_relay_staging_v1 as staging
import server_relay_staging_step_v1 as step

ROOT = Path('/var/lib/fc-staging-fixture')
EVIDENCE = Path('/var/lib/fc-server-relay-evidence/server-relay-staging-fixture-20261221')


def write(path, raw, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
    path.chmod(mode)


def save(name, value):
    write('/evidence/'+name+'.json', staging.canonical(value))


def call(plan, role, action, payload=None, *, lost=False):
    raw = staging.canonical(plan)
    command = staging.render(plan)['commands']['step_'+role+'_'+action]
    write(EVIDENCE/'plan.json', raw)
    now = time.time()
    admission = dict(schema='fc-relay-staging-admission-v1', plan_sha256=relay.digest(raw), role=role, action=action,
        issued_at=now, expires_at=now+30, files=[step.binding(EVIDENCE/'plan.json')], absent=[])
    write(command[command.index('--admission')+1], staging.canonical(admission))
    if payload is not None:
        write(command[command.index('--payload')+1], staging.canonical(payload))
    completed = subprocess.run(command, capture_output=True, timeout=45)
    save(role+'-'+action+'-cli', dict(command=command, exit=completed.returncode, stderr=completed.stderr.decode()[-8192:],
        response='LOST_BY_TEST' if lost else completed.stdout.decode()[-32768:]))
    assert completed.returncode == 0, (role, action, completed.stderr.decode())
    return None if lost else json.loads(completed.stdout)


def interrupt_after_intent(plan, pin):
    command = staging.render(plan)['commands']['step_NL1_prepare']
    write(EVIDENCE/'plan.json',staging.canonical(plan))
    now = time.time()
    admission = dict(schema='fc-relay-staging-admission-v1',plan_sha256=relay.digest(staging.canonical(plan)),
        role='NL1',action='prepare',issued_at=now,expires_at=now+30,files=[],absent=[])
    write(command[command.index('--admission')+1],staging.canonical(admission))
    write(command[command.index('--payload')+1],staging.canonical(dict(known_hosts=base64.b64encode(pin.encode()).decode())))
    libc = ctypes.CDLL(None,use_errno=True)
    descriptor = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
    assert descriptor >= 0
    assert libc.inotify_add_watch(descriptor,os.fsencode(EVIDENCE),8) >= 0
    process = subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        deadline = time.monotonic()+10
        while time.monotonic() < deadline:
            assert process.poll() is None, 'MISSED_CRASH_BOUNDARY'
            ready,unused,errors = select.select([descriptor],[],[],0.1)
            if ready and b'NL1-prepare.intent.json' in os.read(descriptor,65536):
                os.killpg(process.pid,signal.SIGKILL)
                break
        stdout,stderr = process.communicate(timeout=10)
        assert process.returncode == -signal.SIGKILL
        intent = (EVIDENCE/'NL1-prepare.intent.json').read_bytes()
        assert json.loads(intent)['outcome'] == 'UNKNOWN'
        assert not (EVIDENCE/'NL1-prepare.receipt.json').exists()
        before = {str(path):relay.digest(path.read_bytes()) for path in EVIDENCE.iterdir() if path.is_file()}
        repeated = subprocess.run(command,capture_output=True,timeout=10)
        assert repeated.returncode != 0
        assert before == {str(path):relay.digest(path.read_bytes()) for path in EVIDENCE.iterdir() if path.is_file()}
        assert not step.owned_processes(plan['resources']['relay_uid'])
        save('partial-unknown',dict(exit=process.returncode,intent_sha256=relay.digest(intent),receipt_absent=True,
            repeated_invocation_exit=repeated.returncode,no_receipt_fabricated=True,no_application_rpc=True,
            actual_accounts=step.run(['getent','passwd']).decode(),
            continuation='independent inventory; no automatic prepare replay or removal without ownership proof'))
    finally:
        os.close(descriptor)
        if process.poll() is None:
            os.killpg(process.pid,signal.SIGKILL)
            process.communicate(timeout=5)


def main():
    os.umask(0o077)
    assert os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert len(json.loads(step.run(['ip','-j','link']))) == 1
    ROOT.mkdir(mode=0o700)
    EVIDENCE.mkdir(mode=0o700,parents=True)
    Path('/run/sshd').mkdir(exist_ok=True)
    step.run(['ssh-keygen','-A'])
    for path in Path('/etc/ssh/sshd_config.d').glob('*.conf'):
        path.unlink()
    write('/etc/ssh/sshd_config', 'Include /etc/ssh/sshd_config.d/*.conf\nListenAddress 127.0.0.1\nUsePAM yes\n'
        'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n', 0o644)
    step.run(['/usr/sbin/sshd','-t'])
    Path('/etc/systemd/system/ssh.service').unlink(missing_ok=True)
    dependency = Path('/etc/systemd/system/ssh.service.requires/ssh.socket')
    assert dependency.is_symlink()
    dependency.unlink()
    for path in Path('/usr/lib/systemd/system/ssh.service.d').glob('*.conf'):
        target = Path('/etc/systemd/system/ssh.service.d')/path.name
        target.parent.mkdir(exist_ok=True)
        target.unlink(missing_ok=True)
        target.symlink_to('/dev/null')
    write('/etc/systemd/system/ssh.service', '[Service]\nType=exec\nRuntimeDirectory=sshd\n'
        'ExecStart=/usr/sbin/sshd -D -e\nExecReload=/bin/kill -HUP $MAINPID\n', 0o644)
    if Path('/fixture-inputs/ssh.service').exists():
        write('/etc/systemd/system/ssh.service',Path('/fixture-inputs/ssh.service').read_bytes(),0o644)
        write('/etc/ssh/sshd_config',Path('/fixture-inputs/sshd_config').read_bytes(),0o644)
        for path in Path('/fixture-inputs/sshd_config.d').glob('*.conf'):
            write(Path('/etc/ssh/sshd_config.d')/path.name,path.read_bytes(),0o644)
    step.run(['systemctl','daemon-reload'])
    save('sshd-setup',dict(unit=step.run(['systemctl','cat','ssh.service']).decode(),
        state=step.run(['systemctl','show','ssh.service','--property=Requires,DropInPaths,FragmentPath']).decode()))
    step.run(['systemctl','restart','ssh.service'])
    operation = 'server-relay-staging-fixture-20261221'
    source_paths = [REVIEW+'/'+name for name in ('server_relay_service.py','server_relay_lifecycle_v1.py',
        'server_relay_staging_v1.py','server_relay_staging_step_v1.py')]
    pin = '127.0.0.1 '+Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text()
    now = int(time.time())
    consumers = {}
    for name in ('renewal','directory','load','http'):
        unit = 'fc-staging-protected-'+name+'.service'
        write('/etc/systemd/system/'+unit, '[Service]\nType=oneshot\nExecStart=/usr/bin/true\n', 0o644)
        consumers[name] = dict(unit=unit)
    step.run(['systemctl','daemon-reload'])
    for item in consumers.values():
        item['definition_sha256'] = relay.digest(step.run(['systemctl','cat',item['unit']]))
    plan = dict(schema='fc-server-relay-staging-v1', operation=operation, window=dict(start=now,end=now+600),
        hosts={role: dict(address='127.0.0.1',hostname=socket.gethostname(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                         host_pins_sha256=relay.digest(pin.encode())) for role in ('RU','NL1','NL2')},
        resources=dict(root='/var/lib/fc-server-relay/'+operation, relay_user='fc-relay-stage-src',relay_uid=61020,relay_gid=61020,
            ru_user='fc-relay-stage-ru',ru_uid=61021,ru_gid=61021,ports=dict(NL1=46212,NL2=46196),
            sshd_dropin='/etc/ssh/sshd_config.d/90-'+operation+'.conf',unit='fc-'+operation+'.service',nft_table='fc_relay_staging_fixture'),
        sources={path:relay.digest(Path(path).read_bytes()) for path in source_paths},
        preimages={role:dict(protected_files=[step.binding('/etc/ssh/sshd_config')]) for role in ('RU','NL1','NL2')},
        consumer_preimages=consumers,
        runtime_roles={'RU-renewal':'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575',
            **{role:'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc' for role in ('RU-directory','NL1','NL2')},
            'serializer':'9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'},
        admin_policy={role:'0'*64 for role in ('RU','NL1','NL2')},
        public_key_binding='GENERATE_ON_NL1_THEN_AUTHENTICATED_READBACK_NO_PRIVATE_EXPORT')
    plan['admin_policy'] = {role:relay.digest(step.policy(plan,'root')) for role in plan['hosts']}
    staging.render(plan)
    save('qualified-plan', plan)
    if sys.argv[1:] == ['--partial']:
        return interrupt_after_intent(plan,pin)
    public = call(plan, 'NL1', 'prepare', dict(known_hosts=base64.b64encode(pin.encode()).decode()))
    assert 'PRIVATE KEY' not in json.dumps(public)
    call(plan, 'RU', 'prepare', public, lost=True)
    original = {str(path):relay.digest(path.read_bytes()) for path in EVIDENCE.glob('*') if path.is_file()}
    replay = subprocess.run(json.loads(Path('/evidence/RU-prepare-cli.json').read_bytes())['command'],capture_output=True,timeout=15)
    assert replay.returncode != 0
    assert original == {str(path):relay.digest(path.read_bytes()) for path in EVIDENCE.glob('*') if path.is_file()}
    save('lost-response-independent-no-replay',dict(repeated_invocation_exit=replay.returncode,
        durable_files_unchanged=True, application_rpc_submissions=0, automatic_retry=False))
    ru_receipt = json.loads((EVIDENCE/'RU-prepare.receipt.json').read_bytes())
    for item in ru_receipt['files']:
        relay.checked_file(item)
    assert relay.digest(step.policy(plan,'root')) == plan['admin_policy']['RU']
    original_unit = Path('/etc/systemd/system')/plan['resources']['unit']
    original_raw = original_unit.read_bytes()
    original_unit.write_bytes(original_raw+b'\n')
    now = time.time()
    rejected = dict(schema='fc-relay-staging-admission-v1',plan_sha256=relay.digest(staging.canonical(plan)),
        role='NL1',action='activate',issued_at=now,expires_at=now+30,files=[],absent=[])
    try:
        step.execute(plan,rejected,'NL1','activate',EVIDENCE)
        raise AssertionError('CHANGED_UNIT_ACCEPTED')
    except ValueError as error:
        assert str(error) == 'FILE_HASH'
    assert not (EVIDENCE/'NL1-activate.intent.json').exists()
    original_unit.write_bytes(original_raw)
    save('changed-unit-refused',dict(reason='FILE_HASH',activation_intent_absent=True))
    call(plan, 'NL1', 'activate')
    banners = {}
    for role, port in plan['resources']['ports'].items():
        deadline = time.monotonic()+10
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=1) as channel:
                    channel.settimeout(1)
                    banners[role] = channel.recv(256).decode()
                    break
            except OSError:
                time.sleep(0.1)
        assert banners.get(role,'').startswith('SSH-2.0-')
    save('activated',dict(banners=banners,unit=step.unit_state(plan['resources']['unit']),
        admin_unchanged=True, consumers_unchanged=True, laptop_agent=False))
    for role in ('RU','NL1'):
        observed = json.loads(step.run(staging.render(plan)['commands']['independent_'+role]))
        assert observed['plan_sha256'] == relay.digest(staging.canonical(plan))
        save('independent-'+role,observed)
    call(plan, 'NL1', 'cleanup')
    deadline = time.monotonic()+20
    while True:
        try:
            step.listeners_absent(list(plan['resources']['ports'].values()))
            assert not step.owned_processes(plan['resources']['ru_uid'])
            break
        except (ValueError, AssertionError):
            save('ru-session-drain', dict(processes={str(pid):dict(status=Path('/proc/'+str(pid)+'/status').read_text(),
                command=Path('/proc/'+str(pid)+'/cmdline').read_bytes().decode(errors='replace'),
                descriptors=[os.readlink(path) for path in Path('/proc/'+str(pid)+'/fd').iterdir()])
                for pid in step.owned_processes(plan['resources']['ru_uid'])}))
            assert time.monotonic() < deadline
            time.sleep(0.1)
    call(plan, 'RU', 'cleanup')
    assert relay.digest(step.policy(plan,'root')) == plan['admin_policy']['RU']
    for item in consumers.values():
        assert relay.digest(step.run(['systemctl','cat',item['unit']])) == item['definition_sha256']
    step.account_absent('fc-relay-stage-src',61020,61020)
    step.account_absent('fc-relay-stage-ru',61021,61021)
    save('staging-final',dict(result='EXACT_CLI_ISOLATED_PASS',production_connections=0,production_mutations=0,
        scopes=['system sshd include, reload, root policy preserved','real UID nft egress','own generated key',
                'two loopback routes','unit hardening','own cleanup'],
        limitations=['single network-none container/shared kernel','three loopback logical roles',
                     'protected sentinel consumers, native consumer integration tested separately','no physical reboot']))


if __name__ == '__main__':
    try:
        main()
    except step.CommandRefused as error:
        print(json.dumps(error.diagnostic), flush=True)
        raise
