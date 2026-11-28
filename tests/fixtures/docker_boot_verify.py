"""Independent read-only inspection of the disposable boot dispatcher and PG data."""
import hashlib
import json
from pathlib import Path
import subprocess


def run(*arguments):
    return subprocess.run(arguments, check=True, capture_output=True, text=True, timeout=15).stdout.strip()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    assert Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    assert run('systemd-detect-virt') in ('kvm', 'qemu')
    current = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    home = Path('/var/lib/fc-boot2-vm')
    selected = home / 'boots' / current
    blueprint = json.loads((home / 'blueprint.json').read_bytes())
    plan = json.loads((selected / 'plan.json').read_bytes())
    kernel = json.loads((selected / 'kernel.json').read_bytes())
    prepared = json.loads((selected / 'prepared.json').read_bytes())
    assert kernel['boot'] == current and kernel['capture_lease'] is None
    assert prepared['plan_sha256'] == digest(selected / 'plan.json')
    assert prepared['blueprint_sha256'] == digest(home / 'blueprint.json')
    assert prepared['operation'] == plan['operation'] == kernel['operation']
    assert not (selected / 'failed.json').exists()
    for name, expected in plan['sources'].items():
        assert digest(name) == expected
    assert digest(plan['engine']) == plan['engine_sha256']
    assert digest(plan['configuration']) == plan['configuration_sha256']
    docker = ['docker', '--host=unix://' + plan['socket']]
    info = json.loads(run(*docker, 'info', '--format', '{{json .}}'))
    assert info['ServerVersion'] == '29.1.3' and info['CgroupDriver'] == 'systemd'
    assert info['DockerRootDir'] == str(selected / 'data')
    assert info['Plugins']['Authorization'] == [plan['plugin']]
    identifiers = run(*docker, 'ps', '-aq', '--no-trunc').splitlines()
    assert len(identifiers) == 1
    container = json.loads(run(*docker, 'inspect', identifiers[0]))[0]
    assert container['Name'] == '/boot-postgres' and container['State']['Running']
    assert container['HostConfig']['CgroupParent'] == 'fccold.slice'
    assert container['HostConfig']['RestartPolicy']['Name'] == 'no'
    assert container['HostConfig']['Binds'] == [str(home / 'business/pg') + ':/var/lib/postgresql/data']
    process = Path('/proc') / str(container['State']['Pid'])
    assert (process / 'cgroup').read_text().strip() == '0::/fccold.slice/docker-' + identifiers[0] + '.scope'
    assert (process / 'comm').read_text().strip() == 'postgres'
    value = run(*docker, 'exec', identifiers[0], 'psql', '-p', '15433', '-U', 'postgres', '-At',
                '-v', 'ON_ERROR_STOP=1', '-c', 'SELECT value FROM cold_preservation ORDER BY id')
    assert value == json.loads((home / 'seed-complete.json').read_bytes())['token']
    predecessor = json.loads((home / 'predecessor.json').read_bytes())
    assert all(digest(name) == expected for name, expected in predecessor['retained'].items())
    assert all(not Path(name).exists() for name in blueprint['forbidden_runtime_sockets'])
    for unit in ('docker', 'docker.socket', 'containerd', 'fc-cold-old', 'fc-cold-runtime', 'fc-boot-runtime'):
        state = run('systemctl', 'show', unit, '-p', 'ActiveState', '--value')
        assert state in ('inactive', 'failed'), (unit, state)
    roots = [json.loads(path.read_bytes())['new_root'] for path in (home / 'boots').glob('*/plan.json')]
    assert len(roots) == len(set(roots)) >= 2 and all(Path(name).exists() for name in roots)
    print(json.dumps(dict(operation=plan['operation'], boot=current, runtime_root=info['DockerRootDir'],
        distinct_runtime_roots=len(roots), postgres_image=container['Image'],
        physical_parent=container['HostConfig']['CgroupParent'], legacy_open=False,
        business_preserved=True, prior_operation_unchanged=True, capture_lease=None,
        application_recovery=False, independent_runtime_readback=True,
        runtime_active_microseconds=run('systemctl', 'show', 'fc-boot2-runtime.service', '-p',
                                       'ActiveEnterTimestampMonotonic', '--value'),
        reader_sha256=digest(__file__))))


if __name__ == '__main__':
    main()
