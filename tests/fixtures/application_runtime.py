"""Concrete pinned-image application adapter, restricted to the marked disposable VM."""
import argparse
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docker_authz_checks import API

SOCKET = '/run/fc-boot2.sock'
HOME = Path(__file__).resolve().parent
HOST = ['docker', '--host=unix://' + SOCKET]


def command(*arguments, data=None, seconds=60):
    result = subprocess.run(arguments, input=data, capture_output=True, timeout=seconds)
    if result.returncode:
        raise ValueError('LAB_APPLICATION_COMMAND_' + str(result.returncode))
    return result.stdout


def until(function, seconds=45):
    deadline = time.monotonic() + seconds
    while not function():
        if time.monotonic() >= deadline:
            raise TimeoutError('LAB_APPLICATION_READINESS')
        time.sleep(.2)


def completed_cycle(current, previous):
    return (current['ExecMainStartTimestampMonotonic'] != previous and
            current['ActiveState'] == 'inactive' and current['Result'] == 'success' and
            current['ExecMainStatus'] == '0')


def inspect(api, name, spec, networks=None):
    status, raw = api.call('GET', '/containers/' + name + '/json')
    if status == 404:
        return None
    assert status == 200, 'LAB_INSPECT_STATUS'
    row = json.loads(raw)
    assert row['Image'] == spec['Image'], 'LAB_APPLICATION_IMAGE'
    for field in ('Binds', 'CgroupParent', 'RestartPolicy', 'NetworkMode', 'ReadonlyRootfs', 'CapDrop', 'SecurityOpt'):
        expected = spec['HostConfig'].get(field, {
            'ReadonlyRootfs': False, 'CapDrop': None, 'SecurityOpt': None}.get(field))
        if field == 'RestartPolicy':
            expected = dict(MaximumRetryCount=0, **expected)
        assert row['HostConfig'][field] == expected, 'LAB_APPLICATION_RESTRICTIONS'
    assert row['Config']['Cmd'] == spec['Cmd'], 'LAB_APPLICATION_COMMAND'
    assert set(spec.get('Env', [])) <= set(row['Config']['Env']), 'LAB_APPLICATION_ENVIRONMENT'
    if networks is not None:
        assert set(row['NetworkSettings']['Networks']) == set(networks), 'LAB_APPLICATION_NETWORK_SET'
        assert row['HostConfig']['PortBindings'] == spec['HostConfig'].get('PortBindings', {}), 'LAB_PORT_BINDING'
    if not row['State']['Running']:
        return None
    assert Path('/proc/' + str(row['State']['Pid']) + '/cgroup').read_text().strip() == (
        '0::/fccold.slice/docker-' + row['Id'] + '.scope'), 'LAB_APPLICATION_PHYSICAL_PARENT'
    return dict(id=row['Id'], image=row['Image'], specification=hashlib.sha256(
        json.dumps(spec, sort_keys=True).encode()).hexdigest())


def ensure(api, name, spec, networks=None):
    status, raw = api.call('GET', '/containers/' + name + '/json')
    if status == 404:
        api.json('POST', '/containers/create?name=' + name, spec, 201)
    else:
        assert status == 200, 'LAB_APPLICATION_CREATE_STATUS'
    status, raw = api.call('POST', '/containers/' + name + '/start')
    assert status in (204, 304), 'LAB_APPLICATION_START_STATUS'
    if networks is not None:
        current = api.json('GET', '/containers/' + name + '/json')['NetworkSettings']['Networks']
        for network in networks:
            if network not in current:
                api.json('POST', '/networks/' + network + '/connect',
                         dict(Container=name, EndpointConfig=dict(Aliases=[name])), 200)
    assert inspect(api, name, spec, networks), 'LAB_APPLICATION_START_READBACK'


def sql(statement):
    port = str(json.loads((HOME / 'deployment.json').read_bytes()).get('postgres_port', 15433))
    return command(*HOST, 'exec', '-i', 'boot-postgres', 'psql', '-p', port, '-U', 'postgres',
                   '-At', '-v', 'ON_ERROR_STOP=1', data=statement.encode()).decode().strip()


