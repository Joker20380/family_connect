import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from scripts import mesh_static_close as static
from scripts import mesh_http_retirement as http
from scripts import mesh_http_proof as proof
from test_mesh_http_retirement import completed

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned static closure fixture')


@pytest.fixture
def cohort(completed, tmp_path, monkeypatch):
    http_root, _, http_plan, _, commands, terminal = completed
    base = tmp_path/'installed'
    sources, files = {}, {}
    for name in static.SOURCES:
        path = base/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('raise RuntimeError("synthetic old dispatcher")\n')
        path.chmod(0o600)
        sources[name] = http.digest(path.read_bytes())
        files[name] = dict(path=str(path), sha256=sources[name], uid=0, gid=os.getgid(), mode=0o600)
    monkeypatch.setattr(static, 'BASE', base)
    monkeypatch.setattr(static, 'SOURCES', sources)
    archive = base/next(iter(sources))
    http_plan.update(archive=str(archive), archive_sha256=sources[next(iter(sources))])
    monkeypatch.setattr(http, 'ARCHIVE_SHA256', http_plan['archive_sha256'])
    (http_root/'plan.json').write_text(json.dumps(http_plan))
    http_pin = http.digest((http_root/'plan.json').read_bytes())
    (http_root/'unit-fence.json').write_text(json.dumps(dict(plan=http_pin)))
    terminal['plan'] = http_pin
    (http_root/'local-retired.json').write_text(json.dumps(terminal))
    plan = dict(schema='fc-mesh-static-close-plan-v1', operation='static-test', participant='RU',
        manifest_sha256='a'*64, source_sha256=http.digest(Path(static.__file__).read_bytes()),
        expires_at=int(time.time())+60, files=files,
        http_retirement=dict(root=str(http_root),plan_sha256=http_pin,
                             source_sha256=http.digest(Path(http.__file__).read_bytes())))
    path = tmp_path/'static-plan.json'
    http.save(path, plan)
    root = tmp_path/'static-operation'
    expected = http.digest(path.read_bytes())
    static.prepare(root, path, expected)
    return root, expected, plan, http_root, http_plan, commands


def test_actual_closed_script_and_archive_dispatch_and_http_composition(cohort):
    root, expected, plan, http_root, http_plan, commands = cohort
    originals = {name: Path(binding['path']).read_bytes() for name,binding in plan['files'].items()}
    result = static.close(root, expected)
    assert result['result'] == 'STATIC_ADMISSION_CLOSED' and not result['activation_permitted']
    assert result['loaded_workloads'] == result['downstream_effects'] == 'NOT_ATTESTED'
    for name,binding in plan['files'].items():
        dispatch = subprocess.run([sys.executable,'-I','-B',binding['path'],'--ignored'],
                                  input=b'not consumed',capture_output=True,timeout=3)
        assert dispatch.returncode == 75 and dispatch.stderr == b'MESH_OLD_OWNER_CLOSED\n'
        assert not dispatch.stdout
        assert (root/'originals'/http.digest(name.encode())).read_bytes() == originals[name]
    dependency = plan['http_retirement']
    with pytest.raises(ValueError, match='ARCHIVE_CHANGED'):
        proof.attest(http_root,dependency['plan_sha256'],plan['operation'],plan['manifest_sha256'],
                     plan['expires_at'],dependency['source_sha256'])
    composed = proof.attest(http_root,dependency['plan_sha256'],plan['operation'],plan['manifest_sha256'],
        plan['expires_at'],dependency['source_sha256'],static_close=(root,expected))
    assert composed['result']=='LOCAL_RETIRED' and composed['pending_count']==1
    assert composed['whole_writer_cohort']==composed['downstream_effects']=='NOT_ATTESTED'
    assert not commands
    before={path:path.read_bytes() for path in root.rglob('*') if path.is_file()}
    assert static.close(root,expected)==result
    assert before=={path:path.read_bytes() for path in root.rglob('*') if path.is_file()}


def test_missing_http_retirement_never_closes_dispatch(cohort):
    root, expected, plan, http_root, _, commands = cohort
    (http_root/'local-retired.json').unlink()
    with pytest.raises(ValueError,match='COMPLETED_RETIREMENT_REQUIRED'):
        static.close(root,expected)
    assert all(http.digest(Path(binding['path']).read_bytes())==binding['sha256']
               for binding in plan['files'].values())
    assert not commands and not (root/'closed.json').exists()


def test_controller_loss_resumes_same_partial_close_without_rewriting_closed_paths(cohort,monkeypatch):
    root,expected,plan,_,_,_=cohort
    original=os.replace
    calls=[]
    def lose_response(source,target):
        original(source,target)
        calls.append(str(target))
        raise RuntimeError('controller lost after replace')
    monkeypatch.setattr(static.os,'replace',lose_response)
    with pytest.raises(RuntimeError,match='controller lost'):
        static.close(root,expected)
    assert not (root/'closed.json').exists() and len(calls)==1
    first=calls[0]
    def replace(source,target):
        calls.append(str(target))
        original(source,target)
    monkeypatch.setattr(static.os,'replace',replace)
    result=static.close(root,expected)
    assert result['result']=='STATIC_ADMISSION_CLOSED' and calls.count(first)==1
    assert len(calls)==len(plan['files'])


@pytest.mark.parametrize('fault',['fence','backup','http-owner','expired','late'])
def test_completed_repeat_refuses_drift_and_late_readback(cohort,monkeypatch,fault):
    root,expected,plan,http_root,_,_=cohort
    static.close(root,expected)
    original=(root/'closed.json').read_bytes()
    name=next(iter(plan['files']))
    if fault=='fence':Path(plan['files'][name]['path']).write_bytes(b'changed')
    elif fault=='backup':(root/'originals'/http.digest(name.encode())).write_bytes(b'changed')
    elif fault=='http-owner':(http_root/'unit-fence.json').write_text('{"plan":"foreign"}')
    elif fault=='expired':monkeypatch.setattr(static.time,'time',lambda:plan['expires_at']+1)
    else:
        previous=static.http_readback
        def late(*args):
            value=previous(*args)
            monkeypatch.setattr(static.time,'time',lambda:plan['expires_at']+1)
            return value
        monkeypatch.setattr(static,'http_readback',late)
    with pytest.raises(ValueError):static.close(root,expected)
    assert (root/'closed.json').read_bytes()==original
