import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import subprocess
import time
import zipfile

import pytest

from scripts import mesh_successor_receiver as receiver

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='isolated root-owned receiver fixture')


def write(path, value):
    raw = value if isinstance(value, bytes) else receiver.canonical(value)+b'\n'
    path.write_bytes(raw)
    path.chmod(0o600)
    return receiver.pin(path)


def test_executable_pin_is_not_limited_to_json_document_size(tmp_path):
    executable = tmp_path/'native-runtime'
    raw = b'x'*(3*1024*1024)
    executable.write_bytes(raw)
    executable.chmod(0o700)
    binding = receiver.pin(executable)
    assert binding == dict(path=str(executable), sha256=hashlib.sha256(raw).hexdigest())
    assert receiver.pinned(binding) == raw
    with pytest.raises(ValueError, match='INPUT_BINDING'):
        receiver.read(executable)


@pytest.mark.parametrize('defect', ['oversize', 'writable', 'hardlink'])
def test_executable_pin_preserves_bounded_trusted_file_requirements(tmp_path, defect):
    executable = tmp_path/'native-runtime'
    executable.write_bytes(b'isolated runtime input')
    executable.chmod(0o700)
    if defect == 'oversize':
        with executable.open('r+b') as stream:
            stream.truncate(32*1024*1024+1)
    elif defect == 'writable':
        executable.chmod(0o720)
    else:
        os.link(executable, tmp_path/'second-link')
    with pytest.raises(ValueError, match='INPUT_BINDING'):
        receiver.pin(executable)


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    machine = tmp_path/'machine-id'
    write(machine, b'a'*32+b'\n')
    monkeypatch.setattr(receiver, 'MACHINE', machine)
    root = tmp_path/'receivers'
    root.mkdir(mode=0o700)
    python = receiver.pin(Path(sys.executable).resolve())
    library = io.BytesIO()
    with zipfile.ZipFile(library, 'w') as archive:
        archive.writestr('fixture.py', 'VALUE = 1\n')
    pairs, endpoints = {}, {}
    for role in (*receiver.RECEIVERS, 'chat'):
        location = root/role
        location.mkdir(mode=0o700)
        native = write(location/'native.py', ('from pathlib import Path\nPath('+repr(str(location/'effect'))+
                       ').write_bytes(b"actual child effect")\n').encode())
        paid = write(location/'paid.pyz', library.getvalue()) if role != 'chat' else None
        if role != 'chat':
            pairs[role] = (native['sha256'], paid['sha256'])
        else:
            monkeypatch.setattr(receiver.capture_mailbox, 'NATIVE', native['sha256'])
            monkeypatch.setattr(receiver.capture_mailbox, 'IMPORTS', ())
        gate = str(location/'gate')
        binding = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=gate, native=native,
                       imports=[], python=python) if role == 'chat' else dict(schema=1, kind='awg-register',
                       capture_gate=gate, entry_path=native['path'], entry_sha256=native['sha256'], libraries=[paid])
        entry = str(location/'entry.py')
        public = base64.b64encode(('public-'+role).encode()).decode()
        line = f'restrict,command="{python["path"]} -I -B {entry}" ssh-ed25519 {public} fixture'
        key = write(location/'authorized_keys', (line+'\n').encode())
        key.update(line_sha256=receiver.digest(line.encode()), fingerprint='SHA256:'+base64.b64encode(
            hashlib.sha256(base64.b64decode(public)).digest()).decode().rstrip('='))
        old = location/'old-gate'
        old.mkdir(mode=0o700)
        write(old/'receiver-closed.json', dict(operation='native-successor-test', manifest_sha256='a'*64))
        endpoints[role] = dict(kind='chat-sync' if role == 'chat' else 'awg-register', entrypoint=entry,
            native=native, paid=paid, binding=write(location/'binding.json', binding),
            policy=write(location/'policy.json', dict(schema=1, generation='successor-'+role.lower(), capture_gate=gate)),
            gate=gate, old_gate=str(old), old_entrypoint=str(location/'old.py'), key=key, view=None,
            route=dict(host='127.0.0.1', port=22, user='root', identity=write(location/'private-key', b'private fixture'),
                       known_hosts=write(location/'hosts', b'known fixture'), command='chat-sync' if role == 'chat' else 'register'))
    monkeypatch.setattr(receiver, 'RECEIVERS', pairs)
    plan = dict(schema=receiver.SCHEMA, root=str(root), source_sha256=receiver.pin(receiver.__file__)['sha256'],
        machine_id=receiver.MACHINE.read_text().strip(), boot_id=receiver.BOOT.read_text().strip(), python=python,
        dependencies=receiver.dependencies(), endpoints=endpoints)
    path = root/'plan.json'
    checksum = write(path, plan)['sha256']
    receiver.prepare(path, checksum)
    target = tmp_path/'target'
    target.mkdir(mode=0o700)
    runtime_root = tmp_path/'runtime'
    runtime_root.mkdir(mode=0o700)
    mapping = write(target/'mapping.json', dict(schema='fc-mesh-normal-api-mapping-v1',
        operation='native-successor-test', activation_permitted=False, plan_sha256='c'*64,
        capture_sha256='d'*64, projection_sha256='e'*64))
    applied = write(target/'applied.json', dict(operation='native-successor-test', result='TARGET_APPLIED_INACTIVE',
        activation_permitted=False, configuration_sha256=mapping['sha256'], plan_sha256='c'*64, capture_sha256='d'*64))
    names = dict(RU='gateway-ru', NL1='nl-amsterdam-1', NL2='nl-amsterdam-2')
    paid_commands = write(target/'commands.json', {node: receiver.route_command(endpoints[role]['route'])
                                                 for role, node in names.items()})
    local, chat = endpoints['NL1'], endpoints['chat']['route']
    config = dict(schema='fc-mesh-normal-target-v1', root=str(runtime_root), target_root=str(target),
        mapping=mapping, machine_id=plan['machine_id'], unit_prefix='fc-mesh-successor-test',
        successor_receiver=dict(script=receiver.pin(receiver.__file__), plan=dict(path=str(path), sha256=checksum)),
        api_bindings=dict(registration_entry=receiver.pin(local['entrypoint']), registration_key=local['route']['identity'],
                          registration_hosts=local['route']['known_hosts']),
        publishers=dict(chat=dict(bindings={'chat-sync-key': chat['identity'], 'chat-known-hosts': chat['known_hosts'],
            'chat-node.json': write(target/'chat.json', {'host': chat['host']})}), paid=dict(commands=paid_commands)))
    config_pin = write(runtime_root/'config.json', config)
    runtime = dict(schema='fc-mesh-transfer-operation-v1', operation='native-successor-test', manifest_sha256='a'*64,
        expires_at=int(time.time())+120, pinnedconfigs=dict(normal_target=config_pin),
        source_sha256=receiver.pin(Path(receiver.__file__).with_name('mesh_normal_target.py'))['sha256'])
    runtime_path = runtime_root/'plan.json'
    runtime_pin = write(runtime_path, runtime)['sha256']
    snapshot = dict(capture_plan_sha256='c'*64, capture_sha256='d'*64, projection_sha256='e'*64,
        configuration_sha256=mapping['sha256'], applied_sha256=applied['sha256'], runtime_sha256=config_pin['sha256'],
        machine_id=plan['machine_id'])
    effect = receiver.digest(receiver.canonical(dict(operation=runtime['operation'], plan_sha256=runtime_pin,
                                                     config_sha256=config_pin['sha256'])))
    permit = dict(schema='fc-mesh-successor-admission-v1', operation=runtime['operation'], manifest_sha256='a'*64,
        expires_at=runtime['expires_at'], plan_sha256=runtime_pin, operation_plan_sha256='b'*64, effect_id=effect,
        activation_permitted=True, snapshot=snapshot)
    permit_path = tmp_path/'permit.json'
    permit_pin = write(permit_path, permit)['sha256']
    claim = tmp_path/'claim.json'
    write(claim, dict(permit, successor='NL1', plan_sha256='b'*64))
    monkeypatch.setattr(receiver, 'AUTHORITY', claim)
    return dict(root=root, plan=plan, path=path, pin=checksum, runtime=runtime, runtime_path=runtime_path,
        runtime_pin=runtime_pin, runtime_root=runtime_root, config=config, config_pin=config_pin,
        admission=permit, admission_path=permit_path, admission_pin=permit_pin, claim=claim)


