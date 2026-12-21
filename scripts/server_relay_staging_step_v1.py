"""One admitted staging step. Durable UNKNOWN precedes effects; retries are refused."""
import argparse
import base64
import fcntl
from contextvars import ContextVar
import grp
import inspect
import json
import os
from pathlib import Path
import pwd
import socket
import stat
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))

if __package__:
    from . import server_relay_service as relay
    from . import server_relay_staging_v1 as staging
    from .server_relay_lifecycle_v1 import owned_processes
else:
    import server_relay_service as relay
    import server_relay_staging_v1 as staging
    from server_relay_lifecycle_v1 import owned_processes

require = relay.require
DEADLINE = ContextVar('staging_deadline', default=None)


class CommandRefused(ValueError):
    def __init__(self, argv, result):
        self.diagnostic = dict(argv=argv, exit=result.returncode, stderr=result.stderr[:4096].decode(errors='replace'),
                               stderr_length=len(result.stderr), stderr_sha256=relay.digest(result.stderr))
        super().__init__('COMMAND_REFUSED:'+str(result.returncode)+':'+self.diagnostic['stderr_sha256'])


def timely():
    require(DEADLINE.get() is None or time.time() < DEADLINE.get(), 'ADMISSION_EXPIRED_NO_FURTHER_EFFECT')


def run(argv, **kwargs):
    timely()
    result = subprocess.run(argv, capture_output=True, timeout=15,
        env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/nonexistent','LC_ALL':'C'}, **kwargs)
    if result.returncode:
        raise CommandRefused(argv, result)
    return result.stdout


def binding(path):
    path = Path(path).resolve(strict=True)
    info = path.stat()
    return dict(path=str(path), uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode),
                sha256=relay.digest(path.read_bytes()))


def sync_folder(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def create(path, raw, mode=0o600, gid=0):
    timely()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fchown(stream.fileno(), 0, gid)
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())
    sync_folder(Path(path).parent)


def mkdir(path, mode):
    timely()
    path.mkdir(mode=mode)
    path.chmod(mode)
    sync_folder(path.parent)


def policy(plan, user):
    address = plan['hosts']['NL1']['address']
    return run(['/usr/sbin/sshd', '-T', '-C', 'user='+user+',host='+plan['hosts']['NL1']['hostname']+',addr='+address])


def account_absent(name, uid, gid):
    for lookup, value in ((pwd.getpwnam, name), (pwd.getpwuid, uid), (grp.getgrnam, name), (grp.getgrgid, gid)):
        try:
            lookup(value)
        except KeyError:
            continue
        raise ValueError('ACCOUNT_CONFLICT')


def listeners_absent(ports):
    raw = run(['ss', '-H', '-ltn']).decode()
    require(all(int(line.split()[3].rsplit(':', 1)[-1]) not in ports for line in raw.splitlines()), 'LISTENER_CONFLICT')


def unit_state(unit):
    raw = run(['systemctl', 'show', unit, '--property=Id,ActiveState,SubState,MainPID,InvocationID,ExecStart,User,Group,ControlGroup,Result,DropInPaths'])
    fields = dict(line.split('=', 1) for line in raw.decode().splitlines())
    require(fields['Id'] == unit, 'UNIT_IDENTITY')
    return fields


def egress_shape(table):
    value = json.loads(run(['nft','-j','list','table','inet',table]))
    def normalized(item):
        if isinstance(item, list):
            return [normalized(child) for child in item if not isinstance(child,dict) or 'metainfo' not in child]
        if isinstance(item,dict):
            return {key: {} if key == 'counter' else normalized(child) for key,child in item.items() if key != 'handle'}
        return item
    return relay.digest(staging.canonical(normalized(value)))


