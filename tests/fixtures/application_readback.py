"""Separate read-only VM reader: actual IPC, containers, mounts, business bytes and UI."""
import argparse
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from control.publisher_deadline import APPLICATION_SECONDS, OBSERVATION_SECONDS, bounded, remaining

API_SOCKET = '/run/fc-boot2.sock'


def independent_cycle(socket, binding, operation, row, responses, *, seconds=OBSERVATION_SECONDS, deadline=None):
    from control.publisher_cycle import CycleReader
    from control.publisher_lifecycle import created_spec, lifecycle
    from docker_authz_checks import API
    reader = CycleReader(None, binding, operation, seconds=seconds, deadline=deadline)
    api = API(socket, deadline=reader.deadline)
    reader.engine = api
    def prepare():
        current = api.json('GET', '/containers/' + row['Id'] + '/json')
        created = next(value['created'] for value in responses if value['effect'] == 'create')
        created_spec(current, binding, api.json('GET', '/images/' + current['Image'] + '/json'))
        networks = {name: api.json('GET', '/networks/' + name)['Id'] for name in binding['networks']}
        assert lifecycle(current, binding, created, networks) == 'RUNNING_NOT_READY', 'READER_PUBLISHER_LIFECYCLE'
        return current
    return reader(row, prepare=prepare)


def main():
    started = time.monotonic()
    deadline = started + APPLICATION_SECONDS
    timing = dict(application_limit_seconds=APPLICATION_SECONDS, started_monotonic=started,
                  absolute_deadline=deadline)
    try:
        with bounded(deadline, 'READER_APPLICATION_DEADLINE'):
            result = read_application(deadline)
    except BaseException as error:
        timing.update(ended_monotonic=time.monotonic(), elapsed=time.monotonic()-started,
                      accepted=False, reason=str(error) if str(error) == 'READER_APPLICATION_DEADLINE' else type(error).__name__)
        print(json.dumps(dict(application_observation=timing)), file=sys.stderr)
        raise
    timing.update(ended_monotonic=time.monotonic(), elapsed=time.monotonic()-started, accepted=True)
    print(json.dumps({**result, 'application_observation': timing}))


