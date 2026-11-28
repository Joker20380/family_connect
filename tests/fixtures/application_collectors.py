"""Disposable native collector cycles against a forced-command loopback receiver."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path('/var/lib/fc-support-bindings')
SECRET = Path('/etc/fc-lab-collector')
TOOLS = '/opt/fc-support-tools'
SOURCE = '/opt/family-connect-support/app'
PYTHON = '/opt/basic-python/bin/python'


def execute(*args):
    return subprocess.run(args, capture_output=True, check=True, timeout=30).stdout


def export():
    import RNS
    mailbox = Path('/var/lib/family-connect-support/isolated-mailbox')
    manifest = json.loads(Path(json.loads((mailbox / 'selected.json').read_bytes())['manifest']).read_bytes())
    observed = int(time.time())
    request = os.environ.get('SSH_ORIGINAL_COMMAND', '')
    if request == 'support-bindings':
        peer = RNS.Identity.from_file(str(mailbox / 'relay.identity'))
        result = dict(schema=1, sequence=time.time_ns() // 1000000, expires_at=observed + 100,
            sender_public=manifest['support_public'], devices=[], node=dict(host='127.0.0.1', port=41990,
                public_key=peer.get_public_key().hex(), expires_at=observed + 100))
    else:
        matched = re.fullmatch(r'subscription-notifications (-1|0) (none|[a-f0-9]{64})', request)
        assert matched is not None, 'LAB_EXPORT_COMMAND'
        cursor = int(matched[1])
        anchor = None if matched[2] == 'none' else matched[2]
        genesis = hashlib.sha256(b'null').hexdigest()
        assert (cursor, anchor) in ((-1, None), (0, genesis)), 'LAB_EXPORT_CURSOR'
        result = dict(schema=1, cursor=cursor, anchor=anchor, position=0, position_hash=genesis, highwater=0,
                      events=[], subscriptions=[], baseline_count=0, observed_at=observed, expires_at=observed + 100)
    print(json.dumps(result))


def install():
    sys.path.insert(0, TOOLS)
    from control.capture_gate import initialize
    assert not SECRET.exists() and not ROOT.exists(), 'LAB_COLLECTORS_ALREADY_EXIST'
    SECRET.mkdir(mode=0o700)
    ROOT.mkdir(mode=0o750)
    os.chown(ROOT, 0, 980)
    gate = initialize(ROOT / 'capture-owner-collectors')
    binding = dict(schema=1, application=SOURCE, gate=str(gate.directory), pins=gate.pins)
    destination = Path('/opt/family-connect-support/owner-collectors-capture.json')
    destination.write_text(json.dumps(binding, sort_keys=True, separators=(',', ':')) + '\n')
    destination.chmod(0o600)
    execute('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(SECRET / 'reader'))
    public = (SECRET / 'reader.pub').read_text().strip()
    with Path('/root/.ssh/authorized_keys').open('a') as stream:
        stream.write('\nrestrict,command="' + PYTHON + ' /opt/fc-application/application_collectors.py export" ' + public + '\n')
    public_host = Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().split()
    (SECRET / 'known_hosts').write_text('127.0.0.1 ' + ' '.join(public_host[:2]) + '\n')
    for name, module, filename in (('bindings', 'support_bindings', 'current.json'),
                                   ('notifications', 'subscription_collector', 'subscriptions.json')):
        command = (f'{PYTHON} -B -m provisioning.{module} --host 127.0.0.1 --key {SECRET}/reader '
                   f'--known-hosts {SECRET}/known_hosts --output {ROOT}/{filename}')
        if name == 'notifications':
            command += ' --socket /run/family-connect-support/worker.sock'
        Path('/etc/systemd/system/fc-lab-' + name + '.service').write_text(
            '[Unit]\nAfter=family-connect-support.service ssh.service\n'
            'ConditionPathExists=/run/fc-lab-application-collectors-permit\n[Service]\nType=oneshot\n'
            f'WorkingDirectory={SOURCE}\nExecStart={command}\nTimeoutStartSec=25\nUMask=0027\n')
        Path('/etc/systemd/system/fc-lab-' + name + '.timer').write_text(
            '[Unit]\nDescription=Disposable ordinary collector cycle\n[Timer]\nOnActiveSec=1\n'
            'OnUnitActiveSec=30\nAccuracySec=1\n[Install]\nWantedBy=timers.target\n')
    execute('systemctl', 'daemon-reload')
    print('LAB_COLLECTORS_PREPARED_NOT_STARTED')


if __name__ == '__main__':
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    sys.path.insert(0, TOOLS)
    assert sys.argv[1:] in (['export'], ['install'])
    (export if sys.argv[1] == 'export' else install)()
