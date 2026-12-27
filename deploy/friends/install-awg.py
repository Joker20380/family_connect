"""Root operator installation; private interface config arrives on stdin.

`install-awg.py ru` and `install-awg.py nl` install the two first gateways with their fixed networks, as before.
A server of the signed list (SERVER-LIST-20261226) is installed as `install-awg.py <id> <network>`: the identifier has
the form of the list and the network is its own 10.X.0.0/16, the one its entry of the catalogue of schema 4 names.
"""
import hashlib,ipaddress,json,os,re,subprocess,sys
from pathlib import Path
def network_for(target,network=None):
 """The address network of this gateway: fixed for `ru` and `nl`, given for a server of the list; never one of the two first."""
 if target in ('ru','nl'):
  assert network is None;return '10.84.0.0/16' if target=='ru' else '10.83.0.0/16'
 assert re.fullmatch(r'[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?',target) and target not in ('nl-amsterdam-1','nl-amsterdam-2')
 parsed=ipaddress.ip_network(network);second=int(str(parsed.network_address).split('.')[1])
 assert str(parsed)==network and parsed.prefixlen==16 and network.startswith('10.') and 0<second<255 and second not in (83,84)
 return network
if __name__=='__main__':
 root=Path('/opt/apps/family_connect/friends-awg');assert os.geteuid()==0 and root.is_dir() and not (root/'server.conf').exists()
 for name,digest in [('amneziawg-go','e7f00e47d6df853ade5dcd2fe79240f01ff897d75088c768316a444c27c87e0f'),('awg','906d6795af1dd4adee7b11bf1e7fa133d4795c8a8d6e2099b34a026f810a3278')]:
  assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest;os.chmod(root/name,0o755)
 assert len(sys.argv) in (2,3);network=network_for(*sys.argv[1:]);prefix=network.rsplit('.',2)[0]
 routes=json.loads(subprocess.check_output(['ip','-j','route'],text=True));assert not any(r.get('dst','').startswith(prefix+'.') for r in routes)
 external=next(r['dev'] for r in routes if r.get('dst')=='default')
 assert subprocess.run(['ip','link','show','fcopen31'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0
 raw=sys.stdin.read(8193);assert 0<len(raw)<=8192 and '[Peer]' not in raw
 os.chmod(root,0o700);os.umask(0o077);(root/'server.conf').write_text(raw)
 (root/'settings.json').write_text(json.dumps({'network':network,'address':prefix+'.0.1/16','external':external}))
 unit=Path('/etc/systemd/system/family-connect-friends-awg.service');assert not unit.exists()
 unit.write_text('''[Unit]
Description=Family Connect open test AWG3.1 gateway
After=network-online.target
Wants=network-online.target
[Service]
UMask=0077
ExecStart=/usr/bin/python3 /opt/apps/family_connect/friends-awg/awg-gateway.py run
Restart=on-failure
RestartSec=3
KillMode=mixed
TimeoutStopSec=90
NoNewPrivileges=true
ProtectHome=true
ProtectSystem=full
PrivateTmp=true
MemoryMax=256M
TasksMax=128
StandardOutput=null
StandardError=journal
[Install]
WantedBy=multi-user.target
''')
 subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','enable','--now',unit.name],check=True)
 print('Separate AWG3.1 service installed; awaiting handshake acceptance')
