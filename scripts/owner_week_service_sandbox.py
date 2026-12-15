"""One-shot, air-gapped KVM service qualification; never a production backend.

The immutable continuity runtime and socket renderer are reused. Test authority is
generated inside the networkless runner. Native consumer acceptance is deliberately
separate from transport qualification: a fixture response is not a service receipt.
"""

import argparse
import base64
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import shutil
import signal
import socket
import stat
import struct
import subprocess
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core
from scripts import mesh_kernel_resources as resources
from scripts.owner_week_sandbox_errors import GuestRefusal
from scripts.test_mesh_host_rpc_kernel import Guest as KernelGuest, command


SOURCE = Path(__file__).resolve().parents[1]
BASE_IMAGE = 'fc-host-rpc-kernel-base:20261210'
RUNNER_IMAGE = 'fc-owner-week-qemu:2b1-r1'
MIN_DISK_BYTES = 12 * 1024**3
ROLES = ('RU', 'NL1', 'NL2')
FILES = ('scripts/owner_week_service_sandbox.py', 'scripts/owner_week_successor.py',
         'scripts/owner_week_sandbox_errors.py',
         'scripts/owner_week_login_sandbox.py',
         'scripts/owner_week_timer_sandbox.py', 'scripts/owner_week_preflight.py',
         'scripts/owner_week_timer_observer.py',
         'scripts/owner_week_load_sandbox.py',
         'scripts/owner_week_root_sandbox.py',
         'scripts/owner_week_http_sandbox.py',
         'scripts/owner_week_http_lifecycle_sandbox.py',
         'scripts/owner_week_combined_sandbox.py',
         'scripts/owner_week_combined_runtime.py',
         'scripts/mesh_kernel_resources.py', 'scripts/test_mesh_host_rpc_kernel.py')
GATEWAYS = {'nl1': '185.10.158.212', 'nl2': '185.10.158.196'}
TRANSPORT_STAGES = ('STAGE_NEW_ROUTE', 'VERIFY_NEW_ROUTE')
LINKS = {
    'RU': (('nl1', '52:54:00:87:01:01', '10.87.1.1', GATEWAYS['nl1'], 'listen=:23456'),
           ('nl2', '52:54:00:87:02:01', '10.87.2.1', GATEWAYS['nl2'], 'listen=:23457')),
    'NL1': (('ru', '52:54:00:87:01:02', GATEWAYS['nl1'], '10.87.1.1', 'connect=127.0.0.1:23456'),),
    'NL2': (('ru', '52:54:00:87:02:02', GATEWAYS['nl2'], '10.87.2.1', 'connect=127.0.0.1:23457'),),
}
NATIVE_LINKS = {
    'RU': (('nl1', '52:54:00:87:01:01', '185.251.89.19', GATEWAYS['nl1'], 'listen=:23456'),
           ('nl2', '52:54:00:87:02:01', '185.251.89.19', GATEWAYS['nl2'], 'listen=:23457')),
    'NL1': (('ru', '52:54:00:87:01:02', GATEWAYS['nl1'], '185.251.89.19', 'connect=127.0.0.1:23456'),),
    'NL2': (('ru', '52:54:00:87:02:02', GATEWAYS['nl2'], '185.251.89.19', 'connect=127.0.0.1:23457'),),
}
ETHERNET_TYPE = 0x88B5
ETHERNET_SOCKETS = {}
CAPTURES = {'RU-nl1.pcap', 'RU-nl2.pcap', 'NL1-ru.pcap', 'NL2-ru.pcap'}
INCOMPLETE_CAPTURE = frozenset(('FOUR_CAPTURES_REQUIRED', 'PCAP_FILE', 'PCAP_FORMAT', 'PCAP_HEADER',
    'PCAP_ETHERNET_REQUIRED', 'PCAP_RECORD', 'PCAP_PACKET_LIMIT', 'PCAP_TRUNCATED', 'PCAP_TCP_HEADER',
    'PCAP_WINDOW_BOUNDARY', 'PCAP_CAPTURE_LENGTH', 'PCAP_CAPTURE_WINDOW_REQUIRED',
    'PCAP_SUMMARY_TRUNCATED', 'PCAP_ETHERNET_INCOMPLETE', 'PCAP_QUALIFICATION_INTERVAL'))


class Guest(KernelGuest):
    def request(self, action, _timeout=45, **fields):
        request_id = uuid.uuid4().hex
        if self.channel is None:
            self.channel = socket.socket(socket.AF_UNIX)
            self.channel.settimeout(_timeout)
            self.channel.connect(str(self.socket))
        deadline = time.monotonic() + _timeout
        self.channel.settimeout(_timeout)
        self.channel.sendall(json.dumps(dict(action=action, request_id=request_id, **fields)).encode() + b'\n')
        pending = getattr(self, '_pending', b'')
        try:
            while True:
                while b'\n' not in pending:
                    require(len(pending) < 2 * 1024**2, 'CONTROL_RESPONSE_LIMIT')
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError('CONTROL_RESPONSE_TIMEOUT')
                    self.channel.settimeout(remaining)
                    received = self.channel.recv(4096)
                    require(bool(received), 'CONTROL_EOF')
                    pending += received
                raw, pending = pending.split(b'\n', 1)
                answer = json.loads(raw)
                if answer.get('request_id') != request_id:
                    require(answer.get('request_id') in getattr(self, '_expired', set()), 'CONTROL_RESPONSE_ID')
                    continue
                require(answer.get('action') == action, 'CONTROL_RESPONSE_ACTION')
                if not answer['ok']:
                    raise GuestRefusal(str(answer))
                return answer['result']
        except TimeoutError:
            self._expired = getattr(self, '_expired', set()) | {request_id}
            raise
        finally:
            self._pending = pending

    def disconnect(self):
        super().disconnect()
        self._pending = b''


def ethernet_frame(source, destination, nonce, sequence):
    require(re.fullmatch('[0-9a-f]{32}', nonce) is not None, 'ETHERNET_NONCE')
    return (bytes.fromhex(destination.replace(':', '')) + bytes.fromhex(source.replace(':', '')) +
            ETHERNET_TYPE.to_bytes(2, 'big') + ('FC-L2|' + nonce + '|' + str(sequence)).encode()).ljust(60, b'\0')


def ethernet_peers(role):
    return {entry[1]: LINKS[entry[0].upper()][0][1] if role == 'RU' else
            LINKS['RU'][0 if role == 'NL1' else 1][1] for entry in LINKS[role]}


def guest_ethernet(action, nonce):
    role = guest_boundary()
    readback = network_readback()
    peers = ethernet_peers(role)
    if action == 'ethernet-arm':
        require(not ETHERNET_SOCKETS, 'ETHERNET_ALREADY_ARMED')
        for selected in readback['selected'].values():
            channel = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETHERNET_TYPE))
            channel.bind((selected['interface'], ETHERNET_TYPE))
            channel.settimeout(.1)
            ETHERNET_SOCKETS[selected['mac']] = (nonce, channel)
        return dict(role=role, armed=True, network=readback)
    records = {}
    try:
        require(set(ETHERNET_SOCKETS) == set(peers), 'ETHERNET_NOT_ARMED')
        for mac, peer in peers.items():
            active_nonce, channel = ETHERNET_SOCKETS[mac]
            require(active_nonce == nonce, 'ETHERNET_NONCE_BINDING')
            expected = [ethernet_frame(peer, mac, nonce, sequence) for sequence in range(3)]
            if action == 'ethernet-send':
                frames = [ethernet_frame(mac, peer, nonce, sequence) for sequence in range(3)]
                lengths = [channel.send(frame) for frame in frames]
                require(lengths == [len(frame) for frame in frames], 'ETHERNET_SHORT_SEND')
            else:
                frames = []
                deadline = time.monotonic() + 2
                while len(frames) < 3 and time.monotonic() < deadline:
                    try:
                        frame, address = channel.recvfrom(2048)
                    except TimeoutError:
                        continue
                    if address[2] == socket.PACKET_OUTGOING:
                        continue
                    require(frame in expected and frame not in frames, 'ETHERNET_FRAME_BINDING')
                    frames.append(frame)
            records[mac] = dict(peer=peer, count=len(frames), hashes=[core.digest(frame) for frame in frames])
        return dict(role=role, records=records, network=readback)
    finally:
        if action == 'ethernet-receive':
            for unused_nonce, channel in ETHERNET_SOCKETS.values():
                channel.close()
            ETHERNET_SOCKETS.clear()


