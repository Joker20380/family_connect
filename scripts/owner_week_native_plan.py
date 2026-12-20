"""Exact legacy primitive composition for the existing R1.1 stage executor.

This module renders and validates plans/programs. It never grants production
authorization and does not dispatch an effect or maintain a second ledger.
"""

import base64
import copy
import json
import os
from pathlib import Path
import re
import stat
import time
import types

from scripts import owner_week_adapter as adapter
from scripts import owner_week_production_contract as contract
from scripts import owner_week_preflight as preflight
from scripts import owner_week_successor as core
from scripts import owner_week_mixed_runtime as mixed_runtime


SCHEMA = 'fc-owner-scoped-native-plan-v1'
CONSUMER_STAGE_PRESTATE = r'''
deadline=time.monotonic()+10
writers=('family-connect-credential-renewal.service','family-connect-restricted-directory-sync.service')
while True:
 pre=cr_snapshot();timers={unit:cr_state(unit) for unit in CR_TIMERS}
 after={unit:cr_state(unit) for unit in writers}
 samples=[pre[unit]['state'] for unit in writers]+list(after.values())
 require(all(value['ActiveState']!='failed' for value in samples),'CONSUMER_SNAPSHOT_WRITER_FAILED')
 if all(value['ActiveState']=='inactive' and value['SubState']=='dead' and value['MainPID']=='0' for value in samples):
  require(all(value['Result']=='success' and value['ExecMainStatus']=='0' for value in samples),'CONSUMER_SNAPSHOT_WRITER_FAILED')
  require(all(value['ActiveState']=='active' and value['SubState']=='waiting' for value in timers.values()),'CONSUMER_STAGE_TIMERS_NOT_WAITING')
  for unit,value in after.items():pre[unit]['state']=value
  break
 require(time.monotonic()<deadline,'CONSUMER_SNAPSHOT_WRITER_BUSY')
 time.sleep(.1)
'''
PREDECESSOR_READBACK = r'''
audit=carrier_path.parent
stage=json.loads(secure_read(audit/'staged.json'))
rebound=json.loads(secure_read(audit/'consumers-rebound.json'))
require(old['operation']==P['expected_operation'] and old['plan_sha256']==P['expected_plan_sha256'],'PREDECESSOR_SCOPE')
for receipt in (stage,rebound):
 require(receipt['operation']==old['operation'] and receipt['plan_sha256']==old['plan_sha256'],'PREDECESSOR_RECEIPT_SCOPE')
require(stage['manifest_sha256']==rebound['manifest_sha256']==binding(carrier_path)['sha256'] and
 rebound['result']=='CONSUMERS_REBOUND','PREDECESSOR_NOT_REBOUND')
predecessor=dict(operation=old['operation'],plan_sha256=old['plan_sha256'],expires_at=old['expires_at'],
 audit=P['old_audit'],consumer_manifest_binding=binding(carrier_path),consumer_manifest_sha256=binding(carrier_path)['sha256'],
 consumer_staged_binding=binding(audit/'staged.json'),consumers_rebound_binding=binding(audit/'consumers-rebound.json'),
 load_view=old['load_view'],load_view_files=stage['load_view_files'],dropin_bindings=stage['dropin_bindings'])
print(json.dumps(dict(prestate=result,predecessor=predecessor,
 carriers=dict(plan_binding=binding(carrier_path),files=files,roots=P['carrier_roots']),
 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),observed_monotonic_ns=time.monotonic_ns())))
'''
SWITCH_GUARD = r'''
def r1_switch_guard():
 admission=P['switch_admission']
 require(admission['operation']==P['plan']['operation'] and admission['plan_sha256']==P['plan']['_sha256'],'SWITCH_ADMISSION_SCOPE')
 require(admission['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'SWITCH_BOOT_CHANGED')
 started=admission['collected_monotonic_ns'];expires=admission['expires_monotonic_ns']
 require(type(started) is int and type(expires) is int and 0<expires-started<=120000000000,'SWITCH_ADMISSION_WINDOW')
 now=time.monotonic_ns()
 require(started<=now<expires,'SWITCH_ADMISSION_EXPIRED')
 require(time.time()<P['plan']['predecessor']['forward_expires_at']-1800,'SWITCH_PREDECESSOR_HEADROOM')
 return dict(boot_id=admission['boot_id'],
  collected_monotonic_ns=started,expires_monotonic_ns=expires,effect_monotonic_ns=now,
  admission_sha256=hashlib.sha256(canonical(admission)).hexdigest())
'''


def replace_once(source, before, after):
    core.require(source.count(before) == 1, 'NATIVE_ADAPTER_PREIMAGE')
    return source.replace(before, after, 1)


