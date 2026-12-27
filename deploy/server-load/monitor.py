"""Read-only host resource samples; no profiles, peer identifiers or traffic history."""
import argparse
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time


def sample(interface):
    cpu = [int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
    net = Path('/sys/class/net') / interface / 'statistics'
    return dict(clock=time.monotonic(), total=sum(cpu), idle=cpu[3]+cpu[4],
                rx=int((net/'rx_bytes').read_text()), tx=int((net/'tx_bytes').read_text()))


def utilization(before, after, country, capacity_mbps, now, direction="duplex", basis="configured"):
    elapsed=after['clock']-before['clock'];total=after['total']-before['total']
    idle=after['idle']-before['idle'];rx=after['rx']-before['rx'];tx=after['tx']-before['tx']
    if not (0<elapsed<=60 and total>0 and 0<=idle<=total and min(rx,tx)>=0):
        raise ValueError('Invalid sampling interval or counters')
    cpu=100*(1-idle/total);rx_mbps=rx*8/elapsed/1_000_000;tx_mbps=tx*8/elapsed/1_000_000
    known=type(capacity_mbps) in (int,float) and math.isfinite(capacity_mbps) and capacity_mbps>0
    # Full-duplex link: compare the busiest direction, not RX+TX (VPN counts twice).
    if direction not in ('duplex','egress'):raise ValueError('Invalid capacity direction')
    used=tx_mbps if direction=='egress' else max(rx_mbps,tx_mbps)
    channel=min(100,100*used/capacity_mbps) if known else None
    return dict(country=country,observed_at=int(now),cpu_percent=round(cpu,1),
                rx_mbps=round(rx_mbps,3),tx_mbps=round(tx_mbps,3),
                capacity_mbps=capacity_mbps if known else None,capacity_direction=direction,capacity_basis=basis,
                channel_percent=round(channel,1) if known else None,
                load_percent=round(max(cpu,channel),1) if known else None,
                reason=None if known else 'capacity-unknown')


def atomic(path, value):
    path=Path(path);temporary=path.with_suffix('.pending')
    temporary.write_text(json.dumps(value,separators=(',',':'))+'\n');temporary.chmod(0o644)
    os.replace(temporary,path)


NODE_IDS = ('nl-amsterdam-1', 'nl-amsterdam-2')
#: A node of the signed list of servers (SERVER-LIST-20261226): two letters of the country, a place, a number.
NODE_FORM = re.compile(r'[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?')


def node_country(gateway_id):
    """The country a node must report: the first two letters of its identifier."""
    if type(gateway_id) is not str or NODE_FORM.fullmatch(gateway_id) is None:
        raise ValueError('Invalid node identity')
    return gateway_id[:2]


def remote(config, gateway_id=None):
    host=config.get('remote_host','186.246.45.246')
    if str(ipaddress.IPv4Address(host))!=host:raise ValueError('Invalid remote address')
    result=subprocess.run(['/usr/bin/ssh','-T','-i',config['key'],
        '-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','ConnectTimeout=4',
        '-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+config['known_hosts'],
        'root@'+host,'load'],capture_output=True,timeout=6,check=True)
    if len(result.stdout)>4096:raise ValueError('Oversized sample')
    value=json.loads(result.stdout)
    if value['country']!=('nl' if gateway_id is None else node_country(gateway_id)) or not -15<=time.time()-value['observed_at']<=45:
        raise ValueError('Stale sample')
    if gateway_id is not None and value.get('gateway_id')!=gateway_id:
        raise ValueError('Wrong gateway sample')
    return value


def public_samples(config, local):
    result=dict(schema=1,gateways={'ru':local})
    nodes=config.get('nodes')
    if nodes is None:
        try:result['gateways']['nl']=remote(config)
        except (OSError,ValueError,KeyError,subprocess.SubprocessError):pass
        return result
    if (not isinstance(nodes,dict) or not nodes or len(nodes)>16 or any(type(key) is not str or NODE_FORM.fullmatch(key) is None for key in nodes) or
            any(not isinstance(host,str) for host in nodes.values()) or len(set(nodes.values()))!=len(nodes)):
        raise ValueError('Invalid node inventory')
    result['nodes']={}
    for gateway_id, host in nodes.items():
        try:result['nodes'][gateway_id]=remote(dict(config,remote_host=host),gateway_id)
        except (OSError,ValueError,KeyError,subprocess.SubprocessError):continue
    if NODE_IDS[0] in result['nodes']:
        result['gateways']['nl']=result['nodes'][NODE_IDS[0]]
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('config');args=parser.parse_args()
    path=Path(args.config);config=json.loads(path.read_text());before=sample(config['interface'])
    while True:
        time.sleep(15)
        config=json.loads(path.read_text());after=sample(config['interface'])
        try:value=utilization(before,after,config['country'],config['capacity_mbps'],time.time(),config.get('capacity_direction','duplex'),config.get('capacity_basis','configured'))
        except ValueError:
            before=after;continue
        gateway_id=config.get('gateway_id')
        if gateway_id is not None:
            if config['country']!=node_country(gateway_id):raise ValueError('Invalid node identity')
            value['gateway_id']=gateway_id
        before=after;atomic(config['snapshot'],value)
        if config.get('public'):
            atomic(config['public'],public_samples(config,value))

if __name__=='__main__':main()
