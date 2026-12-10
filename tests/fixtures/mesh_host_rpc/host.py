"""Disposable host fixture: actual native receiver closure, never authority admission."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0, '/opt/fc-rpc-source')
from control import capture_receiver, mesh_host_rpc as rpc
from control.capture_gate import Busy, Gate, initialize
from scripts.mesh_host_rpc import Peer, wrapper

ROOT = Path('/var/lib/fc-rpc-fixture')


def store(name, value):
    raw = value if isinstance(value, bytes) else rpc.canonical(value)
    rpc.atomic(ROOT/name, raw)
    return dict(path=str(ROOT/name), sha256=rpc.digest(raw))


def read(name):
    return rpc.document((ROOT/name).read_bytes())


def pin(path):
    path = Path(path).resolve()
    return dict(path=str(path), sha256=rpc.digest(path.read_bytes()))


def durable_ssh_key():
    subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ROOT/'ssh-key')],
                   check=True, timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for name in ('ssh-key', 'ssh-key.pub'):
        with (ROOT/name).open('rb') as stream:
            os.fsync(stream.fileno())
    rpc.sync(ROOT)


def setup(role):
    ROOT.mkdir(mode=0o700)
    Path('/etc/machine-id').write_text(os.urandom(16).hex()+'\n')
    signing = rpc.Ed25519PrivateKey.generate()
    store('signing.key', signing.private_bytes_raw())
    durable_ssh_key()
    store('identity.json', dict(machine_id=rpc.MACHINE.read_text().strip(), role=role,
          public=signing.public_key().public_bytes_raw().hex(), ssh=(ROOT/'ssh-key.pub').read_text().strip()))
    return read('identity.json')


def receiver(controller):
    identity = read('identity.json')
    gate = initialize(ROOT/'old-receiver')
    policy = store('policy.json', dict(schema=1, generation='distributed-test-generation-1',
                                    capture_gate=str(gate.directory)))
    grant = store('grant.json', dict(controller=controller['machine_id'], action='close-receiver',
          operation='isolated-distributed-native-close', manifest_sha256=rpc.digest(rpc.canonical(policy)),
          expires_at=int(time.time())+600))
    command = dict(argv=[str(Path(sys.executable).resolve()), '-I', '-B', __file__, 'qualify'],
          pins=[pin(sys.executable), pin(__file__), pin('/opt/fc-rpc-source/control/capture_gate.py'),
                pin('/opt/fc-rpc-source/control/capture_receiver.py'),
                pin('/opt/fc-rpc-source/scripts/mesh_receiver_observation.py'), policy, grant],
          timeout=20, mutating=False, terminal_results=[])
    state = ROOT/'rpc'
    state.mkdir(mode=0o700)
    config = dict(schema=rpc.PURPOSE, root=str(state), machine_id=identity['machine_id'], role='RU',
          generation=1, controller=dict(machine_id=controller['machine_id'], public=controller['public']),
          receipt_key=str(ROOT/'signing.key'), receipt_public=identity['public'], qualification=command,
          authorization=dict(command, argv=[*command['argv'][:-1], 'authorize']),
          actions={'close-receiver': dict(command, argv=[*command['argv'][:-1], 'close'],
                   mutating=True, terminal_results=['ADMISSION_CLOSED'])},
          observations={'receiver-fence': dict(command, argv=[*command['argv'][:-1], 'observe'],
                       terminal_results=['RECEIVER_CLOSED_QUIESCENT'])})
    binding = store('config.json', config)
    rpc.Host(config, binding['sha256']).prepare()
    store('endpoint.py', wrapper(Path(binding['path']), binding['sha256']))
    forced = str(Path(sys.executable).resolve())+' -I -B '+str(ROOT/'endpoint.py')
    line = 'restrict,command="'+forced+'" '+controller['ssh']+'\n'
    store('authorized_keys', line.encode())
    return dict(identity=identity, config_sha256=binding['sha256'], grant=read('grant.json'))


def handler(action):
    value = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
    gate = Gate(ROOT/'old-receiver')
    policy = pin(ROOT/'policy.json')
    if action == 'qualify':
        with gate.opened():
            unresolved = list((gate.directory/'pending').iterdir())
        rpc.require(value['machine_id'] == rpc.MACHINE.read_text().strip() and
                    value['boot_id'] == rpc.BOOT.read_text().strip() and not unresolved, 'FIXTURE_LOCAL_RUNTIME')
        return dict(identity=value, result='LOCAL_RUNTIME_QUALIFIED',
                    bindings_sha256=rpc.digest(rpc.canonical(policy)), unresolved=[])
    grant = read('grant.json')
    if action == 'authorize':
        request = value['request']
        closing = request['action'] == grant['action'] and request['payload'] == dict(
            operation=grant['operation'], manifest_sha256=grant['manifest_sha256'])
        observing = request['action'] == 'observe' and request['payload'] == dict(name='receiver-fence', value=None)
        rpc.require(request['controller'] == grant['controller'] and (closing or observing) and
                    time.time() < grant['expires_at'], 'FIXTURE_LOCAL_GRANT')
        return dict(result='AUTHORIZED', identity=value['identity'],
                    request_sha256=rpc.digest(rpc.canonical(request)), admission_sha256=rpc.digest(rpc.canonical(grant)))
    if action == 'observe':
        from scripts.mesh_receiver_observation import observe
        return observe(dict(schema='fc-mesh-native-receiver-observation-v1',
            machine_id=rpc.MACHINE.read_text().strip(), policy=policy,
            operation=grant['operation'], manifest_sha256=grant['manifest_sha256']), value)
    result = capture_receiver.close_admission(gate, Path(policy['path']), policy['sha256'],
                                              value['operation'], value['manifest_sha256'])
    time.sleep(3)
    return result


def peer(receiver, address):
    identity = read('identity.json')
    journal = ROOT/'outbound'
    journal.mkdir(mode=0o700)
    known = store('known_hosts', ('['+address+']:2222 '+receiver['identity']['ssh']+'\n').encode())
    config = dict(target=receiver['identity']['machine_id'], role='RU', generation=1,
          config_sha256=receiver['config_sha256'], receipt_public=receiver['identity']['public'],
          controller=identity['machine_id'], controller_key=str(ROOT/'signing.key'), journal=str(journal),
          ssh=dict(host=address, port=2222, key=pin(ROOT/'ssh-key'), known_hosts=known, executable=pin('/usr/bin/ssh')))
    store('peer.json', config)
    return dict(result='PEER_PREPARED')


def call(action, payload, boot=None):
    client = Peer(read('peer.json'))
    return client.call(action, payload, boot)


def client(action):
    if action == 'observe-peer':
        status = call('status', None)
        answer = call('observe', dict(name='receiver-fence', value=None), status['body']['identity']['boot_id'])
        result = answer['body']['result']
        rpc.require(result['result'] == 'RECEIVER_CLOSED_QUIESCENT' and
                    result['machine_id'] == answer['body']['identity']['machine_id'] and
                    result['boot_id'] == answer['body']['identity']['boot_id'] and
                    result['outstanding_native_operations'] == [] and
                    result['legacy_workloads'] == 'NOT_ATTESTED' and result['activation_permitted'] is False,
                    'FIXTURE_NATIVE_OBSERVATION')
        return dict(result='LIVE_NATIVE_FENCE_OBSERVED', fence_sha256=result['fence_sha256'])
    if action == 'wrong-host-key':
        config = read('peer.json')
        route = config['ssh']
        wrong = store('wrong-known-hosts', ('['+route['host']+']:2222 '+read('identity.json')['ssh']+'\n').encode())
        client = Peer(dict(config, ssh=dict(route, known_hosts=wrong)))
        try:
            client.exchange(client.request('status', None, None))
        except subprocess.CalledProcessError as error:
            store('host-key-refusal.stderr', error.stderr[:4096])
            rpc.require(error.returncode == 255 and b'Host key verification failed' in error.stderr,
                        'FIXTURE_WRONG_HOST_KEY_FAILURE')
            return dict(result='SSH_HOST_SUBSTITUTION_REFUSED')
        raise ValueError('FIXTURE_HOST_SUBSTITUTION_ACCEPTED')
    if action == 'forbidden-command':
        route = read('peer.json')['ssh']
        command = [route['executable']['path'], '-F', '/dev/null', '-T', '-i', route['key']['path'],
            '-p', str(route['port']), '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-o', 'IdentityAgent=none', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'UserKnownHostsFile='+route['known_hosts']['path'],
            'root@'+route['host'], 'uname -a']
        answer = subprocess.run(command, input=b'null', stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
        rpc.require(answer.returncode == 75 and answer.stdout == b'' and
                    b'HOST_RPC_REFUSED' in answer.stderr, 'FIXTURE_UNRESTRICTED_COMMAND')
        return dict(result='NON_RPC_COMMAND_REFUSED')
    if action == 'qualify-peer':
        response = call('qualify', None)
        store('qualification.json', response)
        return dict(result=response['body']['result']['result'])
    if action == 'close-peer':
        value = rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1))
        client = Peer(read('peer.json'))
        envelope = client.request('close-receiver', value, read('qualification.json')['body']['identity']['boot_id'])
        store('closing-request.json', envelope)
        store('client.pid', str(os.getpid()).encode())
        return client.exchange(envelope)
    if action == 'readback-peer':
        original = read('closing-request.json')
        answer = call('result', original['body']['id'])
        result = answer['body']['result']
        rpc.require(result['state'] == 'COMPLETED' and result['original_sha256'] ==
                    rpc.digest(rpc.canonical(original['body'])), 'FIXTURE_COMPLETION_READBACK')
        verified = rpc.verified(result['response'], read('peer.json')['receipt_public'])
        rpc.require(verified['result']['result'] == 'ADMISSION_CLOSED' and
                    verified['result']['activation_permitted'] is False, 'FIXTURE_NATIVE_RESULT')
        return dict(result='NATIVE_CLOSURE_READBACK', request_id=original['body']['id'])
    if action == 'duplicate-peer':
        original = read('closing-request.json')
        result = call('result', original['body']['id'])['body']['result']['response']
        original_id = original['body']['id']
        previous = ROOT/'outbound/records/publications/rpc'/original_id
        previous.rename(ROOT/('retained-'+original_id))
        response = Peer(read('peer.json')).exchange(original)
        rpc.require(response == result, 'FIXTURE_DUPLICATE_RESPONSE')
        return dict(result='CACHED_WITHOUT_NATIVE_REEXECUTION')
    raise ValueError('FIXTURE_ACTION')


def main():
    action = sys.argv[1]
    if action == 'setup':
        result = setup(sys.argv[2])
    elif action == 'receiver':
        result = receiver(rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1)))
    elif action == 'peer':
        result = peer(rpc.document(sys.stdin.buffer.read(rpc.LIMIT+1)), sys.argv[2])
    elif action in ('qualify', 'authorize', 'close', 'observe'):
        result = handler(action)
    elif action == 'interrupt-client':
        os.kill(int((ROOT/'client.pid').read_text()), signal.SIGKILL)
        result = dict(result='EXACT_FIXTURE_CLIENT_KILLED')
    elif action == 'late-native':
        native = store('never-enter.py', b'raise RuntimeError("OLD_NATIVE_EXECUTED")\n')
        descriptor = os.open(native['path'], os.O_RDONLY)
        try:
            policy = pin(ROOT/'policy.json')
            try:
                capture_receiver.run(Gate(ROOT/'old-receiver'),
                    (descriptor, native['path'], 'script', (), [], None),
                    policy=Path(policy['path']), policy_sha256=policy['sha256'])
            except Busy as error:
                rpc.require(str(error) == 'CAPTURE_RECEIVER_GENERATION_CLOSED', 'FIXTURE_WRONG_REFUSAL')
                result = dict(result='OLD_NATIVE_REFUSED_BEFORE_EXECUTION')
            else:
                raise ValueError('FIXTURE_OLD_RECEIVER_REOPENED')
        finally:
            os.close(descriptor)
    else:
        result = client(action)
    sys.stdout.buffer.write(rpc.canonical(result))


if __name__ == '__main__':
    main()