def read_application(deadline):
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, default=Path('/opt/fc-application'))
    root = parser.parse_args().home
    deployment = json.loads((root / 'deployment.json').read_bytes())
    manifest = json.loads((root / 'application.json').read_bytes())
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    operation = Path(manifest['runtime']) / 'boots' / boot
    plan = json.loads((operation / 'plan.json').read_bytes())
    for filename, expected in manifest['sources'].items():
        assert hashlib.sha256(Path(filename).read_bytes()).hexdigest() == expected, 'READER_SOURCE'
    for mapping in manifest['persistent']:
        info = Path(mapping['source']).stat()
        assert [info.st_dev, info.st_ino] == mapping['identity'], 'READER_MAPPING'
    def run(*arguments):
        return subprocess.check_output(arguments, stderr=subprocess.DEVNULL,
            timeout=remaining(deadline, 20, 'READER_APPLICATION_DEADLINE')).decode().strip()
    docker = ['docker', '-H', 'unix:///run/fc-boot2.sock']
    containers = {}
    for phase in ('postgres', 'console', 'publisher'):
        entry = deployment['containers'][phase]
        row, = json.loads(run(*docker, 'inspect', entry['name']))
        assert row['State']['Running'] and row['Image'] == entry['spec']['Image'], 'READER_IMAGE'
        assert row['HostConfig']['Binds'] == entry['spec']['HostConfig']['Binds'], 'READER_BIND_BYTES'
        assert row['HostConfig']['CgroupParent'] == 'fccold.slice', 'READER_DOMAIN'
        if 'bridges' in deployment:
            assert row['HostConfig']['RestartPolicy']['Name'] == 'no', 'READER_RESTART_CONTRACT'
            assert set(row['NetworkSettings']['Networks']) == set(entry['networks']), 'READER_NETWORK_SET'
            assert row['HostConfig']['PortBindings'] == entry['spec']['HostConfig'].get('PortBindings', {}), 'READER_PORT_CONFIG'
            for expected in deployment['bridges']:
                if expected['Name'] not in entry['networks']:
                    continue
                actual, = json.loads(run(*docker, 'network', 'inspect', expected['Name']))
                assert actual['Id'] == row['NetworkSettings']['Networks'][expected['Name']]['NetworkID'], 'READER_NETWORK_ID'
                for field in ('Driver', 'Internal', 'EnableIPv6', 'Attachable', 'Ingress'):
                    assert actual[field] == expected[field], 'READER_NETWORK_SHAPE'
                assert actual['IPAM']['Config'] == expected['IPAM']['Config'], 'READER_NETWORK_IPAM'
            if phase == 'console':
                assert row['NetworkSettings']['Ports']['8000/tcp'] == [dict(HostIp='127.0.0.1', HostPort='8765')], 'READER_LOOPBACK_PORT'
        assert Path('/proc/' + str(row['State']['Pid']) + '/cgroup').read_text().strip() == (
            '0::/fccold.slice/docker-' + row['Id'] + '.scope'), 'READER_PHYSICAL_DOMAIN'
        containers[phase] = dict(id=row['Id'], image=row['Image'])
        if phase == 'publisher' and 'publisher' in plan:
            binding = plan['publisher']
            assert all(row['Config']['Labels'].get(key) == value for key, value in binding['spec']['Labels'].items()), 'READER_PUBLISHER_BINDING'
            assert row['RestartCount'] == 0 and row['State']['StartedAt'] != '0001-01-01T00:00:00Z', 'READER_PUBLISHER_FIRST_START'
            journal = operation / 'admission'
            responses = [json.loads(path.read_bytes()) for path in journal.glob('publisher-*-response')]
            assert len(responses) == 3 and all(value['state'] == 'DONE' and value['response_boundary_observed'] for value in responses), 'READER_PUBLISHER_DISPATCH'
            assert {value['effect'] for value in responses} == {'create', 'start', 'connect-' + next(name for name in binding['networks'] if name != binding['spec']['HostConfig']['NetworkMode'])}, 'READER_PUBLISHER_EFFECT_SET'
            assert next(value['created']['Id'] for value in responses if value['effect'] == 'create') == row['Id'], 'READER_PUBLISHER_CREATED_ID'
            containers[phase].update(started_at=row['State']['StartedAt'], operation=binding['operation'], runtime=binding['runtime'])
            independent_cycle(API_SOCKET, binding, operation, row, responses, deadline=deadline)
            containers[phase]['independent_cycle'] = True
    seed = json.loads(Path('/var/lib/fc-boot2-vm/seed-intent.json').read_bytes())['token']
    assert run(*docker, 'exec', 'boot-postgres', 'psql', '-p', str(deployment.get('postgres_port', 15433)), '-U', 'postgres', '-Atc',
               'SELECT value FROM cold_preservation WHERE id=1') == seed, 'READER_PG_PRESERVATION'
    if 'publisher' in plan:
        assert run(*docker, 'exec', 'boot-postgres', 'psql', '-p', str(deployment.get('postgres_port', 15433)),
                   '-U', 'postgres', '-d', 'fc_control_plane', '-Atc', 'SELECT count(*) FROM console_systemmessage') == '0', 'READER_SYNTHETIC_EMPTY_QUEUE'
    native = Path('/var/lib/fc-boot2-vm/business/application/local/synthetic/registry.sqlite3')
    with sqlite3.connect(native.as_uri() + '?mode=ro', uri=True,
                         timeout=remaining(deadline, 5, 'READER_APPLICATION_DEADLINE')) as connection:
        assert connection.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'READER_SQLITE'
        sqlite_bytes = hashlib.sha256('\n'.join(connection.iterdump()).encode()).hexdigest()
    aliases = Path('/var/lib/fc-boot2-vm/business/application/aliases.json')
    preservation = dict(sqlite_sha256=sqlite_bytes, aliases_sha256=hashlib.sha256(aliases.read_bytes()).hexdigest())
    expected = root / 'preservation.json'
    assert expected.exists() and json.loads(expected.read_bytes()) == preservation, 'READER_NATIVE_PRESERVATION'
    current = json.loads(Path('/opt/family-connect-support/accepted-root.json').read_bytes())['root']
    assert current.endswith('/resume-' + boot), 'READER_FRESH_SUPPORT_AUTHORITY'
    support = json.loads(run('/opt/basic-python/bin/python', str(root / 'application_support.py'), 'observe'))
    marker = ('import json,sqlite3;from pathlib import Path;'
              'from cryptography.hazmat.primitives.ciphers.aead import AESGCM;'
              'root=Path("/var/lib/family-connect-support/business");'
              'database=sqlite3.connect((root/"store/history.sqlite").as_uri()+"?mode=ro",uri=True);'
              'sealed=database.execute("SELECT sealed FROM records WHERE id=?",'
              '("cold-application-preservation",)).fetchone()[0];'
              'value=json.loads(AESGCM((root/"key").read_bytes()).decrypt(sealed[:12],sealed[12:],'
              'b"fc-chat-v1:cold-application-preservation"));'
              'assert value==dict(value="disposable-business",generation=1);database.close();print("PRESERVED")')
    assert run('/opt/basic-python/bin/python', '-I', '-B', '-c', marker) == 'PRESERVED', 'READER_SEALED_BUSINESS'
    jar = http.cookiejar.CookieJar()
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar))
    origin = 'http://127.0.0.1:8765'
    with client.open(origin + '/admin/login/?next=/', timeout=remaining(deadline, 5, 'READER_APPLICATION_DEADLINE')) as response:
        assert response.status == 200
    token = next(cookie.value for cookie in jar if cookie.name == 'csrftoken')
    form = urllib.parse.urlencode(dict(username='vm-reader', password=deployment['login_password'],
                                      csrfmiddlewaretoken=token, next='/')).encode()
    with client.open(urllib.request.Request(origin + '/admin/login/?next=/', data=form,
                     headers={'Referer': origin + '/admin/login/'}), timeout=remaining(deadline, 10, 'READER_APPLICATION_DEADLINE')) as response:
        assert response.status == 200 and '/login' not in response.url, 'READER_LOGIN'
    for page in ('/', '/subscriptions/', '/inventory/', '/observability/'):
        with client.open(origin + page, timeout=remaining(deadline, 10, 'READER_APPLICATION_DEADLINE')) as response:
            assert response.status == 200 and '/login' not in response.url and response.read(100000), 'READER_PAGE'
    for name in ('fc-lab-bindings', 'fc-lab-notifications'):
        assert run('systemctl', 'is-enabled', name + '.timer') == 'enabled'
        assert run('systemctl', 'show', name + '.timer', '--value', '-p', 'SubState') == 'waiting'
        assert run('systemctl', 'show', name + '.service', '--value', '-p', 'Result') == 'success'
    if 'bridges' in deployment:
        assert set(run(*docker, 'ps', '-aq', '--no-trunc').splitlines()) == {row['id'] for row in containers.values()}, 'READER_NO_INACTIVE_ENROLLMENT'
    return dict(schema=1, boot=boot, images=containers, preservation=preservation,
                support=support, sealed_business=True, login_pages=True, timers=True, capture_lease=None)


if __name__ == '__main__':
    main()
