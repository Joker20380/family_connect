import json
import os
from pathlib import Path
import signal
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


@pytest.fixture
def legacy_cohort(cohort, tmp_path):
    _, _, plan, _, _, _ = cohort
    plan['schema'] = 'fc-mesh-static-close-plan-v2'
    paid = Path(plan['files'][static.LEGACY_PAID]['path'])
    os.chown(paid, 1000, 1000)
    paid.chmod(0o664)
    os.chown(static.BASE, 1000, 1000)
    static.BASE.chmod(0o775)
    for name, binding in list(plan['files'].items()):
        before = static.metadata(Path(binding['path']).lstat())
        plan['files'][name] = dict(path=binding['path'], sha256=binding['sha256'], before=before,
                                  after=static.CLOSED_METADATA if name == static.LEGACY_PAID else before)
    plan['parents'] = {}
    for name in static.SOURCES:
        for path in (static.BASE/name).parents:
            info = path.lstat()
            before = static.metadata(info)
            after = dict(uid=0, gid=1000, mode=0o755) if path == static.BASE else before
            plan['parents'][str(path)] = dict(before=before, after=after, device=info.st_dev, inode=info.st_ino)
    path = tmp_path/'legacy-plan.json'
    http.save(path, plan)
    expected = http.digest(path.read_bytes())
    root = tmp_path/'legacy-operation'
    static.prepare(root, path, expected)
    return root, expected, plan, paid


@pytest.fixture
def alternate_cohort(legacy_cohort, tmp_path, monkeypatch):
    _, _, plan, _ = legacy_cohort
    plan = json.loads(json.dumps(plan))
    plan['schema'] = 'fc-mesh-static-close-plan-v3'
    sources = {}
    for name in static.ALTERNATE_SOURCES:
        path = static.BASE/name
        path.write_text('raise RuntimeError("synthetic alternate dispatcher")\n')
        before = static.legacy_metadata(name) or dict(uid=0, gid=0, mode=0o644)
        os.chown(path, before['uid'], before['gid'])
        path.chmod(before['mode'])
        sources[name] = http.digest(path.read_bytes())
        plan['files'][name] = dict(path=str(path), sha256=sources[name], before=before,
            after=static.CLOSED_METADATA if static.legacy_metadata(name) is not None else before)
    monkeypatch.setattr(static, 'ALTERNATE_SOURCES', sources)
    path = tmp_path/'alternate-plan.json'
    http.save(path, plan)
    expected = http.digest(path.read_bytes())
    root = tmp_path/'alternate-operation'
    static.prepare(root, path, expected)
    return root, expected, plan


def test_finite_alternates_close_with_exact_legacy_metadata(alternate_cohort):
    root, expected, plan = alternate_cohort
    assert len(plan['files']) == 15
    originals = {name: Path(binding['path']).read_bytes() for name, binding in plan['files'].items()}
    for name in static.ALTERNATE_SOURCES:
        if static.legacy_metadata(name) is not None:
            with pytest.raises(ValueError, match='INPUT_BINDING'):
                static.read(plan['files'][name]['path'])
    result = static.close(root, expected)
    assert result['result'] == 'STATIC_ADMISSION_CLOSED'
    assert result['loaded_workloads'] == result['downstream_effects'] == 'NOT_ATTESTED'
    for name, binding in plan['files'].items():
        path = Path(binding['path'])
        assert static.metadata(path.stat()) == binding['after']
        assert (root/'originals'/http.digest(name.encode())).read_bytes() == originals[name]
        dispatch = subprocess.run([sys.executable, '-I', str(path)], capture_output=True)
        assert dispatch.returncode == 75 and b'MESH_OLD_OWNER_CLOSED' in dispatch.stderr
    before = {path: (path.read_bytes(), path.stat().st_ino) for path in root.rglob('*') if path.is_file()}
    assert static.close(root, expected) == result
    assert before == {path: (path.read_bytes(), path.stat().st_ino) for path in root.rglob('*') if path.is_file()}


