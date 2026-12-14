"""One networkless KVM3 execution of the operator composition, no replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def runner_transport_preflight(runner):
    result = subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--read-only',
                             '--entrypoint', '/usr/bin/ssh', runner, '-V'],
                            capture_output=True, timeout=15, check=False)
    if result.returncode != 0:
        raise RuntimeError('RUNNER_ADMIN_SSH_UNAVAILABLE_BEFORE_VM')
    version = (result.stdout + result.stderr).decode(errors='replace').strip()
    if not version.startswith('OpenSSH_') or len(version) > 1024:
        raise RuntimeError('RUNNER_ADMIN_SSH_IDENTITY_UNKNOWN')
    return dict(runner=runner, executable='/usr/bin/ssh', version=version)


def ssh(root, role, code, *, raw=b'', timeout=120):
    import shlex
    port = {'RU': 23001, 'NL1': 23002, 'NL2': 23003}[role]
    argv = ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-p', str(port), '-i', str(root / 'admin/id_ed25519'),
        '-oBatchMode=yes', '-oIdentitiesOnly=yes', '-oStrictHostKeyChecking=yes', '-oForwardAgent=no',
        '-oUserKnownHostsFile=' + str(root / 'admin/known_hosts'), '-oConnectTimeout=10', '-oConnectionAttempts=1',
        'root@127.0.0.1', shlex.join(['/usr/bin/python3.14', '-I', '-B', '-c', code])]
    result = subprocess.run(argv, input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode:
        raise RuntimeError('TEST_ADMIN_SSH_' + role + ':' + result.stderr.decode(errors='replace')[-4096:])
    assert len(result.stdout) <= 1048576
    return json.loads(result.stdout)


def inside(root):
    os.umask(0o077)
    sys.path[:0] = ['/work/source', '/work/operator-code', '/work/operator-fixtures',
                    '/verification/api.pyz', '/verification/python', '/work/verification-runtime']
    import operator_admin_renewal as core
    import operator_admin_broker as broker
    import operator_admin_qualification as fixture
    from scripts import owner_week_service_sandbox as sandbox
    from scripts import owner_week_issuance_validator as validator
    from scripts import owner_week_issuance_runtime as runtime
    assert Path('/.dockerenv').exists()
    assert not sandbox.run(['ip', 'route', 'show', 'default']).stdout.strip()
    assert [entry['ifname'] for entry in json.loads(sandbox.run(['ip', '-j', 'link', 'show']).stdout)] == ['lo']
    intent = json.loads((root / 'operator-launch.intent.json').read_bytes())
    for relative, expected in intent['source_files'].items():
        assert sha(root / relative) == expected
    for role, expected in intent['images'].items():
        assert sha(root / (role + '.img')) == expected
    for name, expected in intent['boot'].items():
        assert sha(root / 'boot' / name) == expected
    report = dict(physical_attempts=1, production_connections=0, production_mutations=0,
        status='UNKNOWN', issuance='NOT_RUN', guests={}, flush={}, graceful={}, forced=[], started=time.time())
    guests = {}
    plan = None
    stage = 'RESOURCE_ADMISSION'
    try:
        report['resources'] = sandbox.resources.container_limit_check(sandbox.resources.resource_profile())
        core.durable(root / 'boot.intent.json', dict(at=time.time(), replay=False))
        kernel = next((root / 'boot').glob('vmlinuz-*'))
        initrd = next((root / 'boot').glob('initrd.img-*'))
        original_popen = subprocess.Popen
        stage = 'KVM_BOOT'
        for role in sandbox.ROLES:
            port = {'RU': 23001, 'NL1': 23002, 'NL2': 23003}[role]
            mac = '52:54:00:99:00:' + {'RU': '01', 'NL1': '02', 'NL2': '03'}[role]
            def popen(argv, *args, **kwargs):
                if argv[0] == 'qemu-system-x86_64':
                    argv = [*argv, '-netdev', 'user,id=operator,restrict=on,ipv6=off,net=10.77.0.0/24,hostfwd=tcp:127.0.0.1:' + str(port) + '-10.77.0.15:2222',
                            '-device', 'virtio-net-pci,netdev=operator,mac=' + mac]
                return original_popen(argv, *args, **kwargs)
            with patch.object(subprocess, 'Popen', popen):
                guest = sandbox.Guest(root, role, kernel, initrd, networks=[
                    (link, transport, address) for link, address, _, _, transport in sandbox.LINKS[role]])
            guests[role] = guest
            report['guests'][role] = guest.ready()
        stage = 'ADMIN_BINDINGS'
        bindings = {}
        for role in sandbox.ROLES:
            code = """import hashlib,json,pathlib,time
