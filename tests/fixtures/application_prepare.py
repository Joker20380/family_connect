"""One-time synthetic business preparation; never called by boot recovery."""
import json
import os
from pathlib import Path
import secrets
import sys
import urllib.request

from application_runtime import HOME, HOST, command, ensure, health, sql, until, API, SOCKET


def main(finish_seed=False):
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    root = Path('/var/lib/fc-boot2-vm/business/application')
    if finish_seed:
        assert root.exists() and not (root / 'local/synthetic/registry.sqlite3').exists(), 'LAB_SEED_ALREADY_STARTED'
        seed(json.loads((HOME / 'deployment.json').read_bytes()))
        return
    assert not root.exists(), 'LAB_ALREADY_PREPARED'
    root.mkdir(mode=0o755)
    sys.path.insert(0, '/opt/fc-support-tools')
    from control.capture_gate import initialize
    from control.friends.pseudonyms import DOMAINS, prepare, save
    for name, uid in (('console-gate', 10001), ('publisher-gate', 1000)):
        gate = initialize(root / name)
        for child in [gate.directory, *gate.directory.rglob('*')]:
            os.chown(child, uid, uid)
    local = root / 'local'
    local.mkdir(mode=0o700)
    os.chown(local, 10001, 10001)
    aliases = prepare({domain: [] for domain in DOMAINS}, secrets.token_bytes(32), legacy_key=secrets.token_bytes(32))
    save(root / 'aliases.json', aliases)
    (root / 'aliases.json').chmod(0o644)
    token = root / 'publisher.token'
    token.write_text(secrets.token_hex(32))
    token.chmod(0o600)
    os.chown(token, 1000, 1000)
    spec = json.loads((HOME / 'deployment.json').read_bytes())
    assert sql("SELECT count(*) FROM pg_database WHERE datname='fc_control_plane'") == '0'
    password = spec['database_password']
    assert all(character.isalnum() or character in '-_' for character in password)
    sql("CREATE USER fc_control_plane PASSWORD '" + password + "'; CREATE DATABASE fc_control_plane OWNER fc_control_plane;")
    console = spec['containers']['console']
    ensure(API(SOCKET), console['name'], console['spec'])
    seed(spec)


def seed(spec):
    console = spec['containers']['console']
    def frontend():
        try:
            with urllib.request.urlopen('http://127.0.0.1:8765/admin/login/', timeout=2) as response:
                return response.status == 200
        except OSError:
            return False
    until(frontend)
    command(*HOST, 'exec', console['name'], 'python', 'manage.py', 'seed_demo')
    program = ('import django,os;os.environ["DJANGO_SETTINGS_MODULE"]="fc_control_plane.settings";django.setup();'
               'from django.contrib.auth import get_user_model;from fc_control_plane.capture import operation;'
               '\nwith operation():\n'
               ' get_user_model().objects.create_superuser("vm-reader",password=' + repr(spec['login_password']) + ')\n')
    command(*HOST, 'exec', '-i', console['name'], 'python', '-', data=program.encode())
    until(health)
    publisher = spec['containers']['publisher']
    ensure(API(SOCKET), publisher['name'], publisher['spec'])
    print('SYNTHETIC_PREPARATION_COMPLETE_NOT_BOOT_RECOVERY')


if __name__ == '__main__':
    assert sys.argv[1:] in ([], ['--finish-seed'])
    main(bool(sys.argv[1:]))
