"""Semantic command evidence. Transport acknowledgements are never authority."""

import base64
import datetime
import hashlib
from pathlib import Path
import re

from scripts import owner_week_preflight as preflight
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition


SCHEMA = 'fc-owner-native-command-readback-v1'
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
    def __init__(self, candidate, plan, cleanup_source, stage_intent=None):
        self.candidate = candidate
        self.plan = plan
        self.cleanup_sha256 = core.digest(cleanup_source.encode())
        self.source_sha256 = core.digest(Path(__file__).read_bytes())
        self.stage_intent_sha256 = contract.sha(stage_intent) if stage_intent is not None else None
        core.require(plan['operation'] == candidate.value['operation'] and
                     plan['r1']['candidate_sha256'] == candidate.sha256, 'COMMAND_NATIVE_PLAN_SCOPE')

    def envelope(self, command, intent, observation):
        return dict(schema=SCHEMA, operation=self.plan['operation'], candidate_sha256=self.candidate.sha256,
            native_plan_sha256=self.plan['_sha256'], admission_sha256=intent['admission_sha256'],
            stage_intent_sha256=self.stage_intent_sha256 or intent['stage_intent_sha256'], intent_sha256=contract.sha(intent),
            command_sha256=contract.sha(intent['command']), source_sha256=command.source_sha256,
            target=command.target, stage=command.stage, observation=observation)

    def verify(self, command, intent, evidence, now):
        core.require(type(evidence) is dict and
                     evidence == self.envelope(command, intent, evidence['observation']), 'COMMAND_EVIDENCE_BINDING')
        core.require(command.native_plan_sha256 == self.plan['_sha256'], 'COMMAND_NATIVE_PLAN_CHANGED')
        observed = evidence['observation']
        core.require(observed['operation'] == self.plan['operation'] and
                     observed['plan_sha256'] == self.plan['_sha256'] and observed['read_only'] is True and
                     type(observed['observed_at']) is int and
                     intent['recorded_at'] <= observed['observed_at'] <= now and
                     now - observed['observed_at'] < 120 and
                     type(observed['monotonic_ns']) is int and observed['monotonic_ns'] > 0 and
                     re.fullmatch(r'[a-f0-9-]{36}', observed['boot_id']), 'COMMAND_READBACK_TIME_OR_SCOPE')
        if command.stage == 'PREPARE_NEW_GENERATION':
            core.require(observed['observed_at'] < self.plan['expires_at'], 'GRANT_READBACK_EXPIRED')
            facts = self.grants(command, observed)
            if 'generation' in self.candidate.value:
                facts['resources'] = self.grant_resources(command, observed)
            return facts
        raise core.Rejected('NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED')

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
