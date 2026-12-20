"""One fresh isolated systemd/SSH run; does not install or contact production."""
import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile

from runtime14_preacquire_verifier import API, BASELINE, CANDIDATE, MODULES, SERIALIZER, canonical, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--api', required=True, type=Path)
    parser.add_argument('--serializer', required=True, type=Path)
    parser.add_argument('--dropin', required=True, type=Path)
    parser.add_argument('--image', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--case', choices=['registration', 'before-effects', 'intent-death', 'owner-ack', 'partial-stage', 'terminal-death',
        'closure-direct', 'closure-after-recover', 'closure-restore-failure', 'closure-native-reader-refusal'], required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(mode=0o700)
    repo = Path(__file__).resolve().parents[1]
    files = {}
    target = 'var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270'
    for source, prefix, expected in [(args.baseline, 'lab/baseline', BASELINE), (args.candidate, target + '/renewal', CANDIDATE)]:
        raw = {name: (source / name).read_bytes() for name in MODULES}
        assert digest(canonical({name: digest(value) for name, value in raw.items()})) == expected
        files.update({prefix + '/' + name: value for name, value in raw.items()})
    assert digest(args.api.read_bytes()) == API
    assert digest(args.serializer.read_bytes()) == SERIALIZER
    serializer = 'var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py'
    expected_dropin = ('[Service]\nExecStart=\nExecStart=/opt/apps/family_connect/friends-access/venv/bin/python -I /'
        + serializer + ' --runtime /' + target + '/renewal --config /' + target + '/controller-fleet.json\n').encode()
    assert args.dropin.read_bytes() == expected_dropin
    files.update({'lab/api.pyz': args.api.read_bytes(), serializer: args.serializer.read_bytes(),
        'lab/review-dropin.conf': expected_dropin, 'lab/runtime14_preacquire_verifier.py':
        (repo / 'scripts/runtime14_preacquire_verifier.py').read_bytes()})
    for name in ['runtime14_preowner_recovery.py', 'runtime14_preowner_observe.py']:
        files['lab/' + name] = (repo / 'scripts' / name).read_bytes()
    for name in ['test_multi_gateway_renewal.py', 'test_activated_maintenance.py', 'activated_identity_fixture.py',
                 'test_friends_restricted.py', 'vectors/bootstrap-timestamps.json']:
        files['lab/tests/' + name] = (repo / 'tests' / name).read_bytes()
    fixture = repo / 'tests/fixtures/runtime14_activation'
    for name in ['lab.py', 'dispatch.py', 'publisher.py', 'preowner.py']:
        files['lab/' + name] = (fixture / name).read_bytes()
    prefix = 'opt/build-venv/lib/python3.12/site-packages/'
    files[prefix + 'runtime14_fixture_probe.py'] = (fixture / 'sitecustomize.py').read_bytes()
    files[prefix + 'runtime14_fixture_probe.pth'] = b'import runtime14_fixture_probe\n'
    manifest = {name: digest(raw) for name, raw in files.items()}
    capsule = args.output / 'inputs.tar'
    with tarfile.open(capsule, 'x') as stream:
        for name, raw in files.items():
            info = tarfile.TarInfo(name)
            info.mode, info.uid, info.gid, info.size = 0o600, 0, 0, len(raw)
            stream.addfile(info, io.BytesIO(raw))
    (args.output / 'inputs.json').write_bytes(canonical(manifest))
    image = subprocess.check_output(['docker', 'image', 'inspect', args.image, '--format', '{{.Id}}']).decode().strip()
    identity = digest(str(args.output.resolve()).encode())[:16]
    name = 'fc-runtime14-activation-' + identity
    command = ['docker', 'run', '-d', '--name', name, '--label', 'fc.task=runtime14-activation-' + identity,
        '--network', 'none', '--cgroupns', 'private', '--privileged', '--tmpfs', '/run', '--tmpfs', '/run/lock',
        '--tmpfs', '/tmp', image, '/sbin/init']
    (args.output / 'launch.json').write_bytes(canonical(dict(command=command, image=image, case=args.case,
        production_connections=0, production_credentials_copied=False, capsule_sha256=digest(capsule.read_bytes()))))
    result = subprocess.run(command, check=True, capture_output=True)
    (args.output / 'container.id').write_bytes(result.stdout)
    with capsule.open('rb') as stream:
        subprocess.run(['docker', 'exec', '-i', name, 'tar', '-xf', '-', '-C', '/'], stdin=stream, check=True)
    subprocess.run(['docker', 'exec', name, 'sh', '-c',
        'mkdir -p /opt/apps/family_connect/friends-access; ln -s /opt/build-venv /opt/apps/family_connect/friends-access/venv'], check=True)
    with (args.output / 'qualification.log').open('xb') as stream:
        result = subprocess.run(['docker', 'exec', '-e', 'FC_HOST_NETNS=' + str(os.stat('/proc/self/ns/net').st_ino),
            name, '/opt/build-venv/bin/python', '/lab/lab.py', args.case], stdout=stream, stderr=subprocess.STDOUT)
    (args.output / 'exit.json').write_bytes(canonical(dict(exit=result.returncode, container=name,
        cleanup='NOT_RUN_RETAINED', result='FIXTURE_COMPLETED' if result.returncode == 0 else 'FIXTURE_REFUSED')))
    print(json.dumps(dict(exit=result.returncode, container=name, output=str(args.output))))
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
