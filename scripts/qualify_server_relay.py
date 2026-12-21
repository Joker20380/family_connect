"""Opt-in network-none systemd/SSH fixture; never a production admission."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


IMAGE = 'sha256:7110fc4a8e406dc110113d8e51d3934a41908a8a51eade613ac778ad5305179b'


def run(arguments, **kwargs):
    return subprocess.run(arguments, check=True, capture_output=True, timeout=60, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--evidence', required=True, type=Path)
    arguments = parser.parse_args()
    os.umask(0o077)
    output = arguments.evidence.resolve()
    if not output.is_relative_to('/mnt/data/family-connect-work') or output.exists():
        raise ValueError('NEW_LINUXDATA_EVIDENCE_REQUIRED')
    if not os.path.ismount('/mnt/data'):
        raise ValueError('LINUXDATA_NOT_MOUNTED')
    output.mkdir(mode=0o700)
    root = Path(__file__).resolve().parents[1]
    sources = [root/'scripts/server_relay_service.py', root/'tests/fixtures/server_relay_runtime.py']
    hashes = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    name = 'fc-server-relay-' + str(time.time_ns())
    command = ['docker', 'run', '-d', '--name', name, '--label', 'fc.task=server-autonomy-20261221',
        '--network', 'none', '--cgroupns', 'private', '--privileged', '--tmpfs', '/run',
        '--tmpfs', '/tmp', '--tmpfs', '/run/lock',
        '--mount', f'type=bind,src={root}/scripts,dst=/code/scripts,readonly',
        '--mount', f'type=bind,src={sources[1]},dst=/fixture.py,readonly',
        '--mount', f'type=bind,src={output},dst=/evidence', IMAGE, '/sbin/init']
    (output/'launch.json').write_text(json.dumps(dict(command=command, sources=hashes,
        production_connections=0, production_mutations=0, scope='ISOLATED_COMPONENT_NOT_ADMISSION')))
    launched = False
    result = dict(result='UNKNOWN', name=name)
    try:
        run(command)
        launched = True
        for action in ('setup', 'after-boot'):
            if action == 'after-boot':
                run(['docker', 'restart', '-t', '10', name])
            with (output/(action+'.log')).open('xb') as log:
                completed = subprocess.run(['docker', 'exec', name, '/usr/bin/python3.14', '-I', '-B',
                    '/fixture.py', action], stdout=log, stderr=subprocess.STDOUT, timeout=120)
            if completed.returncode:
                raise RuntimeError(action + '_EXIT_' + str(completed.returncode))
        if hashes != {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}:
            raise RuntimeError('FIXTURE_SOURCE_CHANGED')
        readback = run(['docker', 'exec', name, '/usr/bin/python3.14', '-I', '-c',
            "import json,pathlib;print(json.dumps({p.name:json.loads(p.read_bytes()) for p in pathlib.Path('/evidence').glob('*.json')}))"])
        (output/'independent-files-readback.private.json').write_bytes(readback.stdout)
        result['result'] = 'COMPONENT_PASS_NOT_FLEET_ADMISSION'
    except Exception as error:
        result['first_cause'] = str(error)
        raise
    finally:
        if launched:
            journal = subprocess.run(['docker', 'exec', name, 'journalctl', '-u', 'fc-server-relay-fixture.service',
                '-n', '150', '--no-pager'], capture_output=True, timeout=15)
            (output/'journal.private.log').write_bytes(journal.stdout + journal.stderr)
            server_journal = subprocess.run(['docker', 'exec', name, 'journalctl', '-u',
                'fc-relay-fixture-sshd.service', '-n', '100', '--no-pager'], capture_output=True, timeout=15)
            (output/'sshd.private.log').write_bytes(server_journal.stdout + server_journal.stderr)
            run(['docker', 'stop', '-t', '10', name])
            state = json.loads(run(['docker', 'inspect', '--size', name]).stdout)[0]
            result['stopped'] = state['State']
            result['overlay_bytes'] = state['SizeRw']
            if state['State']['Running'] or state['State']['Pid'] != 0:
                raise RuntimeError('FIXTURE_NOT_STOPPED')
            run(['docker', 'rm', name])
            result['removed'] = True
        (output/'result.json').write_text(json.dumps(result, sort_keys=True))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
