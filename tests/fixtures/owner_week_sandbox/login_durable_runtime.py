"""Executable legacy composition counterexample using real login and durable dispatch."""

from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/code')
sys.path.insert(0, '/')
import login_cases as cases
from scripts import owner_week_production_backend as backend


def main():
    assert Path('/.dockerenv').exists() and os.geteuid() == 1000
    assert os.environ.get('FC_LOGIN_SYSTEMD_DISPOSABLE') == 'review-only'
    assert not Path('/dev/kvm').exists() and not os.environ.get('SSH_AUTH_SOCK')
    if sys.argv[1:2] == ['--child']:
        return cases.child(sys.argv[2], Path(sys.argv[3]), sys.argv[4])
    evidence = Path('/evidence/counterexample')
    started = time.monotonic_ns()
    plan, candidate, source, namespace = cases.setup(901, evidence)
    directory = evidence/'controller'
    directory.mkdir(mode=0o700)
    controller = cases.lifetime.LifetimeController(directory, dict(operation=plan['operation'],
        plan_sha256=plan['_sha256'], target=plan['paths']['owner_unit'], config_sha256=namespace['CONFIG_SHA'],
        expires_at=plan['forward_expires_at']), source.parent/'continuity_transport.py', source.parent/'owner.json',
        collect_ns=started, mode='SOURCE_OFFLINE')
    command = cases.primitives.Command('PREPARE_LOGIN_LAUNCHER', 'login-install', 'OWNER',
        'SOURCE_OFFLINE_DERIVED_LOGIN', (), (str(source), str(namespace['locations']()[0])), True,
        cases.core.digest(source.read_bytes()), plan['_sha256'])
    admitted = cases.contract.FrozenDocument.freeze(dict(scope='COUNTEREXAMPLE_NOT_FULL_ADMISSION'))
    stage_intent = dict(operation=plan['operation'], stage=command.stage, plan_sha256=candidate.sha256,
        admission_sha256=admitted.sha256, recorded_at=plan['created_at'])
    checker = cases.adapter.SourceOfflineAcceptance(candidate, plan, 'unused-cleanup', stage_intent,
        login_source=source.read_bytes(), login_contract=controller)
    (evidence/'dispatch').mkdir(mode=0o700)
    dispatch = backend.DurableDispatch(evidence/'dispatch', candidate, admitted, [command],
        acceptance=checker, stage_intent=stage_intent)
    result = dict(scope='REAL_DURABLE_DISPATCH_WITH_PHYSICAL_SOURCE_OFFLINE_LOGIN_NOT_FULL_ADMISSION',
        production_connections=0, production_mutations=0, installer_calls=0, reader_calls=0, sequence=[])
    try:
        def action():
            result['installer_calls'] += 1
            return controller.run_child('installer', [sys.executable, '-I', '-B', '/runner.py', '--child',
                'installer', str(source), 'positive'])
        def readback():
            result['reader_calls'] += 1
            observed = controller.run_child('reader', [sys.executable, '-I', '-B', '/runner.py', '--child',
                'reader', str(source), 'positive'], input=cases.core.canonical(cases.adapter.readback_request(source)))
            return checker.envelope(command, dispatch.inspect()['intents'][0], observed)
        record = dispatch.invoke(0, action, readback, int(time.time()))
        assert record['failure'] is None, record['failure']
        resolution = dispatch.resolve(0, record['readback'], int(time.time()))
        assert resolution['evaluation']['outcome'] == 'APPLIED'
        result['sequence'].append(dict(step='resolve', outcome='APPLIED', persisted=True))
        for step, call in [('inspect', dispatch.inspect)]:
            try:
                call()
                raise AssertionError('EXPECTED_CONSUMED_REFUSAL')
            except RuntimeError as error:
                assert 'UNKNOWN_OR_CONSUMED_NO_REPLAY' in str(error)
                result['sequence'].append(dict(step=step, refusal=str(error)))
        executor = object.__new__(backend.StageExecutor)
        executor.native = object.__new__(cases.primitives.PinnedPrimitives)
        try:
            executor.accept_command_stage(dispatch)
            raise AssertionError('EXPECTED_EXACT_TYPE_REFUSAL')
        except cases.core.Rejected as error:
            assert str(error) == 'STAGE_NATIVE_PROOF_REQUIRED'
            result['sequence'].append(dict(step='accept_command_stage', refusal=str(error)))
        result['sequence'].append(dict(step='collect_boundary', outcome='NOT_REACHED_FIRST_REFUSAL_PRESERVED'))
        result['first_refusal'] = result['sequence'][1]['refusal']
    finally:
        result['cleanup'] = controller.close()
        cases.lifetime.write_new(evidence/'result.json', result)
        for unit in (plan['paths']['owner_unit'], namespace['LAUNCHER_UNIT']):
            subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
