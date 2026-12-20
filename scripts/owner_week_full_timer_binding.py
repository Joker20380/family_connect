"""Ordered timers for the full disposable executor; no production rebinding."""

from dataclasses import replace
from pathlib import Path
import types

from scripts import owner_week_adapter as adapter
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_native_plan as native_plan
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_timer_coordination as timers


SCHEMA = 'fc-full-disposable-ordered-timers-v1'
PRESTATE = r'''
tc_original()
tc_pre_stage=cr_json(cr_audit()/'staged.json')
tc_pre_states={unit:tc_state(unit) for unit in [*CR_TIMERS,*TC_WRITERS]}
require(all(tc_pre_stage['timers'][unit]['ActiveState']=='active' for unit in CR_TIMERS),'TC_ORIGINAL_NOT_ACTIVE')
require(tc_pre_states[CR_TIMERS[0]]['ActiveState']=='active','TC_RENEWAL_TIMER_NOT_ACTIVE')
if tc_pre_states[CR_TIMERS[1]]['ActiveState']!='active':
 require(tc_pre_states[CR_TIMERS[1]]['ActiveState']=='inactive' and
  tc_pre_states[TC_WRITERS[0]]['ActiveState'] in ('active','activating') and
  int(tc_pre_states[TC_WRITERS[0]]['MainPID'])>0 and tc_pre_states[TC_WRITERS[0]]['InvocationID'],
  'TC_UNCONFIRMED_DIRECTORY_HOLD')
tc_prestate=dict(schema='fc-full-disposable-ordered-timers-v1',operation=P['plan']['operation'],
 plan_sha256=P['plan']['_sha256'],originals=tc_pre_stage['timers'],current=tc_pre_states,
 stage_binding=binding(cr_audit()/'staged.json'),own_hold=False,read_only=True)
'''


def prestate_reader():
    source = primitives.TIMER_READBACK
    before = 'print(json.dumps(cr_stamp(records=records,'
    return native_plan.replace_once(source, before,
        PRESTATE + '\nprint(json.dumps(cr_stamp(ordered_prestate=tc_prestate,records=records,')


def reader_source():
    before = "if os.path.lexists(cr_audit()/'timers-restored.json'):\n"
    restored = timers.restored_readback_source()
    held = "tc_readback()\n" + primitives.TIMER_READBACK
    return before + '\n'.join(' ' + line for line in restored.splitlines()) + (
        "\nelif os.path.lexists(cr_audit()/'timers-held.json'):\n" +
        '\n'.join(' ' + line for line in held.splitlines()) + '\nelse:\n' +
        '\n'.join(' ' + line for line in prestate_reader().splitlines()) + '\n')


def original_admission(native, plan):
    live = native.live_inventory
    core.require(type(live) is primitives.preflight.LiveInventory, 'FULL_TIMER_ORIGINAL_COLLECTION_REQUIRED')
    document = live.value
    live.verify(document, contract.SOURCE_HASHES['owner_week_preflight.py'])
    candidate, previous = native.scoped['candidate'], native.scoped['previous']
    core.require(document['candidate_sha256'] == contract.sha(candidate.value['generation']) and
        document['predecessor_sha256'] == previous.descriptor.sha256 and
        document['local_clock'] == dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            started_monotonic_ns=live._started_monotonic_ns) and
        plan['r1']['candidate_sha256'] == candidate.sha256, 'FULL_TIMER_ORIGINAL_COLLECTION_SCOPE')
    clock = document['RU_window']
    core.require(type(clock['monotonic_ns']) is int and clock['monotonic_ns'] > 0 and
        type(clock['window_ns']) is int and 0 < clock['window_ns'] <= 120_000_000_000 and
        clock['boot_id'] == document['local_clock']['boot_id'], 'FULL_TIMER_ORIGINAL_CLOCK')
    return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], boot_id=clock['boot_id'],
        collected_monotonic_ns=clock['monotonic_ns'], expires_monotonic_ns=clock['monotonic_ns']+clock['window_ns'],
        inventory_sha256=contract.sha(document), collector_source_sha256=contract.SOURCE_HASHES['owner_week_preflight.py'])


