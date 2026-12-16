"""Read-only live inventory. Deliberately separate from the offline CLI."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import time

from scripts import owner_week_successor as core


MAX_AGE = 120
SCHEMA = 'fc-owner-week-live-inventory-v1'
_LIVE_COLLECTION_TOKEN = object()


@dataclass(frozen=True, init=False)
class LiveInventory:
    _raw: bytes
    _source_sha256: str
    _started_monotonic_ns: int

    def __init__(self, value, source_sha256, started_monotonic_ns, token):
        core.require(token is _LIVE_COLLECTION_TOKEN, 'DIRECT_LIVE_COLLECTION_REQUIRED')
        object.__setattr__(self, '_raw', core.canonical(value))
        object.__setattr__(self, '_source_sha256', source_sha256)
        object.__setattr__(self, '_started_monotonic_ns', started_monotonic_ns)

    @property
    def value(self):
        return json.loads(self._raw)

    def verify(self, document, source):
        core.require(core.canonical(document) == self._raw and source == self._source_sha256 and
                     core.digest(Path(__file__).read_bytes()) == source, 'LIVE_COLLECTOR_SOURCE_OR_DATA_CHANGED')

    def switch_admission(self, candidate, previous, native_plan):
        value = self.value
        self.verify(value, self._source_sha256)
        if 'local_clock' in value:
            core.require(value['local_clock'] == dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                started_monotonic_ns=self._started_monotonic_ns), 'LIVE_SWITCH_COLLECTOR_BOOT_CHANGED')
        core.require(0 <= time.monotonic_ns() - self._started_monotonic_ns < MAX_AGE * 1_000_000_000,
                     'LIVE_SWITCH_COLLECTION_EXPIRED')
        core.require(value['candidate_sha256'] == core.digest(core.canonical(candidate.value['generation'])) and
                     value['predecessor_sha256'] == previous.descriptor.sha256 and
                     native_plan['r1']['candidate_sha256'] == candidate.sha256, 'LIVE_SWITCH_COLLECTION_SCOPE')
        clock = value['RU_window']
        core.require(0 < clock['window_ns'] <= MAX_AGE * 1_000_000_000 and clock['boot_id'], 'LIVE_RU_CLOCK')
        return dict(operation=native_plan['operation'], plan_sha256=native_plan['_sha256'],
            boot_id=clock['boot_id'], collected_monotonic_ns=clock['monotonic_ns'],
            expires_monotonic_ns=clock['monotonic_ns'] + clock['window_ns'],
            inventory_sha256=core.digest(self._raw), collector_source_sha256=self._source_sha256)


def collect_authenticated(previous, generation, tools, root, login_source, evidence):
    from scripts import owner_week_production_contract
    owner_week_production_contract.verify_sources()
    source = core.digest(Path(__file__).read_bytes())
    started = time.monotonic_ns()
    result = collect(previous, generation, tools, root, login_source, evidence, _started_monotonic_ns=started)
    result['local_clock'] = dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                                started_monotonic_ns=started)
    core.require(core.digest(Path(__file__).read_bytes()) == source, 'LIVE_COLLECTOR_CHANGED')
    return LiveInventory(result, source, started, _LIVE_COLLECTION_TOKEN)


def observe_boundary(previous, generation, tools, root, login_source, evidence, *, verify_parent=True):
    from scripts import owner_week_generation
    route, _, _ = owner_week_generation.predecessor_modules(previous, tools, root)
    plan = route.load_plan(root)
    readonly = EvidenceRoute(route, evidence)
    actual_route = route.get_route(plan)
    started = int(time.time())
    core.require(type(verify_parent) is bool, 'BOUNDARY_PARENT_MODE')
    owner = owner_observation(previous, plan, login_source) if verify_parent else None
    resources = {name: sorted(values) for name, values in core.resources(generation).items()}
    units = ['family-connect-' + name + suffix for name in ('credential-renewal', 'restricted-directory-sync')
             for suffix in ('.timer', '.service')]
    units += ['family-connect-server-load.service', 'family-connect-friends-http-candidate.service']
    units += list(previous['paths']['proxy_units'].values())
    result = dict(read_only=True, started_at=started, parent_live_checked=verify_parent)
    def observe_host(node):
        parent = None
        if verify_parent:
            parent = (readonly.remote_json(plan, node, actual_route.VERIFY_RU, dict(plan=plan), timeout=30)
                      if node == 'RU' else observe_parent_grant(previous, route, readonly, plan, node))
        arguments = dict(resources=resources, files=[], units=[])
        if verify_parent:
            arguments.update(dict(files=list(previous['carriers']['files']), units=units)
                if node == 'RU' else parent_grant_inventory(previous, root, node))
        return parent, readonly.remote_json(plan, node, REMOTE_INVENTORY, arguments, timeout=30)
    with ThreadPoolExecutor(max_workers=3) as readers:
        observations = dict(zip(('RU', 'NL1', 'NL2'), readers.map(observe_host, ('RU', 'NL1', 'NL2'))))
    if verify_parent:
        result.update(owner=owner, route=observations['RU'][0],
                      grants={node: observations[node][0] for node in ('NL1', 'NL2')})
    result['RU'] = observations['RU'][1]
    for path, entry in (previous['carriers']['files'].items() if verify_parent else []):
        core.require(all(result['RU']['files'][path][key] == entry[key] for key in ('sha256', 'uid', 'gid', 'mode')),
                     'BOUNDARY_PREDECESSOR_FILE_CHANGED')
    result['NL_inventory'] = {node: observations[node][1] for node in ('NL1', 'NL2')}
    if verify_parent:
        core.require(owner_observation(previous, plan, login_source) == owner, 'BOUNDARY_PREDECESSOR_OWNER_CHANGED')
    result['finished_at'] = int(time.time())
    core.require(0 <= result['finished_at'] - started < MAX_AGE, 'BOUNDARY_READBACK_TOO_SLOW')
    return result


def executable_binding(value):
    core.require(type(value) is str, 'SYSTEMD_EXEC_FORMAT')
    if not value.startswith('{ '):
        core.require(bool(value) and '\n' not in value and '{' not in value and '}' not in value,
                     'SYSTEMD_EXEC_FORMAT')
        return value
    match = re.fullmatch(r'\{ (path=[^;{}\n]+ ; argv\[\]=[^{}\n]+? ; ignore_errors=(?:yes|no))'
                         r' ; start_time=\[[^\]\n]*\] ; stop_time=\[[^\]\n]*\]'
                         r' ; pid=\d+ ; code=[^;{}\n]+ ; status=[^;{}\n]+ \}', value)
    core.require(match is not None, 'SYSTEMD_EXEC_FORMAT')
    return match.group(1)


def same_consumer_definition(actual, expected):
    return executable_binding(actual['ExecStart']) == executable_binding(expected['ExecStart']) and all(
        actual.get(field) == expected.get(field) for field in ('EnvironmentFiles', 'BindPaths', 'BindReadOnlyPaths'))
FIELDS = 'Id,LoadState,ActiveState,SubState,MainPID,InvocationID,ExecStart,FragmentPath,UnitFileState'
REMOTE_INVENTORY = r'''
occupied={category:[] for category in P['resources']}
for path in P['resources']['sockets']+P['resources']['directories']:
 if os.path.lexists(path):
  occupied['sockets' if path in P['resources']['sockets'] else 'directories'].append(path)
for name in P['resources']['units']:
 state=unit_state(name,['LoadState'])
 if state.get('LoadState')!='not-found':occupied['units'].append(name)
for table in ('tcp','tcp6'):
 for line in Path('/proc/net/'+table).read_text().splitlines()[1:]:
  fields=line.split();port=int(fields[1].split(':')[1],16)
  if port in P['resources']['ports']:occupied['ports'].append(port)
files={path:binding(path) for path in P['files']}
if P.get('grants_receipt'):
 record=json.loads(secure_read(P['grants_receipt']))
 require(hashlib.sha256(canonical(record)).hexdigest()==P['grants_sha256'],'ACCEPTED_GRANTS_CHANGED')
units={name:unit_state(name,['Id','LoadState','ActiveState','SubState','MainPID','InvocationID',
 'BindPaths','BindReadOnlyPaths','EnvironmentFiles','ExecStart','NextElapseUSecRealtime',
 'NextElapseUSecMonotonic','LastTriggerUSec'])
 for name in P['units']}
live_consumers={}
for name,role in P.get('consumer_roles',{}).items():
 state=units[name]
 require(state['ActiveState']=='active' and int(state['MainPID'])>0,'CONSUMER_NOT_ACTIVE')
 process=Path('/proc')/state['MainPID']/'root'
 wrapper=process/'usr/bin/ssh'
 require(binding(wrapper)['sha256']==P['wrapper_hashes'][role],'LIVE_WRAPPER_CHANGED')
 for node,path in P['old_sockets'].items():
  actual=(process/'run/fc-mesh-owner-control-20261202'/(node+'.sock')).stat()
  expected=Path(path).stat()
  require((actual.st_dev,actual.st_ino,actual.st_uid,actual.st_gid)==
          (expected.st_dev,expected.st_ino,expected.st_uid,expected.st_gid),'LIVE_SOCKET_CHANGED')
 require(unit_state(name,['MainPID','InvocationID'])=={key:state[key] for key in ('MainPID','InvocationID')},
         'CONSUMER_PROCESS_CHANGED')
 live_consumers[name]=dict(pid=state['MainPID'],invocation=state['InvocationID'],wrapper_sha256=binding(wrapper)['sha256'])
print(json.dumps(dict(observed_at=int(time.time()),occupied=occupied,files=files,units=units,
 live_consumers=live_consumers)))
'''


def unit_state(name):
    result = subprocess.run(['/usr/bin/systemctl', '--user', 'show', name, '--no-pager', '-p', FIELDS],
                            capture_output=True, timeout=15, check=True)
    return dict(line.split('=', 1) for line in result.stdout.decode().splitlines() if '=' in line)


def owner_observation(previous, plan, login_source):
    raw = core.read_bound(login_source, core.binding(login_source))
    core.require(core.digest(raw) == core.LOGIN_SOURCE_SHA256, 'LOGIN_SOURCE_HASH')
    specification = importlib.util.spec_from_file_location('_accepted_owner_login', login_source)
    module = importlib.util.module_from_spec(specification)
    exec(compile(raw, str(login_source), 'exec'), module.__dict__)
    for name in ('ssh', 'key', 'pins'):
        core.read_bound(previous['owner'][name]['path'], previous['owner'][name])
    if previous.get('acceptance_scope') in ('FINITE_EMERGENCY_CHANNEL', 'DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION'):
        launcher = dict(acceptance='NOT_CLAIMED_BY_FINITE_PREDECESSOR', installed=False)
    elif previous.get('acceptance_scope') == 'NATIVE_ACCEPTED_GENERATION':
        from scripts import owner_week_production_backend as backend
        reference = previous['native_acceptance']
        parent = backend.StageExecutor.from_native_context(reference['ledger_root'], reference['operation'])
        observed = parent.native.read_login_observation()
        stage = 'PREPARE_LOGIN_LAUNCHER'
        state = parent.store.inspect_operation(reference['operation'])
        intent = state['intents'][backend.adapter.STAGES.index(stage)]
        command = parent.native.commands(parent.candidate)[stage][0]
        parent.native.command_acceptance(intent).login(command, observed)
        launcher = observed['status']
    else:
        launcher = module.verify_installed()
    owner = unit_state(previous['paths']['owner_unit'])
    core.require(owner['ActiveState'] == 'active' and int(owner['MainPID']) > 0 and
                 bool(owner['InvocationID']), 'OWNER_NOT_ACTIVE')
    owner_path = Path(plan['local']['root']) / 'owner-package/owner.json'
    config_hash = core.digest(owner_path.read_bytes())
    core.require(config_hash in owner['ExecStart'], 'OWNER_RUNTIME_BINDING')
    process = Path('/proc') / owner['MainPID']
    command = (process / 'cmdline').read_bytes().decode().split('\0')
    core.require(str(owner_path) in command and config_hash in command, 'OWNER_PROCESS_BINDING')
    runtime = Path(plan['local']['root']) / 'owner-package/continuity_transport.py'
    core.require(str(runtime) in command and core.digest(runtime.read_bytes()) == previous['runtime']['sha256'],
                 'OWNER_RUNTIME_HASH')
    agent_module = dict(__name__='_accepted_agent_check')
    exec(compile(base64.b64decode(previous['agent_module_b64']), '<accepted-agent>', 'exec'), agent_module)
    for candidate in module.agent_candidates(plan, {'agent_hint': plan['local']['agent_socket']}):
        if agent_module['usable_agent'](candidate, previous['owner']):
            metadata = Path(candidate).stat()
            agent = dict(path=candidate, uid=metadata.st_uid, gid=metadata.st_gid,
                         mode=stat.S_IMODE(metadata.st_mode), inode=metadata.st_ino, device=metadata.st_dev,
                         public_key_sha256=previous['owner']['key']['sha256'])
            break
    else:
        raise core.Rejected('ACCEPTED_AGENT_UNAVAILABLE')
    core.require(unit_state(previous['paths']['owner_unit']) == owner, 'OWNER_CHANGED')
    for name in ('ssh', 'key', 'pins'):
        core.read_bound(previous['owner'][name]['path'], previous['owner'][name])
    return dict(owner=owner, agent=agent, launcher=launcher, runtime_sha256=previous['runtime']['sha256'],
                config_sha256=config_hash)


class EvidenceRoute:
    def __init__(self, route, evidence, *, started_monotonic_ns=None):
        self.route, self.evidence = route, evidence
        self.started_monotonic_ns = started_monotonic_ns
        self.authenticated_reads = []

    def __getattr__(self, name):
        return getattr(self.route, name)

    def remote_json(self, plan, node, program, payload, **keywords):
        keywords['evidence_dir'] = self.evidence
        started = time.monotonic_ns()
        started_at = int(time.time())
        result = self.route.remote_json(plan, node, program, payload, **keywords)
        finished = time.monotonic_ns()
        finished_at = int(time.time())
        if self.started_monotonic_ns is not None:
            self.authenticated_reads.append(dict(node=node, response_sha256=core.digest(core.canonical(result)),
                started_at=started_at, finished_at=finished_at,
                started_elapsed_ns=started - self.started_monotonic_ns,
                finished_elapsed_ns=finished - self.started_monotonic_ns))
        return result


def observe_material(verify, plan, route, evidence, *, bundle=None):
    started = time.monotonic_ns()
    reader = EvidenceRoute(route, evidence, started_monotonic_ns=started)
    health = dict(verify(plan, bundle=bundle, route_module=reader))
    readings = {}
    for node, observation in health['nodes'].items():
        digest = core.digest(core.canonical(observation))
        matches = [reading for reading in reader.authenticated_reads
                   if reading['node'] == node and reading['response_sha256'] == digest]
        core.require(bool(matches), 'MATERIAL_AUTHENTICATED_READ_MISSING')
        readings[node] = max(matches, key=lambda reading: reading['finished_elapsed_ns'])
    health['reader_clock'] = dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        started_monotonic_ns=started, finished_elapsed_ns=time.monotonic_ns() - started)
    health['authenticated_reads'] = readings
    return health


def observe_parent_grant(previous, route, readonly, plan, node):
    if previous.get('acceptance_scope') == 'NATIVE_ACCEPTED_GENERATION':
        parent = route.native_predecessor_executor
        receipt = parent.native.resolved_native_receipt(plan, 'grants-' + node, fresh=True)
        return dict(operation=receipt['operation'], expires_at=plan['expires_at'], verified=True,
            native_receipt_sha256=core.digest(core.canonical(receipt)), source='INDEPENDENT_NATIVE_GRANT_VALIDATOR',
            observed_at=int(time.time()))
    return readonly.remote_json(plan, node, route.get_route(plan).VERIFY_GRANTS, dict(plan=plan), timeout=30)


def parent_grant_inventory(previous, root, node):
    result = dict(units=[previous['paths']['grant_expiry_base'] + '.timer'])
    if previous.get('initial_installation') is True:
        core.require(previous.get('acceptance_scope') == 'DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION',
                     'INITIAL_GRANT_INVENTORY_SCOPE')
        receipt = json.loads((Path(root) / ('initial-expiry-' + node + '.json')).read_bytes())['record']
        result.update(grants_receipt=previous['paths']['grants_audit'] + '/initial-grants.json',
                      grants_sha256=core.digest(core.canonical(receipt)))
    elif previous.get('acceptance_scope') != 'NATIVE_ACCEPTED_GENERATION':
        receipt = json.loads((Path(root) / 'receipts' / ('grants-' + node + '.json')).read_bytes())['result']
        result.update(grants_receipt=previous['paths']['grants_audit'] + '/grants-installed.json',
                      grants_sha256=core.digest(core.canonical(receipt)))
    return result


def validate_inventory_identity(inventory, previous, generation, now):
    core.require(inventory['schema'] == SCHEMA and inventory['read_only'] is True, 'INVENTORY_SCHEMA')
    core.require(inventory['predecessor_sha256'] == core.digest(core.canonical(previous)) and
                 inventory['candidate_sha256'] == core.digest(core.canonical(generation)), 'INVENTORY_SCOPE')
    core.require(inventory['started_at'] <= now < inventory['expires_at'] and
                 inventory['expires_at'] <= inventory['started_at'] + MAX_AGE, 'STALE_INVENTORY')
    core.validate_parent_window(previous, now)
    core.require(inventory['health']['result'] == 'COMMITTED_CLEANED_CURRENT', 'CURRENT_MATERIAL_UNVERIFIED')
    owner = inventory['owner']
    core.require(owner['owner']['ActiveState'] == 'active' and int(owner['owner']['MainPID']) > 0 and
                 owner['owner']['InvocationID'] and owner['runtime_sha256'] == previous['runtime']['sha256'] and
                 owner['agent']['public_key_sha256'] == previous['owner']['key']['sha256'] and
                 owner['agent']['uid'] == os.geteuid(), 'OWNER_OR_AGENT_MISMATCH')
    core.require(set(inventory['grants']) == {'NL1', 'NL2'} and all(
        value['verified'] and value['operation'] == previous['operation'] and
        value['expires_at'] == previous['expires_at'] for value in inventory['grants'].values()), 'GRANT_MISSING')
    core.require(set(inventory['health']['nodes']) == {'RU', 'NL1', 'NL2'} and
                 all(value['owner'] is None and value['terminal']['verified'] and
                     value['terminal']['result'] == 'CLEANED' and
                     value['operation_id'] == inventory['health']['operation_id']
                     for value in inventory['health']['nodes'].values()), 'CONCURRENT_CREDENTIAL_OPERATION')
    return inventory


def validate_inventory(inventory, previous, generation, now):
    validate_inventory_identity(inventory, previous, generation, now)
    core.require(not any(inventory['occupied'].values()), 'RESOURCE_CONFLICT')
    return inventory


def validate_bindings(previous, units):
    roles = {'family-connect-credential-renewal.service': 'root',
             'family-connect-restricted-directory-sync.service': 'root',
             'family-connect-server-load.service': 'load',
             'family-connect-friends-http-candidate.service': 'http'}
    for name, role in roles.items():
        actual = [token.split(':')[:2] for token in shlex.split(units[name]['BindReadOnlyPaths'])]
        writable = [token.split(':')[:2] for token in shlex.split(units[name].get('BindPaths', ''))]
        expected = [(previous['carriers']['roots'][role] + '/ssh', '/usr/bin/ssh')]
        expected += [(previous['paths']['sockets'][node], '/run/fc-mesh-owner-control-20261202/' + node + '.sock')
                     for node in core.NODES]
        for source, target in expected:
            core.require([entry for entry in actual if entry[-1] == target] == [[source, target]] and
                         not any(entry[-1] == target for entry in writable), 'CONSUMER_BINDING_CHANGED')
    for name, state in units.items():
        if name.endswith('.timer') or name in previous['paths']['proxy_units'].values():
            core.require(state['ActiveState'] == 'active', 'MAINTENANCE_OR_PROXY_NOT_ACTIVE')


def collect(previous, generation, tools, root, login_source, evidence, *, _started_monotonic_ns=None):
    result = collect_observation(previous, generation, tools, root, login_source, evidence,
        _started_monotonic_ns=_started_monotonic_ns)
    validate_inventory(result, previous, generation, result['finished_at'])
    result['result'] = 'READ_ONLY_PREFLIGHT_PASS'
    return result


def collect_observation(previous, generation, tools, root, login_source, evidence, *, _started_monotonic_ns=None):
    elapsed_start = time.monotonic_ns() if _started_monotonic_ns is None else _started_monotonic_ns
    started = int(time.time())
    from scripts.owner_week_generation import predecessor_modules
    route, services, verifier = predecessor_modules(previous, tools, root)
    plan = route.load_plan(root)
    readonly = EvidenceRoute(route, evidence, started_monotonic_ns=elapsed_start)
    result = dict(schema=SCHEMA, read_only=True, reservation=False, started_at=started,
                  expires_at=started + MAX_AGE, predecessor_sha256=core.digest(core.canonical(previous)),
                  candidate_sha256=core.digest(core.canonical(generation)))
    clock = readonly.remote_json(plan, 'RU', "print(json.dumps(dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),monotonic_ns=time.monotonic_ns())))", {}, timeout=15)
    clock['window_ns'] = MAX_AGE * 1_000_000_000 - (time.monotonic_ns() - elapsed_start)
    core.require(type(clock['monotonic_ns']) is int and clock['monotonic_ns'] > 0 and
                 0 < clock['window_ns'] <= MAX_AGE * 1_000_000_000 and
                 re.fullmatch('[a-f0-9-]{36}', clock['boot_id']), 'RU_WINDOW_CLOCK')
    result['RU_window'] = clock
    result['owner'] = owner_observation(previous, plan, login_source)
    result['health'] = observe_material(verifier.strict_verify_current, plan, readonly, evidence)
    result['observation'] = verifier.observe(plan, route_module=readonly)
    (Path(evidence) / 'health.private.json').write_bytes(core.canonical(result))
    actual_route = route.get_route(plan)
    result['route'] = readonly.remote_json(plan, 'RU', actual_route.VERIFY_RU, dict(plan=plan), timeout=30)
    result['grants'] = {node: observe_parent_grant(previous, route, readonly, plan, node) for node in ('NL1', 'NL2')}
    result['scheduled'] = verifier.scheduled_status(plan, route_module=readonly)
    resources = {name: sorted(values) for name, values in core.resources(generation).items()}
    units = ['family-connect-' + name + suffix for name in ('credential-renewal', 'restricted-directory-sync')
             for suffix in ('.timer', '.service')]
    units += ['family-connect-server-load.service', 'family-connect-friends-http-candidate.service']
    units += list(previous['paths']['proxy_units'].values())
    result['RU'] = readonly.remote_json(plan, 'RU', REMOTE_INVENTORY,
        dict(resources=resources, files=list(previous['carriers']['files']), units=units,
             consumer_roles={'family-connect-server-load.service': 'load',
                             'family-connect-friends-http-candidate.service': 'http'},
             wrapper_hashes={role: previous['carriers']['files'][parent + '/ssh']['sha256']
                            for role, parent in previous['carriers']['roots'].items()},
             old_sockets=previous['paths']['sockets']), timeout=35)
    for path, entry in previous['carriers']['files'].items():
        actual = result['RU']['files'][path]
        core.require(all(actual[key] == entry[key] for key in ('sha256', 'uid', 'gid', 'mode')), 'LIVE_CARRIER_CHANGED')
    result['occupied'] = result['RU']['occupied']
    validate_bindings(previous, result['RU']['units'])
    result['NL_inventory'] = {}
    for node in ('NL1', 'NL2'):
        observed = readonly.remote_json(plan, node, REMOTE_INVENTORY,
            dict(resources=resources, files=[], **parent_grant_inventory(previous, root, node)), timeout=30)
        result['NL_inventory'][node] = observed
        for category, occupied in observed['occupied'].items():
            if category != 'ports':
                result['occupied'][category].extend(occupied)
    for name in resources['units']:
        if unit_state(name).get('LoadState') != 'not-found':
            result['occupied']['units'].append(name)
    core.require(owner_observation(previous, plan, login_source) == result['owner'], 'OWNER_CHANGED')
    result['finished_at'] = int(time.time())
    result['collection_elapsed_ns'] = time.monotonic_ns() - elapsed_start
    result['authenticated_reads'] = readonly.authenticated_reads
    (Path(evidence) / 'readback.private.json').write_bytes(core.canonical(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('trust', 'trust-sha256', 'legacy-tools', 'login-source', 'output'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--nl1-port', type=int, required=True)
    parser.add_argument('--nl2-port', type=int, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    output = Path(args.output).absolute()
    core.require(not output.exists(), 'OUTPUT_EXISTS')
    output.mkdir(mode=0o700)
    raw = core.read_bound(args.trust, core.binding(args.trust))
    core.require(core.digest(raw) == args.trust_sha256, 'TRUST_HASH')
    trust = json.loads(raw)
    previous = core.load_predecessor(trust['root'], args.legacy_tools, trust, int(time.time()))
    generation = core.prepare_generation(previous, int(time.time()), 'preview-owner-week-integration-' + os.urandom(8).hex(),
                                         dict(nl1=args.nl1_port, nl2=args.nl2_port))
    (output / 'candidate.private.json').write_bytes(core.canonical(generation))
    try:
        result = collect(previous, generation, args.legacy_tools, trust['root'], args.login_source, output)
    except Exception as error:
        (output / 'failure.private.json').write_bytes(core.canonical(dict(error_type=type(error).__name__,
            reason=str(error) if isinstance(error, core.Rejected) else 'READ_ONLY_CHECK_REFUSED')))
        raise
    (output / 'inventory.private.json').write_bytes(core.canonical(result))
    print(json.dumps(dict(result=result['result'], remote_mutations=False, reservation=False,
                          expires_at=result['expires_at'], production_readiness=False)))


if __name__ == '__main__':
    main()
