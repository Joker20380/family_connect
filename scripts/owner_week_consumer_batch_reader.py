"""Derived native reader: one systemd query per sample, never cached observations."""

import ast
from functools import lru_cache
from pathlib import Path

from scripts import owner_week_successor as core
from scripts import owner_week_command_acceptance as native


SCHEMA = 'fc-consumer-unit-samples-v2'
STAGES = ('STAGE_CONSUMERS', 'QUALIFY_CONSUMERS', 'SWITCH_CONSUMERS', 'VERIFY_BINDINGS')
SAMPLE = r'''
consumer_samples=[]
consumer_waits=[]
def consumer_sample(names):
 names=list(names)
 require(names and len(names)==len(set(names)),'CONSUMER_SAMPLE_NAMES')
 properties=list(dict.fromkeys([*CR_PROPS,'ExecMainStartTimestampMonotonic','ExecMainExitTimestampMonotonic']))
 started=time.monotonic_ns()
 raw=run(['systemctl','show',*names,'--no-pager','-p',','.join(properties)])
 finished=time.monotonic_ns()
 result={}
 for block in raw.strip().split('\n\n'):
  state={}
  for line in block.splitlines():
   require('=' in line,'CONSUMER_SAMPLE_MALFORMED')
   key,value=line.split('=',1)
   require(key in properties and key not in state,'CONSUMER_SAMPLE_PROPERTY')
   state[key]=value
  unit=state.get('Id')
  require(unit in names and unit not in result and state.get('LoadState')=='loaded','CONSUMER_SAMPLE_UNIT')
  result[unit]=state
 require(set(result)==set(names),'CONSUMER_SAMPLE_INCOMPLETE')
 consumer_samples.append(dict(sequence=len(consumer_samples),started=started,finished=finished,
  states=result))
 return result
'''
UNITS = r'''
deadline=time.monotonic()+10
writers=('family-connect-credential-renewal.service','family-connect-restricted-directory-sync.service')
while True:
 first=consumer_sample([*CR_UNITS,*CR_TIMERS])
 units={unit:consumer_validate_sample(unit,stage,installed,first[unit]) for unit in CR_UNITS}
 timer_states={unit:first[unit] for unit in CR_TIMERS}
 if installed:break
 second=consumer_sample(writers)
 after={unit:consumer_validate_sample(unit,stage,False,second[unit]) for unit in writers}
 samples=[units[unit] for unit in writers]+list(after.values())
 require(all(value['ActiveState']!='failed' for value in samples),'CONSUMER_SNAPSHOT_WRITER_FAILED')
 if all(value['ActiveState']=='inactive' and value['SubState']=='dead' and value['MainPID']=='0' for value in samples):
  require(all(value['Result']=='success' and value['ExecMainStatus']=='0' for value in samples),'CONSUMER_SNAPSHOT_WRITER_FAILED')
  require(all(units[unit][key]==after[unit][key] for unit in writers for key in
   ('InvocationID','ExecMainStartTimestampMonotonic','ExecMainExitTimestampMonotonic')),'CONSUMER_SNAPSHOT_WRITER_CHANGED')
  units.update(after)
  break
 require(time.monotonic()<deadline,'CONSUMER_SNAPSHOT_WRITER_BUSY')
 wait_started=time.monotonic_ns()
 time.sleep(.1)
 consumer_waits.append(dict(after_sequence=len(consumer_samples)-1,started=wait_started,finished=time.monotonic_ns()))
units={unit:{key:value for key,value in state.items() if key in CR_PROPS} for unit,state in units.items()}
timer_states={unit:{key:value for key,value in state.items() if key in CR_PROPS} for unit,state in timer_states.items()}
'''


@lru_cache(maxsize=8)
def derive(remote, reader, units_reader):
    definitions = [node for node in ast.parse(remote).body
                   if isinstance(node, ast.FunctionDef) and node.name == 'cr_validate_unit']
    core.require(len(definitions) == 1, 'CONSUMER_VALIDATOR_PREIMAGE')
    validator = ast.get_source_segment(remote, definitions[0])
    before = 'def cr_validate_unit(unit,stage,installed):\n current=cr_state(unit);'
    core.require(validator.count(before) == 1 and reader.count(units_reader) == 1,
                 'CONSUMER_READER_PREIMAGE')
    validator = validator.replace(before, 'def consumer_validate_sample(unit,stage,installed,current):\n ', 1)
    body = SAMPLE + validator + '\n' + reader.replace(units_reader, UNITS, 1)
    provenance = dict(schema=SCHEMA, remote_sha256=core.digest(remote.encode()),
        baseline_sha256=core.digest(reader.encode()), body_sha256=core.digest(body.encode()))
    return body + '\nobservation["unit_samples"]=dict(provenance=' + repr(provenance) + ',samples=consumer_samples,waits=consumer_waits)\n'


