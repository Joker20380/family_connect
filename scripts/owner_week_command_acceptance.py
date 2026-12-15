"""Semantic command evidence. Transport acknowledgements are never authority."""

import ast
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import time

from scripts import owner_week_preflight as preflight
from scripts import owner_week_adapter as adapter
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition
from scripts import owner_week_process_evidence as processes
from scripts import owner_week_lifecycle_reader as lifecycle_reader


SCHEMA = 'fc-owner-native-command-readback-v1'
ISSUANCE_READBACK = r'''
path=cr_audit()/'native-issuance-evidence.json'
proof=None
if os.path.lexists(path):
 before=binding(path);record=cr_json(path);after=binding(path)
 require(before==after,'NATIVE_ISSUANCE_FILE_CHANGED')
 proof=dict(record=record,before=before,after=after)
print(json.dumps(dict(proof=proof,read_only=True)))
'''
CONSUMER_UNITS_READBACK = r'''
deadline=time.monotonic()+10
writers=('family-connect-credential-renewal.service','family-connect-restricted-directory-sync.service')
while True:
 units={unit:cr_validate_unit(unit,stage,installed) for unit in CR_UNITS}
 timer_states={unit:cr_state(unit) for unit in CR_TIMERS}
 if installed:break
 after={unit:cr_validate_unit(unit,stage,False) for unit in writers}
 samples=[units[unit] for unit in writers]+list(after.values())
 require(all(value['ActiveState']!='failed' for value in samples),'CONSUMER_SNAPSHOT_WRITER_FAILED')
 if all(value['ActiveState']=='inactive' and value['SubState']=='dead' and value['MainPID']=='0' for value in samples):
  require(all(value['Result']=='success' and value['ExecMainStatus']=='0' for value in samples),'CONSUMER_SNAPSHOT_WRITER_FAILED')
  units.update(after)
  break
 require(time.monotonic()<deadline,'CONSUMER_SNAPSHOT_WRITER_BUSY')
 time.sleep(.1)
'''
CONSUMERS_READBACK = r'''
audit=cr_audit();manifest=cr_manifest();stage=cr_json(audit/'staged.json')
installed=P['installed']
names=('stage-intent','consumer-prestate.private','timer-prestate.private','staged')
records={name:cr_json(audit/(name+'.json')) for name in names}
records['manifest']=manifest
record_bindings={name:binding(audit/(name+'.json')) for name in records}
def native_metadata(path):
 metadata=Path(path).lstat()
 return dict(path=str(path),uid=metadata.st_uid,gid=metadata.st_gid,mode=stat.S_IMODE(metadata.st_mode),
  inode=metadata.st_ino,device=metadata.st_dev,nlink=metadata.st_nlink,
  directory=stat.S_ISDIR(metadata.st_mode),regular=stat.S_ISREG(metadata.st_mode))
directories={path:dict(metadata=native_metadata(path),children=sorted(child.name for child in Path(path).iterdir()))
 for path in [*manifest['roots'].values(),manifest['load_view'],str(Path(manifest['load_view'])/Path(manifest['roots']['load']).name)]}
files={path:dict(binding=binding(path),metadata=native_metadata(path)) for path in manifest['files']}
view_files={entry['path']:dict(binding=binding(entry['path']),metadata=native_metadata(entry['path']))
 for entry in stage['load_view_files']}
''' + CONSUMER_UNITS_READBACK + r'''
live={unit:cr_live(unit,stage,manifest) for unit in (CR_LOAD,CR_HTTP)} if installed else {}
original_directories={role:cr_dir(path) for role,path in P['plan']['carriers']['roots'].items()}
original_directories['load_view']=cr_dir(P['plan']['predecessor']['load_view'])
observation=dict(operation=P['plan']['operation'],plan_sha256=P['plan']['_sha256'],read_only=True,
 observed_at=int(time.time()),monotonic_ns=time.monotonic_ns(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
 records=records,record_bindings=record_bindings,directories=directories,original_directories=original_directories,
 files=files,view_files=view_files,units=units,unit_uids={unit:cr_unit_uid(state) for unit,state in units.items()},live=live,
 controller_binding=binding(stage['controller_binding']['path']),application_binding=binding(stage['application_binding']['path']),
 timers=timer_states,
 dropins={unit:binding(path) for unit,path in stage['dropins'].items()} if installed else {})
'''

QUALIFICATION_READBACK = r'''
qualification=cr_json(audit/'qualification.json')
pending=cr_json(audit/'qualification-successor-pending.json')
intent=cr_json(audit/'qualification-successor-intent.json')
attempts=[]
for path in sorted(audit.glob('qualification-*.json')):
 record=cr_json(path)
 if record.get('result')!='PROBE_EXIT_RECORDED':continue
 prefix=record['evidence_prefix']
 require(re.fullmatch('qualification-(root|root-directory|load|http)-[0-9]+',prefix) is not None,'PROBE_EVIDENCE_PATH')
 attempts.append(dict(record=record,record_binding=binding(path),
  stdout_b64=base64.b64encode(secure_read(audit/(prefix+'.stdout'))).decode(),
  stderr_b64=base64.b64encode(secure_read(audit/(prefix+'.stderr'))).decode(),
  stdout_binding=binding(audit/(prefix+'.stdout')),stderr_binding=binding(audit/(prefix+'.stderr'))))
observation['qualification']=dict(final=qualification,pending=pending,intent=intent,attempts=attempts,
 bindings={name:binding(audit/(name+'.json')) for name in ('qualification','qualification-successor-pending','qualification-successor-intent')})
probe_units={}
for kind in ('root','root-directory','load','http','load-successor-loadretry'):
 suffix=kind+'-successor' if kind!='load-successor-loadretry' else kind
 name='fc-qual-'+P['plan']['operation']+'-'+suffix+'.service'
 current=unit_state(name,['LoadState','ActiveState','MainPID','ControlGroup'])
 group=current.get('ControlGroup','')
 require(not group or (group.startswith('/system.slice/') and '..' not in group),'PROBE_CGROUP_SCOPE')
 current['cgroup_pids']=[] if not group else [pid for path in (Path('/sys/fs/cgroup')/group.lstrip('/')).rglob('cgroup.procs') for pid in path.read_text().split()]
 probe_units[name]=current
observation['qualification']['units']=probe_units
'''

SWITCH_READBACK = r'''
names=('rebind-launch-intent','rebind-worker-entered','rebind-prestate.private','timers-hold-intent','timers-held',
 'actual-switch-intent','actual-http-switch-intent','overrides-intent','load-rebound','http-stop-intent',
 'http-old-stopped','http-start-intent','http-rebound','consumers-rebound')
names=(*names,*('override-applied-'+unit for unit in CR_UNITS))
switch_records={name:cr_json(audit/(name+'.json')) for name in names}
worker=audit/'rebind-worker.py'
previous=switch_records['rebind-prestate.private']['units']
observation['switch']=dict(records=switch_records,
 bindings={name:binding(audit/(name+'.json')) for name in names},
 worker_b64=base64.b64encode(secure_read(worker)).decode(),worker_binding=binding(worker),
 old_processes={unit:os.path.exists('/proc/'+previous[unit]['state']['MainPID']) for unit in (CR_LOAD,CR_HTTP)},
 contradictions=[name for name in ('rebind-refused','pre-cutover-timers-restored') if os.path.lexists(audit/(name+'.json'))])
'''

GRANTS_READBACK = r'''
plan=P['plan'];node=P['node'];audit=Path(plan['paths']['grants_audit'])
def command_stat(path):
 metadata=Path(path).lstat()
 return dict(uid=metadata.st_uid,gid=metadata.st_gid,mode=stat.S_IMODE(metadata.st_mode),
  inode=metadata.st_ino,device=metadata.st_dev,directory=stat.S_ISDIR(metadata.st_mode),
  regular=stat.S_ISREG(metadata.st_mode),nlink=metadata.st_nlink)
intent=json.loads(secure_read(audit/'grant-intent.json'))
files={}
for entry in intent['entries']:
 path=entry['path'];before=audit/(str(entry['index'])+'-before');after=audit/(str(entry['index'])+'-after')
 files[path]=dict(current=binding(path),metadata=command_stat(path),
  before=binding(before),after=binding(after),
  line_hashes=[hashlib.sha256(line).hexdigest() for line in secure_read(path).splitlines()])
properties=['Id','LoadState','ActiveState','SubState','UnitFileState','FragmentPath','ExecStart','TimersCalendar','Triggers','MainPID','InvocationID']
units={suffix:unit_state(plan['paths']['grant_expiry_base']+suffix,properties) for suffix in ('.service','.timer')}
unit_files={suffix:dict(binding=binding(value['FragmentPath']),metadata=command_stat(value['FragmentPath']))
 for suffix,value in units.items()}
print(json.dumps(dict(operation=plan['operation'],plan_sha256=plan['_sha256'],node=node,
 observed_at=int(time.time()),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
 monotonic_ns=time.monotonic_ns(),audit=command_stat(audit),intent=intent,
 intent_binding=binding(audit/'grant-intent.json'),files=files,units=units,unit_files=unit_files,
 cleanup=binding(audit/'grant_cleanup.py'),read_only=True)))
'''

LOGIN_READBACK = r'''
import hashlib,json,os,stat,sys,time
from pathlib import Path
request=json.load(sys.stdin)
path=Path(request['script'])
descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
try:
 metadata=os.fstat(descriptor)
 if not (stat.S_ISREG(metadata.st_mode) and metadata.st_nlink==1 and metadata.st_uid==os.geteuid()
  and stat.S_IMODE(metadata.st_mode)==0o400):raise RuntimeError('LOGIN_READER_SOURCE_METADATA')
 with os.fdopen(descriptor,'rb',closefd=False) as stream:source=stream.read(1<<20)
 if hashlib.sha256(source).hexdigest()!=request['source_sha256']:raise RuntimeError('LOGIN_READER_SOURCE_CHANGED')
finally:os.close(descriptor)
namespace=dict(__name__='_independent_owner_login_readback',__file__=str(path))
exec(compile(source,str(path),'exec'),namespace)
status=namespace['installed_status']()
process=namespace['r1_owner_process']()
paths=namespace['r2_paths']()
intent=json.loads(namespace['read_file'](namespace['r2_catalog_intent_path']())[0])
settings=json.loads(namespace['read_file'](paths['settings'])[0])
actual={name:namespace['r2_resource'](target) for name,target in paths.items()}
config=namespace['PLAN_DIR']/'owner-package/owner.json'
print(json.dumps(dict(operation=namespace['OPERATION'],plan_sha256=namespace['PLAN_SHA'],read_only=True,
 observed_at=int(time.time()),monotonic_ns=time.monotonic_ns(),
 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),status=status,
 process=process,intent=intent,settings=settings,actual_resources=actual,
 script_binding=namespace['binding'](path),config_binding=namespace['binding'](config))))
'''


ROUTE_PREPARE_READBACK = r'''
plan=P['plan'];paths=plan['paths'];audit=Path(paths['audit']);package=Path(paths['guard_package'])
def route_metadata(path):
 metadata=Path(path).lstat()
 return dict(uid=metadata.st_uid,gid=metadata.st_gid,mode=stat.S_IMODE(metadata.st_mode),
  inode=metadata.st_ino,device=metadata.st_dev,directory=stat.S_ISDIR(metadata.st_mode),
  regular=stat.S_ISREG(metadata.st_mode),socket=stat.S_ISSOCK(metadata.st_mode),nlink=metadata.st_nlink)
def route_file(path):return dict(binding=binding(path),metadata=route_metadata(path))
operation=json.loads(secure_read(audit/'route-operation-intent.json'))
installation=json.loads(secure_read(audit/'route-install-intent.json'))
names=[*paths['socket_units'].values(),*paths['proxy_units'].values(),paths['expiry_base']+'.service',paths['expiry_base']+'.timer']
properties=['Id','LoadState','ActiveState','SubState','UnitFileState','FragmentPath','ExecStart','Listen','TimersCalendar','Triggers','MainPID','InvocationID','NeedDaemonReload']
units={name:unit_state(name,properties) for name in names}
files={path:route_file(path) for path in P['files']}
unit_files={name:route_file(value['FragmentPath']) for name,value in units.items()}
sockets={node:route_metadata(path) for node,path in paths['sockets'].items()}
directories={str(path):route_metadata(path) for path in (audit,package,audit/'sessions')}
require(units=={name:unit_state(name,properties) for name in names},'ROUTE_UNITS_CHANGED_DURING_READBACK')
require(sockets=={node:route_metadata(path) for node,path in paths['sockets'].items()},'ROUTE_SOCKETS_CHANGED_DURING_READBACK')
print(json.dumps(dict(operation=plan['operation'],plan_sha256=plan['_sha256'],read_only=True,
 observed_at=int(time.time()),monotonic_ns=time.monotonic_ns(),
 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),operation_intent=operation,
 install_intent=installation,files=files,unit_files=unit_files,units=units,sockets=sockets,directories=directories)))
'''