def disposable_runtime_profile(previous):
    profile = previous.descriptor.value.get('disposable_runtime')
    if profile is None:
        return None
    core.require(previous.origin in ('OFFLINE_ACCEPTED_GENERATION', 'DISPOSABLE_BASELINE',
        'DISPOSABLE_ACCEPTED_GENERATION') and previous.descriptor.value['simulation_only'] is True,
        'NATIVE_RUNTIME_PROFILE_PRODUCTION_FORBIDDEN')
    original = profile
    if any('mixed_runtime' in value for value in profile.values()):
        profile = mixed_runtime.validate_profile(profile)
    core.require(set(profile) == {'RU', 'NL1', 'NL2'}, 'NATIVE_RUNTIME_PROFILE_ROLES')
    for role, value in profile.items():
        core.require(value['schema'] == 'fc-disposable-native-runtime-binding-v1' and value['role'] == role and
            value['read_only'] is True and value['scope'] == 'DISPOSABLE_RUNTIME_CONFIGURATION_ONLY' and
            value['production_authorization'] is False and re.fullmatch('[a-f0-9-]{36}', value['boot_id']) is not None,
            'NATIVE_RUNTIME_PROFILE_SCOPE')
        root = '/opt/fc-issuance/' + role
        core.require(value['live'] == root + '/live' and value['state'] == root + '/state' and
            value['coordinator'] == ('/opt/fc-issuance/coordinator' if role == 'RU' else None) and
            value['package'] == '/var/lib/fc-profile-control/mesh2-fcb3116414571654' and
            value['interpreter'] == '/opt/apps/family_connect/friends-access/venv/bin/python' and
            value['publisher_unit'] == (None if role == 'RU' else 'fc-test-gateway.service') and
            value['source_sha256'] == contract.RUNTIME14, 'NATIVE_RUNTIME_PROFILE_LAYOUT')
        expected = {'node-fleet.json'} | ({'controller-fleet.json', 'gateway-routes.json'} if role == 'RU' else set())
        core.require(set(value['configurations']) == expected, 'NATIVE_RUNTIME_PROFILE_CONFIGURATION_SET')
        for name, binding in value['configurations'].items():
            core.require(binding['path'] == value['package'] + '/' + name and
                (binding['uid'], binding['gid'], binding['mode']) == (0, 0, 0o600) and
                re.fullmatch('[a-f0-9]{64}', binding['sha256']) is not None, 'NATIVE_RUNTIME_PROFILE_BINDING')
    core.require(len({value['source_capsule_sha256'] for value in profile.values()}) == 1 and
        re.fullmatch('[a-f0-9]{64}', profile['RU']['source_capsule_sha256']) is not None,
        'NATIVE_RUNTIME_PROFILE_CAPSULE')
    return copy.deepcopy(original)


def disposable_layout(source, profile):
    if profile is None:
        return source
    source = source.replace("Path('/opt/apps/family_connect/friends-restricted')", '_fc_native_base')
    for base in ('CR_BASE', 'BASE', 'base'):
        for suffix in ('transaction.json', ''):
            relative = 'renewal-coordinator' + ('/' + suffix if suffix else '')
            source = source.replace(base + "/'" + relative + "'",
                "Path('/opt/fc-issuance/coordinator" + ('/' + suffix if suffix else '') + "')")
    source = source.replace("'renewal-state", "'state")
    source = source.replace("'family-connect-restricted-bootstrap.service'", "'fc-test-gateway.service'")
    source = source.replace("'a3fae10e013b770bf4edf1e18ceec3046c4670feee784f3f567ea0a256c30801'",
        repr(profile['RU']['configurations']['controller-fleet.json']['sha256']))
    prefix = r'''
import hashlib as _fc_hashlib
import json as _fc_json
import os as _fc_os
import stat as _fc_stat
from pathlib import Path
_fc_native_role=Path('/etc/fc-fixture-role').read_text()
_fc_native_profiles=PROFILE
if _fc_native_role not in _fc_native_profiles:raise RuntimeError('NATIVE_RUNTIME_ROLE')
_fc_native_binding=_fc_native_profiles[_fc_native_role]
if Path('/proc/sys/kernel/random/boot_id').read_text().strip()!=_fc_native_binding['boot_id']:raise RuntimeError('NATIVE_RUNTIME_BOOT_CHANGED')
_fc_native_base=Path('/opt/fc-issuance')/_fc_native_role
for _fc_expected in _fc_native_binding['configurations'].values():
 _fc_path=Path(_fc_expected['path'])
 if _fc_path.resolve()!=_fc_path:raise RuntimeError('NATIVE_RUNTIME_CONFIG_PATH')
 _fc_fd=_fc_os.open(_fc_path,_fc_os.O_RDONLY|_fc_os.O_NOFOLLOW)
 try:
  _fc_before=_fc_os.fstat(_fc_fd)
  if not _fc_stat.S_ISREG(_fc_before.st_mode) or _fc_before.st_size>65536:raise RuntimeError('NATIVE_RUNTIME_CONFIG_SIZE')
  _fc_bytes=_fc_os.read(_fc_fd,65537)
  for _fc_after in (_fc_os.fstat(_fc_fd),_fc_path.lstat()):
   if any(getattr(_fc_after,_fc_field)!=getattr(_fc_before,_fc_field) for _fc_field in ('st_dev','st_ino','st_mode','st_uid','st_gid','st_size','st_mtime_ns','st_ctime_ns')):raise RuntimeError('NATIVE_RUNTIME_CONFIG_RACE')
  if (_fc_before.st_uid,_fc_before.st_gid,_fc_stat.S_IMODE(_fc_before.st_mode))!=(0,0,0o600):raise RuntimeError('NATIVE_RUNTIME_CONFIG_METADATA')
  if _fc_hashlib.sha256(_fc_bytes).hexdigest()!=_fc_expected['sha256']:raise RuntimeError('NATIVE_RUNTIME_CONFIG_CHANGED')
 finally:_fc_os.close(_fc_fd)
'''.replace('PROFILE', repr(profile))
    extension = mixed_runtime.reader_prefix(profile) if 'mixed_runtime' in profile['RU'] else ''
    result = prefix + extension + source
    compile(result, '<disposable-native-layout>', 'exec')
    return result


def disposable_reference(reference, renewal, profile):
    if profile is None:
        return reference
    renewal.BASES = {role: value['package'] for role, value in profile.items()}
    remote = replace_once(reference.REMOTE, "BASE=Path('/opt/apps/family_connect/friends-restricted')",
        "BASE=Path(_fc_native_binding['live'])")
    remote = replace_once(remote, "STATE=BASE/'renewal-state'", "STATE=Path(_fc_native_binding['state'])")
    remote = replace_once(remote, 'checked=verify_archive(BASE,operation)', 'checked=verify_archive(_fc_native_base,operation)')
    values = vars(reference) | dict(
        PACKAGES={role: (Path(value['package']).name, value['configurations']['node-fleet.json']['sha256'])
                  for role, value in profile.items()},
        INTERPRETERS={role: value['interpreter'] for role, value in profile.items()},
        REMOTE=disposable_layout(remote, profile),
        strict_program=lambda accepted: disposable_layout(reference.strict_program(accepted), profile))
    return types.SimpleNamespace(**values)


