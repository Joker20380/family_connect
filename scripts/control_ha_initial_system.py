"""Root systemd backend for synthetic, existing-input initial support admission."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import struct
import subprocess
import time

from scripts import control_ha_initial_inputs as inputs
from scripts import control_ha_initial_projections as projections
from scripts.control_ha_initial_projection_source import Source
from scripts import control_ha_legacy_support as admission
from scripts.control_ha_initial import Initial, SCHEMA, digest, private, read, require, save, serialized
from scripts.control_ha_support_replace import CANDIDATE


def command(arguments, seconds=5):
    result = subprocess.run(arguments, capture_output=True, timeout=seconds,
                            env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C'})
    require(result.returncode == 0, 'INITIAL_SYSTEM_COMMAND_FAILED')
    require(len(result.stdout) <= 65536, 'INITIAL_SYSTEM_OUTPUT_LIMIT')
    return result.stdout


def configuration_paths(configuration):
    for name in ('python','source','archive','store','key','mailbox','gate','runtime','snapshot','control'):
        require(type(configuration[name]) is str and re.fullmatch('/[A-Za-z0-9_./-]+',configuration[name]) and
                '..' not in Path(configuration[name]).parts, 'INITIAL_CONFIGURATION_PATH')


def control_read_probe(configuration, pin):
    program = ('import os,sys;descriptor=os.open(sys.argv[1],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);'
               'info=os.fstat(descriptor);assert (info.st_dev,info.st_ino)==(int(sys.argv[2]),int(sys.argv[3]));'
               'os.stat(".",dir_fd=descriptor);os.close(descriptor);print("INITIAL_CONTROL_READABLE")')
    try:
        result = subprocess.run([configuration['python'],'-I','-B','-c',program,configuration['control'],
                                 str(pin['dev']),str(pin['ino'])],user=configuration['uid'],
                                group=configuration['gid'],extra_groups=(),capture_output=True,timeout=5,
                                env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/nonexistent','LANG':'C'})
    except PermissionError as error:
        raise ValueError('INITIAL_CONTROL_UID_READ_REFUSED') from error
    except subprocess.TimeoutExpired as error:
        raise ValueError('INITIAL_CONTROL_UID_PROBE_DEADLINE') from error
    require(result.returncode == 0 and result.stdout == b'INITIAL_CONTROL_READABLE\n',
            'INITIAL_CONTROL_UID_READ_REFUSED')


def stage_control(path):
    if not path.exists():
        path.mkdir(mode=0o700)
        descriptor = os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            os.fchmod(descriptor,0o755)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    private(path,directory=True)
    require(stat.S_IMODE(path.stat().st_mode) == 0o755,'INITIAL_CONTROL_DIRECTORY_MODE')


def rpc(endpoint, action, value=None):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(2)
        connection.connect(str(endpoint))
        peer = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        connection.sendall(json.dumps(dict(action=action,value=value)).encode()+b'\n')
        raw = connection.makefile('rb').readline(16385)
    require(len(raw) <= 16384, 'INITIAL_MAILBOX_RESPONSE_SIZE')
    result = json.loads(raw)
    require(result.get('ok') is True, result.get('reason','INITIAL_MAILBOX_REJECTED'))
    return result['observed'], peer


class System:
    def __init__(self, registry):
        require(os.geteuid() == 0, 'INITIAL_ROOT_REQUIRED')
        self.registry = Path(registry)

    @staticmethod
    def boot():
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()

    @staticmethod
    def wait(seconds):
        time.sleep(seconds)

    def source(self, plan):
        return Source(self.registry,plan)

    def store(self, configuration, *, quiescent):
        return inputs.store(configuration['store'],configuration['key'],configuration['public'],
                            configuration['uid'],quiescent=quiescent)

    def business(self, plan, retained, current):
        projections.business(retained,current)
        for name in ('records','projections','startup_inbox'):
            retained.pop(name)
            current.pop(name)

    def mappings(self, plan, actual, expected):
        require(actual['pins'] == expected['pins'] and actual['resources'] == expected['resources'], 'INITIAL_MAPPING_CHANGED')

    def runtime_pin(self, configuration):
        return inputs.node(configuration['runtime'],configuration['uid'],directory=True)

    @staticmethod
    def no_uid_writers(uid):
        for process in Path('/proc').iterdir():
            if process.name.isdigit():
                try:
                    require(process.stat().st_uid != uid,'INITIAL_UID_WRITER_CENSUS')
                except FileNotFoundError:
                    pass

    def unit(self, plan, role='support'):
        require(role in ('support','mailbox'), 'INITIAL_ROLE')
        return 'fc-initial-'+role+'-'+plan['operation']+'.service'

    def state(self, plan, role='support'):
        names = ('MainPID,ActiveState,SubState,ControlGroup,User,Group,Restart,NRestarts,FragmentPath,NeedDaemonReload,'
                 'Type,KillMode,KillSignal,SendSIGKILL,TimeoutStopUSec,PrivateTmp,ProtectSystem,ProtectHome,'
                 'NoNewPrivileges,UMask,ExecStartPre,ExecStartPost,ExecStop,ExecStopPost')
        raw = command(['systemctl','show','--all',self.unit(plan,role),'--property='+names]).decode()
        return dict(line.split('=',1) for line in raw.splitlines() if '=' in line)

    def control(self, plan):
        return Path(plan['configuration']['control']) / plan['operation']

    def endpoint(self, plan):
        endpoint = Path(plan['configuration']['runtime']) / ('m-'+plan['operation'][:16]+'.sock')
        require(len(os.fsencode(endpoint)) < 108,'INITIAL_MAILBOX_ENDPOINT_LENGTH')
        return endpoint

    def target_scope(self, configuration):
        marker = Path('/etc/fc-disposable-vm')
        fixture = os.environ.get('FC_INITIAL_SYSTEM_FIXTURE') == '1' and self.registry.parent.name.startswith('fc-initial-fixture-')
        require(fixture or marker.is_file() and marker.read_text().strip() == 'fc-cold-vm-20261128',
                'INITIAL_ISOLATION_REQUIRED')
        require(self.registry == (self.registry.parent/'registry' if fixture else Path('/var/lib/family-connect-initial')),
                'INITIAL_CANONICAL_REGISTRY')
        if fixture:
            require(all(Path(configuration[name]).is_relative_to(self.registry.parent) for name in
                        ('source','archive','store','key','mailbox','gate','runtime','snapshot','control')),
                    'INITIAL_FIXTURE_TARGET_SCOPE')
        return {}

    def preflight(self, configuration, *, quiescent=True):
        fields = {'schema','python','source','archive','uid','gid','store','key','public','mailbox',
                  'gate','runtime','snapshot','control','custody','projection_source'}
        require(type(configuration) is dict and set(configuration) == fields and configuration['schema'] == SCHEMA,
                'INITIAL_CONFIGURATION')
        require(configuration['custody'].get('scope') == 'isolated-synthetic', 'OWNERSHIP_TRANSFER_PROOF_REQUIRED')
        source_binding = configuration['projection_source']
        require(type(source_binding) is dict, 'INITIAL_PROJECTION_SOURCE_CONFIGURATION')
        if source_binding.get('kind') == 'isolated-synthetic':
            require(os.environ.get('FC_INITIAL_SYSTEM_FIXTURE') == '1' and
                    set(source_binding) == {'kind','identity'} and
                    re.fullmatch('[0-9a-f]{32}',source_binding['identity']) is not None,
                    'INITIAL_SYNTHETIC_SOURCE_ONLY')
            source_binding = dict(source_binding)
        else:
            require(set(source_binding) == {'kind','host','key','known_hosts','gate','aliases'} and
                    source_binding['kind'] == 'restricted-ssh', 'INITIAL_PROJECTION_SOURCE_CONFIGURATION')
            import ipaddress
            require(str(ipaddress.IPv4Address(source_binding['host'])) == source_binding['host'],
                    'INITIAL_COLLECTOR_HOST')
            source_binding = dict(source_binding, files={name:dict(pin=inputs.node(source_binding[name],0),
                sha256=hashlib.sha256(inputs.raw(source_binding[name],32*1024**2 if name=='aliases' else 65536)).hexdigest())
                for name in ('key','known_hosts','aliases')})
            from control.capture_gate import Gate
            from control.friends.pseudonyms import load
            load(source_binding['aliases'])
            gate = Gate(source_binding['gate'])
            require(gate.directory is not None,'INITIAL_COLLECTOR_GATE_REQUIRED')
            with gate.opened():
                source_binding['gate_pins'] = {name:list(value) for name,value in gate.pins.items()}
        target_scope = self.target_scope(configuration)
        uid, gid = configuration['uid'], configuration['gid']
        require(type(uid) is int and uid > 0 and type(gid) is int and gid > 0 and
                pwd.getpwuid(uid).pw_gid == gid, 'INITIAL_TARGET_ACCOUNT')
        if quiescent:
            self.no_uid_writers(uid)
        require(re.fullmatch('[0-9a-f]{128}',configuration['public']) is not None,'INITIAL_PUBLIC')
        require(configuration['custody'].get('public_sha256') == hashlib.sha256(bytes.fromhex(configuration['public'])).hexdigest(),
                'INITIAL_CUSTODY_IDENTITY')
        configuration_paths(configuration)
        software = {}
        for name in ('python','archive'):
            path = Path(configuration[name]).resolve(strict=True)
            private(path,limit=64*1024**2)
            software[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        require(software[str(Path(configuration['archive']).resolve())] == CANDIDATE,'INITIAL_ARCHIVE_BINDING')
        source = private(configuration['source'],directory=True)
        for directory in ('scripts','messenger','provisioning','control'):
            for path in sorted((source/directory).rglob('*.py')):
                private(path)
                software[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        for needed in ('scripts/control_ha_support_entry.py','scripts/control_ha_initial_mailbox_server.py',
                       'messenger/relay.py','control/capture_gate.py'):
            require(str(source/needed) in software,'INITIAL_SOURCE_MISSING')
        require(command([configuration['python'],'-I','-B','-c',
                         'import sys,RNS,cryptography;assert sys.version_info[:2]==(3,14);print("INITIAL_IMPORTS_OK")']) ==
                b'INITIAL_IMPORTS_OK\n','INITIAL_INTERPRETER')
        store = self.store(configuration,quiescent=quiescent)
        mailbox = inputs.mailbox(configuration['mailbox'],uid,quiescent=quiescent)
        pins = dict(runtime=self.runtime_pin(configuration),gate=inputs.node(configuration['gate'],uid,directory=True))
        for name in ('admission.lock','operations.lock'):
            pins['gate/'+name] = inputs.node(Path(configuration['gate'])/name,uid)
        pending = Path(configuration['gate'])/'pending'
        pins['gate/pending'] = inputs.node(pending,uid,directory=True)
        pending_files = {path.name:hashlib.sha256(inputs.raw(path)).hexdigest() for path in sorted(pending.iterdir())}
        pins['control'] = inputs.node(configuration['control'],0,directory=True,private=False)
        control_read_probe(configuration,pins['control'])
        require(Path(configuration['snapshot']).parent == Path(configuration['runtime']), 'INITIAL_SNAPSHOT_PATH')
        resources = [digest(dict(role=role,dev=value['pins']['directory']['dev'],ino=value['pins']['directory']['ino']))
                     for role,value in (('store',store),('mailbox',mailbox))]
        result = dict(custody=configuration['custody'],resources=resources,store=store,mailbox=mailbox,
                    archive_sha256=CANDIDATE,software=software,pins=pins,pending=pending_files,
                    projection_source=source_binding)
        if target_scope:
            result['target_scope'] = target_scope
        return result

    def validate(self, plan, *, active=False, observer=None, stage='support.validate'):
        with self.source(plan).locked(observer=observer, stage=stage) as source:
            if observer is not None:
                Initial(self.registry,self).selected(plan)
                require(plan['boot'] == self.boot(), 'APPLICATION_BOOT_CHANGED')
            before = source.current_file()
            actual = self._validate_inputs(plan)
            after = source.current_file()
            require(before == after,'INITIAL_PROJECTION_FILE_CHANGED')
            source.verify(actual['store'],after,active=active)

    def _validate_inputs(self, plan):
        actual = self.preflight(plan['configuration'],quiescent=False)
        expected = plan['inputs']
        require(actual.get('target_scope') == expected.get('target_scope'),'INITIAL_TARGET_SCOPE_CHANGED')
        require(actual['projection_source'] == expected['projection_source'],'INITIAL_PROJECTION_SOURCE_CHANGED')
        require(actual['software'] == expected['software'],'INITIAL_SOFTWARE_CHANGED')
        self.mappings(plan,actual,expected)
        for role in ('store','mailbox'):
            retained = dict(expected[role])
            current = dict(actual[role])
            if role == 'store':
                self.business(plan,retained,current)
            require(current == retained,'INITIAL_BUSINESS_IDENTITY_CHANGED')
        require(all(actual['pending'].get(name) == value for name,value in expected['pending'].items()),
                'INITIAL_PENDING_EVIDENCE_CHANGED')
        previous = plan['predecessor']
        if previous:
            history = Initial(self.registry,self).history(Initial(self.registry,self).plan(plan['predecessor_operation']))
            require(all(history.get(name) == value for name,value in previous['history'].items()),'INITIAL_HISTORY_CHANGED')
        return actual

    def refresh(self, plan):
        with serialized(self.registry):
            Initial(self.registry,self).selected(plan)
            with self.source(plan).locked() as source:
                actual = self._validate_inputs(plan)
                source.collect(actual['store'])

    def arguments(self, plan, role='support'):
        config = plan['configuration']
        control = self.control(plan)
        if role == 'mailbox':
            return [config['python'],'-I','-B',str(Path(config['source'])/'scripts/control_ha_initial_mailbox_server.py'),
                    str(control/'mailbox.json'),config['mailbox'],str(self.endpoint(plan))]
        options = ['--store',config['store'],'--key',config['key'],'--sender-public',config['public'],
                   '--snapshot',config['snapshot'],'--runtime',config['runtime'],
                   '--socket',str(Path(config['runtime'])/'support.sock'),'--snapshot-uid',str(config['uid']),
                   '--capture-gate',config['gate']]
        return [config['python'],'-I','-B',str(Path(config['source'])/'scripts/control_ha_support_entry.py'),
                config['archive'],str(control/'authority.json'),'0',*options]

    def unit_bytes(self, plan, role):
        config = plan['configuration']
        writable = [config[name] for name in ('store','mailbox','runtime','gate')]
        return ('[Unit]\nDescription=FC typed initial '+role+'\n[Service]\nType=exec\nRestart=no\n'
                'User='+str(config['uid'])+'\nGroup='+str(config['gid'])+'\nUMask=0077\n'
                'PrivateTmp=yes\nProtectSystem=strict\nProtectHome=yes\nNoNewPrivileges=yes\n'
                'KillMode=mixed\nKillSignal=SIGTERM\nSendSIGKILL=no\nTimeoutStopSec=infinity\n'
                'ReadWritePaths='+' '.join(writable)+'\nExecStart='+' '.join(self.arguments(plan,role))+'\n').encode()

    def stage(self, plan):
        control = self.control(plan)
        stage_control(control)
        for role in ('support','mailbox'):
            path = Path('/run/systemd/system')/self.unit(plan,role)
            raw = self.unit_bytes(plan,role)
            if path.exists():
                require(inputs.raw(path) == raw,'INITIAL_UNIT_CHANGED')
            else:
                descriptor = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
                with os.fdopen(descriptor,'wb') as stream:
                    stream.write(raw)
                    os.fchmod(stream.fileno(),0o644)
                    stream.flush()
                    os.fsync(stream.fileno())
        save(control/'mailbox.json',dict(schema=SCHEMA,operation=plan['operation'],generation=plan['generation'],
             target_sha256=digest(plan['resources']),plan_sha256=digest(plan),input_sha256=digest(plan['inputs']),
             custody_sha256=digest(plan['inputs']['custody']),archive_sha256=CANDIDATE,
             support_public=plan['configuration']['public'],support_uid=plan['configuration']['uid']),mode=0o644)
        command(['systemctl','daemon-reload'])
        for role in ('support','mailbox'):
            self.check_unit(plan,role)

    def check_unit(self, plan, role):
        state = self.state(plan,role)
        expected = dict(Type='exec',KillMode='mixed',KillSignal='15',SendSIGKILL='no',TimeoutStopUSec='infinity',
                        PrivateTmp='yes',ProtectSystem='strict',ProtectHome='yes',NoNewPrivileges='yes',UMask='0077',
                        Restart='no',NRestarts='0',
                        NeedDaemonReload='no',User=str(plan['configuration']['uid']),Group=str(plan['configuration']['gid']),
                        FragmentPath='/run/systemd/system/'+self.unit(plan,role))
        require(all(state.get(name) == value for name,value in expected.items()),'INITIAL_UNIT_BINDING')
        object_path='/org/freedesktop/systemd1/unit/'+''.join(
            value if value.isalnum() else '_'+format(ord(value),'02x') for value in self.unit(plan,role))
        for name in ('ExecStartPre','ExecStartPost','ExecStop','ExecStopPost'):
            observed=command(['busctl','--system','--timeout=2','get-property','org.freedesktop.systemd1',
                              object_path,'org.freedesktop.systemd1.Service',name])
            require(observed==b'a(sasbttttuii) 0\n','INITIAL_UNIT_EXTRA_COMMAND')
        require(inputs.raw(state['FragmentPath']) == self.unit_bytes(plan,role),'INITIAL_UNIT_CHANGED')
        return state

    def process(self, plan, role='support'):
        state = self.state(plan,role)
        pid = int(state['MainPID'])
        if pid == 0:
            return None
        state = self.check_unit(plan,role)
        if (state['ActiveState'],state['SubState']) == ('activating','start'):
            return None
        require((state['ActiveState'],state['SubState']) == ('active','running'),'INITIAL_UNIT_NOT_RUNNING')
        process = admission.binding(pid)
        expected = b'\0'.join(os.fsencode(value) for value in self.arguments(plan,role))+b'\0'
        require(process['boot'] == plan['boot'] and process['command'] == hashlib.sha256(expected).hexdigest() and
                Path('/proc',str(pid)).stat().st_uid == plan['configuration']['uid'],'INITIAL_PROCESS_BINDING')
        require(Path('/proc',str(pid),'cgroup').read_text().strip() == '0::'+state['ControlGroup'] and
                state['ControlGroup'] == '/system.slice/'+self.unit(plan,role),'INITIAL_CGROUP_BINDING')
        require(Path('/proc',str(pid),'exe').resolve() == Path(plan['configuration']['python']).resolve(),
                'INITIAL_EXECUTABLE_BINDING')
        return process

    def start(self, plan):
        self.check_unit(plan,'support')
        command(['systemctl','start','--no-block',self.unit(plan)])

    def authorize(self, plan, authority):
        require(self.process(plan) == authority['binding'],'INITIAL_AUTHORITY_PROCESS_CHANGED')
        save(self.control(plan)/'authority.json',authority,mode=0o644)

    def ready(self, plan, process):
        require(self.process(plan) == process,'INITIAL_PROCESS_CHANGED')
        endpoint = Path(plan['configuration']['runtime'])/'support.sock'
        if not endpoint.exists():
            return False
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(1)
            connection.connect(str(endpoint))
            peer = struct.unpack('3i',connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            require(peer[0] == process['pid'] and peer[1] == plan['configuration']['uid'],'INITIAL_IPC_PEER')
            connection.sendall(b'{"operation":"notification_cursor","arguments":{}}\n')
            response = connection.makefile('rb').readline(16385)
        require(len(response) <= 16384 and json.loads(response).get('ok') is True,'INITIAL_IPC_REFUSED')
        descriptor = os.open(Path(plan['configuration']['gate'])/'operations.lock',os.O_RDONLY|os.O_NOFOLLOW)
        try:
            try:
                fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                raise ValueError('INITIAL_LIFETIME_GATE_NOT_HELD')
        finally:
            os.close(descriptor)
        admission.visible_to(process['pid'],Path(plan['configuration']['gate']))
        require(self.process(plan) == process,'INITIAL_IPC_INTERVAL_CHANGED')
        return True

    def mailbox(self, plan, action='observe', value=None):
        process = self.process(plan,'mailbox')
        require(process is not None,'INITIAL_MAILBOX_ABSENT')
        result, peer = rpc(self.endpoint(plan),action,value)
        require(peer[0] == process['pid'] and peer[1] == plan['configuration']['uid'] and
                result['ticket']['process'] == process,'INITIAL_MAILBOX_PEER')
        require(self.process(plan,'mailbox') == process,'INITIAL_MAILBOX_INTERVAL_CHANGED')
        return result

    def ticket(self, plan):
        intent = Path(plan['root'])/'mailbox-start-intent.json'
        if not intent.exists():
            require(self.process(plan,'mailbox') is None,'INITIAL_UNEXPECTED_MAILBOX')
            save(intent,dict(plan_sha256=digest(plan)))
            self.check_unit(plan,'mailbox')
            command(['systemctl','start','--no-block',self.unit(plan,'mailbox')])
        deadline = time.monotonic()+5
        while not self.endpoint(plan).exists():
            require(time.monotonic() < deadline,'INITIAL_MAILBOX_START_UNKNOWN')
            time.sleep(.02)
        return self.mailbox(plan)['ticket']

    def consume(self, plan, request):
        self.mailbox(plan,'consume',request)

    def observe(self, plan, request, *, observer=None, stage='support'):
        Initial(self.registry,self).selected(plan)
        options = dict(observer=observer, stage=stage+'.before') if observer is not None else {}
        self.validate(plan, **options)
        process = self.process(plan)
        require(process == request['witness']['candidate_binding'] and self.ready(plan,process),'INITIAL_OBSERVER_PROCESS')
        authority = read(self.control(plan)/'authority.json')
        require(authority == dict(schema=1,binding=process,archive_sha256=CANDIDATE),'INITIAL_OBSERVER_AUTHORITY')
        observed = self.mailbox(plan)
        require(observed['ticket'] == request['ticket'] and observed['consumed']['request_sha256'] == digest(request),
                'INITIAL_OBSERVER_ADMISSION')
        fence = observed['fence']
        require(fence['new_link_admission'] == 'OPEN_LOCAL_ONLY' and not fence['opening_invalidated'] and
                fence['accepted_target_work'] == 0 and fence['direct_support_writes_closed'] and
                fence['old_links_excluded'],'INITIAL_OBSERVER_MAILBOX_NOT_NORMAL')
        Initial(self.registry,self).selected(plan)
        require(self.process(plan) == process,'INITIAL_OBSERVER_INTERVAL_CHANGED')
        options = dict(observer=observer, stage=stage+'.after') if observer is not None else {}
        self.validate(plan,active=True, **options)
        require(self.process(plan) == process,'INITIAL_OBSERVER_INTERVAL_CHANGED')
        if observer is not None:
            require(read(self.control(plan)/'authority.json') == authority, 'INITIAL_OBSERVER_AUTHORITY')
            current = self.mailbox(plan)
            require(current['ticket'] == observed['ticket'] and current['consumed'] == observed['consumed'] and
                    current['fence'] == fence, 'INITIAL_OBSERVER_ADMISSION')
            Initial(self.registry,self).selected(plan)
            require(plan['boot'] == self.boot(), 'APPLICATION_BOOT_CHANGED')
            require(self.process(plan) == process, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
            require(read(self.control(plan)/'authority.json') == authority, 'INITIAL_OBSERVER_AUTHORITY')
            observer.remaining()
        return dict(result='INITIAL_SUPPORT_READBACK',process=process,authority_sha256=digest(authority),
                    ticket_sha256=digest(request['ticket']),request_sha256=digest(request),capture_permitted=False)

    def absence(self, prior):
        require(self.process(prior) is None and self.process(prior,'mailbox') is None,'INITIAL_PREVIOUS_PROCESS_LIVE')
        for role in ('support','mailbox'):
            jobs = command(['systemctl','list-jobs','--no-legend','--no-pager']).decode()
            require(self.unit(prior,role) not in jobs,'INITIAL_OLD_JOB_PENDING')
        self.no_uid_writers(prior['configuration']['uid'])
        self.preflight(prior['configuration'])
        self.validate(prior)
        return dict(authority_unusable=True,writers_absent=True,mailbox_closed_or_absent=True,
                    previous_boot=prior['boot'],current_boot=self.boot())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','run','observe','boot','refresh'))
    parser.add_argument('--registry',type=Path,required=True)
    parser.add_argument('--operation')
    parser.add_argument('--configuration',type=Path)
    parser.add_argument('--predecessor')
    args = parser.parse_args()
    backend = System(args.registry)
    controller = Initial(args.registry,backend)
    if args.action == 'boot':
        require(args.operation is None and args.predecessor is None,'INITIAL_BOOT_ARGUMENTS')
        result=controller.admit_boot(read(args.configuration))
    elif args.action == 'prepare':
        result = controller.prepare(read(args.configuration),args.operation,predecessor=args.predecessor)
        result = dict(operation=result['operation'],plan_sha256=digest(result))
    elif args.action == 'run':
        result = controller.run(args.operation)
    elif args.action == 'refresh':
        plan = controller.plan(args.operation)
        backend.refresh(plan)
        result = dict(operation=plan['operation'],result='INITIAL_PROJECTION_PUBLISHED')
    else:
        plan = controller.plan(args.operation)
        controller.selected(plan)
        result = backend.observe(plan,read(Path(plan['root'])/'request.json'))
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
