"""Real v4 process/protocol/ledger test; full admission is explicitly a source fixture."""

import copy
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, '/code')
sys.path.insert(0, '/')
import login_cases as cases
from scripts import owner_week_full_login as full
from scripts import owner_week_production_backend as backend


def stage_prefix(executor, plan, command, admitted):
    catalog = backend.transition.resource_catalog(executor.candidate.value['generation'])
    commands, checkers = {}, {}
    position = backend.adapter.STAGES.index(full.STAGE)
    executor.store.reserve_operation_id(plan['operation'], executor.candidate.sha256, admitted.sha256)
    for index, stage in enumerate(backend.adapter.STAGES[:position+1]):
        expected = {identity: spec for identity, spec in catalog.items() if spec['stage'] == stage}
        runtime = {identity: 'source-fixture.service' for identity, spec in expected.items() if spec['category'] == 'ports'}
        intent = dict(operation=plan['operation'], stage=stage, plan_sha256=executor.candidate.sha256,
            admission_sha256=admitted.sha256, ledger_id=admitted.sha256, recorded_at=plan['created_at'],
            sequence=index*10+1, preserve_sha256=cases.contract.sha({}), runtime_units=runtime,
            resource_expectations=expected)
        executor.store.persist_intent(intent)
        if stage == full.STAGE:
            commands[stage] = [command]
            return intent, commands, checkers
        fixture = cases.primitives.Command(stage, 'source-fixture', 'OWNER', 'SOURCE_FIXTURE_ONLY', (), (),
            stage not in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT', 'VERIFY_NEW_ROUTE'), '0'*64, plan['_sha256'])
        commands[stage] = [fixture]
        checker = full.native_acceptance.NativeCommandAcceptance(executor.candidate, plan, 'source-fixture', intent)
        resources = {identity: dict(runtime=dict(unit=runtime.get(identity)), fixture_only=True) for identity in expected}
        checker.verify = lambda command, intent, evidence, now, resources=resources: dict(resources=resources)
        checkers[stage] = checker
        directory = executor.root/(str(index).zfill(2)+'-dispatch')
        directory.mkdir(mode=0o700)
        dispatch = backend.DurableDispatch(directory, executor.candidate, admitted, [fixture], acceptance=checker, stage_intent=intent)
        recorded = dispatch.invoke(0, lambda: None, lambda: dict(observation=dict(observed_at=plan['created_at'])), plan['created_at'])
        dispatch.resolve(0, recorded['readback'], plan['created_at'])
        state = dispatch.inspect()
        terminal = dict(operation=plan['operation'], stage=stage, plan_sha256=executor.candidate.sha256,
            admission_sha256=admitted.sha256, ledger_id=admitted.sha256, intent=intent, intent_sha256=cases.contract.sha(intent),
            outcome='APPLIED', independent_readback=True, effect_sequence=intent['sequence']+1,
            terminal_sequence=intent['sequence']+2, effect_at=plan['created_at'], terminal_at=plan['created_at'],
            observed_at=plan['created_at'], resources=resources, command_context=dispatch.context(),
            command_chain_sha256=cases.contract.sha(state), command_resolution_counts=[1])
        terminal['terminal_sha256'] = cases.contract.sha(terminal)
        terminal['read_at'] = plan['created_at']
        executor.store.persist_terminal(terminal)


def main():
    assert Path('/.dockerenv').exists() and os.geteuid() == 1000
    assert os.environ.get('FC_LOGIN_SYSTEMD_DISPOSABLE') == 'review-only'
    assert not Path('/dev/kvm').exists() and not os.environ.get('SSH_AUTH_SOCK')
    if sys.argv[1:2] == ['--child']:
        return cases.child(sys.argv[2], Path(sys.argv[3]), sys.argv[4])
    evidence = Path('/evidence/full-durable')
    fault = os.environ.get('FC_FULL_LOGIN_FAULT', 'positive')
    started = time.monotonic_ns()
    plan, candidate, source, namespace = cases.setup(902, evidence)
    candidate = cases.contract.FrozenDocument.freeze(dict(candidate.value, cleanup=dict(preserve={})))
    plan['r1']['candidate_sha256'] = candidate.sha256
    raw = cases.core.canonical({key: value for key, value in plan.items() if key != '_sha256'})
    Path(plan['local']['root'], 'plan.json').write_bytes(raw)
    plan['_sha256'] = cases.core.digest(raw)
    Path(plan['local']['root'], 'plan.sha256').write_text(plan['_sha256']+'\n')
    native = object.__new__(cases.primitives.PinnedPrimitives)
    native.scoped = dict(candidate=candidate)
    native.login_source = Path('/frozen.py')
    native.tools = Path('/unused-source-fixture-tools')
    native.predecessor_root = Path('/unused-source-fixture-predecessor')
    native._full_login_pending = {}
    source.chmod(0o600)
    source.write_bytes(full.source_bytes(native, plan))
    source.chmod(0o400)
    directory = evidence/'controller'
    directory.mkdir(mode=0o700)
    context = object.__new__(full.FullContext)
    context.native = native
    context.plan = plan
    context.collect_ns = started
    context.current = lambda: cases.core.require(time.monotonic_ns()-started < 120_000_000_000, 'FIXTURE_ORIGINAL_CLOCK')
    context.switched = lambda: False
    context.remaining = lambda role: (started+120_000_000_000-time.monotonic_ns())/1e9
    context.controller_scope = lambda bound, collected: cases.core.require(collected == started and
        bound['plan_sha256'] == plan['_sha256'], 'FIXTURE_CONTROLLER_SCOPE')
    context.check_history = lambda: None
    context.binding = dict(schema=full.SCHEMA, scope='SOURCE_FIXTURE_NOT_FULL_ADMISSION',
        operation=plan['operation'], native_plan_sha256=plan['_sha256'], collect_ns=started)
    key = evidence/'test-key'
    subprocess.run(['ssh-keygen', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True, capture_output=True)
    context.public = key.with_suffix('.pub').read_bytes()
    command = cases.primitives.Command(full.STAGE, 'login-install', 'OWNER', 'FULL_DISPOSABLE_LOGIN_V4', (),
        (str(source), str(namespace['locations']()[0])), True, cases.core.digest(source.read_bytes()), plan['_sha256'])
    admitted = cases.contract.FrozenDocument.freeze(dict(scope='SOURCE_FIXTURE_NOT_FULL_ADMISSION',
        admitted_at=plan['created_at'], expires_at=plan['created_at']+120))
    executor = backend.StageExecutor(native, candidate,
        SimpleNamespace(origin='SOURCE_FIXTURE', descriptor=cases.contract.FrozenDocument.freeze({})), {}, admitted, evidence/'executor')
    context.executor = executor
    executor.root.mkdir(mode=0o700)
    context.command_directory = executor.root/'07-dispatch'
    context.command_directory.mkdir(mode=0o700, parents=True)
    stage_intent, commands, checkers = stage_prefix(executor, plan, command, admitted)
    context.stage_intent, context.command = stage_intent, command
    def fixture_context(self, executor, selected=None, intent=None, **options):
        self.__dict__.update(context.__dict__)
        self.command_intent = full.canonical(intent) if intent is not None else getattr(context, 'command_intent', None)
    full.FullContext.__init__ = fixture_context
    checker = full.FullLoginAcceptance(candidate, plan, 'unused-cleanup', stage_intent,
        login_source=source.read_bytes(), full_context=context)
    checkers[full.STAGE] = checker
    native.commands = lambda selected: commands
    native.command_acceptance = lambda selected: checkers[selected['stage']]
    native._full_login_binding = full.SCHEMA
    dispatch = backend.DurableDispatch(context.command_directory, candidate, admitted, [command],
        acceptance=checker, stage_intent=stage_intent)
    controller = full.protocol.FullLifetimeController(directory, dict(operation=plan['operation'],
        plan_sha256=plan['_sha256'], target=plan['paths']['owner_unit'], config_sha256=namespace['CONFIG_SHA'],
        expires_at=plan['forward_expires_at']), source.parent/'continuity_transport.py', source.parent/'owner.json',
        collect_ns=started, mode='FULL_DISPOSABLE_V4', execution_context=context)
    original_request = full.request
    def source_fixture_ready(selected, action):
        assert action == 'ready' and selected.binding == context.binding
        controller.check(controller.read())
        return dict(body=dict(kind='READY', collector=controller.collector))
    full.request = source_fixture_ready
    result = dict(scope='PHYSICAL_FULL_PROTOCOL_AND_DURABLE_DISPATCH_WITH_SOURCE_ADMISSION_FIXTURE',
        full_admission_qualified=False, production_connections=0, production_mutations=0, installer_calls=0,
        reader_calls=0, sequence=[], case=fault)
    try:
        def action():
            result['installer_calls'] += 1
            before = time.monotonic_ns()
            controller.run_child('installer', [sys.executable, '-I', '-B', '/runner.py', '--child',
                'installer', str(source), fault if fault in ('partial', 'lost-ack') else 'positive'])
            if fault == 'controller-death-after-effect':
                cases.lifetime.write_new(evidence/'before-controller-sigkill.json', dict(
                    controller=controller.collector, last_child=controller.last_child_result,
                    sequence=controller.sequence, command_intent=dispatch.inspect()['intents'][0]))
                os.kill(os.getpid(), signal.SIGKILL)
            body = dict(context=context.binding, kind='INSTALL_ACK', failure=None, collector=controller.collector,
                started_ns=before, finished_ns=time.monotonic_ns())
            context.acknowledgement = dict(body=body, signature=full.protocol.sign(key, body))
            if fault == 'late-publication-error':
                cases.lifetime.write_new(directory/'reader-5.result.json', dict(injected_collision=True))
            return context.acknowledgement
        def readback():
            result['reader_calls'] += 1
            before = time.monotonic_ns()
            observed = controller.run_child('reader', [sys.executable, '-I', '-B', '/runner.py', '--child',
                'reader', str(source), 'positive'], input=cases.core.canonical(cases.adapter.readback_request(source)))
            controller.verify_readback(command, observed)
            body = dict(schema=full.SCHEMA, context=context.binding, kind='LIVE_LOGIN_READBACK',
                collector=controller.collector, install_ack_sha256=cases.contract.sha(context.acknowledgement),
                observation_sha256=cases.contract.sha(observed), observed_at=observed['observed_at'],
                started_ns=before, finished_ns=time.monotonic_ns(), sequence=len(controller.sequence), nonce=secrets.token_hex(32))
            observed['full_login_attestation'] = dict(body=body, signature=full.protocol.sign(key, body))
            native._full_login_pending[body['nonce']] = cases.contract.sha(observed)
            context.command_intent = dispatch.inspect()['intents'][0]
            return checker.envelope(command, context.command_intent, observed)
        record = dispatch.invoke(0, action, readback, int(time.time()))
        if fault in ('partial', 'lost-ack', 'late-publication-error'):
            assert record['failure'] is not None
            result['first_refusal'] = record['failure']
            if record['readback'] is None:
                resolution = dispatch.resolve(0, None, int(time.time()))
                assert resolution['evaluation'] == dict(outcome='UNKNOWN', facts=None, reason='COMMAND_READBACK_MISSING')
            else:
                try:
                    dispatch.resolve(0, record['readback'], int(time.time()))
                    raise AssertionError('FAILED_LIVE_PROOF_ACCEPTED')
                except full.LiveProofUnavailable:
                    pass
            assert dispatch.recovery()['substantive_acceptance'] is False
            assert result['installer_calls'] == 1
            assert len(executor.store.inspect_operation(plan['operation'])['effective_terminals']) == 7
            result['sequence'].append('UNKNOWN_NO_STAGE_OR_EFFECT_REPLAY')
            return
        assert record['failure'] is None, record['failure']
        resolution = dispatch.resolve(0, record['readback'], int(time.time()))
        assert resolution['evaluation']['outcome'] == 'APPLIED', resolution['evaluation']
        state = dispatch.inspect()
        for unused in range(3):
            assert dispatch.inspect() == state
        assert result['installer_calls'] == result['reader_calls'] == 1
        result['sequence'].append('RESOLVE_INSPECT_3_STABLE_NO_CHILD_REPLAY')
        if fault != 'positive':
            before_history = dispatch.inspect()
            if fault == 'descriptor-loss':
                os.close(controller.descriptor)
            elif fault == 'owner-death':
                subprocess.run(['systemctl', '--user', 'stop', plan['paths']['owner_unit']], check=True)
            elif fault in ('config-change', 'source-change'):
                changed = source.parent/('owner.json' if fault == 'config-change' else 'continuity_transport.py')
                changed.chmod(0o600)
                changed.write_bytes(changed.read_bytes()+b'\n')
                changed.chmod(0o400)
            elif fault == 'unit-change':
                dropins = Path.home()/'.config/systemd/user'/(plan['paths']['owner_unit']+'.d')
                dropins.mkdir(parents=True, mode=0o700)
                (dropins/'changed.conf').write_text('[Service]\nRestart=always\n')
                subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True, capture_output=True)
            elif fault == 'controller-close':
                controller.close()
            else:
                raise AssertionError('UNKNOWN_FAULT')
            assert dispatch.inspect() == before_history
            native.read_command_batch = lambda requests: [readback() for request in requests]
            try:
                executor.accept_command_stage(dispatch)
                raise AssertionError('LOST_LIFETIME_ACCEPTED_STAGE')
            except (RuntimeError, ValueError, OSError) as error:
                result['first_refusal'] = str(error)
            assert dispatch.inspect() == before_history
            assert len(executor.store.inspect_operation(plan['operation'])['effective_terminals']) == 7
            assert result['installer_calls'] == 1
            result['sequence'].append('HISTORY_STABLE_FRESH_STAGE_BLOCKED_NO_REPLAY')
            return
        second = readback()
        assert second['observation']['full_login_attestation']['body']['nonce'] != record['readback']['observation']['full_login_attestation']['body']['nonce']
        assert dispatch.resolve(0, second, int(time.time()))['evaluation']['outcome'] == 'APPLIED'
        assert result['installer_calls'] == 1 and result['reader_calls'] == 2
        result['sequence'].append('FRESH_READER_NEW_NONCE_SEQUENCE_APPLIED')
        before_replay = dispatch.inspect()
        try:
            dispatch.resolve(0, second, int(time.time()))
            raise AssertionError('REPLAYED_FRESH_PROOF_ACCEPTED')
        except full.LiveProofUnavailable as error:
            assert 'FULL_LOGIN_FRESH_CHALLENGE_REQUIRED' in str(error)
        assert dispatch.inspect() == before_replay
        forged = copy.deepcopy(second)
        forged['observation']['full_login_attestation']['body']['nonce'] = '0'*64
        rejected = dispatch.evaluate(0, context.command_intent, forged, int(time.time()), historical=True)
        assert rejected['outcome'] == 'UNKNOWN' and 'FULL_LOGIN_SIGNATURE_NOT_VERIFIED' in rejected['reason']
        result['sequence'].append('REPLAY_AND_FORGED_HISTORY_REJECTED')
        native.read_command_batch = lambda requests: [readback() for request in requests]
        original_gate = full.terminal_gate
        full.terminal_gate = lambda selected: controller.check(controller.read())
        try:
            accepted = executor.accept_command_stage(dispatch)
            assert accepted['phase'] == 'STAGE_APPLIED'
            count = result['reader_calls']
            assert executor.accept_command_stage(dispatch)['phase'] == 'STAGE_ALREADY_APPLIED'
            assert result['reader_calls'] == count and result['installer_calls'] == 1
        finally:
            full.terminal_gate = original_gate
        result['sequence'].append('ACTUAL_STAGE_ACCEPTANCE_AND_IDEMPOTENT_TERMINAL')
        parent = dict(owner={}, route={}, grants={}, RU=dict(files={}, units={}, occupied={
            category: [] for category in ('ports', 'units', 'sockets', 'directories')}), NL_inventory={})
        parent['NL_inventory'] = {node: dict(occupied=copy.deepcopy(parent['RU']['occupied'])) for node in ('NL1', 'NL2')}
        native.verify_sources = lambda: None
        previous_boundary = cases.primitives.preflight.observe_boundary
        cases.primitives.preflight.observe_boundary = lambda *arguments, **keywords: parent
        try:
            native.read_command_batch = lambda requests: [readback() if request['command'].stage == full.STAGE else
                dict(observation=dict(observed_at=int(time.time()))) for request in requests]
            boundary = executor.collect_boundary('SWITCH_CONSUMERS')
            assert full.STAGE in boundary['native_resource_readbacks'] and result['installer_calls'] == 1
            assert executor.store.inspect_operation(plan['operation'])['effective_terminals'][-1] == accepted['terminal']
        finally:
            cases.primitives.preflight.observe_boundary = previous_boundary
        result['sequence'].append('ACTUAL_NEXT_COLLECT_BOUNDARY_FRESH_LOGIN_NO_INSTALLER')
        result['cleanup'] = controller.close()
        assert result['cleanup']['worker_stopped'] and not result['cleanup']['descriptor']['loss_observed']
        state = dispatch.inspect()
        assert state['effective'] == ['APPLIED']
        restored_checker = full.FullLoginAcceptance(candidate, plan, 'unused-cleanup', stage_intent,
            login_source=source.read_bytes(), full_context=context)
        restored = backend.DurableDispatch(context.command_directory, candidate, admitted, [command],
            acceptance=restored_checker, stage_intent=stage_intent)
        assert restored.inspect() == state
        result['sequence'].append('HISTORY_SURVIVES_CLOSE_AND_DISPATCH_RECONSTRUCTION')
        try:
            readback()
            raise AssertionError('DEAD_CONTROLLER_ACCEPTED')
        except RuntimeError as error:
            result['fresh_after_close_refused'] = str(error)
        assert dispatch.inspect() == state
    finally:
        full.request = original_request
        result['cleanup'] = controller.close()
        cases.lifetime.write_new(evidence/'result.json', result)
        for unit in (plan['paths']['owner_unit'], namespace['LAUNCHER_UNIT']):
            subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
