"""Fresh network-none systemd/SSH integration; retained archives supply code only."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

IMAGE = 'sha256:ca4158fc9705dea27dd648ff4451946ede9b873cb3d9458aceb8ed80dd2ce0f8'


def run(argv, **kwargs):
    return subprocess.run(argv, check=True, capture_output=True, timeout=60, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime-inputs', type=Path, required=True)
    parser.add_argument('--http-inputs', type=Path, required=True)
    parser.add_argument('--sudo-inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--lost-response', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    output = args.output.resolve()
    assert output.is_relative_to('/mnt/data/family-connect-work') and not output.exists()
    output.mkdir(mode=0o700)
    repo = Path(__file__).resolve().parents[1]
    from runtime14_preacquire_verifier import API, BASELINE, CANDIDATE, MODULES, SERIALIZER, canonical, digest
    with tarfile.open(args.runtime_inputs) as archive:
        files = {member.name: archive.extractfile(member).read() for member in archive.getmembers() if member.isfile()}
    prefix = 'var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270/renewal/'
    for location, expected in [('lab/baseline/', BASELINE), (prefix, CANDIDATE)]:
        assert digest(canonical({name: digest(files[location+name]) for name in MODULES})) == expected
    assert digest(files['lab/api.pyz']) == API
    assert digest(files['var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py']) == SERIALIZER
    allowed = ('lab/baseline/', prefix, 'lab/tests/')
    selected = {name: raw for name, raw in files.items() if name.startswith(allowed) or name in
        ('lab/api.pyz', 'lab/review-dropin.conf', 'lab/runtime14_preacquire_verifier.py',
         'var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py')}
    for name in ('lab.py', 'dispatch.py', 'publisher.py'):
        selected['lab/'+name] = (repo/'tests/fixtures/runtime14_activation'/name).read_bytes()
    for name, expected in {'sudo': '6f3ae2692cdd6e247653f20b69420c30a6b4171d6e300af131781176eef14270',
        'sudo.pam': '237bd06ddff88d0ab7735346ef15d412fdd121f5c07ab3c4f04a4a620acec158'}.items():
        raw = (args.sudo_inputs/name).read_bytes()
        assert digest(raw) == expected
        selected['transport-inputs/'+name] = raw
    inputs = json.loads((args.http_inputs/'http-dependencies.json').read_bytes())
    assert inputs['friends-http.pyz'] == '58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627'
    assert inputs['gateway.py'] == '69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf'
    assert inputs['paid-transport.pyz'] == 'f7571bd42bbd583017fc590b20c7c7097059d7f202fef8323558c4fa8f47885d'
    for name, expected in inputs.items():
        raw = (args.http_inputs/'http-dependencies'/name).read_bytes()
        assert digest(raw) == expected
        selected['http-inputs/'+name] = raw
    capsule = output/'inputs.tar'
    with tarfile.open(capsule, 'x') as archive:
        for name, raw in selected.items():
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.uid, item.gid = len(raw), 0o600, 0, 0
            archive.addfile(item, io.BytesIO(raw))
    sources = ['scripts/server_consumer_transport_v1.py', 'scripts/server_relay_service.py',
               'tests/fixtures/server_consumer_runtime.py', 'control/friends/profile_snapshot.py', 'deploy/server-load/monitor.py']
    hashes = {name: digest((repo/name).read_bytes()) for name in sources}
    name = 'fc-server-consumers-'+str(time.time_ns())
    result = dict(result='UNKNOWN', name=name, sources=hashes, production_connections=0,
        production_mutations=0, lost_response=args.lost_response, input_hashes={key: digest(value) for key, value in selected.items()})
    (output/'intent.json').write_bytes(canonical(result))
    launched = False
    try:
        run(['docker', 'run', '-d', '--name', name, '--label', 'fc.task=server-consumer-integration',
            '--network', 'none', '--cgroupns', 'private', '--privileged', '--tmpfs', '/run',
            '--tmpfs', '/tmp', '--tmpfs', '/run/lock', '--mount', f'type=bind,src={repo},dst=/code,readonly',
            IMAGE, '/sbin/init'])
        launched = True
        with capsule.open('rb') as stream:
            run(['docker', 'exec', '-i', name, 'tar', '-xf', '-', '-C', '/'], stdin=stream)
        with (output/'execution.private.log').open('xb') as log:
            completed = subprocess.run(['docker', 'exec', name, '/opt/build-venv/bin/python',
                '/code/tests/fixtures/server_consumer_runtime.py']+(['--lost-response'] if args.lost_response else []),
                stdout=log, stderr=subprocess.STDOUT, timeout=300)
        result['exit'] = completed.returncode
        assert completed.returncode == 0, 'NATIVE_CONSUMER_FIXTURE_REFUSED'
        assert hashes == {name: digest((repo/name).read_bytes()) for name in sources}
        result['result'] = 'ISOLATED_LOST_RESPONSE_NO_REPLAY' if args.lost_response else 'ISOLATED_INTEGRATION_NOT_PRODUCTION_ACCEPTANCE'
    finally:
        if launched:
            for path, target in [('/lab/evidence', 'native-evidence.tar'), ('/transport', 'transport.private.tar')]:
                saved = subprocess.run(['docker', 'exec', name, 'tar', '-cf', '-', path], capture_output=True, timeout=30)
                (output/target).write_bytes(saved.stdout)
            journal = subprocess.run(['docker', 'exec', name, 'journalctl', '-n', '250', '--no-pager'], capture_output=True, timeout=20)
            (output/'journal.private.log').write_bytes(journal.stdout+journal.stderr)
            run(['docker', 'stop', '-t', '15', name])
            state = json.loads(run(['docker', 'inspect', '--size', name]).stdout)[0]
            result.update(stopped=state['State'], overlay_bytes=state['SizeRw'])
            assert not state['State']['Running'] and state['State']['Pid'] == 0
            run(['docker', 'rm', name])
            result['removed'] = True
        (output/'result.json').write_bytes(canonical(result))
    print(json.dumps({key: result[key] for key in ('result', 'exit', 'removed', 'overlay_bytes')}))


if __name__ == '__main__':
    main()
