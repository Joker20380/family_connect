"""Explicit network-none disposable-container regression; never starts sshd."""

import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, '/source')
from scripts import owner_week_issuance_images as images


def refused(role, expected):
    try:
        images.native_ssh_prerequisite(role)
    except Exception as error:
        assert expected in str(error), str(error)
        return str(error)
    raise AssertionError('Expected native prerequisite refusal')


def main():
    assert os.geteuid() == 0 and Path('/.dockerenv').exists()
    assert not any(line.split()[1] == '00000000' for line in Path('/proc/net/route').read_text().splitlines()[1:])
    root = Path('/opt/fc-test')
    root.mkdir(mode=0o700, exist_ok=True)
    Path('/run/sshd').mkdir(mode=0o755, exist_ok=True)
    images.issuance.write(root/'issuance-mode.json', dict(scope='FRESH_TEST_ONLY', operation='ssh-preboot-only'))
    images.issuance.write(root/'native-executor.json', dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY',
        production_credentials=[], fixture_operation='ssh-preboot-only'))
    results = {}
    for role in ('RU', 'NL1', 'NL2'):
        private = root/'host'
        private.unlink(missing_ok=True)
        private.with_suffix('.pub').unlink(missing_ok=True)
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(private)], check=True)
        images.issuance.write('/etc/fc-fixture-role', role, 0o644)
        images.issuance.write('/etc/fc-native-host.pub', private.with_suffix('.pub').read_bytes(), 0o644)
        images.issuance.write('/etc/ssh/sshd_config.fc-test', images.ssh_config(role, native_mode=True), 0o644)
        images.issuance.write('/etc/ssh/sshd_config', 'HostKey /etc/ssh/absent-test-host-key\n', 0o644)
        images.checked(['/usr/sbin/sshd', '-t', '-f', '/etc/ssh/sshd_config.fc-test'])
        broken_default = refused(role, 'ISSUANCE_NATIVE_SSH_COMMAND')
        images.issuance.write('/etc/ssh/sshd_config', images.DEFAULT_SSH_CONFIG, 0o644)
        good = images.native_ssh_prerequisite(role)
        private.rename(root/'temporarily-missing')
        missing = refused(role, 'ISSUANCE_NATIVE_SSH_COMMAND')
        (root/'temporarily-missing').rename(private)
        private.chmod(0o644)
        permissions = refused(role, 'ISSUANCE_NATIVE_SSH_COMMAND')
        private.chmod(0o600)
        images.issuance.write('/etc/fc-native-host.pub', 'ssh-ed25519 wrong-public-identity\n', 0o644)
        identity = refused(role, 'ISSUANCE_NATIVE_HOST_IDENTITY')
        images.issuance.write('/etc/fc-native-host.pub', private.with_suffix('.pub').read_bytes(), 0o644)
        results[role] = dict(valid=good, broken_default=broken_default, missing_key=missing,
                             inaccessible_key=permissions, wrong_identity=identity,
                             final=images.native_ssh_prerequisite(role))
    print(json.dumps(dict(scope='OFFLINE_EXACT_BINARY_NOT_VM_EXPERIMENT', roles=results)))


if __name__ == '__main__':
    main()
