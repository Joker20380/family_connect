"""Bind registration execution to physical placement, never a requested country."""
import ipaddress
from pathlib import Path

HOSTS = frozenset(('185.251.89.19', '185.10.158.212', '185.10.158.196'))
ROOT = Path('/opt/apps/family_connect/friends-awg')


def registration_command(host, local_gateway):
    for address in (host, local_gateway):
        if address not in HOSTS or str(ipaddress.IPv4Address(address)) != address:
            raise ValueError('UNBOUND_GATEWAY_PLACEMENT')
    if host == local_gateway:
        return ['/usr/bin/python3', str(ROOT / 'awg-gateway.py'), 'register']
    return ['/usr/bin/ssh', '-i', str(ROOT / 'registration-key'), '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=' + str(ROOT / 'known_hosts'), 'root@' + host, 'register']
