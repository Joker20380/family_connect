"""Disposable Windows LocalSystem broker acceptance for a MESH session.

The worker is the stand-in from pilot/windows-mesh/worker. What runs for real is the service:
verified launch in a job, the framed pipes, the access-material owner with its protected
storage, MeshNetwork.ps1 on a Wintun adapter, the supervisor, the journal and the cleanup.
There is no MESH transport here. Routes and DNS are the scoped test ones, as in the TCP check.
"""
import base64,ctypes,http.client,http.server,json,os,secrets,socket,struct,subprocess,sys,threading,time,uuid
from pathlib import Path

assert sys.platform=='win32' and os.environ.get('GITHUB_ACTIONS')=='true'
host=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
exe=host/'FamilyConnect.exe';mesh=host/'mesh';root=Path(os.environ['ProgramData'])/'FamilyConnect'
plan_path=mesh/'stand-in-plan.json';log_path=mesh/'stand-in-log.jsonl';journal=root/'mesh-session.json'
STEPS=('connect-disconnect','worker-killed','session-dropped','retries-before-first-connection','lost-during-routes','access-refused',
 'family-refused','unknown-failure','cancel-connecting','cancel-access','service-killed','service-stopped','older-engine')
result={'steps':[],'passed':False};zero=time.monotonic()
def ps(code):
 p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; "+code+'; exit 0'],capture_output=True,text=True,timeout=100)
 if p.returncode:raise RuntimeError(p.stderr[-1800:])
 return p.stdout.strip()
def call(action,activation=None):
 # Windows named pipe, same framed JSON protocol as the UI.
 path=r'\\.\pipe\FamilyConnect.Broker.v1';deadline=time.monotonic()+20
 while True:
  try:f=open(path,'r+b',buffering=0);break
  except OSError:
   if time.monotonic()>deadline:raise
   time.sleep(.15)
 with f:
  raw=json.dumps({'action':action,'activation':activation}).encode();f.write(struct.pack('<i',len(raw))+raw)
  def read(n):
   data=b''
   while len(data)<n:
    chunk=f.read(n-len(data))
    if not chunk:raise OSError('Broker pipe closed')
    data+=chunk
   return data
  size=struct.unpack('<i',read(4))[0];assert 1<=size<=16384
  return json.loads(read(size))
# Everything the checks compare, in one PowerShell start. Lists are joined so that
# Windows PowerShell cannot change their JSON shape.
OBSERVE='; '.join([
 "$a=Get-NetAdapter -Name fcmesh0 -IncludeHidden -ErrorAction SilentlyContinue",
 "$o=[ordered]@{adapter='';addresses='';routes='';mtu4=0;mtu6=0;dns=''}",
 "if($a){$i=$a.ifIndex;$o.adapter=[string]$a.Status"
 ";$o.addresses=(@(Get-NetIPAddress -InterfaceIndex $i -ErrorAction SilentlyContinue | ForEach-Object {$_.IPAddress+'/'+$_.PrefixLength}) -join ' ')"
 ";$o.routes=(@(Get-NetRoute -InterfaceIndex $i -ErrorAction SilentlyContinue | ForEach-Object {$_.DestinationPrefix}) -join ' ')"
 ";$o.mtu4=[int](Get-NetIPInterface -InterfaceIndex $i -AddressFamily IPv4 -ErrorAction SilentlyContinue).NlMtu"
 ";$o.mtu6=[int](Get-NetIPInterface -InterfaceIndex $i -AddressFamily IPv6 -ErrorAction SilentlyContinue).NlMtu"
 ";$o.dns=(@((Get-DnsClientServerAddress -InterfaceIndex $i -AddressFamily IPv4 -ErrorAction SilentlyContinue).ServerAddresses) -join ' ')}",
 "$o.rules=(@(Get-DnsClientNrptRule | Where-Object {$_.DisplayName -eq 'FamilyConnect MESH fcmesh0'} | ForEach-Object {(@($_.Namespace) -join ',')+'='+(@($_.NameServers) -join ',')}) -join ' ')",
 "$o.stray=(@(Get-NetRoute | Where-Object {$_.DestinationPrefix -in @('198.18.0.1/32','fd79:fc:1::1/128')} | ForEach-Object {$_.DestinationPrefix}) -join ' ')",
 "$o.processes=(@(Get-CimInstance Win32_Process | Where-Object {$_.ExecutablePath -like '*\\mesh\\fc-mesh.exe' -or $_.ExecutablePath -like '*\\mesh\\xray.exe'} | ForEach-Object {$_.Name}) -join ' ')",
 "$o.defaults=(@(Get-NetRoute | Where-Object {$_.DestinationPrefix -in @('0.0.0.0/0','::/0')} | Sort-Object InterfaceIndex,DestinationPrefix,NextHop | ForEach-Object {''+$_.InterfaceIndex+' '+$_.DestinationPrefix+' '+$_.NextHop+' '+$_.RouteMetric}) -join '|')",
 "$o.servers=(@(Get-DnsClientServerAddress | Where-Object {$_.ServerAddresses.Count -gt 0} | Sort-Object InterfaceIndex,AddressFamily | ForEach-Object {''+$_.InterfaceIndex+' '+$_.AddressFamily+' '+($_.ServerAddresses -join ',')}) -join '|')",
 "$o.nrpt=(@(Get-DnsClientNrptRule | Sort-Object Name | ForEach-Object {''+$_.Name+' '+(@($_.Namespace) -join ',')+' '+(@($_.NameServers) -join ',')+' '+$_.DisplayName}) -join '|')",
 "$o | ConvertTo-Json -Compress"])