root=pathlib.Path('/opt/fc-test/operator-admin-ready.json')
deadline=time.monotonic()+15
while not root.exists() and time.monotonic()<deadline: time.sleep(.1)
value=json.loads(root.read_bytes())
assert value['pid1']=='systemd' and not value['default_routes']
base=pathlib.Path('/var/lib/fc-profile-control/mesh2-fcb3116414571654')
role=value['role']
config=base/'node-fleet.json' if role=='RU' else pathlib.Path('/opt/fc-issuance')/role/'private/node.json'
value['config']=hashlib.sha256(config.read_bytes()).hexdigest()
value['controller']=hashlib.sha256((base/'controller-fleet.json').read_bytes()).hexdigest() if role=='RU' else None
value['wrapper_on_image']=hashlib.sha256(pathlib.Path('/opt/operator_admin_renewal.py').read_bytes()).hexdigest()
print(json.dumps(value))
"""
            deadline = time.monotonic() + 45
            while True:
                try:
                    bindings[role] = ssh(root, role, code, timeout=20)
                    break
                except RuntimeError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(1)
        report['bindings'] = bindings
        assert len({value['boot'] for value in bindings.values()}) == 3
        stage = 'COMPONENTS'
        report['components'] = {role: guest.request('issuance-start-components') for role, guest in guests.items()}
        snapshots = {role: guest.request('issuance-snapshot') for role, guest in guests.items()}
        report['initial_materials'] = validator.public_materials(snapshots, require_due=True, minimum_remaining=300)
        core.durable(root / 'initial-public.json', snapshots)
        report['old_unavailable'] = ssh(root, 'RU', """import json,pathlib,socket
spec=json.loads(pathlib.Path('/opt/fc-test/old.json').read_bytes())
assert not pathlib.Path('/opt/fc-test/old.forward-session.json').exists()
for port in spec['ports'].values():
 with socket.socket() as sock:
  sock.settimeout(1)
  assert sock.connect_ex(('127.0.0.1',port))!=0
print(json.dumps({'OLD':'UNAVAILABLE','owner_started':False}))
""")
        stage = 'INSTALL_OWN_COMPONENTS'
        plan = fixture.test_plan(bindings, root)
        plan.update(verification_api='/verification/api.pyz', verification_dependencies='/verification',
            verification_dependency_manifest='/verification-manifest.json',
            verification_dependency_manifest_sha256=sha('/verification-manifest.json'))
        plan_hash = core.sha(core.canonical(plan))
        core.durable(root / 'operator-plan.json', plan)
        code = """import base64,hashlib,json,os,pathlib,sys
os.umask(0o077)
value=json.loads(sys.stdin.buffer.read(1048577));plan=value['plan']
assert plan['scope']=='FRESH_TEST_ONLY' and pathlib.Path('/etc/fc-owner-kvm-test').read_text().strip()=='NO_PRODUCTION_AUTHORITY'
parent=pathlib.Path('/var/lib/fc-operator-admin');parent.mkdir(mode=0o700,exist_ok=True)
root=pathlib.Path(plan['remote_plan']).parent
root.mkdir(mode=0o700)
raw=base64.b64decode(value['wrapper'],validate=True)
assert hashlib.sha256(raw).hexdigest()==plan['wrapper_sha256']
(root/'operator_admin_renewal.py').write_bytes(raw)
(root/'plan.json').write_text(json.dumps(plan,sort_keys=True,separators=(',',':')))
print(json.dumps({'installed':plan['operation']}))
"""
        import base64
        payload = core.canonical(dict(plan=plan, wrapper=base64.b64encode((root / 'operator-code/operator_admin_renewal.py').read_bytes()).decode()))
        report['install'] = {role: ssh(root, role, code, raw=payload) for role in sandbox.ROLES}
        stage = 'OPERATOR_RENEWAL'
        report['issuance'] = 'UNKNOWN'
        report['operation'] = plan['operation']
        result = broker.run(plan, plan_hash, root / 'operator-evidence')
        report['issuance'] = result['result']
        report['result'] = result
        stage = 'INDEPENDENT_PRE_CLEANUP'
        exports = core.read_json(root / 'operator-evidence/independent-exports.json')
        expected = core.read_json(root / 'operator-evidence/verification-request.json')
        report['independent'] = broker.verify_exports(plan, exports, expected)
        assert report['independent']['verified'] is True
        report['status'] = 'PASS'
    except Exception as error:
        report['first_failure'] = dict(stage=stage, type=type(error).__name__, reason=str(error)[:4096])
        report['status'] = 'UNKNOWN'
    finally:
        for role, guest in guests.items():
            if plan is not None:
                try:
                    slot = 'NL' if role == 'NL1' else role
                    report.setdefault('final_readbacks', {})[role] = broker.run_remote(
                        broker.command(plan, slot, core.sha(core.canonical(plan)), 'readback'), b'')
                except Exception as error:
                    report.setdefault('readback_errors', {})[role] = type(error).__name__
                try:
                    code = """import base64,hashlib,json,pathlib