def qualify_ethernet(guests, root):
    nonce = uuid.uuid4().hex
    result = dict(nonce=nonce, started=time.time(), status='UNKNOWN')
    try:
        result['capture_start'] = capture_observation(capture_snapshot, root)
        result['armed'] = {role: guest.request('ethernet-arm', nonce=nonce) for role, guest in guests.items()}
        result['sent'] = {role: guest.request('ethernet-send', nonce=nonce) for role, guest in guests.items()}
        result['received'] = {role: guest.request('ethernet-receive', nonce=nonce) for role, guest in guests.items()}
        result['capture_end'] = capture_observation(capture_snapshot, root)
        for role, receipt in result['received'].items():
            for mac, record in receipt['records'].items():
                peer_role = next(other for other in ROLES if record['peer'] in ethernet_peers(other))
                sent = result['sent'][peer_role]['records'][record['peer']]
                require(record['count'] == sent['count'] == 3 and record['hashes'] == sent['hashes'],
                        'ETHERNET_DELIVERY:' + peer_role + '->' + role)
        result['status'] = 'PASS'
        return result
    finally:
        result['finished'] = time.time()
        save(root / 'ethernet.json', result)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def activate_native_topology(specification):
    global LINKS
    require(specification['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and
            specification['production_credentials'] == [] and
            re.fullmatch(r'preview-sandbox-[a-f0-9]{16}', specification['fixture_operation']),
            'NATIVE_TOPOLOGY_SCOPE')
    require(not run(['ip', 'route', 'show', 'default']).stdout.strip(), 'NATIVE_TOPOLOGY_DEFAULT_ROUTE')
    LINKS = NATIVE_LINKS
    return LINKS


def save(path, value, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    require(mode in (0o600, 0o644), 'RECEIPT_MODE')
    raw = core.canonical(value)
    temporary = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
    descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as output:
            output.write(raw)
            output.flush()
            os.fchmod(output.fileno(), mode)
            os.fsync(output.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def fixture_spec(generation, overrides):
    require(generation['simulation_only'] is True and generation['production_apply_allowed'] is False,
            'PREVIEW_REQUIRED_NOT_PRODUCTION')
    require(generation['expires_at'] - generation['created_at'] == core.WEEK, 'EXACT_WEEK_WINDOW')
    require(generation['forward_expires_at'] == generation['expires_at'] - 1, 'FORWARD_DEADLINE')
    runtime = base64.b64decode(generation['runtime']['source_b64'], validate=True)
    require(core.digest(runtime) == generation['runtime']['sha256'], 'RUNTIME_HASH')
    components = core.render_components(generation)
    selected = {name: entry for name, entry in components.items()
                if entry.get('scope') == 'RU' and
                (entry['path'].startswith('/run/systemd/system/') or
                 entry['path'].startswith(generation['paths']['guard_package'] + '/'))}
    return copy.deepcopy(dict(schema='fc-owner-kvm-test-spec-v1', operation=generation['operation'],
        source_preview_sha256=core.digest(core.canonical(generation)),
        production_apply_allowed=False, authority='GENERATE_TEST_KEYS_INSIDE_NETWORKLESS_RUNNER',
        issued_at=generation['created_at'], expires_at=generation['expires_at'],
        forward_expires_at=generation['forward_expires_at'], paths=generation['paths'],
        ports=generation['ports'], components=selected, consumer_overrides=overrides,
        native_consumer_acceptance='NOT_RUN', runtime_sha256=generation['runtime']['sha256']))


def validate_spec(spec):
    require(spec['schema'] == 'fc-owner-kvm-test-spec-v1' and
            spec['production_apply_allowed'] is False and
            spec['authority'] == 'GENERATE_TEST_KEYS_INSIDE_NETWORKLESS_RUNNER', 'SANDBOX_SPEC')
    require(spec['operation'].startswith('preview-sandbox-'), 'SANDBOX_OPERATION')
    require(spec['expires_at'] - spec['issued_at'] == core.WEEK and
            spec['forward_expires_at'] == spec['expires_at'] - 1, 'EXACT_WEEK_WINDOW')
    require(set(spec['ports']) == set(GATEWAYS) and len(set(spec['ports'].values())) == 2 and
            all(type(port) is int and 1024 < port < 65536 for port in spec['ports'].values()), 'PORT_BINDING')
    require(spec['paths'] == core.paths_for(spec['operation'], spec['runtime_sha256']), 'GENERATION_PATH_BINDING')
    for entry in spec['components'].values():
        require(core.digest(base64.b64decode(entry['bytes_b64'], validate=True)) == entry['sha256'], 'COMPONENT_HASH')
        require(entry['path'].startswith(('/run/systemd/system/fc-mesh-preview-sandbox-',
                    spec['paths']['guard_package'] + '/')), 'COMPONENT_SCOPE')
        require('..' not in Path(entry['path']).parts, 'COMPONENT_SCOPE')


def run(arguments, *, timeout=20, check=True, data=None, env=None):
    result = subprocess.run(arguments, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout, env=env)
    if check and result.returncode:
        raise RuntimeError('COMMAND_FAILED:' + Path(arguments[0]).name + ':' +
                           str(result.returncode) + ':' + result.stderr.decode(errors='replace')[-2048:])
    return result


def put(path, raw, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
    path.chmod(mode)


def binding(path):
    path = Path(path)
    metadata = path.stat()
    return dict(path=str(path), sha256=core.digest(path.read_bytes()), uid=metadata.st_uid,
                gid=metadata.st_gid, mode=stat.S_IMODE(metadata.st_mode))


def guest_boundary():
    require(os.geteuid() == 0 and Path('/proc/1/comm').read_text().strip() == 'systemd', 'SYSTEMD_PID1')
    ports = [entry for entry in Path('/sys/class/virtio-ports').glob('*')
             if (entry / 'name').is_file() and (entry / 'name').read_text().strip() == 'fc.fixture']
    require(len(ports) == 1 and Path('/dev/' + ports[0].name).exists() and
            Path('/etc/fc-owner-kvm-test').read_text().strip() == 'NO_PRODUCTION_AUTHORITY', 'KVM_BOUNDARY')
    require(not run(['ip', 'route', 'show', 'default']).stdout.strip(), 'DEFAULT_ROUTE_FORBIDDEN')
    return Path('/etc/fc-fixture-role').read_text().strip()


def network_interfaces(role, links, *, http_consumer=False):
    require(role in LINKS, 'NETWORK_ROLE')
    interfaces = [entry for entry in links if entry.get('ifname') != 'lo']
    require(all(isinstance(entry.get('ifname'), str) and entry['ifname'] for entry in interfaces), 'NETWORK_INTERFACE_NAME')
    require(len({entry['ifname'] for entry in interfaces}) == len(interfaces), 'NETWORK_INTERFACE_DUPLICATE')
    physical = []
    for entry in interfaces:
        if entry['ifname'] == 'fcopen31':
            info = entry.get('linkinfo', {})
            require(http_consumer and role in ('NL1', 'NL2') and entry.get('link_type') == 'none'
                    and info.get('info_kind') == 'tun' and info.get('info_data', {}).get('type') == 'tun',
                    'NETWORK_HTTP_TUN_CONTRACT')
        else:
            require(entry.get('link_type') == 'ether', 'NETWORK_ETHERNET_TYPE')
            require(isinstance(entry.get('address'), str) and re.fullmatch(
                r'[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}', entry['address']) is not None, 'NETWORK_ETHERNET_MAC')
            physical.append(entry)
    addresses = [entry['address'].lower() for entry in physical]
    require(len(set(addresses)) == len(addresses), 'NETWORK_MAC_DUPLICATE')
    require(set(addresses) == {entry[1] for entry in LINKS[role]}, 'NETWORK_MAC_SET')
    return {entry['address'].lower(): entry['ifname'] for entry in physical}


def network_readback():
    role = guest_boundary()
    links = json.loads(run(['ip', '-details', '-j', 'address', 'show']).stdout)
    mapping = network_interfaces(role, links, http_consumer=Path('/opt/fc-test/http.json').is_file())
    routes = json.loads(run(['ip', '-j', 'route', 'show']).stdout)
    require(not run(['ip', '-6', 'route', 'show', 'default']).stdout.strip(), 'IPV6_DEFAULT_ROUTE')
    require({entry['dst'].removesuffix('/32') for entry in routes} ==
            {entry[3] for entry in LINKS[role]}, 'UNEXPECTED_ROUTE')
    selected = {}
    for link, mac, address, peer, transport in LINKS[role]:
        interface = mapping[mac]
        actual = next(entry for entry in links if entry['ifname'] == interface)
        require('UP' in actual['flags'] and 'LOWER_UP' in actual['flags'], 'NETWORK_LINK_DOWN')
        require([(entry['local'], entry['prefixlen']) for entry in actual['addr_info']
                 if entry['family'] == 'inet'] == [(address, 32)], 'NETWORK_ADDRESS_BINDING')
        route = json.loads(run(['ip', '-j', 'route', 'get', peer]).stdout)
        require(len(route) == 1 and route[0]['dev'] == interface and
                route[0].get('prefsrc', route[0].get('src')) == address and
                not route[0].get('gateway'), 'NETWORK_SOURCE_ROUTE_BINDING')
        selected[link] = dict(mac=mac, interface=interface, address=address, peer=peer,
                              qemu_link=transport, route=route)
    return dict(role=role, at=time.time(), monotonic=time.monotonic(), links=links,
                routes=routes, selected=selected, default_route=False)


def guest_setup():
    role = guest_boundary()
    if Path('/opt/fc-test/native-executor.json').is_file():
        activate_native_topology(json.loads(Path('/opt/fc-test/native-executor.json').read_bytes()))
    mapping = network_interfaces(role, json.loads(run(['ip', '-details', '-j', 'link', 'show']).stdout))
    run(['ip', 'link', 'set', 'lo', 'up'])
    for link, mac, address, peer, transport in LINKS[role]:
        interface = mapping[mac]
        run(['ip', 'link', 'set', interface, 'up'])
        run(['ip', 'addr', 'add', address + '/32', 'dev', interface])
        run(['ip', 'route', 'add', peer + '/32', 'dev', interface, 'src', address])
    run(['groupadd', '-g', '982', 'fc-load'])
    run(['usermod', '-p', '*', 'root'])
    Path('/run/sshd').mkdir(exist_ok=True)
    Path('/root/.ssh').mkdir(mode=0o700, exist_ok=True)
    put('/etc/ssh/sshd_config.fc-test', 'Port 22\nListenAddress 0.0.0.0\nHostKey /opt/fc-test/host\n'
        'PidFile /run/fc-test-sshd.pid\nAuthorizedKeysFile /opt/fc-test/authorized_keys\n'
        'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n'
        'UsePAM no\nStrictModes yes\nAllowTcpForwarding remote\nGatewayPorts no\nLogLevel VERBOSE\n')
    if Path('/opt/fc-test/issuance-mode.json').exists():
        from scripts import owner_week_issuance_images as issuance_images
        put('/etc/ssh/sshd_config.fc-test', issuance_images.ssh_config(role,
            native_mode=Path('/opt/fc-test/native-executor.json').is_file()))
        save('/opt/fc-test/boot-bindings.json', issuance_images.finalize(role, boot=True))
    put('/run/systemd/system/fc-test-sshd.service', '[Service]\nExecStart=/usr/sbin/sshd -D -e -f '
        '/etc/ssh/sshd_config.fc-test\nRestart=no\n', 0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', 'fc-test-sshd.service'])
    if role == 'RU':
        put('/run/systemd/system/fc-test-agent.service', '[Service]\nExecStart=/usr/bin/ssh-agent -D '
            '-a /run/fc-test-agent.sock\nRestart=no\n', 0o644)
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'start', 'fc-test-agent.service'])
        deadline = time.monotonic() + 5
        while not Path('/run/fc-test-agent.sock').exists() and time.monotonic() < deadline:
            time.sleep(.05)
        environment = dict(os.environ, SSH_AUTH_SOCK='/run/fc-test-agent.sock')
        for generation in ('old', 'new'):
            run(['ssh-add', '/opt/fc-test/' + generation], env=environment)
            run(['ssh-add', '-T', '/opt/fc-test/' + generation + '.pub'], env=environment)
        identities = run(['ssh-add', '-L'], env=environment).stdout.splitlines()
        require(len(identities) == 2 and len(set(identities)) == 2, 'TEST_AGENT_IDENTITIES')
    return dict(role=role, pid1='systemd', default_route=False,
                sshd=run(['systemctl', 'show', 'fc-test-sshd.service', '-p', 'MainPID,InvocationID']).stdout.decode())


def forced():
    guest_boundary()
    original = os.environ.get('SSH_ORIGINAL_COMMAND', '')
    generation = sys.argv[-1]
    require(generation in ('old', 'new'), 'TEST_GRANT')
    if original == 'fixture-read-only':
        record = dict(generation=generation, node=Path('/etc/fc-fixture-role').read_text().strip(),
                      action='fixture-read-only', connection=os.environ.get('SSH_CONNECTION'), at=time.time())
        with Path('/opt/fc-test/requests.jsonl').open('a') as output:
            output.write(json.dumps(record) + '\n')
        print(json.dumps(record))
        return
    import shlex
    arguments = shlex.split(original)
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    expected = ['exec', '/usr/bin/python3.14', '-I', '-S',
                spec['paths']['guard_package'] + '/continuity_transport.py', '--config',
                spec['paths']['guard_package'] + '/watchdog.json', '--sha256']
    require(arguments[:8] == expected and len(arguments) == 11 and arguments[9] == '--token', 'FORCED_COMMAND')
    watchdog = Path(expected[6])
    require(arguments[8] == core.digest(watchdog.read_bytes()), 'WATCHDOG_BINDING')
    session_path = '/opt/fc-test/' + generation + '.forward-session.json'
    if generation == 'new' and Path('/opt/fc-test/login-recovery.json').exists():
        session_path = '/opt/fc-test/login-forward-' + str(os.getpid()) + '-' + str(process_start(os.getpid())) + '.json'
    save(session_path, dict(
        generation=generation, operation=spec['operation'], pid=os.getpid(), parent=os.getppid(),
        ancestors=ancestors(os.getppid()),
        connection=os.environ['SSH_CONNECTION'], watchdog_sha256=arguments[8], at=time.time()))
    os.execv(arguments[1], arguments[1:])


def guest_stage(generation):
    require(guest_boundary() == 'RU', 'RU_ONLY_WRITER')
    require(generation in ('old', 'new'), 'GENERATION_SCOPE')
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    validate_spec(spec)
    save('/opt/fc-test/' + generation + '.intent.json', dict(stage='STAGE_NEW_ROUTE',
        operation=spec['operation'], outcome='UNKNOWN', replay='FORBIDDEN'))
    for port in spec['ports'].values():
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))
    for entry in spec['components'].values():
        require(not Path(entry['path']).exists(), 'RESOURCE_EXISTS')
        put(entry['path'], base64.b64decode(entry['bytes_b64']), entry['mode'])
    sessions = Path(spec['paths']['audit']) / 'sessions'
    sessions.mkdir(parents=True, mode=0o700)
    socket_parent = Path(next(iter(spec['paths']['sockets'].values()))).parent
    socket_parent.mkdir(exist_ok=True)
    socket_parent.chmod(0o750)
    os.chown(socket_parent, 0, 982)
    config = dict(schema=1, role='owner', issued_at=spec['issued_at'], expires_at=spec['forward_expires_at'],
        ports=[spec['ports'][node] for node in core.NODES], ssh=binding('/usr/bin/ssh'),
        key=binding('/opt/fc-test/' + generation + '.pub'), pins=binding('/opt/fc-test/known_hosts'),
        host='root@127.0.0.1', ssh_port=22, targets=[GATEWAYS[node] + ':22' for node in core.NODES],
        guard=spec['paths']['guard_package'] + '/continuity_transport.py',
        guard_config=spec['paths']['guard_package'] + '/watchdog.json',
        guard_sha256=core.digest(Path(spec['paths']['guard_package'] + '/watchdog.json').read_bytes()),
        interpreter='/usr/bin/python3.14')
    config_path = '/opt/fc-test/' + generation + '-owner.json'
    if generation == 'old' and Path('/opt/fc-test/native-executor.json').is_file():
        from scripts import owner_week_issuance_execution as issuance_execution
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'start', *spec['paths']['socket_units'].values()])
        result = issuance_execution.start_native_initial_owner(spec, config)
        save('/opt/fc-test/' + generation + '.result.json', result)
        return result
    put(config_path, core.canonical(config))
    if generation == 'new' and Path('/opt/fc-test/login-source.py').exists():
        from scripts import owner_week_login_sandbox as login
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'start', *spec['paths']['socket_units'].values()])
        return login.install(spec, config, Path('/opt/fc-test/login-source.py').read_bytes())
    put('/run/systemd/system/' + spec['paths']['owner_unit'], '[Service]\nEnvironment=SSH_AUTH_SOCK=/run/fc-test-agent.sock\n'
        'ExecStart=/usr/bin/python3.14 -I -S ' + config['guard'] + ' --config ' + config_path +
        ' --sha256 ' + core.digest(core.canonical(config)) + '\nRestart=no\n', 0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', *spec['paths']['socket_units'].values(), spec['paths']['owner_unit']])
    deadline = time.monotonic() + 8
    while not list(sessions.glob('*-attached.json')) and time.monotonic() < deadline:
        time.sleep(.1)
    require(len(list(sessions.glob('*-attached.json'))) == 1, 'WATCHDOG_NOT_ATTACHED')
    result = dict(operation=spec['operation'], attached=[json.loads(path.read_bytes())
        for path in sessions.glob('*-attached.json')], owner=run(['systemctl', 'show',
        spec['paths']['owner_unit'], '-p', 'MainPID,InvocationID,ActiveState']).stdout.decode())
    save('/opt/fc-test/' + generation + '.result.json', result)
    return result


def unit_state(name, *, allow_missing=False):
    result = run(['systemctl', 'show', name, '-p',
                  'Id,LoadState,MainPID,InvocationID,ControlGroup,ActiveState,SubState,Result,ExecMainStatus,ExecStart,Listen,Triggers,FragmentPath'],
                 check=not allow_missing)
    state = dict(line.split('=', 1) for line in result.stdout.decode().splitlines() if '=' in line)
    if allow_missing:
        state['read_returncode'] = result.returncode
    return state


def process_start(pid):
    return Path('/proc/' + str(pid) + '/stat').read_text().rsplit(')', 1)[1].split()[19]


def process_fds(pid):
    result = set()
    for path in Path('/proc/' + str(pid) + '/fd').iterdir():
        try:
            result.add(os.readlink(path))
        except FileNotFoundError:
            pass
    return result


def ancestors(pid):
    result = []
    for unused in range(4):
        if pid <= 1:
            break
        result.append(pid)
        status = Path('/proc/' + str(pid) + '/status').read_text()
        pid = int(next(line.split()[1] for line in status.splitlines() if line.startswith('PPid:')))
    return result


def route_chain(spec, node, generation):
    port = spec['ports'][node]
    socket_unit = spec['paths']['socket_units'][node]
    socket_state = unit_state(socket_unit)
    require(socket_state.get('ActiveState') == 'active' and
            spec['paths']['sockets'][node] + ' (Stream)' == socket_state.get('Listen'), 'SOCKET_EFFECTIVE_BINDING')
    service = socket_state.get('Triggers', '').split()
    require(service == [spec['paths']['proxy_units'][node]], 'SOCKET_SERVICE_BINDING')
    proxy_state = unit_state(service[0])
    expected = '127.0.0.1:' + str(port)
    require(re.findall(r'127\.0\.0\.1:[0-9]+', proxy_state.get('ExecStart', '')) == [expected],
            'PROXY_DESTINATION_BINDING')
    for name in (socket_unit, service[0]):
        entry = next((entry for entry in spec['components'].values()
                      if entry['path'] == '/run/systemd/system/' + name), None)
        require(entry is not None, 'EFFECTIVE_UNIT_BYTES')
        actual = binding(entry['path'])
        require(not Path(entry['path']).is_symlink() and actual['sha256'] == entry['sha256'] and
                actual['uid'] == actual['gid'] == 0 and actual['mode'] == entry['mode'], 'EFFECTIVE_UNIT_BYTES')
        require(unit_state(name)['FragmentPath'] == entry['path'], 'UNIT_FRAGMENT_BINDING')
    sockets = [line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:]]
    listeners = [fields for fields in sockets if fields[1] == '0100007F:' + format(port, '04X')
                 and fields[3] == '0A']
    require(len(listeners) == 1, 'LISTENER_MISSING_OR_AMBIGUOUS')
    inode = 'socket:[' + listeners[0][9] + ']'
    sessions = list((Path(spec['paths']['audit']) / 'sessions').glob('*-attached.json'))
    require(len(sessions) == 1, 'SESSION_AMBIGUOUS')
    attached = json.loads(sessions[0].read_bytes())
    require(attached['expires_at'] == spec['forward_expires_at'] and
            attached['start'] == process_start(attached['pid']) and
            inode in attached['descriptors'] and inode in process_fds(attached['pid']), 'LISTENER_SESSION_BINDING')
    forward = json.loads(Path('/opt/fc-test/' + generation + '.forward-session.json').read_bytes())
    require(forward['operation'] == spec['operation'] and forward['generation'] == generation and
            attached['pid'] in forward['ancestors'], 'FORWARD_SESSION_GENERATION')
    owner = unit_state(spec['paths']['owner_unit'])
    staged = json.loads(Path('/opt/fc-test/' + generation + '.result.json').read_bytes())
    original = dict(line.split('=', 1) for line in staged['owner'].splitlines() if '=' in line)
    require(owner['ActiveState'] == 'active' and owner['MainPID'] == original['MainPID'] and
            owner['InvocationID'] == original['InvocationID'], 'OWNER_REPLACED')
    config = json.loads(Path('/opt/fc-test/' + generation + '-owner.json').read_bytes())
    require(config['ports'] == [spec['ports'][entry] for entry in core.NODES] and
            config['targets'] == [GATEWAYS[entry] + ':22' for entry in core.NODES], 'OWNER_DESTINATION_BINDING')
    require(core.digest(core.canonical(config)) in owner['ExecStart'], 'OWNER_CONFIG_BINDING')
    require(forward['watchdog_sha256'] == config['guard_sha256'], 'OWNER_WATCHDOG_BINDING')
    connection = forward['connection'].split()
    require(connection[0] == connection[2] == '127.0.0.1', 'FORWARD_CONNECTION_SCOPE')
    established = [fields for fields in sockets if fields[1] == '0100007F:' + format(int(connection[1]), '04X')
                   and fields[2] == '0100007F:0016' and fields[3] == '01']
    require(len(established) == 1, 'OWNER_SSH_CONNECTION')
    descendants = Path('/proc/' + owner['MainPID'] + '/task/' + owner['MainPID'] + '/children').read_text().split()
    clients = [pid for pid in descendants if 'socket:[' + established[0][9] + ']' in process_fds(pid)]
    require(len(clients) == 1, 'OWNER_SSH_PID_BINDING')
    command_line = Path('/proc/' + clients[0] + '/cmdline').read_bytes().split(b'\0')
    for selected in core.NODES:
        require(('127.0.0.1:' + str(spec['ports'][selected]) + ':' + GATEWAYS[selected] + ':22').encode()
                in command_line, 'LIVE_OWNER_DESTINATION_BINDING')
    return dict(socket=socket_state, proxy=proxy_state, port=port, listener_inode=listeners[0][9],
                session=attached, owner=owner, forward=forward, gateway=node,
                owner_client=dict(pid=int(clients[0]), starttime=process_start(clients[0])))


