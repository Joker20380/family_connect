"""Bound the accepted login installer to one reviewed successor generation."""

import ast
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


def render(accepted_raw, plan, config_sha256):
    core.require(core.digest(accepted_raw) == core.LOGIN_SOURCE_SHA256, 'ACCEPTED_LOGIN_SOURCE')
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
        'def login_run(settings, directory):': RECOVERY_GUARD + '\n\ndef login_run(settings, directory):',
    }
    for before, after in substitutions.items():
        core.require(source.count(before) == 1, 'LOGIN_RECOVERY_PREIMAGE')
        source = source.replace(before, after, 1)
    compile(source, '<bound-owner-week-login>', 'exec')
    return source.encode()
