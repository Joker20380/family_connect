"""Finite independent-kernel RPC/fence test; no production authority or network access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parents[1]
FILES = ('control/mesh_host_rpc.py', 'scripts/mesh_host_rpc.py', 'control/capture_gate.py',
         'control/capture_receiver.py', 'tests/fixtures/mesh_host_rpc/host.py',
         'tests/fixtures/mesh_host_rpc/kernel_agent.py', 'scripts/mesh_rpc_outbound.py',
         'scripts/mesh_runtime_history.py', 'scripts/mesh_http_retirement.py', 'scripts/mesh_receiver_observation.py')


def command(arguments, timeout=60):
    result = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode:
        raise RuntimeError('KERNEL_FIXTURE_COMMAND:'+str(result.returncode)+':'+result.stderr.decode(errors='replace')[-4096:])
    return result.stdout


class Guest:
    def __init__(self, root, role, kernel, initrd, *, networks=None, memory_mib=512):
        assert type(memory_mib) is int and 0 < memory_mib <= 4096, 'INVALID_GUEST_MEMORY'
        self.memory_mib = memory_mib
        self.root, self.role = root, role
        self.channel = None
        self.stream = None
        self.socket = root/(role+'.serial.sock')
        self.qmp = root/(role+'.qmp.sock')
        self.log = (root/(role+'.boot.log')).open('wb')
        network = 'listen=:23456' if role == 'RU' else 'connect=127.0.0.1:23456'
        mac = '52:54:00:87:00:02' if role == 'RU' else '52:54:00:87:00:01'
        links = networks or [('link', network, mac)]
        network_arguments = [argument for name, connection, address in links for argument in
            ('-netdev', 'socket,id='+name+','+connection, '-device', 'virtio-net-pci,netdev='+name+',mac='+address)]
        captures = [] if networks is None else [argument for name, connection, address in links for argument in
            ('-object', 'filter-dump,id=capture-'+name+',netdev='+name+',file='+str(root/(role+'-'+name+'.pcap')))]
        self.process = subprocess.Popen(['qemu-system-x86_64', '-accel', 'kvm', '-cpu', 'host',
            '-m', str(memory_mib), '-smp', '1', '-display', 'none', '-serial', 'stdio', '-monitor', 'none',
            '-kernel', str(kernel), '-initrd', str(initrd), '-append',
            'root=/dev/vda rw console=ttyS0 net.ifnames=0 systemd.mask=systemd-resolved.service '
            'systemd.mask=serial-getty@ttyS0.service',
            '-object', 'iothread,id=disk-io,thread-pool-min=1,thread-pool-max=4',
            '-drive', 'file='+str(root/(role+'.img'))+',format=raw,if=none,id=root-disk,cache=none',
            '-device', 'virtio-blk-pci,drive=root-disk,iothread=disk-io',
            *network_arguments, *captures,
            '-device', 'virtio-serial', '-chardev', 'socket,id=admin,path='+str(self.socket)+',server=on,wait=off',
            '-device', 'virtserialport,chardev=admin,name=fc.fixture',
            '-qmp', 'unix:'+str(self.qmp)+',server=on,wait=off'], stdout=self.log, stderr=subprocess.STDOUT)

    def disconnect(self):
        if self.stream:
            self.stream.close()
            self.stream = None
        if self.channel:
            self.channel.close()
            self.channel = None

    def request(self, action, _timeout=45, **fields):
        print(json.dumps(dict(guest=self.role, action=action, event='request', at=time.time())), flush=True)
        if self.channel is None:
            self.channel = socket.socket(socket.AF_UNIX)
            self.channel.settimeout(_timeout)
            self.channel.connect(str(self.socket))
            self.stream = self.channel.makefile('rwb', buffering=0)
        self.channel.settimeout(_timeout)
        self.stream.write(json.dumps(dict(action=action, **fields)).encode()+b'\n')
        answer = json.loads(self.stream.readline(2*1024*1024))
        assert answer['ok'], answer
        result = answer['result']
        print(json.dumps(dict(guest=self.role, action=action, event='response', at=time.time())), flush=True)
        if 'code' in result:
            assert result['code'] == 0, result
            return json.loads(result['output'])
        return result

    def flush_confirmed(self):
        try:
            if self.process.poll() is not None:
                return dict(result='UNKNOWN', reason='QEMU_EXITED')
            response = self.request('flush', _timeout=3)
            if not isinstance(response, dict) or set(response) != {'flushed'} or response['flushed'] is not True:
                return dict(result='UNKNOWN', reason='FLUSH_ACK_MISMATCH')
            return dict(result='PASS', acknowledged=True)
        except (OSError, ValueError, AssertionError) as error:
            self.disconnect()
            return dict(result='UNKNOWN', error_type=type(error).__name__)

    def ready(self):
        deadline = time.monotonic()+120
        while time.monotonic() < deadline:
            assert self.process.poll() is None, self.role+' exited; inspect boot.log'
            try:
                return self.request('hello', _timeout=3)
            except (OSError, ValueError):
                self.disconnect()
                time.sleep(1)
        raise TimeoutError(self.role+' guest agent readiness')

    def monitor(self, operation, arguments=None):
        with socket.socket(socket.AF_UNIX) as channel:
            channel.settimeout(10)
            channel.connect(str(self.qmp))
            with channel.makefile('rwb', buffering=0) as stream:
                assert 'QMP' in json.loads(stream.readline())
                for request in [dict(execute='qmp_capabilities'),
                                dict(execute=operation, **({} if arguments is None else dict(arguments=arguments)))]:
                    stream.write(json.dumps(request).encode()+b'\n')
                    while True:
                        response = json.loads(stream.readline())
                        if 'event' in response:
                            continue
                        assert 'return' in response, response
                        break
                return response['return']

    def reset(self):
        self.disconnect()
        self.monitor('system_reset')
        return self.ready()

    def stop(self):
        self.disconnect()
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        self.log.close()


def prepare(root):
    tree = root/'rootfs'
    tree.mkdir()
    command(['tar', '-xf', str(root/'rootfs.tar'), '-C', str(tree)], timeout=120)
    (tree/'.dockerenv').unlink(missing_ok=True)
    (tree/'var/lib/dbus/machine-id').unlink(missing_ok=True)
    (tree/'etc/fstab').write_text('/dev/vda / ext4 defaults 0 1\n')
    for name in FILES:
        target = tree/'opt/fc-rpc-source'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE/name, target)
    unit = tree/'etc/systemd/system/fc-kernel-fixture.service'
    unit.write_text('[Unit]\nAfter=local-fs.target\n[Service]\nType=simple\n'
        'ExecStart=/usr/bin/python3 -I -B /opt/fc-rpc-source/tests/fixtures/mesh_host_rpc/kernel_agent.py\n'
        'Restart=on-failure\nRestartSec=1\nUMask=0077\nStandardOutput=journal+console\n'
        'StandardError=journal+console\n[Install]\nWantedBy=multi-user.target\n')
    wants = tree/'etc/systemd/system/multi-user.target.wants'
    wants.mkdir(exist_ok=True)
    (wants/unit.name).symlink_to('../'+unit.name)
    for role in ('RU', 'NL1'):
        (tree/'etc/fc-fixture-role').write_text(role+'\n')
        (tree/'etc/hostname').write_text('fc-rpc-'+role.lower()+'\n')
        with (root/(role+'.img')).open('wb') as output:
            output.truncate(2*1024**3)
        command(['mkfs.ext4', '-q', '-F', '-d', str(tree), str(root/(role+'.img'))], timeout=120)
    kernel = next((tree/'boot').glob('vmlinuz-*'))
    initrd = next((tree/'boot').glob('initrd.img-*'))
    return kernel, initrd


def inside(root):
    guests = []
    result = dict(result='FAIL', production_writes=0, shared_kernel=False, shared_filesystem=False,
                  legacy_writer_retirement='NOT_ATTESTED', authority_transfer_permitted=False)
    started = time.monotonic()
    result['sources'] = {name: hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in FILES}
    try:
        kernel, initrd = prepare(root)
        result['kernel_sha256'] = hashlib.sha256(kernel.read_bytes()).hexdigest()
        result['initrd_sha256'] = hashlib.sha256(initrd.read_bytes()).hexdigest()
        receiver = Guest(root, 'RU', kernel, initrd)
        guests.append(receiver)
        controller = Guest(root, 'NL1', kernel, initrd)
        guests.append(controller)
        old_receiver, old_controller = receiver.ready(), controller.ready()
        assert old_receiver['pid1'] == old_controller['pid1'] == 'systemd'
        assert old_receiver['boot_id'] != old_controller['boot_id']
        assert old_receiver['identity']['machine_id'] != old_controller['identity']['machine_id']
        result['initial_hosts'] = {guest.role: dict(machine_id=observed['identity']['machine_id'],
            boot_id=observed['boot_id'], kernel=observed['kernel'], pid1=observed['pid1'])
            for guest, observed in ((receiver, old_receiver), (controller, old_controller))}
        config = receiver.request('receiver', payload=old_controller['identity'])
        receiver.request('sshd')
        controller.request('peer', payload=config)
        controller.request('peer-ready')
        controller.request('wrong-host-key')
        controller.request('forbidden-command')
        controller.request('qualify-peer')
        grant = config['grant']
        controller.request('begin-close', payload=dict(operation=grant['operation'], manifest_sha256=grant['manifest_sha256']))
        deadline = time.monotonic()+15
        while time.monotonic() < deadline:
            fence = receiver.request('fence')['sha256']
            if fence:
                break
            time.sleep(.05)
        else:
            raise TimeoutError('KERNEL_NATIVE_FENCE')
        controller.request('interrupt-client')
        time.sleep(3.2)
        controller.request('readback-peer')
        controller.request('observe-peer')
        controller.request('duplicate-peer')
        receiver.request('late-native')
        result['native_closure_response_loss'] = 'PASS'
        receiver.monitor('set_link', dict(name='link', up=False))
        try:
            controller.request('readback-peer')
        except AssertionError as error:
            assert '255' in str(error), error
        else:
            raise AssertionError('KERNEL_PARTITION_NOT_EXERCISED')
        receiver.monitor('set_link', dict(name='link', up=True))
        controller.request('readback-peer')
        result['partition_readback'] = 'PASS'
        new_receiver = receiver.reset()
        assert new_receiver['boot_id'] != old_receiver['boot_id']
        assert new_receiver['identity'] == old_receiver['identity']
        refusal = controller.request('boot-refusal', boot=old_receiver['boot_id'])
        receiver.request('verify-boot-refusal', envelope=refusal['envelope'], expected='HOST_RPC_STALE_BOOT')
        refusal = controller.request('boot-refusal')
        receiver.request('verify-boot-refusal', envelope=refusal['envelope'], expected='HOST_RPC_REQUALIFICATION_REQUIRED')
        controller.request('readback-peer')
        controller.request('observe-peer')
        result['native_read_only_boot_observation'] = 'PASS'
        controller.request('qualify-peer')
        receiver.request('late-native')
        assert receiver.request('fence')['sha256'] == fence
        result['receiver_kernel_reboot_local_requalification'] = 'PASS'
        new_controller = controller.reset()
        assert new_controller['boot_id'] != old_controller['boot_id']
        assert new_controller['identity'] == old_controller['identity']
        result['rebooted_hosts'] = {guest.role: dict(machine_id=observed['identity']['machine_id'],
            boot_id=observed['boot_id'], kernel=observed['kernel'], pid1=observed['pid1'])
            for guest, observed in ((receiver, new_receiver), (controller, new_controller))}
        controller.request('readback-peer')
        assert receiver.request('fence')['sha256'] == fence
        controller.request('observe-peer')
        result['controller_kernel_reboot_readback'] = 'PASS'
        result.update(result='KERNEL_RPC_FENCE_PASS', elapsed_seconds=round(time.monotonic()-started, 3),
                      real_restricted_ssh=True, physical_authority_reboot=False,
                      native_effect='capture_receiver.close_admission')
    finally:
        for guest in reversed(guests):
            try:
                guest.request('flush', _timeout=3)
            except (OSError, ValueError, AssertionError):
                guest.disconnect()
            guest.stop()
        result['guests_stopped'] = True
        report = root/'result.json'
        report.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')
        os.chown(report, root.stat().st_uid, root.stat().st_gid)
        print(json.dumps(result, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--guest-image', default='fc-host-rpc-kernel-base:20261210')
    parser.add_argument('--runner-image', default='family-connect-qemu-check:local')
    parser.add_argument('--inside', action='store_true')
    arguments = parser.parse_args()
    os.umask(0o077)
    root = arguments.evidence.resolve()
    if arguments.inside:
        inside(root)
        return
    assert Path('/dev/kvm').exists(), 'KVM_REQUIRED_NO_SOFTWARE_FALLBACK'
    assert os.path.ismount('/mnt/data'), 'LINUXDATA_MUST_BE_MOUNTED'
    assert root.is_relative_to(Path('/mnt/data/family-connect-work'))
    assert shutil.disk_usage(root.parent).free > 10*1024**3, 'KERNEL_FIXTURE_SPACE'
    root.mkdir(mode=0o700, exist_ok=False)
    name = 'fc-host-rpc-kernel-'+os.urandom(5).hex()
    export = name+'-export'
    created = False
    try:
        images = {name: json.loads(command(['docker', 'image', 'inspect', image]))[0]['Id']
                  for name, image in (('guest', arguments.guest_image), ('runner', arguments.runner_image))}
        (root/'images.json').write_text(json.dumps(images, sort_keys=True)+'\n')
        command(['docker', 'create', '--name', export, arguments.guest_image])
        created = True
        command(['docker', 'export', '-o', str(root/'rootfs.tar'), export], timeout=120)
        command(['docker', 'rm', export])
        created = False
        with (root/'run.log').open('wb') as output:
            process = subprocess.run(['docker', 'run', '--name', name, '--rm', '--network', 'none',
                '--device', '/dev/kvm', '--cpus=1.5', '--memory=1800m', '--pids-limit=128',
                '--user', '0:0', '--entrypoint', 'python3', '-e', 'PYTHONDONTWRITEBYTECODE=1',
                '-v', str(SOURCE)+':/src:ro', '-v', str(root)+':/work', arguments.runner_image,
                '/src/scripts/test_mesh_host_rpc_kernel.py', '--inside', '--evidence', '/work'],
                stdout=output, stderr=subprocess.STDOUT, timeout=600)
        assert process.returncode == 0, 'KERNEL_FIXTURE_FAILED:inspect private run.log'
        result = json.loads((root/'result.json').read_text())
        assert result['result'] == 'KERNEL_RPC_FENCE_PASS', result
        print(json.dumps(result, sort_keys=True))
    finally:
        if created:
            command(['docker', 'rm', '-f', export])
        subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)


if __name__ == '__main__':
    main()