def observe():return json.loads(ps(OBSERVE))
def clean(label):
 assert not journal.exists(),label+': journal remains'
 seen=observe()
 assert not seen['adapter'] and not seen['stray'] and not seen['processes'] and not seen['rules'],label+': left behind '+json.dumps(seen)
 assert (seen['defaults'],seen['servers'],seen['nrpt'])==baseline,label+': network settings changed '+json.dumps(seen)
def plan(attempts=('ok',),materials='',delay=0,older=False):
 plan_path.write_text(json.dumps({'port':fixture.server_port,'attempts':list(attempts),'materials':materials,'delay_ms':delay,'older':older}))
 if log_path.exists():log_path.unlink()
def log():
 # What the stand-in was asked and did. A line still being written is left for the next read.
 entries=[]
 if not log_path.exists():return entries
 for line in log_path.read_text(encoding='utf-8').splitlines():
  try:entries.append(json.loads(line))
  except ValueError:break
 return entries
def events(name):return [e for e in log() if e.get('event')==name]
def asked():return ' '.join(e['action']+(':'+e['phase'] if 'phase' in e else '') for e in log() if e['mode']=='materials' and 'event' not in e)
def follow(done,timeout,trail):
 # Polls status until done(reply); trail keeps every change of (state, error, detail, notice).
 until=time.monotonic()+timeout;reply={}
 while time.monotonic()<until:
  try:reply=call('status')
  except OSError:time.sleep(.2);continue
  mark=[reply.get('state'),reply.get('error'),reply.get('detail'),reply.get('notice')]
  if reply.get('state') in ('pending','on'):assert reply.get('transport')=='mesh','A MESH session is reported as '+str(reply)
  if not trail or trail[-1][1:]!=mark:trail.append([round(time.monotonic()-zero,1)]+mark)
  if done(reply):return reply
  time.sleep(.1)
 raise RuntimeError('Timed out after '+json.dumps(trail[-14:])+', last '+json.dumps(reply))
on=lambda reply:reply.get('state')=='on'
idle=lambda reply:reply.get('state') not in ('pending','on')
reconnecting=lambda reply:reply.get('error')=='mesh-reconnecting'
def stages(trail):
 seen=[]
 for mark in trail:
  if mark[4] and (not seen or seen[-1]!=mark[4]):seen.append(mark[4])
 return seen
def reasons(trail):
 seen=[]
 for mark in trail:
  if mark[2] and (not seen or seen[-1]!=[mark[2],mark[3]]):seen.append([mark[2],mark[3]])
 return seen
