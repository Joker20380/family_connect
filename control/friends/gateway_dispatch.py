"""Bind registration execution to physical placement, never a requested country."""
import ipaddress
from pathlib import Path

HOSTS = frozenset(('185.251.89.19', '185.10.158.212', '185.10.158.196'))
ROOT = Path('/opt/apps/family_connect/friends-awg')


def registration_command(host, local_gateway):
    if local_gateway not in HOSTS or not isinstance(host, str):
        raise ValueError('UNBOUND_GATEWAY_PLACEMENT')
    try:
        address = ipaddress.IPv4Address(host)
    except ValueError:
        raise ValueError('UNBOUND_GATEWAY_PLACEMENT') from None
    if (str(address) != host or address.is_loopback or address.packed[0] == 0 or address.packed[0] >= 224 or
            host in ('186.246.45.246', '186.246.51.201')):
        raise ValueError('UNBOUND_GATEWAY_PLACEMENT')
    if host == local_gateway:
        return ['/usr/bin/python3', str(ROOT / 'awg-gateway.py'), 'register']
    return ['/usr/bin/ssh', '-i', str(ROOT / 'registration-key'), '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=' + str(ROOT / 'known_hosts'), 'root@' + host, 'register']