def health():
    try:
        with urllib.request.urlopen('http://127.0.0.1:8765/health/', timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


def login(secret):
    jar = http.cookiejar.CookieJar()
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar))
    origin = 'http://127.0.0.1:8765'
    with client.open(origin + '/admin/login/?next=/', timeout=5) as response:
        assert response.status == 200
    token = next(cookie.value for cookie in jar if cookie.name == 'csrftoken')
    data = urllib.parse.urlencode(dict(username='vm-reader', password=secret, csrfmiddlewaretoken=token, next='/')).encode()
    with client.open(urllib.request.Request(origin + '/admin/login/?next=/', data=data,
                     headers={'Referer': origin + '/admin/login/'}), timeout=10) as response:
        assert response.status == 200 and '/login' not in response.url, 'LAB_AUTHENTICATION'
    for page in ('/', '/subscriptions/', '/inventory/', '/observability/'):
        with client.open(origin + page, timeout=10) as response:
            assert response.status == 200 and '/login' not in response.url, 'LAB_EXISTING_PAGE'
            assert response.read(200000), 'LAB_EMPTY_PAGE'
    return ['/', '/subscriptions/', '/inventory/', '/observability/']


def phase(action, name, operation, *, publisher_crash=lambda point: None):
    spec = json.loads((HOME / 'deployment.json').read_bytes())
    api = API(SOCKET)
    common = dict(phase=name, boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), capture_lease=None)
    plan = json.loads((operation / 'plan.json').read_bytes())
    if name == 'publisher' and 'publisher' in plan:
        from control.publisher_resume import Publisher
        def ready(row):
            status, raw = api.call('GET', '/containers/' + row['Id'] + '/archive?path=/tmp/publisher-cycle')
            assert status in (200, 404), 'PUBLISHER_CYCLE_OBSERVATION_FAILED'
            return status == 200 and len(raw) > 0
        publisher = Publisher(api, API(plan['plugin_socket']), plan['publisher'], ready, crash=publisher_crash)
        if action == 'resume':
            return publisher.resume(operation)
        assert action == 'observe', 'PUBLISHER_UNGUARDED_APPLY_REFUSED'
        return publisher.observe()
    if name == 'images':
        assert hashlib.sha256(Path('/opt/fc-images.tar').read_bytes()).hexdigest() == spec['archive_sha256']
        if action == 'apply':
            command(*HOST, 'load', '-i', '/opt/fc-images.tar', seconds=120)
        for image in spec['images']:
            status, raw = api.call('GET', '/images/' + image + '/json')
            if status == 404:
                return None
            assert status == 200 and json.loads(raw)['Id'] == image, 'LAB_PINNED_IMAGE'
        networks = {}
        for network in spec.get('bridges', []):
            status, raw = api.call('GET', '/networks/' + network['Name'])
            if status == 404:
                if action == 'observe':
                    return None
                api.json('POST', '/networks/create', network, 201)
                status, raw = api.call('GET', '/networks/' + network['Name'])
            assert status == 200, 'LAB_NETWORK_READBACK'
            value = json.loads(raw)
            expected = dict(network, IPAM=dict(network['IPAM'], Options=network['IPAM'].get('Options') or {}))
            actual = {key: value.get(key) for key in network}
            actual['IPAM'] = dict(actual['IPAM'], Options=actual['IPAM'].get('Options') or {})
            for key in ('Options', 'Labels'):
                actual[key] = actual[key] or {}
            assert actual == expected, 'LAB_NETWORK_CONFIGURATION'
            networks[network['Name']] = value['Id']
        result = dict(**common, images=spec['images'], archive_sha256=spec['archive_sha256'])
        if networks:
            result['networks'] = networks
        return result
    if name in ('postgres', 'console', 'publisher'):
        container = spec['containers'][name]
        if action == 'apply':
            ensure(api, container['name'], container['spec'], container.get('networks'))
        observed = inspect(api, container['name'], container['spec'], container.get('networks'))
        if observed is None:
            return None
        if name == 'postgres':
            def ready():
                return subprocess.run([*HOST, 'exec', 'boot-postgres', 'pg_isready', '-q', '-p', str(spec.get('postgres_port', 15433)),
                                       '-U', 'postgres'], capture_output=True, timeout=5).returncode == 0
            until(ready)
            token = json.loads(Path('/var/lib/fc-boot2-vm/seed-intent.json').read_bytes())['token']
            assert sql('SELECT value FROM cold_preservation WHERE id=1') == token, 'LAB_PG_PRESERVATION'
            assert sql("SELECT count(*) FROM pg_database WHERE datname='fc_control_plane'") == '1', 'LAB_DB_PRESTATE'
        elif name == 'console':
            until(health)
        else:
            def cycle():
                return subprocess.run([*HOST, 'exec', container['name'], 'test', '-f', '/tmp/publisher-cycle'],
                                      capture_output=True, timeout=5).returncode == 0
            until(cycle)
        return dict(**common, **observed)
    if name == 'support':
        current = json.loads(Path('/opt/family-connect-support/accepted-root.json').read_bytes())['root']
        expected = '/opt/family-connect-support/resume-' + common['boot']
        if action == 'observe' and current != expected:
            return None
        arguments = ['/opt/basic-python/bin/python', str(HOME / 'application_support.py')]
        if action == 'apply':
            from application_mailbox import Channel
            def mailbox_ready():
                try:
                    Channel('/run/fc-lab-mailbox.sock').call('observe')
                    return True
                except (ConnectionRefusedError, FileNotFoundError):
                    return False
            until(mailbox_ready, seconds=10)
            command(*arguments, 'recover', seconds=150)
        result = json.loads(command(*arguments, 'observe', seconds=20))
        result.pop('cursor_sha256')
        return dict(**common, readback=result)
    if name == 'normal':
        units = ('fc-lab-bindings', 'fc-lab-notifications')
        def state(unit, *fields):
            raw = command('systemctl', 'show', unit, '--property=' + ','.join(fields)).decode()
            return dict(line.split('=', 1) for line in raw.splitlines())
        if action == 'apply':
            Path('/run/fc-lab-application-collectors-permit').touch(mode=0o600)
            initial = {}
            for unit in units:
                command('systemctl', 'start', unit + '.service')
                initial[unit] = state(unit + '.service', 'ExecMainStartTimestampMonotonic')['ExecMainStartTimestampMonotonic']
                command('systemctl', 'enable', '--now', unit + '.timer')
            def automatic_cycles():
                return all(completed_cycle(state(unit + '.service', 'ExecMainStartTimestampMonotonic',
                           'ActiveState', 'Result', 'ExecMainStatus'), initial[unit]) for unit in units)
            until(automatic_cycles, seconds=40)
            destination = operation / 'automatic-collector-cycles.json'
            temporary = operation / ('collector-cycles-' + str(os.getpid()) + '.tmp')
            with temporary.open('xb') as stream:
                stream.write(json.dumps(initial).encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
            descriptor = os.open(operation, os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        if not (operation / 'automatic-collector-cycles.json').exists():
            return None
        for unit in units:
            current = state(unit + '.service', 'Result', 'ExecMainStatus', 'ActiveState')
            assert current == dict(Result='success', ExecMainStatus='0', ActiveState='inactive'), 'LAB_COLLECTOR_CYCLE'
            current = state(unit + '.timer', 'UnitFileState', 'ActiveState', 'SubState')
            assert current == dict(UnitFileState='enabled', ActiveState='active', SubState='waiting'), 'LAB_TIMER'
        for component in ('postgres', 'support', 'console', 'publisher'):
            assert phase('observe', component, operation) is not None, 'LAB_DEPENDENCY_NOT_READY'
        return dict(**common, pages=login(spec['login_password']), support_independently_observed=True,
                    collector_cycles=True, whole_application_accepted=True)
    raise ValueError('LAB_APPLICATION_PHASE')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['apply', 'observe', 'resume'])
    parser.add_argument('phase')
    parser.add_argument('operation', type=Path)
    args = parser.parse_args()
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    try:
        print(json.dumps(phase(args.action, args.phase, args.operation)))
    except BaseException as error:
        reason = str(error)
        if not reason.startswith(('LAB_', 'PUBLISHER_')) or not all(character.isupper() or character in '_0123456789' for character in reason):
            reason = type(error).__name__
        receipt = args.operation / ('application-refusal-' + str(os.getpid()) + '.json')
        with receipt.open('x') as stream:
            json.dump(dict(action=args.action, phase=args.phase, category=reason), stream)
            stream.flush()
            os.fsync(stream.fileno())
        if args.action == 'resume' and args.phase == 'publisher':
            print(json.dumps(dict(publisher_refusal=reason if reason.startswith('PUBLISHER_') else
                                  'PUBLISHER_OBSERVATION_' + type(error).__name__.upper())))
            sys.exit(0)
        raise
