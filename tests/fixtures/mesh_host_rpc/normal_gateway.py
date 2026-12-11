"""Actual isolated Family gateway, profile store and admitted maintenance receiver."""
import base64
import hashlib
import json
import os
from pathlib import Path
import pwd
import stat
import time
import zipfile

from scripts import mesh_successor_maintenance as maintenance
from scripts.mesh_http_retirement import Budget, require
import successor_agent as native

ROOT = Path('/var/lib/fc-physical-closure')
RUNTIME = ROOT/'gateway-runtime'
INPUT = Path('/opt/fc-native-input')
SOURCE = Path('/opt/fc-rpc-source')


def maintenance_archive():
    raw = (INPUT/'maintenance-api.pyz').read_bytes()
    require(hashlib.sha256(raw).hexdigest() ==
        '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4', 'GATEWAY_MAINTENANCE_ARCHIVE_PIN')
    with zipfile.ZipFile(INPUT/'maintenance-api.pyz') as archive:
        require({'control/friends/profile_store.py', 'control/friends/restricted.py'} <= set(archive.namelist()),
                'GATEWAY_MAINTENANCE_ARCHIVE_MODULES')
    return raw


def metadata(path):
    value = path.stat()
    return dict(uid=value.st_uid, gid=value.st_gid, mode=value.st_mode & 0o7777)


def shared_directory(path, mode, *, uid=0, gid=0):
    path.mkdir(mode=mode)
    os.chown(path, uid, gid)
    path.chmod(mode)
    require(metadata(path) == dict(uid=uid, gid=gid, mode=mode), 'GATEWAY_SHARED_DIRECTORY_METADATA')


