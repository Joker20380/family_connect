"""Bound the accepted login installer to one reviewed successor generation."""

import ast
from functools import lru_cache
import json
from pathlib import Path
import re

from scripts import owner_week_successor as core


RECOVERY_GUARD = r'''
def r1_proc(pid,name):
 require(type(pid) is int and pid>0 and name in ('stat','cmdline'),'LOGIN_PROC_SCOPE')
 path=Path('/proc')/str(pid)/name
 descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  metadata=os.fstat(descriptor)
  require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid==os.geteuid(),'LOGIN_PROC_METADATA')
  with os.fdopen(os.dup(descriptor),'rb') as stream:raw=stream.read(262145)
  require(0<len(raw)<=262144,'LOGIN_PROC_SIZE')
  return raw
 finally:os.close(descriptor)

def r1_owner_process():
 before=state(OWNER_UNIT)
 require(running(before),'LOGIN_OWNER_NOT_RUNNING')
 pid=int(before['MainPID']);process=Path('/proc')/str(pid)
 descriptor=os.pidfd_open(pid)
 try:
  boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
  start=r1_proc(pid,'stat').decode().rsplit(')',1)[1].split()[19]
  argv=r1_proc(pid,'cmdline').split(b'\0')
  for expected in (str(PLAN_DIR/'owner-package/continuity_transport.py'),str(PLAN_DIR/'owner-package/owner.json'),CONFIG_SHA):
   require(expected.encode() in argv and expected in before['ExecStart'],'LOGIN_PROCESS_BINDING')
  require(process.stat().st_uid==os.geteuid(),'LOGIN_PROCESS_UID')
  require(before==state(OWNER_UNIT) and
   r1_proc(pid,'stat').decode().rsplit(')',1)[1].split()[19]==start and
   Path('/proc/sys/kernel/random/boot_id').read_text().strip()==boot,'LOGIN_PROCESS_CHANGED')
  import select
  poller=select.poll();poller.register(descriptor,select.POLLIN)
  require(not poller.poll(0),'LOGIN_PROCESS_EXITED')
  return dict(pid=pid,starttime=start,boot_id=boot,invocation=before['InvocationID'],
   operation=OPERATION,plan_sha256=PLAN_SHA,config_sha256=CONFIG_SHA,expires_at=EXPIRY-1)
 finally:os.close(descriptor)

def r1_prior_launches(directory):
 for path in sorted(Path(directory).glob('launch-*.json')):
  if path.name.endswith('-result.json'):
   require(re.fullmatch(r'launch-[a-f0-9]{32}-result\.json',path.name) and
    path.with_name(path.name.replace('-result.json','.json')).exists(),'LOGIN_ORPHAN_TERMINAL')
   continue
  require(re.fullmatch(r'launch-[a-f0-9]{32}\.json',path.name),'LOGIN_INTENT_NAME')
  intent=json.loads(read_file(path)[0]);terminal=path.with_name(path.stem+'-result.json')
  require(terminal.exists(),'LOGIN_UNFINISHED_INTENT_NO_REPLAY')
  result=json.loads(read_file(terminal)[0])
  for value in (intent,result):
   require(value.get('operation')==OPERATION and value.get('plan_sha256')==PLAN_SHA and
    value.get('config_sha256')==CONFIG_SHA and value.get('expires_at')==EXPIRY-1,'LOGIN_RECEIPT_SCOPE')
  require(result.get('invocation')==intent['invocation'] and result.get('returncode')==0 and
   type(result.get('returncode')) is int and type(result.get('process')) is dict,'LOGIN_UNKNOWN_NO_REPLAY')
  observed=result['process']
  require(observed.get('operation')==OPERATION and observed.get('plan_sha256')==PLAN_SHA and
   observed.get('config_sha256')==CONFIG_SHA and observed.get('expires_at')==EXPIRY-1 and
   type(observed.get('pid')) is int and observed['pid']>0 and observed.get('starttime') and
   observed.get('boot_id') and observed.get('invocation'),'LOGIN_PROCESS_RECEIPT_SCOPE')
  if Path('/proc/sys/kernel/random/boot_id').read_text().strip()!=observed['boot_id']:continue
  try:
   current=r1_proc(observed['pid'],'stat').decode().rsplit(')',1)[1].split()[19]
  except (FileNotFoundError,ProcessLookupError):continue
  require(current!=observed['starttime'],'LOGIN_PREVIOUS_PROCESS_ALIVE')
'''


