"""Disposable-only ordered acquisition; frozen renewal and production remain unchanged."""

import inspect
from pathlib import Path
import time
import types

from scripts import owner_week_native_plan as native
from scripts import owner_week_successor as core


SCHEMA = 'fc-disposable-ordered-timers-v2'
SERIALIZER_SHA256 = '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
FROZEN_HOLD_SHA256 = '618a9204534636b0a42de08bc6fc48e9cb4ed875eb7906d44718b9c6ff4269f9'

REMOTE = r'''
TC_SCHEMA='fc-disposable-ordered-timers-v2'
TC_WRITERS=list(CR_UNITS)[:2]
TC_SERIALIZER='/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py'
def tc_definition(unit):
 state=unit_state(unit,['Id','LoadState','UnitFileState','NeedDaemonReload','FragmentPath','DropInPaths','Triggers','TriggeredBy','Restart'])
 require(state['LoadState']=='loaded' and state['NeedDaemonReload']=='no','TC_UNIT_UNAVAILABLE')
 paths=[state['FragmentPath'],*shlex.split(state['DropInPaths'])]
 require(all(paths) and len(paths)==len(set(paths)),'TC_DEFINITION_PATHS')
 return dict(state=state,files={path:binding(path) for path in paths})
def tc_inventory():
 return {unit:tc_definition(unit) for unit in [*CR_TIMERS,*TC_WRITERS]}
def tc_capture_stage():
 inventory=tc_inventory()
 for timer,writer in zip(CR_TIMERS,TC_WRITERS):
  require(inventory[timer]['state']['Triggers'].split()==[writer],'TC_TIMER_TRIGGER_GRAPH')
  require(inventory[writer]['state']['TriggeredBy'].split()==[timer],'TC_WRITER_TRIGGER_GRAPH')
  require(inventory[writer]['state']['Restart']=='no','TC_WRITER_RESTART')
 return inventory
def tc_stage(inventory=None):
 if inventory is None:inventory=tc_capture_stage()
 serializer=binding(TC_SERIALIZER)
 require(serializer['sha256']=='9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353','TC_SERIALIZER_CHANGED')
 durable_json(cr_audit()/'timer-coordination-staged.json',cr_stamp(schema=TC_SCHEMA,
  stage_binding=binding(cr_audit()/'staged.json'),inventory=inventory,serializer=serializer))
def tc_original():
 original=cr_json(cr_audit()/'timer-coordination-staged.json')
 require(original['schema']==TC_SCHEMA and original['operation']==P['plan']['operation'] and
  original['plan_sha256']==P['plan']['_sha256'],'TC_STAGE_SCOPE')
 require(original['stage_binding']==binding(cr_audit()/'staged.json'),'TC_STAGE_CHANGED')
 require(original['serializer']==binding(TC_SERIALIZER),'TC_SERIALIZER_CHANGED')
 current=tc_inventory();expected=json.loads(json.dumps(original['inventory']))
 for timer,writer in zip(CR_TIMERS,TC_WRITERS):
  if current[writer]['state']['TriggeredBy']=='':
   require(tc_state(timer)['ActiveState']=='inactive','TC_TRIGGER_EDGE_INCONSISTENT')
   expected[writer]['state']['TriggeredBy']=''
 rebound=cr_audit()/'consumers-rebound.json'
 if rebound.exists():
  record=cr_json(rebound);stage=cr_json(cr_audit()/'staged.json')
  require(record['operation']==P['plan']['operation'] and record['plan_sha256']==P['plan']['_sha256'] and
   record['result']=='CONSUMERS_REBOUND','TC_REBOUND_SCOPE')
  for writer in TC_WRITERS:
   cr_validate_unit(writer,stage,True)
   dropin=stage['dropins'][writer];entry=expected[writer]
   entry['files'][dropin]=stage['dropin_bindings'][writer]
   entry['state']['DropInPaths']=' '.join(sorted([*shlex.split(entry['state']['DropInPaths']),dropin]))
 require(expected==current,'TC_DEFINITION_OR_ENABLEMENT_CHANGED')
 return original
def tc_state(unit):
 return unit_state(unit,CR_PROPS+['Job'])
def tc_idle(unit):
 state=tc_state(unit)
 require(state['ActiveState']!='failed','TC_WRITER_FAILED')
 idle=(state['ActiveState']=='inactive' and state['SubState']=='dead' and state['MainPID']=='0' and state['Job'] in ('','0'))
 if idle:
  require(state['Result']=='success' and state['ExecMainStatus']=='0','TC_WRITER_FAILED')
  group=state.get('ControlGroup','')
  if group:
   require(group.startswith('/') and '..' not in Path(group).parts,'TC_CGROUP_PATH')
   path=Path('/sys/fs/cgroup')/group.lstrip('/')
   require(not path.exists() or all(not child.read_text().strip() for child in path.rglob('cgroup.procs')),'TC_CGROUP_BUSY')
 return idle
def tc_mark(**values):
 return cr_stamp(schema=TC_SCHEMA,boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
  monotonic_ns=time.monotonic_ns(),**values)
def tc_stop(label,timer):
 tc_original();admission=r1_switch_guard()
 before=tc_state(timer)
 require(before['ActiveState']=='active','TC_UNOWNED_INACTIVE_TIMER')
 target=cr_audit()/('timer-'+label)
 durable_json(str(target)+'.intent.json',tc_mark(timer=timer,before=before,admission=admission))
 admission=r1_switch_guard()
 remaining=(admission['expires_monotonic_ns']-time.monotonic_ns())/1e9
 require(remaining>0,'SWITCH_ADMISSION_EXPIRED')
 run(['systemctl','stop',timer],timeout=min(20,remaining))
 after=tc_state(timer)
 require(after['ActiveState']=='inactive' and after['Job'] in ('','0'),'TC_STOP_UNKNOWN')
 durable_json(str(target)+'.ack.json',tc_mark(timer=timer,after=after,
  intent_binding=binding(str(target)+'.intent.json')))
def tc_wait(writer,held):
 while True:
  tc_original();r1_switch_guard()
  require(all(tc_state(timer)['ActiveState']=='inactive' for timer in held),'TC_HOLD_LOST')
  if tc_idle(writer):return
  time.sleep(.025)
def tc_acquire():
 audit=cr_audit();stage=cr_json(audit/'staged.json');tc_original()
 require(all(stage['timers'][timer]['ActiveState']=='active' for timer in CR_TIMERS),'TC_ORIGINAL_NOT_ACTIVE')
 if tc_state(CR_TIMERS[1])['ActiveState']!='active':
  writer=tc_state(TC_WRITERS[0])
  require(writer['ActiveState'] in ('active','activating') and writer['MainPID']!='0','TC_UNCONFIRMED_DIRECTORY_HOLD')
 tc_stop('renewal-stop',CR_TIMERS[0])
 tc_wait(TC_WRITERS[0],[CR_TIMERS[0]])
 require(tc_state(CR_TIMERS[1])['ActiveState']=='active','TC_DIRECTORY_NOT_RESTORED_BY_RENEWAL')
 durable_json(audit/'timer-renewal-drained.json',tc_mark(writer=tc_state(TC_WRITERS[0]),directory=tc_state(CR_TIMERS[1])))
 durable_json(audit/'timers-hold-intent.json',tc_mark(timers=stage['timers'],
  original_binding=binding(audit/'timer-coordination-staged.json')))
 tc_stop('directory-stop',CR_TIMERS[1])
 tc_wait(TC_WRITERS[1],CR_TIMERS)
 require(tc_idle(TC_WRITERS[0]),'TC_RENEWAL_RESTARTED')
 return stage['timers']
def tc_restored_states():
 tc_original()
 states={timer:tc_state(timer) for timer in CR_TIMERS}
 if tc_idle(TC_WRITERS[0]):
  require(all(state['ActiveState']=='active' for state in states.values()),'TC_RESTORED_STATE_UNKNOWN')
  return states
 writer=tc_state(TC_WRITERS[0])
 require(states[CR_TIMERS[0]]['ActiveState']=='active' and
  writer['ActiveState'] in ('active','activating') and
  (writer['MainPID']!='0' or writer['Job'] not in ('','0')),'TC_RESTORED_STATE_UNKNOWN')
 raise RuntimeError('TC_RESTORE_CONFIRMATION_PENDING_WRITER')
def tc_confirm_restored_states():
 deadline=time.monotonic_ns()+20000000000
 while True:
  try:
   states=tc_restored_states()
   require(time.monotonic_ns()<deadline,'TC_RESTORE_CONFIRMATION_TIMEOUT')
   return states
  except RuntimeError as error:
   if str(error)!='TC_RESTORE_CONFIRMATION_PENDING_WRITER':raise
   require(time.monotonic_ns()<deadline,'TC_RESTORE_CONFIRMATION_TIMEOUT')
   time.sleep(.025)
def tc_readback(restored=False):
 audit=cr_audit();original=tc_original();stage=cr_json(audit/'staged.json')
 names=['timer-renewal-stop.intent','timer-renewal-stop.ack','timer-renewal-drained',
  'timers-hold-intent','timer-directory-stop.intent','timer-directory-stop.ack','timers-held']
 if restored:names+=['timers-restore-intent','timer-directory-start.intent','timer-directory-start.ack',
  'timer-renewal-start.intent','timer-renewal-start.ack','timers-restored']
 records={};bindings={}
 for name in names:
  filename=audit/(name+'.json');before=binding(filename);record=cr_json(filename)
  require(before==binding(filename),'TC_RECORD_CHANGED_DURING_READ')
  require(before['uid']==before['gid']==0 and before['mode']==0o600,'TC_RECEIPT_CUSTODY')
  require(record['operation']==P['plan']['operation'] and record['plan_sha256']==P['plan']['_sha256'],'TC_FOREIGN_RECEIPT')
  records[name]=record;bindings[name]=before
 ordered=names[:6]
 stamps=[records[name]['monotonic_ns'] for name in ordered]
 require(stamps==sorted(stamps) and len(set(stamps))==len(stamps),'TC_CAUSAL_ORDER')
 boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
 require(all(records[name]['boot_id']==boot for name in ordered),'TC_BOOT_CHANGED')
 for label,timer in zip(('renewal-stop','directory-stop'),CR_TIMERS):
  intent=records['timer-'+label+'.intent'];ack=records['timer-'+label+'.ack']
  require(intent['timer']==ack['timer']==timer and ack['intent_binding']==bindings['timer-'+label+'.intent'],'TC_ACK_BINDING')
  require(intent['before']['ActiveState']=='active' and ack['after']['ActiveState']=='inactive','TC_UNPROVEN_HOLD')
  admission=intent['admission']
  current=P['switch_admission']
  require(all(admission[key]==current[key] for key in ('boot_id','collected_monotonic_ns','expires_monotonic_ns')) and
   admission['admission_sha256']==hashlib.sha256(canonical(current)).hexdigest(),'TC_ADMISSION_CHANGED')
  require(admission['collected_monotonic_ns']<=admission['effect_monotonic_ns']<=intent['monotonic_ns']<ack['monotonic_ns']<admission['expires_monotonic_ns'],
   'TC_HOLD_OUTSIDE_ADMISSION')
 require(records['timers-hold-intent']['timers']==stage['timers'] and
  records['timers-hold-intent']['original_binding']==binding(audit/'timer-coordination-staged.json'),'TC_ORIGINAL_CHANGED')
 require(records['timers-held']['result']=='OWN_TIMERS_HELD','TC_HELD_NOT_CONFIRMED')
 if not restored:
  require(all(tc_state(timer)['ActiveState']=='inactive' for timer in CR_TIMERS),'TC_HOLD_LOST')
  require(all(tc_idle(writer) for writer in TC_WRITERS),'TC_WRITER_ACTIVE')
 else:
  require(records['timers-restored']['result']=='OWN_TIMERS_RESTORED','TC_RESTORE_NOT_CONFIRMED')
  for label,timer in zip(('directory-start','renewal-start'),reversed(CR_TIMERS)):
   intent=records['timer-'+label+'.intent'];ack=records['timer-'+label+'.ack']
   require(intent['timer']==ack['timer']==timer and ack['intent_binding']==bindings['timer-'+label+'.intent'] and
    intent['before']['ActiveState']=='inactive' and ack['after']['ActiveState']=='active' and
    intent['held_binding']==bindings['timers-held'] and intent['restore_binding']==bindings['timers-restore-intent'],
    'TC_RESTORE_ACK')
  stamps=[records['timer-'+label+'.'+kind]['monotonic_ns'] for label in ('directory-start','renewal-start') for kind in ('intent','ack')]
  require(stamps==sorted(stamps) and len(set(stamps))==4 and stamps[0]>records['timer-directory-stop.ack']['monotonic_ns'],
   'TC_RESTORE_CAUSAL_ORDER')
  states=tc_restored_states()
 for name in names:require(binding(audit/(name+'.json'))==bindings[name],'TC_RECORD_CHANGED_DURING_READ')
 tc_original()
 return tc_mark(result='ORDERED_TIMERS_RESTORED' if restored else 'ORDERED_TIMERS_HELD',
  records=records,bindings=bindings,inventory=original['inventory'],read_only=True)
def tc_restore(restore):
 require(restore==CR_TIMERS,'TC_RESTORE_SET')
 tc_readback()
 for label,timer in zip(('directory-start','renewal-start'),reversed(CR_TIMERS)):
  tc_original();before=tc_state(timer)
  require(before['ActiveState']=='inactive','TC_RESTORE_NOT_OWNED')
  target=cr_audit()/('timer-'+label)
  durable_json(str(target)+'.intent.json',tc_mark(timer=timer,before=before,
   held_binding=binding(cr_audit()/'timers-held.json'),restore_binding=binding(cr_audit()/'timers-restore-intent.json')))
  run(['systemctl','start',timer],timeout=20)
  after=tc_state(timer);require(after['ActiveState']=='active','TC_RESTORE_UNKNOWN')
  durable_json(str(target)+'.ack.json',tc_mark(timer=timer,after=after,intent_binding=binding(str(target)+'.intent.json')))
'''

