"""Fresh KVM-only operator carrier qualification; never a production installer."""
import argparse
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import uuid
from unittest.mock import patch


def load_driver(path):
    specification = importlib.util.spec_from_file_location('accepted_image_preboot', path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def bootstrap_materials(original, root, source_files, **kwargs):
    from scripts import owner_week_issuance_sandbox as issuance
    issuance.native.imports()
    from node import dispatch
    from production_controller import ProductionController
    from control.friends.restricted import iso
    current = int(time.time())
    historical = current - 12000
    original(root, source_files, now=historical)
    nodes = issuance.participants(root)
    class Barrier:
        def __init__(self, node):
            self.node, self.quiet = node, False

        def stopped(self):
            return self.quiet

        def quiesce(self):
            self.quiet = True

        def resume(self, **bindings):
            assert bindings == dict(commit_decided=True, equality_verified=True)
            self.quiet = False
            if self.node.role == 'NL':
                path = self.node.live / 'directory.json'
                value = json.loads(path.read_bytes())
                value.update(issued_at=iso(historical), expires_at=iso(historical + 3599))
                issuance.write(path, value)

    class Local:
        def __init__(self, node):
            self.node = node

        def call(self, action, operation_id, payload=None):
            return dispatch(self.node, dict(schema=1, role=self.node.role, action=action,
                operation_id=operation_id, expected_source_sha256=issuance.native.SOURCE_SHA, payload=payload))
    for node in nodes.values():
        node.clock = lambda: historical
        node.barrier = Barrier(node)
    selected = {'RU': Local(nodes['RU']), 'NL': Local(nodes['NL1']), 'NL2': Local(nodes['NL2'])}
    operation = 'scheduled-' + str(historical) + '-' + uuid.uuid4().hex[:16]
    controller = ProductionController(Path(root) / 'coordinator', selected, nodes['RU'].validator, clock=lambda: historical)
    result = controller.run(operation, scheduled=True, approved_leaf_crl_schedule=True)
    assert result['result'] == 'COMMITTED', result
    for role in ('NL1', 'NL2'):
        path = nodes[role].live / 'directory.json'
        value = json.loads(path.read_bytes())
        value.update(issued_at=iso(current - 1), expires_at=iso(current + 3599))
        issuance.write(path, value)
        issuance.write(nodes['RU'].directory_destination('NL' if role == 'NL1' else 'NL2'), value)
    issuance.write('/work/offline-predecessor.json', dict(scope='OFFLINE_FIXTURE_GENESIS_NOT_PHYSICAL',
        operation=operation, result=result, clock=historical, constructed_at=current,
        terminals={role: issuance.terminal_archive(node.state, operation) for role, node in nodes.items()}))
    for node in nodes.values():
        os.close(node.pinned_archive_descriptor)
    return issuance.validate_initial(root, current)


def stage_terminal_role(root, destination, role):
    from scripts import owner_week_issuance_sandbox as issuance
    root, destination = Path(root), Path(destination)
    record = issuance.read(root / 'coordinator/transaction.json')
    assert record['state'] == 'COMMITTED' and record['commit_decided'] is True
    assert role in issuance.ROLES and not destination.exists()
    terminal = issuance.terminal_archive(root / role / 'state', record['operation_id'])
    destination.mkdir(mode=0o755, parents=True)
    def exact(source, target):
        shutil.copy2(source, target)
        info = os.stat(source)
        os.chown(target, info.st_uid, info.st_gid)
        return target
    shutil.copytree(root / role, destination / role, copy_function=exact)
    for directory, _, _ in os.walk(root / role):
        info = Path(directory).stat()
        os.chown(destination / Path(directory).relative_to(root), info.st_uid, info.st_gid)
    issuance.write(destination / 'fixture.json', issuance.read(root / 'fixture.json'))
    if role == 'RU':
        shutil.copytree(root / 'private', destination / 'private', copy_function=exact)
        shutil.copytree(root / 'coordinator', destination / 'coordinator', copy_function=exact)
    assert all(not (destination / other).exists() for other in issuance.ROLES if other != role)
    return dict(role=role, signer_present=role == 'RU', private_roles=[role], terminal=terminal,
                install_at=str(root), vm_launch_allowed=False)


def terminal_fixture_rebind(root, role):
    from scripts import owner_week_issuance_sandbox as issuance
    issuance.fixture_boundary()
    assert role in ('NL1', 'NL2')
    folder = Path(root) / role
    ledger = issuance.read(folder / 'state/completed.json')
    assert len(ledger) == 1 and not (folder / 'state/owner.json').exists()
    operation = next(iter(ledger))
    terminal = issuance.terminal_archive(folder / 'state', operation)
    profile = (folder / 'canonical/profile.json').read_bytes()
    configuration = folder / 'private/node.json'
    config = issuance.read(configuration)
    locator_path = folder / 'locator.json'
    assert config['source_sha256'] == issuance.native.SOURCE_SHA
    assert config['profile_locator_sha256'] == issuance.core.digest(locator_path.read_bytes())
    issuance.native.imports()
    from control.friends.profile_store import Locator, metadata
    locator = issuance.read(locator_path)
    publisher = folder / 'live'
    previous = locator['directory']['publisher_parent']
    assert previous['path'] == str(publisher)
    assert all(previous[name] == value for name, value in metadata(publisher.stat()).items())
    locator['directory']['publisher_parent'] = dict(path=str(publisher), **metadata(publisher.stat()),
                                                  device=publisher.stat().st_dev, inode=publisher.stat().st_ino)
    issuance.write(locator_path, locator, 0o640)
    config['profile_locator_sha256'] = issuance.core.digest(locator_path.read_bytes())
    issuance.write(configuration, config)
    Locator.load(locator_path).validate()
    assert profile == (folder / 'canonical/profile.json').read_bytes()
    assert terminal == issuance.terminal_archive(folder / 'state', operation)
    return dict(scope='DISPOSABLE_OFFLINE_TERMINAL_COPY_ONLY', role=role, terminal=terminal,
                profile_sha256=issuance.core.digest(profile), locator_sha256=config['profile_locator_sha256'])


def finalize_node(role, *, boot=False):
    sys.path.insert(0, '/opt/fc-source')
    from scripts import owner_week_issuance_sandbox as issuance
    from scripts import owner_week_issuance_images as images
    with patch.object(issuance, 'rebind_profile_after_copy', terminal_fixture_rebind):
        return images.finalize(role, boot=boot)


def test_plan(bindings, root, *, operation=None):
    sys.path.insert(0, '/operator-code' if Path('/operator-code').exists() else '/work/operator-code')
    import operator_admin_renewal as core
    from scripts import owner_week_issuance_runtime as runtime
    operation = operation or 'operator-admin-fixture-' + uuid.uuid4().hex[:24]
    remote = '/var/lib/fc-operator-admin/' + operation
    code = Path('/operator-code') if Path('/operator-code').exists() else Path('/work/operator-code')
    files = json.loads((root / 'source-audit.json').read_bytes())['source_files']
    predecessor = json.loads((root / 'offline-predecessor.json').read_bytes())['operation']
    value = dict(schema=1, purpose='OPERATOR_ADMIN_RENEWAL', scope='FRESH_TEST_ONLY', operation=operation,
        not_before=int(time.time()) - 1, expires=int(time.time()) + 899, predecessor=predecessor, before_crl=2,
        source_sha256=core.SOURCE, runtime_files=files, serializer_sha256=core.SERIALIZER,
        serializer=runtime.issuance.LAUNCHER, api_sha256=core.FIXTURE_API,
        wrapper_sha256=core.sha((code / 'operator_admin_renewal.py').read_bytes()),
        broker_sha256=core.sha((code / 'operator_admin_broker.py').read_bytes()),
        remote_wrapper=remote + '/operator_admin_renewal.py', remote_plan=remote + '/plan.json',
        controller_config=runtime.native.BASE + '/controller-fleet.json', controller_sha256=bindings['RU']['controller'],
        verification_runtime='/work/verification-runtime', verification_api='/work/verification-api.pyz', nodes={})
    for slot, role in (('RU', 'RU'), ('NL', 'NL1'), ('NL2', 'NL2')):
        value['nodes'][slot] = dict(runtime=runtime.native.RUNTIME,
            config=runtime.native.BASE + '/node-fleet.json' if slot == 'RU' else '/opt/fc-issuance/' + role + '/private/node.json',
            config_sha256=bindings[role]['config'], journal=remote + '/' + slot,
            python='/opt/apps/family_connect/friends-access/venv/bin/python',
            admin=dict(target='root@127.0.0.1', port={'RU': 23001, 'NL': 23002, 'NL2': 23003}[slot],
                identity='/work/admin/id_ed25519', known_hosts='/work/admin/known_hosts',
                known_hosts_sha256=core.sha((root / 'admin/known_hosts').read_bytes()),
                identity_public_sha256=core.sha((root / 'admin/id_ed25519.pub').read_bytes())))
    core.validate_layout(value)
    return value


def admin_preboot(tree, keys, role):
    from scripts import owner_week_issuance_images as images
    from scripts import owner_week_issuance_runtime as runtime
    from scripts import owner_week_issuance_sandbox as issuance
    sys.path.insert(0, '/operator-code')
    import operator_admin_renewal as core
    root = Path('/work')
    config = tree / ('opt/fc-issuance/' + role + '/private/node.json')
    bindings = {name: dict(config=core.sha(config.read_bytes()), controller='0' * 64) for name in issuance.ROLES}
    plan = test_plan(bindings, root)
    plan_hash = core.sha(core.canonical(plan))
    destination = tree / Path(plan['remote_plan']).parent.relative_to('/')
    destination.mkdir(parents=True, mode=0o700)
    issuance.write(destination / 'plan.json', plan)
    issuance.write(destination / 'operator_admin_renewal.py', Path('/operator-code/operator_admin_renewal.py').read_bytes())
    config_path = tree / 'etc/ssh/sshd_config.operator-preboot'
    issuance.write(config_path, 'Port 22\nListenAddress 127.0.0.1\nHostKey /opt/fc-test/host\nAuthorizedKeysFile /etc/fc-operator-admin.pub\nPermitRootLogin prohibit-password\nPasswordAuthentication no\nUsePAM no\nAllowUsers root\nAllowAgentForwarding no\nAllowTcpForwarding no\n')
    pins = root / 'admin/preboot-known-hosts'
    issuance.write(pins, '127.0.0.1 ' + ' '.join((keys / ('host-' + role + '.pub')).read_text().split()[:2]) + '\n')
    process = subprocess.Popen(['chroot', str(tree), '/usr/sbin/sshd', '-D', '-e', '-f', '/etc/ssh/sshd_config.operator-preboot'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    slot = 'NL' if role == 'NL1' else 'NL2'
    try:
        time.sleep(.2)
        command = ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-i', str(root / 'admin/id_ed25519'),
            '-oBatchMode=yes', '-oIdentitiesOnly=yes', '-oStrictHostKeyChecking=yes', '-oForwardAgent=no',
            '-oUserKnownHostsFile=' + str(pins), '-oConnectTimeout=10', 'root@127.0.0.1',
            plan['nodes'][slot]['python'], '-E', '-s', '-B', plan['remote_wrapper'], '--plan', plan['remote_plan'],
            '--plan-sha256', plan_hash, '--mode', 'node', '--slot', slot]
        receipts = {}
        for request in (core.snapshot_envelope(plan, slot), core.envelope(plan, slot, 'operator-state')):
            answer = images.checked(command, input=core.canonical(request))
            result = json.loads(answer.stdout)
            receipts[request['contract']] = core.sha(answer.stdout)
            if request['contract'] == 'CREDENTIAL_RENEWAL_RPC':
                core.verify_terminal(result, plan['predecessor'])
        assert not list(destination.rglob('*.intent.json'))
        return dict(scope='ACTUAL_ROOT_SSH_AND_WRAPPER_READ_ONLY_PREBOOT', receipts=receipts)
    finally:
        process.terminate()
        process.wait(timeout=5)
        shutil.rmtree(destination)


def preboot():
    sys.path.insert(0, '/source')
    from scripts import owner_week_issuance_images as images
    from scripts import owner_week_issuance_sandbox as issuance
    driver = load_driver('/operator-fixtures/owner_week_issuance_images_preboot.py')
    original_materials = issuance.materials
    original_keys = images.role_keys
    original_private = images.private_key_locations
    original_checked = images.checked
    admin = Path('/work/admin')
    admin.mkdir(mode=0o700)
    images.checked(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'isolated-admin-only', '-f', str(admin / 'id_ed25519')])
    def keys(tree, key_root, role, specs):
        original_keys(tree, key_root, role, specs)
        interpreter = tree / 'opt/apps/family_connect/friends-access/venv/bin/python'
        interpreter.parent.mkdir(parents=True, exist_ok=True)
        if not interpreter.exists():
            interpreter.symlink_to('/usr/bin/python3.14')
        issuance.write(interpreter.parents[1] / 'pyvenv.cfg',
            'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n', 0o644)
        site = interpreter.parents[1] / 'lib/python3.14/site-packages'
        site.mkdir(parents=True, exist_ok=True)
        issuance.write(site / 'fc-pinned.pth', images.runtime.native.PUBLIC + '/python\n' +
            images.runtime.native.PUBLIC + '/api.pyz\n/usr/lib/python3/dist-packages\n', 0o644)
        issuance.write(tree / 'etc/fc-operator-admin.pub', (admin / 'id_ed25519.pub').read_bytes())
        issuance.write(tree / 'opt/operator-admin-qualification.py', Path(__file__).read_bytes(), 0o644)
        for name in ('operator_admin_renewal.py', 'operator_admin_broker.py'):
            issuance.write(tree / 'opt' / name, (Path('/operator-code') / name).read_bytes(), 0o644)
        unit = '[Unit]\nAfter=local-fs.target\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/usr/bin/python3.14 -B /opt/operator-admin-qualification.py --guest-setup\nUMask=0077\n[Install]\nWantedBy=multi-user.target\n'
        issuance.write(tree / 'etc/systemd/system/fc-operator-admin-setup.service', unit, 0o644)
        (tree / 'etc/systemd/system/multi-user.target.wants/fc-operator-admin-setup.service').symlink_to('../fc-operator-admin-setup.service')
        pins = admin / 'known_hosts'
        port = {'RU': 23001, 'NL1': 23002, 'NL2': 23003}[role]
        with pins.open('a') as output:
            output.write('[127.0.0.1]:' + str(port) + ' ' + ' '.join((key_root / ('host-' + role + '.pub')).read_text().split()[:2]) + '\n')
        pins.chmod(0o600)

    def private_locations(tree):
        found = original_private(tree)
        extras = {path for path in found if '/state/archive/' in path}
        for path in extras:
            selected = Path(tree) / path
            role = next(role for role in ('NL1', 'NL2') if '/'+role+'/' in path)
            profile = json.loads((Path(tree) / 'opt/fc-issuance' / role / 'canonical/profile.json').read_bytes())
            content = selected.read_text()
            assert json.dumps(profile['private_key'])[1:-1] in content
        return found - extras
    def checked(argv, **kwargs):
        if '--finalize' in argv:
            argv = list(argv)
            argv[argv.index('/opt/fc-source/scripts/owner_week_issuance_images.py')] = '/opt/operator-admin-qualification.py'
            argv[argv.index('--finalize')] = '--finalize-node'
        try:
            return original_checked(argv, **kwargs)
        except subprocess.CalledProcessError as error:
            issuance.write('/work/preboot-command-failure.json', dict(code=error.returncode,
                stderr=error.stderr.decode(errors='replace')[-8192:], stdout=error.stdout.decode(errors='replace')[-8192:]))
            raise
    with patch.object(issuance, 'materials', lambda *args, **kwargs: bootstrap_materials(original_materials, *args, **kwargs)), \
         patch.object(issuance, 'stage_role', stage_terminal_role), patch.object(images, 'role_keys', keys), \
         patch.object(images, 'private_key_locations', private_locations), patch.object(images, 'checked', checked), \
         patch.object(images, 'receiver_preboot', admin_preboot), \
         patch.object(issuance, 'rebind_profile_after_copy', terminal_fixture_rebind):
        driver.inside()


def guest_setup():
    sys.path.insert(0, '/opt/fc-source')
    from scripts import owner_week_service_sandbox as sandbox
    from scripts import owner_week_issuance_images as images
    from scripts import owner_week_issuance_sandbox as issuance
    role = sandbox.guest_boundary()
    links = json.loads(sandbox.run(['ip', '-details', '-j', 'link', 'show']).stdout)
    admin_mac = '52:54:00:99:00:' + {'RU': '01', 'NL1': '02', 'NL2': '03'}[role]
    admin_links = [entry for entry in links if entry.get('address') == admin_mac]
    assert len(admin_links) == 1
    selected = [entry for entry in links if entry.get('address') != admin_mac]
    mapping = sandbox.network_interfaces(role, selected)
    sandbox.run(['ip', 'link', 'set', 'lo', 'up'])
    for _, mac, address, peer, _ in sandbox.LINKS[role]:
        interface = mapping[mac]
        sandbox.run(['ip', 'link', 'set', interface, 'up'])
        sandbox.run(['ip', 'addr', 'add', address + '/32', 'dev', interface])
        sandbox.run(['ip', 'route', 'add', peer + '/32', 'dev', interface, 'src', address])
    interface = admin_links[0]['ifname']
    sandbox.run(['ip', 'link', 'set', interface, 'up'])
    sandbox.run(['ip', 'addr', 'add', '10.77.0.15/24', 'dev', interface])
    sandbox.run(['groupadd', '-g', '982', 'fc-load'])
    sandbox.run(['usermod', '-p', '*', 'root'])
    Path('/run/sshd').mkdir(exist_ok=True)
    bindings = finalize_node(role, boot=True)
    ssh = 'Port 2222\nListenAddress 10.77.0.15\nHostKey /opt/fc-test/host\nAuthorizedKeysFile /etc/fc-operator-admin.pub\nPermitRootLogin prohibit-password\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nUsePAM no\nStrictModes yes\nAllowUsers root\nAllowAgentForwarding no\nAllowTcpForwarding no\n'
    issuance.write('/etc/ssh/sshd_config.operator-admin', ssh, 0o600)
    issuance.write('/run/systemd/system/fc-operator-admin-sshd.service', '[Service]\nExecStart=/usr/sbin/sshd -D -e -f /etc/ssh/sshd_config.operator-admin\nRestart=no\n', 0o644)
    sandbox.run(['systemctl', 'daemon-reload'])
    sandbox.run(['systemctl', 'start', 'fc-operator-admin-sshd.service'])
    issuance.write('/opt/fc-test/operator-admin-ready.json', dict(role=role, bindings=bindings,
        boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), pid1='systemd',
        default_routes=sandbox.run(['ip', 'route', 'show', 'default']).stdout.decode()))


