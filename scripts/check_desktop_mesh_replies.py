"""The guard of MESH and the answers of the network, with a real kernel in an empty, disposable network namespace only."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

if (len(sys.argv) != 2 or os.geteuid() != 0 or
        os.stat('/proc/self/ns/net').st_ino in (int(sys.argv[1]), os.stat('/proc/1/ns/net').st_ino)):
    raise SystemExit('Isolated root network namespace required')
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / 'clients/linux'), str(root / 'clients/desktop')]
import mesh_network as network
import mesh_system as system

SERVER = '198.51.100.10'
command = lambda *arguments: subprocess.run(arguments, check=True, capture_output=True, text=True, timeout=5).stdout
if [link['ifname'] for link in json.loads(command('ip', '-j', 'link', 'show'))] != ['lo']:
    raise SystemExit('An empty network namespace is required')


def reach(mark):
    with socket.socket() as client:
        client.settimeout(2)
        if mark:
            client.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b'eth0\0')
            client.setsockopt(socket.SOL_SOCKET, socket.SO_MARK, network.MARK)
        try:
            client.connect((SERVER, 443))
            return client.recv(2) == b'ok'
        except OSError:
            return False


def asked_by_router():
    """The router has forgotten this computer and asks for it, while this computer remembers the router and asks nothing."""
    address = json.loads(command('nsenter', '-t', str(peer.pid), '-n', 'ip', '-j', 'link', 'show', 'dev', 'peer0'))[0]['address']
    command('ip', 'neigh', 'replace', '192.0.2.1', 'lladdr', address, 'nud', 'permanent', 'dev', 'eth0')
    command('nsenter', '-t', str(peer.pid), '-n', 'ip', 'neigh', 'flush', 'dev', 'peer0')


def tables():
    return [entry['table']['name'] for entry in json.loads(command('nft', '-j', 'list', 'tables'))['nftables'] if 'table' in entry]


peer = subprocess.Popen(['unshare', '--net', sys.executable, '-c', """
import socket,subprocess,sys
sys.stdin.readline()
for line in ('link set lo up', 'link set peer0 up', 'address add 192.0.2.1/24 dev peer0', 'address add 198.51.100.10/32 dev lo'):
    subprocess.run(['ip', *line.split()], check=True)
server = socket.create_server(('198.51.100.10', 443))
print('ready', flush=True)
while True:
    client = server.accept()[0]
    client.sendall(b'ok')
    client.close()
"""], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
try:
    own = os.stat('/proc/self/ns/net').st_ino
    until = time.monotonic() + 5
    while os.stat(f'/proc/{peer.pid}/ns/net').st_ino == own:
        assert time.monotonic() < until, 'No second namespace'
        time.sleep(.05)
    command('ip', 'link', 'set', 'lo', 'up')
    command('ip', 'link', 'add', 'eth0', 'type', 'veth', 'peer', 'name', 'peer0')
    command('ip', 'link', 'set', 'peer0', 'netns', str(peer.pid))
    command('ip', 'address', 'add', '192.0.2.2/24', 'dev', 'eth0')
    command('ip', 'link', 'set', 'eth0', 'up')
    command('ip', 'route', 'add', 'default', 'via', '192.0.2.1')
    # As on Ubuntu; the setting of the mark is off, as after the start of a computer.
    command('sysctl', '-qw', 'net.ipv4.conf.all.rp_filter=2', 'net.ipv4.conf.eth0.rp_filter=2', network.REPLY_MARK + '=0')
    peer.stdin.write('go\n')
    peer.stdin.flush()
    assert peer.stdout.readline() == 'ready\n'
    assert reach(False) and reach(True), 'The test network does not work'
    asked_by_router()
    assert reach(True), 'The router does not find this computer without the guard'

    for arguments in network.guard_commands('add'):
        command(*arguments)
    assert not reach(True), 'The guard alone no longer stops the answers: is the table still needed?'
    for arguments in network.guard_commands('del'):
        command(*arguments)

    with tempfile.TemporaryDirectory() as folder:
        owner = system.Network(Path(folder) / 'active.json', 0)
        owner._prepare()
        assert reach(True), 'The service does not get its answers'
        assert not reach(False), 'Another program passes the guard'
        assert tables() == [network.REPLIES] * 2
        command('nft', 'delete', 'table', 'arp', network.REPLIES)
        asked_by_router()
        assert not reach(True), 'The router finds this computer without the table: is it still needed?'
        owner.admit_replies()
        asked_by_router()
        assert reach(True), 'The router does not find this computer'
        assert not reach(False), 'Another program passes the guard after the question of the router'
        for family in ('ip', 'arp'):
            command('nft', 'delete', 'table', family, network.REPLIES)
        resumed = system.Network(owner.journal, 0, resuming=True)
        resumed._prepare()
        asked_by_router()
        assert reach(True) and not reach(False), 'The service does not come back after a crash'
        resumed.cleanup()
        assert not owner.journal.exists() and tables() == []
    assert reach(False), 'The network does not come back'
finally:
    peer.kill()
    peer.wait()
print(json.dumps(dict(result='PASS', guard_alone='ANSWERS_DROPPED', service='REACHED', router_asks='ANSWERED', other_program='BLOCKED', after_crash='REACHED',
    after_cleanup='RESTORED', scope='isolated_network_namespace', host_network_changed=False)))