def material_reference(reference, renewal, profile):
    reference = disposable_reference(reference, renewal, profile)
    def strict_program(accepted_renewal):
        return replace_once(reference.strict_program(accepted_renewal),
            "crl_sha256=rr_digest(material['crl'].encode()))",
            "crl_sha256=rr_digest(material['crl'].encode()), "
            "leaf_sha256=rr_digest(material['certificate'].encode()), "
            "minimum_crl=public.get('minimum_crl'), minimum_revision=public.get('minimum_revision'))")
    return types.SimpleNamespace(**(vars(reference) | {'strict_program': strict_program}))


def initial_expiry_guard(kind, cleanup_sha256):
    import inspect
    core.require(kind in ('route', 'grant') and re.fullmatch('[a-f0-9]{64}', cleanup_sha256) is not None,
                 'NATIVE_INITIAL_EXPIRY_KIND')
    binding = inspect.getsource(preflight.executable_binding).replace('core.require', 'require')
    source = r'''
initial_plan=P['plan'];initial_kind=KIND
initial_audit=Path(initial_plan['paths']['audit' if initial_kind=='route' else 'grants_audit'])
initial_base=initial_plan['paths']['expiry_base' if initial_kind=='route' else 'grant_expiry_base']
initial_expiry=initial_plan['forward_expires_at' if initial_kind=='route' else 'expires_at']
initial_cleanup=initial_audit/(initial_kind+'_cleanup.py')
initial_binding=binding(initial_cleanup)
require(initial_binding['sha256']==CLEANUP_SHA and (initial_binding['uid'],initial_binding['gid'],initial_binding['mode'])==(0,0,0o600),'INITIAL_EXPIRY_SOURCE_CHANGED')
initial_properties=['Id','LoadState','ActiveState','SubState','FragmentPath','ExecStart','TimersCalendar','Triggers']
initial_units={suffix:unit_state(initial_base+suffix,initial_properties) for suffix in ('.service','.timer')}
for initial_suffix,initial_state in initial_units.items():
 require(initial_state['Id']==initial_base+initial_suffix and initial_state['LoadState']=='loaded' and initial_state['FragmentPath']=='/run/systemd/transient/'+initial_base+initial_suffix,'INITIAL_EXPIRY_UNIT_OWNERSHIP')
 initial_fragment=binding(initial_state['FragmentPath'])
 require((initial_fragment['uid'],initial_fragment['gid'],initial_fragment['mode'])==(0,0,0o644),'INITIAL_EXPIRY_UNIT_METADATA')
initial_timer=initial_units['.timer'];initial_service=initial_units['.service']
initial_calendar=datetime.datetime.fromtimestamp(initial_expiry,datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
require(initial_timer['ActiveState']=='active' and initial_timer['SubState']=='waiting' and initial_timer['Triggers']==initial_base+'.service' and 'OnCalendar='+initial_calendar+' ;' in initial_timer['TimersCalendar'],'INITIAL_EXPIRY_TIMER_CHANGED')
initial_exec='path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I -B '+str(initial_cleanup)+' '+str(initial_audit)+' ; ignore_errors=no'
require(initial_service['ActiveState']=='inactive' and executable_binding(initial_service['ExecStart'])==initial_exec,'INITIAL_EXPIRY_EXECUTABLE_CHANGED')
initial_intent=initial_audit/('route-install-intent.json' if initial_kind=='route' else 'grant-intent.json')
initial_record=json.loads(secure_read(initial_intent))
require(initial_record['operation']==initial_plan['operation'] and initial_record['plan_sha256']==initial_plan['_sha256'] and initial_record['expires_at']==initial_plan['expires_at'],'INITIAL_EXPIRY_INTENT_CHANGED')
initial_installed=json.loads(secure_read(initial_audit/('initial-route.json' if initial_kind=='route' else 'initial-grants.json')))
if initial_kind=='route':
 require(initial_record['forward_expires_at']==initial_plan['forward_expires_at'] and initial_record['units']==[*initial_plan['paths']['socket_units'].values(),*initial_plan['paths']['proxy_units'].values()] and initial_record['unit_files']==[value for value in initial_installed['files'] if value['path'].startswith('/run/systemd/system/')],'INITIAL_EXPIRY_ROUTE_OWNERSHIP_CHANGED')
else:
 require(initial_record['entries']==initial_installed['entries'],'INITIAL_EXPIRY_GRANT_OWNERSHIP_CHANGED')
'''.replace('KIND', repr(kind)).replace('CLEANUP_SHA', repr(cleanup_sha256))
    compile(binding + source, '<initial-expiry-readback>', 'exec')
    return binding + source