def step(name):
 row={'step':name,'clean':False};result['steps'].append(row);return row
def connect(row):
 reply=call('friends-connect-mesh')
 assert reply.get('ok') and reply['state']=='pending' and reply['transport']=='mesh' and reply.get('meshAvailable') is True,str(reply)
 first=call('status');assert first['state']=='pending' and first.get('error') is None and first.get('detail') is None,'A new connection shows an older result: '+str(first)
 row['trail']=[];return row['trail']
def traffic(row):
 answer=socket.getaddrinfo(uuid.uuid4().hex+'.fcmesh-ci.invalid',fixture.server_port,socket.AF_UNSPEC,socket.SOCK_STREAM)
 assert {'198.18.0.1','fd79:fc:1::1'}<={a[4][0] for a in answer},'Name not resolved through the adapter: '+str(answer)
 row['dns']=row.get('dns',0)+1
 for target,source,counter in [('198.18.0.1','10.79.1.2','http4'),('fd79:fc:1::1','fd79:fc:1::2','http6')]:
  for _ in range(3):
   c=http.client.HTTPConnection(target,fixture.server_port,timeout=7,source_address=(source,0))
   try:c.request('GET','/');r=c.getresponse();assert r.status==200 and r.read()==token;row[counter]=row.get(counter,0)+1
   finally:c.close()
def established(row):
 reply=call('status')
 assert reply['state']=='on' and reply['transport']=='mesh' and reply.get('error') is None and reply.get('notice') is None and reply.get('detail') is None,str(reply)
 assert json.loads(journal.read_text())=={'version':1,'adapter':'fcmesh0'},'Journal does not name the adapter'
 seen=observe();row['adapter']=seen['adapter']
 assert seen['adapter'],'No adapter: '+json.dumps(seen)
 assert {'10.79.1.2/32','fd79:fc:1::2/128'}<=set(seen['addresses'].split()),'Addresses: '+json.dumps(seen)
 assert {'198.18.0.1/32','fd79:fc:1::1/128'}<=set(seen['routes'].split()),'Routes: '+json.dumps(seen)
 assert seen['mtu4']==1280 and seen['mtu6']==1280 and seen['dns'].split()==['198.18.0.1'],'Interface settings: '+json.dumps(seen)
 assert seen['rules']=='.fcmesh-ci.invalid=198.18.0.1','DNS rule: '+json.dumps(seen)
 assert seen['defaults']==baseline[0],'Default routes changed while connected'
 traffic(row)
def disconnect(row,label):
 reply=call('disconnect');assert reply.get('ok') and reply.get('transport')=='mesh',str(reply)
 reply=follow(idle,90,row['trail']);assert reply['state']=='inactive' and reply.get('error') is None and reply.get('detail') is None,str(reply)
 clean(label);row['clean']=True
def other(expected):
 # What a second account of this computer sees of someone else's session.
 assert api.ImpersonateLoggedOnUser(other_token),'Test account impersonation failed'
 try:
  reply=call('status')
  assert reply['state']==expected and reply.get('error') is None and reply.get('notice') is None and reply.get('detail') is None,'Another account sees '+str(reply)
  if expected=='other-user':assert call('disconnect')['error']=='other-user' and call('friends-connect-mesh')['error']=='other-user','Another account controls the session'
 finally:api.RevertToSelf()
def kill_worker():
 ps("Get-CimInstance Win32_Process | Where-Object {$_.ExecutablePath -like '*\\mesh\\fc-mesh.exe'} | ForEach-Object {Stop-Process -Id $_.ProcessId -Force}")

