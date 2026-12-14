"""Semantic command evidence. Transport acknowledgements are never authority."""

import ast
import base64
import datetime
import hashlib
import os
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
    def __init__(self, candidate, plan, cleanup_source, stage_intent=None, login_source=None):
        self.candidate = candidate
        self.plan = plan
        self.cleanup_sha256 = core.digest(cleanup_source.encode())
        self.source_sha256 = core.digest(Path(__file__).read_bytes())
        self.stage_intent_sha256 = contract.sha(stage_intent) if stage_intent is not None else None
        self.login_source = login_source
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
        if command.stage == 'PREPARE_LOGIN_LAUNCHER':
            return self.login(command, observed)
        raise core.Rejected('NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED')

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