OWNER_FORWARD_READBACK = r'''
import hashlib,json,os,re,select,shlex,stat,subprocess,sys,time
from pathlib import Path
request=json.load(sys.stdin);plan=request['plan'];package=Path(plan['local']['root'])/'owner-package'
def require(value,reason):
 if not value:raise RuntimeError(reason)
def owner_file(path):
 descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  metadata=os.fstat(descriptor)
  require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink==1 and metadata.st_uid==os.geteuid(),'OWNER_FILE_METADATA')
  with os.fdopen(os.dup(descriptor),'rb') as stream:raw=stream.read(1<<20)
  require(metadata.st_size==len(raw),'OWNER_FILE_SIZE')
  return raw,dict(path=str(path),uid=metadata.st_uid,gid=metadata.st_gid,mode=stat.S_IMODE(metadata.st_mode),sha256=hashlib.sha256(raw).hexdigest(),inode=metadata.st_ino)
 finally:os.close(descriptor)
def owner_state():
 result=subprocess.run(['/usr/bin/systemctl','--user','show',plan['paths']['owner_unit'],'--no-pager','-p',
  'Id,LoadState,ActiveState,SubState,MainPID,InvocationID,FragmentPath,ExecStart,ControlGroup,NeedDaemonReload'],capture_output=True,timeout=10,check=True)
 return dict(line.split('=',1) for line in result.stdout.decode().splitlines() if '=' in line)
def owner_process(pid):
 process=Path('/proc')/str(pid)
 require(process.stat().st_uid==os.geteuid(),'OWNER_PROCESS_UID')
 fields=(process/'stat').read_text().rsplit(')',1)[1].split()
 return dict(pid=pid,start_ticks=int(fields[19]),parent_pid=int(fields[1]),
  argv=[value.decode() for value in (process/'cmdline').read_bytes().split(b'\0') if value],
  cgroup=(process/'cgroup').read_text().strip())
runtime,runtime_binding=owner_file(package/'continuity_transport.py')
config_raw,config_binding=owner_file(package/'owner.json')
package_meta=package.lstat()
require(stat.S_ISDIR(package_meta.st_mode) and package_meta.st_uid==os.geteuid() and
 package_meta.st_gid==os.getegid() and stat.S_IMODE(package_meta.st_mode)==0o700,'OWNER_PACKAGE_METADATA')
require(runtime_binding['sha256']==plan['runtime']['sha256'] and config_binding['sha256']==request['config_sha256'],'OWNER_SOURCE_CHANGED')
namespace=dict(__name__='_independent_owner_runtime',__file__=str(package/'continuity_transport.py'))
exec(compile(runtime,str(package/'continuity_transport.py'),'exec'),namespace)
config=json.loads(config_raw);state=owner_state();pid=int(state['MainPID']);handle=os.pidfd_open(pid)
try:
 process=owner_process(pid)
 children=(Path('/proc')/str(pid)/'task'/str(pid)/'children').read_text().split()
 require(len(children)==1,'OWNER_SSH_CHILD_NOT_UNIQUE')
 child_pid=int(children[0]);child_handle=os.pidfd_open(child_pid)
 try:
  child=owner_process(child_pid);remote=shlex.split(child['argv'][-1])
  require(remote[-2]=='--token' and re.fullmatch(r'[a-f0-9]{32}',remote[-1]),'OWNER_TOKEN_SCOPE')
  token=remote[-1]
  require(child['argv']==namespace['owner_command'](config,token),'OWNER_SSH_ARGUMENTS_CHANGED')
  fragment_raw,fragment=owner_file(Path(state['FragmentPath']))
  require(owner_state()==state and owner_process(pid)==process and owner_process(child_pid)==child,'OWNER_PROCESS_CHANGED')
  poller=select.poll();poller.register(handle,select.POLLIN);poller.register(child_handle,select.POLLIN)
  require(not poller.poll(0),'OWNER_PROCESS_EXITED')
  print(json.dumps(dict(observed_at=int(time.time()),monotonic_ns=time.monotonic_ns(),
   boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),state=state,process=process,
   child=child,session_token=token,runtime=runtime_binding,config=config_binding,unit_file=fragment,read_only=True)))
 finally:os.close(child_handle)
finally:os.close(handle)
'''


ROUTE_FORWARD_READBACK = r'''
import select
plan=P['plan'];token=P['session_token'];audit=Path(plan['paths']['audit'])/'sessions'
require(re.fullmatch(r'[a-f0-9]{32}',token),'FORWARD_TOKEN_SCOPE')
record=json.loads(secure_read(audit/(token+'-attached.json')))
pid=record['pid'];require(type(pid) is int and pid>0,'FORWARD_SESSION_PID')
process=Path('/proc')/str(pid);handle=os.pidfd_open(pid)
def forward_process(number):
 path=Path('/proc')/str(number);fields=(path/'stat').read_text().rsplit(')',1)[1].split()
 return dict(pid=number,start_ticks=int(fields[19]),parent_pid=int(fields[1]),uid=path.stat().st_uid,
  argv=[value.decode() for value in (path/'cmdline').read_bytes().split(b'\0') if value],cgroup=(path/'cgroup').read_text().strip())
try:
 session=forward_process(pid)
 require(session['start_ticks']==int(record['start']) and session['uid']==0 and
  session['argv'][0].startswith(('sshd: ','sshd-session: ')),'FORWARD_SESSION_CHANGED')
 require(session['cgroup'].startswith('0::/'),'FORWARD_CGROUP_FORMAT')
 unit=session['cgroup'].rsplit('/',1)[1]
 require(re.fullmatch(r'session-[0-9]+\.scope',unit),'FORWARD_SESSION_UNIT')
 state=unit_state(unit,['Id','LoadState','ActiveState','SubState','ControlGroup','InvocationID'])
 listeners=[]
 for table in ('tcp','tcp6'):
  for line in Path('/proc/net/'+table).read_text().splitlines()[1:]:
   fields=line.split();address,port=fields[1].split(':');port=int(port,16)
   if fields[3]=='0A' and port in P['ports']:
    descriptors=[]
    for descriptor in (process/'fd').iterdir():
     try:
      if os.readlink(descriptor)=='socket:['+fields[9]+']':descriptors.append(str(descriptor))
     except FileNotFoundError:pass
    listeners.append(dict(port=port,address=address,table=table,inode=int(fields[9]),descriptors=descriptors))
 expected=[plan['runtime']['interpreter'],'-I','-S',plan['paths']['guard_package']+'/continuity_transport.py',
  '--config',plan['paths']['guard_package']+'/watchdog.json','--sha256',P['guard_sha256'],'--token',token]
 frontier=[(pid,[session])];guards=[]
 for depth in range(3):
  children=[]
  for parent,ancestors in frontier:
   for child in (Path('/proc')/str(parent)/'task'/str(parent)/'children').read_text().split():
    number=int(child);value=forward_process(number)
    lineage=ancestors+[value]
    if value['argv']==expected:guards.append((value,lineage))
    children.append((number,lineage))
  frontier=children
 require(len(guards)==1,'FORWARD_GUARD_NOT_UNIQUE')
 guard,lineage=guards[0];guard_handle=os.pidfd_open(guard['pid'])
 try:
  require(all(forward_process(value['pid'])==value for value in lineage),'FORWARD_PROCESS_CHANGED')
  require(unit_state(unit,list(state))==state,'FORWARD_UNIT_CHANGED')
  poller=select.poll();poller.register(handle,select.POLLIN);poller.register(guard_handle,select.POLLIN)
  require(not poller.poll(0),'FORWARD_PROCESS_EXITED')
  observed_wall_ns=time.time_ns()
  print(json.dumps(dict(observed_at=observed_wall_ns//1000000000,observed_wall_ns=observed_wall_ns,
   monotonic_ns=time.monotonic_ns(),read_only=True,
   boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),session_token=token,record=record,
   record_binding=binding(audit/(token+'-attached.json')),session=session,unit=state,listeners=listeners,guard=guard,lineage=lineage,
   runtime=binding(plan['paths']['guard_package']+'/continuity_transport.py'),
   config=binding(plan['paths']['guard_package']+'/watchdog.json'))))
 finally:os.close(guard_handle)
finally:os.close(handle)
'''


def route_prepare_files(candidate, plan):
    catalog = transition.resource_catalog(candidate.value['generation'])
    files = {path for spec in catalog.values() if spec['stage'] == 'STAGE_NEW_ROUTE' and spec['host'] == 'RU'
             for path in spec.get('approved_files', {})}
    return sorted(files | {plan['paths']['audit'] + '/' + name for name in
        ('route-operation-intent.json', 'route-install-intent.json', 'route_cleanup.py')})


def expected_grants(plan, node):
    expiry = datetime.datetime.fromtimestamp(plan['expires_at'], datetime.timezone.utc).strftime('%Y%m%d%H%M%SZ')
    result = {}
    for path, observed in plan['prestate'][node]['authorized_keys'].items():
        before = base64.b64decode(observed['bytes_b64'], validate=True)
        core.require(core.digest(before) == observed['sha256'], 'GRANT_PRESTATE_DIGEST')
        additions = []
        for spec in (spec for spec in plan['grant_specs'][node] if spec['path'] == path):
            matches = []
            for line in before.decode().splitlines():
                match = re.search(r'(?:^|\s)ssh-ed25519 ([A-Za-z0-9+/=]+)(?:\s|$)', line)
                if (match and hashlib.sha256(base64.b64decode(match.group(1), validate=True)).hexdigest() ==
                        spec['fingerprint'] and 'expiry-time=' not in line):
                    matches.append(line)
            core.require(len(matches) == 1, 'PERMANENT_GRANT_NOT_UNIQUE')
            line = matches[0]
            core.require(line.count('from="185.251.89.19",') == 1 and
                         'command="' + spec['command'] + '"' in line and
                         re.search(r'(?:^|,)restrict(?:,|\s)', line), 'PERMANENT_GRANT_SCOPE')
            addition = 'expiry-time="' + expiry + '",' + line.replace('from="185.251.89.19",', '')
            core.require('from=' not in addition and addition.encode() not in before.splitlines(), 'NEW_GRANT_PRESENT')
            additions.append(addition)
        core.require(additions, 'GRANT_EXPECTATIONS_EMPTY')
        after = before + (b'' if before.endswith(b'\n') else b'\n') + ('\n'.join(additions) + '\n').encode()
        result[path] = dict(before=observed, after_sha256=core.digest(after),
            added_sha256=[core.digest(line.encode()) for line in additions],
            line_hashes=[core.digest(line) for line in after.splitlines()])
    return result


