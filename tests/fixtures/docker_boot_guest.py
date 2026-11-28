"""Disposable cold VM: fresh runtime on each boot, supported enrollment and persistent PG."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from control.docker_boot import prepare
from docker_cold_guest import API, DOCKER_SHA, ENGINE, PARENT, ROOT, SOURCE, Transition
from docker_cold_guest import boot, command, digest, publish, require, safe, unit, wait, write


HOME = Path('/var/lib/fc-boot-vm')
SOCKET = '/run/fc-boot.sock'
PREFIX = 'fc-boot'
ARCHIVE_SHA = '80d175a2713f4e2b6c2f287a5368be1a249fe57a3041150358b0fa2ae37f10d3'


def arm():
    require(not HOME.exists(), 'LAB_BOOT_ALREADY_ARMED')
    require(not Path('/run/fc-new.sock').exists() and not Path('/run/fc-old.sock').exists(), 'LAB_RUNTIME_STILL_OPEN')
    HOME.mkdir(mode=0o700)
    (HOME / 'business').mkdir(mode=0o700)
    previous = Path(json.loads((ROOT / 'current.json').read_bytes())['root'])
    require(json.loads((previous / 'failed.json').read_bytes())['reason'] == 'COLD_NEW_OPERATION_REQUIRED',
            'LAB_EXPECTED_PREDECESSOR_REFUSAL')
    retained = {str(path): digest(path) for path in previous.glob('*.json')}
    interlocks = []
    for name in ('docker.service', 'docker.socket', 'containerd.service', 'fc-cold-old.service',
                 'fc-cold-runtime.service', 'fc-cold-policy.service', 'fc-boot-runtime.service', 'fc-boot-policy.service'):
        if name.startswith(PREFIX + '-'):
            continue
        path = Path('/etc/systemd/system') / (name + '.d') / '10-fc-boot-interlock.conf'
        write(path, '[Unit]\nConditionPathExists=/run/fc-never-legacy-authorized\n')
        interlocks.append(path)
    command('systemctl', 'disable', 'fc-cold-runtime.service')
    base = '[Service]\nWorkingDirectory=' + str(SOURCE) + '\nEnvironment=PYTHONDONTWRITEBYTECODE=1\n'
    entry = f'/usr/bin/python3 -m control.docker_boot --root {HOME} --mode '
    unit(PREFIX + '-prepare.service', '[Unit]\nBefore=' + PREFIX + '-policy.service ' + PREFIX + '-runtime.service\n' + base +
         'Type=oneshot\nRemainAfterExit=yes\nExecStart=' + entry + 'prepare\nTimeoutStartSec=15\n')
    unit(PREFIX + '-policy.service', '[Unit]\nRequires=' + PREFIX + '-prepare.service\nAfter=' + PREFIX + '-prepare.service\n'
         'Before=' + PREFIX + '-runtime.service\n' + base + 'Type=simple\nExecStartPre=/usr/bin/mkdir -p /run/docker/plugins\n'
         'ExecStart=' + entry + 'policy\nRestart=no\nTimeoutStopSec=10\n')
    unit(PREFIX + '-runtime.service', '[Unit]\nRequires=' + PREFIX + '-policy.service\nAfter=' + PREFIX + '-policy.service\n' + base +
         'Type=simple\nExecStartPre=/usr/bin/mkdir -p /sys/fs/cgroup/' + PARENT + '\nExecStart=' + entry +
         'runtime\nDelegate=yes\nKillMode=control-group\nTimeoutStopSec=15\nRestart=no\n[Install]\nWantedBy=multi-user.target\n')
    paths = interlocks + [Path('/etc/systemd/system') / name for name in (
        PREFIX + '-prepare.service', PREFIX + '-policy.service', PREFIX + '-runtime.service', PARENT)]
    paths += [SOURCE / name for name in ('control/docker_boot.py', 'control/docker_cold.py',
        'control/docker_cold_plugin.py', 'control/capture_docker.py', 'control/capture_docker_domain.py',
        'control/capture_domain.py', 'control/capture_native.py', 'tests/fixtures/docker_boot_guest.py')]
    publish(HOME / 'blueprint.json', dict(schema=1, mode='fresh-root-every-boot', armed_boot=boot(),
        legacy_root=str(ROOT / 'old-data'), engine=ENGINE, engine_sha256=DOCKER_SHA,
        parent=PARENT, socket=SOCKET, pidfile='/run/' + PREFIX + '.pid',
        protected=[str(ROOT / 'protected'), str(HOME / 'business')],
        forbidden_runtime_sockets=['/run/docker.sock', '/run/fc-old.sock', '/run/fc-new.sock'],
        sources={str(path): digest(path) for path in paths},
        configuration={'hosts': ['unix://' + SOCKET], 'exec-root': '/run/' + PREFIX, 'pidfile': '/run/' + PREFIX + '.pid',
            'bridge': 'none', 'iptables': False, 'ip6tables': False, 'userland-proxy': False,
            'storage-driver': 'overlayfs', 'features': {'containerd-snapshotter': True},
            'live-restore': False, 'exec-opts': ['native.cgroupdriver=systemd']}))
    publish(HOME / 'predecessor.json', dict(root=str(previous), retained=retained, capture_lease=None))
    command('systemctl', 'enable', PREFIX + '-runtime.service')
    os.sync()
    print('LAB_BOOT_ARMED_NO_RUNTIME_OPENED')


def recover():
    started = time.monotonic()
    selected = prepare(HOME)
    api = API(SOCKET)
    wait(lambda: api.json('GET', '/version')['Version'] == '29.1.3', 30)
    require(digest('/opt/fc-images.tar') == ARCHIVE_SHA, 'LAB_IMAGE_ARCHIVE_PIN')
    command('docker', '--host=unix://' + SOCKET, 'load', '-i', '/opt/fc-images.tar', seconds=120)
    image = api.json('GET', '/images/postgres:17-alpine/json')['Id']
    spec = dict(Image=image, Env=['POSTGRES_HOST_AUTH_METHOD=trust'],
        Cmd=['postgres', '-c', 'listen_addresses=127.0.0.1', '-p', '15433'],
        HostConfig=dict(NetworkMode='host', Binds=[str(HOME / 'business/pg') + ':/var/lib/postgresql/data'],
                        CgroupParent=PARENT, RestartPolicy=dict(Name='no')))
    def observe():
        status, raw = api.call('GET', '/containers/boot-postgres/json')
        if status == 404:
            return None
        require(status == 200, 'LAB_PG_READBACK')
        value = json.loads(raw)
        require(value['Image'] == image and value['HostConfig']['Binds'] == spec['HostConfig']['Binds']
                and value['HostConfig']['CgroupParent'] == PARENT
                and value['HostConfig']['RestartPolicy']['Name'] == 'no', 'LAB_PG_BINDINGS')
        return dict(id=value['Id'], image=image, parent=PARENT)
    with Transition(selected) as transition:
        created = transition.step('postgres-create', observe,
            lambda: api.json('POST', '/containers/create?name=boot-postgres', spec, 201))
        identifier = created['observed']['id']
        def running():
            state = api.json('GET', '/containers/' + identifier + '/json')['State']
            if not state['Running']:
                return None
            require(Path('/proc/' + str(state['Pid']) + '/cgroup').read_text().strip().startswith(
                '0::/' + PARENT + '/docker-' + identifier + '.scope'), 'LAB_PG_PHYSICAL_PARENT')
            return dict(id=identifier, boot=boot(), parent=PARENT)
        transition.step('postgres-start', running,
            lambda: api.json('POST', '/containers/' + identifier + '/start', expected=204))
    def sql(statement):
        return command('docker', '--host=unix://' + SOCKET, 'exec', identifier, 'psql', '-p', '15433',
                       '-U', 'postgres', '-At', '-v', 'ON_ERROR_STOP=1', '-c', statement, seconds=10).strip()
    def ready():
        result = subprocess.run(['docker', '--host=unix://' + SOCKET, 'exec', identifier,
            'pg_isready', '-q', '-p', '15433', '-U', 'postgres'], capture_output=True, timeout=10)
        require(result.returncode in (0, 1, 2), 'LAB_PG_READINESS_COMMAND')
        return result.returncode == 0
    wait(ready, 30)
    require(sql('SELECT 1') == '1', 'LAB_PG_SQL_READBACK')
    seed = HOME / 'seed-intent.json'
    if not seed.exists():
        token = secrets.token_hex(32)
        publish(seed, dict(token=token, boot=boot()))
        sql("CREATE TABLE cold_preservation (id integer PRIMARY KEY CHECK(id=1), value text NOT NULL); "
            "INSERT INTO cold_preservation VALUES (1, '" + token + "')")
    token = json.loads(seed.read_bytes())['token']
    require(sql('SELECT value FROM cold_preservation WHERE id=1') == token, 'LAB_PG_PRESERVATION')
    publish(HOME / 'seed-complete.json', dict(token=token, capture_lease=None))
    retained = json.loads((HOME / 'predecessor.json').read_bytes())['retained']
    require(all(digest(path) == expected for path, expected in retained.items()), 'LAB_HISTORY_CHANGED')
    info = api.json('GET', '/info')
    require(info['DockerRootDir'] == str(selected / 'data') and info['CgroupDriver'] == 'systemd', 'LAB_BOOT_RUNTIME')
    require(api.call('POST', '/containers/create?name=legacy-outside', {**spec, 'HostConfig': {
        **spec['HostConfig'], 'CgroupParent': '', 'RestartPolicy': dict(Name='unless-stopped')}})[0] == 403,
        'LAB_BOOT_BYPASS')
    output = dict(boot=boot(), operation=Transition(selected).plan['operation'], root=info['DockerRootDir'],
        pg_image=image, preserved=True, enrolled=True, old_runtime_opened=False,
        reader_sha256=digest(__file__), blueprint_sha256=digest(HOME / 'blueprint.json'),
        recovery_seconds=time.monotonic() - started, application_recovery=False, capture_lease=None)
    receipts = selected / 'readbacks'
    receipts.mkdir(mode=0o700, exist_ok=True)
    publish(receipts / (secrets.token_hex(16) + '.json'), output)
    print(json.dumps(output))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['arm', 'recover'])
    parser.add_argument('--instance', choices=['fc-boot', 'fc-boot2'], default='fc-boot')
    arguments = parser.parse_args()
    PREFIX = arguments.instance
    HOME = Path('/var/lib/' + PREFIX + '-vm')
    SOCKET = '/run/' + PREFIX + '.sock'
    safe()
    (arm if arguments.action == 'arm' else recover)()