def initial_readonly_composition(root, manifest, tools, previous):
    from scripts import owner_week_generation as generation
    core.require(manifest['kind'] == generation.INITIAL_INSTALLATION and
        previous.origin == 'DISPOSABLE_BASELINE' and previous.descriptor.value['initial_installation'] is True,
        'NATIVE_INITIAL_READONLY_SCOPE')
    profile = disposable_runtime_profile(previous)
    core.require(profile is not None, 'NATIVE_INITIAL_RUNTIME_BINDING_REQUIRED')
    root = Path(root).absolute()
    accepted_route, services, _ = core.legacy_components(tools)
    plan = json.loads(generation.read_document(root, manifest, 'plan.json'))
    plan['_sha256'] = manifest['plan_sha256']
    frozen = Path(plan['successor']['bundle'])
    accepted_route.load_components(frozen)
    imports = {}
    modules = []
    for name in ('fc_route_recovery.py', 'fc_consumer_recovery.py', 'fc_renewal_recovery.py'):
        raw = core.read_bound(frozen / name, dict(core.binding(frozen / name), sha256=accepted_route.COMPONENT_HASHES[name]))
        module = accepted_route._isolated_module('_initial_native_' + name.removesuffix('.py'), frozen / name, raw, imports)
        imports[name.removesuffix('.py')] = module
        modules.append(module)
    route, consumer, renewal = modules
    route.REMOTE_COMMON = disposable_layout(route.REMOTE_COMMON, profile)
    route.VERIFY_RU = replace_once(route.VERIFY_RU, "audit/'route-prepared.json'", "audit/'initial-route.json'")
    route.VERIFY_RU = replace_once(route.VERIFY_RU,
        "require(stage['operation']==plan['operation']",
        "require(stage['result']=='INITIAL_ROUTE_OBSERVED' and stage['accepted_generation'] is False,'INITIAL_ROUTE_SCOPE')\n"
        "require(stage['operation']==plan['operation']")
    for node, before in (('nl1', '48212'), ('nl2', '48196')):
        route.VERIFY_RU = re.sub(r'\b' + before + r'\b', str(previous.descriptor.value['ports'][node]), route.VERIFY_RU)
    route.VERIFY_GRANTS = replace_once(route.VERIFY_GRANTS, "audit/'grants-installed.json'", "audit/'initial-grants.json'")
    route.VERIFY_GRANTS = replace_once(route.VERIFY_GRANTS,
        "require(result['operation']==plan['operation']",
        "require(result['result']=='INITIAL_GRANTS_OBSERVED' and result['accepted_generation'] is False,'INITIAL_GRANT_SCOPE')\n"
        "require(result['operation']==plan['operation']")
    route.VERIFY_RU = initial_expiry_guard('route', core.digest(route.ROUTE_CLEANUP.encode())) + route.VERIFY_RU
    route.VERIFY_GRANTS = initial_expiry_guard('grant', core.digest(route.GRANT_CLEANUP.encode())) + route.VERIFY_GRANTS
    def load(location):
        core.require(Path(location).absolute() == root and
            core.digest(generation.read_document(root, manifest, 'plan.json')) == plan['_sha256'],
            'NATIVE_INITIAL_PLAN_CHANGED')
        return copy.deepcopy(plan)
    bridge = types.SimpleNamespace(load_plan=load, get_route=lambda value: route,
        load_components=lambda location: (route, consumer, renewal, None), remote_json=route.remote_json)
    path = Path(tools).absolute() / 'fc_week_verify.py'
    raw = core.read_bound(path, dict(core.binding(path), sha256=core.TOOL_HASHES[path.name]))
    verifier = accepted_route._isolated_module('_initial_native_verifier', path, raw, {'fc_week_route': bridge})
    original_reference = verifier._reference
    verifier._reference = lambda value: material_reference(original_reference(value), renewal, profile)
    return dict(plan=plan, route=route, bridge=bridge, services=services, verifier=verifier)


def switch_worker(services, original):
    source = services.week_rebind_worker(original)
    source = replace_once(source,
        " durable_json(audit/'overrides-intent.json',cr_stamp(dropins=stage['dropin_bindings']))",
        " durable_json(audit/'actual-switch-intent.json',cr_stamp(**r1_switch_guard()))\n"
        " durable_json(audit/'overrides-intent.json',cr_stamp(dropins=stage['dropin_bindings']))")
    source = replace_once(source, " cr_write_override(CR_HTTP,stage);run(['systemctl','daemon-reload'])",
        " durable_json(audit/'actual-http-switch-intent.json',cr_stamp(**r1_switch_guard()))\n"
        " r2_write_override(CR_HTTP,stage);run(['systemctl','daemon-reload'])")
    source = replace_once(source, ' for unit in list(CR_UNITS)[:3]:cr_write_override(unit,stage)',
                          ' for unit in list(CR_UNITS)[:3]:r2_write_override(unit,stage)')
    recorder = r'''
def r2_write_override(unit,stage):
 guarded=r1_switch_guard()
 cr_write_override(unit,stage)
 completed=time.monotonic_ns()
 require(completed<guarded['expires_monotonic_ns'],'SWITCH_EFFECT_DEADLINE_UNCONFIRMED')
 invocation=os.environ.get('INVOCATION_ID','')
 require(re.fullmatch('[a-f0-9]{32}',invocation) is not None,'SWITCH_WORKER_INVOCATION')
 durable_json(cr_audit()/('override-applied-'+unit+'.json'),cr_stamp(unit=unit,guard=guarded,
  completed_monotonic_ns=completed,dropin=binding(stage['dropins'][unit]),invocation_id=invocation,
  pid=os.getpid(),start_ticks=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])))
'''
    result = SWITCH_GUARD + recorder + source
    compile(result, '<r1-actual-switch-worker>', 'exec')
    return result


def native_probe(original):
    source = replace_once(original, 'import hashlib,json,os,subprocess,sys,time',
                          'import base64,hashlib,json,os,subprocess,sys,time\nfrom pathlib import Path')
    source = replace_once(source, "results.append(dict(target=item['argv'][-2]",
        "results.append(dict(argv=item['argv'],request_b64=base64.b64encode(raw).decode(),"
        "stdout_b64=base64.b64encode(value.stdout).decode(),stderr_b64=base64.b64encode(value.stderr).decode(),"
        "target=item['argv'][-2]")
    source = replace_once(source, "print(json.dumps(dict(kind=Q['kind'],uid=os.geteuid(),results=results,read_only=True)))",
        "print(json.dumps(dict(kind=Q['kind'],uid=os.geteuid(),results=results,read_only=True,"
        "identity=dict(pid=os.getpid(),start_ticks=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19]),"
        "cgroup=Path('/proc/self/cgroup').read_text().strip(),mount_namespace=os.readlink('/proc/self/ns/mnt'),"
        "wrapper_sha256=hashlib.sha256(Path('/usr/bin/ssh').read_bytes()).hexdigest()))))")
    compile(source, '<native-qualification-probe>', 'exec')
    return source


