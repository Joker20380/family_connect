"""Pinned historical mailbox code with a fresh persistent disposable runtime volume."""
import hashlib
import os
from pathlib import Path
import pwd
import tarfile
import time

from control import capture_mailbox

INPUTS = {'mailbox-code': 'ab2d6a09909a0e58f5980004e4c30af9ce3de77f7b3f92d4e862e5157d03033b',
          'mailbox-runtime': 'b9a6cee8da95e9a101de92b15df4136e23441aa04054a4e63a9bd3184bbaf7e7'}
ROOT = capture_mailbox.ROOT
CODE = ('__init__.py', 'chat.py', 'codec.py', 'mailbox.py', 'membership.py', 'relay.py', 'server.py', 'store.py', 'requirements.lock')


def archive(source, name):
    path = source/(name+'.tar.gz')
    assert 0 < path.stat().st_size < 32*1024**2
    assert hashlib.sha256(path.read_bytes()).hexdigest() == INPUTS[name], 'MAILBOX_CODE_INPUT_PIN'
    return tarfile.open(path)


def install(source, store):
    site = ROOT/'venv/lib/python3.14/site-packages'
    assert not site.exists(), 'MAILBOX_RUNTIME_INSTALL_ONCE'
    with archive(source, 'mailbox-runtime') as retained:
        members = retained.getmembers()
        assert len(members) <= 512
        total = 0
        for member in members:
            path = Path(member.name)
            assert not path.is_absolute() and '..' not in path.parts
            assert path.parts[0] in ('RNS', 'LXMF', 'cryptography', '_cffi_backend.cpython-314-x86_64-linux-gnu.so')
            assert member.uid == member.gid == 0 and not member.mode & 0o022
            if member.isdir():
                continue
            assert member.isfile() and member.size <= 32*1024**2
            total += member.size
            assert total <= 64*1024**2
            store(site/path, retained.extractfile(member).read(), member.mode)
    with archive(source, 'mailbox-code') as retained:
        for name in CODE:
            path = ROOT/'app/messenger'/name
            member = retained.getmember(str(path).lstrip('/'))
            assert member.isfile() and member.size < 256*1024
            raw = retained.extractfile(member).read()
            if path.exists():
                assert path.read_bytes() == raw, 'MAILBOX_INSTALLED_CODE_CONFLICT'
                path.chmod(0o644)
            else:
                store(path, raw, 0o644)
    for name, checksum in capture_mailbox.IMPORTS:
        assert hashlib.sha256((ROOT/'app'/name).read_bytes()).hexdigest() == checksum
    raw = (source/'chat.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == capture_mailbox.NATIVE
    store(ROOT/'accept_membership.py', raw)
    interpreter = ROOT/'venv/bin/python'
    interpreter.parent.mkdir(parents=True)
    interpreter.symlink_to('/usr/bin/python3.14')
    store(ROOT/'venv/pyvenv.cfg', b'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n', 0o644)
    for directory in [*ROOT.parents[:-1], ROOT, *(path for path in ROOT.rglob('*') if path.is_dir())]:
        assert not directory.is_symlink() and directory.stat().st_uid == 0
        directory.chmod(0o755)
    return interpreter


def start(source, private, store, command):
    interpreter = install(source, store)
    assert not (ROOT/'node.identity').exists(), 'MAILBOX_IDENTITY_INSTALL_ONCE'
    try:
        pwd.getpwnam('fc-mailbox')
    except KeyError:
        command(['useradd', '--system', '--user-group', '--home-dir', '/nonexistent', '--shell', '/usr/sbin/nologin', 'fc-mailbox'])
    account = pwd.getpwnam('fc-mailbox')
    assert account.pw_uid != 0 and account.pw_dir == '/nonexistent' and account.pw_shell == '/usr/sbin/nologin'
    volume = private/'mailbox.ext4'
    with volume.open('xb') as output:
        output.truncate(64*1024**2)
        output.flush(); os.fsync(output.fileno())
    command(['mkfs.ext4', '-q', '-F', str(volume)])
    command(['modprobe', 'loop'])
    state = ROOT/'state'
    state.mkdir(mode=0o750)
    mount = command(['systemd-escape', '--path', '--suffix=mount', str(state)]).stdout.decode().strip()
    store(Path('/etc/systemd/system')/mount, ('[Mount]\nWhat='+str(volume)+'\nWhere='+str(state)+
        '\nType=ext4\nOptions=loop,nodev,nosuid\n[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'enable', '--now', mount])
    assert os.path.ismount(state) and state.stat().st_dev != ROOT.stat().st_dev
    os.chown(state, account.pw_uid, account.pw_gid)
    state.chmod(0o750)
    marker = os.urandom(16).hex()
    store(state/'.volume-id', (marker+'\n').encode(), 0o644)
    (state/'rns').mkdir(mode=0o750)
    os.chown(state/'rns', account.pw_uid, account.pw_gid)
    store(state/'rns/config', b'[reticulum]\n  enable_transport = No\n  share_instance = No\n[interfaces]\n  [[TCP Server Interface]]\n    type = TCPServerInterface\n    enabled = Yes\n    listen_ip = 0.0.0.0\n    listen_port = 4242\n', 0o644)
    command([str(interpreter), '-I', '-B', '-c',
        'import json,os,sys,RNS;from pathlib import Path;root=Path(sys.argv[1]);node=RNS.Identity();diagnostic=RNS.Identity();'
        'identity=root/"node.identity";identity.write_bytes(node.get_private_key());os.chown(identity,0,int(sys.argv[2]));identity.chmod(0o640);'
        'settings=dict(volume_id=sys.argv[3],public_key=node.get_public_key().hex(),allowed_public=[diagnostic.get_public_key().hex()]);'
        '(root/"settings.json").write_text(json.dumps(settings));(root/"settings.json").chmod(0o644);'
        '(root/"bootstrap.json").write_text(json.dumps(dict(server="10.87.0.1",port=4242,public_key=settings["public_key"])));'
        '(root/"bootstrap.json").chmod(0o600)', str(ROOT), str(account.pw_gid), marker])
    launcher = ROOT/'fixture-start.py'
    store(launcher, ('import sys,runpy\nsys.path.insert(0,'+repr(str(ROOT/'app'))+
        ')\nrunpy.run_module("messenger.server",run_name="__main__")\n').encode(), 0o644)
    unit = 'family-connect-mailbox.service'
    store(Path('/etc/systemd/system')/unit, ('[Unit]\nRequires='+mount+'\nAfter='+mount+
        '\n[Service]\nType=simple\nUser=fc-mailbox\nGroup=fc-mailbox\nExecStart='+str(interpreter)+
        ' -I -B '+str(launcher)+' --settings '+str(ROOT/'settings.json')+
        '\nProtectSystem=strict\nProtectHome=yes\nPrivateTmp=yes\nNoNewPrivileges=yes\nRestrictSUIDSGID=yes\nReadWritePaths='+str(state)+
        '\nMemoryMax=128M\nTasksMax=48\nRestart=no\n[Install]\nWantedBy=multi-user.target\n').encode(), 0o644)
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'enable', '--now', unit])
    deadline = time.monotonic()+15
    while True:
        observed = command(['systemctl', 'show', unit, '-p', 'ActiveState,InvocationID']).stdout.decode()
        properties = dict(line.split('=', 1) for line in observed.splitlines())
        assert properties['ActiveState'] in ('active', 'activating'), 'ACTUAL_MAILBOX_FAILED'
        logs = command(['journalctl', '--no-pager', '-o', 'cat', '-n', '8', '_SYSTEMD_INVOCATION_ID='+properties['InvocationID']]).stdout
        if b'"event": "ready"' in logs:
            break
        assert time.monotonic() < deadline, 'ACTUAL_MAILBOX_NOT_READY'
        time.sleep(.1)
    return dict(unit=unit, mount=mount, uid=account.pw_uid, gid=account.pw_gid, volume_id=marker)
