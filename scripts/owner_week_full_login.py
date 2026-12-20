"""Full-disposable login: live controller, authenticated history, fresh observations."""

import base64
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import struct
import subprocess
import time
import types

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_command_acceptance as native_acceptance
from scripts import owner_week_login_binding as component
from scripts import owner_week_login_contract_adapter as derivative
from scripts import owner_week_full_login_protocol as protocol
from scripts import owner_week_operator_approval as approval
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


SCHEMA = protocol.SCHEMA
STAGE = 'PREPARE_LOGIN_LAUNCHER'
MAX_MESSAGE = 2 * 1024 * 1024


class LiveProofUnavailable(core.Rejected):
    pass


def canonical(value):
    return json.loads(core.canonical(value))


def source_bytes(native, plan):
    accepted = core.read_bound(native.login_source, core.binding(native.login_source))
    raw = protocol.render(accepted, plan, contract.sha(native.scoped['candidate'].value['generation']['owner']))
    return raw + b'\nFULL_DISPOSABLE_PROVENANCE = ' + repr(dict(protocol=protocol.provenance(),
        binding_sha256=core.digest(Path(__file__).read_bytes()), controller_argv=controller_argv(plan),
        reader_argv=['/usr/bin/python3', '-I', '-c', derivative.LOGIN_READBACK])).encode() + b'\n'


def controller_child_argv(plan):
    filename = Path(plan['local']['root']).parent/'full-login-v4/request.json'
    return ['/usr/bin/python3', '-I', '/opt/fc-source/scripts/owner_week_issuance_execution.py',
        '--full-login-controller', str(filename)]


def controller_argv(plan):
    return ['/usr/bin/systemd-run', '--user', '--unit=fc-full-login-'+plan['operation']+'.service',
        '--property=Type=exec', '--property=RemainAfterExit=yes', '--property=Restart=no',
        '--property=KillMode=control-group', '--setenv=SSH_AUTH_SOCK='+plan['local']['agent_socket'],
        *controller_child_argv(plan)]


def controller_environment(plan):
    from scripts import owner_week_login_sandbox as login
    agent = plan['local']['agent_socket']
    core.require(agent == login.AGENT and os.environ.get('SSH_AUTH_SOCK') == agent,
        'FULL_LOGIN_AGENT_ENVIRONMENT_CHANGED')
    metadata = Path(agent).lstat()
    core.require(stat.S_ISSOCK(metadata.st_mode) and metadata.st_uid == os.geteuid() == 993,
        'FULL_LOGIN_AGENT_CUSTODY')
    return dict(agent_socket=agent, uid=metadata.st_uid, device=metadata.st_dev, inode=metadata.st_ino)


def catalog(native, commands, composition):
    command = commands[STAGE][0]
    commands[STAGE] = [replace(command, primitive='FULL_DISPOSABLE_LOGIN_V4',
        source_sha256=core.digest(source_bytes(native, composition['plan'])))]
    return commands