def programs(previous, candidate, tools, frozen):
    route, services, _ = core.legacy_components(tools)
    native, consumers, _, _ = route.load_components(frozen)
    ports = candidate.value['generation']['ports']
    source = core.read_bound(Path(frozen) / 'fc_route_recovery.py', core.binding(Path(frozen) / 'fc_route_recovery.py'))
    core.require(core.digest(source) == route.COMPONENT_HASHES['fc_route_recovery.py'], 'NATIVE_ROUTE_SOURCE')
    constants = {}
    import ast
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ('PREPARE_ROUTE', 'VERIFY_RU', 'STATUS_REMOTE', 'APPLY_GRANTS'):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    core.require(set(constants) == {'PREPARE_ROUTE', 'VERIFY_RU', 'STATUS_REMOTE', 'APPLY_GRANTS'},
                 'NATIVE_PROGRAM_SET')
    for name in ('PREPARE_ROUTE', 'VERIFY_RU', 'STATUS_REMOTE'):
        for node, before in (('nl1', '48212'), ('nl2', '48196')):
            core.require(before in constants[name], 'NATIVE_PORT_PREIMAGE')
            constants[name] = re.sub(r'\b' + before + r'\b', str(ports[node]), constants[name])
    constants['VERIFY_RU'] = replace_once(constants['VERIFY_RU'],
        "stage=json.loads(secure_read(audit/'route-prepared.json'))", "stage=P['verified_stage']")
    constants['REMOTE_COMMON'] = native.REMOTE_COMMON[:native.REMOTE_COMMON.index('def week_transport_guard')]
    quiet = route.WEEK_GUARDS[route.WEEK_GUARDS.index('def quiet_guard'):]
    guard = "\ndef week_transport_guard(plan,node):\n require(os.geteuid()==0,'ROOT_REQUIRED')\n"
    guard += " require(node in ('RU','NL1','NL2'),'NODE_SCOPE')\n"
    guard += " require(plan['schema']==" + repr(SCHEMA) + ",'R1_PLAN_SCHEMA')\n"
    guard += " require(plan['operation']==" + repr(candidate.value['operation']) + ",'R1_OPERATION_SCOPE')\n"
    guard += " require(plan['r1']['candidate_sha256']==" + repr(candidate.sha256) + ",'R1_CANDIDATE_SCOPE')\n"
    guard += " require(plan['r1']['ports']==" + repr(ports) + ",'WEEK_PORT_SCOPE')\n"
    guard += " require(plan['predecessor']['operation']==" + repr(previous.descriptor.value['operation'])
    guard += " and plan['predecessor']['plan_sha256']==" + repr(previous.plan_sha256) + ",'PREDECESSOR_SCOPE')\n"
    guard += " require(plan['expires_at']-plan['created_at']==604800 and plan['forward_expires_at']==plan['expires_at']-1,'WEEK_PLAN_WINDOW')\n"
    guard += " require(plan['created_at']<=time.time()<plan['forward_expires_at']-300,'INSUFFICIENT_WINDOW')\n"
    quiet = quiet.replace("expected=P.get('current_credential_operation')",
        "expected=P.get('current_credential_operation',plan['prestate']['RU']['transaction']['operation_id'])")
    constants['REMOTE_COMMON'] += guard + quiet
    constants['REBIND_WORKER'] = switch_worker(services, consumers.REBIND_WORKER)
    profile = disposable_runtime_profile(previous)
    if profile is not None:
        constants = {name: disposable_layout(value, profile) for name, value in constants.items()}
    for name, value in constants.items():
        compile(value, '<r1-' + name + '>', 'exec')
    return constants


def load_bound_plan(directory, candidate, previous, sources):
    directory = Path(directory).absolute()
    metadata = directory.lstat()
    core.require(directory.resolve() == directory and stat.S_ISDIR(metadata.st_mode) and
                 metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o700,
                 'NATIVE_PRIVATE_DIRECTORY')
    raw = core.read_bound(directory / 'plan.json', core.binding(directory / 'plan.json'))
    expected = core.read_bound(directory / 'plan.sha256', core.binding(directory / 'plan.sha256')).decode().strip()
    core.require(core.digest(raw) == expected, 'NATIVE_PLAN_CHANGED')
    plan = json.loads(raw)
    generation = candidate.value['generation']
    core.require('_sha256' not in plan and plan['schema'] == SCHEMA and plan['local']['root'] == str(directory),
                 'NATIVE_PLAN_LOCATION_OR_SCHEMA')
    core.require(plan['r1']['candidate_sha256'] == candidate.sha256 and
                 plan['r1']['predecessor_sha256'] == previous.descriptor.sha256 and
                 plan['r1']['sources'] == sources, 'NATIVE_SOURCE_OR_PARENT_CHANGED')
    for field in ('operation', 'created_at', 'expires_at', 'forward_expires_at', 'paths', 'runtime', 'grant_specs'):
        core.require(plan[field] == generation[field], 'NATIVE_GENERATION_CHANGED')
    core.require(plan['predecessor']['operation'] == previous.descriptor.value['operation'] and
                 plan['predecessor']['plan_sha256'] == previous.plan_sha256 and
                 plan['carriers'] == previous.descriptor.value['carriers'] and
                 plan['r1']['ports'] == generation['ports'], 'NATIVE_PREDECESSOR_OR_PORTS_CHANGED')
    prior_root = Path(plan['local']['owner_config_input']['path']).parent.parent
    prior_raw = core.read_bound(prior_root / 'plan.json', core.binding(prior_root / 'plan.json'))
    core.require(core.digest(prior_raw) == previous.plan_sha256, 'NATIVE_PARENT_PLAN_CHANGED')
    prior_plan = json.loads(prior_raw)
    expected_local = copy.deepcopy(prior_plan['local'])
    expected_local.update(root=str(directory), owner_config_input=dict(
        path=str(prior_root / 'owner-package/owner.json'), **core.binding(prior_root / 'owner-package/owner.json')))
    core.require(expected_local['owner_config_input']['sha256'] == contract.sha(previous.descriptor.value['owner']),
                 'NATIVE_PARENT_OWNER_CHANGED')
    core.require(plan['local'] == expected_local and plan['successor'] == prior_plan['successor'] and
                 plan['source_sha256'] == prior_plan['source_sha256'], 'NATIVE_ADMINISTRATIVE_BINDINGS_CHANGED')
    core.require(plan.get('disposable_runtime') == disposable_runtime_profile(previous) ==
                 prior_plan.get('disposable_runtime'), 'NATIVE_RUNTIME_PROFILE_CHANGED')
    plan['_sha256'] = expected
    return plan