RESOURCE_CATALOG = r'''
def r2_resource(path):
 path=Path(path)
 try:metadata=path.lstat()
 except FileNotFoundError:return dict(path=str(path),present=False)
 result=dict(path=str(path),present=True,uid=metadata.st_uid,gid=metadata.st_gid,
  mode=stat.S_IMODE(metadata.st_mode),device=metadata.st_dev,inode=metadata.st_ino)
 if stat.S_ISLNK(metadata.st_mode):result.update(kind='symlink',target=os.readlink(path))
 elif stat.S_ISDIR(metadata.st_mode):result.update(kind='directory')
 elif stat.S_ISREG(metadata.st_mode):
  require(metadata.st_nlink==1,'LOGIN_RESOURCE_HARDLINK')
  result.update(kind='file',sha256=digest(read_file(path)[0]))
 else:raise RuntimeError('LOGIN_RESOURCE_TYPE')
 return result

def r2_paths():
 root,units=locations()
 return dict(root=root,script=root/'fc_owner_autostart.py',settings=root/'settings.json',
  intent=root/'install-intent.json',receipt=root/'installed.json',unit=units/LAUNCHER_UNIT,
  enablement=units/'default.target.wants'/LAUNCHER_UNIT)

def r2_linger():
 result=subprocess.run(['loginctl','show-user',str(os.geteuid()),'--property=Linger','--value'],
  stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
 require(result.returncode==0 and result.stdout.strip() in (b'yes',b'no'),'LOGIN_LINGER_READBACK_UNKNOWN')
 return result.stdout.strip().decode()

def r2_catalog_intent_path():
 return PLAN_DIR/'owner-package/scoped-login-resources.intent.json'

def r2_catalog_prestate():
 paths=r2_paths();resources={name:r2_resource(path) for name,path in paths.items()}
 require(not any(value['present'] for value in resources.values()),'LOGIN_FOREIGN_OR_PARTIAL_RESOURCE')
 launcher=state(LAUNCHER_UNIT)
 require(absent(launcher),'LOGIN_EXISTING_LAUNCHER_NO_REPLAY')
 parents={str(path):r2_resource(path) for path in
  (paths['root'].parent,paths['unit'].parent,paths['enablement'].parent)}
 require(all(not value['present'] or (value['kind']=='directory' and
  value['uid'] in (0,os.geteuid()) and not value['mode']&0o022) for value in parents.values()),
  'LOGIN_PARENT_OWNERSHIP')
 record=dict(schema='fc-owner-login-resources-v1',operation=OPERATION,plan_sha256=PLAN_SHA,
  config_sha256=CONFIG_SHA,expires_at=EXPIRY,uid=os.geteuid(),gid=os.getegid(),
  resources=resources,parents=parents,launcher=launcher,owner=state(OWNER_UNIT),linger=r2_linger())
 write_new(r2_catalog_intent_path(),canonical(record))

def r2_catalog_finish():
 intent=json.loads(read_file(r2_catalog_intent_path())[0]);paths=r2_paths()
 require(intent['operation']==OPERATION and intent['plan_sha256']==PLAN_SHA and
  intent['config_sha256']==CONFIG_SHA and intent['expires_at']==EXPIRY and
  intent['uid']==os.geteuid() and intent['gid']==os.getegid(),'LOGIN_CATALOG_SCOPE')
 require(set(intent['resources'])==set(paths) and
  all(value==dict(path=str(paths[name]),present=False) for name,value in intent['resources'].items()),
  'LOGIN_CATALOG_PRESTATE')
 actual={name:r2_resource(path) for name,path in paths.items()}
 require(all(value['present'] and value['uid']==os.geteuid() and value['gid']==os.getegid()
  for value in actual.values()),'LOGIN_CATALOG_OWNERSHIP')
 for name in ('script','settings','unit','intent','receipt'):
  require(actual[name]['kind']=='file' and actual[name]['mode']==(0o400 if name in ('script','settings') else 0o600),
   'LOGIN_CATALOG_FILE_METADATA')
 require(actual['root']['kind']=='directory' and actual['root']['mode']==0o700,'LOGIN_CATALOG_DIRECTORY')
 require(actual['script']['sha256']==digest(read_file(__file__)[0]),'LOGIN_CATALOG_SCRIPT')
 settings=json.loads(read_file(paths['settings'])[0])
 require(settings['operation']==OPERATION and settings['expiry']==EXPIRY and settings['uid']==os.geteuid(),
  'LOGIN_CATALOG_SETTINGS')
 expected=render_unit(paths['script'],paths['settings'],actual['script']['sha256'],actual['settings']['sha256'])
 require(actual['unit']['sha256']==digest(expected),'LOGIN_CATALOG_UNIT_CONTENT')
 link=actual['enablement']
 require(link['kind']=='symlink' and paths['enablement'].resolve()==paths['unit'],
  'LOGIN_CATALOG_ENABLEMENT')
 owner=state(OWNER_UNIT);launcher=state(LAUNCHER_UNIT)
 require(all(owner.get(key)==intent['owner'].get(key) for key in ('MainPID','InvocationID','ExecStart')),
  'LOGIN_CATALOG_OWNER_CHANGED')
 require(launcher['LoadState']=='loaded' and launcher['ActiveState']=='active' and
  launcher['FragmentPath']==str(paths['unit']) and launcher['UnitFileState']=='enabled',
  'LOGIN_CATALOG_LAUNCHER_BINDING')
 require(r2_linger()==intent['linger'],'LOGIN_CATALOG_LINGER_CHANGED')
 record=dict(operation=OPERATION,plan_sha256=PLAN_SHA,config_sha256=CONFIG_SHA,expires_at=EXPIRY,
  intent_sha256=digest(canonical(intent)),resources=actual,launcher=launcher,owner=owner,linger=intent['linger'],
  preserved_parents=intent['parents'],runtime_policy='EXACT_SCOPED_LAUNCH_RECORDS_ONLY')
 write_new(paths['root']/'resources.json',canonical(record))
 return record

def r2_catalog_status(result):
 paths=r2_paths();root=paths['root']
 record=json.loads(read_file(root/'resources.json')[0])
 intent=json.loads(read_file(r2_catalog_intent_path())[0])
 require(record['operation']==OPERATION and record['plan_sha256']==PLAN_SHA and
  record['config_sha256']==CONFIG_SHA and record['expires_at']==EXPIRY and
  record['intent_sha256']==digest(canonical(intent)) and set(record['resources'])==set(paths),
  'LOGIN_CATALOG_CHAIN')
 require(intent['operation']==OPERATION and intent['plan_sha256']==PLAN_SHA and
  intent['config_sha256']==CONFIG_SHA and intent['expires_at']==EXPIRY and
  set(intent['resources'])==set(paths) and all(value==dict(path=str(paths[name]),present=False)
  for name,value in intent['resources'].items()),'LOGIN_CATALOG_ORIGINAL_SCOPE')
 for name,path in paths.items():
  require(record['resources'][name]==r2_resource(path),'LOGIN_CATALOG_RESOURCE_CHANGED')
 require(record['resources']['script']['sha256']==digest(read_file(__file__)[0]),'LOGIN_CATALOG_SCRIPT')
 settings=json.loads(read_file(paths['settings'])[0])
 require(set(settings)=={'schema','uid','operation','expiry','agent_hint'} and settings['schema']==1 and
  settings['uid']==os.geteuid() and settings['operation']==OPERATION and settings['expiry']==EXPIRY,
  'LOGIN_CATALOG_SETTINGS')
 expected=render_unit(paths['script'],paths['settings'],record['resources']['script']['sha256'],
  record['resources']['settings']['sha256'])
 require(record['resources']['unit']['sha256']==digest(expected),'LOGIN_CATALOG_UNIT_CONTENT')
 require(record['linger']==r2_linger(),'LOGIN_CATALOG_LINGER_CHANGED')
 allowed={path.name for path in paths.values() if path.parent==root}|{'resources.json'}
 runtime={}
 for path in root.iterdir():
  if path.name in allowed:continue
  require(path.name=='launch.lock' or re.fullmatch(r'launch-[a-f0-9]{32}(?:-result)?\.json',path.name),
   'LOGIN_UNCATALOGUED_RESOURCE')
  observed=r2_resource(path)
  require(observed['kind']=='file' and observed['mode']==0o600 and observed['uid']==os.geteuid() and
   observed['gid']==os.getegid(),'LOGIN_RUNTIME_OWNERSHIP')
  if path.name!='launch.lock':
   value=json.loads(read_file(path)[0])
   require(value['operation']==OPERATION and value['plan_sha256']==PLAN_SHA and
    value['config_sha256']==CONFIG_SHA and value['expires_at']==EXPIRY-1,'LOGIN_RUNTIME_SCOPE')
   peer=(path.with_name(path.name.replace('-result.json','.json')) if path.name.endswith('-result.json')
    else path.with_name(path.stem+'-result.json'))
   require(peer.is_file(),'LOGIN_RUNTIME_UNKNOWN_NO_CLEANUP')
   if path.name.endswith('-result.json'):
    prior=json.loads(read_file(peer)[0])
    require(type(value.get('returncode')) is int and value['returncode']==0 and
     value.get('invocation')==prior.get('invocation')==path.name[7:39] and
     type(value.get('process')) is dict,'LOGIN_RUNTIME_UNCONFIRMED_RESULT')
    process=value['process']
    require(process.get('operation')==OPERATION and process.get('plan_sha256')==PLAN_SHA and
     process.get('config_sha256')==CONFIG_SHA and process.get('expires_at')==EXPIRY-1 and
     type(process.get('pid')) is int and process['pid']>0 and process.get('boot_id') and
     process.get('starttime') and process.get('invocation'),'LOGIN_RUNTIME_PROCESS_BINDING')
  runtime[str(path)]=observed
 result.update(resource_catalog=record,resource_catalog_binding=binding(root/'resources.json'),
  runtime_resources=runtime,cleanup_authorized=False,restore_authorized=False)
 return result
'''