@lru_cache(maxsize=8)
def source_provenance(source):
    tree = ast.parse(source)
    expected = ast.literal_eval(tree.body[-1].value.keywords[0].value)
    core.require(expected['schema'] == SCHEMA, 'CONSUMER_SAMPLE_SCHEMA')
    return core.canonical(expected)


def verify(observation, source):
    try:
        return verify_samples(observation, source)
    except core.Rejected:
        raise
    except (KeyError, TypeError, IndexError, ValueError) as error:
        raise core.Rejected('CONSUMER_SAMPLE_MALFORMED') from error


def verify_samples(observation, source):
    proof = observation['unit_samples']
    core.require(core.canonical(proof['provenance']) == source_provenance(source),
                 'CONSUMER_SAMPLE_PROVENANCE')
    samples = proof['samples']
    core.require(type(samples) is list and samples, 'CONSUMER_SAMPLE_MISSING')
    waits = proof['waits']
    core.require(type(waits) is list and len(waits) == max(0, len(samples)//2-1), 'CONSUMER_WAIT_COUNT')
    for index, wait in enumerate(waits):
        sequence = index*2+1
        core.require(wait['after_sequence'] == sequence and type(wait['started']) is int and
            type(wait['finished']) is int and samples[sequence]['finished'] <= wait['started'] <=
            wait['finished'] <= samples[sequence+1]['started'], 'CONSUMER_WAIT_INTERVAL')
    last = 0
    for index, sample in enumerate(samples):
        core.require(sample['sequence'] == index and type(sample['started']) is int and
                     type(sample['finished']) is int and last <= sample['started'] <= sample['finished'] <=
                     observation['monotonic_ns'], 'CONSUMER_SAMPLE_ORDER')
        last = sample['finished']
        names = set(observation['units']) | set(observation['timers']) if index % 2 == 0 else {
            'family-connect-credential-renewal.service', 'family-connect-restricted-directory-sync.service'}
        core.require(set(sample['states']) == names and all(state['Id'] == name and
            state['LoadState'] == 'loaded' for name, state in sample['states'].items()), 'CONSUMER_SAMPLE_BINDINGS')
        if len(samples) % 2 == 0:
            core.require(all(sample['states'][name]['ActiveState'] != 'failed' for name in
                ('family-connect-credential-renewal.service', 'family-connect-restricted-directory-sync.service')),
                'CONSUMER_SAMPLE_WRITER_FAILED')
    final = dict(samples[-1]['states'])
    if len(samples) % 2 == 0:
        final = dict(samples[-2]['states'], **final)
        for name, state in samples[-1]['states'].items():
            before = samples[-2]['states'][name]
            core.require(all(value['ActiveState'] == 'inactive' and value['SubState'] == 'dead' and
                value['MainPID'] == '0' and value['Result'] == 'success' and value['ExecMainStatus'] == '0'
                for value in (before, state)) and all(before[key] == state[key] for key in
                    ('InvocationID', 'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')),
                'CONSUMER_SAMPLE_WRITER_NOT_FINISHED')
    else:
        core.require(len(samples) == 1 and observation['live'], 'CONSUMER_SAMPLE_PAIR_MISSING')
    original = {name:{key:value for key,value in state.items() if key not in
        ('ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')} for name,state in final.items()}
    core.require(original == dict(observation['units'], **observation['timers']), 'CONSUMER_SAMPLE_RESULT_CHANGED')


class ConsumerAcceptance(native.NativeCommandAcceptance):
    def __init__(self, *arguments, **keywords):
        super().__init__(*arguments, **keywords)
        self.consumer_reader_source = derive(self.worker_parts[1], native.CONSUMERS_READBACK,
                                             native.CONSUMER_UNITS_READBACK)
        self.source_sha256 = core.digest(Path(__file__).read_bytes())

    def consumers(self, command, observed):
        verify(observed, self.consumer_reader_source)
        return super().consumers(command, observed)


def verifier_allowed(executor, verifier):
    if type(verifier) is not ConsumerAcceptance:
        return False
    from scripts import owner_week_backend_primitives as primitives
    from scripts import owner_week_production_backend as backend
    core.require(type(executor) is backend.StageExecutor and type(executor.native) is primitives.PinnedPrimitives and
        verifier.initial_context['executor'] is executor and verifier.stage_intent['stage'] in STAGES and
        verifier.candidate.raw == executor.candidate.raw == executor.native.scoped['candidate'].raw and
        verifier.source_sha256 == core.digest(Path(__file__).read_bytes()), 'CONSUMER_VERIFIER_PROVENANCE')
    composition = executor.native.scoped_composition()
    core.require(verifier.plan == composition['plan'] and verifier.worker_parts[1] == composition['recovery'].remote_source and
        verifier.consumer_reader_source == derive(composition['recovery'].remote_source,
            native.CONSUMERS_READBACK, native.CONSUMER_UNITS_READBACK), 'CONSUMER_VERIFIER_SOURCE_BINDING')
    return True
