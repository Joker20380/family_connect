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
                 route_cleanup_source=None):
        self.candidate = candidate
        self.plan = plan
        self.cleanup_sha256 = core.digest(cleanup_source.encode())
        self.source_sha256 = core.digest(Path(__file__).read_bytes())
        self.stage_intent_sha256 = contract.sha(stage_intent) if stage_intent is not None else None
        self.login_source = login_source
        self.route_cleanup_sha256 = core.digest(route_cleanup_source.encode()) if route_cleanup_source is not None else None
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
        if command.stage == 'STAGE_NEW_ROUTE' and command.name == 'prepare':
            return self.route_prepare(command, observed)
        raise core.Rejected('NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED')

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
            core.require(socket['ActiveState'] == 'active' and socket['SubState'] == 'listening' and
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