def host_prepare(arguments):
    source = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(source))
    driver = load_driver(source / 'tests/fixtures/owner_week_issuance_images_preboot.py')
    driver.__file__ = __file__
    original = subprocess.run
    def run(argv, *args, **kwargs):
        if argv[:2] == ['docker', 'run'] and '/work/images-preboot.py' in argv:
            index = argv.index('--workdir')
            argv = argv[:index] + ['-v', str(source / 'tests/fixtures') + ':/operator-fixtures:ro',
                                   '-v', str(source / 'scripts') + ':/operator-code:ro'] + argv[index:]
        return original(argv, *args, **kwargs)
    with patch.object(subprocess, 'run', run):
        driver.host(arguments)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inside', action='store_true')
    parser.add_argument('--guest-setup', action='store_true')
    parser.add_argument('--finalize-node', choices=('RU', 'NL1', 'NL2'))
    for name in ('output', 'package', 'finite', 'dependencies', 'publisher', 'trust', 'tools', 'inventory'):
        parser.add_argument('--' + name)
    args = parser.parse_args()
    if args.finalize_node:
        print(json.dumps(finalize_node(args.finalize_node), sort_keys=True))
    elif args.inside:
        preboot()
    elif args.guest_setup:
        guest_setup()
    else:
        host_prepare(args)
