"""Seal a separate NO_GO review; never relabel an earlier assessment or install files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tarfile

from runtime14_preacquire_verifier import BASELINE, CANDIDATE, SERIALIZER, canonical, digest

OLD_ASSESSMENT = '2bb2eeeabca3237ca06f95874f6daf5b2b18d091f0697f421da9c5aefbcebcc9'
CASES = ('closure-direct', 'closure-after-recover', 'closure-restore-failure', 'closure-native-reader-refusal')


def archive_read(folder, name):
    retention = json.loads((folder / 'retention.json').read_bytes())
    path = folder / 'lab.tar'
    with path.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == retention['archives']['lab.tar']['sha256']
    with tarfile.open(path) as archive:
        raw = archive.extractfile('lab/evidence/' + name).read()
    assert digest(raw) == retention['archives']['lab.tar']['members']['lab/evidence/' + name]['sha256']
    return raw


def prepare(previous, evidence, output):
    previous, evidence, output = Path(previous), Path(evidence), Path(output)
    assert digest((previous / 'assessment.json').read_bytes()) == OLD_ASSESSMENT
    repo = Path(__file__).resolve().parents[1]
    files = {}
    sources = ['runtime14_preowner_recovery.py', 'runtime14_preowner_observe.py', 'runtime14_preacquire_verifier.py']
    for name in sources:
        files['recovery/' + name] = (repo / 'scripts' / name).read_bytes()
    receipts, manifests = {}, set()
    for case in CASES:
        folder = evidence / ('qualified-' + case)
        assert json.loads((folder / 'exit.json').read_bytes())['exit'] == 0
        manifest_raw = (folder / 'inputs.json').read_bytes()
        manifest = json.loads(manifest_raw)
        for name in sources:
            assert manifest['lab/' + name] == digest(files['recovery/' + name])
        manifests.add(digest(manifest_raw))
        names = ['preowner-closure-argv.json', 'preowner-closure-result.json', 'activation-intent.json',
                 'activation-child-argv.json', 'activation-effective-unit.json', 'activation-restored.json']
        outcome = ('native-reader-blocker.json' if case == 'closure-native-reader-refusal' else
                   'closure-restore-unknown.json' if case == 'closure-restore-failure' else 'closure-useful-result.json')
        for name in [*names, outcome]:
            files['qualification/' + case + '/' + name] = archive_read(folder, name)
        result = json.loads(files['qualification/' + case + '/' + outcome])
        if case in ('closure-direct', 'closure-after-recover'):
            assert result['result'] == 'PASS' and result['registration_preserved'] and result['directory_timer_restore']
            assert result['current_crl'] > result['previous_crl']
        elif case == 'closure-restore-failure':
            assert result['result'] == 'UNKNOWN_RESTORE_NO_NEXT_EFFECT' and result['next_issuance'] == 'NOT_RUN'
        else:
            assert result['result'] == 'NO_GO' and result['first_remote_cause'] == 'RPC_SCHEMA'
        receipts[case] = dict(outcome_sha256=digest(canonical(result)), capsule_manifest_sha256=digest(manifest_raw))
    assert len(manifests) == 1
    for path in (previous / 'payload').rglob('*'):
        if path.is_file():
            files['candidate/' + str(path.relative_to(previous / 'payload'))] = path.read_bytes()
    helper_hash = digest(files['recovery/runtime14_preowner_recovery.py'])
    assessment = dict(schema=1, status='NO_GO', production_apply=False, previous_assessment_sha256=OLD_ASSESSMENT,
        candidate_sha256=CANDIDATE, baseline_sha256=BASELINE, serializer_sha256=SERIALIZER,
        qualification=receipts, capsule_manifest_sha256=next(iter(manifests)),
        blocker=dict(code='BASELINE_RPC_HAS_NO_PREOWNER_ARTIFACT_OBSERVATION', first_remote_cause='RPC_SCHEMA',
            boundary='fresh independent NL observation while RU coordinator/native locks are held',
            missing='qualified operator NEW-adapter evidence delivery; no new NL RPC or credential transfer',
            actual='real pinned SSH to unchanged baseline node.py rejected; closure stays ACQUIRING, no replay'),
        target_recovery_directory='/var/lib/fc-profile-control/preowner-closure-' + helper_hash[:16],
        target_candidate_directory='/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270',
        new_file_preimages='MUST_BE_ABSENT_AT_FRESH_ADMISSION_NOT_ASSERTED_BY_THIS_OFFLINE_PACKAGE',
        effects=['existing candidate RU-only versioned files/two configs/one owned drop-in',
                 'separately versioned recovery/verifier/reader bytes on RU; no NL installation',
                 'owned transient serialized recovery: own intent, terminal, observation diagnostic, native receipt only'],
        preserved=['candidate runtime bytes', 'NL runtime/config/dispatch', 'authority/trust/keys/grants/floors',
                   'user database', 'original before/first_cause', 'directory definition and OWNER lifetime'],
        admission='NOT_ADMITTED: fresh source/config/unit/target/material/terminal proofs and approved observer transport required',
        commands='qualification/* contains actually executed argv/effective units; /lab paths are fixture bindings, not production argv',
        rollback='NO automatic rollback. Old ExecStart only after independent proof of no incomplete candidate operation/effects',
        unknown='retain renewal hold; read original intent/terminal/receipt and wrapper exit; never rerun closure',
        cleanup='only completed owned fixture resources after archive/reference checks; all uncertain originals retained',
        files={name: digest(raw) for name, raw in files.items()})
    files['assessment.json'] = canonical(assessment)
    output.mkdir(mode=0o700)
    for name, raw in files.items():
        path = output / name
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with path.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    for folder in [path for path in output.rglob('*') if path.is_dir()] + [output]:
        descriptor = os.open(folder, os.O_DIRECTORY)
        os.fsync(descriptor)
        os.close(descriptor)
    return assessment, digest(files['assessment.json'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    assessment, checksum = prepare(args.previous, args.evidence, args.output)
    print(json.dumps(dict(status=assessment['status'], assessment_sha256=checksum,
        candidate_sha256=CANDIDATE, blocker=assessment['blocker']['code'])))


if __name__ == '__main__':
    main()