def prepare_readback_transport(route, resolver):
    import ast
    transport = route.remote_json
    verifier_body = ast.dump(ast.parse(route.VERIFY_RU), include_attributes=False)

    def requires_prepare(source):
        if source == route.VERIFY_RU:
            return True
        if not source.startswith('try:\n'):
            return False
        body = ast.parse(source).body
        return len(body) == 1 and isinstance(body[0], ast.Try) and ast.dump(
            ast.Module(body=body[0].body, type_ignores=[]), include_attributes=False) == verifier_body

    def remote_json(plan, node, source, parameters, **keywords):
        if requires_prepare(source):
            core.require(node == 'RU' and parameters == dict(plan=plan), 'NATIVE_ROUTE_VERIFY_PAYLOAD')
            core.require(callable(resolver), 'NATIVE_PREPARE_RESOLVER_REQUIRED')
            stage = resolver(route, plan, 'prepare', fresh=True)
            core.require(stage['operation'] == plan['operation'] and stage['plan_sha256'] == plan['_sha256'],
                         'NATIVE_PREPARE_RESOLVER_SCOPE')
            parameters = dict(parameters, verified_stage=stage)
        return transport(plan, node, source, parameters, **keywords)

    return remote_json


def composition(directory, previous, candidate, tools, sources, *, receipt_resolver=None):
    directory = Path(directory).absolute()
    plan = load_bound_plan(directory, candidate, previous, sources)
    profile = disposable_runtime_profile(previous)
    accepted_route, accepted_services, _ = core.legacy_components(tools)
    frozen = Path(plan['successor']['bundle'])
    accepted_route.load_components(frozen)
    rendered = programs(previous, candidate, tools, frozen)
    def frozen_source(name):
        expected = dict(core.binding(frozen / name), sha256=accepted_route.COMPONENT_HASHES[name])
        return core.read_bound(frozen / name, expected)
    route_raw = frozen_source('fc_route_recovery.py')
    route_source = replace_once(route_raw.decode(),
        "config=dict(old,issued_at=stage['config']['issued_at'],expires_at=stage['config']['expires_at'],",
        "config=dict(old,ports=stage['config']['ports'],issued_at=stage['config']['issued_at'],expires_at=stage['config']['expires_at'],")
    route_source = replace_once(route_source,
        "stage=json.loads(secure_read(Path(plan['paths']['audit'])/'route-prepared.json'))\nrequire(stage==P['stage'],'PREPARED_RECEIPT_CHANGED')",
        "stage=P['stage']\nrequire(stage['operation']==plan['operation'] and stage['plan_sha256']==plan['_sha256'],'PREPARED_READBACK_SCOPE')")
    imports = {}
    route = accepted_route._isolated_module('_r1_scoped_native_route', frozen / 'fc_route_recovery.py',
                                            route_source.encode(), imports)
    route.__loaded_sha256__ = accepted_route.COMPONENT_HASHES['fc_route_recovery.py']
    for name in ('REMOTE_COMMON', 'PREPARE_ROUTE', 'VERIFY_RU', 'STATUS_REMOTE', 'APPLY_GRANTS'):
        setattr(route, name, rendered[name])
    route.SCHEMA = SCHEMA
    def load(location):
        core.require(Path(location).absolute() == directory, 'NATIVE_DIRECTORY_CHANGED')
        return load_bound_plan(directory, candidate, previous, sources)
    def fresh(value):
        current = load(directory)
        core.require(current == value and value['created_at'] <= time.time() < value['forward_expires_at'] - 300,
                     'NATIVE_PLAN_OR_WINDOW_CHANGED')
        for field in ('ssh_binding', 'pins_binding', 'public_identity_binding', 'owner_config_input'):
            expected = value['local'][field]
            core.require(route.local_binding(expected['path']) == expected, 'NATIVE_LOCAL_INPUT_CHANGED')
    route.load_plan = load
    route._fresh = fresh
    route.remote_json = prepare_readback_transport(route, receipt_resolver)
    imports['fc_route_recovery'] = route
    consumer = accepted_route._isolated_module('_r1_scoped_native_consumer', frozen / 'fc_consumer_recovery.py',
        frozen_source('fc_consumer_recovery.py'), imports)
    imports['fc_consumer_recovery'] = consumer
    renewal = accepted_route._isolated_module('_r1_scoped_native_renewal', frozen / 'fc_renewal_recovery.py',
        frozen_source('fc_renewal_recovery.py'), imports)
    bridge = types.SimpleNamespace(load_plan=load, get_route=lambda value: route,
        load_components=lambda location: (route, consumer, renewal, None), remote_json=route.remote_json,
        verify_route=route.verify_route)
    verifier_path = Path(tools).absolute() / 'fc_week_verify.py'
    verifier_source = core.read_bound(verifier_path,
        dict(core.binding(verifier_path), sha256=core.TOOL_HASHES['fc_week_verify.py']))
    verifier = accepted_route._isolated_module('_r1_scoped_native_verifier', verifier_path,
        verifier_source, {'fc_week_route': bridge})
    original_reference = verifier._reference
    verifier._reference = lambda value: material_reference(original_reference(value), renewal, profile)
    original_verify = verifier.strict_verify_current
    def strict_verify_current(value, bundle=None, route_module=None):
        current = value if type(value) is dict else bridge.load_plan(value)
        return preflight.observe_material(original_verify, value, route_module or bridge,
            Path(current['local']['root']) / 'evidence', bundle=bundle)
    verifier.strict_verify_current = strict_verify_current
    services_source = core.read_bound(Path(tools) / 'fc_week_services.py',
        dict(core.binding(Path(tools) / 'fc_week_services.py'), sha256=core.TOOL_HASHES['fc_week_services.py']))
    services = accepted_route._isolated_module('_r1_scoped_native_services', Path(tools) / 'fc_week_services.py',
                                               services_source, {})
    original_import = services.import_file
    def import_file(name, path, expected=None):
        if Path(path).absolute() == Path(tools).absolute() / 'fc_week_route.py':
            return bridge
        if Path(path).absolute() == verifier_path:
            core.require(expected is None or expected == core.TOOL_HASHES['fc_week_verify.py'],
                         'NATIVE_VERIFIER_EXPECTED_SOURCE')
            core.read_bound(verifier_path,
                dict(core.binding(verifier_path), sha256=core.TOOL_HASHES['fc_week_verify.py']))
            return verifier
        return original_import('_r1_scoped_' + name, path, expected)
    services.import_file = import_file
    def carriers(value):
        core.require(value == load(directory), 'NATIVE_CARRIERS_PLAN_CHANGED')
        manifest = copy.deepcopy(candidate.value['generation']['carriers'])
        manifest.update(schema='fc-consumer-recovery-v1', operation=value['operation'], plan_sha256=value['_sha256'],
                        issued_at=value['created_at'], expires_at=value['expires_at'],
                        mapping={parent: manifest['roots'][role] for role, parent in value['carriers']['roots'].items()},
                        week_helper_changes={})
        core.validate_carriers(manifest)
        return manifest
    services.build_carriers = carriers
    services.week_rebind_worker = lambda original: switch_worker(accepted_services, original)
    recovery = services.Recovery(directory, route_script=Path(tools) / 'fc_week_route.py')
    recovery.stage_source = replace_once(recovery.stage_source,
        "require(binding(P['plan']['carriers']['plan_binding']['path'])==P['plan']['carriers']['plan_binding'],'ACCEPTED_CARRIER_PLAN_CHANGED')",
        "require(binding(P['plan']['predecessor']['consumer_manifest_binding']['path'])==P['plan']['predecessor']['consumer_manifest_binding'],'ACCEPTED_CARRIER_PLAN_CHANGED')")
    recovery.stage_source = replace_once(recovery.stage_source,
        'pre=cr_snapshot();timers={unit:cr_state(unit) for unit in CR_TIMERS}\n', CONSUMER_STAGE_PRESTATE)
    recovery.provenance['stage_sha256'] = core.digest(recovery.stage_source.encode())
    recovery.finish_source = replace_once(recovery.finish_source,
        'cr_stamp(timers=restore,renewal_operation=',
        "cr_stamp(monotonic_ns=time.monotonic_ns(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),"
        'timers=restore,renewal_operation=')
    recovery.provenance['finish_sha256'] = core.digest(recovery.finish_source.encode())
    recovery.probe_source = native_probe(recovery.probe_source)
    recovery.provenance['probe_sha256'] = core.digest(recovery.probe_source.encode())
    if profile is not None:
        for field in ('remote', 'stage', 'qualify', 'finish', 'status', 'rebind_start'):
            name = field + '_source'
            setattr(recovery, name, disposable_layout(getattr(recovery, name), profile))
            if field + '_sha256' in recovery.provenance:
                recovery.provenance[field + '_sha256'] = core.digest(getattr(recovery, name).encode())
        recovery.rebind_worker_source = disposable_layout(recovery.rebind_worker_source, profile)
        services.NO_ISSUANCE_GUARD = disposable_layout(services.NO_ISSUANCE_GUARD, profile)
        services.NO_ISSUANCE_FINISH = disposable_layout(services.NO_ISSUANCE_FINISH, profile)
        recovery.provenance['no_issuance_guard_sha256'] = core.digest(services.NO_ISSUANCE_FINISH.encode())
    recovery.manifest_sha256 = core.digest(core.canonical(recovery.manifest))
    recovery._check_sources()
    core.require(set(recovery.manifest['files']) == set(candidate.value['generation']['carriers']['files']),
                 'NATIVE_CARRIER_FILE_SET')
    return dict(plan=plan, route=route, services=services, recovery=recovery, bridge=bridge, verifier=verifier,
                programs=rendered)


