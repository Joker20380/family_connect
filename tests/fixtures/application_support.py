"""Marked disposable VM only: accepted support forward recovery, never data rollback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import secrets
import shutil
import subprocess
import sys
import time

from application_mailbox import Channel


HOME = Path('/opt/family-connect-support')
DATA = Path('/var/lib/family-connect-support')
TOOLS = Path('/opt/fc-support-tools')
PYTHON = '/opt/basic-python/bin/python'
MAILBOX = DATA / 'isolated-mailbox'
CHANNEL = '/run/fc-lab-mailbox.sock'


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=30).stdout


def save(path, value):
    from scripts.control_ha_mailbox_startup import encoded
    raw = encoded(value)
    if path.exists():
        assert path.read_bytes() == raw, 'LAB_RECORD_CHANGED'
        return
    temporary = path.with_name('.' + secrets.token_hex(16))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)
    temporary.unlink()


def select(root):
    temporary = HOME / ('.selected-' + secrets.token_hex(16))
    save(temporary, dict(root=str(root)))
    os.replace(temporary, HOME / 'accepted-root.json')
    descriptor = os.open(HOME, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def wait(predicate, seconds=40):
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() >= deadline:
            raise TimeoutError('LAB_SUPPORT_DEADLINE')
        time.sleep(.1)


def bootstrap(root, *, new_lab_prestate=False):
    from scripts import control_ha_handoff as handoff
    from scripts import control_ha_support_replace as replace
    from messenger.store import Store

    assert not root.exists(), 'LAB_BOOTSTRAP_ALREADY_EXISTS'
    if (HOME / 'accepted-root.json').exists():
        assert new_lab_prestate, 'LAB_NEW_PRESTATE_NOT_REQUESTED'
        previous = Path(json.loads((HOME / 'accepted-root.json').read_bytes())['root'])
        controller = replace.Replacement(previous)
        controller.verify(controller.validate())
        retained = HOME / ('retired-prestate-' + root.name)
        retained.mkdir(mode=0o700)
        files = replace.files(controller.manager.state())
        for filename in files:
            shutil.copyfile(filename, retained / hashlib.sha256(filename.encode()).hexdigest())
        save(retained / 'prestate.json', dict(previous=str(previous), files=files,
             reason='LAB_EFFECTIVE_SUBSCRIPTION_FEED_MISSING', data_restore_allowed=False))
        command('systemctl', 'stop', '--no-block', 'family-connect-support.service')
        wait(lambda: controller.manager.state()['MainPID'] == '0', seconds=360)
        replace.empty(controller.manager.state(), controller.plan['before']['ControlGroup'])
        assert controller.manager.state()['ExecMainCode'] == '1' and controller.manager.state()['ExecMainStatus'] == '0'
        os.rename(controller.dropin, retained / 'retired-dropin.conf')
    account = pwd.getpwnam('fc-support')
    store = DATA / 'business'
    if not store.exists():
        store.mkdir(mode=0o700)
        key = secrets.token_bytes(32)
        (store / 'key').write_bytes(key)
        (store / 'key').chmod(0o600)
        database = Store(store / 'store', key, create=True)
        with database._db:
            database._put('cold-application-preservation', dict(value='disposable-business', generation=1))
        database.close()
    replace.own(store, account.pw_uid, account.pw_gid)
    read_store = ('import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
                  'from messenger.store import Store;root=Path(sys.argv[2]);'
                  'store=Store(root/"store",(root/"key").read_bytes(),create=False);'
                  '\nif store._get("cold-application-preservation") is None:\n'
                  ' with store._db:store._put("cold-application-preservation",dict(value="disposable-business",generation=1))\n'
                  'assert store._get("cold-application-preservation")==dict(value="disposable-business",generation=1);'
                  'print(store.chat_identity().get_public_key().hex());store.close()')
    current_pid = int(replace.Manager().state()['MainPID'])
    if current_pid:
        arguments = replace.argv(current_pid)
        public = arguments[arguments.index('--sender-public') + 1]
    else:
        public = subprocess.check_output([PYTHON, '-I', '-B', '-c', read_store, str(TOOLS), str(store)],
                                         user=account.pw_uid, group=account.pw_gid, timeout=10).decode().strip()
    runtime = Path('/run/family-connect-support')
    runtime.mkdir(mode=0o750, exist_ok=True)
    runtime.chmod(0o750)
    os.chown(runtime, account.pw_uid, account.pw_gid)
    unit = ('[Unit]\nDescription=Disposable accepted support\nStartLimitIntervalSec=30\nStartLimitBurst=3\n'
            'ConditionPathExists=/run/fc-lab-support-permit\n'
            '[Service]\nType=simple\n'
            'User=fc-support\nGroup=fc-support-ipc\nWorkingDirectory=/opt/family-connect-support/app\n'
            'Environment=PYTHONDONTWRITEBYTECODE=1\nUMask=0077\nRestart=on-failure\nRestartSec=5\n'
            'RuntimeDirectory=family-connect-support\nRuntimeDirectoryMode=0750\nRuntimeDirectoryPreserve=yes\n'
            'TimeoutStopSec=40\nKillMode=control-group\n'
            f'ExecStart={PYTHON} -m provisioning.support_worker --store {store}/store --key {store}/key '
            f'--sender-public {public} --snapshot /var/lib/fc-support-bindings/current.json --runtime {store}/runtime '
            '--socket /run/family-connect-support/worker.sock --snapshot-uid 0 '
            '--subscription-feed /var/lib/fc-support-bindings/subscriptions.json\n'
            '[Install]\nWantedBy=multi-user.target\n')
    Path('/etc/systemd/system/family-connect-support.service').write_text(unit)
    command('systemctl', 'daemon-reload')
    Path('/run/fc-lab-support-permit').touch(mode=0o600)
    command('systemctl', 'enable', '--now', 'family-connect-support.service')
    wait(lambda: (runtime / 'worker.sock').exists())
    plan = replace.prepare(replace.Manager(), HOME / 'app', '/opt/candidate.pyz', root,
                           DATA / root.name, HOME / (root.name + '.pyz'), seconds=360, handoff=True)
    MAILBOX.mkdir(mode=0o700, exist_ok=True)
    manifest = MAILBOX / (root.name + '.json')
    save(manifest, dict(schema=1, generation=secrets.token_hex(32), support_public=public,
         owner_binding_sha256=hashlib.sha256(handoff.witness.encoded(plan['old_binding'])).hexdigest(),
         replacement_plan_sha256=replace.digest(root / 'plan.json')))
    command('systemctl', 'stop', 'fc-lab-mailbox.service') if (MAILBOX / 'selected.json').exists() else None
    temporary = MAILBOX / (root.name + '.selected')
    save(temporary, dict(manifest=str(manifest)))
    os.replace(temporary, MAILBOX / 'selected.json')
    mailbox_unit = ('[Unit]\nDescription=Disposable isolated native mailbox\n[Service]\nType=simple\n'
                    'CPUQuota=100%\nMemoryMax=768M\nRestart=no\nEnvironment=PYTHONDONTWRITEBYTECODE=1\n'
                    f'ExecStart={PYTHON} /opt/fc-application/application_mailbox.py --source {TOOLS} '
                    f'--root {MAILBOX} --socket {CHANNEL}\n[Install]\nWantedBy=multi-user.target\n')
    Path('/etc/systemd/system/fc-lab-mailbox.service').write_text(mailbox_unit)
    command('systemctl', 'daemon-reload')
    command('systemctl', 'enable', '--now', 'fc-lab-mailbox.service')
    def mailbox_ready():
        try:
            Channel(CHANNEL).call('observe')
            return True
        except (ConnectionRefusedError, FileNotFoundError):
            return False
    wait(mailbox_ready)
    admit(root)


def admit(root):
    from scripts import control_ha_handoff as handoff
    channel = Channel(CHANNEL)
    deadline = time.monotonic() + 390
    result = 'WAITING_INITIAL'
    while result.startswith('WAITING_'):
        assert time.monotonic() < deadline, 'LAB_HANDOFF_DEADLINE'
        result = handoff.Handoff(root, channel).run()
        time.sleep(.1)
    assert result == 'HANDOFF_OPEN_CAPTURE_DENIED', 'LAB_INITIAL_HANDOFF'
    select(root)
    print('LAB_INITIAL_SUPPORT_ACCEPTED_NO_CAPTURE')


def recover():
    from scripts import control_ha_support_replace as replace
    from scripts import control_ha_support_resume as resume
    from scripts import control_ha_support_observe as observer
    from scripts.control_ha_mailbox_startup import encoded

    channel = Channel(CHANNEL)
    current = Path(json.loads((HOME / 'accepted-root.json').read_bytes())['root'])
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    root = HOME / ('resume-' + boot)
    variant = replace.admission.MANDATORY_COLLECTOR_BASELINE
    if current == root:
        print(json.dumps(observer.observe(root, channel, baseline_variant=variant)))
        return
    if not root.exists():
        plan = resume.prepare(current, root, DATA / ('resume-' + boot), baseline_variant=variant)
    else:
        plan = json.loads((root / 'plan.json').read_bytes())
        assert json.loads((root / 'predecessor.json').read_bytes())['root'] == str(current), 'LAB_PREDECESSOR'
    manifest_path = root / 'next-manifest.json'
    if not manifest_path.exists():
        prior = channel.call('observe')['observed']
        public = json.loads(Path(json.loads((MAILBOX / 'selected.json').read_bytes())['manifest']).read_bytes())['support_public']
        channel.call('reclose', dict(action='RECLOSE', ticket=prior['ticket']))
        save(root / 'predecessor-reclosure.json', channel.call('observe'))
        save(manifest_path, dict(schema=1, generation=secrets.token_hex(32), support_public=public,
             owner_binding_sha256=hashlib.sha256(encoded(plan['old_binding'])).hexdigest(),
             replacement_plan_sha256=replace.digest(root / 'plan.json')))
    channel.call('advance', json.loads(manifest_path.read_bytes()))
    if not (root / 'handoff-open.json').exists():
        Path('/run/fc-lab-support-permit').touch(mode=0o600)
        assert resume.Resume(root, channel).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    result = observer.observe(root, channel, baseline_variant=variant)
    select(root)
    print(json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['bootstrap', 'admit', 'recover', 'observe'])
    parser.add_argument('--bootstrap-root', type=Path)
    parser.add_argument('--new-lab-prestate', action='store_true')
    args = parser.parse_args()
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    sys.path.insert(0, str(TOOLS))
    if args.action == 'observe':
        from scripts.control_ha_support_observe import observe
        from scripts.control_ha_legacy_support import MANDATORY_COLLECTOR_BASELINE
        current = json.loads((HOME / 'accepted-root.json').read_bytes())['root']
        print(json.dumps(observe(current, Channel(CHANNEL), baseline_variant=MANDATORY_COLLECTOR_BASELINE)))
    elif args.action in ('bootstrap', 'admit'):
        assert args.bootstrap_root is not None and args.bootstrap_root.parent == HOME
        if args.action == 'bootstrap':
            bootstrap(args.bootstrap_root, new_lab_prestate=args.new_lab_prestate)
        else:
            admit(args.bootstrap_root)
    else:
        recover()
