import json
import ast
import base64
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest


def test_source_chat_publication_uses_installed_authority_process_not_supervisor(tmp_path):
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/closure_agent.py'
    function = next(node for node in ast.parse(source.read_bytes()).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'source_chat_snapshot')
    calls = []
    snapshot = dict(sequence=7, expires_at=100, public_keys=['1'*128])
    def command(arguments):
        calls.append(arguments)
        return SimpleNamespace(stdout=json.dumps(snapshot).encode())
    scope = dict(__file__=str(source), Path=Path, json=json, guard=lambda: None, ROLE='RU',
                 closure=SimpleNamespace(static=SimpleNamespace(BASE=tmp_path)),
                 native=SimpleNamespace(command=command))
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), scope)
    assert scope['source_chat_snapshot']() == snapshot
    assert calls == [[str(tmp_path/'friends-access/venv/bin/python'), '-I', '-B',
                      str(source.with_name('capture_inputs.py')), 'chat-snapshot']]
    scope['ROLE'] = 'NL1'
    with pytest.raises(AssertionError):
        scope['source_chat_snapshot']()
    assert len(calls) == 1


def test_load_identity_can_execute_python_without_access_to_private_application_state(monkeypatch):
    if os.geteuid() != 0:
        pytest.skip('actual isolated UID boundary')
    import shutil
    monkeypatch.setitem(sys.modules, 'successor_agent', SimpleNamespace())
    monkeypatch.setitem(sys.modules, 'normal_gateway', SimpleNamespace(shared_directory=None))
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_load.py'
    spec = importlib.util.spec_from_file_location('physical_load_walk', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    with tempfile.TemporaryDirectory(prefix='fc-load-walk-', dir='/var/tmp') as location:
        parent = Path(location)
        parent.chmod(0o711)
        helper.ACCESS = parent/'private-access'
        interpreter = helper.ACCESS/'venv/bin/python-physical'
        interpreter.parent.mkdir(parents=True, mode=0o700)
        for path in (helper.ACCESS, helper.ACCESS/'venv', interpreter.parent):
            path.chmod(0o700)
        shutil.copyfile(Path(sys.executable).resolve(), interpreter)
        interpreter.chmod(0o755)
        configuration = helper.ACCESS/'venv/pyvenv.cfg'
        configuration.write_bytes(b'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n')
        configuration.chmod(0o600)
        private = helper.ACCESS/'private-state'
        private.write_bytes(b'private-data-not-readable-by-load')
        private.chmod(0o600)
        before = private.stat()
        command = [str(interpreter), '-I', '-B', '-c',
            'import os,sys;assert os.geteuid()==993 and os.getegid()==980 and os.getgroups()==[];'
            'assert not os.access(sys.argv[1],os.R_OK);'
            'assert not os.access(sys.argv[2],os.R_OK);print("EXECUTABLE_WITHOUT_PRIVATE_DATA_ACCESS")',
            str(private), str(helper.ACCESS)]
        def drop():
            os.setgroups([])
            os.setgid(980)
            os.setuid(993)
        with pytest.raises(PermissionError):
            subprocess.run(command, preexec_fn=drop, capture_output=True, timeout=5)
        helper.authorize_load_interpreter()
        observed = subprocess.run(command, preexec_fn=drop, capture_output=True, timeout=5)
        assert observed.returncode == 0, observed.stderr.decode()
        assert observed.stdout == b'EXECUTABLE_WITHOUT_PRIVATE_DATA_ACCESS\n'
        assert private.stat() == before


@pytest.mark.parametrize('changed', [False, True])
def test_normal_paid_publisher_stages_verified_root_owned_copy_without_changing_legacy(changed, tmp_path, monkeypatch):
    if os.geteuid() != 0:
        pytest.skip('root-owned isolated publisher inputs')
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_runtime.py'
    spec = importlib.util.spec_from_file_location('physical_normal_runtime', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    raw = b'isolated-accepted-paid-archive'
    checksum = hashlib.sha256(raw).hexdigest()
    legacy = tmp_path/'legacy.pyz'
    legacy.write_bytes(raw)
    legacy.chmod(0o664)
    os.chown(legacy, 1000, 1000)
    before = legacy.stat()
    entry = dict(sha256=checksum, uid=1000, gid=1000, mode=0o664,
        source=base64.b64encode(raw+b'changed' if changed else raw).decode())
    monkeypatch.setitem(helper.static.SOURCES, helper.static.LEGACY_PAID, checksum)
    monkeypatch.setitem(sys.modules, 'authority_inputs', SimpleNamespace(document=lambda path,name:
        dict(files={str(helper.static.BASE/helper.static.LEGACY_PAID): entry})))
    root = tmp_path/'target'
    root.mkdir(mode=0o700)
    if changed:
        with pytest.raises(AssertionError, match='NORMAL_PAID_ARCHIVE_PIN'):
            helper.paid_archive(root)
        assert not list(root.iterdir())
    else:
        binding = helper.paid_archive(root)
        copied = Path(binding['path'])
        assert copied.read_bytes() == raw and binding['sha256'] == checksum
        assert copied.stat().st_uid == 0 and copied.stat().st_mode & 0o777 == 0o600
    after = legacy.stat()
    assert all(getattr(before, field) == getattr(after, field) for field in
        ('st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


@pytest.mark.parametrize('remaining,accepted', [(120, True), (45, True), (44, False), (0, False), (121, False)])
def test_pending_chat_input_is_fresh_before_close_without_ttl_changes(tmp_path, remaining, accepted):
    if os.geteuid() != 0:
        pytest.skip('root-owned isolated preflight')
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_composition.py'
    spec = importlib.util.spec_from_file_location('physical_pending_input', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    path = tmp_path/'chat-snapshot.json'
    raw = json.dumps(dict(sequence=1, expires_at=1000000+remaining, public_keys=['1'*128])).encode()
    path.write_bytes(raw)
    if accepted:
        result = helper.pending_input(path, 1000000)
        assert result['remaining_seconds'] == remaining
        assert result['sha256'] == hashlib.sha256(raw).hexdigest()
    else:
        with pytest.raises((AssertionError, ValueError), match='TOO_OLD|Expired membership'):
            helper.pending_input(path, 1000000)
    assert path.read_bytes() == raw


@pytest.mark.parametrize('fault', [None, 'missing', 'plan', 'receipt'])
def test_deferred_route_configuration_does_not_authorize_closure(tmp_path, fault):
    if os.geteuid() != 0:
        pytest.skip('root-owned isolated preflight')
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_composition.py'
    spec = importlib.util.spec_from_file_location('physical_closure_preflight_gate', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.ROOT = tmp_path
    path = tmp_path/'canonical/finalizer/plan.json'
    path.parent.mkdir(parents=True, mode=0o700)
    common = dict(operation='isolated-original-operation', manifest_sha256='1'*64, expires_at=1000000)
    plan = dict(common, source_sha256='2'*64)
    binding = helper.store(path, plan)
    checked = helper.cohort.binding(plan, binding['sha256'], 'CLOSURE_SOURCE_GRAPH_VERIFIED_NOT_CLOSED')
    if fault == 'receipt': checked['result'] = 'ROUTES_READY_PREFLIGHT_PENDING'
    if fault != 'missing': helper.store(tmp_path/'closure-preflight.json', checked)
    if fault == 'plan': path.write_text(json.dumps(dict(plan, source_sha256='3'*64)))
    if fault is None:
        helper.require_closure_preflight(common)
    else:
        with pytest.raises((AssertionError, FileNotFoundError)):
            helper.require_closure_preflight(common)


@pytest.mark.parametrize('fault', [None, 'manual', 'stale', 'future', 'invocation', 'unit', 'exit', 'failed', 'running', 'clock-shape'])
def test_physical_renewal_requires_actual_completed_timer_invocation(monkeypatch, fault):
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_acceptance.py'
    spec = importlib.util.spec_from_file_location('physical_timer_acceptance', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    unit = 'fc-mesh-successor-physical-coordinator.service'
    timer = 'fc-mesh-successor-physical-coordinator.timer'
    service = dict(InvocationID='a'*32, TriggeredBy=timer, Result='success', ExecMainStatus='0',
        ActiveState='inactive', ExecMainStartTimestampMonotonic='100000000', ExecMainExitTimestampMonotonic='150000000')
    schedule = dict(Triggers=unit, LastTriggerUSecMonotonic='99999999')
    if fault == 'manual': schedule['LastTriggerUSecMonotonic'] = '0'
    elif fault == 'stale': schedule['LastTriggerUSecMonotonic'] = '89999999'
    elif fault == 'future': schedule['LastTriggerUSecMonotonic'] = '100000001'
    elif fault == 'invocation': service['InvocationID'] = 'b'*32
    elif fault == 'unit': schedule['Triggers'] = 'unrelated.service'
    elif fault == 'exit': service['ExecMainExitTimestampMonotonic'] = '99999998'
    elif fault == 'failed': service['ActiveState'] = 'failed'
    elif fault == 'running': service['ActiveState'] = 'activating'
    def command(arguments, timeout):
        assert timeout == 5
        if arguments[0] == '/usr/bin/busctl':
            assert arguments == ['/usr/bin/busctl', '--system', 'get-property', 'org.freedesktop.systemd1',
                '/org/freedesktop/systemd1/unit/fc_2dmesh_2dsuccessor_2dphysical_2dcoordinator_2etimer',
                'org.freedesktop.systemd1.Timer', 'LastTriggerUSecMonotonic']
            return b's 99999999\n' if fault == 'clock-shape' else ('t '+schedule['LastTriggerUSecMonotonic']+'\n').encode()
        assert arguments[:2] == ['/usr/bin/systemctl', 'show']
        assert arguments[2] in (unit, timer)
        value = service if arguments[2] == unit else dict(schedule, LastTriggerUSecMonotonic='1min 39.999999s')
        return ''.join(name+'='+value+'\n' for name, value in value.items()).encode()
    monkeypatch.setattr(helper.subprocess, 'check_output', command)
    intent = dict(process=dict(invocation_id='a'*32))
    if fault is None:
        assert helper.timer_invocation(intent)['timer'] == timer
    elif fault == 'running':
        assert helper.timer_invocation(intent) is None
    else:
        with pytest.raises(ValueError, match='CHECK_'):
            helper.timer_invocation(intent)


@pytest.mark.parametrize('fault', [None, 'owner', 'result', 'manifest', 'member', 'traversal'])
def test_physical_renewal_requires_intact_cleaned_archive(tmp_path, fault):
    if os.geteuid() != 0:
        pytest.skip('root-owned isolated acceptance records')
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_acceptance.py'
    spec = importlib.util.spec_from_file_location('physical_renewal_acceptance', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    operation = 'scheduled-1796954388-1234567890abcdef'
    archive = tmp_path/'archive'/operation
    archive.mkdir(parents=True, mode=0o700)
    member = archive/'receipt.json'
    member.write_bytes(b'actual-retained-receipt')
    manifest = {'receipt.json': hashlib.sha256(member.read_bytes()).hexdigest()}
    if fault == 'traversal':
        manifest['../other.json'] = '0'*64
    canonical = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    (archive/'archive-manifest.json').write_bytes(canonical)
    record = dict(result='CLEANED', manifest_sha256=hashlib.sha256(canonical).hexdigest())
    if fault == 'owner':
        (tmp_path/'owner.json').write_text('{}')
    elif fault == 'result':
        record['result'] = 'COMMITTED'
    elif fault == 'manifest':
        record['manifest_sha256'] = '0'*64
    elif fault == 'member':
        member.write_bytes(b'changed')
    (tmp_path/'completed.json').write_text(json.dumps({operation: record}))
    if fault is None:
        assert helper.completed(tmp_path, operation)['owner_present'] is False
    else:
        with pytest.raises(ValueError, match='CHECK_'):
            helper.completed(tmp_path, operation)


def test_gateway_uses_the_accepted_maintenance_archive_not_the_http_archive(tmp_path, monkeypatch):
    archive = Path(os.environ.get('FC_TEST_MAINTENANCE_ARCHIVE', '/nonexistent/accepted-maintenance-api.pyz'))
    if not archive.is_file():
        pytest.skip('accepted maintenance API archive not supplied')
    monkeypatch.setitem(sys.modules, 'successor_agent', SimpleNamespace())
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_gateway.py'
    spec = importlib.util.spec_from_file_location('physical_maintenance_archive', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.INPUT = tmp_path
    target = tmp_path/'maintenance-api.pyz'
    target.write_bytes(archive.read_bytes())
    assert helper.maintenance_archive() == archive.read_bytes()
    http_archive = Path(os.environ.get('FC_TEST_ARCHIVE', '/nonexistent/accepted-normal-api.pyz'))
    if http_archive.is_file():
        target.write_bytes(http_archive.read_bytes())
        with pytest.raises(ValueError, match='GATEWAY_MAINTENANCE_ARCHIVE_PIN'):
            helper.maintenance_archive()


@pytest.mark.parametrize('mode,uid,gid', [(0o755,0,0), (0o750,0,981), (0o1770,0,981), (0o750,0,980), (0o755,993,980)])
def test_shared_service_directories_survive_private_launcher_umask(tmp_path, monkeypatch, mode, uid, gid):
    if os.geteuid() != 0:
        pytest.skip('root-owned isolated service directories')
    monkeypatch.setitem(sys.modules, 'successor_agent', SimpleNamespace())
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_gateway.py'
    spec = importlib.util.spec_from_file_location('physical_normal_gateway', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    original = os.umask(0o077)
    try:
        path = tmp_path/'shared'
        helper.shared_directory(path, mode, uid=uid, gid=gid)
    finally:
        os.umask(original)
    assert helper.metadata(path) == dict(uid=uid, gid=gid, mode=mode)


@pytest.mark.parametrize('uid,mode,symlink,accepted', [(994, 0o600, False, True), (0, 0o600, False, False),
    (994, 0o640, False, False), (994, 0o600, True, False)])
def test_publisher_output_has_its_own_nonroot_integrity_boundary(tmp_path, monkeypatch, uid, mode, symlink, accepted):
    monkeypatch.setitem(sys.modules, 'successor_agent', SimpleNamespace())
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/normal_gateway.py'
    spec = importlib.util.spec_from_file_location('physical_publication', source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    path = tmp_path/'directory.json'
    path.write_bytes(b'{"version":1}\n')
    os.chown(path, uid, 981)
    path.chmod(mode)
    if symlink:
        link = tmp_path/'link.json'
        link.symlink_to(path)
        path = link
    if accepted:
        assert helper.publication_digest(path) == hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        with pytest.raises((ValueError, OSError)):
            helper.publication_digest(path)


def test_actual_normal_archive_seeds_complete_physical_capture_state(tmp_path):
    if os.geteuid() != 0:
        pytest.skip('root-owned isolated physical input preparation')
    archive = Path(os.environ.get('FC_TEST_ARCHIVE', '/nonexistent/accepted-normal-api.pyz'))
    if not archive.is_file():
        pytest.skip('accepted normal API archive not supplied')
    source = Path(__file__).resolve().parents[1]
    code = r'''
import base64,hashlib,json,sys
from pathlib import Path
source,archive,root=map(Path,sys.argv[1:])
sys.path.insert(0,str(source));sys.path.insert(0,str(archive))
sys.path.insert(0,str(source/'tests/fixtures/mesh_host_rpc'))
import capture_inputs as helper
from control.friends.access import Access
from control.friends.chat import ChatAccess
from cryptography import x509
from cryptography.hazmat.primitives import serialization
root.mkdir(mode=0o700)
access=root/'access';access.mkdir(mode=0o700)
Access(access/'access.db').initialize()
helper.ROOT=root;helper.ACCESS=access;helper.RESTRICTED=root/'source-authority';helper.NORMAL_API=archive
original_read=Path.read_text
def read(path,*args,**kwargs):
    if str(path)=='/etc/fc-fixture-role':return 'RU\n'
    if str(path)=='/etc/hostname':return 'fc-physical-ru\n'
    return original_read(path,*args,**kwargs)
Path.read_text=read
original_command=helper.subprocess.check_output
helper.subprocess.check_output=lambda args,**kwargs: b'[]' if args==['ip','-j','route'] else original_command(args,**kwargs)
helper.seed()
restricted=helper.RESTRICTED
issuer=serialization.load_pem_private_key((restricted/'issuer.key').read_bytes(),password=None)
crl=x509.load_pem_x509_crl((restricted/'revocations.pem').read_bytes())
issuer.public_key().verify(crl.signature,crl.tbs_certlist_bytes)
business=json.loads((root/'normal-business.json').read_bytes())
assert business['wall_clock_modified'] is False and business['production_materials'] is False
for role in ('NL1','NL2'):
    material=json.loads((root/'normal-crypto'/(role+'-gateway.json')).read_bytes())
    assert set(material)=={'authority','certificate','private_key','revocations','family','gateway','minimum_revision','minimum_crl'}
    leaf=x509.load_pem_x509_certificate(material['certificate'].encode())
    issuer.public_key().verify(leaf.signature,leaf.tbs_certificate_bytes)
    key=serialization.load_pem_private_key(material['private_key'].encode(),password=None)
    assert key.public_key().public_bytes_raw()==leaf.public_key().public_bytes_raw()
    assert (leaf.not_valid_after_utc-leaf.not_valid_before_utc).total_seconds()==14400
    assert material['gateway']==business['gateway_ids']['NL' if role=='NL1' else 'NL2']
    assert key.public_key().public_bytes_raw()!=issuer.public_key().public_bytes_raw()
with Access(access/'access.db').db() as database:
    assert database.execute('SELECT COUNT(*) FROM devices WHERE revoked=0').fetchone()[0]==1
    assert database.execute('SELECT COUNT(*) FROM chat_bindings').fetchone()[0]==1
    assert database.execute("SELECT phase FROM restricted_owner_handoff_operations WHERE operation='fixture-retained-handoff'").fetchone()[0]=='CLEANED'
snapshot=helper.chat_snapshot()
assert snapshot['sequence']==1 and len(snapshot['public_keys'])==1
with Access(access/'access.db').db() as database:
    assert database.execute('SELECT value FROM chat_sequence WHERE id=1').fetchone()[0]==snapshot['sequence']
import sqlite3
copied=root/'captured-access.db'
with sqlite3.connect('file:'+str(access/'access.db')+'?mode=ro',uri=True) as database,sqlite3.connect(copied) as destination:
    database.backup(destination)
successor=ChatAccess(Access(copied)).snapshot()
assert successor['sequence']==snapshot['sequence']+1
assert successor['public_keys']==snapshot['public_keys']
try:helper.chat_snapshot()
except AssertionError as error:assert str(error)=='SOURCE_CHAT_PUBLICATION_ALREADY_PREPARED_NO_REPLAY'
else:raise AssertionError('source snapshot must not be replayed')
print(json.dumps(dict(result='ACTUAL_NORMAL_CRYPTO_AND_RETAINED_IDENTITY_PASS',gateways=2,identity_count=1)))
'''
    result = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(source), str(archive), str(tmp_path/'seed')],
        capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode()[-2000:]
    assert json.loads(result.stdout)['result'] == 'ACTUAL_NORMAL_CRYPTO_AND_RETAINED_IDENTITY_PASS'
