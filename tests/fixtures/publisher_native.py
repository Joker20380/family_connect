"""Synthetic finite publisher protocol on a separate exact Engine, never OWNER Docker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import shlex
import subprocess
import sys
import tarfile
import threading
import time
import traceback
import uuid

from docker_authz_checks import API
from run_docker_authz import DOCKER_SHA, IMAGE, IMAGE_SHA, reload_configuration, wait

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from control.capture_docker import Engine, Handler, Server
from control.capture_docker_domain import DomainAdmission
from control.docker_cold import publish
from control.publisher_lifecycle import contract
from control.publisher_resume import Publisher
from control.publisher_cycle import CycleReader
from application_readback import independent_cycle


class Delayed(DomainAdmission):
    def response(self, request):
        try:
            return super().response(request)
        except Exception:
            (self.journal.parent.parent / 'response-failure.json').write_text(json.dumps(
                dict(keys=sorted(request), request=request, trace=traceback.format_exc()), indent=2))
            raise

    def request(self, request):
        result = super().request(request)
        if result['Allow'] and request['RequestURI'].startswith('/containers/create') and (self.journal.parent / 'delay').exists():
            (self.journal.parent / 'accepted').write_text('accepted-before-engine-effect')
            deadline = time.monotonic() + 8
            while not (self.journal.parent / 'release').exists():
                assert time.monotonic() < deadline, 'NATIVE_DELAY_DEADLINE'
                time.sleep(.01)
        return result


def serve(path):
    config = json.loads(path.read_bytes())
    assert os.geteuid() == 0 and path.parent.name.startswith('case-')
    admission = Delayed(Engine(config['engine']), [config['protected']], config['pidfile'], path.parent / 'journal',
        config=config['daemon_config'], plugin=config['plugin'], parent=config['parent'],
        bridges=config['bridges'], publisher=config['publisher'])
    with Server(config['socket'], Handler) as server:
        server.admission = admission
        server.serve_forever(poll_interval=.05)


def main(args):
    root = args.root.absolute()
    assert os.geteuid() == 0 and root.name.startswith('fc-publisher-native-') and not root.exists()
    assert hashlib.sha256(Path(args.dockerd).read_bytes()).hexdigest() == DOCKER_SHA
    os.umask(0o077)
    root.mkdir(mode=0o700)
    runtime = Path('/run/fc-publisher-' + uuid.uuid4().hex)
    runtime.mkdir(mode=0o700)
    config = root / 'daemon.json'
    config.write_text(json.dumps({'authorization-plugins': []}))
    (root / 'containerd.toml').write_text('version = 3\nroot = ' + json.dumps(str(root / 'containerd')) +
        '\nstate = ' + json.dumps(str(runtime / 'containerd-state')) +
        '\ndisabled_plugins = ["io.containerd.cri.v1.images", "io.containerd.cri.v1.runtime"]\n[grpc]\naddress = ' +
        json.dumps(str(runtime / 'containerd.sock')) + '\n')
    handles, processes, sockets = [], [], []
    parent = 'fcpublisher' + uuid.uuid4().hex + '.slice'
    unit = Path('/run/systemd/system') / parent
    unit.write_text('[Unit]\nDescription=Disposable publisher fixture\n[Slice]\n')
    subprocess.run(['systemctl', 'daemon-reload'], check=True, timeout=20)
    subprocess.run(['systemctl', 'start', parent], check=True, timeout=20)
    def spawn(command, name):
        output = (root / (name + '.log')).open('wb')
        handles.append(output)
        child = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT,
            env={**os.environ, 'PYTHONPATH': str(Path.cwd()), 'PYTHONDONTWRITEBYTECODE': '1'})
        child.qualification_log = output.name
        processes.append(child)
        return child
    results, primary = [], None
    try:
        spawn([args.containerd, '--config', str(root / 'containerd.toml')], 'containerd')
        wait(lambda: (runtime / 'containerd.sock').exists())
        daemon = spawn([args.dockerd, '--host=unix://' + str(runtime / 'engine.sock'),
            '--containerd=' + str(runtime / 'containerd.sock'), '--containerd-namespace=fc-publisher',
            '--containerd-plugins-namespace=fc-publisher-plugins', '--data-root=' + str(root / 'data'),
            '--exec-root=' + str(runtime / 'exec'), '--pidfile=' + str(runtime / 'engine.pid'),
            '--config-file=' + str(config), '--exec-opt=native.cgroupdriver=systemd',
            '--storage-driver=overlay2', '--bridge=none', '--iptables=false',
            '--ip6tables=false', '--ip-masq=false', '--ip-forward=false', '--shutdown-timeout=2'], 'daemon')
        engine = API(runtime / 'engine.sock')
        wait(lambda: engine.json('GET', '/version')['Version'] == '29.1.3')
        assert engine.json('GET', '/info')['DockerRootDir'] == str(root / 'data')
        source_image, = json.loads(subprocess.check_output(['docker', 'image', 'inspect', IMAGE], timeout=10))
        assert any(value.endswith('@' + IMAGE_SHA) for value in source_image['RepoDigests'])
        archive = root / 'fixture-image.tar'
        subprocess.run(['docker', 'save', '-o', str(archive), IMAGE], check=True, timeout=60)
        subprocess.run(['docker', '-H', 'unix://' + str(runtime / 'engine.sock'), 'load', '-i', str(archive)],
                       check=True, timeout=60, stdout=subprocess.DEVNULL)
        loaded = engine.json('GET', '/images/' + IMAGE + '/json')
        with tarfile.open(archive) as saved:
            manifests = json.load(saved.extractfile('manifest.json'))
            selected, = [value for value in manifests if IMAGE in value['RepoTags']]
            config_bytes = saved.extractfile(selected['Config']).read(131073)
            assert len(config_bytes) <= 131072 and loaded['Id'] == 'sha256:' + hashlib.sha256(config_bytes).hexdigest()
            assert loaded['RootFS']['Layers'] == json.loads(config_bytes)['rootfs']['diff_ids']
        assert not loaded['Config'].get('Healthcheck'), 'NATIVE_EXISTING_HEALTHCHECK_UNEXPECTED'
        (root / 'image-import.json').write_text(json.dumps(dict(manifest=IMAGE_SHA, source_id=source_image['Id'],
            loaded_config_id=loaded['Id'], archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())))
        bridges = []
        bridge_observations = []
        suffix = uuid.uuid4().hex[:8]
        for index, internal in enumerate((True, False), 28):
            value = dict(Name='fc-publisher-' + str(index) + '-' + suffix, Driver='bridge', Internal=internal,
                Attachable=False, Ingress=False, EnableIPv6=False, IPAM=dict(Driver='default', Options={},
                Config=[dict(Subnet='172.' + str(index) + '.0.0/16', Gateway='172.' + str(index) + '.0.1')]),
                Options={}, Labels={'fc-fixture': 'publisher'})
            engine.json('POST', '/networks/create', value, 201)
            observed = engine.json('GET', '/networks/' + value['Name'])
            bridge_observations.append(dict(requested=value, observed=observed))
            (root / 'bridge-prestate.json').write_text(json.dumps(bridge_observations, indent=2))
            actual_ipam = observed['IPAM']['Config']
            assert len(actual_ipam) == 1 and all(actual_ipam[0].get(key) == item
                for key, item in value['IPAM']['Config'][0].items())
            assert all(item in ('', {}) for key, item in actual_ipam[0].items()
                       if key not in value['IPAM']['Config'][0])
            value['IPAM']['Config'] = actual_ipam
            bridges.append(value)
        points = ('before-create', 'after-create', 'before-start', 'after-start', 'ready-before-complete',
                  'lost-create-response', 'lost-start-response', 'late-old-create')
        for index, point in enumerate(points):
            case = root / ('case-' + str(index))
            case.mkdir()
            data = case / 'data'
            data.mkdir()
            configuration = case / 'configuration'
            configuration.mkdir()
            (configuration / 'synthetic').write_text('empty-queue-fixture')
            startup = ('from pathlib import Path;'
                'Path("/data/starts").open("a").write("start\\n");'
                'Path("/data/interfaces").write_text(",".join(sorted(entry.name for entry in Path("/sys/class/net").iterdir())))')
            program = ('python -c ' + shlex.quote(startup) + '; while [ ! -e /data/exit ]; do '
                'if [ -e /data/cadence ]; then work=$(cat /data/cadence); '
                'case "$work" in 6|9) sleep "$work";; *) exit 2;; esac; '
                'while [ -e /data/stall ]; do sleep .05; done; '
                'date +%s > /tmp/publisher-cycle; cp /tmp/publisher-cycle /data/cadence-ready; sleep 10; else '
                'if [ -e /data/pause ]; then touch /data/paused; else rm -f /data/paused; '
                'date +%s > /tmp/publisher-cycle; fi; sleep 1; fi; done')
            binding = contract(dict(name='fc-publisher-' + suffix + '-' + str(index),
                networks=[value['Name'] for value in bridges], spec=dict(Image=loaded['Id'],
                Cmd=['sh', '-ec', program], HostConfig=dict(Binds=[str(data) + ':/data', str(configuration) + ':/config:ro'], CgroupParent=parent,
                    ReadonlyRootfs=True, Tmpfs={'/tmp': ''}, CapDrop=['ALL'], SecurityOpt=['no-new-privileges:true'],
                    RestartPolicy=dict(Name='no'), NetworkMode=bridges[0]['Name']))),
                uuid.uuid4().hex, Path('/proc/sys/kernel/random/boot_id').read_text().strip(), str(root / 'data'))
            plugin_name = 'fc-publisher-' + uuid.uuid4().hex
            socket = Path('/run/docker/plugins') / (plugin_name + '.sock')
            socket.parent.mkdir(exist_ok=True)
            sockets.append(socket)
            server_config = dict(engine=str(runtime / 'engine.sock'), protected=str(data),
                pidfile=str(runtime / 'engine.pid'), daemon_config=str(config), plugin=plugin_name,
                parent=parent, bridges=bridges, publisher=binding, socket=str(socket))
            server_path = case / 'server.json'
            server_path.write_text(json.dumps(server_config))
            spawn([sys.executable, __file__, '--serve', str(server_path)], 'plugin-' + str(index))
            control = API(socket)
            wait(lambda: control.json('POST', '/Plugin.Activate', {})['Implements'] == ['authz'])
            config.write_text(json.dumps({'authorization-plugins': [plugin_name]}))
            reload_configuration(daemon)
            def ready(row):
                return CycleReader(engine, binding, case)(row)
            def crash(current):
                if current == point:
                    raise InterruptedError(point)
            class Lost(API):
                def call(self, method, route, *arguments, **keywords):
                    result = super().call(method, route, *arguments, **keywords)
                    if method == 'POST' and ((point == 'lost-create-response' and route.startswith('/containers/create')) or
                                             (point == 'lost-start-response' and route.endswith('/start'))):
                        raise InterruptedError(point)
                    return result
            client = Publisher(Lost(runtime / 'engine.sock'), control, binding, ready, crash=crash)
            publish(case / 'application-publisher-intent.json', dict(operation=binding['operation'],
                boot=binding['boot'], step='application-publisher'))
            if point == 'late-old-create':
                (case / 'delay').touch()
                old_errors = []
                def old_controller():
                    try:
                        client.resume(case)
                    except Exception as error:
                        old_errors.append(type(error).__name__)
                worker = threading.Thread(target=old_controller)
                worker.start()
                wait(lambda: (case / 'accepted').exists())
                before = control.json('POST', '/fc-publisher', dict(action='read', binding=binding['binding']))
                replacement = control.json('POST', '/fc-publisher', dict(action='fence', binding=binding['binding']))
                assert before['epoch'] != replacement['epoch'] and replacement['effects']['create']['state'] == 'PENDING'
                (case / 'release').touch()
                worker.join(15)
                assert not worker.is_alive() and old_errors
            else:
                try:
                    client.resume(case)
                except InterruptedError:
                    pass
                else:
                    raise AssertionError('CRASHPOINT_NOT_REACHED')
            accepted = Publisher(engine, control, binding, ready).resume(case)
            row = engine.json('GET', '/containers/' + accepted['id'] + '/json')
            first_started = row['State']['StartedAt']
            repeated = Publisher(engine, control, binding, ready).resume(case)
            assert accepted == repeated
            row = engine.json('GET', '/containers/' + accepted['id'] + '/json')
            assert row['State']['StartedAt'] == first_started and row['RestartCount'] == 0
            assert (data / 'starts').read_text().splitlines() == ['start']
            assert (data / 'interfaces').read_text() == 'eth0,eth1,lo'
            assert set(row['NetworkSettings']['Networks']) == set(binding['networks'])
            assert {mount['Destination']: mount['RW'] for mount in row['Mounts'] if mount['Type'] == 'bind'} == {'/data': True, '/config': False}
            assert Path('/proc/' + str(row['State']['Pid']) + '/cgroup').read_text().strip() == (
                '0::/' + parent + '/docker-' + row['Id'] + '.scope')
            ledger = control.json('POST', '/fc-publisher', dict(action='read', binding=binding['binding']))
            assert len(ledger['effects']) == 3 and all(value['state'] == 'DONE' for value in ledger['effects'].values())
            status, raw = engine.call('GET', '/containers/' + row['Id'] + '/archive?path=/tmp/publisher-cycle')
            assert status == 404, 'NATIVE_TMPFS_ARCHIVE_REFUSAL'
            copied = subprocess.run(['docker', '-H', 'unix://' + str(runtime / 'engine.sock'),
                'cp', row['Id'] + ':/tmp/publisher-cycle', '-'], capture_output=True, timeout=5)
            assert copied.returncode != 0 and b'Could not find' in copied.stderr, 'NATIVE_TMPFS_CP_REFUSAL'
            responses = [json.loads(path.read_bytes()) for path in (case / 'journal').glob('publisher-*-response')]
            assert independent_cycle(runtime / 'engine.sock', binding, case, row, responses)
            if index == 0:
                from publisher_cycle_native import qualify
                qualify(engine, runtime / 'engine.sock', binding, case, row, responses)
                from publisher_cadence_native import qualify as qualify_cadence
                qualify_cadence(engine, runtime / 'engine.sock', binding, case, row, responses)
            assert engine.call('POST', '/containers/' + row['Id'] + '/exec', dict(Cmd=['true']))[0] == 403
            after = control.json('POST', '/fc-publisher', dict(action='read', binding=binding['binding']))
            assert after['effects'] == ledger['effects'], 'NATIVE_OBSERVER_MUTATED_EFFECTS'
            results.append(dict(point=point, id=row['Id'], binding=binding['binding'], started=first_started,
                ledger=ledger, one_start=True, both_networks_at_first_start=True, empty_synthetic_queue=True,
                tmpfs_archive_status=status, tmpfs_cp_exit=copied.returncode, independent_cycle=True,
                stable_result=accepted == repeated, no_observer_effects=True))
            (root / 'cases.json').write_text(json.dumps(results, indent=2))
            if index == len(points) - 1:
                (data / 'exit').touch()
                wait(lambda: not engine.json('GET', '/containers/' + row['Id'] + '/json')['State']['Running'])
                try:
                    CycleReader(engine, binding, case)(row)
                except ValueError as error:
                    assert str(error) == 'PUBLISHER_CYCLE_PROCESS_STATE'
                else:
                    raise AssertionError('NATIVE_EXIT_FALSE_PASS')
        sources = ['control/capture_docker.py', 'control/capture_docker_domain.py', 'control/capture_docker_network.py',
            'control/publisher_lifecycle.py', 'control/publisher_resume.py', 'control/publisher_cycle.py',
            'tests/fixtures/application_readback.py', 'tests/fixtures/application_runtime.py', __file__]
        sources.append('tests/fixtures/publisher_cycle_native.py')
        sources.extend(['control/publisher_deadline.py', 'tests/fixtures/publisher_cadence_native.py',
                        'tests/fixtures/docker_authz_checks.py'])
        receipt = dict(source=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
            hashes={name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in sources},
            cases=len(results), engine_sha256=DOCKER_SHA, exact_engine='29.1.3', full_vm_acceptance=False)
        (root / 'qualification.json').write_text(json.dumps(receipt, indent=2))
    except BaseException as error:
        primary = type(error).__name__
        (root / 'failure.json').write_text(json.dumps(dict(category=primary, trace=traceback.format_exc())))
        raise
    finally:
        errors = []
        for process in reversed(processes):
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(5)
                    errors.append('FORCED_OWN_PROCESS_EXIT')
        for handle in handles:
            handle.close()
        subprocess.run(['systemctl', 'stop', parent], timeout=20, check=False)
        unit.unlink()
        subprocess.run(['systemctl', 'daemon-reload'], timeout=20, check=False)
        for socket in sockets:
            socket.unlink(missing_ok=True)
        (root / 'cleanup.json').write_text(json.dumps(dict(primary=primary, errors=errors,
            own_processes_exited=all(process.poll() is not None for process in processes))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serve', type=Path)
    parser.add_argument('--root', type=Path)
    parser.add_argument('--dockerd')
    parser.add_argument('--containerd')
    args = parser.parse_args()
    serve(args.serve) if args.serve else main(args)