def fresh(plan, admission, role, action):
    require(set(admission) == {'schema','plan_sha256','role','action','issued_at','expires_at','files','absent'}, 'ADMISSION_SCHEMA')
    require(admission['schema'] == 'fc-relay-staging-admission-v1' and
            admission['plan_sha256'] == relay.digest(staging.canonical(plan)) and
            (admission['role'], admission['action']) == (role, action), 'ADMISSION_BINDING')
    now = time.time()
    require(0 < admission['expires_at']-admission['issued_at'] <= 30 and
            admission['issued_at'] <= now < admission['expires_at'] and
            plan['window']['start'] <= now < plan['window']['end'], 'ADMISSION_EXPIRED')
    require(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == plan['hosts'][role]['boot_id'], 'HOST_BOOT')
    for item in admission['files']:
        relay.checked_file(item)
    for path in admission['absent']:
        require(not relay.absolute(path).exists() and not Path(path).is_symlink(), 'PREIMAGE_PRESENT')
    for path, digest in plan['sources'].items():
        relay.checked_file(dict(path=path,sha256=digest,uid=0,gid=0,mode=0o644))
    origins = {str(Path(module.__file__).resolve()) for module in (relay,staging,sys.modules[__name__],inspect.getmodule(owned_processes))}
    require(origins == set(plan['sources']), 'STAGING_IMPORT_ORIGINS')
    require(socket.gethostname() == plan['hosts'][role]['hostname'], 'HOST_NAME')
    for item in plan['preimages'][role]['protected_files']:
        relay.checked_file(item)
    if role == 'RU':
        for item in plan['consumer_preimages'].values():
            require(relay.digest(run(['systemctl','cat',item['unit']])) == item['definition_sha256'], 'CONSUMER_CHANGED')