def guest_verify(generation, *, wrong_key=False):
    require(guest_boundary() == 'RU', 'RU_ONLY_WRITER')
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    result = {}
    for node in core.NODES:
        chain = route_chain(spec, node, generation)
        require(len(list(Path('/opt/fc-test').glob('route-check-*.json'))) < 32, 'ROUTE_EVIDENCE_LIMIT')
        save('/opt/fc-test/route-check-' + generation + '-' + node + '-' + str(time.monotonic_ns()) + '.json', chain)
        path = spec['paths']['sockets'][node]
        metadata = Path(path).lstat()
        require(stat.S_ISSOCK(metadata.st_mode) and metadata.st_uid == 0 and metadata.st_gid == 982 and
                stat.S_IMODE(metadata.st_mode) == 0o660 and metadata.st_nlink == 1, 'SOCKET_OWNERSHIP')
        key = '/opt/fc-test/' + ('wrong' if wrong_key else generation)
        proxy = '/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_service_sandbox.py --proxy ' + path
        started = time.monotonic()
        diagnostic_event('ssh', 'start', generation=generation, node=node, wrong_key=wrong_key)
        response = run(['ssh', '-F', '/dev/null', '-i', key, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile=/opt/fc-test/known_hosts',
            '-o', 'ConnectTimeout=3', '-o', 'ConnectionAttempts=1', '-o', 'ProxyCommand=' + proxy,
            'root@' + GATEWAYS[node], 'fixture-read-only'], check=False,
            env=dict(os.environ, SSH_AUTH_SOCK='/run/fc-test-agent.sock'))
        category = ('banner_timeout' if b'banner exchange' in response.stderr else
                    'authentication_denied' if b'Permission denied' in response.stderr else
                    'ok' if response.returncode == 0 else 'ssh_failure')
        diagnostic_event('ssh', 'end', generation=generation, node=node, exit_code=response.returncode,
                         duration=time.monotonic() - started, category=category)
        if wrong_key:
            require(response.returncode == 255 and b'Permission denied' in response.stderr, 'WRONG_KEY_ACCEPTED')
            result[node] = dict(rejected=True)
        else:
            require(response.returncode == 0, 'SSH_FAILED:' + node + ':' + category)
            readback = json.loads(response.stdout)
            require(readback['node'] == node.upper() and readback['generation'] == generation and
                    readback['action'] == 'fixture-read-only', 'ROUTE_BINDING')
            result[node] = readback
            activated = route_chain(spec, node, generation)
            require(activated['proxy']['ActiveState'] == 'active' and
                    int(activated['proxy']['MainPID']) > 1 and activated['proxy']['InvocationID'], 'PROXY_NOT_ACTIVATED')
            require(chain['owner'] == activated['owner'] and chain['session'] == activated['session'], 'ROUTE_CHANGED')
            result[node]['chain'] = activated
    return result