root=pathlib.Path(REPLACE)
files={};total=0
for path in root.rglob('*'):
 if path.is_file() and not path.is_symlink():
  raw=path.read_bytes();entry={'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
  if len(raw)<200000 and total+len(raw)<500000: entry['b64']=base64.b64encode(raw).decode();total+=len(raw)
  else: entry['omitted']='BOUNDED_DIAGNOSTIC_LIMIT'
  files[str(path.relative_to(root))]=entry
print(json.dumps(files))
""".replace('REPLACE', repr(str(Path(plan['remote_plan']).parent)))
                    core.durable(root / (role + '-operator-files.private.json'), ssh(root, role, code))
                except Exception as error:
                    report.setdefault('export_errors', {})[role] = type(error).__name__
            report['flush'][role] = guest.flush_confirmed()
        for role, guest in guests.items():
            try:
                guest.monitor('system_powerdown')
                guest.process.wait(timeout=20)
                report['graceful'][role] = guest.process.returncode == 0
            except Exception:
                report['forced'].append(role)
                report['graceful'][role] = False
            finally:
                guest.stop()
        report['processes_stopped'] = all(guest.process.poll() is not None for guest in guests.values())
        report['elapsed_seconds'] = time.time() - report['started']
        if set(guests) != set(sandbox.ROLES) or report['forced'] or any(value['result'] != 'PASS' for value in report['flush'].values()):
            report['status'] = 'UNKNOWN'
        core.durable(root / 'operator-physical-result.json', report)
    return 0 if report['status'] == 'PASS' else 1


def host(root):
    source = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(source), str(source / 'scripts')]
    from scripts import owner_week_service_sandbox as sandbox
    import operator_admin_renewal as core
    assert not (root / 'operator-launch.intent.json').exists() and not (root / 'boot.intent.json').exists()
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=source).strip(), 'SOURCE_CHECKPOINT_REQUIRED'
    runner = subprocess.check_output(['docker', 'image', 'inspect', sandbox.RUNNER_IMAGE, '--format', '{{.Id}}'], text=True).strip()
    transport_preflight = runner_transport_preflight(runner)
    capacity = sandbox.resource_admission(root)
    images = core.read_json(root / 'image-seals.json')
    assert set(images) == set(sandbox.ROLES) and all(sha(root / (role + '.img')) == digest for role, digest in images.items())
    code = root / 'operator-code'
    code.mkdir(mode=0o700)
    fixtures = root / 'operator-fixtures'
    fixtures.mkdir(mode=0o700)
    for name in ('operator_admin_renewal.py', 'operator_admin_broker.py'):
        shutil.copyfile(source / 'scripts' / name, code / name)
    for name in ('operator_admin_qualification.py', 'operator_admin_physical.py'):
        shutil.copyfile(source / 'tests/fixtures' / name, fixtures / name)
    runtime = Path('/mnt/data/family-connect-work/week-successor-2b1-native-20261212/prepared-reviewed/executable_sources/var/lib/fc-profile-control/mesh2-fcb3116414571654/renewal')
    shutil.copytree(runtime, root / 'verification-runtime')
    for name in ('rootfs.tar', 'clean-base', 'overlays', 'fresh-ssh'):
        path = root / name
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    image = subprocess.check_output(['docker', 'image', 'inspect', sandbox.BASE_IMAGE, '--format', '{{.Id}}'], text=True).strip()
    preflight = sandbox.image_preflight(image, runner)
    source_files = {str(path.relative_to(root)): sha(path) for directory in (code, fixtures) for path in directory.iterdir()}
    core.durable(root / 'operator-launch.intent.json', dict(images=images, boot=core.read_json(root / 'boot-assets.json'),
        source_files=source_files, capacity=capacity, runner=runner, transport_preflight=transport_preflight,
        preflight=preflight, source_sha=subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip(), replay=False, production_connections=0))
    dependencies = '/mnt/data/family-connect-work/week-successor-2b1-native-root-20261212/dependencies'
    name = 'fc-operator-admin-' + core.read_json(root / 'issuance-mode.json')['operation'].split('-')[-1]
    core.durable(root / 'operator-container.json', dict(name=name))
    command = ['docker', 'run', '--rm', '--name', name, '--network', 'none', '--device', '/dev/kvm',
        *sandbox.resources.docker_resources(sandbox.resources.resource_profile()), '--read-only', '--tmpfs', '/tmp:exec,mode=1777',
        '--tmpfs', '/run:mode=755', '-v', str(root) + ':/work', '-v', dependencies + ':/verification:ro',
        '-v', str(Path(dependencies).parent / 'dependencies.private.json') + ':/verification-manifest.json:ro',
        '--entrypoint', 'python3', runner, '-B', '/work/operator-fixtures/operator_admin_physical.py', '--inside', '/work']
    result = subprocess.run(command, timeout=1500, check=False)
    image = subprocess.check_output(['docker', 'image', 'inspect', sandbox.BASE_IMAGE, '--format', '{{.Id}}'], text=True).strip()
    subprocess.run(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work', '--entrypoint', 'chown',
                    image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work'], check=True, timeout=120)
    core.durable(root / 'operator-host-exit.json', dict(exit=result.returncode, utc=time.time()))
    return result.returncode


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inside', type=Path)
    parser.add_argument('--host', type=Path)
    args = parser.parse_args()
    raise SystemExit(inside(args.inside) if args.inside else host(args.host))