def activate(prepared):
    return receiver.activate(prepared['path'], prepared['pin'], prepared['runtime_path'], prepared['runtime_pin'],
                             prepared['admission_path'], prepared['admission_pin'])


def snapshot(root):
    return {str(path): (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
            for path in root.rglob('*') if path.is_file()}


def test_prepared_wrappers_are_inactive_and_status_does_not_mutate(prepared, monkeypatch):
    before = snapshot(prepared['root'])
    assert receiver.observe(prepared['path'], prepared['pin'])['result'] == 'INACTIVE'
    assert snapshot(prepared['root']) == before
    monkeypatch.setenv('SSH_CONNECTION', '127.0.0.1 1 127.0.0.1 22')
    monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'register')
    with pytest.raises(FileNotFoundError):
        receiver.dispatch(prepared['path'], prepared['pin'], 'RU')
    assert not (prepared['root']/'RU/effect').exists()


def test_actual_native_child_requires_both_exact_permit_and_mapped_writer(prepared, monkeypatch):
    result = activate(prepared)
    assert result['result'] == 'ACTIVE' and result['admission_sha256'] == prepared['admission_pin']
    monkeypatch.setenv('SSH_CONNECTION', '127.0.0.1 1 127.0.0.1 22')
    monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'register')
    with pytest.raises(FileNotFoundError):
        receiver.dispatch(prepared['path'], prepared['pin'], 'RU')
    write(prepared['runtime_root']/'activation.json', dict(operation=prepared['runtime']['operation'],
        plan_sha256=prepared['runtime_pin'], effect_id=result['effect_id'], admission_sha256=prepared['admission_pin']))
    receiver.dispatch(prepared['path'], prepared['pin'], 'RU')
    assert (prepared['root']/'RU/effect').read_bytes() == b'actual child effect'
    assert not list((prepared['root']/'RU/gate/pending').iterdir())
    assert (prepared['root']/'RU/old-gate/receiver-closed.json').exists()