def diagnostic_event(component, stage, **fields):
    path = Path('/opt/fc-test/trace-' + component + '-' + str(os.getpid()) + '.jsonl')
    if path.exists() and path.stat().st_size >= 32768:
        return
    record = dict(component=component, stage=stage, at=time.time(), monotonic=time.monotonic(), **fields)
    descriptor = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'ab') as output:
        output.write(core.canonical(record) + b'\n')


def proxy(path):
    import select
    require(path.startswith('/run/fc-mesh-owner-control-20261202/') and 'preview-sandbox-' in path, 'PROXY_SCOPE')
    guest_boundary()
    totals = dict(client_to_socket=0, socket_to_client=0)
    events = 0
    def observe(stage, **fields):
        nonlocal events
        if events < 64 or stage in ('end', 'signal', 'error'):
            diagnostic_event('proxy', stage, socket=path, totals=dict(totals), **fields)
        events += 1
    def interrupted(number, frame):
        observe('signal', number=number)
        raise SystemExit(128 + number)
    for number in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(number, interrupted)
    with socket.socket(socket.AF_UNIX) as channel:
        try:
            observe('connect_start')
            channel.connect(path)
            observe('connect_complete')
            while True:
                ready, unused_write, unused_error = select.select([0, channel], [], [], 10)
                require(ready, 'PROXY_TIMEOUT')
                for source in ready:
                    direction = 'client_to_socket' if source == 0 else 'socket_to_client'
                    chunk = os.read(0, 65536) if source == 0 else channel.recv(65536)
                    observe('read', direction=direction, count=len(chunk), eof=not chunk)
                    if not chunk:
                        return
                    if source == 0:
                        channel.sendall(chunk)
                    else:
                        sys.stdout.buffer.write(chunk)
                        sys.stdout.buffer.flush()
                    totals[direction] += len(chunk)
                    observe('write', direction=direction, count=len(chunk))
        except OSError as error:
            observe('error', errno=error.errno)
            raise
        finally:
            observe('end', dropped_events=max(0, events - 64))


def banner_diagnostics(generation='old'):
    require(guest_boundary() == 'RU', 'RU_ONLY_DIAGNOSTICS')
    require(Path('/opt/fc-test/first-failure-RU.json').exists(), 'FIRST_FAILURE_REQUIRED')
    save('/opt/fc-test/banner-diagnostics.intent.json', dict(at=time.time(), replay='FORBIDDEN'))
    require(generation in ('old', 'new'), 'GENERATION_BINDING')
    spec = json.loads(Path('/opt/fc-test/' + generation + '.json').read_bytes())
    results = {}
    for node in core.NODES:
        results[node] = {}
        for boundary, family, destination in (
            ('direct_nl', socket.AF_INET, (GATEWAYS[node], 22)),
            ('forward_listener', socket.AF_INET, ('127.0.0.1', spec['ports'][node])),
            ('unix_proxy', socket.AF_UNIX, spec['paths']['sockets'][node])):
            started = time.monotonic()
            record = dict(at=time.time(), diagnostic_only=True, authenticated=False, sent_bytes=0)
            with socket.socket(family) as channel:
                channel.settimeout(3)
                try:
                    channel.connect(destination)
                    record['connected_at'] = time.monotonic() - started
                    received = channel.recv(255)
                    record.update(received_bytes=len(received), ssh_identification=received.startswith(b'SSH-'),
                                  eof=not received)
                except OSError as error:
                    record.update(category=type(error).__name__, errno=error.errno)
            record['duration'] = time.monotonic() - started
            results[node][boundary] = record
    save('/opt/fc-test/banner-diagnostics.result.json', results)
    return results


def negative_routes():
    require(guest_boundary() == 'RU', 'RU_ONLY_WRITER')
    spec = json.loads(Path('/opt/fc-test/new.json').read_bytes())
    old = json.loads(Path('/opt/fc-test/old.json').read_bytes())
    result = dict(wrong_key=guest_verify('new', wrong_key=True))
    node = 'nl1'
    service = unit_state(spec['paths']['socket_units'][node])['Triggers']
    path = Path('/run/systemd/system/' + service)
    original = path.read_bytes()
    destination = b'127.0.0.1:' + str(spec['ports'][node]).encode()
    require(destination in original, 'NEGATIVE_FIXTURE_DESTINATION')
    for case, port in (('old_forwarding', old['ports'][node]), ('swapped_gateway', spec['ports']['nl2']),
                       ('wrong_port', 53999)):
        try:
            put(path, original.replace(destination, b'127.0.0.1:' + str(port).encode()), 0o644)
            run(['systemctl', 'daemon-reload'])
            try:
                guest_verify('new')
            except ValueError as error:
                require(str(error) == 'PROXY_DESTINATION_BINDING', 'UNEXPECTED_NEGATIVE_FAILURE')
                result[case] = dict(rejected=True, reason=str(error), no_ssh_dispatched=True)
            else:
                raise ValueError('FALSE_POSITIVE_ROUTE')
        finally:
            put(path, original, 0o644)
            run(['systemctl', 'daemon-reload'])
    guest_verify('new')
    run(['systemctl', 'stop', spec['paths']['owner_unit']])
    deadline = time.monotonic() + 5
    while any(('0100007F:' + format(port, '04X')) in Path('/proc/net/tcp').read_text()
              for port in spec['ports'].values()) and time.monotonic() < deadline:
        time.sleep(.1)
    try:
        guest_verify('new')
    except ValueError as error:
        require(str(error) == 'LISTENER_MISSING_OR_AMBIGUOUS', 'UNEXPECTED_NEGATIVE_FAILURE')
        result['missing_listener'] = dict(rejected=True, reason=str(error), no_ssh_dispatched=True)
    else:
        raise ValueError('MISSING_LISTENER_ACCEPTED')
    return result


def control_device(*, root=Path('/sys/class/virtio-ports'), timeout=15):
    run(['/usr/sbin/modprobe', 'virtio_console'], timeout=5)
    deadline = time.monotonic() + timeout
    while True:
        ports = [entry for entry in root.glob('*')
                 if (entry / 'name').is_file() and (entry / 'name').read_text().strip() == 'fc.fixture']
        require(len(ports) <= 1, 'CONTROL_DEVICE_AMBIGUOUS')
        if ports and Path('/dev/' + ports[0].name).exists():
            return Path('/dev/' + ports[0].name)
        require(time.monotonic() < deadline, 'CONTROL_DEVICE_TIMEOUT')
        time.sleep(.1)


def guest_diagnostics():
    role = guest_boundary()
    units = ['fc-test-sshd.service', 'fc-test-agent.service', 'fc-kernel-fixture.service']
    for generation in ('old', 'new'):
        path = Path('/opt/fc-test/' + generation + '.json')
        if not path.exists() and Path('/opt/fc-test/issuance-mode.json').exists() and role != 'RU':
            continue
        spec = json.loads(path.read_bytes())
        units += [spec['paths']['owner_unit'], *spec['paths']['socket_units'].values(),
                  *spec['paths']['proxy_units'].values()]
    return dict(role=role, at=time.time(), units={name: unit_state(name, allow_missing=True) for name in units},
        network={name: run(arguments, check=False).stdout.decode(errors='replace') for name, arguments in (
            ('addresses', ['ip', '-brief', 'addr']), ('routes', ['ip', 'route']),
            ('neighbors', ['ip', 'neigh']), ('unix', ['ss', '-lxnp']), ('tcp', ['ss', '-ntp']))},
        journal=run(['journalctl', '--all', '-b', '-n', '160', '--no-pager'], check=False).stdout.decode(errors='replace'),
        requests=Path('/opt/fc-test/requests.jsonl').read_text() if Path('/opt/fc-test/requests.jsonl').exists() else '',
        sockets=run(['ss', '-lntp'], check=False).stdout.decode(errors='replace'),
        intents={path.name: json.loads(path.read_bytes()) for path in Path('/opt/fc-test').glob('*.intent.json')},
        results={path.name: json.loads(path.read_bytes()) for path in Path('/opt/fc-test').glob('*.result.json')},
        route_checks={path.name: json.loads(path.read_bytes()) for path in Path('/opt/fc-test').glob('route-check-*.json')},
        traces={path.name: path.read_text()[:33792] for path in Path('/opt/fc-test').glob('trace-*.jsonl')},
        first_failures={path.name: json.loads(path.read_bytes()) for path in Path('/opt/fc-test').glob('first-failure-*.json')})


def guest_agent():
    os.umask(0o077)
    with open(control_device(), 'r+b', buffering=0) as channel:
        idle_deadline = time.monotonic() + 120
        while True:
            raw = channel.readline(2 * 1024**2)
            if not raw:
                require(time.monotonic() < idle_deadline, 'CONTROL_INITIAL_EOF_TIMEOUT')
                time.sleep(.1)
                continue
            idle_deadline = time.monotonic() + 120
            try:
                request = json.loads(raw)
                action = request['action']
                if Path('/opt/fc-test/issuance-mode.json').exists():
                    require(not action.startswith(('root-', 'timer-', 'combined-', 'load-', 'http-', 'life-')),
                            'ISSUANCE_LEGACY_CONSUMER_FORBIDDEN')
                if Path('/opt/fc-test/combined.json').exists() and guest_boundary() == 'RU':
                    require(action not in ('root-qualify', 'load-qualify', 'http-qualify', 'http-next', 'http-close')
                        and (not action.startswith('life-') or action == 'life-readback'), 'COMBINED_USE_ADMISSION_GATE')
                if action == 'hello':
                    result = dict(role=guest_boundary())
                elif action == 'setup':
                    result = guest_setup()
                elif action.startswith('issuance-'):
                    from scripts import owner_week_issuance_execution as issuance_execution
                    result = issuance_execution.guest_action(action, request)
                elif action == 'stage':
                    result = guest_stage(request['generation'])
                elif action == 'verify':
                    result = guest_verify(request['generation'], wrong_key=request.get('wrong_key', False))
                elif action == 'negative-routes':
                    result = negative_routes()
                elif action.startswith('login-'):
                    from scripts import owner_week_login_sandbox as login
                    result = login.guest_action(action, request)
                elif action.startswith('combined-'):
                    from scripts import owner_week_combined_runtime as combined_runtime
                    result = combined_runtime.guest_action(action, request)
                elif action in ('load-snapshot', 'load-qualify', 'load-records'):
                    from scripts import owner_week_load_sandbox as native_load
                    if action == 'load-snapshot':
                        result = native_load.snapshot()
                    elif action == 'load-qualify':
                        result = native_load.qualify()
                    else:
                        path = Path('/opt/fc-test/load-requests.jsonl')
                        result = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
                elif action in ('root-setup', 'root-readback', 'root-qualify', 'root-records'):
                    from scripts import owner_week_root_sandbox as native_root
                    if action == 'root-setup':
                        result = native_root.gateway_setup()
                    elif action == 'root-readback':
                        result = native_root.readback()
                    elif action == 'root-qualify':
                        result = native_root.qualify(request['consumer'])
                    else:
                        path = Path(native_root.RECEIVER + '/requests.jsonl')
                        result = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
                elif action.startswith('life-'):
                    from scripts import owner_week_http_lifecycle_sandbox as lifecycle
                    result = lifecycle.guest_action(action, request)
                elif action.startswith('timer-'):
                    from scripts import owner_week_timer_sandbox as timers
                    result = timers.guest_action(action, request)
                elif action in ('http-setup', 'http-readback', 'http-qualify', 'http-next', 'http-close'):
                    from scripts import owner_week_http_sandbox as native_http
                    result = {'http-setup': native_http.gateway_setup, 'http-readback': native_http.gateway_readback,
                              'http-qualify': native_http.qualify, 'http-next': native_http.qualification_next,
                              'http-close': native_http.qualification_close}[action]()
                elif action == 'diagnostics':
                    result = guest_diagnostics()
                elif action == 'network-readback':
                    result = network_readback()
                elif action in ('ethernet-arm', 'ethernet-send', 'ethernet-receive'):
                    result = guest_ethernet(action, request['nonce'])
                elif action == 'parallel-verify':
                    with ThreadPoolExecutor(max_workers=2) as workers:
                        futures = {generation: workers.submit(guest_verify, generation) for generation in ('old', 'new')}
                        result = {generation: future.result() for generation, future in futures.items()}
                elif action == 'banner-diagnostics':
                    result = banner_diagnostics(request.get('generation', 'old'))
                elif action == 'flush':
                    os.sync()
                    result = dict(flushed=True)
                elif action == 'poweroff':
                    guest_boundary()
                    os.sync()
                    result = dict(accepted=True, mechanism='systemd-poweroff')
                else:
                    raise ValueError('ACTION_NOT_ALLOWED')
                response = dict(ok=True, result=result)
            except Exception as error:
                response = dict(ok=False, error_type=type(error).__name__, reason=str(error)[:4096])
                path = Path('/opt/fc-test/first-failure-' + Path('/etc/fc-fixture-role').read_text().strip() + '.json')
                if not path.exists():
                    save(path, dict(response, at=time.time(), stage=request.get('action'),
                                    generation=request.get('generation')))
            response.update(request_id=request.get('request_id'), action=request.get('action'))
            write_response(channel, json.dumps(response).encode() + b'\n', idle_deadline)
            if request.get('action') == 'poweroff' and response['ok']:
                run(['systemctl', '--no-block', 'poweroff'])


