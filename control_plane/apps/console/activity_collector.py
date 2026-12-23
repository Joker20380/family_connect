"""Read-only connection counts, run over authenticated SSH stdin.

Peer addresses are returned only to the operator process, which turns them into a city
in memory and discards them. They are never logged, stored or linked to a device.
"""
import json
import re
import subprocess
import time

TCP_UNIT = 'family-connect-friends-tcp.service'
MESH_UNIT = 'family-connect-restricted-bootstrap.service'
AWG = '/opt/apps/family_connect/friends-awg/awg'
MESH_SOURCES = ('nl-amsterdam-1', 'nl-amsterdam-2')


def activity_command(arguments, timeout=6):
    reply = subprocess.run(arguments, capture_output=True, timeout=timeout)
    if len(reply.stdout) > 32_000_000:
        raise ValueError('ACTIVITY_LIMIT')
    return reply


def unit_properties(unit):
    output = activity_command(['systemctl', 'show', unit, '--property=ActiveState,InvocationID']).stdout.decode()
    return dict(line.split('=', 1) for line in output.splitlines() if '=' in line)


def tcp_peers(text):
    """Connections per address; an address that sent under 600 bytes in total is a port scan, not a VPN client."""
    connections, received = {}, {}
    for row in re.split(r'\n(?=\S)', text.strip()):
        if row:
            address = row.split()[3].rsplit(':', 1)[0].strip('[]')
            match = re.search(r'\bbytes_received:(\d+)', row)
            connections[address] = connections.get(address, 0) + 1
            received[address] = received.get(address, 0) + (int(match[1]) if match else 0)
    return {address: number for address, number in connections.items() if received[address] >= 600}


def awg_peers(endpoints, handshakes, now):
    fresh = {line.split()[0] for line in handshakes.splitlines() if now - 180 <= int(line.split()[1]) <= now + 15}
    pairs = [line.split() for line in endpoints.splitlines() if line.strip()]
    return [endpoint.rsplit(':', 1)[0].strip('[]') for public, endpoint in pairs if public in fresh and endpoint != '(none)']


def mesh_active(text):
    """Every session that reached ACTIVE later closes its dedicated resources exactly once."""
    active = 0
    for line in text.splitlines():
        try:
            event = json.loads(line).get('event')
        except (ValueError, AttributeError):
            continue
        active += (event == 'ACTIVE') - (event == 'dedicated_resources_closed')
    if active < 0:
        raise ValueError('INCOMPLETE_JOURNAL')
    return active


def collect_activity(source):
    result = dict(schema=1, source=source, observed_at=int(time.time()), tcp_status='unavailable',
                  tcp_connections=None, tcp_clients=None, mesh_status='unavailable', mesh_active=None, peers=dict(AWG=None, TCP=None))
    try:
        if unit_properties(TCP_UNIT).get('ActiveState') != 'active':
            result['tcp_status'] = 'not_running'
        else:
            reply = activity_command(['ss', '-Htnio', 'state', 'established', 'sport', '=', ':443'])
            if reply.returncode:
                raise ValueError('SOCKET_READ')
            peers = tcp_peers(reply.stdout.decode())
            result.update(tcp_status='ok', tcp_connections=sum(peers.values()), tcp_clients=len(peers))
            result['peers']['TCP'] = sorted(peers)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    try:
        properties = unit_properties(MESH_UNIT)
        if source not in MESH_SOURCES or properties.get('ActiveState') != 'active':
            result['mesh_status'] = 'not_running'
        else:
            reply = activity_command(['journalctl', '_SYSTEMD_INVOCATION_ID=' + properties['InvocationID'],
                '-o', 'cat', '--no-pager', '--grep', '"ACTIVE"|"dedicated_resources_closed"'], 15)
            # journalctl exits 1 when the pattern has no matches yet.
            if reply.returncode not in (0, 1) or reply.returncode == 1 and reply.stdout.strip():
                raise ValueError('JOURNAL_READ')
            result.update(mesh_status='ok', mesh_active=mesh_active(reply.stdout.decode('utf-8', 'replace')))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    try:
        replies = [activity_command([AWG, 'show', 'fcopen31', field]) for field in ('endpoints', 'latest-handshakes')]
        if any(reply.returncode for reply in replies):
            raise ValueError('AWG_READ')
        result['peers']['AWG'] = awg_peers(*(reply.stdout.decode() for reply in replies), int(time.time()))
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    result['observed_at'] = int(time.time())
    return result