@pytest.mark.parametrize('field', ['operation', 'manifest_sha256', 'plan_sha256', 'effect_id', 'snapshot', 'expires_at'])
def test_changed_permit_never_activates(prepared, field):
    value = dict(prepared['admission'])
    value[field] = 0 if field == 'expires_at' else {} if field == 'snapshot' else 'f'*64
    prepared['admission_pin'] = write(prepared['admission_path'], value)['sha256']
    with pytest.raises(ValueError, match='EXACT_SEPARATE_ADMISSION'):
        activate(prepared)
    assert not (prepared['root']/'active.json').exists()


def test_foreign_canonical_claim_never_activates(prepared):
    write(prepared['claim'], dict(prepared['admission'], successor='NL1', plan_sha256='f'*64))
    with pytest.raises(ValueError, match='CANONICAL_EXCLUSIVE_CLAIM'):
        activate(prepared)


def test_removing_old_permanent_gate_refuses_new_active_route(prepared):
    activate(prepared)
    (prepared['root']/'chat/old-gate/receiver-closed.json').unlink()
    with pytest.raises(FileNotFoundError):
        receiver.observe(prepared['path'], prepared['pin'])


def test_partial_activation_is_unknown_readonly_and_never_replayed(prepared, monkeypatch):
    original = receiver.save
    def failing(path, value):
        if Path(path).name == 'active.json':
            raise OSError('injected before active')
        original(path, value)
    monkeypatch.setattr(receiver, 'save', failing)
    with pytest.raises(OSError, match='injected'):
        activate(prepared)
    before = snapshot(prepared['root'])
    result = receiver.observe(prepared['path'], prepared['pin'])
    assert result['result'] == 'UNKNOWN' and result['replay_permitted'] is False
    with pytest.raises(ValueError, match='ACTIVATION_UNKNOWN'):
        activate(prepared)
    assert snapshot(prepared['root']) == before