@pytest.mark.parametrize('point', ['private-paid-transport-v2/friends-http.pyz',
                                  'private-paid-transport-v2/paid-operator.pyz', 'terminal'])
def test_alternate_sigkill_replacement_preserves_completed_paths(alternate_cohort, monkeypatch, point):
    root, expected, plan = alternate_cohort
    original_replace, original_save = os.replace, static.save
    def replace(source, target):
        original_replace(source, target)
        if str(target) == str(static.BASE/point):
            os.kill(os.getpid(), signal.SIGKILL)
    def save(path, value):
        original_save(path, value)
        if point == 'terminal' and path == root/'closed.json':
            os.kill(os.getpid(), signal.SIGKILL)
    with monkeypatch.context() as patches:
        patches.setattr(os, 'replace', replace)
        patches.setattr(static, 'save', save)
        child = os.fork()
        if child == 0:
            static.close(root, expected)
            os._exit(10)
        _, status = os.waitpid(child, 0)
        assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    retained = {name: Path(binding['path']).stat().st_ino for name, binding in plan['files'].items()
                if Path(binding['path']).read_bytes() == static.closed_bytes(name, plan['operation'], plan['manifest_sha256'])}
    assert retained
    assert static.close(root, expected)['result'] == 'STATIC_ADMISSION_CLOSED'
    assert retained == {name: Path(plan['files'][name]['path']).stat().st_ino for name in retained}
    assert static.close(root, expected)['result'] == 'STATIC_ADMISSION_CLOSED'


@pytest.mark.parametrize('fault', ['missing', 'extra', 'wrong-owner', 'wrong-hash', 'old-schema'])
def test_alternate_manifest_cannot_broaden_legacy_read(alternate_cohort, tmp_path, fault):
    _, _, plan = alternate_cohort
    plan = json.loads(json.dumps(plan))
    name = 'private-paid-transport-v2/paid-operator.pyz'
    if fault == 'missing':
        plan['files'].pop(name)
    elif fault == 'extra':
        plan['files']['unrelated.pyz'] = plan['files'][name]
    elif fault == 'wrong-owner':
        plan['files'][name]['before']['uid'] = 1
    elif fault == 'wrong-hash':
        plan['files'][name]['sha256'] = '0'*64
    else:
        plan['schema'] = 'fc-mesh-static-close-plan-v2'
    path = tmp_path/'bad-alternate-plan.json'
    http.save(path, plan)
    with pytest.raises(ValueError):
        static.load_plan(path, http.digest(path.read_bytes()))


@pytest.mark.parametrize('name', ['private-paid-transport-v2/friends-http.pyz',
                                'private-paid-transport-v2/paid-operator.pyz'])
def test_alternate_completed_repeat_rejects_restored_writable_mode(alternate_cohort, name):
    root, expected, plan = alternate_cohort
    static.close(root, expected)
    path = Path(plan['files'][name]['path'])
    path.chmod(0o664)
    with pytest.raises(ValueError, match='INPUT_BINDING'):
        static.close(root, expected)