def write_response(channel, raw, deadline):
    require(len(raw) <= 2 * 1024**2, 'CONTROL_RESPONSE_LIMIT')
    remaining = memoryview(raw)
    while remaining:
        require(time.monotonic() < deadline, 'CONTROL_RESPONSE_DEADLINE')
        written = channel.write(remaining[:4096])
        require(type(written) is int and 0 < written <= min(4096, len(remaining)), 'CONTROL_SHORT_WRITE_CLOSED')
        remaining = remaining[written:]


def prepare_images(root, *, build_disks=True):
    if (root / 'issuance-mode.json').exists():
        from scripts import owner_week_issuance_images as issuance_images
        issuance_images.prepare_images(root, build_disks=build_disks)
        return next((root / 'clean-base/boot').glob('vmlinuz-*')), next((root / 'clean-base/boot').glob('initrd.img-*'))
    if (root / 'combined.json').exists() and build_disks:
        marker = json.loads((root / 'combined.json').read_bytes())
        require(marker.get('mode') == 'combined-runtime' and marker.get('physical_dispatch_allowed') is True
            and (root / 'launch.intent.json').exists()
            and json.loads((root / 'launch.intent.json').read_bytes()).get('operation') == marker['operation'],
            'COMBINED_RUNTIME_NOT_QUALIFIED')
    tree = root / 'rootfs'
    tree.mkdir()
    command(['tar', '-xf', str(root / 'rootfs.tar'), '-C', str(tree)], timeout=120)
    (tree / '.dockerenv').unlink(missing_ok=True)
    (tree / 'var/lib/dbus/machine-id').unlink(missing_ok=True)
    put(tree / 'etc/fstab', '/dev/vda / ext4 defaults 0 1\n', 0o644)
    put(tree / 'etc/fc-owner-kvm-test', 'NO_PRODUCTION_AUTHORITY\n')
    for name in FILES:
        put(tree / 'opt/fc-source' / name, (SOURCE / name).read_bytes(), 0o644)
    test = tree / 'opt/fc-test'
    test.mkdir(mode=0o700, parents=True)
    for name in ('host-RU', 'host-NL1', 'host-NL2', 'old', 'new', 'wrong'):
        run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'sandbox-only', '-f', str(test / name)])
        (test / (name + '.pub')).chmod(0o600)
    if (root / 'login-source.py').exists():
        put(test / 'login-source.py', (root / 'login-source.py').read_bytes())
        put(tree / 'etc/systemd/logind.conf.d/fc-login-test.conf', '[Login]\nUserStopDelaySec=0\n', 0o644)
        for directory in (tree / 'opt', tree / 'opt/fc-source', tree / 'opt/fc-source/scripts'):
            directory.chmod(0o755)
    put(test / 'known_hosts', '\n'.join(address + ' ' + ' '.join(
        (test / ('host-' + role + '.pub')).read_text().split()[:2]) for role, address in
        (('RU', '127.0.0.1'), ('NL1', GATEWAYS['nl1']), ('NL2', GATEWAYS['nl2']))) + '\n')
    grant_lines = {}
    for generation in ('old', 'new'):
        spec = json.loads((root / (generation + '.json')).read_bytes())
        validate_spec(spec)
        put(test / (generation + '.json'), core.canonical(spec))
        grant_lines[generation] = ('restrict,command="/usr/bin/python3.14 /opt/fc-source/scripts/'
            'owner_week_service_sandbox.py --forced ' + generation + '",expiry-time="' +
            time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])) + '" ' +
            (test / (generation + '.pub')).read_text().strip())
    load_grant = None
    if (root / 'load.json').exists():
        from scripts import owner_week_load_sandbox as native_load
        load_grant = native_load.prepare_tree(tree, root)
    root_grant = None
    if (root / 'root.json').exists():
        from scripts import owner_week_root_sandbox as native_root
        root_grant = native_root.prepare_tree(tree, root)
        if (root / 'timer-mode.json').exists():
            from scripts import owner_week_combined_sandbox as combined
            combined.prepare_bindings(tree, root, 'root')
            put(test / 'timer-mode.json', (root / 'timer-mode.json').read_bytes())
    http_grant = None
    if (root / 'http.json').exists():
        from scripts import owner_week_http_sandbox as native_http
        http_grant = native_http.prepare_tree(tree, root)
    if (root / 'combined.json').exists():
        from scripts import owner_week_combined_sandbox as combined
        combined.finish_tree(tree, root)
    unit = 'fc-kernel-fixture.service'
    put(tree / 'etc/systemd/system' / unit, '[Unit]\nAfter=local-fs.target\n[Service]\n'
        'ExecStart=/usr/bin/python3.14 /opt/fc-source/scripts/owner_week_service_sandbox.py --guest\n'
        'Restart=no\nUMask=0077\n[Install]\nWantedBy=multi-user.target\n', 0o644)
    wants = tree / 'etc/systemd/system/multi-user.target.wants'
    wants.mkdir(exist_ok=True)
    (wants / unit).unlink(missing_ok=True)
    (wants / unit).symlink_to('../' + unit)
    for role in ROLES:
        put(test / 'host', (test / ('host-' + role)).read_bytes())
        grants = []
        for generation, line in grant_lines.items():
            spec = json.loads((root / (generation + '.json')).read_bytes())
            if role == 'RU':
                restrictions = ','.join('permitlisten="127.0.0.1:' + str(spec['ports'][node]) + '"'
                                        for node in core.NODES)
                line = line.replace('restrict,', 'restrict,port-forwarding,' + restrictions + ',', 1)
                line = line.replace(time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['expires_at'])),
                                    time.strftime('%Y%m%d%H%M%SZ', time.gmtime(spec['forward_expires_at'])))
            grants.append(line)
        if load_grant is not None and role in ('NL1', 'NL2'):
            grants.append(load_grant)
        if root_grant is not None and role in ('NL1', 'NL2'):
            grants.append(root_grant)
        if http_grant is not None and role in ('NL1', 'NL2'):
            grants.append(http_grant)
        put(test / 'authorized_keys', '\n'.join(grants) + '\n')
        put(tree / 'etc/fc-fixture-role', role)
        put(tree / 'etc/hostname', 'fc-owner-test-' + role.lower())
        if not build_disks:
            continue
        with (root / (role + '.img')).open('wb') as output:
            output.truncate(2 * 1024**3)
        command(['mkfs.ext4', '-q', '-F', '-d', str(tree), str(root / (role + '.img'))], timeout=120)
    return next((tree / 'boot').glob('vmlinuz-*')), next((tree / 'boot').glob('initrd.img-*'))


def packet_summary(path, *, end_offset=None, identity=None):
    events = []
    limit = 20000
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as capture:
        metadata = os.fstat(capture.fileno())
        require(stat.S_ISREG(metadata.st_mode), 'PCAP_CAPTURE_IDENTITY')
        if identity is not None:
            require((metadata.st_dev, metadata.st_ino) == (identity['device'], identity['inode']),
                    'PCAP_CAPTURE_IDENTITY')
        if end_offset is not None:
            require(type(end_offset) is int and 24 <= end_offset <= metadata.st_size, 'PCAP_CAPTURE_LENGTH')
        header = capture.read(24)
        require(len(header) == 24 and header[:4] in (b'\xd4\xc3\xb2\xa1', b'\xa1\xb2\xc3\xd4'), 'PCAP_FORMAT')
        endian = '<' if header[:4] == b'\xd4\xc3\xb2\xa1' else '>'
        major, minor, unused_zone, unused_accuracy, snaplen, unused_link = struct.unpack(endian + 'HHIIII', header[4:])
        require((major, minor) == (2, 4) and 14 <= snaplen <= 65536, 'PCAP_HEADER')
        require(struct.unpack(endian + 'I', header[20:24])[0] == 1, 'PCAP_ETHERNET_REQUIRED')
        for index in range(limit):
            record_offset = capture.tell()
            if end_offset is not None:
                if record_offset == end_offset:
                    return dict(events=events, truncated=False)
                require(record_offset + 16 <= end_offset, 'PCAP_WINDOW_BOUNDARY')
            record = capture.read(16)
            if not record:
                return dict(events=events, truncated=False)
            require(len(record) == 16, 'PCAP_RECORD')
            seconds, micros, length, original = struct.unpack(endian + 'IIII', record)
            require(length <= snaplen and length == original and micros < 1000000, 'PCAP_PACKET_LIMIT')
            if end_offset is not None:
                require(capture.tell() + length <= end_offset, 'PCAP_WINDOW_BOUNDARY')
            frame = capture.read(length)
            require(len(frame) == length and length >= 14, 'PCAP_TRUNCATED')
            event = dict(at=seconds + micros / 1e6, source_mac=frame[6:12].hex(':'),
                         destination_mac=frame[:6].hex(':'), offset=record_offset, end=capture.tell())
            if frame[12:14] == ETHERNET_TYPE.to_bytes(2, 'big'):
                event.update(protocol='FC-L2', sha256=core.digest(frame))
            elif frame[12:14] == b'\x08\x06' and length >= 42:
                event.update(protocol='ARP', opcode=int.from_bytes(frame[20:22], 'big'),
                             source=socket.inet_ntoa(frame[28:32]), destination=socket.inet_ntoa(frame[38:42]))
            elif frame[12:14] == b'\x08\x00' and length >= 54 and frame[23] == 6:
                offset = 14 + (frame[14] & 15) * 4
                require(length >= offset + 20, 'PCAP_TCP_HEADER')
                payload = frame[offset + (frame[offset + 12] >> 4) * 4:]
                event.update(protocol='TCP', source=socket.inet_ntoa(frame[26:30]),
                    destination=socket.inet_ntoa(frame[30:34]),
                    source_port=int.from_bytes(frame[offset:offset + 2], 'big'),
                    destination_port=int.from_bytes(frame[offset + 2:offset + 4], 'big'),
                    flags=frame[offset + 13], sequence=int.from_bytes(frame[offset + 4:offset + 8], 'big'),
                    payload_bytes=len(payload), ssh_identification=payload.startswith(b'SSH-'))
            else:
                event.update(protocol='OTHER', ether_type=frame[12:14].hex(), frame_bytes=length)
            events.append(event)
        return dict(events=events, truncated=True)


