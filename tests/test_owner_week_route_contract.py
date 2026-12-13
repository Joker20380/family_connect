import json
import os
from pathlib import Path
import subprocess

import pytest

from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox


def test_actual_rendered_directory_serializer_child_contract(tmp_path):
    package = os.environ.get('FC_WEEK_ISSUANCE_PACKAGE')
    finite = os.environ.get('FC_WEEK_ISSUANCE_FINITE')
    dependencies = os.environ.get('FC_WEEK_ISSUANCE_DEPENDENCIES')
    publisher = os.environ.get('FC_WEEK_ISSUANCE_PUBLISHER')
    if not all((package, finite, dependencies, publisher)):
        pytest.skip('accepted private package/dependencies/publisher required')
    audit = issuance.audit_sources(package, finite)
    source = Path(__file__).resolve().parents[1]
    for label in ('original', 'fixed'):
        work = tmp_path / label
        work.mkdir(mode=0o700)
        (work / 'source-audit.json').write_text(json.dumps(audit))
        if label == 'original':
            original = subprocess.check_output(['git', 'show',
                'ba5405c1ffa53ee6406dc16bdedc35ecf671e184:scripts/owner_week_issuance_sandbox.py'], cwd=source)
            (work / 'original-materials.py').write_bytes(original)
        mounts = [(source, '/source'), (work, '/work'), (Path(package) / 'executable_sources', '/inputs/sources'),
            (Path(package) / 'original_carriers', '/inputs/original-carriers'),
            (Path(package) / 'inventory.private.json', '/inputs/inventory.private.json'),
            (Path(dependencies), '/inputs/dependencies'),
            (Path(dependencies).parent / 'dependencies.private.json', '/inputs/dependencies.private.json'),
            (Path(publisher), '/inputs/mesh-core-publisher')]
        command = ['docker', 'run', '--rm', '--network', 'none', '--cpus', '2', '--memory', '2g', '--pids-limit', '256']
        for host, guest in mounts:
            command += ['-v', str(host) + ':' + guest + ('' if guest == '/work' else ':ro')]
        command += ['-e', 'OUTPUT_UID=' + str(os.getuid()), '-e', 'OUTPUT_GID=' + str(os.getgid()),
            '--entrypoint', '/usr/bin/python3.14', sandbox.BASE_IMAGE, '-B',
            '/source/tests/fixtures/owner_week_route_contract.py']
        with (work / 'run.log').open('wb') as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=240)
        assert result.returncode == 0, (work / 'run.log').read_text()[-4000:]
        report = json.loads((work / 'route-contract.json').read_bytes())
        assert report['scope'] == ('ORIGINAL_FAIL_REPRODUCED' if label == 'original' else 'OFFLINE_ACCEPTANCE')
        if label == 'fixed':
            assert report['status'] == 'PASS' and len(report['negatives']) == 17
            assert all(value['result'] == 'CLEANED' for value in report['complete']['terminals'].values())