fixture=None;udp=None;installed=False;dns_stop=threading.Event();account=None;other_token=None
try:
 assert not ps('Get-Service FamilyConnectBroker -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name'),'Refuse existing service'
 assert not root.exists(),'Refuse existing store'
 assert (mesh/'fc-mesh.exe').is_file() and (mesh/'xray.exe').is_file() and (mesh/'wintun.dll').is_file(),'Stand-in worker folder incomplete'
 seen=observe();assert not seen['adapter'] and not seen['stray'] and not seen['rules'],'Refuse existing MESH network settings: '+json.dumps(seen)
 baseline=(seen['defaults'],seen['servers'],seen['nrpt'])
 loopback=int(ps("(Get-NetIPAddress -IPAddress '127.0.0.1' -AddressFamily IPv4).InterfaceIndex"))
 token=secrets.token_hex(16).encode()
 class Handler(http.server.BaseHTTPRequestHandler):
  def do_GET(self):
   self.send_response(200);self.send_header('Content-Length',str(len(token)));self.end_headers();self.wfile.write(token)
  def log_message(self,*args):pass
 # The stand-in's engine sends TCP and UDP to one port: reserve both before serving either.
 for attempt in range(32):
  fixture=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
  udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
  try:udp.bind(('127.0.0.1',fixture.server_port))
  except OSError as error:
   udp.close();udp=None;fixture.server_close();fixture=None
   if getattr(error,'winerror',None) not in (10013,10048) or attempt==31:raise
  else:break
 udp.settimeout(.3)
 threading.Thread(target=fixture.serve_forever,daemon=True).start()
 def dns_loop():
  while not dns_stop.is_set():
   try:data,addr=udp.recvfrom(4096)
   except socket.timeout:continue
   except OSError:return
   try:
    pos=12
    while data[pos]:pos+=data[pos]+1
    pos+=1;kind=struct.unpack('!H',data[pos:pos+2])[0];question=data[12:pos+4]
    value=socket.inet_pton(socket.AF_INET,'198.18.0.1') if kind==1 else socket.inet_pton(socket.AF_INET6,'fd79:fc:1::1') if kind==28 else None
    answer=b'' if value is None else b'\xc0\x0c'+struct.pack('!HHIH',kind,1,0,len(value))+value
    udp.sendto(data[:2]+struct.pack('!HHHHH',0x8180,1,int(value is not None),0,0)+question+answer,addr)
   except (IndexError,struct.error):continue
 threading.Thread(target=dns_loop,daemon=True).start()
 # The anchor only has to be well formed: the stand-in verifies nothing with it.
 (host/'update.pub').write_text(base64.b64encode(secrets.token_bytes(32)).decode())
 plan()
 installed=True;subprocess.run([str(exe),'/install-service'],check=True,timeout=60)
 # A second local account, for what the pipe shows to someone who does not own the session.
 from ctypes import wintypes
 candidate='fcmeshci'+uuid.uuid4().hex[:6];password=secrets.token_urlsafe(24)+'aA1!'
 class UserInfo(ctypes.Structure):
  _fields_=[('name',wintypes.LPWSTR),('password',wintypes.LPWSTR),('age',wintypes.DWORD),('privilege',wintypes.DWORD),('home',wintypes.LPWSTR),('comment',wintypes.LPWSTR),('flags',wintypes.DWORD),('script',wintypes.LPWSTR)]
 net=ctypes.WinDLL('netapi32');net.NetUserAdd.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,ctypes.c_void_p,ctypes.POINTER(wintypes.DWORD)]
 info=UserInfo(candidate,password,0,1,None,None,0x10201,None);parameter=wintypes.DWORD()
 code=net.NetUserAdd(None,1,ctypes.byref(info),ctypes.byref(parameter));assert code==0,'Test account creation code='+str(code)
 account=candidate
 net.NetLocalGroupAddMembers.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
 member=ctypes.c_wchar_p(account);code=net.NetLocalGroupAddMembers(None,'Users',3,ctypes.byref(member),1)
 assert code in (0,1378),'Test account group code='+str(code)
 api=ctypes.WinDLL('advapi32',use_last_error=True);other_token=wintypes.HANDLE()
 api.LogonUserW.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
 api.ImpersonateLoggedOnUser.argtypes=[wintypes.HANDLE]
 assert api.LogonUserW(account,'.',password,2,0,ctypes.byref(other_token)), 'Test account logon code='+str(ctypes.get_last_error())

 # The service offers MESH with the worker it was built with, and only to a device with an identity.
 reply=call('status');assert reply['state']=='inactive' and reply.get('meshAvailable') is True and reply.get('error') is None,str(reply)
 reply=call('friends-connect-mesh');assert not reply['ok'] and reply.get('error')=='access_rejected','MESH started without a device identity: '+str(reply)
 assert not journal.exists() and not log_path.exists(),'A refused connection started something'
 reply=call('friends-create');assert reply.get('ok'),str(reply)

 # 1. A connection from nothing: stages, adapter settings, traffic, what is stored, a clean end.
 row=step('connect-disconnect');plan();started=time.monotonic();trail=connect(row)
 follow(on,150,trail);row['connect_seconds']=round(time.monotonic()-started,1)
 assert stages(trail)==['mesh-access','mesh-transport','mesh-routes'],'Stages: '+json.dumps(trail)
 row['routes_seconds']=round(trail[-1][0]-next(mark[0] for mark in trail if mark[4]=='mesh-routes'),1)
 established(row);other('other-user')
 assert call('connect-tcp')['error']=='busy' and call('friends-connect-mesh')['error']=='busy' and call('connect-http2')['error']=='busy','A second connection was accepted'
 assert asked()=='receipt:restart refresh inspect receipt:import ack','Access material: '+asked()
 entries=log();launched,=[e for e in entries if e.get('event')=='launched'];begun,=[e for e in entries if e.get('event')=='start'];routed,=[e for e in entries if e.get('event')=='routed']
 nonce=next(e['nonce'] for e in entries if e.get('action')=='refresh' and 'event' not in e)
 assert all(e['input_closed'] for e in entries if e['mode']=='materials' and 'event' not in e),'An access-material command did not end its input'
 # The worker gets a fixed environment and folder, never the caller's.
 allowed={name.upper() for name in ('SystemDrive','ProgramData','ALLUSERSPROFILE','ProgramFiles','ProgramFiles(x86)','ProgramW6432','CommonProgramFiles',
  'CommonProgramFiles(x86)','CommonProgramW6432','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','PUBLIC','COMPUTERNAME','PROCESSOR_ARCHITECTURE',
  'PROCESSOR_IDENTIFIER','PROCESSOR_LEVEL','PROCESSOR_REVISION','NUMBER_OF_PROCESSORS','OS','SystemRoot','WINDIR','ComSpec','PATH')}
 assert set(launched['environment'])<=allowed and {'SYSTEMROOT','PATH'}<=set(launched['environment']),'Worker environment: '+json.dumps(launched['environment'])
 assert os.path.normcase(launched['path'])==os.path.normcase(os.path.join(os.environ['SystemRoot'],'System32')),'Worker PATH: '+launched['path']
 assert os.path.normcase(os.path.realpath(launched['directory']))==os.path.normcase(os.path.realpath(mesh)),'Worker folder: '+launched['directory']
 assert begun['attempt']==1 and begun['profile']=='P0' and begun['resolver']=='1.1.1.1:53' and begun['underlying_index']==loopback and 1<=begun['budget_ms']<=200000,'Start: '+json.dumps(begun)
 assert begun['nonce']==nonce and begun['readiness_owner'] and begun['identity_bytes']==64 and begun['anchor_bytes']==32,'Start material: '+json.dumps(begun)
 # The service says "routed" only when the adapter already has its addresses.
 assert {'10.79.1.2','fd79:fc:1::2'}<={a.split('/')[0] for a in routed['addresses']},'Routed before the addresses: '+json.dumps(routed)
 stored=list(root.glob('*.mesh.dpapi'));receipts=list(root.glob('*.mesh-receipt.dpapi'))
 assert len(stored)==1 and len(receipts)==1,'Stored access material: '+str([p.name for p in root.iterdir()])
 blob=stored[0].read_bytes();assert b'stand_in' not in blob and nonce.encode() not in blob,'Access material is stored unprotected'
 stored=list(root.glob('*.mesh-meetings.dpapi'));assert len(stored)==1 and b'stand_in' not in stored[0].read_bytes(),'What the worker tells of its meetings is not stored protected'
 assert begun['meetings']==0,'A first connection knows of meetings: '+json.dumps(begun)
 disconnect(row,'connect-disconnect');assert len(events('stop'))==1,'The worker was not stopped by command'

 # 2. The worker process dies while connected: the session says so, cleans up and reconnects by itself.
 row=step('worker-killed');plan();trail=connect(row);follow(on,150,trail);established(row)
 assert asked()=='refresh inspect','Stored access material was not reused: '+asked()
 kill_worker();reply=follow(reconnecting,60,trail)
 assert reply['state']=='pending' and reply.get('detail')=='WORKER_EXITED',str(reply)
 other('other-user');follow(on,150,trail);established(row)
 begun=events('start');assert [e['attempt'] for e in begun]==[1,2] and all(e['nonce']==nonce for e in begun),'Attempts: '+json.dumps(begun)
 disconnect(row,'worker-killed')

 # 3. The worker reports that the connection is lost: it is stopped politely, then the same recovery.
 row=step('session-dropped');plan(('drop:NETWORK_TIMEOUT','ok'));trail=connect(row);follow(on,150,trail)
 reply=follow(reconnecting,60,trail);assert reply['state']=='pending' and reply.get('detail')=='NETWORK_TIMEOUT',str(reply)
 follow(on,150,trail);established(row)
 assert len(events('stop'))==1 and [e['attempt'] for e in events('start')]==[1,2],'A worker that reported a failure was not stopped by command'
 kept=[e['meetings'] for e in events('start')];assert kept[0]>0 and kept[1]==kept[0]+2,'The next worker does not know the end of the last one: '+str(kept)
 disconnect(row,'session-dropped')

 # 4. Attempts that fail before any connection: an ended process (what the accepted worker does today
 #    when its dial is refused) and a reported timeout are named, retried, and the third attempt connects.
 row=step('retries-before-first-connection');plan(('exit','fail:NETWORK_TIMEOUT','ok'));trail=connect(row);follow(on,200,trail)
 assert reasons(trail)==[['mesh-retrying','WORKER_EXITED'],['mesh-retrying','NETWORK_TIMEOUT']],'Reasons: '+json.dumps(trail)
 established(row);assert [e['attempt'] for e in events('start')]==[1,2,3]
 disconnect(row,'retries-before-first-connection')

 # 5. The session ends after the service has set its routes and said so, before the worker is connected.
 #    The accepted worker reports that as UNKNOWN. It is not a refusal: the routes of the lost attempt are
 #    removed and the next attempt connects.
 row=step('lost-during-routes');plan(('lose:UNKNOWN','ok'));trail=connect(row);follow(on,200,trail)
 assert reasons(trail)==[['mesh-retrying','ROUTING_INTERRUPTED']],'Reasons: '+json.dumps(trail)
 established(row)
 assert [e['attempt'] for e in events('start')]==[1,2] and len(events('routed'))==2 and len(events('stop'))==1,'Attempts: '+json.dumps(log()[-20:])
 disconnect(row,'lost-during-routes')

 # 6-8. Refusals end the session at once, keep their reason for the owner only and leave nothing behind.
 for name,arguments,error,detail,starts in (
  ('access-refused',dict(materials='AUTHORIZATION_REJECTED'),'mesh-access-denied','AUTHORIZATION_REJECTED',0),
  ('family-refused',dict(attempts=('fail:FAMILY_REJECTED',)),'mesh-access-denied','FAMILY_REJECTED',1),
  ('unknown-failure',dict(attempts=('fail:STAND_IN_UNKNOWN',)),'mesh-session-failed','AUTH_OR_STARTUP_FAILED',1)):
  row=step(name);plan(**arguments);trail=connect(row);reply=follow(idle,120,trail)
  assert reply['state']=='inactive' and reply.get('error')==error and reply.get('detail')==detail and reply.get('notice') is None,str(reply)
  assert len(events('start'))==starts and not reasons(trail[:-1]),'A refusal was retried: '+json.dumps(trail)
  other('inactive');clean(name)
  reply=call('status');assert reply.get('error')==error and reply.get('detail')==detail,'The result of a refused connection was not kept: '+str(reply)
  row['clean']=True

 # 9. Disconnect while the transport is still connecting.
 row=step('cancel-connecting');plan(('hold',));trail=connect(row)
 follow(lambda reply:reply.get('notice')=='mesh-transport',120,trail);time.sleep(1.5)
 started=time.monotonic();disconnect(row,'cancel-connecting');row['seconds']=round(time.monotonic()-started,1)
 assert len(events('start'))==1 and len(events('stop'))==1,'The connecting worker was not stopped'

 # 10. Disconnect while access material is being fetched: the fetch is ended, not waited for.
 row=step('cancel-access');plan(delay=40000);trail=connect(row);until=time.monotonic()+90
 while not events('delaying'):
  assert time.monotonic()<until,'The fetch did not start';time.sleep(.2)
 started=time.monotonic();disconnect(row,'cancel-access');row['seconds']=round(time.monotonic()-started,1)
 assert row['seconds']<25 and not events('start'),'Disconnect waited for the fetch: '+str(row['seconds'])

 # 11. The service process is killed while connected: its job ends the worker, the restarted
 #     service finds the journal and removes what was left.
 row=step('service-killed');plan();trail=connect(row);follow(on,150,trail);established(row);kept=events('start')[0]['meetings']+1
 ps("$s=Get-CimInstance Win32_Service -Filter \"Name='FamilyConnectBroker'\"; Stop-Process -Id $s.ProcessId -Force")
 time.sleep(2);reply=follow(lambda reply:reply.get('state')=='inactive',150,trail);assert reply.get('error') is None,str(reply)
 clean('service-killed');row['clean']=True

 # 12. A new service process reconciles once, reuses the stored material, and a service stop ends the session cleanly.
 row=step('service-stopped');plan();trail=connect(row);follow(on,150,trail);established(row)
 assert asked()=='receipt:restart refresh inspect','After a restart: '+asked()
 begun,=events('start');assert begun['nonce']==nonce and begun['meetings']==kept,'What was stored did not survive the restart: '+json.dumps(begun)
 ps('Stop-Service FamilyConnectBroker');clean('service-stopped');ps('Start-Service FamilyConnectBroker')
 reply=follow(lambda reply:reply.get('state')=='inactive',150,trail);assert reply.get('error') is None,str(reply)
 row['clean']=True

 # 13. A program built with the worker of an older engine, which knows no meetings and refuses their
 #     field: it connects as before, and what a newer worker has told stays stored.
 row=step('older-engine');before=stored[0].read_bytes();plan(older=True);trail=connect(row);follow(on,150,trail);established(row)
 begun,=events('start');assert not events('rejected') and begun['attempt']==1 and begun['meetings']==0,'An older worker was given meetings: '+json.dumps(log()[-20:])
 disconnect(row,'older-engine');assert stored[0].read_bytes()==before,'An older worker changed what is stored of the meetings'

 reply=call('status');assert reply['state']=='inactive' and reply.get('error') is None and reply.get('meshAvailable') is True,str(reply)
 result['passed']=tuple(row['step'] for row in result['steps'])==STEPS and all(row['clean'] for row in result['steps']) and \
  all(row.get('http4',0)>=3 and row.get('http6',0)>=3 and row.get('dns',0)>=1 for row in result['steps'] if row['step'] not in STEPS[5:10])
except Exception as error:
 import traceback
 result.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 # What helps to tell the service from the stand-in when this fails.
 try:result['stand_in_log']=log()[-60:]
 except Exception:pass
 for name in ('session-network-error.txt','session-host-error.txt'):
  try:result[name]=(host/name).read_text(errors='replace')[-3000:]
  except OSError:pass
 raise
finally:
 try:
  if installed:subprocess.run([str(exe),'/remove-service'],check=True,timeout=180)
 finally:
  if other_token and other_token.value:
   ctypes.windll.kernel32.CloseHandle(other_token)
  if account:
   net.NetUserDel.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR]
   assert net.NetUserDel(None,account)==0,'Test account deletion failed'
  dns_stop.set()
  if udp:udp.close()
  if fixture:fixture.shutdown();fixture.server_close()
  out.write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)
assert result['passed']