def capture_snapshot(root):
    paths = {path.name: path for path in root.glob('*.pcap')}
    require(set(paths) == CAPTURES, 'FOUR_CAPTURES_REQUIRED')
    result = {}
    for name, path in paths.items():
        metadata = path.lstat()
        require(stat.S_ISREG(metadata.st_mode), 'PCAP_CAPTURE_IDENTITY')
        require(metadata.st_size >= 24, 'PCAP_FILE')
        result[name] = dict(device=metadata.st_dev, inode=metadata.st_ino, size=metadata.st_size)
    return result


def capture_observation(observe, *arguments):
    try:
        return observe(*arguments)
    except (FileNotFoundError, PermissionError) as error:
        return dict(status='UNKNOWN', reason=type(error).__name__)
    except ValueError as error:
        if str(error) not in INCOMPLETE_CAPTURE:
            raise
        return dict(status='UNKNOWN', reason=str(error))


def capture_evidence(root, ethernet, summary_name='packet-summary.json', *, full_file=False):
    paths = {path.name: path for path in root.glob('*.pcap')}
    require(set(paths) == CAPTURES, 'FOUR_CAPTURES_REQUIRED')
    require(ethernet.get('status') == 'PASS', 'ETHERNET_NOT_QUALIFIED')
    current = capture_snapshot(root)
    require(set(ethernet.get('capture_start', {})) == set(ethernet.get('capture_end', {})) == CAPTURES,
            'PCAP_CAPTURE_WINDOW_REQUIRED')
    for name in paths:
        start, end = ethernet['capture_start'][name], ethernet['capture_end'][name]
        require(all(start[key] == end[key] == current[name][key] for key in ('device', 'inode')),
                'PCAP_CAPTURE_IDENTITY')
        require(24 <= start['size'] < end['size'] <= current[name]['size'], 'PCAP_CAPTURE_LENGTH')
    summaries = {name: packet_summary(path, identity=ethernet['capture_end'][name],
        end_offset=None if full_file else ethernet['capture_end'][name]['size']) for name, path in paths.items()}
    save(root / summary_name, summaries)
    for role, links in LINKS.items():
        for link, mac, unused_address, unused_peer, unused_transport in links:
            name = role + '-' + link + '.pcap'
            capture = summaries[name]
            start, end = ethernet['capture_start'][name], ethernet['capture_end'][name]
            require(not capture['truncated'], 'PCAP_SUMMARY_TRUNCATED')
            events = [event for event in capture['events'] if event['protocol'] == 'FC-L2']
            expected = ethernet['sent'][role]['records'][mac]['hashes'] + ethernet['received'][role]['records'][mac]['hashes']
            hashes = [event['sha256'] for event in events]
            require(all(digest in expected for digest in hashes) and len(hashes) == len(set(hashes)),
                    'PCAP_ETHERNET_EVIDENCE')
            require(len(events) == 6 and sorted(hashes) == sorted(expected), 'PCAP_ETHERNET_INCOMPLETE')
            require(all(start['size'] <= event['offset'] < event['end'] <= end['size'] for event in events),
                    'PCAP_QUALIFICATION_INTERVAL')
    return dict(status='PASS', captures=sorted(summaries), frames_per_capture=6)


def validate_qemu_links(sockets, ownership):
    result = {}
    for role, port in (('NL1', 23456), ('NL2', 23457)):
        listener = '0100007F:' + format(port, '04X')
        servers = [entry for entry in sockets if entry['local'] == listener and entry['state'] == '01'
                   and ownership.get(entry['inode']) == 'RU']
        require(len(servers) == 1, 'QEMU_LINK_NOT_ESTABLISHED:' + role)
        server = servers[0]
        clients = [entry for entry in sockets if entry['local'] == server['remote'] and
                   entry['remote'] == server['local'] and entry['state'] == '01' and
                   ownership.get(entry['inode']) == role]
        require(len(clients) == 1, 'QEMU_LINK_PEER_OWNERSHIP:' + role)
        result[role] = dict(server=server, client=clients[0])
    return result


def qemu_link_readback(guests, path=None):
    ownership = {}
    for role, guest in guests.items():
        for descriptor in process_fds(guest.process.pid):
            if descriptor.startswith('socket:['):
                inode = descriptor[8:-1]
                require(inode not in ownership, 'QEMU_SHARED_SOCKET')
                ownership[inode] = role
    sockets = []
    for line in Path('/proc/net/tcp').read_text().splitlines()[1:]:
        fields = line.split()
        sockets.append(dict(local=fields[1], remote=fields[2], state=fields[3], inode=fields[9]))
    result = dict(at=time.time(), pids={role: guest.process.pid for role, guest in guests.items()},
                  sockets=sockets, ownership=ownership, processes={})
    for role, guest in guests.items():
        state = dict(exit_code=guest.process.poll(), argv=guest.process.args)
        try:
            state['status'] = guest.monitor('query-status')
            state['network'] = guest.monitor('human-monitor-command', {'command-line': 'info network'})
            state['pci'] = guest.monitor('query-pci')
        except Exception as error:
            state['observation_error'] = type(error).__name__
        result['processes'][role] = state
    if path is not None:
        save(path, result)
    result['links'] = validate_qemu_links(sockets, ownership)
    for role, state in result['processes'].items():
        require(state['exit_code'] is None and state.get('status', {}).get('running') is True,
                'QEMU_NOT_RUNNING:' + role)
        for link, mac, unused_address, unused_peer, transport in LINKS[role]:
            require(state['argv'].count('socket,id=' + link + ',' + transport) == 1 and
                    state['argv'].count('virtio-net-pci,netdev=' + link + ',mac=' + mac) == 1 and
                    mac in state.get('network', ''), 'QEMU_NETDEV_BINDING:' + role)
    return result


def boot_guests(root, kernel, initrd, guests):
    isolation = {}
    for role in ROLES:
        guests[role] = Guest(root, role, kernel, initrd, networks=[
            (link, transport, mac) for link, mac, address, peer, transport in LINKS[role]])
        isolation[role] = guests[role].ready()
    return isolation


