"""Run only the additional lifecycle cases on the existing networkless systemd base."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

from qualify_server_relay import IMAGE, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--scenario', choices=('lifecycle','staging'), default='lifecycle')
    parser.add_argument('--sshd-preimages', type=Path)
    parser.add_argument('--partial', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    output = args.evidence.resolve()
    assert output.is_relative_to('/mnt/data/family-connect-work') and not output.exists()
    output.mkdir(mode=0o700)
    repo = Path(__file__).resolve().parents[1]
    sources = ['scripts/server_relay_service.py', 'scripts/server_relay_lifecycle_v1.py',
        'tests/fixtures/server_relay_runtime.py', 'tests/fixtures/server_relay_lifecycle_runtime.py']
    if args.scenario == 'staging':
        sources.extend(['scripts/server_relay_staging_v1.py','scripts/server_relay_staging_step_v1.py','scripts/server_relay_staging_readback_v1.py',
                        'scripts/server_relay_bootstrap_v1.py',
                        'tests/fixtures/server_relay_staging_runtime.py'])
    hashes = {name: hashlib.sha256((repo/name).read_bytes()).hexdigest() for name in sources}
    name = 'fc-server-relay-lifecycle-'+str(time.time_ns())
    result = dict(result='UNKNOWN', name=name, sources=hashes, production_connections=0, production_mutations=0)
    binaries = [Path('/usr/sbin/nft')]
    dependencies = run(['ldd', str(binaries[0])]).stdout.decode()
    for line in dependencies.splitlines():
        fields = line.split()
        selected = fields[2] if '=>' in fields else fields[0]
        if selected.startswith('/'):
            binaries.append(Path(selected))
    result['nft_closure'] = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in binaries}
    capsule = output/'nft.tar'
    with tarfile.open(capsule, 'x') as archive:
        if args.scenario == 'staging':
            closure = {path.name:path.read_bytes() for path in (repo/'scripts').glob('server_relay*_v1.py')
                       if path.name in ('server_relay_lifecycle_v1.py','server_relay_staging_v1.py','server_relay_staging_step_v1.py','server_relay_staging_readback_v1.py')}
            closure['server_relay_service.py'] = (repo/'scripts/server_relay_service.py').read_bytes()
            bound = {name:hashlib.sha256(raw).hexdigest() for name,raw in closure.items()}
            version = hashlib.sha256(json.dumps(bound,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            review_root = '/var/lib/fc-server-relay-review/'+version
            result['review_closure'] = dict(root=review_root,files=bound)
            closure['/fixture-inputs/review-root'] = review_root.encode()
            closure['/fixture-inputs/review-manifest.json'] = json.dumps(dict(schema='fc-server-relay-review-closure-v1',files=bound),sort_keys=True,separators=(',',':')).encode()
            closure['/fixture-inputs/bootstrap.py'] = (repo/'scripts/server_relay_bootstrap_v1.py').read_bytes()
            for name,raw in closure.items():
                item = tarfile.TarInfo(name.lstrip('/') if name.startswith('/') else 'fixture-inputs/review-files/'+name)
                item.size, item.mode = len(raw), 0o644
                archive.addfile(item,io.BytesIO(raw))
        for path in binaries:
            raw = path.read_bytes()
            item = tarfile.TarInfo('opt/fc-nft/'+path.name)
            item.size, item.mode = len(raw), 0o755
            archive.addfile(item, io.BytesIO(raw))
        raw = b'#!/bin/sh\nexec /opt/fc-nft/ld-linux-x86-64.so.2 --library-path /opt/fc-nft /opt/fc-nft/nft "$@"\n'
        item = tarfile.TarInfo('usr/sbin/nft')
        item.size, item.mode = len(raw), 0o755
        archive.addfile(item, io.BytesIO(raw))
        if args.sshd_preimages:
            assert args.scenario == 'staging'
            preimages = args.sshd_preimages.resolve()
            files = json.loads((preimages/'RU/grant-bindings.private.json').read_bytes())['files']
            unit = json.loads((preimages/'RU/staging-read/preimages.private.json').read_bytes())['ssh_unit']['stdout']
            selected = {path.removeprefix('/etc/ssh/'):value['text'].encode() for path,value in files.items()
                        if path.startswith('/etc/ssh/') and 'text' in value}
            selected['ssh.service'] = '\n'.join(line for line in unit.splitlines() if not line.startswith('# /')).encode()+b'\n'
            result['sshd_preimage_hashes'] = {name:hashlib.sha256(raw).hexdigest() for name,raw in selected.items()}
            for name,raw in selected.items():
                item = tarfile.TarInfo('fixture-inputs/'+name)
                item.size, item.mode = len(raw), 0o600
                archive.addfile(item, io.BytesIO(raw))
    (output/'intent.json').write_text(json.dumps(result, sort_keys=True))
    launched = False
    try:
        run(['docker', 'run', '-d', '--name', name, '--label','fc.task=server-relay-lifecycle',
            '--network','none','--cgroupns','private','--privileged','--tmpfs','/run','--tmpfs','/tmp','--tmpfs','/run/lock',
            '--mount',f'type=bind,src={repo}/scripts,dst=/code/scripts,readonly',
            '--mount',f'type=bind,src={repo}/tests/fixtures,dst=/code/tests/fixtures,readonly',
            '--mount',f'type=bind,src={output},dst=/evidence',IMAGE,'/sbin/init'])
        launched = True
        with capsule.open('rb') as stream:
            run(['docker','exec','-i',name,'tar','-xf','-','-C','/'], stdin=stream)
        if args.scenario == 'staging':
            state = json.loads(run(['docker','exec',name,'/usr/bin/python3.14','-I','-S','-c',
                "import json,time,socket,pathlib;print(json.dumps(dict(now=time.time(),hostname=socket.gethostname(),boot_id=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip())))"]).stdout)
            manifest_hash = hashlib.sha256(closure['/fixture-inputs/review-manifest.json']).hexdigest()
            admission = dict(operation='server-relay-staging-fixture-20261221',role='NL1',hostname=state['hostname'],
                boot_id=state['boot_id'],issued_at=state['now'],expires_at=state['now']+30,manifest_sha256=manifest_hash)
            raw = json.dumps(admission,sort_keys=True,separators=(',',':')).encode()
            run(['docker','exec','-i',name,'/usr/bin/python3.14','-I','-S','-c',
                "import pathlib,sys; p=pathlib.Path('/fixture-inputs/bootstrap-admission.json'); p.write_bytes(sys.stdin.buffer.read());p.chmod(0o600)"],input=raw)
            command = ['docker','exec',name,'/usr/bin/python3.14','-I','-S','-B','/fixture-inputs/bootstrap.py',
                '--manifest','/fixture-inputs/review-manifest.json','--sha256',manifest_hash,
                '--admission','/fixture-inputs/bootstrap-admission.json','--admission-sha256',hashlib.sha256(raw).hexdigest(),
                '--source-dir','/fixture-inputs/review-files']
            bootstrapped = run(command)
            (output/'bootstrap.private.json').write_bytes(bootstrapped.stdout)
            repeated = subprocess.run(command,capture_output=True,timeout=10)
            assert repeated.returncode != 0 and b'BOOTSTRAP_EXISTING_NO_REPLAY' in repeated.stderr
            result['bootstrap_repeat_refused'] = True
        with (output/'execution.private.log').open('xb') as log:
            completed = subprocess.run(['docker','exec',name,'/usr/bin/python3.14',
                '/code/tests/fixtures/server_relay_'+args.scenario+'_runtime.py']+(['--partial'] if args.partial else []),
                stdout=log, stderr=subprocess.STDOUT, timeout=160)
        result['exit'] = completed.returncode
        assert completed.returncode == 0, 'LIFECYCLE_FIXTURE_REFUSED'
        assert hashes == {name: hashlib.sha256((repo/name).read_bytes()).hexdigest() for name in sources}
        result['result'] = args.scenario.upper()+('_PARTIAL_UNKNOWN_PRESERVED' if args.partial else '_ISOLATED_PASS')
    finally:
        if launched:
            for retained in ('/var/lib/fc-staging-fixture','/var/lib/fc-server-relay','/var/lib/fc-server-relay-evidence','/opt/fc-relay-fixture'):
                exists = subprocess.run(['docker','exec',name,'test','-d',retained],capture_output=True,timeout=5)
                if exists.returncode == 0:
                    saved = run(['docker','exec',name,'tar','-cf','-',retained])
                    archive_path = output/(Path(retained).name+'.private.tar')
                    with archive_path.open('xb') as stream:
                        stream.write(saved.stdout)
                        stream.flush()
                        os.fsync(stream.fileno())
                    result.setdefault('retained',{})[archive_path.name] = dict(length=len(saved.stdout),
                        sha256=hashlib.sha256(saved.stdout).hexdigest())
            bootstrap = run(['docker','exec',name,'/usr/bin/python3.14','-I','-S','-c',
                "import pathlib,json;print(json.dumps({p.name:p.read_text() for p in pathlib.Path('/var/lib').glob('fc-relay-bootstrap-*.json')}))"])
            (output/'bootstrap-records.private.json').write_bytes(bootstrap.stdout)
            observed = run(['docker','exec',name,'/usr/bin/python3.14','-c',
                "import json,pathlib;print(json.dumps({p.name:json.loads(p.read_bytes()) for p in pathlib.Path('/evidence').glob('*.json')}))"])
            (output/'readback.private.json').write_bytes(observed.stdout)
            journal = run(['docker','exec',name,'journalctl','--no-pager','-n','200'])
            (output/'journal.private.log').write_bytes(journal.stdout)
            run(['docker','stop','-t','10',name])
            state = json.loads(run(['docker','inspect','--size',name]).stdout)[0]
            result.update(stopped=state['State'], overlay_bytes=state['SizeRw'])
            assert not state['State']['Running'] and state['State']['Pid'] == 0
            run(['docker','rm',name])
            result['removed'] = True
        (output/'result.json').write_text(json.dumps(result, sort_keys=True))
    print(result['result'])


if __name__ == '__main__':
    main()
