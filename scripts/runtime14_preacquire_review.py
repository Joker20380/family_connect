"""Prepare private, non-executable RU-only rollout inputs; never contact hosts."""
import argparse
import json
import os
from pathlib import Path

from runtime14_preacquire_candidate import BASELINE, canonical, digest


CONFIGS = {
    'RU': '1c67646a0648a0c80e8ee01f177e237edf89abf977a6f4303c7b7f5bfc673668',
    'NL1': '3513a9608534c3a4fe86479d9a04e80ec325408ecfa4837eeecb212c6f3df211',
    'NL2': '77fb7f68fb7f7fc9618542350d4d0b3c4ad4b0fb012dfd5a5c1f09b1fd1c322f',
}
CONTROLLER = 'a3fae10e013b770bf4edf1e18ceec3046c4670feee784f3f567ea0a256c30801'
API = '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'
SERIALIZER = '/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py'


def prepare(candidate, observations, output):
    candidate, observations, output = Path(candidate), Path(observations), Path(output)
    manifest = json.loads((candidate / 'candidate-manifest.json').read_bytes())
    sources = {path.name: path.read_bytes() for path in candidate.glob('*.py')}
    hashes = {name: digest(raw) for name, raw in sources.items()}
    if (manifest['baseline_sha256'] != BASELINE or manifest['source_files'] != hashes
            or manifest['source_sha256'] != digest(canonical(hashes))):
        raise ValueError('CANDIDATE_SOURCE_MISMATCH')
    nodes, receipts = {}, {}
    for role, expected in CONFIGS.items():
        receipt = json.loads((observations / ('bindings-' + role + '.private.json')).read_bytes())
        entry = receipt['files']['node-fleet.json']
        if receipt['source'] != BASELINE or digest(entry['text'].encode()) != expected or entry['sha256'] != expected:
            raise ValueError('INSTALLED_CONFIG_PREIMAGE_CHANGED')
        config = json.loads(entry['text'])
        if config['source_sha256'] != BASELINE or config['source_files'] != manifest['baseline_files'] or config['api_sha256'] != API:
            raise ValueError('INSTALLED_CLOSURE_CHANGED')
        nodes[role], receipts[role] = config, receipt
    entry = receipts['RU']['files']['controller-fleet.json']
    if digest(entry['text'].encode()) != CONTROLLER:
        raise ValueError('CONTROLLER_PREIMAGE_CHANGED')
    controller = json.loads(entry['text'])
    if controller['nl_source_sha256'] != BASELINE or controller['secondary']['source_sha256'] != BASELINE:
        raise ValueError('REMOTE_BINDING_CHANGED')
    target = '/var/lib/fc-profile-control/runtime14-preacquire-' + manifest['source_sha256'][:16]
    node = dict(nodes['RU'], source_files=hashes, source_sha256=manifest['source_sha256'])
    controller = dict(controller, node_config=target + '/node-fleet.json')
    files = {'renewal/' + name: raw for name, raw in sources.items()}
    files.update({'node-fleet.json': canonical(node), 'controller-fleet.json': canonical(controller)})
    dropin = ('[Service]\nExecStart=\nExecStart=/opt/apps/family_connect/friends-access/venv/bin/python -I '
        + SERIALIZER + ' --runtime ' + target + '/renewal --config ' + target + '/controller-fleet.json\n').encode()
    files['review-only-renewal.conf'] = dropin
    review = dict(schema=1, status='REVIEW_ONLY_NOT_ADMITTED_NOT_APPLIED', operation_permit=None,
        baseline_sha256=BASELINE, candidate_sha256=manifest['source_sha256'], ru_target=target,
        source_changes=manifest['changed_files'], files={name: digest(raw) for name, raw in files.items()},
        observed_config_preimages=CONFIGS, observed_controller_preimage=CONTROLLER,
        observations_utc={role: receipt['utc'] for role, receipt in receipts.items()},
        remote_runtime=BASELINE, remote_changes=[], api_sha256=API,
        preserve=['all frozen directories/configs/pins', 'NL1/NL2 dispatchers and source bindings',
                  'RU database and coordinator state paths', 'authority/trust/user keys/floors',
                  'directory service definition', 'serializer bytes', 'OWNER deadlines'],
        effects=['stage root-owned private versioned RU closure and two configs',
                 'install one owned renewal.service ExecStart drop-in, daemon-reload',
                 'restore only captured own timer holds'],
        admission=['fresh terminal/owner/artifact and installed-hash readbacks',
                   'reviewed versioned verifier with new RU config/source/unit bindings; never edit frozen pins',
                   'unchanged strict material checks and mixed-runtime RPC proof',
                   'capture timer definitions/enablement/prestate; hold renewal/directory; drain writers',
                   'acquire existing serializer/coordinator/native locks; no host coordinator'],
        readback=['effective ExecStart, config hashes, import origins, unchanged NL source hashes',
                  'independent material/floor/COMMITTED/CLEANED3/3 after actual scheduled issuance',
                  'own timer restore and next scheduled trigger; NOOP is not issuance'],
        uncertainty='stop effects; inspect persisted original operation; no automatic recovery/replay or rollback',
        rollback='before credential effects only: remove owned drop-in after fresh admission and restore captured unit/timers; '
                 'never switch to old auto-recovering runtime over an incomplete candidate operation',
        unqualified=['installed systemd/SSH activation of this versioned RU path',
                     'fresh rollout admission and versioned verifier acceptance', 'production scheduled issuance'])
    output.mkdir(mode=0o700)
    for name, raw in {**files, 'review.json': canonical(review)}.items():
        path = output / name
        path.parent.mkdir(mode=0o700, exist_ok=True)
        with path.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    for path in (output / 'renewal', output):
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    return review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--observations', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    review = prepare(args.candidate, args.observations, args.output)
    print(json.dumps(dict(status=review['status'], candidate_sha256=review['candidate_sha256'],
        review_sha256=digest(canonical(review)), remote_changes=review['remote_changes'])))


if __name__ == '__main__':
    main()