class NativeCommandAcceptance:
    def __init__(self, candidate, plan, cleanup_source, stage_intent=None, login_source=None,
                 route_cleanup_source=None, dependencies=None, consumer_manifest=None, consumer_provenance=None,
                 worker_parts=None, inventory=None, initial_context=None):
        self.candidate = candidate
        self.plan = plan
        self.cleanup_sha256 = core.digest(cleanup_source.encode())
        self.source_sha256 = core.digest(Path(__file__).read_bytes())
        self.stage_intent_sha256 = contract.sha(stage_intent) if stage_intent is not None else None
        self.stage_intent = stage_intent
        self.dependencies = dependencies
        self.consumer_manifest = consumer_manifest
        self.consumer_provenance = consumer_provenance
        self.worker_parts = worker_parts
        self.inventory = inventory
        self.initial_context = initial_context
        self.login_source = login_source
        self.route_cleanup_sha256 = core.digest(route_cleanup_source.encode()) if route_cleanup_source is not None else None
        core.require(plan['operation'] == candidate.value['operation'] and
                     plan['r1']['candidate_sha256'] == candidate.sha256, 'COMMAND_NATIVE_PLAN_SCOPE')

    def envelope(self, command, intent, observation, *, authenticated_read=None):
        result = dict(schema=SCHEMA, operation=self.plan['operation'], candidate_sha256=self.candidate.sha256,
            native_plan_sha256=self.plan['_sha256'], admission_sha256=intent['admission_sha256'],
            stage_intent_sha256=self.stage_intent_sha256 or intent['stage_intent_sha256'], intent_sha256=contract.sha(intent),
            command_sha256=contract.sha(intent['command']), source_sha256=command.source_sha256,
            target=command.target, stage=command.stage, observation=observation)
        if authenticated_read is not None:
            result['authenticated_read'] = authenticated_read
        return result

    def observation_interval(self, command, intent, evidence, now):
        observed = evidence['observation']
        reading = evidence.get('authenticated_read')
        if reading is None:
            core.require(intent['recorded_at'] <= observed['observed_at'] <= now and
                now - observed['observed_at'] < 120, 'COMMAND_READBACK_TIME_OR_SCOPE')
            return observed['observed_at'], observed['observed_at']
        core.require(type(reading) is dict and
            (command.stage == 'PREPARE_NEW_GENERATION' or
             (command.stage == 'STAGE_NEW_ROUTE' and command.name == 'prepare')) and
            reading['node'] == command.target and reading['node'] in ('RU', 'NL1', 'NL2') and
            reading['response_sha256'] == core.digest(core.canonical(observed)) and
            reading['boot_id'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip() and
            all(type(reading[key]) is int for key in ('started_at', 'finished_at', 'started_elapsed_ns',
                'finished_elapsed_ns', 'started_monotonic_ns')) and
            intent['recorded_at'] <= reading['started_at'] <= reading['finished_at'] <= now and
            now - reading['started_at'] < 120 and reading['started_monotonic_ns'] > 0 and
            0 <= reading['started_elapsed_ns'] <= reading['finished_elapsed_ns'] < 120000000000 and
            0 <= time.monotonic_ns() - reading['started_monotonic_ns'] - reading['finished_elapsed_ns'] <
                120000000000, 'COMMAND_AUTHENTICATED_READ')
        return reading['started_at'], reading['finished_at']

    def verify(self, command, intent, evidence, now):
        core.require(type(evidence) is dict and
                     evidence == self.envelope(command, intent, evidence['observation'],
                        authenticated_read=evidence.get('authenticated_read')), 'COMMAND_EVIDENCE_BINDING')
        core.require(command.native_plan_sha256 == self.plan['_sha256'], 'COMMAND_NATIVE_PLAN_CHANGED')
        observed = evidence['observation']
        core.require(observed['operation'] == self.plan['operation'] and
                     observed['plan_sha256'] == self.plan['_sha256'] and observed['read_only'] is True and
                     type(observed['observed_at']) is int and observed['observed_at'] > 0 and
                     type(observed['monotonic_ns']) is int and observed['monotonic_ns'] > 0 and
                     re.fullmatch(r'[a-f0-9-]{36}', observed['boot_id']), 'COMMAND_READBACK_TIME_OR_SCOPE')
        self.observation_interval(command, intent, evidence, now)
        if command.stage in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT'):
            return self.initial(command, observed, now)
        if command.stage == 'ACCEPT_NEW_GENERATION':
            from scripts import owner_week_production_backend as backend
            core.require(self.initial_context is not None and
                         type(self.initial_context.get('executor')) is backend.StageExecutor,
                         'NATIVE_GENERATION_EXECUTOR_REQUIRED')
            executor = self.initial_context['executor']
            core.require(executor.candidate.raw == self.candidate.raw and executor.admission.sha256 ==
                         intent['admission_sha256'], 'NATIVE_GENERATION_EXECUTOR_SCOPE')
            return executor.verify_native_generation_observation(observed, now)
        if command.stage == 'PREPARE_NEW_GENERATION':
            core.require(observed['observed_at'] < self.plan['expires_at'], 'GRANT_READBACK_EXPIRED')
            facts = self.grants(command, observed)
            if 'generation' in self.candidate.value:
                facts['resources'] = self.grant_resources(command, observed)
            return facts
        if command.stage == 'PREPARE_LOGIN_LAUNCHER':
            return self.login(command, observed)
        if command.stage == 'STAGE_NEW_ROUTE' and command.name == 'prepare':
            return self.route_prepare(command, observed)
        if command.stage == 'STAGE_NEW_ROUTE' and command.name == 'forward':
            return self.forward(command, observed, now, intent['recorded_at'])
        if command.stage == 'VERIFY_NEW_ROUTE':
            return self.route_observation(command, observed, now, intent['recorded_at'])
        if command.stage in ('STAGE_CONSUMERS', 'VERIFY_BINDINGS'):
            return self.consumers(command, observed)
        if command.stage == 'QUALIFY_CONSUMERS':
            return self.qualify(command, observed, intent['recorded_at'], now)
        if command.stage == 'SWITCH_CONSUMERS':
            return self.switch(command, observed, intent['recorded_at'])
        if command.stage == 'RESTORE_OWN_TIMERS':
            return self.restore_timers(command, observed, intent['recorded_at'])
        if command.stage in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'):
            return self.scheduled(command, observed, intent['recorded_at'], now)
        raise core.Rejected('NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED')

    def initial(self, command, observed, now):
        core.require(not command.modifying and self.initial_context is not None, 'INITIAL_NATIVE_CONTEXT_REQUIRED')
        context = self.initial_context
        previous = context['previous']
        if previous.origin == 'DISPOSABLE_BASELINE':
            from scripts import owner_week_operator_approval as approval
            executor = context['executor']
            core.require(type(executor.authorization) is approval.DisposableApprovalRequest,
                         'INITIAL_DISPOSABLE_AUTHORIZATION_REQUIRED')
            approval.verify_disposable_signature(executor.authorization, now)
            actual = contract.load_disposable_predecessor(context['root'], context['tools'],
                observed['predecessor_manifest'], previous.evidence_sha256, observed['observed_at'])
        elif previous.origin in ('NATIVE_ACCEPTED_GENERATION', 'DISPOSABLE_ACCEPTED_GENERATION'):
            from scripts import owner_week_production_backend as backend
            reference = previous.descriptor.value['native_acceptance']
            parent = backend.StageExecutor.from_native_context(reference['ledger_root'], reference['operation'])
            actual, proof = parent.native_predecessor_from_observation(observed['predecessor_manifest'],
                expected_scope=reference['scope'], verified_at=now)
            core.require(parent.native.successor_root == Path(context['root']) and
                         proof['receipt_sha256'] == previous.evidence_sha256, 'INITIAL_NATIVE_PARENT_BINDING')
        else:
            core.require(previous.origin == 'SCOPED_FINITE_EMERGENCY', 'INITIAL_NATIVE_PREDECESSOR_READER_REQUIRED')
            actual = contract.load_scoped_predecessor(context['root'], context['tools'], observed['predecessor_manifest'],
                previous.evidence_sha256, previous.descriptor.value['predecessor_renderer']['path'], observed['observed_at'])
        core.require(actual == previous and observed['predecessor'] == actual.descriptor.value,
                     'INITIAL_PREDECESSOR_CHANGED')
        facts = dict(resources={}, observed_at=observed['observed_at'], predecessor_sha256=actual.descriptor.sha256,
            accepted_evidence_sha256=actual.evidence_sha256, source=actual.origin)
        if command.stage == 'LIVE_PREFLIGHT':
            core.require(type(context['live_inventory']) is preflight.LiveInventory and observed['inventory'] == self.inventory,
                         'DIRECT_LIVE_COLLECTION_REQUIRED')
            context['live_inventory'].verify(self.inventory['collector'], contract.SOURCE_HASHES['owner_week_preflight.py'])
            contract.validate_final_inventory(self.inventory, self.candidate, previous, context['live_inventory'], now)
            contract.validate_admission(context['admission'], self.candidate, self.inventory, previous, now)
            facts.update(inventory_sha256=contract.sha(self.inventory), collector_sha256=contract.sha(self.inventory['collector']),
                original_expires_at=context['admission'].value['expires_at'])
        return facts

    def restore_timers(self, command, observed, intent_at):
        from scripts import owner_week_backend_primitives as primitives
        core.require(self.dependencies is not None and 'SWITCH_CONSUMERS' in self.dependencies,
                     'RESTORE_SWITCH_CHAIN_REQUIRED')
        switch = self.dependencies['SWITCH_CONSUMERS']
        result = primitives.verify_native_timer_holds(observed, self.plan['operation'], self.plan['_sha256'], restored=True)
        originals = {unit: dict(active_state=value['ActiveState'], unit_file_state=value['UnitFileState'])
                     for unit, value in result['originals'].items()}
        core.require(originals == switch['stage_intent']['timer_originals'] and
                     observed['definitions'] == switch['stage_intent']['timer_definitions'], 'RESTORE_ORIGINAL_DEFINITIONS_CHANGED')
        contents = observed['record_contents']
        core.require(set(contents) == set(observed['records']) == set(observed['record_bindings']), 'RESTORE_CONTENTS_REQUIRED')
        audit = self.plan['paths']['audit'] + '/consumers'
        fields = ('Id', 'LoadState', 'ActiveState', 'SubState', 'MainPID', 'InvocationID', 'UnitFileState')
        for name, value in contents.items():
            digest = contract.sha(value)
            if observed.get('bounded_record_projection') is True:
                core.require(value == observed['records'][name] and
                             set(observed['record_reads']) == set(contents) and
                             observed['record_reads'][name] == dict(before=observed['record_bindings'][name],
                                                                  after=observed['record_bindings'][name]),
                             'RESTORE_RECORD_READ_CHANGED')
                digest = contract.checksum(observed['record_bindings'][name]['sha256'])
            bound = dict(path=audit + '/' + name + '.json', sha256=digest, uid=0, gid=0, mode=0o600)
            core.require(observed['record_bindings'][name] == bound and value['operation'] == self.plan['operation'] and
                         value['plan_sha256'] == self.plan['_sha256'], 'RESTORE_RECORD_CUSTODY')
            public = {key: value[key] for key in ('operation', 'plan_sha256', 'at', 'result', 'manifest_sha256', 'restored',
                                                'monotonic_ns', 'boot_id') if key in value}
            if 'timers' in value:
                public['timers'] = ({unit: {key: state[key] for key in fields if key in state}
                                    for unit, state in value['timers'].items()} if isinstance(value['timers'], dict) else value['timers'])
            core.require(public == observed['records'][name], 'RESTORE_RECORD_PROJECTION')
        core.require(intent_at <= contents['timers-restore-intent']['at'] <= contents['timers-restored']['at'] <=
                     observed['observed_at'] and contents['timers-held']['at'] <= contents['consumers-rebound']['at'] <=
                     contents['timers-restore-intent']['at'], 'RESTORE_CAUSAL_RECORDS')
        core.require(set(observed['timer_states']) == set(originals) == set(observed['definitions']), 'RESTORE_TIMER_SET')
        for unit, definition in observed['definitions'].items():
            state = observed['timer_states'][unit]
            core.require(state['LoadState'] == 'loaded' and state['NeedDaemonReload'] == 'no' and
                         re.fullmatch(r'[a-f0-9]{32}', state['InvocationID']) and
                         {key: state[key] for key in fields if key in state} == observed['timers'][unit] and
                         definition['fragment'] == state['FragmentPath'] and
                         definition['dropins'] == shlex.split(state['DropInPaths']), 'RESTORE_LOADED_TIMER')
            paths = [definition['fragment'], *definition['dropins']]
            core.require(len(paths) == len(set(paths)) and set(paths) == set(definition['files']), 'RESTORE_TIMER_FILES')
            for path, entry in definition['files'].items():
                raw = base64.b64decode(entry['bytes_b64'], validate=True)
                binding = entry['binding']
                core.require(binding['path'] == path and binding['sha256'] == core.digest(raw) and
                             binding['uid'] == binding['gid'] == 0 and binding['mode'] & 0o022 == 0,
                             'RESTORE_TIMER_FILE_CUSTODY')
        return dict(resources={}, observed_at=observed['observed_at'], boot_id=observed['boot_id'],
            originals=originals, timers=observed['timers'], definitions=observed['definitions'],
            records=contents, switch_terminal_sha256=switch['terminal_sha256'])

    def scheduled(self, command, observed, intent_at, now):
        core.require(not command.modifying and self.dependencies is not None and
                     'RESTORE_OWN_TIMERS' in self.dependencies, 'SCHEDULED_RESTORE_CHAIN_REQUIRED')
        restore = self.dependencies['RESTORE_OWN_TIMERS']
        core.require(observed['timers']['read_only'] is True and
                     observed['timers']['observed_at'] <= observed['observed_at'] and
                     0 <= now - observed['timers']['observed_at'] < 60, 'SCHEDULED_TIMER_READBACK_STALE')
        restore_reader = NativeCommandAcceptance(self.candidate, self.plan, '', stage_intent=restore['stage_intent'],
            dependencies={'SWITCH_CONSUMERS': self.dependencies['SWITCH_CONSUMERS']})
        timers = restore_reader.restore_timers(command, observed['timers'], restore['stage_intent']['recorded_at'])
        baseline = restore['stage_intent']['scheduled_baseline']
        current = observed['scheduled']
        for value in (baseline, current):
            core.require(value['operation'] == self.plan['operation'] and value['plan_sha256'] == self.plan['_sha256'] and
                         value['remote_mutations'] is False and value['boot_id'] == timers['boot_id'], 'SCHEDULED_SCOPE_OR_BOOT')
        core.require(baseline['observed_at'] <= restore['stage_intent']['recorded_at'] and
                     intent_at <= current['observed_at'] <= observed['observed_at'] <= now and
                     now - current['observed_at'] < 60, 'SCHEDULED_OBSERVATION_TIME')
        expected_units = {adapter.UNITS[role] for role in ('renewal', 'directory')}
        timer_names = {unit.replace('.service', '.timer') for unit in expected_units}
        core.require(set(current['units']) == set(baseline['units']) == expected_units | timer_names,
                     'SCHEDULED_UNIT_SET')
        for unit in expected_units:
            state, before = current['units'][unit], baseline['units'][unit]
            timer_name = unit.replace('.service', '.timer')
            timer, before_timer = current['units'][timer_name], baseline['units'][timer_name]
            core.require(before['MainPID'] == '0' and before['ActiveState'] in ('inactive', 'failed') and
                         before_timer['ActiveState'] == 'inactive', 'SCHEDULED_BASELINE_NOT_HELD')
            for value in (state, timer):
                core.require(value['LoadState'] == 'loaded' and value['NeedDaemonReload'] == 'no', 'SCHEDULED_LOADED_STATE')
            mounts = self.candidate.value['consumer_transition']['units'][unit]['mounts']
            core.require(all(state[key] == mounts[key] for key in ('BindPaths', 'BindReadOnlyPaths')),
                         'SCHEDULED_ACTUAL_BINDINGS')
            core.require(re.fullmatch(r'[a-f0-9]{32}', state['InvocationID']) and
                         state['InvocationID'] != before['InvocationID'] and state['ActiveState'] == 'inactive' and
                         state['MainPID'] == '0' and state['Result'] == 'success' and state['ExecMainStatus'] == '0',
                         'SCHEDULED_NEW_INVOCATION_NOT_COMPLETE')
            core.require(timer['ActiveState'] == 'active' and timer['Result'] == 'success' and
                         timer['UnitFileState'] == before_timer['UnitFileState'] == timers['originals'][timer_name]['unit_file_state'] and
                         timer['LastTriggerUSec'] and timer['LastTriggerUSec'] != before_timer['LastTriggerUSec'],
                         'SCHEDULED_TRIGGER_OR_ENABLEMENT')
        facts = dict(resources={}, observed_at=observed['observed_at'], scheduled=current, timers=timers,
            restore_terminal_sha256=restore['terminal_sha256'], issuance_proven=False)
        if command.stage == 'VERIFY_CURRENT_MATERIAL':
            material = observed['material']
            sequence = contract.verify_material(material, now)
            prior = restore['stage_intent']['material_baseline']
            core.require(material['operation_id'].startswith('scheduled-') and material['operation_id'] != prior['operation_id'] and
                         sequence > prior['crl_sequence'] and material['retained_plan_sha256'] == self.plan['_sha256'] and
                         material['remote_mutations'] is False and contract.timestamp(material['started_at']) >= intent_at,
                         'NO_NEW_SCHEDULED_MATERIAL')
            facts.update(material=material, crl_sequence=sequence)
            facts['material_advancement'] = self.material_advancement(material, prior)
            if observed.get('issuance') is not None:
                facts['issuance'] = self.scheduled_processes(observed, restore, now)
                core.require(facts['material_advancement'] is not None, 'NATIVE_ISSUANCE_MATERIAL_FIELDS_REQUIRED')
                facts['issuance_proven'] = True
        return facts

    def scheduled_processes(self, observed, restore, now):
        from scripts import owner_week_production_backend as backend
        core.require(self.initial_context is not None and
                     type(self.initial_context.get('executor')) is backend.StageExecutor,
                     'NATIVE_ISSUANCE_EXECUTOR_SCOPE_REQUIRED')
        executor = self.initial_context['executor']
        proof = observed['issuance']
        record = proof['record']
        binding = dict(path=self.plan['paths']['audit'] + '/consumers/native-issuance-evidence.json',
                       sha256=contract.sha(record), uid=0, gid=0, mode=0o600)
        core.require(proof['before'] == proof['after'] == binding and
                     record['schema'] == 'fc-native-scheduled-process-evidence-v1' and
                     record['scope'] == executor.generation_scope() and
                     record['operation'] == self.plan['operation'] and record['candidate_sha256'] == self.candidate.sha256 and
                     record['native_plan_sha256'] == self.plan['_sha256'] and
                     record['admission_sha256'] == executor.admission.sha256 and
                     record['restore_intent_sha256'] == contract.sha(restore['stage_intent']) and
                     record['sources'] == {Path(module.__file__).name: core.digest(Path(module.__file__).read_bytes())
                                           for module in (processes, lifecycle_reader)}, 'NATIVE_ISSUANCE_FILE_BINDING')
        report = record['report']
        current = observed['scheduled']
        renewal = adapter.UNITS['renewal']
        timer = renewal.replace('.service', '.timer')
        timeline = report['timer_observation']
        core.require(timeline['baseline_transaction'] == dict(
            operation_id=restore['stage_intent']['material_baseline']['operation_id'], state='COMMITTED', commit_decided=True),
            'NATIVE_ISSUANCE_BASELINE_CHANGED')
        samples = timeline['samples']
        restore_record = observed['timers']['record_contents']['timers-restore-intent']
        core.require(report['sandbox_operation'] == self.plan['operation'] and
                     report['operation'] == observed['material']['operation_id'] and
                     report['initial_snapshots']['RU']['boot_id'] == current['boot_id'] == restore_record['boot_id'] and
                     timeline['identity']['boot'] == current['boot_id'] and len(samples) >= 3 and
                     all(value['boot_id'] == current['boot_id'] for value in samples) and
                     all(left['monotonic_ns'] < right['monotonic_ns'] for left, right in zip(samples, samples[1:])),
                     'NATIVE_ISSUANCE_BOOT_OR_SAMPLE_ORDER')
        final = samples[-1]['units']
        core.require(final[renewal]['InvocationID'] == current['units'][renewal]['InvocationID'] and
                     final[renewal]['TriggeredBy'] == timer and final[renewal]['Result'] == 'success' and
                     final[renewal]['ExecMainStatus'] == '0' and final[renewal]['MainPID'] == '0' and
                     restore_record['monotonic_ns'] < int(final[timer]['LastTriggerUSecMonotonic']) * 1000 <=
                     int(final[renewal]['ExecMainStartTimestampMonotonic']) * 1000 <
                     int(final[renewal]['ExecMainExitTimestampMonotonic']) * 1000 <= samples[-1]['monotonic_ns'] <=
                     observed['timers']['monotonic_ns'], 'NATIVE_ISSUANCE_NATURAL_TIMER_TRIGGER')
        core.require(any(value['monotonic_ns'] < restore_record['monotonic_ns'] and
                         value['units'][timer]['ActiveState'] == 'inactive' and
                         value['units'][renewal]['MainPID'] == '0' for value in samples),
                     'NATIVE_ISSUANCE_HELD_BASELINE_MISSING')
        definition = preflight.executable_binding(
            self.candidate.value['consumer_transition']['units'][renewal]['before']['ExecStart'])
        if definition.startswith('path='):
            matched = re.fullmatch(r'path=[^;]+ ; argv\[\]=(.*) ; ignore_errors=(?:yes|no)', definition)
            core.require(matched is not None, 'NATIVE_ISSUANCE_LAUNCHER_DEFINITION')
            definition = matched.group(1)
        launcher = shlex.split(definition)
        core.require(len(launcher) == 7 and launcher[1] == '-I' and
                     launcher[2].endswith('/run_serialized_renewal.py') and
                     launcher[3] == '--runtime' and launcher[5] == '--config', 'NATIVE_ISSUANCE_LAUNCHER_ARGV')
        child_argv = [launcher[0], '-E', '-s', '-B', launcher[4] + '/runtime_controller.py',
                      '--config', launcher[6], '--mode', 'scheduled']
        parent, child = processes.validate(report, launcher, child_argv, renewal)
        generation = self.candidate.value['generation']
        wrapper = generation['carriers']['files'][generation['carriers']['roots']['root'] + '/ssh']
        route = self.dependencies['STAGE_NEW_ROUTE']['terminal']['resources']
        for row in report['runtime_processes']:
            if row['fork_no_exec']:
                continue
            native = row['native_consumer']
            core.require(native['operation'] == self.plan['operation'] and
                         native['candidate_sha256'] == self.candidate.sha256 and
                         native['native_plan_sha256'] == self.plan['_sha256'] and
                         re.fullmatch(r'mnt:\[\d+\]', native['mount_namespace']) and
                         all(native['wrapper'][key] == wrapper[key] for key in ('sha256', 'uid', 'gid', 'mode')) and
                         set(native['sockets']) == {'nl1', 'nl2'}, 'NATIVE_ISSUANCE_CONSUMER_NAMESPACE')
            for node, source in generation['paths']['sockets'].items():
                actual = native['sockets'][node]
                expected = next(value for value in route.values() if value['category'] == 'sockets' and value['path'] == source)
                core.require(actual['source'] == source and actual['target'] ==
                             '/run/fc-mesh-owner-control-20261202/' + node + '.sock' and
                             actual['actual'] == actual['host'] and
                             actual['host']['st_ino'] == expected['inode'] and
                             actual['host']['st_uid'] == expected['uid'] and actual['host']['st_gid'] == expected['gid'],
                             'NATIVE_ISSUANCE_NOT_NEW_SOCKET')
        return dict(operation=report['operation'], boot_id=current['boot_id'], invocation=final[renewal]['InvocationID'],
            parent_pid=parent['pid'], child_pid=child['pid'], evidence_sha256=contract.sha(record),
            restore_intent_sha256=record['restore_intent_sha256'], scope=record['scope'])

    @staticmethod
    def material_advancement(material, prior):
        nodes = ('NL1', 'NL2')
        fields = ('leaf_sha256', 'minimum_crl', 'minimum_revision')
        if 'directories' not in prior or any(any(field not in value for field in fields)
                for node in nodes for value in (material['nodes'][node]['material'], prior['nodes'][node])):
            return None
        result = {}
        for node in nodes:
            current, baseline = material['nodes'][node]['material'], prior['nodes'][node]
            for value in (current, baseline):
                for field in ('leaf_sha256', 'crl_sha256'):
                    contract.checksum(value[field])
                core.require(type(value['minimum_crl']) is int and type(value['minimum_revision']) is int and
                             value['minimum_crl'] >= 0 and value['minimum_revision'] >= 0,
                             'MATERIAL_ACTUAL_FLOORS_REQUIRED')
            core.require(current['leaf_sha256'] != baseline['leaf_sha256'] and
                         current['crl_sha256'] != baseline['crl_sha256'] and
                         current['leaf_expires_at'] > baseline['leaf_expires_at'] and
                         current['crl_expires_at'] > baseline['crl_expires_at'] and
                         current['minimum_crl'] == current['crl_sequence'] > baseline['minimum_crl'] and
                         current['minimum_revision'] >= baseline['minimum_revision'],
                         'MATERIAL_LEAVES_OR_FLOORS_NOT_ADVANCED')
            directory = contract.checksum(material['nodes'][node]['directory']['sha256'])
            core.require(directory != contract.checksum(prior['directories'][node]), 'MATERIAL_DIRECTORY_NOT_ADVANCED')
            result[node] = dict(material=current, directory_sha256=directory)
        return result

    def switch(self, command, observed, intent_at):
        core.require(self.stage_intent is not None and self.worker_parts is not None and self.inventory is not None,
                     'SWITCH_EXECUTION_CONTEXT_REQUIRED')
        facts = self.consumers(command, observed)
        proof = observed['switch']
        records = proof['records']
        names = {'rebind-launch-intent', 'rebind-worker-entered', 'rebind-prestate.private', 'timers-hold-intent',
            'timers-held', 'actual-switch-intent', 'actual-http-switch-intent', 'overrides-intent', 'load-rebound',
            'http-stop-intent', 'http-old-stopped', 'http-start-intent', 'http-rebound', 'consumers-rebound',
            *('override-applied-' + unit for unit in adapter.UNITS.values())}
        core.require(set(records) == set(proof['bindings']) == names and proof['contradictions'] == [],
                     'SWITCH_RECORDS_INCOMPLETE_OR_CONFLICT')
        audit = self.plan['paths']['audit'] + '/consumers'
        for name, value in records.items():
            core.require(value['operation'] == self.plan['operation'] and value['plan_sha256'] == self.plan['_sha256'] and
                         intent_at <= value['at'] <= observed['observed_at'] and proof['bindings'][name] ==
                         dict(path=audit + '/' + name + '.json', sha256=contract.sha(value), uid=0, gid=0, mode=0o600),
                         'SWITCH_RECORD_CUSTODY')
        raw = base64.b64decode(proof['worker_b64'], validate=True)
        core.require(len(raw) < 8 * 1024 * 1024 and proof['worker_binding'] ==
                     records['rebind-launch-intent']['worker'] == dict(path=audit + '/rebind-worker.py',
                     sha256=core.digest(raw), uid=0, gid=0, mode=0o600) and
                     records['rebind-launch-intent']['unit'] == 'fc-consumers-' + self.plan['operation'] + '.service',
                     'SWITCH_WORKER_CUSTODY')
        assignments = [node for node in ast.parse(raw).body if isinstance(node, ast.Assign) and
                       len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'P']
        core.require(len(assignments) == 1 and isinstance(assignments[0].value, ast.Call) and
                     len(assignments[0].value.args) == 1, 'SWITCH_WORKER_PAYLOAD')
        payload = json.loads(ast.literal_eval(assignments[0].value.args[0]))
        common, helpers, worker = self.worker_parts
        expected = common + '\nP=json.loads(' + repr(core.canonical(payload).decode()) + ')\n' + helpers + worker
        core.require(raw == expected.encode() and payload['plan'] == self.plan and
                     payload['manifest_sha256'] == contract.sha(self.consumer_manifest) and
                     payload['provenance'] == self.consumer_provenance, 'SWITCH_WORKER_PROGRAM_CHANGED')
        collector = self.inventory['collector']
        clock = collector['RU_window']
        admission = dict(operation=self.plan['operation'], plan_sha256=self.plan['_sha256'],
            boot_id=clock['boot_id'], collected_monotonic_ns=clock['monotonic_ns'],
            expires_monotonic_ns=clock['monotonic_ns'] + clock['window_ns'],
            inventory_sha256=contract.sha(collector), collector_source_sha256=contract.SOURCE_HASHES['owner_week_preflight.py'])
        core.require(payload['switch_admission'] == admission and admission['boot_id'] == observed['boot_id'] and
                     0 < clock['window_ns'] <= 120000000000 and
                     self.inventory['candidate_sha256'] == self.candidate.sha256,
                     'SWITCH_ORIGINAL_ADMISSION_CHANGED')
        def verify_guard(guard):
            core.require(guard['boot_id'] == admission['boot_id'] and
                         guard['collected_monotonic_ns'] == admission['collected_monotonic_ns'] and
                         guard['expires_monotonic_ns'] == admission['expires_monotonic_ns'] and
                         guard['admission_sha256'] == contract.sha(admission) and
                         type(guard['effect_monotonic_ns']) is int and
                         admission['collected_monotonic_ns'] <= guard['effect_monotonic_ns'] < admission['expires_monotonic_ns'],
                         'SWITCH_WORKER_TTL_PROOF')
        for name in ('actual-switch-intent', 'actual-http-switch-intent'):
            verify_guard(records[name])
        applied = [records['override-applied-' + unit] for unit in adapter.UNITS.values()]
        stage = observed['records']['staged']
        for unit, record in zip(adapter.UNITS.values(), applied):
            verify_guard(record['guard'])
            core.require(record['unit'] == unit and record['dropin'] == stage['dropin_bindings'][unit] and
                         type(record['completed_monotonic_ns']) is int and
                         record['guard']['effect_monotonic_ns'] <= record['completed_monotonic_ns'] < admission['expires_monotonic_ns'] and
                         record['completed_monotonic_ns'] <= observed['monotonic_ns'] and
                         re.fullmatch(r'[a-f0-9]{32}', record['invocation_id']) and type(record['pid']) is int and
                         record['pid'] > 0 and type(record['start_ticks']) is int and record['start_ticks'] > 0,
                         'SWITCH_ACTUAL_OVERRIDE')
        core.require(len({(record['pid'], record['start_ticks'], record['invocation_id']) for record in applied}) == 1 and
                     [record['completed_monotonic_ns'] for record in applied] ==
                     sorted(record['completed_monotonic_ns'] for record in applied) and
                     records['actual-switch-intent']['effect_monotonic_ns'] <= applied[0]['guard']['effect_monotonic_ns'] and
                     applied[-2]['completed_monotonic_ns'] <= records['actual-http-switch-intent']['effect_monotonic_ns'] <=
                     applied[-1]['guard']['effect_monotonic_ns'], 'SWITCH_WORKER_CAUSAL_CHAIN')
        previous = records['rebind-prestate.private']
        originals = {unit: dict(active_state=value['ActiveState'], unit_file_state=value['UnitFileState'])
                     for unit, value in records['timers-hold-intent']['timers'].items()}
        core.require(originals == self.stage_intent['timer_originals'] and
                     previous['timers'] == records['timers-hold-intent']['timers'] and
                     records['timers-held']['result'] == 'OWN_TIMERS_HELD' and
                     records['consumers-rebound']['manifest_sha256'] == facts['manifest_sha256'] and
                     records['consumers-rebound']['result'] == 'CONSUMERS_REBOUND' and
                     records['overrides-intent']['dropins'] == stage['dropin_bindings'], 'SWITCH_OWN_HOLD_CHAIN')
        for unit, original in originals.items():
            current = observed['timers'][unit]
            core.require(current['ActiveState'] == 'inactive' and current['UnitFileState'] == original['unit_file_state'],
                         'SWITCH_TIMER_HOLD_LOST')
        stopped = records['http-old-stopped']
        old_http = previous['units'][adapter.UNITS['http']]['state']
        core.require(stopped['cgroup_empty'] is True and stopped['state']['ActiveState'] == 'inactive' and
                     stopped['state']['MainPID'] == '0' and stopped['state']['Result'] == 'success' and
                     stopped['state']['ExecMainStatus'] == '0' and records['http-stop-intent']['before']['InvocationID'] ==
                     old_http['InvocationID'] and (old_http['KillMode'], old_http['SendSIGKILL'], old_http['TimeoutStopUSec']) ==
                     ('mixed', 'no', 'infinity') and records['http-stop-intent']['at'] <= stopped['at'] <=
                     records['actual-http-switch-intent']['at'] and proof['old_processes'] ==
                     {adapter.UNITS[role]: False for role in ('load', 'http')}, 'SWITCH_HTTP_DRAIN_UNPROVEN')
        for role in ('renewal', 'directory'):
            current = observed['units'][adapter.UNITS[role]]
            core.require(current['MainPID'] == '0' and current['ActiveState'] == 'inactive', 'SWITCH_WRITER_PRESENT')
        completed = applied[-1]
        facts['switch'] = dict(completed_at=completed['at'], completed_monotonic_ns=completed['completed_monotonic_ns'],
            collected_monotonic_ns=admission['collected_monotonic_ns'], expires_monotonic_ns=admission['expires_monotonic_ns'],
            collect_to_switch_ns=completed['completed_monotonic_ns'] - admission['collected_monotonic_ns'],
            worker_invocation=completed['invocation_id'], worker_sha256=core.digest(raw),
            native_admission_sha256=contract.sha(admission), originals=originals,
            bindings=self.candidate.value['consumer_bindings'])
        return facts

    def qualify(self, command, observed, intent_at, now):
        facts = self.consumers(command, observed)
        proof = observed['qualification']
        final, pending, intent = proof['final'], proof['pending'], proof['intent']
        audit = self.plan['paths']['audit'] + '/consumers'
        for name, value in (('qualification', final), ('qualification-successor-pending', pending),
                            ('qualification-successor-intent', intent)):
            core.require(value['operation'] == self.plan['operation'] and value['plan_sha256'] == self.plan['_sha256'] and
                         proof['bindings'][name] == dict(path=audit + '/' + name + '.json', sha256=contract.sha(value),
                                                        uid=0, gid=0, mode=0o600), 'QUALIFICATION_RECORD_BINDING')
        core.require(final['result'] == 'READ_ONLY_QUALIFIED' and
                     pending['result'] == 'PROBES_COMPLETE_SOURCE_RECHECK_PENDING' and
                     intent_at <= pending['at'] <= final['at'] <= observed['observed_at'] and
                     final['manifest_sha256'] == pending['manifest_sha256'] == facts['manifest_sha256'] and
                     final['provenance'] == pending['provenance'] == self.consumer_provenance and
                     final['results'] == pending['results'] and
                     set(final['results']) == {'root', 'root-directory', 'load', 'http'}, 'QUALIFICATION_INCOMPLETE')
        core.require(set(final['source_before']) == set(final['source_after']) == set(observed['gateway_sources']) ==
                     {'NL1', 'NL2'}, 'QUALIFICATION_GATEWAY_SET')
        reading = observed.get('gateway_source_read')
        if reading is not None:
            core.require(type(reading) is dict and
                reading['qualification_sha256'] == contract.sha(proof) and
                reading['response_sha256'] == contract.sha(observed['gateway_sources']) and
                type(reading['boot_id']) is str and re.fullmatch(r'[a-f0-9-]{36}', reading['boot_id']) and
                all(type(reading[key]) is int for key in ('started_at', 'finished_at', 'started_monotonic_ns', 'elapsed_ns')) and
                intent_at <= reading['started_at'] <= reading['finished_at'] <= now and
                now - reading['started_at'] < 120 and reading['started_monotonic_ns'] > 0 and
                0 <= reading['elapsed_ns'] < 120000000000, 'QUALIFICATION_GATEWAY_AUTHENTICATED_READ')
        for node, current in observed['gateway_sources'].items():
            core.require(current['node'] == node and current['read_only'] is True and
                         current['source_binding'] == final['source_before'][node]['source_binding'] ==
                         final['source_after'][node]['source_binding'] and
                         current['source_binding']['sha256'] == self.consumer_provenance['gateway_sha256'] and
                         current['register_parse_before_effects'] is True and current['exact_eof_handler'] is True and
                         type(current['observed_at']) is int and current['observed_at'] > 0 and
                         (reading is not None or final['at'] <= current['observed_at'] <= observed['observed_at']),
                         'QUALIFICATION_GATEWAY_CHANGED')
        stage = observed['records']['staged']
        expected_units = {'fc-qual-' + self.plan['operation'] + '-' + kind + '.service' for kind in
                          ('root-successor', 'root-directory-successor', 'load-successor', 'http-successor',
                           'load-successor-loadretry')}
        core.require(set(proof['units']) == expected_units and all(value['cgroup_pids'] == [] and
                     value.get('MainPID', '0') == '0' and value['ActiveState'] in ('inactive', 'failed')
                     for value in proof['units'].values()), 'QUALIFICATION_PROCESSES_REMAIN')
        accepted = {}
        for kind, role, unit in (('root', 'root', adapter.UNITS['renewal']),
                                ('root-directory', 'root', adapter.UNITS['directory']),
                                ('load', 'load', adapter.UNITS['load']), ('http', 'http', adapter.UNITS['http'])):
            summary = final['results'][kind]
            matching = [attempt for attempt in proof['attempts'] if attempt['record']['kind'] == kind and
                        attempt['record']['exit'] == 0 and attempt['record']['stdout_sha256'] == summary['stdout_sha256']]
            core.require(len(matching) == 1 and summary['exit'] == 0, 'QUALIFICATION_ATTEMPT_NOT_UNIQUE')
            attempt = matching[0]
            record = attempt['record']
            prefix = record['evidence_prefix']
            core.require(re.fullmatch('qualification-' + kind + '-[0-9]+', prefix) and
                         record['operation'] == self.plan['operation'] and record['plan_sha256'] == self.plan['_sha256'] and
                         intent_at <= record['at'] <= pending['at'] and attempt['record_binding'] ==
                         dict(path=audit + '/' + prefix + '.json', sha256=contract.sha(record), uid=0, gid=0, mode=0o600),
                         'QUALIFICATION_ATTEMPT_CUSTODY')
            streams = {}
            for name in ('stdout', 'stderr'):
                raw = base64.b64decode(attempt[name + '_b64'], validate=True)
                core.require(len(raw) <= 8 * 1024 * 1024 and core.digest(raw) == record[name + '_sha256'] ==
                             summary[name + '_sha256'] and attempt[name + '_binding'] ==
                             dict(path=audit + '/' + prefix + '.' + name, sha256=core.digest(raw), uid=0, gid=0, mode=0o600),
                             'QUALIFICATION_RAW_EVIDENCE_CHANGED')
                streams[name] = raw
            probe = json.loads(streams['stdout'])
            core.require(probe == summary['probe'] and probe['kind'] == role and probe['read_only'] is True and
                         probe['uid'] == stage['unit_uids'][unit] == observed['unit_uids'][unit],
                         'QUALIFICATION_PROBE_IDENTITY')
            identity = probe['identity']
            suffix = '-loadretry' if record.get('probe_attempt', 1) == 2 and kind == 'load' else ''
            core.require(type(identity['pid']) is int and identity['pid'] > 0 and
                         type(identity['start_ticks']) is int and identity['start_ticks'] > 0 and
                         identity['cgroup'] == '0::/system.slice/fc-qual-' + self.plan['operation'] + '-' + kind + '-successor' + suffix + '.service' and
                         re.fullmatch(r'mnt:\[[0-9]+\]', identity['mount_namespace']) and
                         identity['wrapper_sha256'] == self.consumer_manifest['files'][self.consumer_manifest['roots'][role] + '/ssh']['sha256'],
                         'QUALIFICATION_PROCESS_OR_NAMESPACE')
            routes = stage['probe_routes_by_unit'][unit]
            expected = [[route['argv'], repeat + 1] for route in routes for repeat in range(3 if role == 'load' else 1)]
            core.require([[entry['argv'], entry['attempt']] for entry in probe['results']] == expected,
                         'QUALIFICATION_ROUTE_COVERAGE')
            for entry in probe['results']:
                stdout = base64.b64decode(entry['stdout_b64'], validate=True)
                stderr = base64.b64decode(entry['stderr_b64'], validate=True)
                request = base64.b64decode(entry['request_b64'], validate=True)
                core.require(len(stdout) == entry['stdout_bytes'] < 1048576 and len(stderr) == entry['stderr_bytes'] < 1048576 and
                             core.digest(stdout) == entry['stdout_sha256'] and core.digest(stderr) == entry['stderr_sha256'] and
                             entry['target'] == entry['argv'][-2] and entry['action'] == entry['argv'][-1] and
                             entry['exit'] == (1 if role == 'http' else 0), 'QUALIFICATION_RAW_ROUTE_RESULT')
                if role == 'http':
                    core.require(request == stdout == b'' and stderr == b'Open AWG service unavailable\n',
                                 'QUALIFICATION_HTTP_EOF_NOT_REGISTRATION')
                elif role == 'root':
                    question, answer = json.loads(request), json.loads(stdout)
                    source = stage['source_by_host'][entry['target']]
                    core.require(question == dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=dict(schema=1,
                        role='NL', action='inspect', operation_id=self.plan['operation'] + '-inspect',
                        expected_source_sha256=source, payload=None)) and
                        set(answer) == {'schema', 'role', 'operation_id', 'action', 'source_sha256', 'result', 'payload'} and
                        answer['schema'] == 1 and answer['role'] == 'NL' and answer['action'] == 'inspect' and
                        answer['operation_id'] == self.plan['operation'] + '-inspect' and answer['source_sha256'] == source and
                        answer['result'] == 'PASS', 'QUALIFICATION_RPC_RESPONSE')
                else:
                    core.require(request == b'' and 0 <= entry['elapsed_seconds'] < 6 and stdout,
                                 'QUALIFICATION_LOAD_RESULT')
            accepted[kind] = dict(stdout_sha256=record['stdout_sha256'], identity=identity, routes=expected)
        facts['qualification'] = accepted
        facts['issuance_proven'] = False
        facts['http_registration_proven'] = False
        return facts

    def consumers(self, command, observed):
        core.require(command.target == 'RU' and self.consumer_manifest is not None, 'CONSUMER_READBACK_SCOPE')
        manifest = self.consumer_manifest
        records = observed['records']
        core.require(set(records) == {'stage-intent', 'consumer-prestate.private', 'timer-prestate.private',
                     'staged', 'manifest'} and set(observed['record_bindings']) == set(records),
                     'CONSUMER_ORIGINAL_RECORDS_REQUIRED')
        audit = self.plan['paths']['audit'] + '/consumers'
        for name, value in records.items():
            core.require(observed['record_bindings'][name] == dict(path=audit + '/' + name + '.json',
                sha256=contract.sha(value), uid=0, gid=0, mode=0o600), 'CONSUMER_RECORD_CUSTODY')
        stage = records['staged']
        core.require(records['manifest'] == manifest and
                     records['consumer-prestate.private'] == stage['pre'] and
                     records['timer-prestate.private'] == stage['timers'], 'CONSUMER_PRESTATE_CHANGED')
        for value in (stage, records['stage-intent']):
            core.require(value['operation'] == self.plan['operation'] and value['plan_sha256'] == self.plan['_sha256'] and
                         value['manifest_sha256'] == contract.sha(manifest), 'CONSUMER_RECORD_SCOPE')
        core.require(observed['controller_binding'] == stage['controller_binding'] and
                     observed['application_binding'] == stage['application_binding'], 'CONSUMER_EXECUTABLE_CHANGED')
        expected_files = {path: {key: entry[key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
                          for path, entry in manifest['files'].items()}
        nested = str(Path(manifest['load_view']) / Path(manifest['roots']['load']).name)
        expected_view = {str(Path(nested) / Path(path).name): dict(entry, path=str(Path(nested) / Path(path).name))
                         for path, entry in expected_files.items() if Path(path).parent == Path(manifest['roots']['load'])}
        core.require(len(expected_view) == 4 and len(stage['load_view_files']) == 4 and
                     {entry['path']: entry for entry in stage['load_view_files']} == expected_view,
                     'CONSUMER_LOAD_VIEW_EXACT_FILES')
        for actual, expected in ((observed['files'], expected_files), (observed['view_files'], expected_view)):
            core.require(set(actual) == set(expected), 'CONSUMER_FILE_SET')
            for path, binding in expected.items():
                entry = actual[path]
                metadata = entry['metadata']
                core.require(entry['binding'] == binding and metadata['regular'] is True and
                             metadata['nlink'] == 1 and type(metadata['inode']) is int and metadata['inode'] > 0 and
                             all(metadata[key] == binding[key] for key in ('path', 'uid', 'gid', 'mode')),
                             'CONSUMER_FILE_CONTENT_OR_OWNERSHIP')
        directories = observed['directories']
        core.require(set(directories) == {*manifest['roots'].values(), manifest['load_view'], nested} and
                     set(observed['original_directories']) == {*manifest['roots'], 'load_view'},
                     'CONSUMER_DIRECTORY_SET')
        for role, path in dict(manifest['roots'], load_view=manifest['load_view'], nested=nested).items():
            original = observed['original_directories']['load' if role == 'nested' else role]
            actual = directories[path]['metadata']
            children = ([Path(nested).name] if role == 'load_view' else
                        sorted(Path(name).name for name in (expected_view if role == 'nested' else expected_files)
                               if str(Path(name).parent) == path))
            core.require(directories[path]['children'] == children and actual['directory'] is True and
                         actual['path'] == path and type(actual['inode']) is int and actual['inode'] > 0 and
                         all(actual[key] == original[key] for key in ('uid', 'gid', 'mode')) and
                         actual['uid'] == actual['gid'] == 0 and
                         actual['mode'] == (0o700 if role in ('root', 'http') else 0o755),
                         'CONSUMER_DIRECTORY_OWNERSHIP')
        units = self.candidate.value['consumer_transition']['units']
        core.require(set(observed['units']) == set(stage['pre']) == set(stage['mounts']) == set(units) ==
                     set(adapter.UNITS.values()), 'CONSUMER_UNIT_SET')
        installed = command.stage in ('SWITCH_CONSUMERS', 'VERIFY_BINDINGS')
        if 'confirmed_switch_sha256' in observed:
            core.require(command.stage == 'STAGE_CONSUMERS' and self.dependencies is not None and
                         observed['confirmed_switch_sha256'] == self.dependencies['SWITCH_CONSUMERS']['terminal_sha256'],
                         'CONSUMER_POST_SWITCH_CHAIN_REQUIRED')
            installed = True
        timers = {adapter.UNITS[role].replace('.service', '.timer') for role in ('renewal', 'directory')}
        core.require(set(observed['timers']) == set(stage['timers']) == timers, 'CONSUMER_TIMER_SET')
        for timer, before in stage['timers'].items():
            actual = observed['timers'][timer]
            core.require(actual['UnitFileState'] == before['UnitFileState'] and
                         actual['LoadState'] == 'loaded' and
                         (installed or actual['ActiveState'] == before['ActiveState']), 'CONSUMER_TIMER_STATE')
        for unit, expected in units.items():
            before = stage['pre'][unit]['state']
            current = observed['units'][unit]
            core.require(preflight.same_consumer_definition(before, expected['before']) and
                         preflight.executable_binding(current['ExecStart']) ==
                         preflight.executable_binding(before['ExecStart']) and
                         current.get('EnvironmentFiles') == before.get('EnvironmentFiles') and
                         current['NeedDaemonReload'] == 'no' and current['LoadState'] == 'loaded',
                         'CONSUMER_UNIT_DEFINITION')
            core.require(stage['mounts'][unit] == expected['mounts'], 'CONSUMER_APPROVED_MOUNTS')
            mounts = expected['mounts'] if installed else before
            core.require(all(current.get(key, '') == mounts.get(key, '') for key in ('BindPaths', 'BindReadOnlyPaths')),
                         'CONSUMER_ACTUAL_MOUNTS')
            if installed:
                path = stage['dropins'][unit]
                core.require(Path(path).parent == Path('/etc/systemd/system') / (unit + '.d') and
                             re.fullmatch(r'z{24,}-fc-' + re.escape(self.plan['operation']) + r'\.conf', Path(path).name) and
                             observed['dropins'][unit] == stage['dropin_bindings'][unit] ==
                             dict(path=path, sha256=expected['sha256'], uid=0, gid=0, mode=0o644),
                             'CONSUMER_ACTUAL_DROPIN')
        if installed:
            self.consumer_live(observed, stage, manifest)
        else:
            core.require(observed['live'] == observed['dropins'] == {}, 'CONSUMER_STAGING_NOT_SWITCH')
        resources = {}
        if command.stage == 'STAGE_CONSUMERS':
            for identity, spec in transition.resource_catalog(self.candidate.value['generation']).items():
                if spec['stage'] != command.stage:
                    continue
                facts = {key: spec[key] for key in ('host', 'category', 'name', 'component_manifest_sha256', 'path')}
                facts.update({key: directories[spec['path']]['metadata'][key] for key in ('uid', 'gid', 'mode', 'inode')})
                facts.update(approved_files=spec['approved_files'], content_sha256=contract.sha(spec['approved_files']))
                transition.validate_resource_facts(spec, facts, self.plan['operation'])
                resources[identity] = facts
        return dict(resources=resources, manifest_sha256=contract.sha(manifest), observed_at=observed['observed_at'],
                    files={**expected_files, **expected_view}, directories=directories,
                    installed=installed, units=observed['units'], live=observed['live'])

    def consumer_live(self, observed, stage, manifest):
        core.require(set(observed['live']) == {adapter.UNITS['load'], adapter.UNITS['http']} and
                     set(observed['dropins']) == set(adapter.UNITS.values()), 'LIVE_CONSUMER_SET')
        for role in ('load', 'http'):
            unit = adapter.UNITS[role]
            actual = observed['live'][unit]
            state = actual['state']
            core.require(state == observed['units'][unit] and state['ActiveState'] == 'active' and
                         re.fullmatch(r'[1-9][0-9]*', state['MainPID']) and state['InvocationID'] and
                         state['InvocationID'] != stage['pre'][unit]['state']['InvocationID'] and
                         set(actual['sockets']) == {'nl1', 'nl2'}, 'LIVE_CONSUMER_INVOCATION')
            for node, socket in actual['sockets'].items():
                core.require(socket == {key: stage['sockets'][node][key] for key in ('dev', 'inode', 'uid', 'gid', 'mode')},
                             'LIVE_CONSUMER_SOCKET')

    def route_observation(self, command, observed, now, intent_at):
        core.require(command.modifying is False and self.dependencies is not None and
                     observed['observations_started_at'] >= intent_at and
                     observed['observations_started_at'] <= observed['observed_at'],
                     'ROUTE_OBSERVATION_SCOPE')
        core.require(set(observed['dependencies']) == set(self.dependencies) ==
                     {'PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'}, 'ROUTE_DEPENDENCIES_INCOMPLETE')
        verified = {}
        for stage, dependency in self.dependencies.items():
            expected_commands = (('grants-NL1', 'NL1'), ('grants-NL2', 'NL2')) if stage == \
                'PREPARE_NEW_GENERATION' else (('prepare', 'RU'), ('forward', 'OWNER+RU'))
            core.require(tuple((entry['command'].name, entry['command'].target) for entry in dependency['commands']) ==
                         expected_commands and dependency['stage_intent']['stage'] == stage,
                         'ROUTE_DEPENDENCY_CATALOG')
            snapshot = observed['dependencies'][stage]
            core.require(snapshot['terminal_sha256'] == dependency['terminal_sha256'] and
                         len(snapshot['commands']) == len(dependency['commands']), 'ROUTE_DEPENDENCY_CHANGED')
            reader = NativeCommandAcceptance(self.candidate, self.plan, '', dependency['stage_intent'])
            reader.cleanup_sha256 = self.cleanup_sha256
            reader.route_cleanup_sha256 = self.route_cleanup_sha256
            proofs = []
            for expected, actual in zip(dependency['commands'], snapshot['commands']):
                core.require(actual['intent'] == expected['intent'] and
                             reader.observation_interval(expected['command'], actual['intent'], actual['evidence'], now)[0] >=
                             observed['observations_started_at'], 'ROUTE_DEPENDENCY_NOT_FRESH')
                proofs.append(reader.verify(expected['command'], actual['intent'], actual['evidence'], now))
            verified[stage] = dict(terminal_sha256=dependency['terminal_sha256'], commands=proofs)
        return dict(resources={}, observation_kind='READ_ONLY_ROUTE_RESOURCES', dependencies=verified,
                    observed_at=observed['observed_at'])

    def forward(self, command, observed, now, intent_at):
        core.require(command.target == 'OWNER+RU' and self.stage_intent is not None and
            self.stage_intent.get('runtime_unit_binding') == 'OWNER_SESSION_CHAIN_V1', 'FORWARD_CONTROLLER_INTENT_REQUIRED')
        generation = self.candidate.value['generation']
        transition.verify_runtime_intent(self.stage_intent, generation)
        core.require(observed['observed_at'] < self.plan['forward_expires_at'], 'FORWARD_READBACK_EXPIRED')
        local, remote = observed['OWNER'], observed['RU']
        for value in (local, remote):
            core.require(value['read_only'] is True and type(value['observed_at']) is int and
                intent_at <= value['observed_at'] <= now and now - value['observed_at'] < 120 and
                re.fullmatch(r'[a-f0-9-]{36}', value['boot_id']) and type(value['monotonic_ns']) is int and
                value['monotonic_ns'] > 0, 'FORWARD_HOST_TIME_OR_SCOPE')
        token = local['session_token']
        core.require(re.fullmatch(r'[a-f0-9]{32}', token) and remote['session_token'] == token, 'FORWARD_TOKEN_CHANGED')
        paths = self.plan['paths']
        package = self.plan['local']['root'] + '/owner-package'
        config_sha256 = contract.sha(generation['owner'])
        for name, path, digest in (('runtime', package + '/continuity_transport.py', self.plan['runtime']['sha256']),
                                   ('config', package + '/owner.json', config_sha256)):
            value = local[name]
            core.require({key: value[key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')} ==
                dict(path=path, sha256=digest, uid=os.geteuid(), gid=os.getegid(), mode=0o400) and
                type(value['inode']) is int and value['inode'] > 0, 'FORWARD_OWNER_FILE_CHANGED')
        state, owner, child = local['state'], local['process'], local['child']
        owner_argv = ['/usr/bin/python3', '-I', package + '/continuity_transport.py', '--config',
                      package + '/owner.json', '--sha256', config_sha256]
        core.require(state['Id'] == paths['owner_unit'] and state['LoadState'] == 'loaded' and
            state['ActiveState'] == 'active' and state['SubState'] == 'running' and state['NeedDaemonReload'] == 'no' and
            state['InvocationID'] and state['ControlGroup'] and type(owner['pid']) is int and owner['pid'] > 0 and
            state['MainPID'] == str(owner['pid']) and owner['argv'] == owner_argv and
            owner['cgroup'] == '0::' + state['ControlGroup'] and child['cgroup'] == owner['cgroup'] and
            type(child['parent_pid']) is int and child['parent_pid'] == owner['pid'] and
            type(child['pid']) is int and child['pid'] > 0 and
            all(type(value['start_ticks']) is int and value['start_ticks'] > 0 for value in (owner, child)),
            'FORWARD_OWNER_PROCESS_BINDING')
        core.require(preflight.executable_binding(state['ExecStart']) ==
            'path=/usr/bin/python3 ; argv[]=' + ' '.join(owner_argv) + ' ; ignore_errors=no', 'FORWARD_OWNER_UNIT_EXECUTABLE')
        source = base64.b64decode(generation['runtime']['source_b64'], validate=True)
        core.require(core.digest(source) == self.plan['runtime']['sha256'], 'FORWARD_RUNTIME_SOURCE_CHANGED')
        functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == 'owner_command']
        core.require(len(functions) == 1, 'FORWARD_OWNER_COMMAND_RENDERER')
        import shlex
        scope = dict(re=re, shlex=shlex, require=core.require, checked=lambda binding: binding['path'])
        exec(compile(ast.Module(body=functions, type_ignores=[]), '<bound-owner-command-renderer>', 'exec'), scope)
        core.require(child['argv'] == scope['owner_command'](generation['owner'], token), 'FORWARD_SSH_CHILD_ARGUMENTS')
        record, session, unit, guard = remote['record'], remote['session'], remote['unit'], remote['guard']
        observed_wall_ns = remote.get('observed_wall_ns')
        core.require(type(observed_wall_ns) is int and observed_wall_ns > 0 and
            observed_wall_ns // 1000000000 == remote['observed_at'], 'FORWARD_RU_OBSERVATION_TIME')
        core.require(type(session['pid']) is int and session['pid'] > 0 and type(record['pid']) is int and
            record['pid'] == session['pid'] and type(record['at']) in (int, float) and
            self.plan['created_at'] <= record['at'] <= observed_wall_ns / 1000000000 and
            type(session['start_ticks']) is int and session['start_ticks'] > 0 and record['start'] == str(session['start_ticks']) and
            record['expires_at'] == self.plan['forward_expires_at'] and type(session['uid']) is int and session['uid'] == 0 and
            session['argv'][0].startswith(('sshd: ', 'sshd-session: ')), 'FORWARD_RU_SESSION_IDENTITY')
        core.require(remote['record_binding'] == dict(path=paths['audit'] + '/sessions/' + token + '-attached.json',
            sha256=core.digest(json.dumps(record, sort_keys=True).encode()), uid=0, gid=0, mode=0o600),
            'FORWARD_SESSION_RECORD_CHANGED')
        core.require(re.fullmatch(r'session-[0-9]+\.scope', unit['Id']) and
            session['cgroup'] == '0::' + unit['ControlGroup'] and unit['ControlGroup'].endswith('/' + unit['Id']) and
            unit['LoadState'] == 'loaded' and unit['ActiveState'] == 'active' and unit['InvocationID'] and
            guard['cgroup'] == session['cgroup'] and type(guard['uid']) is int and guard['uid'] == 0 and
            type(guard['pid']) is int and guard['pid'] > 0 and type(guard['start_ticks']) is int and guard['start_ticks'] > 0,
            'FORWARD_RU_UNIT_BINDING')
        lineage = remote['lineage']
        core.require(2 <= len(lineage) <= 4 and lineage[0] == session and lineage[-1] == guard and
            len({value['pid'] for value in lineage}) == len(lineage) and
            all(type(value['pid']) is int and value['pid'] > 0 and type(value['start_ticks']) is int and
                value['start_ticks'] > 0 and type(value['uid']) is int and value['uid'] == 0 and
                value['cgroup'] == session['cgroup'] for value in lineage) and
            all(type(child_process['parent_pid']) is int and child_process['parent_pid'] == parent['pid']
                for parent, child_process in zip(lineage, lineage[1:])), 'FORWARD_GUARD_ANCESTRY')
        expected_guard = [self.plan['runtime']['interpreter'], '-I', '-S', paths['guard_package'] + '/continuity_transport.py',
            '--config', paths['guard_package'] + '/watchdog.json', '--sha256', contract.sha(generation['watchdog']), '--token', token]
        core.require(guard['argv'] == expected_guard, 'FORWARD_RU_GUARD_ARGUMENTS')
        for name, path, digest, mode in (('runtime', expected_guard[3], self.plan['runtime']['sha256'], 0o644),
                                       ('config', expected_guard[5], expected_guard[7], 0o600)):
            core.require(remote[name] == dict(path=path, sha256=digest, uid=0, gid=0, mode=mode), 'FORWARD_RU_FILES_CHANGED')
        listeners = remote['listeners']
        core.require(len(listeners) == 2 and {value['port'] for value in listeners} == set(generation['ports'].values()) and
            all(type(value['port']) is int and type(value['inode']) is int and value['inode'] > 0 and
                value['address'] == '0100007F' and value['table'] == 'tcp' and len(value['descriptors']) == 1 and
                re.fullmatch('/proc/' + str(session['pid']) + r'/fd/[0-9]+', value['descriptors'][0]) for value in listeners) and
            len({value['inode'] for value in listeners}) == 2 and
            record['descriptors'] == sorted('socket:[' + str(value['inode']) + ']' for value in listeners),
            'FORWARD_LISTENER_OWNERSHIP')
        catalog = transition.resource_catalog(generation)
        resources = {}
        controller = dict(host='OWNER', unit=state['Id'], operation=self.plan['operation'], pid=owner['pid'],
            start_ticks=owner['start_ticks'], boot_id=local['boot_id'], invocation_id=state['InvocationID'],
            config_sha256=config_sha256, ssh_pid=child['pid'], ssh_start_ticks=child['start_ticks'], session_token=token)
        for identity, spec in catalog.items():
            if spec['stage'] != command.stage or (spec['host'] != 'OWNER' and spec['category'] != 'ports'):
                continue
            facts = {key: spec[key] for key in ('host', 'category', 'name', 'component_manifest_sha256')}
            if spec['category'] == 'ports':
                listener = next(value for value in listeners if value['port'] == spec['name'])
                facts.update(address='127.0.0.1', bound_unit=unit['Id'], controller=controller,
                    runtime=dict(pid=session['pid'], start_ticks=session['start_ticks'], boot_id=remote['boot_id'],
                        invocation_id=unit['InvocationID'], operation=self.plan['operation'], unit=unit['Id'],
                        socket_inode=listener['inode'], fd_inode=listener['inode'], fd_path=listener['descriptors'][0],
                        session_token=token, guard_pid=guard['pid'], guard_start_ticks=guard['start_ticks']))
            else:
                binding = local['unit_file']
                core.require(binding['path'] == state['FragmentPath'] == spec['path'], 'FORWARD_OWNER_FRAGMENT')
                facts.update({key: binding[key] for key in ('path', 'uid', 'gid', 'mode', 'inode')})
                facts.update(content_sha256=contract.checksum(binding['sha256']), approved_files=spec['approved_files'],
                    unit_readback=dict(id=state['Id'], operation=self.plan['operation'], fragment_path=state['FragmentPath'],
                        boot_id=local['boot_id'], invocation_id=state['InvocationID'], main_pid=owner['pid'],
                        load_state=state['LoadState'], active_state=state['ActiveState']))
            transition.validate_resource_facts(spec, facts, self.plan['operation'])
            resources[identity] = facts
        core.require(len(resources) == 3, 'FORWARD_RESOURCE_SET')
        transition.verify_runtime_intent(self.stage_intent, generation, resources)
        return dict(target=command.target, observed_at=observed['observed_at'], resources=resources,
            native_receipt=dict(operation=self.plan['operation'], plan_sha256=self.plan['_sha256'],
                owner_unit=state['Id'], config_sha256=config_sha256,
                source_sha256=self.plan['runtime']['sha256'], expires_at=self.plan['forward_expires_at']))

    def route_prepare(self, command, observed):
        core.require(command.target == 'RU' and self.route_cleanup_sha256 is not None and
                     observed['observed_at'] < self.plan['forward_expires_at'], 'ROUTE_PREPARE_SCOPE_OR_EXPIRED')
        generation = self.candidate.value['generation']
        paths = self.plan['paths']
        audit = paths['audit']
        catalog = {identity: spec for identity, spec in transition.resource_catalog(generation).items()
                   if spec['stage'] == command.stage and spec['host'] == 'RU' and spec['category'] != 'ports'}
        expected = {path: dict(path=path, sha256=value['sha256'], uid=0, gid=0, mode=value['mode'])
                    for spec in catalog.values() for path, value in spec.get('approved_files', {}).items()}
        core.require(set(observed['files']) == set(route_prepare_files(self.candidate, self.plan)),
                     'ROUTE_PREPARE_FILE_SET')
        operation = dict(operation=self.plan['operation'], plan_sha256=self.plan['_sha256'],
            paths=paths, expires_at=self.plan['expires_at'])
        unit_names = [name for node in ('nl1', 'nl2')
                      for name in (paths['socket_units'][node], paths['proxy_units'][node])]
        unit_bindings = [expected['/run/systemd/system/' + name] for name in unit_names]
        installation = dict(operation=self.plan['operation'], plan_sha256=self.plan['_sha256'],
            unit_files=unit_bindings, units=unit_names, forward_expires_at=self.plan['forward_expires_at'])
        core.require(observed['operation_intent'] == operation and observed['install_intent'] == installation,
                     'ROUTE_DURABLE_INTENT_CHANGED')
        for name, digest in (('route-operation-intent.json', contract.sha(operation)),
                             ('route-install-intent.json', contract.sha(installation)),
                             ('route_cleanup.py', self.route_cleanup_sha256)):
            path = audit + '/' + name
            expected[path] = dict(path=path, sha256=digest, uid=0, gid=0, mode=0o600)
        for path, binding in expected.items():
            item = observed['files'][path]
            metadata = item['metadata']
            core.require(item['binding'] == binding and metadata['regular'] is True and
                type(metadata['nlink']) is int and metadata['nlink'] == 1 and
                all(type(metadata[key]) is int and metadata[key] == binding[key] for key in ('uid', 'gid', 'mode')) and
                type(metadata['inode']) is int and metadata['inode'] > 0, 'ROUTE_INSTALLED_FILE_CHANGED')
        directories = observed['directories']
        core.require(set(directories) == {audit, audit + '/sessions', paths['guard_package']},
                     'ROUTE_DIRECTORY_SET')
        for path, metadata in directories.items():
            core.require(metadata['directory'] is True and
                all(type(metadata[key]) is int and metadata[key] == value for key, value in
                    (('uid', 0), ('gid', 0), ('mode', 0o755 if path == paths['guard_package'] else 0o700))) and
                type(metadata['inode']) is int and metadata['inode'] > 0, 'ROUTE_DIRECTORY_OWNERSHIP')
        base = paths['expiry_base']
        units = observed['units']
        core.require(set(units) == set(unit_names) | {base + '.service', base + '.timer'} and
                     set(observed['unit_files']) == set(units) and set(observed['sockets']) == {'nl1', 'nl2'},
                     'ROUTE_UNIT_OR_SOCKET_SET')
        calendar = datetime.datetime.fromtimestamp(self.plan['forward_expires_at'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        timer, cleanup = units[base + '.timer'], units[base + '.service']
        core.require(timer['ActiveState'] == 'active' and timer['SubState'] == 'waiting' and
            timer['Triggers'] == base + '.service' and 'OnCalendar=' + calendar + ' ;' in timer['TimersCalendar'],
            'ROUTE_CLEANUP_TIMER_BINDING')
        interpreter = self.plan['runtime']['interpreter']
        core.require(cleanup['ActiveState'] == 'inactive' and preflight.executable_binding(cleanup['ExecStart']) ==
            'path=' + interpreter + ' ; argv[]=' + interpreter + ' -I ' + audit + '/route_cleanup.py ' + audit +
            ' ; ignore_errors=no', 'ROUTE_CLEANUP_EXECUTABLE')
        for node in ('nl1', 'nl2'):
            socket, proxy = units[paths['socket_units'][node]], units[paths['proxy_units'][node]]
            core.require(socket['ActiveState'] == 'active' and
                (socket['SubState'] == 'listening' or
                 socket['SubState'] == 'running' and proxy['ActiveState'] == 'active') and
                socket['Listen'] == paths['sockets'][node] + ' (Stream)', 'ROUTE_SOCKET_BINDING')
            core.require(proxy['ActiveState'] in ('inactive', 'active') and preflight.executable_binding(proxy['ExecStart']) ==
                'path=/usr/lib/systemd/systemd-socket-proxyd ; argv[]=/usr/lib/systemd/systemd-socket-proxyd 127.0.0.1:' +
                str(generation['ports'][node]) + ' ; ignore_errors=no', 'ROUTE_PROXY_BINDING')
        resources = {}
        for identity, spec in catalog.items():
            facts = {key: spec[key] for key in ('host', 'category', 'name', 'component_manifest_sha256', 'path')}
            category = spec['category']
            if category == 'directories':
                metadata = directories[spec['path']]
                content = contract.sha(spec['approved_files']) if spec['approved_files'] else contract.sha(
                    {path: item['binding'] for path, item in observed['files'].items() if path.startswith(audit + '/')})
            else:
                name = spec['name'] if category == 'units' else spec['bound_unit']
                state = units[name]
                item = observed['unit_files'][name]
                core.require(state['Id'] == name and state['LoadState'] == 'loaded' and
                    state['NeedDaemonReload'] == 'no' and item['binding']['path'] == state['FragmentPath'] and
                    item['metadata']['regular'] is True and type(item['metadata']['nlink']) is int and
                    item['metadata']['nlink'] == 1 and
                    all(item['binding'][key] == item['metadata'][key] for key in ('uid', 'gid', 'mode')),
                    'ROUTE_UNIT_FILE_BINDING')
                if name in unit_names:
                    core.require(item['binding'] == expected['/run/systemd/system/' + name], 'ROUTE_UNIT_CONTENT_CHANGED')
                content = contract.checksum(item['binding']['sha256'])
                metadata = item['metadata']
                facts['unit_readback'] = dict(id=name, operation=self.plan['operation'],
                    fragment_path=state['FragmentPath'], boot_id=observed['boot_id'], invocation_id=state['InvocationID'],
                    main_pid=int(state.get('MainPID', '0')), load_state=state['LoadState'], active_state=state['ActiveState'])
                if category == 'sockets':
                    node = spec['gid_source']
                    metadata = observed['sockets'][node]
                    core.require(metadata['socket'] is True and type(metadata['gid']) is int and metadata['gid'] == 982,
                                 'ROUTE_SOCKET_OWNERSHIP')
                    transition.integer(metadata['device'])
                    facts['unit_readback']['listen_stream'] = paths['sockets'][node]
            facts.update({key: metadata[key] for key in ('uid', 'gid', 'mode', 'inode')})
            if category in ('directories', 'units'):
                facts.update(content_sha256=content, approved_files=spec['approved_files'])
            transition.validate_resource_facts(spec, facts, self.plan['operation'])
            resources[identity] = facts
        core.require(len(resources) == 10, 'ROUTE_PREPARE_RESOURCE_SET')
        receipt = dict(operation=self.plan['operation'], plan_sha256=self.plan['_sha256'],
            package=paths['guard_package'], source_sha256=self.plan['runtime']['sha256'],
            config=generation['watchdog'], config_sha256=contract.sha(generation['watchdog']),
            sockets={node: dict(path=path, dev=observed['sockets'][node]['device'],
                **{key: observed['sockets'][node][key] for key in ('inode', 'uid', 'gid', 'mode')})
                for node, path in paths['sockets'].items()},
            files=unit_bindings + [expected[paths['guard_package'] + '/' + name]
                for name in ('continuity_transport.py', 'watchdog.json')], expiry_timer=timer)
        return dict(target='RU', observed_at=observed['observed_at'], resources=resources, native_receipt=receipt)

    def login(self, command, observed):
        core.require(command.target == 'OWNER' and command.name == 'login-install' and
                     self.login_source is not None and core.digest(self.login_source) == command.source_sha256,
                     'LOGIN_COMMAND_SOURCE_REQUIRED')
        core.require(observed['observed_at'] < self.plan['forward_expires_at'], 'LOGIN_READBACK_EXPIRED')
        root = Path(command.paths[1])
        catalog = transition.resource_catalog(self.candidate.value['generation'])
        selected = {identity: spec for identity, spec in catalog.items() if spec['stage'] == command.stage}
        core.require(len(selected) == 1, 'LOGIN_UNIT_CATALOG')
        identity, spec = next(iter(selected.items()))
        unit = Path(spec['path'])
        paths = dict(root=root, script=root / 'fc_owner_autostart.py', settings=root / 'settings.json',
            intent=root / 'install-intent.json', receipt=root / 'installed.json', unit=unit,
            enablement=unit.parent / 'default.target.wants' / unit.name)
        status = observed['status']
        record, original, actual = status['resource_catalog'], observed['intent'], observed['actual_resources']
        configuration = contract.sha(self.candidate.value['generation']['owner'])
        for value in (record, original):
            core.require(value['operation'] == self.plan['operation'] and value['plan_sha256'] == self.plan['_sha256']
                and value['config_sha256'] == configuration and value['expires_at'] == self.plan['expires_at'],
                'LOGIN_CATALOG_CONTEXT')
        core.require(record['intent_sha256'] == contract.sha(original) and record['resources'] == actual and
                     set(actual) == set(paths) and set(original['resources']) == set(paths), 'LOGIN_CATALOG_CHAIN')
        for name, path in paths.items():
            core.require(original['resources'][name] == dict(path=str(path), present=False), 'LOGIN_FOREIGN_PRESTATE')
            item = actual[name]
            core.require(item['path'] == str(path) and item['present'] is True and
                all(type(item[key]) is int for key in ('uid', 'gid', 'inode', 'device', 'mode')) and
                item['uid'] == os.geteuid() and item['gid'] == os.getegid() and item['inode'] > 0,
                'LOGIN_RESOURCE_OWNERSHIP')
            if name == 'enablement':
                core.require(item['kind'] == 'symlink' and
                    os.path.normpath(os.path.join(path.parent, item['target'])) == str(unit), 'LOGIN_ENABLEMENT_TARGET')
            else:
                mode = 0o700 if name == 'root' else 0o400 if name in ('script', 'settings') else 0o600
                core.require(item['kind'] == ('directory' if name == 'root' else 'file') and item['mode'] == mode,
                             'LOGIN_RESOURCE_MODE')
        core.require(actual['script']['sha256'] == command.source_sha256 and
            observed['script_binding'] == dict(path=command.paths[0], sha256=command.source_sha256,
                uid=os.geteuid(), gid=os.getegid(), mode=0o400) and
            observed['config_binding'] == dict(path=self.plan['local']['root'] + '/owner-package/owner.json',
                sha256=configuration, uid=os.geteuid(), gid=os.getegid(), mode=0o400), 'LOGIN_INPUT_FILES_CHANGED')
        settings = observed['settings']
        core.require(set(settings) == {'schema', 'uid', 'operation', 'expiry', 'agent_hint'} and
            settings['schema'] == 1 and type(settings['uid']) is int and settings['uid'] == os.geteuid() and
            settings['operation'] == self.plan['operation'] and settings['expiry'] == self.plan['expires_at'] and
            settings['agent_hint'] == self.plan['local']['agent_socket'] and
            actual['settings']['sha256'] == contract.sha(settings), 'LOGIN_SETTINGS_CHANGED')
        functions = [node for node in ast.parse(self.login_source).body
                     if isinstance(node, ast.FunctionDef) and node.name == 'render_unit']
        core.require(len(functions) == 1, 'LOGIN_UNIT_RENDERER')
        scope = dict(re=re, require=core.require, EXPIRY=self.plan['expires_at'])
        exec(compile(ast.Module(body=functions, type_ignores=[]), '<bound-login-unit-renderer>', 'exec'), scope)
        expected = scope['render_unit'](paths['script'], paths['settings'], command.source_sha256,
                                        actual['settings']['sha256'])
        core.require(actual['unit']['sha256'] == core.digest(expected), 'LOGIN_UNIT_CONTENT_CHANGED')
        core.require(status['resource_catalog_binding'] == dict(path=str(root / 'resources.json'),
            sha256=contract.sha(record), uid=os.geteuid(), gid=os.getegid(), mode=0o600) and
            record['linger'] == original['linger'] and record['preserved_parents'] == original['parents'],
            'LOGIN_CATALOG_BINDING_CHANGED')
        launcher, owner, process = status['launcher'], status['owner'], observed['process']
        core.require(launcher['Id'] == unit.name and launcher['LoadState'] == 'loaded' and
            launcher['ActiveState'] == 'active' and launcher['FragmentPath'] == str(unit) and
            launcher['UnitFileState'] == 'enabled' and launcher['InvocationID'], 'LOGIN_LAUNCHER_BINDING')
        expected_exec = 'path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I ' + str(paths['script']) + \
            ' --run --settings ' + str(paths['settings']) + ' --settings-sha ' + actual['settings']['sha256'] + \
            ' --self-sha ' + command.source_sha256 + ' ; ignore_errors=no'
        core.require(preflight.executable_binding(launcher['ExecStart']) == expected_exec, 'LOGIN_LAUNCHER_EXECUTABLE')
        core.require(owner['Id'] == self.plan['paths']['owner_unit'] and owner['LoadState'] == 'loaded' and
            owner['ActiveState'] == 'active' and type(process['pid']) is int and process['pid'] > 0 and
            owner['MainPID'] == str(process['pid']) and owner['InvocationID'] == process['invocation'] and
            all(owner[key] == original['owner'][key] for key in ('MainPID', 'InvocationID', 'ExecStart')) and
            process['operation'] == self.plan['operation'] and process['plan_sha256'] == self.plan['_sha256'] and
            process['config_sha256'] == configuration and process['expires_at'] == self.plan['forward_expires_at'] and
            process['boot_id'] == observed['boot_id'] and type(process['starttime']) is str and
            process['starttime'].isdecimal() and int(process['starttime']) > 0, 'LOGIN_OWNER_PROCESS_CHANGED')
        resource = {key: spec[key] for key in ('host', 'category', 'name', 'component_manifest_sha256', 'path')}
        resource.update({key: actual['unit'][key] for key in ('uid', 'gid', 'mode', 'inode')})
        resource.update(content_sha256=actual['unit']['sha256'], approved_files=spec['approved_files'],
            unit_readback=dict(id=unit.name, operation=self.plan['operation'], fragment_path=str(unit),
                boot_id=observed['boot_id'], invocation_id=launcher['InvocationID'],
                load_state=launcher['LoadState'], active_state=launcher['ActiveState']))
        transition.validate_resource_facts(spec, resource, self.plan['operation'])
        return dict(target='OWNER', observed_at=observed['observed_at'], resources={identity: resource},
                    catalog=record, runtime_resources=status['runtime_resources'], process=process)

    def grants(self, command, observed):
        node = command.target
        core.require(node in ('NL1', 'NL2') and command.name == 'grants-' + node and
                     observed['node'] == node, 'GRANT_COMMAND_TARGET')
        expected = expected_grants(self.plan, node)
        intent = observed['intent']
        core.require(intent['operation'] == self.plan['operation'] and
                     intent['plan_sha256'] == self.plan['_sha256'] and
                     intent['expires_at'] == self.plan['expires_at'], 'GRANT_INTENT_SCOPE')
        entries = intent['entries']
        core.require(len(entries) == len(expected) and {entry['path'] for entry in entries} == set(expected) and
                     set(observed['files']) == set(expected), 'GRANT_EXACT_FILE_SET')
        audit = self.plan['paths']['grants_audit']
        metadata = observed['audit']
        core.require(all(type(metadata[key]) is int for key in ('uid', 'gid', 'mode', 'inode')) and
                     metadata['directory'] is True and metadata['uid'] == metadata['gid'] == 0 and
                     metadata['mode'] == 0o700 and metadata['inode'] > 0, 'GRANT_AUDIT_OWNERSHIP')
        for index, entry in enumerate(entries):
            path = entry['path']
            spec = expected[path]
            before = {key: spec['before'][key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
            core.require(all(type(entry[key]) is int for key in ('index', 'uid', 'gid', 'mode')) and
                         entry == dict(before, index=index, added_sha256=spec['added_sha256'],
                                       after_sha256=spec['after_sha256']), 'GRANT_INTENT_PRESTATE_CHANGED')
            actual = observed['files'][path]
            core.require(actual['current'] == dict(before, sha256=spec['after_sha256']) and
                         actual['line_hashes'] == spec['line_hashes'], 'GRANT_ACTUAL_CONTENT_CHANGED')
            metadata = actual['metadata']
            core.require(all(type(metadata[key]) is int for key in ('uid', 'gid', 'mode', 'inode', 'nlink')) and
                         metadata['regular'] is True and metadata['nlink'] == 1 and metadata['inode'] > 0 and
                         all(metadata[key] == before[key] for key in ('uid', 'gid', 'mode')), 'GRANT_FILE_OWNERSHIP')
            for suffix, digest in (('before', before['sha256']), ('after', spec['after_sha256'])):
                core.require(actual[suffix] == dict(path=audit + '/' + str(index) + '-' + suffix,
                    sha256=digest, uid=0, gid=0, mode=0o600), 'GRANT_SAVED_PRESTATE_CHANGED')
        core.require(observed['intent_binding'] == dict(path=audit + '/grant-intent.json',
            sha256=contract.sha(intent), uid=0, gid=0, mode=0o600), 'GRANT_DURABLE_INTENT_CHANGED')
        core.require(observed['cleanup'] == dict(path=audit + '/grant_cleanup.py',
            sha256=self.cleanup_sha256, uid=0, gid=0, mode=0o600), 'GRANT_CLEANUP_SOURCE_CHANGED')
        units = observed['units']
        core.require(set(units) == {'.timer', '.service'}, 'GRANT_CLEANUP_UNIT_SET')
        base = self.plan['paths']['grant_expiry_base']
        for suffix, state in units.items():
            core.require(state['Id'] == base + suffix and state['LoadState'] == 'loaded' and
                         state['FragmentPath'] == '/run/systemd/transient/' + base + suffix,
                         'GRANT_CLEANUP_UNIT_OWNERSHIP')
        timer = units['.timer']
        calendar = datetime.datetime.fromtimestamp(self.plan['expires_at'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        core.require(timer['ActiveState'] == 'active' and timer['SubState'] == 'waiting' and
                     'OnCalendar=' + calendar + ' ;' in timer['TimersCalendar'] and
                     timer['Triggers'] == base + '.service', 'GRANT_CLEANUP_TIMER_BINDING')
        service = units['.service']
        executable = preflight.executable_binding(service['ExecStart'])
        core.require(executable == 'path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I ' +
            audit + '/grant_cleanup.py ' + audit + ' ; ignore_errors=no' and
            service['ActiveState'] == 'inactive', 'GRANT_CLEANUP_EXECUTABLE')
        return dict(target=node, grants={path: observed['files'][path]['current'] for path in expected},
                    audit=observed['audit'], units=units, observed_at=observed['observed_at'],
                    native_receipt=observed['intent'])

    def grant_resources(self, command, observed):
        catalog = transition.resource_catalog(self.candidate.value['generation'])
        resources = {}
        for identity, spec in catalog.items():
            if spec['host'] != command.target or spec['stage'] != command.stage:
                continue
            facts = {key: spec[key] for key in ('host', 'category', 'name', 'component_manifest_sha256', 'path')}
            if spec['category'] == 'directories':
                metadata = observed['audit']
                content_sha256 = contract.sha(dict(intent=observed['intent_binding'], cleanup=observed['cleanup'],
                                                   files=observed['files']))
            else:
                core.require(spec['category'] == 'units', 'GRANT_RESOURCE_CATEGORY')
                suffix = '.timer' if spec['name'].endswith('.timer') else '.service'
                state = observed['units'][suffix]
                entry = observed['unit_files'][suffix]
                metadata = entry['metadata']
                core.require(metadata['regular'] is True and metadata['nlink'] == 1 and
                             entry['binding']['path'] == spec['path'] and
                             all(entry['binding'][key] == metadata[key] for key in ('uid', 'gid', 'mode')),
                             'GRANT_UNIT_FILE_METADATA')
                content_sha256 = contract.checksum(entry['binding']['sha256'])
                facts['unit_readback'] = dict(id=state['Id'], operation=self.plan['operation'],
                    fragment_path=state['FragmentPath'], boot_id=observed['boot_id'],
                    invocation_id=state['InvocationID'],
                    main_pid=int(state['MainPID']) if suffix == '.service' else 0,
                    load_state=state['LoadState'], active_state=state['ActiveState'])
            facts.update({key: metadata[key] for key in ('uid', 'gid', 'mode', 'inode')})
            facts.update(content_sha256=content_sha256, approved_files=spec['approved_files'])
            transition.validate_resource_facts(spec, facts, self.plan['operation'])
            resources[identity] = facts
        core.require(len(resources) == 3, 'GRANT_RESOURCE_CATALOG')
        return resources