READBACK = "print(json.dumps(tc_readback(P.get('timers_restored',False))))\n"


def restored_readback_source():
    from scripts import owner_week_backend_primitives as primitives
    snapshot = native.replace_once(primitives.TIMER_READBACK,
        'print(json.dumps(cr_stamp(', 'tc_snapshot=cr_stamp(')
    snapshot = native.replace_once(snapshot, 'remote_mutations=False)))', 'remote_mutations=False)')
    body = 'tc_before=tc_readback(True)\n' + snapshot + '''
tc_after=tc_readback(True)
require(tc_before['bindings']==tc_after['bindings'],'TC_RESTORE_BINDINGS_CHANGED')
require(all(state['ActiveState']=='active' for state in tc_snapshot['timers'].values()),'TC_RESTORE_CONFIRMATION_PENDING_WRITER')
tc_snapshot['ordered_confirmation']=dict(before=tc_before,after=tc_after)
return tc_snapshot
'''
    return 'def tc_combined_restored_readback():\n' + '\n'.join(' '+line for line in body.splitlines()) + '''
tc_confirmation_started=time.monotonic_ns()
tc_confirmation_deadline=tc_confirmation_started+20000000000
while True:
 try:
  tc_result=tc_combined_restored_readback()
  require(time.monotonic_ns()<tc_confirmation_deadline,'TC_RESTORE_CONFIRMATION_TIMEOUT')
  tc_result['confirmation_interval']=dict(start_ns=tc_confirmation_started,end_ns=time.monotonic_ns(),effects=False)
  print(json.dumps(tc_result));break
 except RuntimeError as error:
  if str(error)!='TC_RESTORE_CONFIRMATION_PENDING_WRITER':raise
  require(time.monotonic_ns()<tc_confirmation_deadline,'TC_RESTORE_CONFIRMATION_TIMEOUT')
  time.sleep(.025)
'''