def execute(plan, admission, role, action, receipt_root, payload=None):
    require(os.geteuid() == 0 and role in ('RU','NL1') and action in ('prepare','activate','cleanup'), 'STEP_SCOPE')
    rendered = staging.render(plan)
    resources = plan['resources']
    root = Path(resources['root'])/role
    evidence = relay.absolute(str(receipt_root))
    require(evidence.is_dir() and evidence.stat().st_uid == 0 and stat.S_IMODE(evidence.stat().st_mode) == 0o700 and
            not evidence.is_relative_to(Path(resources['root'])), 'EVIDENCE_CUSTODY')
    for parent in evidence.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, 'EVIDENCE_PARENT')
    lock = None
    deadline_token = DEADLINE.set(min(admission['expires_at'],plan['window']['end']))
    try:
        fresh(plan, admission, role, action)
        timely()
        lock = os.open(evidence/'execution.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fresh(plan, admission, role, action)
        receipt_path = evidence/(role+'-prepare.receipt.json')
        installed = json.loads(receipt_path.read_bytes()) if action != 'prepare' else None
        if installed:
            require(installed['plan_sha256'] == relay.digest(staging.canonical(plan)) and installed['role'] == role, 'RECEIPT_SCOPE')
            allowed = {str(root/name) for name in (('transport-key','transport-key.pub','relay.py','known_hosts','config.json','egress.nft')
                       if role == 'NL1' else ('authorized_keys',))}
            allowed.add(str(Path('/etc/systemd/system')/resources['unit']) if role == 'NL1' else resources['sshd_dropin'])
            require(len(installed['files']) == len(allowed) and {item['path'] for item in installed['files']} == allowed, 'RECEIPT_FILE_SCOPE')
            for item in installed['files']:
                relay.checked_file(item)
        account = resources['relay_user' if role == 'NL1' else 'ru_user']
        uid = resources['relay_uid' if role == 'NL1' else 'ru_uid']
        gid = resources['relay_gid' if role == 'NL1' else 'ru_gid']
        if action == 'prepare':
            require(not root.exists(), 'OWN_ROOT_EXISTS')
            account_absent(account, uid, gid)
            if role == 'RU':
                listeners_absent(list(resources['ports'].values()))
                require(payload is not None and payload['plan_sha256'] == relay.digest(staging.canonical(plan)), 'PUBLIC_RECEIPT')
                require(payload['role'] == 'NL1' and payload['config']['operation'] == plan['operation'], 'PUBLIC_ROLE')
                require(payload['config']['ru'] == dict(address=plan['hosts']['RU']['address'], port=22,
                        account=resources['ru_user']), 'PUBLIC_CONFIG_RU')
                require(payload['config']['routes'] == {node: dict(address=plan['hosts'][node]['address'], port=22,
                        listen_port=resources['ports'][node]) for node in ('NL1','NL2')}, 'PUBLIC_CONFIG_ROUTES')
                require(payload['config']['expires_at'] == plan['window']['end'], 'PUBLIC_EXPIRY')
                require(relay.digest(policy(plan, 'root')) == plan['admin_policy']['RU'], 'ADMIN_PREIMAGE')
                require(not Path(resources['sshd_dropin']).exists(), 'DROPIN_CONFLICT')
            else:
                require(payload and set(payload) == {'known_hosts'}, 'PIN_PAYLOAD')
                require(relay.digest(base64.b64decode(payload['known_hosts'], validate=True)) ==
                        plan['hosts']['RU']['host_pins_sha256'], 'HOST_PIN_HASH')
                require(not (Path('/etc/systemd/system')/resources['unit']).exists(), 'UNIT_CONFLICT')
        elif action == 'activate':
            require(role == 'NL1', 'ACTIVATE_ROLE')
            require(not unit_state(resources['unit'])['DropInPaths'], 'FOREIGN_UNIT_DROPIN')
        create(evidence/(role+'-'+action+'.intent.json'), staging.canonical(dict(plan_sha256=relay.digest(staging.canonical(plan)),
            admission=admission, outcome='UNKNOWN', replay='FORBIDDEN')))
        require(time.time() < admission['expires_at'], 'ADMISSION_EXPIRED_AFTER_INTENT')
        files = []
        result = dict(plan_sha256=relay.digest(staging.canonical(plan)), role=role, action=action,
                      outcome='DISPATCHED_REQUIRES_INDEPENDENT_READBACK')
        if action == 'prepare':
            run(['groupadd', '-g', str(gid), account])
            run(['useradd', '-M', '-u', str(uid), '-g', str(gid), '-s', '/usr/sbin/nologin', account])
            for parent in (root.parent.parent, root.parent):
                if not parent.exists():
                    mkdir(parent, 0o755)
                else:
                    info = parent.lstat()
                    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, 'ROOT_PARENT')
            mkdir(root, 0o755)
            if role == 'NL1':
                run(['ssh-keygen','-q','-t','ed25519','-N','','-C',plan['operation'],'-f',str(root/'transport-key')])
                os.chown(root/'transport-key', 0, gid)
                (root/'transport-key').chmod(0o440)
                create(root/'relay.py', Path(relay.__file__).read_bytes(), 0o644)
                require(payload and set(payload) == {'known_hosts'}, 'PIN_PAYLOAD')
                pins = base64.b64decode(payload['known_hosts'], validate=True)
                require(relay.digest(pins) == plan['hosts']['RU']['host_pins_sha256'], 'HOST_PIN_HASH')
                create(root/'known_hosts', pins, 0o644)
                now = int(time.time())
                config = dict(schema=relay.SCHEMA, operation=plan['operation'], issued_at=now,
                    expires_at=plan['window']['end'], uid=uid, gid=gid,
                    ru=dict(address=plan['hosts']['RU']['address'], port=22, account=resources['ru_user']),
                    routes={node: dict(address=plan['hosts'][node]['address'], port=22, listen_port=resources['ports'][node])
                            for node in ('NL1','NL2')},
                    lifecycle=dict(rotation_owner='staging-operator', alert_route='independent-admin-staging',
                                   alert_at=now-7*86400, overlap_seconds=0),
                    files=dict(ssh=binding('/usr/bin/ssh'), python=binding(Path(sys.executable).resolve()),
                        launcher=binding(root/'relay.py'), key=binding(root/'transport-key'), known_hosts=binding(root/'known_hosts')))
                relay.validate(config, time.time())
                raw = staging.canonical(config)
                create(root/'config.json', raw, 0o644)
                unit = Path('/etc/systemd/system')/resources['unit']
                create(unit, relay.unit(config, str(root/'config.json'), relay.digest(raw)).encode(), 0o644)
                create(root/'egress.nft', rendered['egress_nft'].encode(), 0o600)
                files.append(binding(unit))
                result.update(config=config, public_key=(root/'transport-key.pub').read_text().strip())
            else:
                before = policy(plan, 'root')
                unrelated = policy(plan, 'nobody')
                require(relay.digest(before) == plan['admin_policy']['RU'], 'ADMIN_PREIMAGE')
                selected = relay.ru_policy(payload['config'], plan['hosts']['NL1']['address'],
                    ' '.join(payload['public_key'].split()[:2]), str(root/'authorized_keys'))
                create(root/'authorized_keys', selected['authorized_key'].encode(), 0o644)
                dropin = Path(resources['sshd_dropin'])
                create(dropin, selected['sshd_match'].encode(), 0o644)
                files.append(binding(dropin))
                run(['/usr/sbin/sshd', '-t'])
                require(policy(plan, 'root') == before, 'ADMIN_POLICY_CHANGED_NO_RELOAD')
                require(policy(plan, 'nobody') == unrelated, 'UNRELATED_POLICY_CHANGED_NO_RELOAD')
                effective = policy(plan, account).decode()
                for value in ('maxsessions 0','allowtcpforwarding remote','allowagentforwarding no','permitopen none',
                              'allowusers '+account+'@'+plan['hosts']['NL1']['address']):
                    require(value in effective.splitlines(), 'RELAY_EFFECTIVE_POLICY')
                result['effective_policy_sha256'] = relay.digest(effective.encode())
                result['unrelated_policy_sha256'] = relay.digest(unrelated)
                run(['systemctl', 'reload', 'ssh.service'])
            files.extend(binding(path) for path in sorted(root.iterdir()) if path.is_file())
            result['files'] = files
        elif action == 'activate':
            config = json.loads(relay.checked_file(binding(root/'config.json')))
            relay.validate(config, time.time())
            for item in config['files'].values():
                relay.checked_file(item)
            existing = subprocess.run(['nft','list','table','inet',resources['nft_table']], capture_output=True, timeout=5)
            require(existing.returncode != 0 and b'No such file or directory' in existing.stderr, 'EGRESS_PRESTATE_UNKNOWN')
            run(['nft','--check','--file',str(root/'egress.nft')])
            run(['nft','--file',str(root/'egress.nft')])
            result['egress_shape_sha256'] = egress_shape(resources['nft_table'])
            run(['systemctl','daemon-reload'])
            run(['systemctl','start',resources['unit']])
            result['unit'] = unit_state(resources['unit'])
        else:
            if role == 'NL1':
                activated = json.loads((evidence/'NL1-activate.receipt.json').read_bytes())
                require(activated['plan_sha256'] == result['plan_sha256'] and
                        activated['egress_shape_sha256'] == egress_shape(resources['nft_table']), 'FOREIGN_EGRESS_CHANGE')
                run(['systemctl','stop',resources['unit']])
                require(unit_state(resources['unit'])['MainPID'] == '0' and not owned_processes(uid), 'STOP_UNKNOWN')
                run(['nft','delete','table','inet',resources['nft_table']])
            else:
                listeners_absent(list(resources['ports'].values()))
                require(not owned_processes(uid), 'RU_SESSION_UNKNOWN')
            require(pwd.getpwnam(account).pw_uid == uid and pwd.getpwnam(account).pw_gid == gid and
                    grp.getgrnam(account).gr_gid == gid, 'ACCOUNT_CHANGED')
            for item in installed['files']:
                relay.checked_file(item)
            require({str(path) for path in root.iterdir()} == {item['path'] for item in installed['files']
                    if Path(item['path']).parent == root}, 'FOREIGN_OWN_ROOT_ENTRY')
            for item in installed['files']:
                timely()
                Path(item['path']).unlink()
                sync_folder(Path(item['path']).parent)
            root.rmdir()
            sync_folder(root.parent)
            run(['userdel', account])
            if any(entry.gr_name == account for entry in grp.getgrall()):
                run(['groupdel', account])
            if role == 'RU':
                run(['/usr/sbin/sshd','-t'])
                require(relay.digest(policy(plan, 'root')) == plan['admin_policy']['RU'], 'ADMIN_RESTORE_UNKNOWN')
                require(relay.digest(policy(plan, 'nobody')) == installed['unrelated_policy_sha256'], 'UNRELATED_POLICY_RESTORE_UNKNOWN')
                run(['systemctl','reload','ssh.service'])
            else:
                run(['systemctl','daemon-reload'])
            result['outcome'] = 'OWNED_CLEANUP_COMPLETED_REQUIRES_INDEPENDENT_READBACK'
        create(evidence/(role+'-'+action+'.receipt.json'), staging.canonical(result))
        return result
    finally:
        DEADLINE.reset(deadline_token)
        if lock is not None:
            os.close(lock)


def main():
    parser = argparse.ArgumentParser()
    for name in ('plan','sha256','admission','role','action','evidence'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--payload')
    args = parser.parse_args()
    raw = relay.checked_file(dict(path=args.plan, sha256=args.sha256, uid=0, gid=0, mode=0o600))
    result = execute(json.loads(raw), json.loads(Path(args.admission).read_bytes()), args.role, args.action,
        args.evidence, json.loads(Path(args.payload).read_bytes()) if args.payload else None)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except CommandRefused as error:
        print(json.dumps(error.diagnostic), file=sys.stderr, flush=True)
        raise