def inside(root):
    os.umask(0o077)
    require(not (root / 'issuance-mode.json').exists(), 'ISSUANCE_DEDICATED_ORCHESTRATOR_REQUIRED')
    require(not run(['ip', 'route', 'show', 'default']).stdout.strip(), 'RUNNER_NETWORK')
    for executable in ('qemu-system-x86_64', 'ssh-keygen', 'mkfs.ext4', 'tar', 'ip'):
        require(shutil.which(executable) is not None, 'RUNNER_EXECUTABLE_MISSING:' + executable)
    require([entry['ifname'] for entry in json.loads(run(['ip', '-j', 'link', 'show']).stdout)] == ['lo'],
            'RUNNER_NETWORKLESS_REQUIRED')
    save(root / 'run.intent.json', dict(at=time.time(), replay='FORBIDDEN', production_connections=0))
    started = time.monotonic()
    guests = {}
    result = dict(status='FAIL', production_connections=0, production_mutations=0, stages={},
                  potential_guest_effects=False, diagnostic_roles=[], active_stage='PREPARE_IMAGES',
                  native_consumers={name: 'NOT_RUN' for name in ('renewal', 'directory', 'load', 'http')})
    try:
        result['resource_limit'] = resources.container_limit_check(resources.resource_profile())
        kernel, initrd = prepare_images(root)
        result['boot_hashes'] = {path.name: core.digest(path.read_bytes()) for path in (kernel, initrd)}
        result['potential_guest_effects'] = True
        result['active_stage'] = 'BOOT_GUESTS'
        result['isolation'] = boot_guests(root, kernel, initrd, guests)
        result['qemu_links'] = LINKS
        result['qemu_link_readback'] = qemu_link_readback(guests, root / 'backend-before-setup.json')
        result['potential_guest_effects'] = True
        result['active_stage'] = 'SETUP_GUESTS'
        result['setup'] = {role: guest.request('setup') for role, guest in guests.items()}
        if (root / 'http.json').exists():
            from scripts import owner_week_http_sandbox as native_http
            result['http_prestate'] = {node: guests[node.upper()].request('http-setup') for node in core.NODES}
            for node, readback in result['http_prestate'].items():
                native_http.validate_empty_gateway(readback, node)
        if (root / 'root.json').exists():
            result['root_prestate'] = {node: guests[node.upper()].request('root-setup') for node in core.NODES}
        result['qemu_after_setup'] = qemu_link_readback(guests, root / 'backend-after-setup.json')
        result['active_stage'] = 'ETHERNET_QUALIFICATION'
        result['ethernet'] = qualify_ethernet(guests, root)
        result['packet_qualification'] = capture_observation(
            capture_evidence, root, result['ethernet'], 'ethernet-packet-summary.json')
        controller = guests['RU']
        if (root / 'login-source.py').exists():
            from scripts import owner_week_login_sandbox as login
            login.rehearse(controller, guests, root, result)
            return 0
        for generation in ('old', 'new'):
            result['active_stage'] = 'STAGE_' + generation.upper()
            result['stages'][generation] = controller.request('stage', generation=generation)
            result['active_stage'] = 'PASSIVE_' + generation.upper()
            for role, guest in guests.items():
                save(root / (generation + '-' + role + '-passive.json'),
                     dict(network=guest.request('network-readback'), state=guest.request('diagnostics')))
            result['active_stage'] = 'VERIFY_' + generation.upper()
            result['stages'][generation + '_verified'] = controller.request('verify', generation=generation)
        result['active_stage'] = 'PARALLEL_FORWARDING'
        result['parallel_forwarding'] = controller.request('parallel-verify')
        result['independent_gateway_records'] = {}
        for node in core.NODES:
            diagnostics = guests[node.upper()].request('diagnostics')
            records = [json.loads(line) for line in diagnostics['requests'].splitlines()]
            for generation in ('old', 'new'):
                response = result['stages'][generation + '_verified'][node]
                require(any(record == {key: value for key, value in response.items() if key != 'chain'}
                            for record in records), 'INDEPENDENT_GATEWAY_RECORD_MISSING')
            result['independent_gateway_records'][node] = records
        if (root / 'combined.json').exists():
            from scripts import owner_week_combined_runtime as combined_runtime
            result['active_stage'] = 'COMBINED_RUNTIME'
            result['status'] = 'TRANSPORT_QUALIFIED_COMBINED_PENDING'
            combined_runtime.rehearse(controller, guests, root, result)
            require(native_acceptance(result) == 'PASS', 'COMBINED_FUNCTIONAL_NOT_ACCEPTED_NO_FURTHER_DISPATCH')
        if (root / 'load.json').exists() and not (root / 'combined.json').exists():
            from scripts import owner_week_load_sandbox as native_load
            result['selected_native_consumer'] = 'load'
            result['active_stage'] = 'NATIVE_LOAD'
            snapshots = {node: guests[node.upper()].request('load-snapshot') for node in core.NODES}
            result['load'] = controller.request('load-qualify', _timeout=70)
            result['load']['snapshots'] = snapshots
            records = {node: guests[node.upper()].request('load-records') for node in core.NODES}
            result['load']['independent_records'] = records
            try:
                result['native_consumers']['load'] = native_load.evaluate(result['load'], snapshots, records)
            except Exception as error:
                result['native_consumers']['load'] = 'FAIL'
                result['load']['first_failure'] = str(error)
            save(root / 'native-load.json', result['load'])
        if (root / 'timer-mode.json').exists():
            from scripts import owner_week_timer_sandbox as timers
            result['selected_native_consumer'] = 'timer-lifecycle'
            result['active_stage'] = 'TIMER_LIFECYCLE'
            result['timer_lifecycle'] = timers.rehearse(controller, guests, root)
            require(timers.acceptance(result['timer_lifecycle']) == 'PASS', 'TIMER_LIFECYCLE_NOT_ACCEPTED')
        if (root / 'root.json').exists() and not (root / 'combined.json').exists() and not (root / 'timer-mode.json').exists():
            from scripts import owner_week_root_sandbox as native_root
            result['selected_native_consumers'] = ['renewal', 'directory']
            result['root'] = {}
            for consumer in ('renewal', 'directory'):
                result['active_stage'] = 'NATIVE_' + consumer.upper()
                result['root'][consumer] = controller.request('root-qualify', consumer=consumer, _timeout=100)
                records = {node: guests[node.upper()].request('root-records') for node in core.NODES}
                readbacks = {node: guests[node.upper()].request('root-readback') for node in core.NODES}
                require(readbacks == result['root_prestate'], 'ROOT_PARTICIPANT_STATE_CHANGED')
                result['root'][consumer].update(independent_records=records, independent_readbacks=readbacks)
                try:
                    result['native_consumers'][consumer] = native_root.evaluate(consumer, result['root'][consumer], readbacks, records)
                except Exception as error:
                    result['native_consumers'][consumer] = 'FAIL'
                    result['root'][consumer]['first_failure'] = str(error)
                save(root / ('native-' + consumer + '.json'), result['root'][consumer])
        if (root / 'http-old.json').exists() and not (root / 'combined.json').exists():
            from scripts import owner_week_http_lifecycle_sandbox as lifecycle
            result['selected_native_consumer'] = 'http-lifecycle'
            result['active_stage'] = 'HTTP_LIFECYCLE'
            result['http_lifecycle'] = lifecycle.rehearse(controller, guests, root)
            result['native_consumers']['http-lifecycle'] = result['http_lifecycle']['status']
        elif (root / 'http.json').exists() and not (root / 'combined.json').exists():
            from scripts import owner_week_http_sandbox as native_http
            result['selected_native_consumer'] = 'http'
            result['active_stage'] = 'NATIVE_HTTP'
            result['http'] = native_http.run_qualification(controller, guests, root)
            readbacks = {node: guests[node.upper()].request('http-readback') for node in core.NODES}
            result['http']['independent_readbacks'] = readbacks
            try:
                result['native_consumers']['http'] = native_http.evaluate(result['http'], readbacks)
            except Exception as error:
                result['native_consumers']['http'] = 'FAIL'
                result['http']['first_failure'] = str(error)
            save(root / 'native-http.json', result['http'])
        result['active_stage'] = 'NEGATIVE_ROUTES'
        result['negative_routes'] = controller.request('negative-routes')
        result['active_stage'] = 'PRESERVE_PREDECESSOR'
        result['predecessor_after'] = controller.request('verify', generation='old')
        result['status'] = 'TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN'
        if result['native_consumers']['load'] == 'PASS':
            result['status'] = 'TRANSPORT_QUALIFIED_NATIVE_LOAD_PASS'
        if result['native_consumers']['http'] == 'PASS':
            result['status'] = 'TRANSPORT_QUALIFIED_NATIVE_HTTP_PASS'
        if result['native_consumers'].get('http-lifecycle') == 'PASS':
            result['status'] = 'TRANSPORT_QUALIFIED_NATIVE_HTTP_LIFECYCLE_PASS'
        if all(result['native_consumers'][name] == 'PASS' for name in ('renewal', 'directory')):
            result['status'] = 'TRANSPORT_QUALIFIED_NATIVE_ROOT_PASS'
        if result.get('selected_native_consumer') == 'combined':
            result['status'] = 'TRANSPORT_QUALIFIED_COMBINED_' + native_acceptance(result)
        if result.get('selected_native_consumer') == 'timer-lifecycle':
            result['status'] = 'TRANSPORT_QUALIFIED_TIMER_LIFECYCLE_' + native_acceptance(result)
    except Exception as error:
        result['first_failure'] = dict(error_type=type(error).__name__, reason=str(error)[:4096],
                                       at=time.time(), elapsed=time.monotonic() - started, stage=result['active_stage'])
        save(root / 'first-failure.json', result['first_failure'])
        try:
            result['qemu_failure'] = qemu_link_readback(guests, root / 'backend-first-failure.json')
        except Exception as backend_error:
            result['backend_failure_error'] = str(backend_error)
        if result['active_stage'] in ('VERIFY_OLD', 'VERIFY_NEW', 'PARALLEL_FORWARDING', 'PRESERVE_PREDECESSOR'):
            try:
                result['failure_only_banner_diagnostics'] = guests['RU'].request('banner-diagnostics', _timeout=22,
                    generation='new' if result['active_stage'] in ('VERIFY_NEW', 'PARALLEL_FORWARDING') else 'old')
            except Exception as diagnostic_error:
                result['banner_diagnostic_error'] = type(diagnostic_error).__name__
    finally:
        for role, guest in guests.items():
            result.setdefault('flush', {})[role] = guest.flush_confirmed()
        for role, guest in guests.items():
            try:
                save(root / (role + '-diagnostics.json'), guest.request('diagnostics', _timeout=10))
                result['diagnostic_roles'].append(role)
            except Exception as error:
                result.setdefault('diagnostic_errors', {})[role] = type(error).__name__
            try:
                guest.monitor('system_powerdown')
                guest.process.wait(timeout=15)
            except (OSError, subprocess.TimeoutExpired):
                result.setdefault('forced_shutdown', []).append(role)
            finally:
                guest.stop()
        result['process_cleanup'] = all(guest.process.poll() is not None for guest in guests.values())
        try:
            result['packet_evidence'] = capture_evidence(root, result.get('ethernet', {}), full_file=True)
        except Exception as packet_error:
            result['packet_diagnostic_error'] = type(packet_error).__name__
            result['packet_diagnostic_reason'] = str(packet_error)
        result['duration_seconds'] = round(time.monotonic() - started, 3)
        result.update(acceptance(result))
        save(root / 'result.json', result)
    return 0 if result['transport_run_acceptance'] == 'PASS' else 1


def acceptance(result):
    transport = result.get('status', '').startswith('TRANSPORT_QUALIFIED')
    flush = all(result.get('flush', {}).get(role) == dict(result='PASS', acknowledged=True) for role in ROLES)
    evidence = (not result.get('diagnostic_errors') and not result.get('packet_diagnostic_error') and
                set(result.get('diagnostic_roles', [])) == set(ROLES) and
                result.get('packet_evidence') == dict(status='PASS', captures=sorted(CAPTURES), frames_per_capture=6))
    cleanup = result.get('process_cleanup') is True
    value = dict(transport_qualification='PASS' if transport else 'FAIL',
                native_functional_acceptance=native_acceptance(result),
                timer_lifecycle_functional_acceptance=native_acceptance(result) if result.get('selected_native_consumer') == 'timer-lifecycle' else 'NOT_RUN',
                http_lifecycle_functional_acceptance=result.get('http_lifecycle', {}).get('status', 'NOT_RUN'),
                evidence_completeness='PASS' if evidence else 'UNKNOWN',
                flush_acknowledgement='PASS' if flush else 'UNKNOWN',
                process_cleanup_status='PASS' if cleanup else 'UNKNOWN',
                transport_run_acceptance='PASS' if transport and flush and evidence and cleanup else 'NOT_ACCEPTED',
                overall_2b1_acceptance='NOT_ACCEPTED')
    if result.get('selected_native_consumer') == 'combined':
        from scripts import owner_week_combined_runtime as runtime
        from scripts.owner_week_combined_sandbox import evaluate_matrix
        report = result.get('combined') or {}
        value.update(matrix_functional_acceptance=evaluate_matrix(result.get('matrix', []), result.get('operation'))['status'],
            switch_coherence=runtime.causal_acceptance(report.get('events')),
            http_drain=report.get('http_drain', 'NOT_RUN'), timer_qualification='NOT_RUN',
            unknown_inventory='EMPTY' if report.get('pending_final') == {} and report.get('unknown_attempts') == [] else 'UNKNOWN')
    return value


def native_acceptance(result):
    selected = set(result.get('selected_native_consumers', []))
    single = result.get('selected_native_consumer')
    if single == 'timer-lifecycle':
        from scripts.owner_week_timer_sandbox import acceptance as timer_acceptance
        return timer_acceptance(result.get('timer_lifecycle', {}))
    if single == 'login-recovery':
        from scripts.owner_week_login_sandbox import functional_acceptance
        return functional_acceptance(result)
    if single == 'combined':
        from scripts.owner_week_combined_runtime import functional_acceptance
        return functional_acceptance(result)
    if single:
        selected.add(single)
    if result.get('load') is not None:
        selected.add('load')
    if result.get('root') is not None:
        selected.update(('renewal', 'directory'))
    if not selected:
        return 'NOT_RUN'
    return 'PASS' if all(result.get('native_consumers', {}).get(name) == 'PASS' for name in selected) else 'NOT_ACCEPTED'


def preserve_unknown_images(result):
    if result and result.get('selected_native_consumer') == 'timer-lifecycle':
        return native_acceptance(result) != 'PASS' or acceptance(result)['transport_run_acceptance'] != 'PASS'
    if result and result.get('selected_native_consumer') == 'login-recovery':
        return native_acceptance(result) != 'PASS' or acceptance(result)['transport_run_acceptance'] != 'PASS'
    if result and result.get('selected_native_consumer') == 'combined':
        return native_acceptance(result) != 'PASS' or acceptance(result)['transport_run_acceptance'] != 'PASS'
    return bool(result and result.get('selected_native_consumer') == 'http-lifecycle') or result is None or bool(result.get('potential_guest_effects') and
        acceptance(result)['transport_run_acceptance'] != 'PASS')


def host_exit_code(inside_code, outcome, cleanup, *, actual_issuance=False):
    if actual_issuance or (outcome or {}).get('selected_native_consumer') == 'actual-issuance':
        from scripts import owner_week_issuance_acceptance as issuance_acceptance
        return issuance_acceptance.classify(inside_code, outcome, cleanup)['launcher_exit_code']
    verified = outcome is not None and acceptance(outcome)['transport_run_acceptance'] == 'PASS'
    if outcome is not None:
        verified = verified and native_acceptance(outcome) in ('PASS', 'NOT_RUN')
    removed = all(cleanup.get(key) is True for key in ('container_absent', 'sockets_removed', 'authority_removed'))
    return 0 if inside_code == 0 and verified and removed else 1


def final_classification(inside_code, outcome, cleanup, *, actual_issuance=False):
    if actual_issuance or (outcome or {}).get('selected_native_consumer') == 'actual-issuance':
        from scripts import owner_week_issuance_acceptance as issuance_acceptance
        return issuance_acceptance.classify(inside_code, outcome, cleanup)
    return dict(**acceptance(outcome or {}),
        runtime_cleanup='PASS' if outcome and outcome.get('process_cleanup') is True and
            all(cleanup.get(key) is True for key in ('container_absent', 'sockets_removed')) else 'UNKNOWN',
        retained_unknown_evidence='RETAINED' if cleanup.get('unknown_images_retained') else 'NONE',
        test_authority_removal='PASS' if cleanup.get('authority_removed') is True else 'NOT_ACCEPTED',
        overall_acceptance='NOT_ACCEPTED', launcher_exit_code=host_exit_code(inside_code, outcome, cleanup))


def resource_admission(root):
    from scripts.test_mesh_successor_kernel import host_capacity
    require(root.is_relative_to(Path('/mnt/data/family-connect-work')) and
            root.parent.resolve() == root.parent and os.path.ismount('/mnt/data'), 'LINUXDATA_SCOPE')
    require(Path('/dev/kvm').exists(), 'KVM_REQUIRED_NO_SOFTWARE_FALLBACK')
    capacity = host_capacity()
    available = shutil.disk_usage(root.parent).free
    require(available > MIN_DISK_BYTES, 'ISOLATED_DISK_HEADROOM_12_GIB')
    return dict(capacity, disk_available_bytes=available, disk_required_bytes=MIN_DISK_BYTES)