def verify_restored(observation, operation, plan_sha256):
    from scripts import owner_week_backend_primitives as primitives
    primitives.verify_native_timer_holds(observation, operation, plan_sha256, restored=True)
    confirmation = observation['ordered_confirmation']
    for record in confirmation.values():
        core.require(record['operation'] == operation and record['plan_sha256'] == plan_sha256 and
                     record['schema'] == SCHEMA and record['boot_id'] == observation['boot_id'] and
                     record['result'] == 'ORDERED_TIMERS_RESTORED' and record['read_only'] is True,
                     'ORDERED_RESTORE_UNCONFIRMED')
    core.require(set(confirmation) == {'before', 'after'} and
                 confirmation['before']['bindings'] == confirmation['after']['bindings'] and
                 all(confirmation['before']['bindings'][name] == observation['record_bindings'][name]
                     for name in ('timers-hold-intent', 'timers-held', 'timers-restore-intent', 'timers-restored')) and
                 confirmation['before']['monotonic_ns'] <= observation['monotonic_ns'] <= confirmation['after']['monotonic_ns'],
                 'ORDERED_RESTORE_CAUSAL_READBACK')
    interval = observation['confirmation_interval']
    core.require(interval['effects'] is False and
                 interval['start_ns'] <= confirmation['before']['monotonic_ns'] <=
                 confirmation['after']['monotonic_ns'] <= interval['end_ns'] and
                 0 <= interval['end_ns'] - interval['start_ns'] < 20000000000,
                 'ORDERED_RESTORE_CONFIRMATION_WINDOW')


