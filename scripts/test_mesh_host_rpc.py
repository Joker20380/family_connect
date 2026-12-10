"""Bounded private-host SSH/native-fence fixture; not a production transfer permit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

SOURCE = Path(__file__).resolve().parents[1]
FILES = ('control/mesh_host_rpc.py', 'scripts/mesh_host_rpc.py', 'control/capture_gate.py',
         'control/capture_receiver.py', 'tests/fixtures/mesh_host_rpc/host.py',
         'scripts/mesh_rpc_outbound.py', 'scripts/mesh_runtime_history.py', 'scripts/mesh_http_retirement.py',
         'scripts/mesh_receiver_observation.py')
HOST = '/opt/fc-rpc-source/tests/fixtures/mesh_host_rpc/host.py'
STATE = '/var/lib/fc-rpc-fixture'


def command(arguments, *, payload=None, timeout=30, check=True):
    result = subprocess.run(arguments, input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout)
    if check and result.returncode:
        error = RuntimeError('FIXTURE_COMMAND_FAILED:'+str(result.returncode)+':'+arguments[0])
        error.stderr = result.stderr
        raise error
    return result


def execute(container, arguments, **options):
    return command(['docker', 'exec', '-i', container, *arguments], **options)


def invoke(container, action, payload=None, *arguments):
    result = execute(container, ['/usr/bin/python3', '-I', '-B', HOST, action, *arguments],
                     payload=None if payload is None else json.dumps(payload, sort_keys=True,
                        separators=(',', ':')).encode())
    return json.loads(result.stdout)


def sshd(container):
    config = ('Port 2222\nListenAddress 0.0.0.0\nHostKey '+STATE+'/ssh-key\n'
              'AuthorizedKeysFile '+STATE+'/authorized_keys\nPidFile /run/rpc-sshd.pid\n'
              'PermitRootLogin prohibit-password\nPasswordAuthentication no\n'
              'KbdInteractiveAuthentication no\nUsePAM no\nPermitUserEnvironment no\n'
              'AllowTcpForwarding no\nAllowAgentForwarding no\nX11Forwarding no\n'
              'PermitTunnel no\nPermitTTY no\nMaxSessions 1\nMaxStartups 2\nLoginGraceTime 10\n')
    execute(container, ['/bin/sh', '-c', 'umask 077; mkdir -p /run/sshd; cat > /run/rpc-sshd.conf'],
            payload=config.encode())
    execute(container, ['/usr/sbin/sshd', '-t', '-f', '/run/rpc-sshd.conf'])
    execute(container, ['/usr/sbin/sshd', '-f', '/run/rpc-sshd.conf', '-E', '/run/rpc-sshd.log'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    arguments = parser.parse_args()
    os.umask(0o077)
    root = arguments.evidence.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    run = 'fc-host-rpc-'+os.urandom(5).hex()
    network = run+'-network'
    containers = []
    created_network = False
    result = dict(result='FAIL', run=run, production_writes=0, shared_kernel=True,
                  physical_reboot_qualified=False, authority_transfer_permitted=False)
    process = None
    started = time.monotonic()
    try:
        image = json.loads(command(['docker', 'image', 'inspect', arguments.image]).stdout)[0]
        result['image'] = image['Id']
        result['sources'] = {name: hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in FILES}
        command(['docker', 'network', 'create', '--internal', '--label', 'fc.fixture='+run, network])
        created_network = True
        with tempfile.TemporaryDirectory(prefix='rpc-source-', dir=root) as temporary:
            capsule = Path(temporary)
            for name in FILES:
                destination = capsule/name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE/name, destination)
            for role in ('controller', 'receiver'):
                name = run+'-'+role
                command(['docker', 'create', '--name', name, '--label', 'fc.fixture='+run,
                    '--network', network, '--hostname', role, '--user', '0:0', '--cpus', '0.5',
                    '--memory', '256m', '--pids-limit', '64', '--security-opt', 'no-new-privileges',
                    '--entrypoint', '/bin/sleep', arguments.image, '180'])
                containers.append(name)
                command(['docker', 'start', name])
                execute(name, ['/bin/mkdir', '-p', '/opt/fc-rpc-source'])
                command(['docker', 'cp', str(capsule)+'/.', name+':/opt/fc-rpc-source'])
                execute(name, ['/bin/chown', '-R', '0:0', '/opt/fc-rpc-source'])
                execute(name, ['/bin/chmod', '-R', 'go-w', '/opt/fc-rpc-source'])
        controller, receiver = containers
        controller_identity = invoke(controller, 'setup', None, 'NL1')
        receiver_identity = invoke(receiver, 'setup', None, 'RU')
        assert controller_identity['machine_id'] != receiver_identity['machine_id']
        setup = invoke(receiver, 'receiver', controller_identity)
        inspected = json.loads(command(['docker', 'inspect', receiver]).stdout)[0]
        address = inspected['NetworkSettings']['Networks'][network]['IPAddress']
        for item in json.loads(command(['docker', 'inspect', *containers]).stdout):
            assert not item['Mounts'] and not item['HostConfig']['Privileged']
            assert item['HostConfig']['NetworkMode'] == network and not item['HostConfig']['PortBindings']
        invoke(controller, 'peer', setup, address)
        sshd(receiver)
        assert invoke(controller, 'wrong-host-key')['result'] == 'SSH_HOST_SUBSTITUTION_REFUSED'
        assert invoke(controller, 'forbidden-command')['result'] == 'NON_RPC_COMMAND_REFUSED'
        result['ssh_host_substitution'] = result['forced_command_only'] = 'PASS'
        assert invoke(controller, 'qualify-peer')['result'] == 'LOCAL_RUNTIME_QUALIFIED'
        grant = setup['grant']
        payload = dict(operation=grant['operation'], manifest_sha256=grant['manifest_sha256'])
        stdout = (root/'interrupted-client.stdout').open('wb')
        stderr = (root/'interrupted-client.stderr').open('wb')
        try:
            process = subprocess.Popen(['docker', 'exec', '-i', controller, '/usr/bin/python3', '-I', '-B',
                                        HOST, 'close-peer'], stdin=subprocess.PIPE, stdout=stdout, stderr=stderr)
            process.stdin.write(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode())
            process.stdin.close()
            deadline = time.monotonic()+15
            while time.monotonic() < deadline:
                found = execute(receiver, ['/usr/bin/test', '-f', STATE+'/old-receiver/receiver-closed.json'], check=False)
                if found.returncode == 0:
                    break
                assert process.poll() is None, 'CLIENT_FAILED_BEFORE_NATIVE_EFFECT'
                time.sleep(.1)
            else:
                raise TimeoutError('NATIVE_FENCE_NOT_OBSERVED')
            invoke(controller, 'interrupt-client')
            process.wait(timeout=10)
        finally:
            stdout.close()
            stderr.close()
        assert process.returncode != 0
        time.sleep(3.2)
        fence = execute(receiver, ['/bin/cat', STATE+'/old-receiver/receiver-closed.json']).stdout
        assert invoke(controller, 'observe-peer') == dict(result='LIVE_NATIVE_FENCE_OBSERVED',
                                                          fence_sha256=hashlib.sha256(fence).hexdigest())
        result['authenticated_native_observation'] = 'PASS'
        assert invoke(controller, 'readback-peer')['result'] == 'NATIVE_CLOSURE_READBACK'
        assert invoke(controller, 'duplicate-peer')['result'] == 'CACHED_WITHOUT_NATIVE_REEXECUTION'
        assert execute(receiver, ['/bin/cat', STATE+'/old-receiver/receiver-closed.json']).stdout == fence
        assert invoke(receiver, 'late-native')['result'] == 'OLD_NATIVE_REFUSED_BEFORE_EXECUTION'
        result['response_loss_after_effect'] = 'PASS'
        result['duplicate_delivery'] = 'PASS'
        command(['docker', 'network', 'disconnect', network, receiver])
        disconnected = execute(controller, ['/usr/bin/python3', '-I', '-B', HOST, 'readback-peer'], check=False)
        assert disconnected.returncode != 0
        command(['docker', 'network', 'connect', '--ip', address, network, receiver])
        assert invoke(controller, 'readback-peer')['result'] == 'NATIVE_CLOSURE_READBACK'
        assert invoke(controller, 'observe-peer')['result'] == 'LIVE_NATIVE_FENCE_OBSERVED'
        result['network_partition_readback'] = 'PASS'
        command(['docker', 'restart', '--time', '1', receiver])
        sshd(receiver)
        assert invoke(controller, 'readback-peer')['result'] == 'NATIVE_CLOSURE_READBACK'
        assert execute(receiver, ['/bin/cat', STATE+'/old-receiver/receiver-closed.json']).stdout == fence
        assert invoke(receiver, 'late-native')['result'] == 'OLD_NATIVE_REFUSED_BEFORE_EXECUTION'
        result['container_restart_retains_fence'] = 'PASS'
        result.update(result='PASS', independent_machine_ids=True, shared_filesystem=False,
                      real_restricted_ssh=True, native_effect='capture_receiver.close_admission',
                      legacy_writer_retirement='NOT_ATTESTED', elapsed_seconds=round(time.monotonic()-started, 3))
    except BaseException as error:
        if getattr(error, 'stderr', None):
            (root/'failure.stderr').write_bytes(error.stderr)
        result['error_type'] = type(error).__name__
        result['error'] = str(error)[:160]
        raise
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        for container in containers:
            command(['docker', 'cp', container+':'+STATE, str(root/container)], check=False)
            logs = command(['docker', 'exec', container, '/bin/cat', '/run/rpc-sshd.log'], check=False)
            (root/(container+'.sshd.log')).write_bytes(logs.stdout+logs.stderr)
            command(['docker', 'rm', '-f', container], check=False)
        if created_network:
            command(['docker', 'network', 'rm', network], check=False)
        remaining = command(['docker', 'ps', '-aq', '--filter', 'label=fc.fixture='+run]).stdout.strip()
        networks = command(['docker', 'network', 'ls', '-q', '--filter', 'label=fc.fixture='+run]).stdout.strip()
        result['cleanup'] = 'PASS' if not remaining and not networks else 'FAIL'
        (root/'result.json').write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
