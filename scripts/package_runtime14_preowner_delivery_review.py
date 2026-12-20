"""Seal the specific qualified mixed-runtime review; never deploy or relabel history."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tarfile

from runtime14_preacquire_verifier import BASELINE, CANDIDATE, SERIALIZER, canonical, digest
from package_runtime14_preowner_review import archive_read

PREVIOUS = 'f46e9693ef4761db97d383bd117b1f4f77ae57ce6121b9ef72bdc23605c91b6c'
SOURCES = ('runtime14_preowner_recovery.py', 'runtime14_preowner_delivery.py',
    'runtime14_preowner_observe.py', 'runtime14_preacquire_verifier.py')
CASES = dict(direct='qualified-direct', after_recover='qualified-after-recover', A='qualified-A', B='qualified-B',
    C='retained-unit-v5-C', restore='retained-unit-v5-restore', stale='qualified-stale', timeout='qualified-timeout',
    owner='qualified-A-owner', partial='qualified-A-partial', transaction='qualified-A-transaction')
POSITIVE = {'direct', 'after_recover', 'A', 'B', 'C', 'restore'}


def prepare(previous, evidence, output):
    previous, evidence, output = Path(previous), Path(evidence), Path(output)
    assert digest((previous / 'assessment.json').read_bytes()) == PREVIOUS
    repo = Path(__file__).resolve().parents[1]
    files = {'recovery/' + name: (repo / 'scripts' / name).read_bytes() for name in SOURCES}
    receipts, capsules = {}, set()
    for case, folder_name in CASES.items():
        folder = evidence / folder_name
        assert json.loads((folder / 'exit.json').read_bytes())['exit'] == 0
        manifest_raw = (folder / 'inputs.json').read_bytes()
        manifest = json.loads(manifest_raw)
        for name in SOURCES:
            assert manifest['lab/' + name] == digest(files['recovery/' + name])
        capsule_sha = digest(manifest_raw)
        capsules.add(capsule_sha)
        outcome_name = 'closure-useful-result.json' if case in POSITIVE else 'delivery-refusal.json'
        outcome = json.loads(archive_read(folder, outcome_name))
        if case in POSITIVE:
            assert outcome['result'] == 'PASS' and outcome['current_crl'] > outcome['previous_crl']
            assert outcome['registration_preserved'] and outcome['directory_timer_restore']
        else:
            assert outcome['result'] == 'UNKNOWN_NO_REPLAY' and not outcome['terminal_written']
            assert outcome['renewal_hold_retained'] and outcome['next_issuance'] == 'NOT_RUN'
        names = ['activation-intent.json', 'activation-child-argv.json', 'activation-effective-unit.json',
            'activation-restored.json', 'preowner-closure-argv.json', 'preowner-closure-result.json',
            'closure-operator-argv.json', outcome_name]
        if case in ('A', 'B', 'C', 'restore'):
            action = 'C' if case == 'restore' else case
            names += ['preowner-reconcile-' + action + '-argv.json', 'preowner-reconcile-' + action + '-result.json',
                'reconcile-' + action + '-operator-argv.json', 'reconciliation-result.json']
            result = json.loads(archive_read(folder, 'reconciliation-result.json'))
            assert result['original_intent_preserved'] and result['result']['credential_effects'] == 0
            assert result['result']['terminal_rewritten'] == (action == 'A')
            assert result['result']['receipt_written'] == (action != 'C')
        if case in ('C', 'restore'):
            names += ['owned-restore-argv.json', 'owned-restore-result.json']
            result = json.loads(archive_read(folder, 'owned-restore-result.json'))
            assert result['result'] == 'OWN_DIRECTORY_RESTORED' and result['credential_effects'] == 0
            assert result['before']['ActiveState'] == ('inactive' if case == 'restore' else 'active')
        for name in names:
            files['qualification/' + case + '/' + name] = archive_read(folder, name)
        receipts[case] = dict(outcome_sha256=digest(canonical(outcome)), capsule_manifest_sha256=capsule_sha,
            physical_result='USEFUL_TIMER_ISSUANCE' if case in POSITIVE else 'REFUSAL_UNKNOWN_NO_REPLAY')
    assert len(capsules) == 1, 'FINAL_COMPOSITION_CHANGED'
    assert '57 passed' in (evidence / 'source-final.log').read_text()
    installation = evidence / 'install-v3-install'
    assert json.loads((installation / 'exit.json').read_bytes())['exit'] == 0
    installed_manifest = json.loads((installation / 'inputs.json').read_bytes())
    installer_name = 'runtime14_preacquire_activation.py'
    files['recovery/' + installer_name] = (repo / 'scripts' / installer_name).read_bytes()
    for name in (*SOURCES, installer_name):
        assert installed_manifest['lab/' + name] == digest(files['recovery/' + name])
    for name in ('final-activation-command.json', 'final-activation-plan.json', 'final-activation-result.json',
                 'final-activation-independent.json', 'final-activation-refusals.json', 'closure-useful-result.json'):
        files['qualification/install/' + name] = archive_read(installation, name)
    installed = json.loads(files['qualification/install/final-activation-result.json'])
    independent = json.loads(files['qualification/install/final-activation-independent.json'])
    useful = json.loads(files['qualification/install/closure-useful-result.json'])
    assert installed['exit'] == 0 and json.loads(installed['stdout'])['result'] == 'RU_ONLY_ACTIVATED_OWN_TIMERS_RESTORED'
    assert all(value['ActiveState'] == 'active' for value in independent['timers'].values())
    assert useful['result'] == 'PASS' and useful['registration_preserved'] and useful['current_crl'] > useful['previous_crl']
    receipts['installation'] = dict(outcome_sha256=digest(canonical(installed)),
        capsule_manifest_sha256=digest((installation / 'inputs.json').read_bytes()),
        physical_result='EXACT_INSTALL_CLI_OWN_ACTIVE_TIMER_RESTORE_AND_USEFUL_TIMER_ISSUANCE')
    release_folder = evidence / 'release-v1-release'
    assert json.loads((release_folder / 'exit.json').read_bytes())['exit'] == 0
    release_name = 'runtime14_preowner_hold_restore.py'
    files['recovery/' + release_name] = (repo / 'scripts' / release_name).read_bytes()
    release_manifest = json.loads((release_folder / 'inputs.json').read_bytes())
    for name in (*SOURCES, release_name):
        assert release_manifest['lab/' + name] == digest(files['recovery/' + name])
    for name in ('renewal-release-argv.json', 'renewal-release-result.json', 'renewal-release-replay.json',
                 'owned-restore-result.json', 'reconciliation-result.json', 'closure-useful-result.json'):
        files['qualification/release/' + name] = archive_read(release_folder, name)
    released = json.loads(files['qualification/release/renewal-release-result.json'])
    useful = json.loads(files['qualification/release/closure-useful-result.json'])
    assert released['result'] == 'OWN_RENEWAL_PRESTATE_RESTORED' and released['after']['ActiveState'] == 'active'
    assert released['closure_replayed'] is False and released['direct_credential_calls'] == 0
    assert useful['result'] == 'PASS' and useful['registration_preserved'] and useful['current_crl'] > useful['previous_crl']
    receipts['renewal_release'] = dict(outcome_sha256=digest(canonical(released)),
        capsule_manifest_sha256=digest((release_folder / 'inputs.json').read_bytes()),
        physical_result='OWN_ACTIVE_RENEWAL_RESTORED_NO_REPLAY_THEN_DISTINCT_TIMER_ISSUANCE')
    for path in (previous / 'candidate').rglob('*'):
        if path.is_file():
            files['candidate/' + str(path.relative_to(previous / 'candidate'))] = path.read_bytes()
    helper_sha = digest(files['recovery/runtime14_preowner_recovery.py'])
    runtime = '/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270'
    recovery = '/var/lib/fc-profile-control/preowner-closure-' + helper_sha[:16]
    python = '/opt/apps/family_connect/friends-access/venv/bin/python'
    serializer = '/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py'
    child = [python, '-E', '-s', '-B', recovery + '/runtime14_preowner_recovery.py', '--runtime', runtime + '/renewal',
        '--config', runtime + '/controller-fleet.json', '--scope', '{fresh_root_scope}', '--scope-sha256', '{fresh_scope_sha256}']
    from runtime14_preowner_recovery import SERIALIZER_WRAPPER
    serialized = [python, '-I', '-c', SERIALIZER_WRAPPER, serializer, SERIALIZER]
    commands = dict(schema=1, placeholders='Must be bound by a new <=30s root-custodied admission; never use fixture scopes',
        close_child=child, serialized_prefix=serialized,
        reconcile={action: [*child, '--reconcile', action, '--original-intent-sha256', '{original_intent_sha256}']
            for action in ('A', 'B', 'C')},
        history=[*child, '--read-terminal'],
        own_restore=[*child, '--restore-directory', '--original-intent-sha256', '{original_intent_sha256}'],
        renewal_release=[python, '-E', '-s', '-B', recovery + '/' + release_name,
            '--runtime', runtime + '/renewal', '--config', runtime + '/controller-fleet.json',
            '--scope', '{fresh_C_scope_path}', '--scope-sha256', '{fresh_C_scope_sha256}',
            '--original-intent-sha256', '{original_intent_sha256}'],
        operator_delivery=['{operator_python}', '{sealed_package}/recovery/runtime14_preowner_delivery.py',
            '--adapter-context', '{accepted_NEW_context}', '--adapter-context-sha256', '{accepted_context_sha256}',
            '--scope', '{same_scope_bytes}', '--scope-sha256', '{fresh_scope_sha256}', '--evidence', '{new_private_evidence}'],
        transient=['systemd-run', '--unit={own_wrapper_unit}', '--remain-after-exit', '--service-type=exec',
            '--property=StandardOutput=file:{own_stdout}', '--property=StandardError=file:{own_stderr}',
            '{verified_existing_hardening_and_transport_properties}', '{serialized_prefix}', '{child}'],
        no_pipe=True, no_wait=True, exit_authority='Actual systemd ExecMainCode/Status, MainPID, InvocationID and cgroup; not launcher exit',
        install_targets={runtime: 'candidate/renewal plus the two candidate configs; root-owned versioned directory, must be absent',
            '/etc/systemd/system/family-connect-credential-renewal.service.d/zzzzzzz-runtime14-preacquire.conf':
                'candidate/review-only-renewal.conf; owned drop-in must be absent',
            recovery: 'recovery/*.py, exact hashes, root-owned mode0600 inside mode0700 directory'},
        admission='Fresh baseline strict/material/terminal proof, source/config preimages, full unit/serializer/SSH chain; own timer prestate and native locks',
        activation=[python, '-E', '-s', '-B', recovery + '/' + installer_name,
            '--plan', '{fresh_root_owned_activation_plan}', '--plan-sha256', '{fresh_activation_plan_sha256}',
            '--payload', '{sealed_root_owned_candidate_payload}'],
        uncertain='Read original intent/transaction/native receipt and own wrapper state. A/B/C require new admission. Never replay closure or reinstall over uncertainty',
        rollback='No automatic old-runtime fallback; no old ExecStart over an incomplete candidate operation')
    files['commands.json'] = canonical(commands)
    assessment = dict(schema=1, status='READY_TO_APPLY', production_apply=False, production_acceptance=False,
        previous_assessment_sha256=PREVIOUS, candidate_sha256=CANDIDATE, baseline_sha256=BASELINE,
        serializer_sha256=SERIALIZER, qualification=receipts, capsule_manifest_sha256=next(iter(capsules)),
        sources={name: digest(files['recovery/' + name]) for name in (*SOURCES, installer_name, release_name)},
        deployment_scope='RU only: candidate versioned directory/two configs/one owned drop-in plus separate recovery helpers; NL no installation',
        mandatory_fresh_admission=True, operator_scope_seconds=30, owner_lifetime_changed=False,
        preservation=['user DB/registrations', 'authority/trust/keys/grants/floors', 'before/first_cause', 'original intents',
            'baseline NL/runtime/pins', 'prior UNKNOWN/NO_GO'],
        differences=['systemd255/Python3.12 fixture versus observed RU systemd259; typed stop-property interface checked read-only on RU',
            'one isolated container with separate state roots and real loopback SSH, not three physical hosts',
            'test identities and explicit keys; production OWNER/agent custody is not copied into fixture',
            'test publisher and idle HTTP; native validators/signers/material receipts are real disposable operations'],
        forbidden=['production apply in this block', 'old consumed operation replay', 'scheduled reconciliation',
            'CA/trust/DB rollback', 'R2/KVM3/natural-run acceptance'],
        files={name: digest(raw) for name, raw in files.items()})
    files['assessment.json'] = canonical(assessment)
    output.mkdir(mode=0o700)
    for name, raw in files.items():
        path = output / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    for directory in sorted([output, *(path for path in output.rglob('*') if path.is_dir())], key=lambda path: len(path.parts), reverse=True):
        descriptor = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    return dict(status=assessment['status'], assessment_sha256=digest(files['assessment.json']), files=len(files))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.previous, args.evidence, args.output), sort_keys=True))