def collect_inputs(previous, candidate, tools, previous_root, evidence):
    from scripts import owner_week_generation
    old = previous.descriptor.value
    route, _, _ = owner_week_generation.predecessor_modules(old, tools, previous_root)
    plan = route.load_plan(previous_root)
    legacy_route, _, _ = core.legacy_components(tools)
    frozen, _, _, _ = legacy_route.load_components(plan['successor']['bundle'])
    source = frozen.READ_RU
    if old.get('initial_installation') is True:
        from scripts import owner_week_issuance_execution as execution
        core.require(previous.origin == 'DISPOSABLE_BASELINE', 'NATIVE_INITIAL_READONLY_SCOPE')
        source = execution.native_initial_readback_source(source, candidate.value['generation']['ports'])
    else:
        source = replace_once(source, "'carrier-plan.private.json'", "'consumers/manifest.json'")
        for node, before in (('nl1', '48212'), ('nl2', '48196')):
            core.require(before in source, 'READBACK_PORT_PREIMAGE')
            source = re.sub(r'\b' + before + r'\b', str(candidate.value['generation']['ports'][node]), source)
        source = replace_once(source,
            "print(json.dumps(dict(prestate=result,carriers=dict(plan_binding=binding(carrier_path),files=files,roots=P['carrier_roots']))))",
            PREDECESSOR_READBACK)
    source = disposable_layout(source, disposable_runtime_profile(previous))
    started = time.monotonic_ns()
    ru = route.remote_json(plan, 'RU', source, dict(old_audit=old['paths']['audit'],
        carrier_roots=old['carriers']['roots'], owner_config=old['owner'], runtime_sha256=old['runtime']['sha256'],
        socket_parent='/run/fc-mesh-owner-control-20261202', expected_operation=old['operation'],
        expected_plan_sha256=previous.plan_sha256), timeout=30, evidence_dir=evidence)
    result = {'RU': ru}
    for node in ('NL1', 'NL2'):
        result[node] = route.remote_json(plan, node, disposable_layout(frozen.READ_NL, disposable_runtime_profile(previous)),
            dict(operation=ru['prestate']['transaction']['operation_id'], specs=old['grant_specs'][node]),
            timeout=30, evidence_dir=evidence)
    core.require(time.monotonic_ns() - started < 120_000_000_000, 'NATIVE_INPUT_COLLECTION_EXPIRED')
    return result


