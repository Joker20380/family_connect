"""Source/offline login v3. No production admission or persistent service."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import secrets
import select
import signal
import socket
import stat
import struct
import subprocess
import threading
import time

from scripts.owner_week_login_invariance_review import command_record, digest, require
from scripts import owner_week_login_systemd_probe as probe
from scripts.owner_week_login_lifecycle import OwnedPidfd, ChildExchange


SCHEMA = 'fc-owner-login-invariance-v3-source-offline'
FRESH_NS = 5_000_000_000
DEADLINE_NS = 120_000_000_000
SEMANTICS = dict(Type='exec', Transient='yes', Restart='on-failure', RestartUSec='5s',
                 RestartPreventExitStatus='78', StartLimitIntervalUSec='0', UMask='0077', DropInPaths='')
STABLE = ('Id', 'LoadState', 'ActiveState', 'SubState', 'FragmentPath', 'MainPID', 'InvocationID',
          'ControlGroup', 'ExecMainStartTimestampMonotonic', *SEMANTICS)
IDENTITY = ('pid', 'starttime', 'argv', 'cgroup', 'executable', 'executable_sha256', 'uid')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def write_new(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(os.dup(descriptor), 'wb') as stream:
            stream.write(canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(descriptor)
    parent = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


def process_start(pid):
    return (Path('/proc') / str(pid) / 'stat').read_text().rsplit(')', 1)[1].split()[19]


def capture(unit, descriptor, source, config):
    original = probe.PROPERTIES
    require('StartLimitIntervalUSec' in original, 'COLLECTOR_PROPERTIES_INCOMPLETE')
    return probe.snapshot(unit, descriptor, source, config)


def validate(expected, before, current, *, action_ns, now_ns, now_wall, collect_ns):
    require(expected['schema'] == SCHEMA, 'CONTRACT_VERSION')
    require(type(collect_ns) is int and collect_ns <= before['started_monotonic_ns'] <= action_ns <= now_ns
            and now_ns - collect_ns < DEADLINE_NS, 'ORIGINAL_120S_DEADLINE')
    require(0 <= action_ns - before['finished_monotonic_ns'] <= FRESH_NS, 'BASELINE_FRESHNESS_AT_ACTION')
    require(0 <= expected['action_wall'] - before['observed_at'] <= 5, 'BASELINE_WALL_FRESHNESS')
    require(0 <= now_ns - current['finished_monotonic_ns'] <= FRESH_NS and
            0 <= now_wall - current['observed_at'] <= 5, 'FINAL_FRESHNESS')
    require(before['started_monotonic_ns'] < before['finished_monotonic_ns'] <= action_ns and
            current['started_monotonic_ns'] < current['finished_monotonic_ns'] <= now_ns,
            'CAUSAL_READ_ORDER')
    require(now_wall < expected['binding']['expires_at'], 'AUTHORIZATION_EXPIRED')
    require(before['boot_id'] == current['boot_id'] == expected['boot_id'], 'BOOT_CHANGED')
    accounting = []
    for value in (before, current):
        unit, process = value['unit'], value['process']
        require(value['pidfd_alive_before'] is True and value['pidfd_alive_after'] is True, 'PROCESS_EXITED')
        require(value['unit_confirm'] == unit and value['raw_confirm'] == value['raw'] and
                'ExecStart=' + unit['ExecStart'] in value['raw'].splitlines(), 'READ_CHANGED')
        require(all(unit.get(key) == target for key, target in SEMANTICS.items()), 'EFFECTIVE_UNIT_SEMANTICS')
        require(all(unit[key] == expected['unit'][key] for key in STABLE) and
                unit['Id'] == expected['binding']['target'] and unit['LoadState'] == 'loaded' and
                unit['ActiveState'] == 'active' and unit['SubState'] == 'running' and
                unit['NeedDaemonReload'] == 'no' and bool(unit['InvocationID']), 'UNIT_IDENTITY')
        require(all(process[key] == expected['process'][key] for key in IDENTITY) and
                type(process['pid']) is int and process['pid'] > 0 and unit['MainPID'] == str(process['pid']) and
                int(process['starttime']) > 0 and process['cgroup'].splitlines() == ['0::' + unit['ControlGroup']],
                'PROCESS_IDENTITY')
        executable = value['command_executable']
        require(executable == value['command_executable_confirm'] == expected['command_executable'] and
                executable['path'] == process['executable'] and executable['sha256'] == process['executable_sha256'],
                'EXECUTABLE_BINDING_CHANGED')
        files = value['files']
        require(files == expected['files'] and set(files) == {'source', 'config', 'unit'} and
                files['config']['sha256'] == expected['binding']['config_sha256'] and
                files['unit']['path'] == unit['FragmentPath'], 'FILES_CHANGED')
        command, runtime = command_record(value)
        require(command == expected['command'] and process['argv'] == command['argv'] and
                all(files[key]['path'] in command['argv'] for key in ('source', 'config')), 'COMMAND_CHANGED')
        require(runtime == [0] * 7 or (runtime[0] > 0 and
                runtime[1] == int(unit['ExecMainStartTimestampMonotonic']) and runtime[2:4] == [0, 0] and
                runtime[4] == process['pid'] and runtime[5:] == [0, 0]), 'RUNTIME_CONTRADICTION')
        accounting.append(runtime)
    require(accounting[1] == accounting[0] or accounting[1] == [0] * 7, 'ACCOUNTING_TRANSITION')
    return dict(schema=SCHEMA, accounting_reset=accounting[0] != accounting[1], production_admission=False)


def same_independent(left, right):
    require(left['boot_id'] == right['boot_id'] and left['files'] == right['files'] and
            left['command_executable'] == right['command_executable'] and
            all(left['unit'][key] == right['unit'][key] for key in STABLE) and
            all(left['process'][key] == right['process'][key] for key in IDENTITY) and
            command_record(left)[0] == command_record(right)[0], 'INDEPENDENT_READ_DISAGREES')


class LifetimeController:
    """One trusted controller, one original deadline, inherited child provenance, no JSON authority."""

    def __init__(self, directory, binding, source, config, *, collect_ns, mode, execution_context=None):
        require(mode in ('SOURCE_OFFLINE', 'DISPOSABLE_COMPONENT'), 'PRODUCTION_ENTRY_DISABLED')
        if mode == 'DISPOSABLE_COMPONENT':
            from scripts.owner_week_login_binding import DisposableLoginContext
            require(type(execution_context) is DisposableLoginContext, 'VERIFIED_COMPONENT_CONTEXT_REQUIRED')
            execution_context.check()
            require(collect_ns == execution_context.collect_ns and binding == dict(
                operation=execution_context.plan['operation'], plan_sha256=execution_context.plan['_sha256'],
                config_sha256=digest(execution_context.candidate.value['generation']['owner']),
                target=execution_context.plan['paths']['owner_unit'], expires_at=execution_context.plan['forward_expires_at']),
                'COMPONENT_CONTROLLER_SCOPE')
        self.mode, self.execution_context = mode, execution_context
        self.directory = Path(directory)
        self.binding = deepcopy(binding)
        self.collect_ns = collect_ns
        self.source, self.config = Path(source), Path(config)
        metadata = self.directory.lstat()
        require(stat.S_ISDIR(metadata.st_mode) and stat.S_IMODE(metadata.st_mode) == 0o700 and
                metadata.st_uid == os.geteuid(), 'CONTROLLER_DIRECTORY_CUSTODY')
        plan_bytes = (self.source.parent.parent / 'plan.json').read_bytes()
        plan = json.loads(plan_bytes)
        require(hashlib.sha256(plan_bytes).hexdigest() == binding['plan_sha256'] and
                plan['operation'] == binding['operation'] and plan['paths']['owner_unit'] == binding['target'] and
                plan['forward_expires_at'] == binding['expires_at'] and
                hashlib.sha256(self.config.read_bytes()).hexdigest() == binding['config_sha256'] and
                hashlib.sha256(self.source.read_bytes()).hexdigest() == plan['runtime']['sha256'], 'CONTROLLER_PLAN_SOURCE_BINDING')
        self.owner_pid = int(probe.properties(binding['target'])[0]['MainPID'])
        self.owned_pidfd = OwnedPidfd(self.owner_pid)
        self.descriptor = self.owned_pidfd.descriptor
        self.collector = dict(pid=os.getpid(), starttime=process_start(os.getpid()),
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), uid=os.geteuid(),
            executable_sha256=hashlib.sha256(Path('/proc/self/exe').read_bytes()).hexdigest(),
            source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        self.sequence, self.receipts = [], {}
        self.failure = None
        self.failure_lock = threading.Lock()
        self.finalization_errors = []
        self.last_child_result = None
        self.channel_lock = threading.Lock()
        self.channel = None
        self.cleanup_result = None
        self.consumed = False
        self.peer = None
        self.server = None
        self.registered = threading.Event()
        try:
            self.before = self.read()
            self.action_ns = time.monotonic_ns()
            self.expected = dict(schema=SCHEMA, binding=self.binding, boot_id=self.before['boot_id'],
                action_wall=time.time(),
                unit=self.before['unit'], process=self.before['process'], files=self.before['files'],
                command_executable=self.before['command_executable'],
                command=dict(executable='/usr/bin/python3', argv=['/usr/bin/python3', '-I', str(self.source),
                    '--config', str(self.config), '--sha256', binding['config_sha256']], flags=[]))
            self.check(self.before)
            write_new(self.directory / 'login-contract.intent.json', dict(schema=SCHEMA, binding=binding,
                collector=self.collector, collect_ns=collect_ns, before=self.before, production_admission=False))
            self.server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            self.address = str(self.directory / 'lifetime.sock')
            self.server.bind(self.address)
            self.server.listen(1)
            self.server.settimeout(0.1)
            self.closed = False
            self.thread = threading.Thread(target=self.serve, daemon=True)
            self.thread.start()
        except BaseException:
            if self.server is not None:
                self.server.close()
            self.owned_pidfd.close()
            raise

    def alive(self):
        self.owned_pidfd.verify()
        require(self.descriptor == self.owned_pidfd.descriptor, 'PIDFD_NUMBER_CHANGED')
        require(os.readlink('/proc/self/fd/' + str(self.descriptor)) == 'anon_inode:[pidfd]' and
                '\nPid:\t' + str(self.owner_pid) + '\n' in Path('/proc/self/fdinfo/' + str(self.descriptor)).read_text(),
                'LIFETIME_DESCRIPTOR_LOST_OR_OWNER_DEAD')
        poller = select.poll()
        poller.register(self.descriptor, select.POLLIN)
        require(not poller.poll(0), 'LIFETIME_DESCRIPTOR_LOST_OR_OWNER_DEAD')
        require(process_start(os.getpid()) == self.collector['starttime'], 'COLLECTOR_IDENTITY')

    def read(self):
        self.alive()
        value = capture(self.binding['target'], self.descriptor, self.source, self.config)
        self.alive()
        return value

    def check(self, value):
        self.alive()
        return validate(self.expected, self.before, value, action_ns=self.action_ns,
            now_ns=time.monotonic_ns(), now_wall=time.time(), collect_ns=self.collect_ns)

    def refuse(self, error):
        with self.failure_lock:
            self.failure = self.failure or str(error)
            target = self.directory / 'login-contract.unknown.json'
            if not target.exists():
                try:
                    write_new(target, dict(schema=SCHEMA, binding=self.binding, reason=self.failure,
                        sequence=self.sequence, outcome='UNKNOWN_NO_REPLAY', applied=False))
                except Exception as secondary:
                    self.finalization_errors.append(dict(where='unknown-publication', error=str(secondary)))

    def serve(self):
        while not self.closed:
            try:
                channel, unused = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with channel:
                with self.channel_lock:
                    if self.closed:
                        return
                    self.channel = channel
                channel.settimeout(5)
                try:
                    require(self.failure is None and not self.consumed, 'UNKNOWN_OR_CONSUMED_NO_REPLAY')
                    require(self.registered.wait(1), 'COLLECTOR_CHILD_NOT_REGISTERED')
                    pid, uid, unused_gid = struct.unpack('3i', channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                    require(self.peer is not None and (pid, uid, process_start(pid)) == self.peer[:3], 'FOREIGN_COLLECTOR_CLIENT')
                    require((Path('/proc')/str(pid)/'cmdline').read_bytes().decode().rstrip('\0').split('\0') == self.peer[4]
                            and hashlib.sha256((Path('/proc')/str(pid)/'exe').read_bytes()).hexdigest() == self.peer[5],
                            'CLIENT_EXECUTABLE_CHANGED')
                    request = json.loads(channel.recv(1 << 20))
                    stage = request['stage']
                    require(request['binding'] == self.binding and request['nonce'] == self.peer[3], 'FOREIGN_WITNESS_SCOPE')
                    require(request['sequence'] == len(self.sequence) and stage == self.stages[len(self.sequence)], 'WITNESS_REPLAY_OR_ORDER')
                    local = request['observation']
                    require(local['reader_pid'] == pid and local['started_monotonic_ns'] >= self.action_ns,
                            'READER_IDENTITY_OR_CAUSALITY')
                    current = self.read()
                    self.check(local)
                    self.check(current)
                    same_independent(local, current)
                    proof = dict(schema=SCHEMA, binding=self.binding, stage=stage, sequence=len(self.sequence),
                        collector=self.collector, nonce=request['nonce'], request_sha256=digest(request),
                        independent=local, collector_read=current, action_ns=self.action_ns,
                        collect_ns=self.collect_ns, production_admission=False)
                    self.receipts[stage] = proof
                    self.sequence.append(stage)
                    write_new(self.directory / ('witness-' + stage + '.json'), proof)
                    channel.sendall(canonical(proof))
                except Exception as error:
                    self.refuse(error)
                    try:
                        channel.sendall(canonical(dict(error=str(error), outcome='UNKNOWN_NO_REPLAY')))
                    except OSError:
                        pass
                finally:
                    with self.channel_lock:
                        self.channel = None

    def run_child(self, role, argv, *, input=None, env=None):
        require(self.failure is None and not self.consumed, 'UNKNOWN_OR_CONSUMED_NO_REPLAY')
        try:
            self.check(self.read())
        except BaseException as error:
            self.refuse(type(error).__name__+':'+str(error))
            raise
        sequences = dict(installer=['begin', 'prestate', 'install-finish', 'catalog-finish', 'install-status'],
                         reader=['read-status', 'read-process'])
        require(role in sequences and self.sequence == ([] if role == 'installer' else sequences['installer']),
                'CHILD_NO_REPLAY')
        self.stages = sequences['installer'] + sequences['reader']
        nonce = secrets.token_hex(32)
        self.registered = threading.Event()
        child_env = dict(os.environ if env is None else env)
        child_env.update(FC_LOGIN_CONTRACT_SOCKET=self.address, FC_LOGIN_CONTRACT_NONCE=nonce,
            FC_LOGIN_CONTRACT_COLLECTOR=json.dumps(self.collector), FC_LOGIN_CONTRACT_ROLE=role,
            FC_LOGIN_CONTRACT_SEQUENCE=str(len(self.sequence)))
        remaining = (self.collect_ns + DEADLINE_NS - time.monotonic_ns()) / 1e9
        require(remaining > 0, 'ORIGINAL_120S_DEADLINE')
        write_new(self.directory / (role + '.intent.json'), dict(argv=argv, binding=self.binding,
            source_bindings={argument: hashlib.sha256(Path(argument).read_bytes()).hexdigest()
                             for argument in argv if Path(argument).is_file()}))
        child, exchange, primary = None, None, None
        result = None
        try:
            child = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     env=child_env, start_new_session=True)
            exchange = ChildExchange(child)
            self.peer = (child.pid, os.geteuid(), process_start(child.pid), nonce, argv,
                         hashlib.sha256((Path('/proc')/str(child.pid)/'exe').read_bytes()).hexdigest())
            require(child.poll() is None, 'CHILD_EXITED_BEFORE_REGISTRATION')
            self.registered.set()
            stdout, stderr = exchange.communicate(input, max(0, (self.collect_ns+DEADLINE_NS-time.monotonic_ns())/1e9))
            require(not exchange.record()['output_truncated'], 'CHILD_OUTPUT_LIMIT')
            require(child.returncode == 0 and self.failure is None and self.sequence ==
                    (sequences['installer'] if role == 'installer' else self.stages), 'CHILD_ACK_UNKNOWN')
            self.check(self.read())
            result = json.loads(stdout)
        except BaseException as error:
            primary = error
            self.refuse(type(error).__name__ + ':' + str(error))
        finally:
            self.peer = None
            if child is not None:
                try:
                    if child.poll() is None:
                        os.killpg(child.pid, signal.SIGKILL)
                    exchange.communicate(None, 5)
                except BaseException as secondary:
                    self.finalization_errors.append(dict(where='child-reap', error=str(secondary)))
                    self.refuse('CHILD_CLEANUP_UNCONFIRMED')
                finally:
                    exchange.close_pipes()
            self.last_child_result = dict(exchange.record() if exchange is not None else
                dict(pid=None, returncode=None, signal=None, reaped=None, stdout='', stderr='', spawn_returned=False),
                binding=self.binding, applied=False, primary_reason=self.failure,
                finalization_errors=list(self.finalization_errors))
            try:
                write_new(self.directory / (role + '.result.json'), self.last_child_result)
            except BaseException as secondary:
                self.finalization_errors.append(dict(where='child-result-publication', error=str(secondary)))
                self.refuse(type(secondary).__name__ + ':' + str(secondary))
                primary = primary or secondary
            self.last_child_result['finalization_errors'] = list(self.finalization_errors)
            self.last_child_result['primary_reason'] = self.failure
            if self.finalization_errors:
                try:
                    write_new(self.directory / (role + '.finalization.json'), self.last_child_result)
                except Exception as secondary:
                    self.finalization_errors.append(dict(where='finalization-publication', error=str(secondary)))
        if primary is not None:
            raise primary
        require(self.failure is None, 'CHILD_FINALIZATION_UNKNOWN')
        return result

    def verify_readback(self, command, observed):
        require(self.failure is None and not self.consumed and self.sequence == self.stages, 'LIFETIME_NOT_CONFIRMED')
        self.check(self.read())
        status = observed['status']
        proofs = [observed['intent']['owner_contract'], status['resource_catalog']['owner_contract'],
                  status['owner_contract'], observed['process']['owner_contract']]
        for stage, proof in zip(('prestate', 'catalog-finish', 'read-status', 'read-process'), proofs):
            require(proof == self.receipts[stage], 'FORGED_FOREIGN_OR_REUSED_WITNESS')
        for owner, stage in ((observed['intent']['owner'], 'prestate'),
                             (status['resource_catalog']['owner'], 'catalog-finish'),
                             (status['owner'], 'read-status')):
            measured = self.receipts[stage]['independent']['unit']
            require(all(owner[key] == measured[key] for key in ('MainPID', 'InvocationID', 'ExecStart', 'Id')),
                    'OUTER_RAW_OBSERVATION_CONTRADICTION')
        require(command.native_plan_sha256 == self.binding['plan_sha256'] and
                observed['operation'] == self.binding['operation'] and observed['plan_sha256'] == self.binding['plan_sha256'],
                'ACCEPTANCE_SCOPE')
        process = self.receipts['read-process']['independent']['process']
        require(observed['process']['pid'] == process['pid'] and
                observed['process']['starttime'] == process['starttime'], 'READBACK_PROCESS')
        self.consumed = True
        return True

    def close(self):
        if self.cleanup_result is not None and self.cleanup_result['worker_stopped']:
            return self.cleanup_result
        with self.channel_lock:
            self.closed = True
            if self.channel is not None:
                try:
                    self.channel.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        if self.server is not None:
            self.server.close()
            self.thread.join(timeout=6)
        stopped = self.server is None or not self.thread.is_alive()
        self.cleanup_result = dict(worker_stopped=stopped, descriptor=None)
        if not stopped:
            self.refuse('CLEANUP_WORKER_STILL_RUNNING_PIDFD_RETAINED')
            return self.cleanup_result
        self.cleanup_result['descriptor'] = self.owned_pidfd.close()
        if self.cleanup_result['descriptor']['loss_observed'] or self.cleanup_result['descriptor']['errors']:
            self.refuse('CLEANUP_PIDFD_OWNERSHIP_LOST')
        if not self.consumed and self.failure is None:
            self.refuse('COLLECTOR_CLOSED_WITHOUT_INDEPENDENT_ACCEPTANCE')
        return self.cleanup_result


CLIENT = r'''
def r3_witness(stage):
 import socket,struct
 require(os.environ.get('FC_LOGIN_CONTRACT_ROLE') in ('installer','reader'),'SOURCE_OFFLINE_CONTROLLER_REQUIRED')
 collector=json.loads(os.environ['FC_LOGIN_CONTRACT_COLLECTOR'])
 require(collector['pid']==os.getppid() and collector['uid']==os.geteuid(), 'COLLECTOR_PARENT_IDENTITY')
 require(collector['source_sha256']==R3_PROVENANCE['sources']['scripts.owner_week_login_contract'] and
  digest((Path('/proc')/str(collector['pid'])/'exe').read_bytes())==collector['executable_sha256'],
  'COLLECTOR_SOURCE_OR_EXECUTABLE_CHANGED')
 require(Path('/proc/sys/kernel/random/boot_id').read_text().strip()==collector['boot_id'] and
  (Path('/proc')/str(collector['pid'])/'stat').read_text().rsplit(')',1)[1].split()[19]==collector['starttime'],
  'COLLECTOR_PROCESS_CHANGED')
 current=state(OWNER_UNIT); descriptor=os.pidfd_open(int(current['MainPID']))
 try: observation=R3_PROBE['snapshot'](OWNER_UNIT,descriptor,PLAN_DIR/'owner-package/continuity_transport.py',PLAN_DIR/'owner-package/owner.json')
 finally: os.close(descriptor)
 request=dict(stage=stage,binding=dict(operation=OPERATION,plan_sha256=PLAN_SHA,config_sha256=CONFIG_SHA,
  target=OWNER_UNIT,expires_at=EXPIRY-1),nonce=os.environ['FC_LOGIN_CONTRACT_NONCE'],
  sequence=int(os.environ['FC_LOGIN_CONTRACT_SEQUENCE']),observation=observation)
 with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as channel:
  channel.settimeout(5);channel.connect(os.environ['FC_LOGIN_CONTRACT_SOCKET'])
  pid,uid,gid=struct.unpack('3i',channel.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
  require((pid,uid)==(collector['pid'],collector['uid']),'FOREIGN_COLLECTOR_SOCKET')
  channel.sendall(canonical(request));proof=json.loads(channel.recv(1<<20))
 require('error' not in proof and proof['schema']==R3_SCHEMA and proof['binding']==request['binding'] and
  proof['request_sha256']==digest(canonical(request)) and proof['collector']==collector and
  proof['stage']==stage and proof['nonce']==request['nonce'] and proof['sequence']==request['sequence'],
  'LIFETIME_ACK_UNKNOWN_NO_REPLAY')
 os.environ['FC_LOGIN_CONTRACT_SEQUENCE']=str(request['sequence']+1)
 return proof

def r3_process():
 proof=r3_witness('read-process');value=proof['independent']
 return dict(pid=value['process']['pid'],starttime=value['process']['starttime'],boot_id=value['boot_id'],
  invocation=value['unit']['InvocationID'],operation=OPERATION,plan_sha256=PLAN_SHA,config_sha256=CONFIG_SHA,
  expires_at=EXPIRY-1,owner_contract=proof)
'''