def render(accepted_raw, plan, config_sha256):
    core.require(core.digest(accepted_raw) == core.LOGIN_SOURCE_SHA256, 'ACCEPTED_LOGIN_SOURCE')
    return render_bound(accepted_raw, core.canonical(plan), config_sha256)


@lru_cache(maxsize=8)
def render_bound(accepted_raw, plan_raw, config_sha256):
    plan = json.loads(plan_raw)
    core.require(re.fullmatch(r'recovery-\d{8}-\d{6}-[a-f0-9]{8}', plan['operation']) is not None,
                 'LOGIN_OPERATION_SCOPE')
    core.require(plan['expires_at'] - plan['created_at'] == core.WEEK and
                 plan['forward_expires_at'] == plan['expires_at'] - 1, 'LOGIN_EXACT_WEEK')
    core.require(re.fullmatch('[a-f0-9]{64}', config_sha256) is not None and
                 re.fullmatch('[a-f0-9]{64}', plan['_sha256']) is not None, 'LOGIN_INPUT_DIGEST')
    root = Path(plan['local']['root'])
    core.require(root.is_absolute() and not any(character.isspace() for character in str(root)), 'LOGIN_PLAN_PATH')
    replacements = dict(PLAN_DIR=str(root), OPERATION=plan['operation'], OWNER_UNIT=plan['paths']['owner_unit'],
        LAUNCHER_UNIT='fc-mesh-owner-login-' + plan['operation'] + '.service', PLAN_SHA=plan['_sha256'],
        CONFIG_SHA=config_sha256, EXPIRY=plan['expires_at'], INSTALL_NAME='owner-login-' + plan['operation'])
    source = accepted_raw.decode()
    lines = source.splitlines(keepends=True)
    found = set()
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in replacements:
                core.require(node.lineno == node.end_lineno, 'LOGIN_CONSTANT_PREIMAGE')
                value = repr(replacements[name])
                lines[node.lineno - 1] = name + ' = ' + ('Path(' + value + ')' if name == 'PLAN_DIR' else value) + '\n'
                found.add(name)
    core.require(found == set(replacements), 'LOGIN_CONSTANT_SET')
    source = ''.join(lines)
    substitutions = {
        'OWNER login launcher until 2026-12-14': 'OWNER login launcher until Unix UTC {EXPIRY}',
        "config['ports'] == [49212, 49196]": "config['ports'] == " + repr([plan['r1']['ports'][node] for node in core.NODES]),
        "            intent = Path(directory) / ('launch-' + invocation + '.json')":
            "            r1_prior_launches(directory)\n            intent = Path(directory) / ('launch-' + invocation + '.json')",
        'invocation=invocation, expires_at=EXPIRY - 1, command=argv)))':
            'invocation=invocation, expires_at=EXPIRY - 1, command=argv, plan_sha256=PLAN_SHA, config_sha256=CONFIG_SHA)))',
        'canonical(dict(returncode=launched.returncode, at=int(time.time()),':
            'canonical(dict(returncode=launched.returncode, at=int(time.time()), operation=OPERATION,\n'
            '                    plan_sha256=PLAN_SHA, config_sha256=CONFIG_SHA, expires_at=EXPIRY-1, invocation=invocation,\n'
            '                    process=r1_owner_process() if launched.returncode==0 else None,',
        'def login_run(settings, directory):': RECOVERY_GUARD + RESOURCE_CATALOG + '\n\ndef login_run(settings, directory):',
        '    private_directory(root)\n    private_directory(units)':
            '    r2_catalog_prestate()\n    private_directory(root)\n    private_directory(units)',
        "    write_new(root / 'installed.json', canonical(receipt))\n    return installed_status()":
            "    write_new(root / 'installed.json', canonical(receipt))\n    r2_catalog_finish()\n    return installed_status()",
        "    return dict(result='OWNER_LOGIN_AUTOSTART_INSTALLED', operation=OPERATION,\n"
        "                expires_at=EXPIRY, launcher=state(LAUNCHER_UNIT), owner=state(OWNER_UNIT),\n"
        "                startup_reboot_tested=False, linger_changed=False)":
            "    return r2_catalog_status(dict(result='OWNER_LOGIN_AUTOSTART_INSTALLED', operation=OPERATION,\n"
            "                expires_at=EXPIRY, launcher=state(LAUNCHER_UNIT), owner=state(OWNER_UNIT),\n"
            "                startup_reboot_tested=False, linger_changed=False))",
    }
    for before, after in substitutions.items():
        core.require(source.count(before) == 1, 'LOGIN_RECOVERY_PREIMAGE')
        source = source.replace(before, after, 1)
    compile(source, '<bound-owner-week-login>', 'exec')
    return source.encode()