def render_finish(source):
    source = native.replace_once(source,
        "if restore:run(['systemctl','start',*restore],timeout=20)", 'tc_restore(restore)')
    return native.replace_once(source,
        'states={unit:cr_state(unit) for unit in CR_TIMERS}', 'states=tc_confirm_restored_states()')


def remaining(recovery):
    admission = recovery.payload()['switch_admission']
    core.require(admission['operation'] == recovery.plan['operation'] and
                 admission['plan_sha256'] == recovery.plan['_sha256'] and
                 admission['boot_id'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                 'ORDERED_TIMERS_ADMISSION_SCOPE')
    started, expires = admission['collected_monotonic_ns'], admission['expires_monotonic_ns']
    now = time.monotonic_ns()
    core.require(type(started) is int and type(expires) is int and
                 0 < expires-started <= 120000000000 and started <= now < expires, 'SWITCH_ADMISSION_EXPIRED')
    return (expires-now)/1e9


def ordered_rebind(self):
    freshness = self.fresh(quiet=False)
    with self._phase('rebind'):
        held = self.remote(self._ordered_services.PREDECESSOR_GUARD + self._ordered_services.HOLD_TIMERS,
                           self.payload(**freshness), timeout=min(remaining(self), 120))
        self.receipt('consumers-timers-held.json', held)
        observed = self.remote(READBACK, self.payload(), timeout=min(remaining(self), 30))
        core.require(observed['operation'] == self.plan['operation'] and observed['plan_sha256'] == self.plan['_sha256'] and
                     observed['result'] == 'ORDERED_TIMERS_HELD' and observed['read_only'] is True,
                     'ORDERED_TIMER_READBACK_UNCONFIRMED')
        self.receipt('consumers-ordered-timers-independent.json', observed)
        payload = self.payload(**self.fresh(wait_seconds=remaining(self)))
        worker = (self.route.REMOTE_COMMON + '\nP=json.loads(' + repr(core.canonical(payload).decode()) + ')\n' +
                  self.remote_source + self.rebind_worker_source)
        result = self.remote(self._ordered_services.PREDECESSOR_GUARD + self.rebind_start_source,
                             dict(payload, worker_source=worker), timeout=min(remaining(self), 60))
        return self.receipt('consumers-rebind-started.json', result)


def render_hold(original):
    core.require(core.digest(original.encode()) == FROZEN_HOLD_SHA256, 'ORDERED_TIMERS_FROZEN_PREIMAGE')
    begin = original.index("timers={unit:cr_state(unit) for unit in CR_TIMERS}\n")
    end = original.index("current=quiet_guard(P['plan'],'RU')\n")
    return original[:begin] + """for unit in (CR_LOAD,CR_HTTP):
 state=cr_state(unit)
 require(state['InvocationID']==stage['pre'][unit]['state']['InvocationID'] and state['ActiveState']=='active','CONSUMER_INVOCATION_CHANGED')
timers=tc_acquire()
""" + original[end:]


def bind_component(composition, previous):
    return bind_ordered(composition, previous)


def bind_ordered(composition, previous):
    core.require(previous.origin == 'DISPOSABLE_BASELINE' and native.disposable_runtime_profile(previous) is not None,
                 'ORDERED_TIMERS_DISPOSABLE_ONLY')
    recovery, services = composition['recovery'], composition['services']
    core.require('ordered_timers' not in recovery.provenance, 'ORDERED_TIMERS_ALREADY_BOUND')
    original_hold = services.HOLD_TIMERS
    common = native.SWITCH_GUARD + REMOTE
    recovery.remote_source += common
    recovery.stage_source = native.replace_once(recovery.stage_source, 'for unit,item in pre.items():',
        'tc_stage_inventory=tc_capture_stage()\nfor unit,item in pre.items():')
    recovery.stage_source += '\ntc_stage(tc_stage_inventory)\n'
    services.HOLD_TIMERS = render_hold(original_hold)
    recovery.rebind_start_source = 'tc_readback()\nr1_switch_guard()\n' + recovery.rebind_start_source
    recovery.rebind_start_source = native.replace_once(recovery.rebind_start_source,
        "run(['systemd-run','--quiet','--no-block'", "r1_switch_guard()\nrun(['systemd-run','--quiet','--no-block'")
    recovery.rebind_worker_source = 'tc_readback()\nr1_switch_guard()\n' + recovery.rebind_worker_source
    recovery.finish_source = render_finish(recovery.finish_source)
    services.RESTORE_BEFORE_CUTOVER = "raise RuntimeError('ORDERED_HOLD_UNKNOWN_NO_AUTOMATIC_RESTORE')\n"
    recovery.provenance['ordered_timers'] = dict(schema=SCHEMA, frozen_hold_sha256=core.digest(original_hold.encode()),
        serializer_sha256=SERIALIZER_SHA256, common_sha256=core.digest(common.encode()),
        hold_sha256=core.digest(services.HOLD_TIMERS.encode()), reader_sha256=core.digest(READBACK.encode()),
        restored_reader_sha256=core.digest(restored_readback_source().encode()),
        restored_acceptance_sha256=core.digest(inspect.getsource(verify_restored).encode()),
        rebind_sha256=core.digest(inspect.getsource(ordered_rebind).encode()))
    recovery._ordered_services = services
    recovery.rebind = types.MethodType(ordered_rebind, recovery)
    for label in ('remote', 'stage', 'finish', 'rebind_start', 'rebind_worker'):
        recovery.provenance[label + '_sha256'] = core.digest(getattr(recovery, label + '_source').encode())
    recovery.manifest_sha256 = core.digest(core.canonical(recovery.manifest))
    recovery._check_sources()
    return recovery.provenance['ordered_timers']
