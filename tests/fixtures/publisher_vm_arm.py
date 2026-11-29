"""Arm a new lab-only coordinator without replacing the retained failed operation."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    assert subprocess.check_output(['systemd-detect-virt'], text=True).strip() in ('kvm', 'qemu')
    assert not Path('/run/fc-boot2.sock').exists(), 'LAB_RUNTIME_MUST_BE_CLOSED'
    source = Path(__file__).resolve().parents[2]
    home = Path('/opt/fc-publisher-application')
    runtime = Path('/var/lib/fc-publisher-vm')
    assert not home.exists() and not runtime.exists(), 'LAB_NEW_OPERATION_ROOT_REQUIRED'
    prior = Path('/opt/fc-application')
    shutil.copytree(prior, home)
    runtime.mkdir(mode=0o700)
    for name in ('application_runtime.py', 'application_readback.py', 'publisher_vm_driver.py', 'docker_authz_checks.py'):
        shutil.copyfile(source / 'tests' / 'fixtures' / name, home / name)
    blueprint = json.loads(Path('/var/lib/fc-boot2-vm/blueprint.json').read_bytes())
    blueprint['armed_boot'] = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    deployment = json.loads((home / 'deployment.json').read_bytes())
    blueprint['publisher'] = deployment['containers']['publisher']
    assert set(blueprint['publisher']) == {'name', 'spec', 'networks'}
    units = []
    for suffix in ('prepare', 'policy', 'runtime'):
        old = Path('/etc/systemd/system/fc-boot2-' + suffix + '.service')
        target = Path('/etc/systemd/system/fc-publisher-' + suffix + '.service')
        assert not target.exists()
        content = old.read_text().replace('fc-boot2-', 'fc-publisher-').replace('/var/lib/fc-boot2-vm', str(runtime))
        content = content.replace('/opt/fc-network-source', str(source))
        target.write_text(content)
        units.append(target)
    unit = Path('/etc/systemd/system/fc-publisher-application.service')
    unit.write_text('[Unit]\nRequires=fc-publisher-runtime.service fc-lab-mailbox.service\n'
        'After=fc-publisher-runtime.service fc-lab-mailbox.service family-connect-support.service ssh.service\n'
        '[Service]\nType=oneshot\nRemainAfterExit=yes\nRestart=no\nKillMode=control-group\n'
        'TimeoutStartSec=240\nTimeoutStopSec=10\nEnvironment=PYTHONDONTWRITEBYTECODE=1\n'
        f'Environment=PYTHONPATH={source}\nWorkingDirectory={source}\n'
        f'ExecStart=/usr/bin/python3 -B -m control.application_boot --root {runtime} --manifest {home}/application.json\n'
        '[Install]\nWantedBy=multi-user.target\n')
    units.append(unit)
    retained = {path: digest(path) for path in blueprint['sources']}
    assert retained == blueprint['sources'], 'LAB_PREDECESSOR_SOURCE_CHANGED'
    blueprint['sources'].update({str(path): digest(path) for path in [*units, *source.rglob('*.py')]})
    (runtime / 'blueprint.json').write_text(json.dumps(blueprint, sort_keys=True))
    manifest = json.loads((prior / 'application.json').read_bytes())
    for mapping in manifest['persistent']:
        info = Path(mapping['source']).stat()
        assert [info.st_dev, info.st_ino] == mapping['identity'], 'LAB_PERSISTENT_CHANGED'
    files = [*home.glob('*.py'), home / 'deployment.json', *units, *source.rglob('*.py')]
    manifest['sources'].update({str(path): digest(path) for path in files})
    manifest['runtime'] = str(runtime)
    manifest['driver'] = ['/usr/bin/python3.14', str(home / 'publisher_vm_driver.py')]
    (home / 'application.json').write_text(json.dumps(manifest, sort_keys=True))
    subprocess.run(['systemctl', 'disable', 'fc-boot2-runtime.service', 'fc-application.service'], check=True, capture_output=True)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', 'fc-publisher-runtime.service', unit.name], check=True, capture_output=True)
    os.sync()
    print(json.dumps(dict(next_boot_only=True, runtime=str(runtime), home=str(home), old_sources_preserved=retained,
        blueprint_sha256=digest(runtime / 'blueprint.json'), manifest_sha256=digest(home / 'application.json'))))


if __name__ == '__main__':
    main()