def test_changed_forced_key_source_refuses_before_native_effect(prepared):
    endpoint = prepared['plan']['endpoints']['RU']
    write(Path(endpoint['key']['path']), b'unbound extra key\n')
    with pytest.raises(ValueError):
        activate(prepared)
    assert not (prepared['root']/'RU/effect').exists()


def test_changed_dependency_refuses_before_activation(prepared, monkeypatch):
    monkeypatch.setattr(receiver, 'dependencies', lambda: [])
    with pytest.raises(ValueError, match='DEPENDENCY_PINS'):
        activate(prepared)


def test_local_mode_cannot_be_used_by_wrong_role_or_ssh(prepared, monkeypatch):
    with pytest.raises(ValueError, match='LOCAL_API_ONLY'):
        receiver.dispatch(prepared['path'], prepared['pin'], 'RU', local=True)
    monkeypatch.setenv('SSH_CONNECTION', '127.0.0.1 1 127.0.0.1 22')
    with pytest.raises(ValueError, match='LOCAL_API_ONLY'):
        receiver.dispatch(prepared['path'], prepared['pin'], 'NL1', local=True)


def test_fresh_contract_cannot_alias_old_gate(prepared):
    plan = prepared['plan']
    plan['endpoints']['RU']['gate'] = plan['endpoints']['RU']['old_gate']
    write(prepared['path'], plan)
    with pytest.raises(ValueError, match='DISJOINT_GATE_REQUIRED'):
        receiver.endpoint_read(plan, 'RU', installed=False)
    assert not (prepared['root']/'active.json').exists()


def test_outdated_runtime_source_never_admits(prepared):
    runtime = dict(prepared['runtime'], source_sha256='f'*64)
    prepared['runtime_pin'] = write(prepared['runtime_path'], runtime)['sha256']
    with pytest.raises(ValueError, match='RUNTIME_SCHEMA_SOURCE'):
        activate(prepared)


def test_source_changed_between_prepare_and_activate_refuses(prepared):
    endpoint = prepared['plan']['endpoints']['RU']
    write(Path(endpoint['native']['path']), b'raise SystemExit(0)\n')
    with pytest.raises(ValueError):
        activate(prepared)


def test_old_sender_route_is_rejected_even_with_new_contract(prepared):
    config = json.loads(json.dumps(prepared['config']))
    config['api_bindings']['registration_key'] = dict(path='/old/client-key', sha256='f'*64)
    with pytest.raises(ValueError, match='API_ROUTE_BINDING'):
        receiver.runtime_routes(prepared['plan'], config)


def test_cli_checks_dependencies_before_import(tmp_path):
    code = tmp_path/'code'
    (code/'scripts').mkdir(parents=True, mode=0o700)
    (code/'control').mkdir(mode=0o700)
    script = code/'scripts/mesh_successor_receiver.py'
    write(script, Path(receiver.__file__).read_bytes())
    dependencies = []
    for name in receiver.DEPENDENCIES:
        dependencies.append(write(code/name, b'\n'))
    target = tmp_path/'forbidden-effect'
    write(code/'control/capture_gate.py', ('from pathlib import Path\nPath('+repr(str(target))+').touch()\n').encode())
    plan = write(code/'plan.json', dict(dependencies=dependencies))
    result = subprocess.run([sys.executable, '-I', str(script), '--plan', plan['path'], '--plan-sha256',
        plan['sha256'], 'observe'], capture_output=True, timeout=5)
    assert result.returncode != 0 and b'BOOTSTRAP_SOURCE_CHANGED' in result.stderr
    assert not target.exists()