class FullContext:
    def __init__(self, executor, stage_intent=None, command_intent=None, *, deferred=False):
        from scripts import owner_week_production_backend as backend
        core.require(type(executor) is backend.StageExecutor and type(executor.native) is primitives.PinnedPrimitives,
            'FULL_LOGIN_EXECUTOR_REQUIRED')
        self.executor, self.native = executor, executor.native
        self.root, self.request = executor.root, executor.authorization
        core.require(executor.previous.origin == 'DISPOSABLE_BASELINE' and
            type(self.request) is approval.DisposableApprovalRequest, 'FULL_LOGIN_DISPOSABLE_AUTHORIZATION_REQUIRED')
        self.plan = self.native.scoped_composition()['plan']
        self.command = self.native.commands(executor.candidate)[STAGE][0]
        self.directory = self.root/'full-login-v4'
        self.unit = 'fc-full-login-'+executor.candidate.value['operation']+'.service'
        self.command_directory = self.root/(str(contract.adapter.STAGES.index(STAGE)).zfill(2)+'-dispatch')
        state = executor.store.inspect_operation(executor.candidate.value['operation'])
        selected = state['intents'][contract.adapter.STAGES.index(STAGE)]
        self.stage_intent = selected if stage_intent is None else stage_intent
        core.require(self.stage_intent == selected, 'FULL_LOGIN_STAGE_INTENT_CHANGED')
        self.collect_ns = executor.inventory['collector']['local_clock']['started_monotonic_ns']
        if deferred:
            self.command_intent = None
            return
        intent_path = self.command_directory/(executor.candidate.value['operation']+'.00.intent.json')
        intent_binding = core.binding(intent_path)
        core.require(intent_binding['uid'] == os.geteuid() and intent_binding['mode'] == 0o600, 'FULL_LOGIN_INTENT_CUSTODY')
        actual = json.loads(core.read_bound(intent_path, intent_binding))
        self.command_intent = actual if command_intent is None else command_intent
        core.require(canonical(self.command_intent) == actual, 'FULL_LOGIN_COMMAND_INTENT_CHANGED')
        self.check_history()

    def check_history(self):
        from scripts import owner_week_production_backend as backend
        executor, request = self.executor, self.request
        core.require(request.candidate == executor.candidate and request.previous == executor.previous and
            request.capsule == backend.source_manifest() == self.native.scoped['sources'] and
            request.configuration.value['scope'] == approval.DISPOSABLE_SCOPE, 'FULL_LOGIN_CAPSULE_OR_SCOPE')
        core.require(canonical(request.commands) == canonical({stage: [asdict(command) for command in commands]
            for stage, commands in self.native.commands(executor.candidate).items()}), 'FULL_LOGIN_UNSIGNED_COMMAND_CATALOG')
        persisted = self.root/('native-context--'+executor.candidate.value['operation']+'.json')
        bound = core.binding(persisted)
        core.require(bound['uid'] == os.geteuid() and bound['mode'] == 0o600 and
            core.read_bound(persisted, bound) == core.canonical(executor.native_context()), 'FULL_LOGIN_PERSISTED_CONTEXT_CHANGED')
        core.require(request.configuration.value['targets']['RU']['boot_id'] ==
            executor.inventory['collector']['local_clock']['boot_id'], 'FULL_LOGIN_ORIGINAL_TARGET_BOOT')
        self.native.live_inventory.verify(executor.inventory['collector'], contract.SOURCE_HASHES['owner_week_preflight.py'])
        contract.validate_admission(executor.admission, executor.candidate, executor.inventory,
            executor.previous, executor.admission.value['admitted_at'])
        contract.validate_final_inventory(executor.inventory, executor.candidate, executor.previous,
            self.native.live_inventory, executor.admission.value['admitted_at'])
        raw = core.read_bound(request.statement_path, core.binding(request.statement_path))
        statement = json.loads(raw)
        core.require(raw == core.canonical(approval.disposable_statement(request,
            statement['not_before'], statement['not_after'])), 'FULL_LOGIN_AUTHORIZATION_STATEMENT')
        self.public = core.read_bound(request.test_public_key['path'], request.test_public_key)
        anchor = Path('/etc/fc-full-login.pub')
        anchor_binding = core.binding(anchor)
        marker = Path('/etc/fc-full-login.json')
        marker_binding = core.binding(marker)
        core.require(anchor_binding['uid'] == marker_binding['uid'] == 0 and
            anchor_binding['mode'] == marker_binding['mode'] == 0o644 and
            core.read_bound(anchor, anchor_binding) == self.public, 'FULL_LOGIN_ROOT_TEST_ANCHOR')
        specification = json.loads(core.read_bound(marker, marker_binding))
        core.require(specification['fixture_operation'] == request.configuration.value['fixture_operation'] and
            specification['source_capsule_sha256'] == contract.sha(request.capsule) and
            specification['schema'] == SCHEMA and specification['component_authority'] is False,
            'FULL_LOGIN_ROOT_CAPSULE_BINDING')
        signature = core.read_bound(request.signature_path, core.binding(request.signature_path))
        protocol.signature_verify(self.public, signature, statement, approval.DISPOSABLE_NAMESPACE, approval.DISPOSABLE_PRINCIPAL)
        intent = self.command_intent
        core.require(statement['not_before'] <= intent['recorded_at'] < statement['not_after'] and
            intent['operation'] == executor.candidate.value['operation'] and
            intent['plan_sha256'] == executor.candidate.sha256 and
            intent['admission_sha256'] == executor.admission.sha256 and
            intent['stage_intent_sha256'] == contract.sha(self.stage_intent) and
            intent['command'] == canonical(asdict(self.command)) and
            intent['acceptance_source_sha256'] == core.digest(Path(__file__).read_bytes()), 'FULL_LOGIN_INTENT_BINDING')
        core.require(self.plan['r1']['candidate_sha256'] == executor.candidate.sha256 and
            self.plan['_sha256'] == core.digest(core.read_bound(self.native.successor_root/'plan.json',
                core.binding(self.native.successor_root/'plan.json'))) and
            self.plan['local']['root'] == str(self.native.successor_root), 'FULL_LOGIN_NATIVE_PLAN')
        self.binding = dict(schema=SCHEMA, operation=intent['operation'], candidate_sha256=executor.candidate.sha256,
            native_plan_sha256=self.plan['_sha256'], admission_sha256=executor.admission.sha256,
            inventory_sha256=contract.sha(executor.inventory), collect_ns=self.collect_ns,
            stage_intent_sha256=contract.sha(self.stage_intent), command_intent_sha256=contract.sha(intent),
            command_sha256=contract.sha(asdict(self.command)), authorization_sha256=core.digest(raw),
            authorization_signature_sha256=core.digest(signature), public_sha256=core.digest(self.public),
            capsule_sha256=contract.sha(request.capsule), target=self.plan['paths']['owner_unit'],
            boot_id=executor.inventory['collector']['local_clock']['boot_id'])

    def switched(self):
        from scripts import owner_week_production_backend as backend
        from scripts import owner_week_transition_evidence as transition
        state = self.executor.store.inspect_operation(self.binding['operation'])
        core.require(not state['unknown'], 'FULL_LOGIN_STAGE_CHAIN_UNKNOWN')
        journal = state['effective_terminals']
        transition.verify_journal(journal, self.executor.candidate, self.executor.admission, int(time.time()))
        index = contract.adapter.STAGES.index('SWITCH_CONSUMERS')
        if len(journal) <= index:
            return False
        core.require(journal[index]['outcome'] == 'APPLIED' and
            journal[index]['effect_at'] < self.executor.admission.value['expires_at'], 'FULL_LOGIN_SWITCH_UNCONFIRMED')
        intent = state['intents'][index]
        dispatch = backend.DurableDispatch(self.root/(str(index).zfill(2)+'-dispatch'),
            self.executor.candidate, self.executor.admission, self.native.commands(self.executor.candidate)['SWITCH_CONSUMERS'],
            acceptance=self.native.command_acceptance(intent), stage_intent=intent)
        dispatch.bound_stage_proof(journal[index])
        return True

    def current(self):
        core.require(not (self.directory/'failure.json').exists() and
            not (self.directory/'client-failure.json').exists(), 'FULL_LOGIN_CURRENT_LIFETIME_UNKNOWN')
        core.require(os.geteuid() == 993 and Path.home() == Path('/home/fc-login') and
            self.binding['boot_id'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            'FULL_LOGIN_LIVE_TARGET')
        if not self.switched():
            self.native.live_inventory.switch_admission(self.executor.candidate, self.executor.previous, self.plan)
        core.require(time.time() < self.plan['forward_expires_at'], 'FULL_LOGIN_CURRENT_EXPIRED')

    def controller_scope(self, binding, collect_ns):
        self.current()
        core.require(collect_ns == self.collect_ns and binding == dict(operation=self.plan['operation'],
            plan_sha256=self.plan['_sha256'], config_sha256=contract.sha(self.executor.candidate.value['generation']['owner']),
            target=self.plan['paths']['owner_unit'], expires_at=self.plan['forward_expires_at']), 'FULL_LOGIN_CONTROLLER_SCOPE')
        component.prerequisites(self.plan)
        environment = controller_environment(self.plan)
        launch_path = self.directory/'controller-launch.intent.json'
        launch = json.loads(core.read_bound(launch_path, core.binding(launch_path)))
        core.require(launch['context'] == self.binding and launch['environment'] == environment and
            launch['argv'] == controller_argv(self.plan) and launch['child_argv'] == controller_child_argv(self.plan),
            'FULL_LOGIN_LAUNCH_BINDING_CHANGED')
        self.executor.authorize()

    def remaining(self, role):
        self.current()
        if role == 'installer' or not self.switched():
            return (self.collect_ns+protocol.lifetime.DEADLINE_NS-time.monotonic_ns())/1e9
        return min(30, self.plan['forward_expires_at']-time.time())

    def persisted_ack(self):
        path = self.command_directory/(self.binding['operation']+'.00.result.json')
        result = json.loads(core.read_bound(path, core.binding(path)))
        core.require(result['intent_sha256'] == contract.sha(self.command_intent) and result['failure'] is None,
            'FULL_LOGIN_DURABLE_ACK_MISSING')
        self.verify_ack(result['response'])
        return result['response']

    def verify_ack(self, reply):
        body = reply['body']
        protocol.signature_verify(self.public, base64.b64decode(reply['signature'], validate=True), body)
        core.require(body['kind'] == 'INSTALL_ACK' and body['context'] == self.binding and body['failure'] is None,
            'FULL_LOGIN_INSTALL_ACK_SCOPE')


class HistoricalProof:
    def __init__(self, body):
        self.body = body

    def verify_readback(self, command, observed):
        core.require(self.body['observation_sha256'] == contract.sha(observed) and
            command.native_plan_sha256 == observed['plan_sha256'], 'FULL_LOGIN_HISTORY_OBSERVATION')
        return True


class FullLoginAcceptance(native_acceptance.NativeCommandAcceptance):
    login = derivative.BoundLoginAcceptance.login

    def __init__(self, *arguments, full_context, **keywords):
        core.require(type(full_context) is FullContext, 'FULL_LOGIN_VERIFIER_CONTEXT')
        self.full_context = full_context
        super().__init__(*arguments, **keywords)
        self.source_sha256 = core.digest(Path(__file__).read_bytes())

    def verify(self, command, intent, evidence, now):
        context = FullContext(self.full_context.executor, self.stage_intent, intent)
        self.full_context = context
        core.require(command == context.command and canonical(intent) == context.command_intent and
            self.stage_intent == context.stage_intent and command.stage == STAGE, 'FULL_LOGIN_VERIFIER_SCOPE')
        context.check_history()
        acknowledgement = context.persisted_ack()
        observed = dict(evidence['observation'])
        attestation = observed.pop('full_login_attestation')
        body = attestation['body']
        protocol.signature_verify(context.public, base64.b64decode(attestation['signature'], validate=True), body)
        acknowledged = acknowledgement['body']
        core.require(body['install_ack_sha256'] == contract.sha(acknowledgement) and
            body['collector'] == acknowledged['collector'] and
            context.collect_ns <= acknowledged['started_ns'] <= acknowledged['finished_ns'] <= body['started_ns'],
            'FULL_LOGIN_ACCEPTANCE_CAUSALITY')
        core.require(body['schema'] == SCHEMA and body['context'] == context.binding and
            body['kind'] == 'LIVE_LOGIN_READBACK' and body['observation_sha256'] == contract.sha(observed) and
            body['observed_at'] == observed['observed_at'] and
            context.collect_ns <= body['started_ns'] <= observed['monotonic_ns'] <= body['finished_ns'] and
            body['sequence'] >= 7 and len(body['nonce']) == 64, 'FULL_LOGIN_ATTESTATION_BINDING')
        core.require(evidence == self.envelope(command, intent, evidence['observation']), 'FULL_LOGIN_ENVELOPE_CHANGED')
        self.login_contract = HistoricalProof(body)
        return super().verify(command, intent, self.envelope(command, intent, observed), now)

    def verify_live(self, command, intent, evidence, now):
        try:
            observed = evidence['observation']
            nonce = observed['full_login_attestation']['body']['nonce']
            pending = self.full_context.native._full_login_pending
            core.require(pending.get(nonce) == contract.sha(observed), 'FULL_LOGIN_FRESH_CHALLENGE_REQUIRED')
            context = FullContext(self.full_context.executor, self.stage_intent, intent)
            self.full_context = context
            context.current()
            ready = request(context, 'ready')
            core.require(ready['body']['kind'] == 'READY' and ready['body']['collector'] ==
                observed['full_login_attestation']['body']['collector'], 'FULL_LOGIN_ACCEPTANCE_CONTROLLER_LOST')
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
            reason = str(error) if re.fullmatch(r'[A-Z][A-Z0-9_:.-]{0,180}', str(error)) else type(error).__name__
            raise LiveProofUnavailable('FULL_LOGIN_CURRENT_PROOF_UNAVAILABLE:'+reason) from error
        result = self.verify(command, intent, evidence, now)
        del pending[nonce]
        return result


def acceptance(self, stage_intent, composition, commands):
    if stage_intent is None or stage_intent['stage'] != STAGE:
        return primitives.PinnedPrimitives._command_acceptance(self, stage_intent, composition, commands)
    context = FullContext(self.execution_executor, stage_intent, deferred=True)
    return FullLoginAcceptance(self.scoped['candidate'], composition['plan'], composition['route'].GRANT_CLEANUP,
        stage_intent, login_source=source_bytes(self, composition['plan']), full_context=context)


def verifier_allowed(executor, verifier):
    if type(verifier) is not FullLoginAcceptance:
        return False
    context = verifier.full_context
    core.require(type(context) is FullContext and context.executor is executor and
        executor.native._full_login_binding == SCHEMA and verifier.source_sha256 == core.digest(Path(__file__).read_bytes()),
        'FULL_LOGIN_VERIFIER_PROVENANCE')
    context.check_history()
    return True


def address(context):
    return '\0fc-full-login-'+core.digest(str(context.directory).encode())[:32]


def receive(channel):
    def take(count):
        data = bytearray()
        while len(data) < count:
            chunk = channel.recv(count-len(data))
            core.require(chunk, 'FULL_LOGIN_LOST_ACK')
            data.extend(chunk)
        return bytes(data)
    size = int.from_bytes(take(4), 'big')
    core.require(0 < size <= MAX_MESSAGE, 'FULL_LOGIN_MESSAGE_BOUND')
    return json.loads(take(size))


def send(channel, value):
    raw = core.canonical(value)
    core.require(len(raw) <= MAX_MESSAGE, 'FULL_LOGIN_MESSAGE_BOUND')
    channel.sendall(len(raw).to_bytes(4, 'big')+raw)


def request(context, action):
    try:
        return exchange(context, action)
    except Exception as error:
        filename = context.directory/'client-failure.json'
        if not filename.exists():
            try:
                protocol.lifetime.write_new(filename, dict(context=context.binding, outcome='UNKNOWN_NO_REPLAY',
                    first_error_type=type(error).__name__, first_reason=str(error), action=action))
            except Exception as secondary:
                error.add_note('FULL_LOGIN_FAILURE_PUBLICATION_UNKNOWN:'+type(secondary).__name__)
        raise


def exchange(context, action):
    context.current()
    nonce = secrets.token_hex(32)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as channel:
        channel.settimeout(min(120, context.remaining('installer' if action == 'install' else 'reader')))
        channel.connect(address(context))
        peer = struct.unpack('3i', channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        core.require(peer[1] == os.geteuid(), 'FULL_LOGIN_FOREIGN_CONTROLLER')
        start = protocol.lifetime.process_start(peer[0])
        expected_argv = controller_child_argv(context.plan)
        core.require((Path('/proc')/str(peer[0])/'cmdline').read_bytes().decode().rstrip('\0').split('\0') == expected_argv,
            'FULL_LOGIN_CONTROLLER_COMMAND_CHANGED')
        send(channel, dict(context=context.binding, action=action, nonce=nonce))
        reply = receive(channel)
        body = reply['body']
        protocol.signature_verify(context.public, base64.b64decode(reply['signature'], validate=True), body)
        core.require(body['context'] == context.binding and body['nonce'] == nonce and
            body['collector']['pid'] == peer[0] and body['collector']['uid'] == peer[1] and
            body['collector']['boot_id'] == context.binding['boot_id'], 'FULL_LOGIN_RESPONSE_SCOPE')
        ready = json.loads(core.read_bound(context.directory/'ready.json', core.binding(context.directory/'ready.json')))
        core.require(body['collector'] == ready and body['collector']['starttime'] == start and
            body['collector']['source_sha256'] == core.digest(Path(protocol.__file__).read_bytes()), 'FULL_LOGIN_CONTROLLER_REPLACED')
        core.require(body.get('failure') is None, 'FULL_LOGIN_CONTROLLER_UNKNOWN')
        return reply


def prepare(self):
    self.native_plan()
    context = FullContext(self.execution_executor)
    context.current()
    environment = controller_environment(context.plan)
    context.directory.mkdir(mode=0o700)
    source = Path(context.command.paths[0])
    self.scoped_composition()['route'].write_new(source, source_bytes(self, context.plan), 0o400)
    filename = context.directory/'request.json'
    protocol.lifetime.write_new(filename, dict(root=str(context.root), operation=context.binding['operation']))
    runner = context.request.configuration.value['runner']
    argv = controller_argv(context.plan)
    core.require(controller_child_argv(context.plan) == ['/usr/bin/python3', '-I', runner['path'],
        '--full-login-controller', str(filename)], 'FULL_LOGIN_SIGNED_CONTROLLER_ARGV')
    protocol.lifetime.write_new(context.directory/'controller-launch.intent.json',
        dict(argv=argv, child_argv=controller_child_argv(context.plan), environment=environment, context=context.binding))
    try:
        launch = subprocess.run(argv, capture_output=True, timeout=min(20, context.remaining('installer')))
        protocol.lifetime.write_new(context.directory/'controller-launch.result.json', dict(returncode=launch.returncode,
            stderr=launch.stderr[:4096].decode('utf-8', 'replace'), argv_sha256=contract.sha(argv)))
        core.require(launch.returncode == 0, 'FULL_LOGIN_CONTROLLER_LAUNCH_UNKNOWN')
        limit = min(time.monotonic()+15, context.collect_ns/1e9+120)
        while not (context.directory/'ready.json').exists():
            core.require(time.monotonic() < limit and not (context.directory/'failure.json').exists(),
                'FULL_LOGIN_CONTROLLER_START_UNKNOWN')
            time.sleep(0.02)
    except Exception as error:
        try:
            startup_readback(context)
        except Exception as secondary:
            error.add_note('FULL_LOGIN_STARTUP_READBACK_UNKNOWN:'+type(secondary).__name__)
        raise
    reply = request(context, 'install')
    context.verify_ack(reply)
    self._full_login_install_ack = reply
    return reply


def startup_readback(context):
    result = dict(outcome='UNKNOWN_NO_REPLAY', context=context.binding, unit=context.unit,
        cleanup='UNKNOWN', primary='FULL_LOGIN_CONTROLLER_START_UNKNOWN')
    try:
        failure = context.directory/'failure.json'
        if failure.exists():
            result['failure'] = json.loads(core.read_bound(failure, core.binding(failure), limit=16384))
        properties = ('MainPID', 'ControlPID', 'ExecMainCode', 'ExecMainStatus', 'Result', 'InvocationID', 'ControlGroup')
        actual = subprocess.run(['systemctl', '--user', 'show', context.unit,
            *[argument for name in properties for argument in ('-p', name)]],
            capture_output=True, check=True, timeout=5).stdout.decode()
        state = dict(line.split('=', 1) for line in actual.splitlines())
        result['systemd'] = state
        journal = subprocess.run(['journalctl', '--user', '-u', context.unit, '-n', '30', '--no-pager'],
            capture_output=True, timeout=5)
        result['journal'] = dict(exit=journal.returncode, bounded_text=journal.stdout[-8192:].decode('utf-8', 'replace'),
            stderr=journal.stderr[:4096].decode('utf-8', 'replace'))
        start_path = context.directory/'server-start.intent.json'
        started = json.loads(core.read_bound(start_path, core.binding(start_path), limit=16384))
        core.require(started['context'] == context.binding and started['invocation_id'] == state['InvocationID'] and
            started['argv_sha256'] == contract.sha(controller_child_argv(context.plan)), 'FULL_LOGIN_STARTUP_IDENTITY_CHANGED')
        result['server_start'] = started
        group = state.get('ControlGroup', '')
        group_path = Path('/sys/fs/cgroup')/group.lstrip('/')
        gone = bool(group.startswith('/') and '..' not in Path(group).parts and not group_path.exists())
        result['cgroup_absent'] = gone
        if (state.get('MainPID') == state.get('ControlPID') == '0' and state.get('ExecMainCode') in ('1', '2', '3')
                and gone and not (Path('/proc')/str(started['pid'])).exists()):
            result['cleanup'] = 'OS_PROCESS_GROUP_EXIT_CONFIRMED'
    except Exception as error:
        result['readback_error'] = type(error).__name__
    protocol.lifetime.write_new(context.directory/'startup-readback.json', result)
    return result


def read_observation(self):
    context = FullContext(self.execution_executor)
    ack = getattr(self, '_full_login_install_ack', None)
    if ack is None:
        context.persisted_ack()
    else:
        context.verify_ack(ack)
    reply = request(context, 'observe')
    observed = reply.pop('observation')
    core.require(reply['body']['observation_sha256'] == contract.sha(observed), 'FULL_LOGIN_READER_CHANGED')
    result = dict(observed, full_login_attestation=reply)
    nonce = reply['body']['nonce']
    core.require(nonce not in self._full_login_pending, 'FULL_LOGIN_DUPLICATE_CHALLENGE')
    self._full_login_pending[nonce] = contract.sha(result)
    return result


def terminal_gate(executor):
    result = request(FullContext(executor), 'ready')
    core.require(result['body']['kind'] == 'READY', 'FULL_LOGIN_TERMINAL_CONTROLLER_UNKNOWN')


def close(executor):
    context = FullContext(executor)
    reply = request(context, 'close')
    cleanup = reply['body'].get('cleanup')
    core.require(reply['body'].get('kind') == 'CLOSED' and type(cleanup) is dict and
        cleanup.get('worker_stopped') is True and type(cleanup.get('descriptor')) is dict,
        'FULL_LOGIN_CLEANUP_UNKNOWN')
    descriptor = cleanup['descriptor']
    closed = descriptor.get('closed')
    core.require(type(closed) is list and len(closed) == 2 and
        all(type(number) is int and number >= 0 for number in closed) and len(set(closed)) == 2 and
        descriptor.get('lost_or_reused') == [] and descriptor.get('errors') == [] and
        descriptor.get('loss_observed') is False and descriptor.get('foreign_descriptors_closed') is False,
        'FULL_LOGIN_CLEANUP_UNKNOWN')
    limit = time.monotonic()+10
    while True:
        state = primitives.preflight.unit_state(context.unit)
        if state.get('SubState') == 'exited':
            break
        core.require(time.monotonic() < limit, 'FULL_LOGIN_CONTROLLER_EXIT_UNKNOWN')
        time.sleep(0.02)
    actual = subprocess.run(['systemctl', '--user', 'show', context.unit, '-p', 'ExecMainStatus', '-p', 'Result',
        '-p', 'MainPID', '-p', 'ExecMainCode'], capture_output=True, check=True, timeout=5).stdout.decode()
    values = dict(line.split('=', 1) for line in actual.splitlines())
    core.require(values == dict(ExecMainStatus='0', Result='success', MainPID='0', ExecMainCode='1'),
        'FULL_LOGIN_CONTROLLER_EXIT_UNKNOWN')
    protocol.lifetime.write_new(context.directory/'closed-confirmed.json', dict(reply=reply, systemd=values))
    subprocess.run(['systemctl', '--user', 'stop', context.unit], capture_output=True, check=True, timeout=5)
    return dict(cleanup_confirmed=True, os_exit=0)


def serve(filename):
    from scripts import owner_week_production_backend as backend
    value = json.loads(core.read_bound(filename, core.binding(filename)))
    executor = backend.StageExecutor.from_native_context(value['root'], value['operation'])
    context = FullContext(executor)
    core.require(Path(filename) == context.directory/'request.json', 'FULL_LOGIN_SERVER_REQUEST')
    actual_argv = Path('/proc/self/cmdline').read_bytes().decode().rstrip('\0').split('\0')
    protocol.lifetime.write_new(context.directory/'server-start.intent.json', dict(pid=os.getpid(), context=context.binding,
        starttime=protocol.lifetime.process_start(os.getpid()), invocation_id=os.environ.get('INVOCATION_ID'),
        argv_sha256=contract.sha(actual_argv), uid=os.geteuid(), gid=os.getegid(),
        environment={name: os.environ.get(name) for name in ('HOME', 'PATH', 'XDG_RUNTIME_DIR', 'SSH_AUTH_SOCK')}))
    key = Path(context.request.test_public_key['path']).with_suffix('')
    key_binding = core.binding(key)
    core.require(key.is_relative_to(Path.home()) and key_binding['uid'] == 993 and key_binding['mode'] == 0o600,
        'FULL_LOGIN_TEST_SIGNER_CUSTODY')
    controller = None
    try:
        controller = protocol.FullLifetimeController(context.directory, dict(operation=context.plan['operation'],
            plan_sha256=context.plan['_sha256'], config_sha256=contract.sha(executor.candidate.value['generation']['owner']),
            target=context.plan['paths']['owner_unit'], expires_at=context.plan['forward_expires_at']),
            context.native.successor_root/'owner-package/continuity_transport.py',
            context.native.successor_root/'owner-package/owner.json', collect_ns=context.collect_ns,
            mode='FULL_DISPOSABLE_V4', execution_context=context)
        seen = set()
        acknowledgement = None
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(address(context))
            server.listen(1)
            server.settimeout(1)
            protocol.lifetime.write_new(context.directory/'ready.json', controller.collector)
            while True:
                core.require(time.time() < context.plan['forward_expires_at'], 'FULL_LOGIN_LIFETIME_EXPIRED')
                try:
                    channel, unused = server.accept()
                except socket.timeout:
                    context.current()
                    controller.alive()
                    continue
                with channel:
                    channel.settimeout(10)
                    peer = struct.unpack('3i', channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                    core.require(peer[1] == 993, 'FULL_LOGIN_FOREIGN_CLIENT')
                    incoming = receive(channel)
                    nonce = incoming['nonce']
                    core.require(incoming['context'] == context.binding and len(nonce) == 64 and nonce not in seen,
                        'FULL_LOGIN_REQUEST_REPLAY_OR_SCOPE')
                    seen.add(nonce)
                    context.current()
                    controller.check(controller.read())
                    action = incoming['action']
                    body = dict(schema=SCHEMA, context=context.binding, nonce=nonce, collector=controller.collector,
                        started_ns=time.monotonic_ns(), failure=None)
                    observed = None
                    if action == 'install':
                        controller.run_child('installer', list(context.command.arguments))
                        body.update(kind='INSTALL_ACK')
                    elif action == 'observe':
                        core.require(acknowledgement is not None, 'FULL_LOGIN_INSTALL_ACK_MISSING')
                        observed = controller.run_child('reader', ['/usr/bin/python3', '-I', '-c', derivative.LOGIN_READBACK],
                            input=core.canonical(dict(script=context.command.paths[0], source_sha256=context.command.source_sha256)))
                        controller.verify_readback(context.command, observed)
                        checker = native_acceptance.NativeCommandAcceptance(executor.candidate, context.plan,
                            context.native.scoped_composition()['route'].GRANT_CLEANUP, context.stage_intent,
                            login_source=source_bytes(context.native, context.plan))
                        checker.login = types.MethodType(derivative.BoundLoginAcceptance.login, checker)
                        checker.login_contract = controller
                        checker.verify(context.command, context.command_intent,
                            checker.envelope(context.command, context.command_intent, observed), int(time.time()))
                        controller.check(controller.read())
                        body.update(kind='LIVE_LOGIN_READBACK', observation_sha256=contract.sha(observed),
                            observed_at=observed['observed_at'], sequence=len(controller.sequence),
                            install_ack_sha256=contract.sha(acknowledgement))
                    elif action == 'close':
                        cleanup = controller.close()
                        core.require(cleanup['worker_stopped'] and not cleanup['descriptor']['loss_observed'] and
                            not cleanup['descriptor']['errors'] and controller.failure is None, 'FULL_LOGIN_CLEANUP_UNKNOWN')
                        body.update(kind='CLOSED', cleanup=cleanup)
                    elif action == 'ready':
                        body.update(kind='READY')
                    else:
                        raise core.Rejected('FULL_LOGIN_ACTION')
                    core.require(controller.failure is None and not controller.finalization_errors, 'FULL_LOGIN_LATE_ERROR')
                    body['finished_ns'] = time.monotonic_ns()
                    reply = dict(body=body, signature=protocol.sign(key, body))
                    if action == 'install':
                        acknowledgement = reply
                    if observed is not None:
                        reply['observation'] = observed
                    send(channel, reply)
                    if action == 'close':
                        return
    except BaseException as error:
        if controller is not None:
            controller.refuse(str(error))
        protocol.lifetime.write_new(context.directory/'failure.json', dict(reason=str(error), outcome='UNKNOWN_NO_REPLAY'))
        raise
    finally:
        if controller is not None:
            cleanup = controller.close()
            protocol.lifetime.write_new(context.directory/'controller-cleanup.json', cleanup)


def bind(native):
    core.require(type(native) is primitives.PinnedPrimitives and native.scoped['previous'].origin == 'DISPOSABLE_BASELINE',
        'FULL_LOGIN_DISPOSABLE_ONLY')
    if getattr(native, '_full_login_binding', None) == SCHEMA:
        core.require(native.prepare_login_launcher.__func__ is prepare and native.read_login_observation.__func__ is read_observation
            and native._command_acceptance.__func__ is acceptance, 'FULL_LOGIN_BINDING_CHANGED')
        return
    core.require(native._composition is None, 'FULL_LOGIN_COMPOSITION_ALREADY_BUILT')
    native.prepare_login_launcher = types.MethodType(prepare, native)
    native.read_login_observation = types.MethodType(read_observation, native)
    native._command_acceptance = types.MethodType(acceptance, native)
    native._full_login_binding = SCHEMA
    native._full_login_pending = {}
