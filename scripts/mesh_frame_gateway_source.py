"""Project frame delivery onto the accepted canonical gateway, preserving its readers."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from scripts.slow_link_gateway_source import ROOT, committed, digest, inventory


MANIFEST_SHA256 = 'c0007c082072e2968598f62ff88f4b395d7c0a7ccc9fb1d5fdaed261255f8545'
BASELINE_BINARY_SHA256 = '70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6'
FRAME_SOURCE = '6f443f07bfd6b48774c3785b8128e08f456909de'
PATCH = 'deploy/friends/restricted/mesh-frame-delivery-gateway.patch'
PATCH_SHA256 = 'e347a41e73cf737a4c194a59babd951b7775a5032012bd5746904a57dfa6a39d'
CHANGED = frozenset('carrier/telemost/' + name + '.go' for name in ('session', 'signaling', 'vp8'))
TESTS = tuple('carrier/telemost/' + name for name in ('writer_test.go', 'sfu_model_test.go', 'sfu_bench_test.go'))


def accepted(source):
    files = inventory(source)
    manifest = files.pop('source-manifest.json', b'')
    if digest(manifest) != MANIFEST_SHA256:
        raise ValueError('Accepted canonical manifest mismatch')
    if {name: digest(raw) for name, raw in files.items()} != json.loads(manifest)['files']:
        raise ValueError('Accepted canonical inventory mismatch')
    return files


def project(files, patch):
    if digest(patch) != PATCH_SHA256:
        raise ValueError('Reviewed frame patch mismatch')
    with tempfile.TemporaryDirectory(prefix='fc-mesh-frame-') as temporary:
        root = Path(temporary)
        for name, raw in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        environment = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
        environment.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null',
                           GIT_CEILING_DIRECTORIES=str(root.parent))
        for flags in (['--check'], []):
            subprocess.run(['git', 'apply', *flags, '-'], input=patch, cwd=root,
                           env=environment, capture_output=True, check=True)
        result = inventory(root)
    changed = {name for name in files.keys() | result.keys() if files.get(name) != result.get(name)}
    if changed != CHANGED:
        raise ValueError('Frame projection changed an unreviewed source boundary')
    return result


def materialize(source, output, ref, *, repository=ROOT):
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError('Output cannot modify the accepted source')
    if output.exists() or output.is_symlink():
        raise ValueError('Output already exists')
    revision = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options',
                                       ref + '^{commit}'], cwd=repository).decode().strip()
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Invalid source revision')
    files = project(accepted(source), committed(repository, revision, PATCH))
    for name in TESTS:
        if name in files:
            raise ValueError('Frame tests would overwrite accepted source')
        files[name] = committed(repository, FRAME_SOURCE, name)
    receipt = dict(schema=1, source_commit=revision, frame_source_commit=FRAME_SOURCE,
                   accepted_manifest_sha256=MANIFEST_SHA256, baseline_binary_sha256=BASELINE_BINARY_SHA256,
                   patch_sha256=PATCH_SHA256, changed_production=sorted(CHANGED), test_inputs=list(TESTS),
                   canonical_queue_observation_preserved=True, production_configuration='absent',
                   operation_permit=None, files={name: digest(raw) for name, raw in sorted(files.items())})
    output.mkdir(mode=0o700)
    for name, raw in files.items():
        path = output / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open('xb') as destination:
            destination.write(raw)
        path.chmod(0o600)
    manifest = output / 'source-manifest.json'
    manifest.write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    manifest.chmod(0o600)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--accepted-source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ref', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    receipt = materialize(args.accepted_source, args.output, args.ref)
    print(json.dumps(dict(source_commit=receipt['source_commit'], files=len(receipt['files']), deployed=False)))


if __name__ == '__main__':
    main()