def intent_originals(observation, operation, plan_sha256):
    proof = observation['ordered_prestate']
    core.require(proof['schema'] == SCHEMA and proof['operation'] == operation and
        proof['plan_sha256'] == plan_sha256 and proof['own_hold'] is False and proof['read_only'] is True and
        observation['operation'] == operation and observation['plan_sha256'] == plan_sha256 and
        observation['remote_mutations'] is False and not observation['records'], 'FULL_TIMER_PRESTATE_SCOPE')
    expected = {adapter.UNITS[role].replace('.service', '.timer') for role in ('renewal', 'directory')}
    core.require(set(proof['originals']) == set(observation['timers']) == expected and
        all(value['ActiveState'] == 'active' and value['UnitFileState'] == observation['timers'][unit]['UnitFileState']
            for unit, value in proof['originals'].items()), 'FULL_TIMER_ORIGINALS_CHANGED')
    renewal, directory = (adapter.UNITS[role].replace('.service', '.timer') for role in ('renewal', 'directory'))
    current = proof['current']
    core.require(current[renewal]['ActiveState'] == 'active' and (
        current[directory]['ActiveState'] == 'active' or
        current[directory]['ActiveState'] == 'inactive' and
        current[adapter.UNITS['renewal']]['ActiveState'] in ('active', 'activating') and
        int(current[adapter.UNITS['renewal']]['MainPID']) > 0 and
        bool(current[adapter.UNITS['renewal']]['InvocationID'])), 'TC_UNCONFIRMED_DIRECTORY_HOLD')
    return {unit: dict(active_state=value['ActiveState'], unit_file_state=value['UnitFileState'])
        for unit, value in proof['originals'].items()}


def build_composition(self):
    composition = primitives.PinnedPrimitives._build_scoped_composition(self)
    timers.bind_ordered(composition, self.scoped['previous'])
    recovery = composition['recovery']
    recovery.provenance['full_executor_timers'] = dict(schema=SCHEMA,
        source_sha256=core.digest(Path(__file__).read_bytes()), reader_sha256=core.digest(reader_source().encode()))
    recovery.manifest_sha256 = contract.sha(recovery.manifest)
    payload = recovery.payload
    def scoped_payload(**fields):
        admission = original_admission(self, composition['plan'])
        supplied = fields.pop('switch_admission', admission)
        core.require(supplied == admission, 'FULL_TIMER_ADMISSION_CHANGED')
        return payload(switch_admission=admission, **fields)
    recovery.payload = scoped_payload
    return composition


def commands(self, candidate, composition):
    result = primitives.PinnedPrimitives._commands(self, candidate, composition)
    recovery = composition['recovery']
    command = result['SWITCH_CONSUMERS'][0]
    chain = dict(schema=SCHEMA, command=command.source_sha256,
        common=composition['route'].REMOTE_COMMON, remote=recovery.remote_source,
        hold=composition['services'].HOLD_TIMERS, start=recovery.rebind_start_source,
        worker=recovery.rebind_worker_source, reader=timers.READBACK,
        provenance=recovery.provenance['ordered_timers'])
    result['SWITCH_CONSUMERS'] = [replace(command, primitive='FULL_DISPOSABLE_ORDERED_SWITCH',
        source_sha256=contract.sha(chain))]
    if getattr(self, '_full_login_binding', None) is not None:
        from scripts import owner_week_full_login
        result = owner_week_full_login.catalog(self, result, composition)
    return result


def read_holds(self):
    recovery = self.read_only_consumers()
    result = recovery.remote(reader_source(), timeout=60)
    plan = self.read_only_plan()
    core.require(result['operation'] == plan['operation'] and result['plan_sha256'] == plan['_sha256'] and
        result['remote_mutations'] is False, 'TIMER_READBACK_SCOPE')
    core.require(all(value['path'] == plan['paths']['audit'] + '/consumers/' + name + '.json'
        for name, value in result['record_bindings'].items()), 'HOLD_FILE_PATH')
    if 'timers-restored' in result['records']:
        timers.verify_restored(result, plan['operation'], plan['_sha256'])
    return result


def bind(native):
    core.require(type(native) is primitives.PinnedPrimitives and type(native.scoped) is dict and
        native.scoped['previous'].origin == 'DISPOSABLE_BASELINE' and
        native_plan.disposable_runtime_profile(native.scoped['previous']) is not None, 'FULL_TIMERS_DISPOSABLE_ONLY')
    if getattr(native, '_full_timer_binding', None) == SCHEMA:
        core.require(native._build_scoped_composition.__func__ is build_composition and
            native._commands.__func__ is commands and native.read_timer_holds.__func__ is read_holds,
            'FULL_TIMER_BINDING_CHANGED')
        return
    core.require(native._composition is None, 'FULL_TIMER_COMPOSITION_ALREADY_BUILT')
    native._build_scoped_composition = types.MethodType(build_composition, native)
    native._commands = types.MethodType(commands, native)
    native.read_timer_holds = types.MethodType(read_holds, native)
    native._full_timer_binding = SCHEMA
