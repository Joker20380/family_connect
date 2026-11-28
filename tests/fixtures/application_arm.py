"""Arm the disposable application coordinator only after synthetic prestate preparation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    root = Path('/opt/fc-application')
    destination = root / 'application.json'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replace-next-boot', action='store_true')
    args = parser.parse_args()
    if destination.exists():
        assert args.replace_next_boot, 'LAB_APPLICATION_ALREADY_ARMED'
        sys.path.insert(0, '/opt/fc-application-source')
        from control.docker_boot import selected
        assert (selected('/var/lib/fc-boot2-vm') / 'application-complete.json').exists(), 'LAB_PRIOR_APPLICATION_INCOMPLETE'
        backup = root / ('application-retired-' + digest(destination) + '.json')
        with backup.open('xb') as stream:
            stream.write(destination.read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
    accepted = json.loads(Path('/opt/family-connect-support/accepted-root.json').read_bytes())['root']
    assert '--subscription-feed' in json.loads(Path(accepted, 'plan.json').read_bytes())['new_argv']
    source = Path('/opt/fc-application-source')
    unit = Path('/etc/systemd/system/fc-application.service')
    unit.write_text('[Unit]\nDescription=Disposable bounded full application recovery\n'
        'Requires=fc-boot2-runtime.service fc-lab-mailbox.service\n'
        'After=fc-boot2-runtime.service fc-lab-mailbox.service family-connect-support.service ssh.service\n'
        '[Service]\nType=oneshot\nRemainAfterExit=yes\nRestart=no\nKillMode=control-group\n'
        'TimeoutStartSec=240\nTimeoutStopSec=10\nEnvironment=PYTHONDONTWRITEBYTECODE=1\n'
        f'WorkingDirectory={source}\nExecStart=/usr/bin/python3 -B -m control.application_boot '
        '--root /var/lib/fc-boot2-vm --manifest /opt/fc-application/application.json\n'
        '[Install]\nWantedBy=multi-user.target\n')
    files = [Path('/usr/bin/python3').resolve(), unit, *root.glob('*.py'), root / 'deployment.json']
    files += list(source.rglob('*.py'))
    files += list(Path('/opt/fc-support-tools').rglob('*.py'))
    files += list(Path('/opt/family-connect-support/app').rglob('*.py'))
    files += [Path('/opt/candidate.pyz'), Path('/opt/fc-images.tar')]
    files += list(Path('/etc/systemd/system').glob('fc-lab-*.*'))
    files += [Path('/etc/systemd/system/family-connect-support.service')]
    persistent = []
    for filename, disposition in (
        ('/var/lib/fc-boot2-vm/business/pg', 'business'),
        ('/var/lib/fc-boot2-vm/business/application/local', 'business'),
        ('/var/lib/fc-boot2-vm/business/application/aliases.json', 'configuration'),
        ('/var/lib/family-connect-support/business', 'business'),
        ('/var/lib/family-connect-support/isolated-mailbox', 'history'),
        ('/var/lib/fc-support-bindings', 'projection-original-expiry'),
        ('/etc/fc-lab-collector', 'secret-reference')):
        info = Path(filename).stat()
        persistent.append(dict(source=filename, identity=[info.st_dev, info.st_ino], disposition=disposition))
    value = dict(schema=1, runtime='/var/lib/fc-boot2-vm', sources={str(filename): digest(filename) for filename in files},
        driver=['/usr/bin/python3.14', str(root / 'application_runtime.py')],
        timeouts=dict(images=120, postgres=60, support=170, console=60, publisher=60, normal=100), persistent=persistent)
    destination.write_text(json.dumps(value, sort_keys=True))
    destination.chmod(0o600)
    subprocess.run(['systemctl', 'daemon-reload'], check=True, timeout=10)
    subprocess.run(['systemctl', 'enable', 'fc-application.service'], check=True, capture_output=True, timeout=10)
    print('LAB_APPLICATION_ARMED_NEXT_BOOT_ONLY')


if __name__ == '__main__':
    main()