def issue(previous, candidate, previous_plan, observations, directory, source_manifest):
    generation = candidate.value['generation']
    core.require(previous_plan['operation'] == previous.descriptor.value['operation'] and
                 core.digest(core.canonical(previous_plan)) == previous.plan_sha256, 'NATIVE_PREDECESSOR_PLAN')
    core.require(candidate.value['predecessor']['descriptor_sha256'] == previous.descriptor.sha256 and
                 generation['parent_operation'] == previous_plan['operation'], 'NATIVE_CANDIDATE_PARENT')
    core.require(re.fullmatch(r'recovery-\d{8}-\d{6}-[a-f0-9]{8}', generation['operation']) is not None,
                 'NATIVE_OPERATION_FORMAT')
    core.require(set(observations) == {'RU', 'NL1', 'NL2'}, 'NATIVE_READBACK_NODES')
    ru = observations['RU']
    core.require(ru['predecessor']['operation'] == previous_plan['operation'] and
                 ru['predecessor']['plan_sha256'] == previous.plan_sha256 and
                 ru['carriers']['files'] == previous.descriptor.value['carriers']['files'],
                 'NATIVE_PREDECESSOR_READBACK')
    core.require(ru['prestate']['transaction']['state'] == 'COMMITTED' and
                 ru['prestate']['transaction']['commit_decided'] is True, 'NATIVE_CURRENT_TRANSACTION')
    for unit, transition in candidate.value['consumer_transition']['units'].items():
        core.require(preflight.same_consumer_definition(ru['prestate']['units'][unit], transition['before']),
                     'NATIVE_CONSUMER_TEMPLATE_DRIFT')
    for node in ('NL1', 'NL2'):
        core.require(observations[node]['owner_absent'] is True and
                     set(observations[node]['authorized_keys']) ==
                     {entry['path'] for entry in generation['grant_specs'][node]}, 'NATIVE_GRANT_PRESTATE')
    directory = Path(directory).absolute()
    core.require(directory.parent.resolve() == directory.parent and not directory.exists(), 'NATIVE_FRESH_DIRECTORY')
    local = copy.deepcopy(previous_plan['local'])
    local.update(root=str(directory), owner_config_input=dict(path=str(Path(previous_plan['local']['root']) /
        'owner-package/owner.json'), **core.binding(Path(previous_plan['local']['root']) / 'owner-package/owner.json')))
    predecessor = copy.deepcopy(ru['predecessor'])
    predecessor['forward_expires_at'] = previous.descriptor.value['forward_expires_at']
    result = dict(schema=SCHEMA, operation=generation['operation'], renewal_operation='owner-mesh-' + generation['operation'],
        created_at=generation['created_at'], expires_at=generation['expires_at'], forward_expires_at=generation['forward_expires_at'],
        paths=generation['paths'], local=local, runtime=generation['runtime'], carriers=previous.descriptor.value['carriers'],
        grant_specs=generation['grant_specs'], predecessor=predecessor,
        prestate=dict(RU=ru['prestate'], NL1=observations['NL1'], NL2=observations['NL2']),
        successor=copy.deepcopy(previous_plan['successor']), source_sha256=previous_plan['source_sha256'],
        r1=dict(candidate_sha256=candidate.sha256, predecessor_sha256=previous.descriptor.sha256,
                ports=generation['ports'], sources=source_manifest),
        execution_admission='NOT_GRANTED_BY_ISSUING_PLAN')
    profile = disposable_runtime_profile(previous)
    core.require(profile == previous_plan.get('disposable_runtime'), 'NATIVE_RUNTIME_PARENT_PROFILE_CHANGED')
    if profile is not None:
        result['disposable_runtime'] = profile
    return result


def stage_commands(plan, tools, programs_by_name):
    root = plan['local']['root']
    source = dict(target='RU', interpreter=plan['runtime']['interpreter'], native_plan_sha256=contract.sha(plan),
                  route=plan['r1']['sources'], operation=plan['operation'])
    result = {stage: [] for stage in adapter.STAGES}
    for node in ('NL1', 'NL2'):
        result['PREPARE_NEW_GENERATION'].append(dict(source, target=node,
            primitive='fc_route_recovery.APPLY_GRANTS', program_sha256=core.digest(programs_by_name['APPLY_GRANTS'].encode()),
            allowed_paths=[plan['paths']['grants_audit'], *plan['prestate'][node]['authorized_keys']],
            independent_readback='VERIFY_GRANTS', intent='grants-' + node))
    result['STAGE_NEW_ROUTE'] = [dict(source, primitive='fc_route_recovery.PREPARE_ROUTE',
        program_sha256=core.digest(programs_by_name['PREPARE_ROUTE'].encode()),
        allowed_paths=[plan['paths']['audit'], plan['paths']['guard_package'], *plan['paths']['sockets'].values()],
        independent_readback='VERIFY_RU', intent='prepare'),
        dict(source, target='OWNER+RU', primitive='fc_route_recovery.start_owner',
             argv=['systemd-run', '--user', '--unit=' + plan['paths']['owner_unit']],
             exact_argv_requires='RECEIPTED_OWNER_PACKAGE_BINDINGS', intent='forward')]
    for stage, phase in (('STAGE_CONSUMERS', 'stage'), ('QUALIFY_CONSUMERS', 'qualify'),
                         ('SWITCH_CONSUMERS', 'rebind'), ('VERIFY_BINDINGS', 'status'),
                         ('RESTORE_OWN_TIMERS', 'finish-current')):
        result[stage] = [dict(source, primitive='fc_week_services.Recovery.' + phase.replace('-', '_'),
            argv=['/usr/bin/python3', '-E', '-s', '-B', str(Path(tools) / 'fc_week_services.py'),
                  '--plan', root, phase], execution='REQUIRES_SEALED_NATIVE_PLAN_ADAPTER')]
    return result
