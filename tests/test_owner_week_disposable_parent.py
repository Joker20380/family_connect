import copy
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from scripts import owner_week_disposable_parent as parent
from scripts import owner_week_successor as core


@pytest.fixture
def prepared_parent():
    filename = os.environ.get('FC_FRESH_RENDERING_PARENT')
    if not filename:
        pytest.skip('Exact private isolated rendering-parent fixture required')
    return json.loads(Path(filename).read_bytes())


def checked(document, expected, now=None):
    source = json.loads(Path(os.environ['FC_PARENT_SOURCE']).read_bytes())
    return parent.validate(document, expected['operation'], expected['source_sha256'],
                           expected['custody_sha256'], int(time.time()) if now is None else now, source=source)


def test_fresh_parent_contract_and_two_generations(prepared_parent):
    before = core.canonical(prepared_parent)
    descriptor = checked(prepared_parent, prepared_parent)
    old = core.prepare_generation(descriptor, int(time.time()), 'preview-test-old', dict(nl1=31212, nl2=31196))
    new = core.prepare_generation(old, int(time.time())+1, 'preview-test-new', dict(nl1=32212, nl2=32196))
    assert new['parent_operation'] == old['operation']
    assert descriptor['accepted_generation'] is False
    assert descriptor['production_credentials'] == []
    assert prepared_parent['full_admission'] == 'NOT_COLLECTED'
    assert prepared_parent['actual_predecessor'] == 'NOT_INSTALLED'
    assert core.canonical(prepared_parent) == before
    assert len(set(prepared_parent['fingerprints'].values())) == 4
    for role, config in descriptor['carriers']['configs'].items():
        assert config['issued_at'] == descriptor['created_at']
        assert config['expires_at'] == descriptor['expires_at']
        wrapper = descriptor['carriers']['files'][descriptor['carriers']['roots'][role]+'/ssh']
        assert b' -- "$@"' in base64.b64decode(wrapper['bytes_b64'])


@pytest.mark.parametrize('kind,reason', [
    ('expired', 'PREDECESSOR_EXPIRED_OR_FUTURE'),
    ('future', 'PREDECESSOR_EXPIRED_OR_FUTURE'),
    ('owner', 'ISOLATED_PARENT_OWNER_WINDOW'),
    ('foreign', 'ISOLATED_PARENT_PROVENANCE'),
    ('source', 'ISOLATED_PARENT_PROVENANCE'),
    ('grant', 'ISOLATED_PARENT_GRANTS'),
    ('accepted', 'ISOLATED_PARENT_SCOPE'),
    ('agent', 'ISOLATED_PARENT_SOURCE_COMPONENTS'),
    ('owner_identity', 'ISOLATED_PARENT_OWNER_IDENTITY'),
    ('manifest', 'ISOLATED_PARENT_MANIFEST'),
])
def test_parent_negatives(prepared_parent, kind, reason):
    value = copy.deepcopy(prepared_parent)
    descriptor = value['descriptor']
    now = int(time.time())
    if kind == 'expired':
        now = descriptor['forward_expires_at']
    elif kind == 'future':
        now = descriptor['created_at']-1
    elif kind == 'owner':
        descriptor['owner']['expires_at'] += 1
    elif kind == 'foreign':
        value['operation'] = 'preview-isolated-parent-' + '0'*16
    elif kind == 'source':
        value['source_sha256'] = '0'*64
    elif kind == 'grant':
        descriptor['grant_specs']['NL1'][0]['fingerprint'] = '0'*64
    elif kind == 'accepted':
        descriptor['accepted_generation'] = True
    elif kind == 'agent':
        descriptor['agent_module_sha256'] = '0'*64
    elif kind == 'owner_identity':
        descriptor['owner']['key']['sha256'] = '0'*64
    else:
        value['descriptor_sha256'] = '0'*64
    if kind != 'manifest':
        value['descriptor_sha256'] = core.digest(core.canonical(descriptor))
    with pytest.raises(core.Rejected, match=reason):
        checked(value, prepared_parent, now)


@pytest.mark.parametrize('kind,reason', [
    ('fresh', None), ('expired', 'PREDECESSOR_EXPIRED_OR_FUTURE'),
    ('future', 'PREDECESSOR_EXPIRED_OR_FUTURE'),
    ('mismatched', 'ISOLATED_PARENT_OWNER_WINDOW'), ('foreign', 'ISOLATED_PARENT_PROVENANCE'),
])
def test_exact_preparer_entrypoint(prepared_parent, tmp_path, kind, reason):
    filename = os.environ.get('FC_FULL_PREPARER')
    if not filename:
        pytest.skip('Exact derived full preparer required')
    document = copy.deepcopy(prepared_parent)
    descriptor = document['descriptor']
    if kind in ('expired', 'future'):
        descriptor['created_at'] = int(time.time()) + (3600 if kind == 'future' else -core.WEEK-3600)
        descriptor['expires_at'] = descriptor['created_at'] + core.WEEK
        descriptor['forward_expires_at'] = descriptor['expires_at'] - 1
    elif kind == 'mismatched':
        descriptor['owner']['expires_at'] += 1
    elif kind == 'foreign':
        document['operation'] = 'preview-isolated-parent-' + '0'*16
    document['descriptor_sha256'] = core.digest(core.canonical(descriptor))
    source = tmp_path / 'input.json'
    source.write_bytes(core.canonical(document))
    output = tmp_path / 'preparer'
    result = subprocess.run([sys.executable, filename, '--output', str(output), '--parent', str(source),
                             '--check-parent-only'], capture_output=True, timeout=30)
    (tmp_path / 'stdout').write_bytes(result.stdout)
    (tmp_path / 'stderr').write_bytes(result.stderr)
    if reason is None:
        assert result.returncode == 0, result.stderr
        receipt = json.loads((output / 'parent-preflight.json').read_bytes())
        assert receipt['result'] == 'EXACT_PREPARER_PARENT_PASS_NOT_ADMISSION'
        assert receipt['physical_attempts'] == receipt['production_connections'] == receipt['production_mutations'] == 0
    else:
        assert result.returncode != 0 and reason.encode() in result.stderr
        assert not (output / 'parent-preflight.json').exists()
    assert not (output / 'rootfs.tar').exists()
