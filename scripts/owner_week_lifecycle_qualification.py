"""One disposable NIC-free KVM guest; never an issuance or production launcher."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time


BASE = 'sha256:7110fc4a8e406dc110113d8e51d3934a41908a8a51eade613ac778ad5305179b'
RUNNER = 'sha256:eedc17796547a7d07f011d55d05d78d9dcae41bafaae0aae758734053437717d'
BOOT = Path('/mnt/data/family-connect-work/week-successor-2b1-actual-issuance-r2-20261213/boot')
SOURCE = Path(__file__).resolve().parents[1]
KERNEL = '6.1.0-53-amd64'


def command(arguments, **kwargs):
    return subprocess.run(arguments, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=180, **kwargs).stdout


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())


def storage():
    result = {}
    for name in ('/', '/mnt/data'):
        value = os.statvfs(name)
        result[name] = dict(free=value.f_bavail * value.f_frsize, inodes=value.f_favail)
    return result


def prepare(root):
    assert root.parent == Path('/mnt/data/family-connect-work') and root.name.startswith('process-lifecycle-')
    assert os.path.ismount('/mnt/data') and root.stat().st_dev == Path('/mnt/data').stat().st_dev
    assert shutil.disk_usage(root).free > 15 * 1024**3
    assert len(os.sched_getaffinity(0)) >= 2 and os.getloadavg()[0] < len(os.sched_getaffinity(0)) / 2
    assets = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in BOOT.iterdir()}
    assert assets['vmlinuz-' + KERNEL] == 'd66b8bc4b8330f4e98257602449feeeed696b860bf147a40477e7f4cfc48e704'
    assert assets['initrd.img-' + KERNEL] == '7e76d3263fa0a91ca8c7acf42deee9dcfb12587b755a3cb18034b457b4cbcbe6'
    name = 'fc-lifecycle-' + str(os.getpid())
    if (root / 'technical-intent.json').exists():
        prior = json.loads((root / 'technical-intent.json').read_text())
        assert prior['base'] == BASE and prior['runner'] == RUNNER and prior['assets'] == assets
        assert not (root / 'technical.img').exists() and not (root / 'technical-boot-intent.json').exists()
    else:
        save(root / 'technical-intent.json', dict(scope='TECHNICAL_ONLY', name=name, base=BASE, runner=RUNNER,
             assets=assets, storage=storage(), memory_mib=512, cpus=1, network='none', peak_budget_bytes=3 * 1024**3))
    tree = root / 'tree'
    tree.mkdir(mode=0o700, exist_ok=True)
    assert not any(tree.iterdir())
    container = command(['docker', 'create', '--network', 'none', BASE, '/bin/true']).decode().strip()
    try:
        exporter = subprocess.Popen(['docker', 'export', container], stdout=subprocess.PIPE)
        try:
            command(['docker', 'run', '-i', '--rm', '--network', 'none', '-v', str(tree) + ':/tree', RUNNER,
                     'tar', '-xf', '-', '-C', '/tree'], stdin=exporter.stdout)
        finally:
            exporter.stdout.close()
        assert exporter.wait(timeout=10) == 0
    finally:
        command(['docker', 'rm', container])
    agent = SOURCE / 'tests/fixtures/owner_week_lifecycle_guest.py'
    setup = (
        'set -eu; rm -f /tree/.dockerenv /tree/var/lib/dbus/machine-id; '
        'mkdir -p /tree/opt/lifecycle-qualification /tree/etc/systemd/system/multi-user.target.wants; '
        'printf TECHNICAL_ONLY_NO_AUTHORITY > /tree/opt/lifecycle-qualification/scope; '
        'cp /agent.py /tree/opt/lifecycle-qualification/agent.py; '
        'printf "/dev/vda / ext4 defaults 0 1\\n" > /tree/etc/fstab; '
        'printf "[Unit]\\nAfter=local-fs.target\\n[Service]\\nExecStart=/usr/bin/python3.14 -B '
        '/opt/lifecycle-qualification/agent.py\\nUMask=0077\\n[Install]\\nWantedBy=multi-user.target\\n" '
        '> /tree/etc/systemd/system/fc-lifecycle.service; '
        'ln -s ../fc-lifecycle.service /tree/etc/systemd/system/multi-user.target.wants/fc-lifecycle.service; '
        'truncate -s 2G /work/technical.img; mkfs.ext4 -q -F -d /tree /work/technical.img; '
        'chmod 600 /work/technical.img; chown ' + str(os.getuid()) + ':' + str(os.getgid()) + ' /work/technical.img')
    command(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
             '-v', str(tree) + ':/tree', '-v', str(agent) + ':/agent.py:ro', RUNNER, 'sh', '-ec', setup])
    command(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work', RUNNER,
             'rm', '-rf', '/work/tree'])
    assert not tree.exists()
    save(root / 'technical-image.json', dict(agent_sha256=hashlib.sha256(agent.read_bytes()).hexdigest(),
         allocated=(root / 'technical.img').stat().st_blocks * 512, storage=storage()))


def start(root):
    intent = json.loads((root / 'technical-intent.json').read_text())
    save(root / 'technical-boot-intent.json', dict(at=time.time(), replay='FORBIDDEN'))
    arguments = ['docker', 'run', '-d', '--name', intent['name'], '--network', 'none', '--read-only',
        '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--device', '/dev/kvm',
        '--user', str(os.getuid()) + ':' + str(os.getgid()), '--group-add', str(os.stat('/dev/kvm').st_gid),
        '--memory', '1g', '--cpus', '1', '--pids-limit', '64',
        '-v', str(root) + ':/work', '-v', str(BOOT) + ':/boot-assets:ro', RUNNER,
        'qemu-system-x86_64', '-accel', 'kvm', '-cpu', 'host', '-m', '512', '-smp', '1',
        '-display', 'none', '-serial', 'file:/work/technical.boot.log', '-monitor', 'none', '-nic', 'none',
        '-kernel', '/boot-assets/vmlinuz-' + KERNEL, '-initrd', '/boot-assets/initrd.img-' + KERNEL,
        '-append', 'root=/dev/vda rw console=ttyS0 systemd.mask=serial-getty@ttyS0.service',
        '-drive', 'file=/work/technical.img,format=raw,if=virtio,cache=none', '-device', 'virtio-serial',
        '-chardev', 'socket,id=admin,path=/work/technical.sock,server=on,wait=off',
        '-device', 'virtserialport,chardev=admin,name=fc.lifecycle']
    identifier = command(arguments).decode().strip()
    save(root / 'technical-container.json', dict(id=identifier, name=intent['name'], arguments=arguments))


def request(root, payload, timeout=190):
    with socket.socket(socket.AF_UNIX) as channel:
        channel.settimeout(timeout)
        channel.connect(str(root / 'technical.sock'))
        with channel.makefile('rwb', buffering=0) as stream:
            encoded = json.dumps(payload).encode() + b'\n'
            offset = 0
            while offset < len(encoded):
                written = stream.write(encoded[offset:])
                if written is None or written <= 0:
                    raise OSError('QUALIFICATION_SERIAL_WRITE_INCOMPLETE')
                offset += written
            answer = stream.readline(1048576)
    return json.loads(answer)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'start', 'hello', 'probe', 'qualify', 'shutdown'])
    parser.add_argument('root', type=Path)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--receipt')
    arguments = parser.parse_args()
    if arguments.action == 'prepare':
        prepare(arguments.root)
    elif arguments.action == 'start':
        start(arguments.root)
    else:
        payload = dict(action=arguments.action)
        if arguments.source:
            raw = arguments.source.read_bytes()
            payload.update(source=raw.decode(), sha256=hashlib.sha256(raw).hexdigest())
        result = request(arguments.root, payload)
        if arguments.receipt:
            save(arguments.root / arguments.receipt, result)
        print(json.dumps(result))


if __name__ == '__main__':
    main()