def image_preflight(image, runner):
    require(image.startswith('sha256:') and runner.startswith('sha256:') and image != runner, 'IMMUTABLE_IMAGE_IDS')
    runner_check = command(['docker', 'run', '--rm', '--network', 'none', '--read-only', '--device', '/dev/kvm',
        '--entrypoint', '/bin/sh', runner, '-ec',
        'for tool in python3 qemu-system-x86_64 ssh-keygen mkfs.ext4 tar ip; do command -v "$tool"; done; '
        'python3 -c "import fcntl,socket,stat,subprocess,hashlib,uuid,base64,argparse,shutil; '
        'assert fcntl.ioctl(open(\'/dev/kvm\',\'rb\'),0xAE00,0)==12"'])
    guest_check = command(['docker', 'run', '--rm', '--network', 'none', '--read-only',
        '--entrypoint', '/bin/sh', image, '-ec',
        'for tool in /usr/bin/python3.14 /sbin/init /usr/sbin/sshd /usr/bin/ssh /usr/bin/ssh-agent '
        '/usr/bin/ssh-add /usr/lib/systemd/systemd-socket-proxyd /usr/sbin/ip /usr/sbin/groupadd '
        '/usr/sbin/usermod /usr/sbin/modprobe /usr/bin/ss; do test -x "$tool"; echo "$tool"; done; '
        '! getent group 982; getent passwd root; test -x /bin/bash; '
        'test "$(ls /boot/vmlinuz-* | wc -l)" = 1; '
        'kernel=$(basename /boot/vmlinuz-* | sed s/vmlinuz-//); test -s /boot/initrd.img-$kernel; '
        'test -f /lib/modules/$kernel/kernel/drivers/char/virtio_console.ko; '
        'sha256sum /boot/vmlinuz-$kernel /boot/initrd.img-$kernel; '
        '/usr/bin/python3.14 -c "import socket,stat,subprocess,hashlib,uuid,base64,argparse,shutil; '
        'assert hasattr(__import__(\'os\'),\'pidfd_open\')"'])
    return dict(runner=runner, guest=image, runner_check=runner_check.decode(), guest_check=guest_check.decode())


def launch(root, trust_path, tools, inventory_path, consumer=None, native_inputs=None, identity_path=None, root_dependencies=None):
    from scripts import owner_week_adapter as adapter
    require(not root.exists(), 'NEW_PRIVATE_ROOT_REQUIRED')
    capacity = resource_admission(root)
    image = command(['docker', 'image', 'inspect', BASE_IMAGE, '--format', '{{.Id}}']).decode().strip()
    runner = command(['docker', 'image', 'inspect', RUNNER_IMAGE, '--format', '{{.Id}}']).decode().strip()
    preflight = image_preflight(image, runner)
    root.mkdir(mode=0o700)
    operation = 'preview-sandbox-' + uuid.uuid4().hex[:16]
    save(root / 'launch.intent.json', dict(operation=operation, at=time.time(), capacity=capacity, replay='FORBIDDEN'))
    save(root / 'preflight.json', preflight)
    if consumer == 'timer-lifecycle':
        save(root / 'timer-mode.json', dict(operation=operation, schedule_scope='TEST_ONLY',
             issuer='PINNED_READ_ONLY_INSPECT', production_connections=0, production_mutations=0))
    trust = json.loads(Path(trust_path).read_bytes())
    now = int(time.time())
    previous = core.load_predecessor(trust['root'], tools, trust, now)
    if consumer == 'login-recovery':
        raw = core.read_bound(trust['login_source']['path'], trust['login_source']['binding'])
        require(core.digest(raw) == core.LOGIN_SOURCE_SHA256, 'ACCEPTED_LOGIN_SOURCE')
        put(root / 'login-source.py', raw)
    before = core.digest(core.canonical(previous))
    inventory = json.loads(Path(inventory_path).read_bytes())
    old = core.prepare_generation(previous, now, operation + '-old', dict(nl1=51212, nl2=51196))
    new = core.prepare_generation(old, now + 1, operation + '-new', dict(nl1=52212, nl2=52196))
    for generation, value in (('old', old), ('new', new)):
        transition = adapter.prepare_consumer_transition(previous, value, inventory, tools, trust['root'])
        overrides = {name: {key: entry[key] for key in ('override_b64', 'sha256')}
                     for name, entry in transition['units'].items()}
        save(root / (generation + '.json'), fixture_spec(value, overrides))
        if consumer == 'load' and generation == 'new':
            from scripts import owner_week_load_sandbox as native_load
            require(native_inputs is not None and identity_path is not None, 'LOAD_INPUTS_REQUIRED')
            identity = json.loads(Path(identity_path).read_bytes())
            save(root / 'load.json', native_load.selected_inputs(native_inputs, value,
                transition['units'][adapter.UNITS['load']], identity))
        if consumer in ('http', 'http-lifecycle') and (generation == 'new' or consumer == 'http-lifecycle'):
            from scripts import owner_week_http_sandbox as native_http
            require(native_inputs is not None and identity_path is not None and root_dependencies is not None, 'HTTP_INPUTS_REQUIRED')
            metadata = json.loads(Path(identity_path).read_bytes())
            save(root / ('http-old.json' if generation == 'old' else 'http.json'), native_http.selected_inputs(native_inputs, value,
                transition['units'][adapter.UNITS['http']], metadata))
            if generation == 'old':
                continue
            dependencies = json.loads((Path(root_dependencies).parent / 'dependencies.private.json').read_bytes())
            for relative, expected in dependencies.items():
                source = Path(root_dependencies) / relative
                require(core.digest(source.read_bytes()) == expected, 'HTTP_DEPENDENCY_PIN')
                put(root / 'http-dependencies' / relative, source.read_bytes())
            save(root / 'http-dependencies.json', dependencies)
        if consumer in ('root', 'timer-lifecycle') and (generation == 'new' or consumer == 'timer-lifecycle'):
            from scripts import owner_week_root_sandbox as native_root
            require(native_inputs is not None and identity_path is not None and root_dependencies is not None, 'ROOT_INPUTS_REQUIRED')
            identity = json.loads(Path(identity_path).read_bytes())
            save(root / ('root-old.json' if generation == 'old' else 'root.json'),
                 native_root.selected_inputs(native_inputs, value, transition['units'], identity))
            if generation == 'old':
                continue
            dependencies = json.loads((Path(root_dependencies).parent / 'dependencies.private.json').read_bytes())
            for relative, expected in dependencies.items():
                source = Path(root_dependencies) / relative
                require(core.digest(source.read_bytes()) == expected, 'ROOT_DEPENDENCY_PIN')
                put(root / 'root-dependencies' / relative, source.read_bytes())
            save(root / 'root-dependencies.json', dependencies)
    capsule = root / 'source'
    for name in FILES:
        put(capsule / name, (SOURCE / name).read_bytes(), 0o644)
    save(root / 'sources.json', {name: core.digest((SOURCE / name).read_bytes()) for name in FILES})
    return execute_launch(root, trust, tools, now, before, image, runner)


def execute_launch(root, trust, tools, now, before, image, runner):
    capsule = root / 'source'
    name = 'fc-owner-week-sandbox-' + uuid.uuid4().hex
    save(root / 'image.json', dict(image=image, tag=BASE_IMAGE, runner=runner, runner_tag=RUNNER_IMAGE))
    inside_code = 1
    try:
        command(['docker', 'create', '--name', name + '-export', '--network', 'none', image])
        try:
            command(['docker', 'export', '-o', str(root / 'rootfs.tar'), name + '-export'], timeout=90)
        finally:
            command(['docker', 'rm', name + '-export'])
        result = subprocess.run(['docker', 'run', '--rm', '--name', name, '--network', 'none',
            '--device', '/dev/kvm', *resources.docker_resources(resources.resource_profile()),
            '--read-only', '--tmpfs', '/tmp:exec,mode=1777', '--tmpfs', '/run:mode=755',
            '-v', str(capsule) + ':/src:ro', '-v', str(root) + ':/work', '--workdir', '/src',
            '--entrypoint', 'python3', runner,
            '/src/scripts/owner_week_service_sandbox.py', '--inside', '/work'], timeout=420)
        inside_code = result.returncode
    finally:
        run(['docker', 'rm', '-f', name], check=False)
        saved = core.load_predecessor(trust['root'], tools, trust, now)
        save(root / 'preservation.json', dict(pinned_inputs_unchanged=core.digest(core.canonical(saved)) == before,
            pinned_count=len(trust['files']) if 'files' in trust else None,
            production_connections=0, production_mutations=0))
        retained = run(['docker', 'run', '--rm', '--network', 'none', '--read-only',
            '-v', str(root) + ':/work:ro', '--entrypoint', '/bin/cat', image, '/work/result.json'], check=False)
        try:
            outcome = json.loads(retained.stdout) if retained.returncode == 0 else None
        except ValueError:
            outcome = None
        preserve_images = preserve_unknown_images(outcome)
        for path in (root / 'rootfs', root / 'rootfs.tar', *(root / (role + '.img') for role in ROLES)):
            if preserve_images and path.suffix == '.img' and path.exists():
                run(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
                     '--entrypoint', '/bin/chmod', image, '600', '/work/' + path.name])
                continue
            if path.is_dir():
                run(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work', image,
                     '/bin/rm', '-rf', '/work/' + path.name], timeout=30)
            else:
                path.unlink(missing_ok=True)
        for suffix in ('*.sock',) if preserve_images or (root / 'combined.json').exists() or (root / 'login-source.py').exists() or (root / 'timer-mode.json').exists() else ('*.sock', '*.pcap'):
            for path in root.glob(suffix):
                path.unlink(missing_ok=True)
        command(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
                 '--entrypoint', '/bin/chown', image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work'])
        cleanup = dict(container_absent=not run(['docker', 'ps', '-aq', '--filter',
            'name=^/' + name + '$']).stdout.strip(), disks_removed=not any(root.glob('*.img')),
            authority_removed=not (root / 'rootfs').exists() and not any(root.glob('*.img')),
            unknown_images_retained=preserve_images, sockets_removed=not any(root.glob('*.sock')))
        save(root / 'cleanup.json', cleanup)
        save(root / 'acceptance.json', final_classification(inside_code, outcome, cleanup))
    return host_exit_code(inside_code, outcome, cleanup)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--guest', action='store_true')
    modes.add_argument('--forced', choices=('old', 'new'))
    modes.add_argument('--proxy')
    modes.add_argument('--inside', type=Path)
    modes.add_argument('--run', type=Path)
    parser.add_argument('--trust')
    parser.add_argument('--tools')
    parser.add_argument('--inventory')
    parser.add_argument('--consumer', choices=('load', 'root', 'http', 'http-lifecycle', 'login-recovery', 'timer-lifecycle'))
    parser.add_argument('--native-inputs')
    parser.add_argument('--load-identity')
    parser.add_argument('--root-dependencies')
    arguments = parser.parse_args()
    if arguments.guest:
        guest_agent()
    elif arguments.forced:
        forced()
    elif arguments.proxy:
        proxy(arguments.proxy)
    elif arguments.inside:
        return inside(arguments.inside)
    else:
        require(all((arguments.trust, arguments.tools, arguments.inventory)), 'RETAINED_INPUTS_REQUIRED')
        return launch(arguments.run.absolute(), arguments.trust, arguments.tools, arguments.inventory,
                      arguments.consumer, arguments.native_inputs, arguments.load_identity, arguments.root_dependencies)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