def test_legacy_metadata_transition_preserves_original_and_paid_watch_access(legacy_cohort):
    root, expected, plan, paid = legacy_cohort
    original = paid.read_bytes()
    with pytest.raises(ValueError, match='INPUT_BINDING'):
        static.read(paid)
    watch = paid.parent/'paid-watch-unrelated'
    watch.write_bytes(b'preserved independent paid-watch')
    before = watch.stat()
    result = static.close(root, expected)
    assert result['result'] == 'STATIC_ADMISSION_CLOSED'
    assert static.metadata(paid.stat()) == static.CLOSED_METADATA
    assert static.metadata(static.BASE.stat()) == dict(uid=0, gid=1000, mode=0o755)
    assert (root/'originals'/http.digest(static.LEGACY_PAID.encode())).read_bytes() == original
    assert json.loads((root/'plan.json').read_bytes())['files'][static.LEGACY_PAID]['before'] == static.LEGACY_METADATA
    assert json.loads((root/'parent-intent.json').read_bytes())['parents'] == plan['parents']
    assert watch.stat() == before and watch.read_bytes() == b'preserved independent paid-watch'
    descriptor = os.open(static.BASE, os.O_RDONLY | os.O_DIRECTORY)
    try:
        child = os.fork()
        if child == 0:
            try:
                os.setgroups([])
                os.setgid(1000)
                os.setuid(1000)
                assert os.getresuid() == os.getresgid() == (1000, 1000, 1000) and not os.getgroups()
            except BaseException:
                os._exit(2)
            try:
                os.open('unowned', os.O_CREAT | os.O_WRONLY, dir_fd=descriptor)
            except PermissionError:
                os._exit(0)
            except BaseException:
                os._exit(3)
            os._exit(4)
        _, status = os.waitpid(child, 0)
    finally:
        os.close(descriptor)
    assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0
    assert not (static.BASE/'unowned').exists()
    retained = {path: path.read_bytes() for path in root.rglob('*') if path.is_file()}
    assert static.close(root, expected) == result
    assert retained == {path: path.read_bytes() for path in root.rglob('*') if path.is_file()}


@pytest.mark.parametrize('point', ['parent-chown', 'legacy-replace', 'terminal'])
def test_legacy_sigkill_replacement_controller_and_completed_repeat(legacy_cohort, monkeypatch, point):
    root, expected, plan, paid = legacy_cohort
    replace, chown, save = os.replace, os.fchown, static.save
    def killed():
        os.kill(os.getpid(), signal.SIGKILL)
    def replace_and_die(source, target):
        replace(source, target)
        if target == paid:
            killed()
    def chown_and_die(descriptor, uid, gid):
        chown(descriptor, uid, gid)
        killed()
    def save_and_die(path, value):
        save(path, value)
        if path.name == 'closed.json':
            killed()
    with monkeypatch.context() as patch:
        if point == 'parent-chown':
            patch.setattr(static.os, 'fchown', chown_and_die)
        elif point == 'legacy-replace':
            patch.setattr(static.os, 'replace', replace_and_die)
        else:
            patch.setattr(static, 'save', save_and_die)
        child = os.fork()
        if child == 0:
            static.close(root, expected)
            os._exit(99)
        _, status = os.waitpid(child, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    assert (root/'close-intent.json').exists() and (root/'parent-intent.json').exists()
    inode = paid.stat().st_ino
    result = static.close(root, expected)
    if point != 'parent-chown':
        assert paid.stat().st_ino == inode
    assert static.close(root, expected) == result
    assert static.observe(root, expected)['result'] == 'STATIC_ADMISSION_CLOSED'


@pytest.mark.parametrize('fault', ['legacy-mode', 'legacy-owner', 'legacy-bytes', 'parent-mode', 'parent-inode'])
def test_legacy_prestate_or_parent_drift_never_yields_closed(legacy_cohort, fault):
    root, expected, _, paid = legacy_cohort
    if fault == 'legacy-mode':
        paid.chmod(0o660)
    elif fault == 'legacy-owner':
        os.chown(paid, 1001, 1000)
    elif fault == 'legacy-bytes':
        paid.write_bytes(b'different installed generation')
    elif fault == 'parent-mode':
        static.BASE.chmod(0o777)
    else:
        moved = static.BASE.with_name('different-parent')
        static.BASE.rename(moved)
        static.BASE.mkdir()
    with pytest.raises((ValueError, FileNotFoundError)):
        static.close(root, expected)
    assert not (root/'closed.json').exists()


@pytest.mark.parametrize('target', ['legacy', 'parent'])
def test_legacy_postclose_guard_requires_permanent_protected_metadata(legacy_cohort, target):
    root, expected, _, paid = legacy_cohort
    static.close(root, expected)
    terminal = (root/'closed.json').read_bytes()
    if target == 'legacy':
        os.chown(paid, 1000, 1000)
        paid.chmod(0o664)
    else:
        static.BASE.chmod(0o775)
    with pytest.raises(ValueError):
        static.close(root, expected)
    assert (root/'closed.json').read_bytes() == terminal