def publication_digest(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                (before.st_uid, before.st_gid) == (994, 981) and 0 < before.st_size <= 1024*1024 and
                not before.st_mode & 0o077, 'GATEWAY_PUBLISHED_DIRECTORY_METADATA')
        raw = os.read(descriptor, 1024*1024+1)
        after = os.fstat(descriptor)
        require(len(raw) == before.st_size and all(getattr(before, field) == getattr(after, field) for field in
                ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')),
                'GATEWAY_PUBLISHED_DIRECTORY_CHANGED')
        require(isinstance(json.loads(raw), dict), 'GATEWAY_PUBLISHED_DIRECTORY_DOCUMENT')
        return hashlib.sha256(raw).hexdigest()
    finally:
        os.close(descriptor)


def executable_runtime():
    from authority_inputs import complete_runtime, install
    interpreter = Path('/opt/apps/family_connect/friends-access/venv/bin/python')
    if not interpreter.exists():
        interpreter = install(INPUT, native.store)
    complete_runtime(INPUT, native.store)
    parent = interpreter.parents[2]
    require(parent == Path('/opt/apps/family_connect/friends-access') and parent.parent.resolve() == parent.parent,
            'GATEWAY_RUNTIME_PARENT_SCOPE')
    require(parent.parent.stat().st_uid in (0, 1000), 'GATEWAY_RUNTIME_PARENT_OWNER')
    os.chown(parent.parent, 0, 0)
    parent.parent.chmod(0o755)
    executable = interpreter.with_name('python-physical')
    raw = interpreter.resolve().read_bytes()
    if executable.exists():
        require(executable.read_bytes() == raw and executable.resolve() == executable, 'GATEWAY_INTERPRETER_CHANGED')
    else:
        native.store(executable, raw, 0o755)
    return executable


def stage(value):
    import closure_agent as agent
    agent.guard()
    require(native.ROLE in ('NL1', 'NL2') and value['role'] == native.ROLE and not RUNTIME.exists(), 'GATEWAY_PREPARE_SCOPE')
    require(set(value) == {'role', 'profile', 'anchor', 'business'}, 'GATEWAY_EXPORT_SCOPE')
    profile = value['profile']
    require(set(profile) == {'authority', 'certificate', 'private_key', 'revocations', 'family', 'gateway',
        'minimum_revision', 'minimum_crl'}, 'GATEWAY_PRIVATE_MATERIAL_SCOPE')
    require(hashlib.sha256(base64.b64decode(value['anchor'], validate=False)).hexdigest() ==
        value['business']['anchor_sha256'], 'GATEWAY_ANCHOR')
    interpreter = executable_runtime()
    RUNTIME.mkdir(mode=0o755)
    try:
        account = pwd.getpwnam('fc-friends')
        require((account.pw_uid, account.pw_gid) == (994, 981), 'GATEWAY_READER_IDENTITY')
    except KeyError:
        native.command(['groupadd', '-g', '981', 'fc-friends'])
        native.command(['useradd', '--system', '-u', '994', '-g', '981', '--home-dir', '/nonexistent',
                        '--shell', '/usr/sbin/nologin', 'fc-friends'])
    for path in (ROOT,):
        require(metadata(path) == dict(uid=0, gid=0, mode=0o700), 'GATEWAY_PRIVATE_ROOT')
    public = Path('/var/lib/fc-physical-gateway')
    shared_directory(public, 0o755)
    profile_parent, publisher_parent = public/'profile', public/'published'
    shared_directory(profile_parent, 0o750, gid=981)
    shared_directory(publisher_parent, 0o1770, gid=981)
    profile_file, directory_file = profile_parent/'profile.json', publisher_parent/'directory.json'
    native.store(profile_file, profile, 0o640)
    os.chown(profile_file, 0, 981)
    binary = public/'mesh-core'
    require(hashlib.sha256((INPUT/'mesh-core').read_bytes()).hexdigest() ==
        '968216f5ddc5442229d667e07ce1a9bbd038a9574e0edd8709f396980d0c39ff', 'GATEWAY_CORE_PIN')
    native.store(binary, (INPUT/'mesh-core').read_bytes(), 0o755)
    readiness = public/'relay-ready.py'
    native.store(readiness, (SOURCE/'tests/fixtures/mesh_transfer_relay_ready.py').read_bytes(), 0o644)
    entry = public/'ready-entry.py'
    native.store(entry, ('import os,runpy\nfrom pathlib import Path\n'
        'assert os.environ.get("FC_LOCAL_CORE")=="1"\n'
        'assert Path("/etc/hostname").read_text().strip()=="fc-physical-'+native.ROLE.lower()+'"\n'
        'runpy.run_path('+repr(str(readiness))+')["wait_for_relay"]()\n').encode(), 0o644)
    relay, consumer = 'fc-physical-mesh-relay.service', 'fc-physical-mesh-gateway.service'
    units = Path('/etc/systemd/system')
    native.store(units/relay, ('[Unit]\nAfter=network.target\n[Service]\nUser=fc-friends\nGroup=fc-friends\n'
        'ExecStart='+str(binary)+' -mode relay -listen 127.0.0.1:19090\nEnvironment=FC_LOCAL_CORE=1\n'
        'NoNewPrivileges=yes\nUMask=0077\nRestart=on-failure\n[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    native.store(units/consumer, ('[Unit]\nRequires='+relay+'\nAfter='+relay+'\n[Service]\n'
        'User=fc-friends\nGroup=fc-friends\nExecStartPre=/usr/bin/python3.14 -I -B '+str(entry)+'\n'
        'ExecStart='+str(binary)+' -mode gateway -listen 127.0.0.1:18444 -relay 127.0.0.1:19090'
        ' -family-config '+str(profile_file)+' -directory-export '+str(directory_file)+' -duration 1h'+
        ' -echo 127.0.0.1:4242 -https 127.0.0.1:8443\nEnvironment=FC_LOCAL_CORE=1\n'
        'NoNewPrivileges=yes\nUMask=0077\nRestart=on-failure\n[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    native.command(['systemctl', 'daemon-reload'])
    started = native.command(['systemctl', 'enable', '--now', consumer], check=False)
    if started.returncode:
        observed = native.command(['systemctl', 'show', consumer, '-p', 'InvocationID', '-p', 'Result',
                                  '-p', 'ExecMainStatus', '-p', 'ExecStartPre'], check=False)
        logs = native.command(['journalctl', '--no-pager', '-o', 'cat', '-n', '12', '-u', consumer], check=False)
        native.store(RUNTIME/'start-failure.json', dict(returncode=started.returncode,
            observation=observed.stdout.decode(), journal=logs.stdout.decode()))
        raise RuntimeError('ACTUAL_PHYSICAL_GATEWAY_START_FAILED:'+logs.stdout.decode()[-1500:])
    budget = Budget(time.time()+30)
    while not directory_file.is_file():
        budget.remaining()
        time.sleep(.1)
    contracts = [[str(path), hashlib.sha256(path.read_bytes()).hexdigest(), metadata(path)] for path in
                 (binary, readiness, entry, units/relay, units/consumer)]
    control = RUNTIME/'control'
    control.mkdir(mode=0o700)
    for name in ('state', 'profile-operations'):
        (control/name).mkdir(mode=0o700)
    native.store(control/'profile.lock', b'')
    parent = publisher_parent.stat()
    locator = native.store(control/'locator.json', dict(schema=1, lock_version=1, profile=str(profile_file),
        lock=str(control/'profile.lock'), operations=str(control/'profile-operations'), reader_gid=981,
        directory=dict(path=str(directory_file), metadata=metadata(directory_file),
            publisher_parent=dict(path=str(publisher_parent), **metadata(publisher_parent), device=parent.st_dev, inode=parent.st_ino),
            publisher_contract=contracts)))
    runtime = RUNTIME/'renewal'
    runtime.mkdir(mode=0o700)
    files = {}
    for path in sorted((SOURCE/'deploy/friends/restricted/maintenance').glob('*.py')):
        files[path.name] = native.store(runtime/path.name, path.read_bytes())
    hashes = {name: binding['sha256'] for name, binding in files.items()}
    archive = native.store(RUNTIME/'api.pyz', maintenance_archive())
    snapshot = native.store(RUNTIME/'snapshot.pyz', (INPUT/'snapshot-api.pyz').read_bytes())
    anchor = native.store(control/'anchor.pub', value['anchor'].encode())
    node = dict(schema=1, role='NL', live=str(publisher_parent), state=str(control/'state'), database=None,
        anchor=anchor['path'], anchor_sha256=value['business']['anchor_sha256'], api_archive=archive['path'], api_sha256=archive['sha256'],
        service_units=[consumer], source_files=hashes, source_sha256=maintenance.rpc.digest(maintenance.rpc.canonical(hashes)),
        admission_mode='all_activated', gateway_ids=value['business']['gateway_ids'], gateway_slot='NL' if native.ROLE == 'NL1' else 'NL2',
        profile_locator=locator['path'], profile_locator_sha256=locator['sha256'])
    node_binding = native.store(control/'node.json', node)
    native.store(RUNTIME/'staged.json', dict(node=node_binding, runtime=dict(files, **{'api.pyz': archive}),
        snapshot_archive=snapshot, business=value['business'], python=maintenance.receiver.pin(interpreter.resolve()),
        consumer=consumer, directory=str(directory_file)))
    return dict(result='ACTUAL_PHYSICAL_GATEWAY_STAGED', consumer=consumer,
                directory_sha256=publication_digest(directory_file))


def bind():
    import closure_agent as agent
    from successor_inputs import HOST_ROOT
    agent.guard()
    require(native.ROLE in ('NL1', 'NL2') and not (RUNTIME/'prepared.json').exists(), 'GATEWAY_BIND_SCOPE')
    staged = json.loads(maintenance.read(RUNTIME/'staged.json'))
    node = json.loads(maintenance.receiver.pinned(staged['node']))
    policy = dict(schema=maintenance.SCHEMA, source_sha256=maintenance.receiver.pin(maintenance.__file__)['sha256'],
        dependencies=maintenance.dependencies(), python=staged['python'],
        host=maintenance.receiver.pin(HOST_ROOT/'plan.json'), node=staged['node'], runtime=staged['runtime'],
        snapshot_archive=staged['snapshot_archive'], cycle_seconds=600)
    binding = native.store(RUNTIME/'control/maintenance.json', policy)
    maintenance.load(Path(binding['path']), binding['sha256'])
    native.store(RUNTIME/'prepared.json', dict(policy=binding, node=staged['node'], business=staged['business'],
        python=staged['python']['path'], consumer=staged['consumer']))
    return dict(result='ACTUAL_PHYSICAL_GATEWAY_PREPARED', policy=binding, configuration=policy,
        source_sha256=node['source_sha256'], consumer=staged['consumer'],
        directory_sha256=publication_digest(Path(staged['directory'])))


def authorize(public):
    import closure_agent as agent
    agent.guard()
    prepared = json.loads((RUNTIME/'prepared.json').read_bytes())
    binding = prepared['policy']
    require(public.startswith('ssh-ed25519 ') and len(public.split()) == 3, 'GATEWAY_MAINTENANCE_SSH_KEY')
    line = ('restrict,command="'+native.PYTHON+' -I -B '+maintenance.__file__+' --config '+binding['path']+
        ' --sha256 '+binding['sha256']+'" '+public)
    with (ROOT/'successor-keys').open('ab') as stream:
        stream.write((line+'\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    return dict(result='PHYSICAL_MAINTENANCE_KEY_INSTALLED', public_sha256=hashlib.sha256(public.encode()).hexdigest())
