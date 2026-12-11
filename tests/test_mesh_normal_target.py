import datetime
import base64
import hashlib
import http.client
import importlib.util
import inspect
import json
import os
from pathlib import Path
import pwd
import signal
import socket
import stat
import sqlite3
import ssl
import subprocess
import sys
import time
import zipfile
from types import SimpleNamespace

import pytest

from scripts import mesh_normal_target as target


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / 'deploy/friends/mesh-successor/runner.py'
ARCHIVE = Path(os.environ.get('FC_TEST_ARCHIVE', '/mnt/data/family-connect-work/owner-home/.local/state/'
              'fc-mesh-transfer-20261203-1600/http-placement-candidate/friends-http.pyz'))


def runner_module():
    specification = importlib.util.spec_from_file_location('successor_runner', RUNNER)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def store(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    target.save(path, value)
    return dict(path=str(path), sha256=target.digest(path.read_bytes()))


def certificate(root):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = datetime.datetime.now(datetime.timezone.utc)
    leaf = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]), critical=False)
            .sign(key, hashes.SHA256()))
    (root / 'fullchain.pem').write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    (root / 'privkey.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                    serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    for path in root.iterdir():
        path.chmod(0o600)


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    if os.geteuid() != 0:
        pytest.skip('root identity/filesystem qualification runs in isolated container')
    machine = tmp_path / 'machine-id'
    machine.write_text('a' * 32)
    monkeypatch.setattr(target, 'MACHINE_ID', machine)
    state = tmp_path / 'target'
    mapping = dict(schema='fc-mesh-normal-api-mapping-v1', operation='successor-fixture-123456',
                   activation_permitted=False, plan_sha256='1' * 64, capture_sha256='2' * 64,
                   projection_sha256='3' * 64, root='state/access', notices_export='state/notices.json',
                   physical_gateway='185.10.158.212')
    mapping_pin = store(state / 'config/normal-api.json', mapping)
    store(state / 'applied.json', dict(operation=mapping['operation'], plan_sha256=mapping['plan_sha256'],
          capture_sha256=mapping['capture_sha256'], result='TARGET_APPLIED_INACTIVE',
          activation_permitted=False, configuration_sha256=mapping_pin['sha256']))
    (state / 'state/access').mkdir(parents=True)
    (state / 'state/restricted').mkdir()
    (state / 'state/access/access.db').write_bytes(b'isolated')
    archive = tmp_path / 'friends.pyz'
    from control import capture_gate
    with zipfile.ZipFile(archive, 'w') as bundle:
        bundle.writestr('control/capture_gate.py', inspect.getsource(capture_gate))
    monkeypatch.setattr(target, 'ARCHIVE_SHA256', target.digest(archive.read_bytes()))
    runtime = {}
    for name in ('node.py', 'runtime_controller.py', 'production_controller.py', 'production_transport.py',
                 'scheduled_evaluate.py'):
        source = tmp_path / name
        source.write_bytes(b'pass\n')
        runtime[name] = dict(path=str(source), sha256=target.digest(source.read_bytes()))
    source_files = {name: entry['sha256'] for name, entry in runtime.items()}
    barrier = ['fc-mesh-successor-fixture-' + name for name in
               ('api.service', 'chat.timer', 'chat.service', 'directory.timer', 'directory.service')]
    def fixture_file(name, raw=b'isolated unit-test input'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return dict(path=str(path), sha256=target.digest(raw))

    gateways = dict(NL='a' * 64, NL2='b' * 64)
    primary = dict(key=str(tmp_path / 'nl-key'), known_hosts=str(tmp_path / 'known-hosts'), target='native@nl1')
    secondary = dict(key=str(tmp_path / 'nl2-key'), known_hosts=str(tmp_path / 'known-hosts'), target='native@nl2')
    chat_script = fixture_file('chat-sync.py')
    paid_archive = fixture_file('paid-reconcile.pyz')
    monkeypatch.setattr(target, 'CHAT_SHA256', chat_script['sha256'])
    monkeypatch.setattr(target, 'PAID_SHA256', paid_archive['sha256'])
    publishers = dict(chat=dict(script=chat_script,
        imports={name: fixture_file('imports/' + name, b'pass\n') for name in
                 ('control/__init__.py', 'control/friends/__init__.py', 'control/friends/chat_sync.py',
                  'control/friends/chat.py', 'control/friends/access.py')},
        bindings={name: fixture_file(name) for name in ('chat-node.json', 'chat-sync-key', 'chat-known-hosts')}),
        paid=dict(archive=paid_archive, commands=store(tmp_path / 'paid.json', {})),
        directory=dict(routes=store(tmp_path / 'routes.json', dict(schema=1, gateways={
            'nl-amsterdam-1': dict(gateway=gateways['NL'], ssh=primary),
            'nl-amsterdam-2': dict(gateway=gateways['NL2'], ssh=secondary)}))))
    node = store(tmp_path / 'node.json', dict(role='RU', live=str(state / 'state/restricted'),
         database=str(state / 'state/access/access.db'), state=str(state / 'state/node'),
         anchor=str(state / 'state/restricted/anchor'), source_files=source_files,
         service_units=barrier, gateway_slot='RU', gateway_ids=gateways,
         api_archive=str(archive), api_sha256=target.digest(archive.read_bytes()),
         source_sha256=target.digest(target.canonical(source_files))))
    coordinator = store(tmp_path / 'coordinator.json', dict(schema=2, coordinator_state=str(state / 'state/coordinator'),
                        approved_leaf_crl_schedule=True, ssh=primary, secondary=dict(ssh=secondary)))
    tls = tmp_path / 'tls'
    tls.mkdir()
    certificate(tls)
    api_bindings = {name: fixture_file('api/' + name) for name in
                    ('registration_entry', 'registration_key', 'registration_hosts')}
    receiver_plan = dict(schema='fc-mesh-successor-receivers-v1', endpoints={role: dict(route=dict(
        host=host, user='root', port=22, command='register', identity=api_bindings['registration_key'],
        known_hosts=api_bindings['registration_hosts'])) for role, host in
        (('RU', '10.254.93.11'), ('NL1', '10.254.93.12'), ('NL2', '10.254.93.13'))})
    config = dict(schema='fc-mesh-normal-target-v1', root=str(tmp_path / 'runtime'), target_root=str(state),
                  machine_id='a' * 32, unit_prefix='fc-mesh-successor-fixture', mapping=mapping_pin,
                  restricted_dir='state/restricted', python=sys.executable,
                  archive=dict(path=str(archive), sha256=target.ARCHIVE_SHA256),
                  tls=dict(root=str(tls), certificate=str(tls / 'fullchain.pem'), private_key=str(tls / 'privkey.pem'),
                           bind='127.0.0.2', probe_host='127.0.0.2', server_name='localhost', port=8443),
                  runtime=dict(files=runtime, node_config=node, coordinator_config=coordinator,
                               native_archive=dict(path=str(archive), sha256=target.digest(archive.read_bytes()))),
                  barrier_units=barrier, auxiliary_units={}, publishers=publishers,
                  successor_receiver=dict(script=fixture_file('receiver.py', b'pass\n'),
                      plan=store(tmp_path / 'receivers.json', receiver_plan)), api_bindings=api_bindings,
                  read_checks=[dict(path=str(state / 'state/access/access.db'), identity=dict(name='root', uid=0, gid=0))])
    config['operational_files'], config['runtime_namespace'] = target.runtime_environment(sys.executable, {})
    config_pin = store(tmp_path / 'normal.json', config)
    plan = dict(schema='fc-mesh-transfer-operation-v1', operation=mapping['operation'], manifest_sha256='4' * 64,
                expires_at=int(time.time()) + 600, source_sha256='5' * 64, pinnedconfigs=dict(normal_target=config_pin))
    plan_pin = store(tmp_path / 'operation.json', plan)
    commands = []
    receiver_state = {}

    def command(arguments, budget):
        commands.append(arguments)
        budget.remaining()
        if str(tmp_path / 'receiver.py') in arguments:
            observed = dict(result='INACTIVE', source_sha256=config['successor_receiver']['script']['sha256'],
                            plan_sha256=config['successor_receiver']['plan']['sha256'], endpoints_sha256='e' * 64)
            if 'activate' in arguments:
                assert (Path(config['root']) / 'activation-intent.json').exists()
                value = json.loads(Path(arguments[arguments.index('--admission') + 1]).read_bytes())
                receiver_state.update(result='ACTIVE', effect_id=value['effect_id'], snapshot=value['snapshot'],
                                      admission_sha256=arguments[arguments.index('--admission-sha256') + 1])
            return json.dumps(dict(observed, **receiver_state))
        if arguments[1:2] == ['show']:
            name = arguments[2]
            restart = 'on-failure' if name.endswith(('-api.service', '-signer.service')) else 'no'
            process = 'MainPID=0\nRestart=' + restart + '\n' if name.endswith('.service') else ''
            return ('LoadState=loaded\nActiveState=inactive\nDropInPaths=\nNeedDaemonReload=no\n' + process +
                    'InvocationID=\nFragmentPath=' + str(Path(config['root']) / 'units' / name) + '\n')
        return ''

    monkeypatch.setattr(target, 'command', command)
    monkeypatch.setattr(target, 'tls_probe', lambda config, budget: 'c' * 64)
    return SimpleNamespace(path=Path(plan_pin['path']), pin=plan_pin['sha256'], plan=plan, config=config,
                           root=Path(config['root']), state=state, commands=commands, base=tmp_path)


def rebind(fixture):
    path = fixture.base / 'normal.json'
    path.write_bytes(target.canonical(fixture.config) + b'\n')
    fixture.plan['pinnedconfigs']['normal_target']['sha256'] = target.digest(path.read_bytes())
    fixture.path.write_bytes(target.canonical(fixture.plan) + b'\n')
    fixture.pin = target.digest(fixture.path.read_bytes())


def mock_publications(monkeypatch, fixture):
    original = target.publication_history
    def observe(root, role, effect_id, **options):
        cycle = root / 'records/publications' / role / 'component-fixture'
        if not cycle.exists():
            cycle.mkdir(parents=True)
            active = json.loads((root / 'activation.json').read_bytes())
            now = time.time()
            intent = store(cycle / 'intent.json', dict(role=role, effect_id=effect_id,
                transfer_operation=fixture.plan['operation'], admission_sha256=active['admission_sha256'],
                created_at=now, expires_at=now + 60))
            prefix = cycle / 'command-0'
            prefix.with_suffix('.request').write_bytes(b'component request')
            prefix.with_suffix('.response').write_bytes(b'component response')
            command_intent = store(prefix.with_suffix('.intent.json'), dict(at=now, expires_at=now + 60))
            command = dict(intent_sha256=command_intent['sha256'], at=now,
                           request_sha256=target.digest(b'component request'),
                           response_sha256=target.digest(b'component response'))
            store(prefix.with_suffix('.result.json'), command)
            value = dict(result=role.upper() + '_PUBLISHED')
            native = store(cycle / 'native-result.json', dict(intent_sha256=intent['sha256'], value=value,
                           commands=[dict(prefix=str(prefix), **command)], at=now))
            store(cycle / 'result.json', dict(effect_id=effect_id, intent_sha256=intent['sha256'],
                  native_result_sha256=native['sha256'], value=value, at=now))
        return original(root, role, effect_id, **options)
    monkeypatch.setattr(target, 'publication_history', observe)


def admission(fixture, response, **overrides):
    target.bind(fixture.path, fixture.pin)
    response = target.readiness(fixture.path, fixture.pin)
    value = dict(schema='fc-mesh-successor-admission-v1', operation=fixture.plan['operation'],
                 plan_sha256=fixture.pin, effect_id=response['effect_id'], activation_permitted=True,
                 manifest_sha256=fixture.plan['manifest_sha256'],
                 snapshot={name: response[name] for name in target.SNAPSHOT_FIELDS},
                 expires_at=fixture.plan['expires_at'] - 1)
    value.update(overrides)
    return store(fixture.base / 'admission.json', value)


def test_staging_is_inactive_repeatable_and_keeps_captured_bytes(prepared):
    before = {path: path.read_bytes() for path in prepared.state.rglob('*') if path.is_file()}
    response = target.stage(prepared.path, prepared.pin)
    assert response == target.stage(prepared.path, prepared.pin)
    assert response['result'] == 'STAGED_INACTIVE' and not prepared.commands
    assert not (prepared.root / 'gate').exists()
    assert before == {path: path.read_bytes() for path in prepared.state.rglob('*') if path.is_file()}
    assert response['runtime_sha256'] == prepared.plan['pinnedconfigs']['normal_target']['sha256']
    assert response['configuration_sha256'] == prepared.config['mapping']['sha256']
    assert response['expires_at'] == prepared.plan['expires_at']


def test_installed_chat_namespace_does_not_require_fabricated_control_init(prepared):
    prepared.config['publishers']['chat']['imports'].pop('control/__init__.py', None)
    rebind(prepared)
    receipt = target.stage(prepared.path, prepared.pin)
    assert receipt['result'] == 'STAGED_INACTIVE'
    assert not (prepared.root / 'chat-imports/control/__init__.py').exists()


@pytest.mark.parametrize('action,terminal', [('stage', 'staged.json'), ('bind', 'capture-binding.json'),
                                           ('activate', 'activated.json')])
def test_terminal_fsync_crossing_deadline_retains_receipt_without_success(prepared, monkeypatch, action, terminal):
    clock = [time.time()]
    if action != 'stage':
        receipt = target.stage(prepared.path, prepared.pin)
    if action == 'activate':
        approval = admission(prepared, receipt)
        mock_publications(monkeypatch, prepared)
    original = target.save
    def save(path, value):
        original(path, value)
        if path.name == terminal:
            clock[0] = prepared.plan['expires_at'] + 1
    monkeypatch.setattr(target, 'save', save)
    monkeypatch.setattr(target.time, 'time', lambda: clock[0])
    def invoke():
        if action == 'activate':
            return target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
        return getattr(target, action)(prepared.path, prepared.pin)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        invoke()
    terminal_bytes = (prepared.root / terminal).read_bytes()
    commands = list(prepared.commands)
    if action == 'activate':
        observed = invoke()
        assert observed['result'] == 'ACTIVATION_DISPATCHED'
        assert observed['observation_mode'] == 'READ_ONLY_NO_REPLAY'
        assert not any('start' in command or 'activate' in command for command in prepared.commands[len(commands):])
    else:
        with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
            invoke()
        assert prepared.commands == commands
    assert (prepared.root / terminal).read_bytes() == terminal_bytes


def test_readiness_binds_units_mapping_runtime_and_actual_uid(prepared):
    target.stage(prepared.path, prepared.pin)
    target.bind(prepared.path, prepared.pin)
    before = {path: path.read_bytes() for path in prepared.root.rglob('*') if path.is_file()}
    response = target.readiness(prepared.path, prepared.pin)
    assert before == {path: path.read_bytes() for path in prepared.root.rglob('*') if path.is_file()}
    assert response['result'] == 'READY_INACTIVE' and response['actual_uid_readability']
    assert response['pins']['artifacts']['runner.py'] == target.digest(RUNNER.read_bytes())
    assert all('start' not in command and 'reload' not in command for command in prepared.commands)
    for name in ('node', 'coordinator'):
        raw = (prepared.root / 'config' / (name + '.json')).read_bytes()
        assert raw == target.canonical(json.loads(raw))


def test_configuration_producer_pins_inputs_without_mapping_or_plan(prepared):
    config = prepared.config
    mapping = json.loads(Path(config['mapping']['path']).read_bytes())
    template = store(prepared.base / 'template.json', dict(mapping, plan_sha256=None, capture_sha256=None))
    inputs = dict(root=config['root'], target_root=config['target_root'], mapping_template=template['path'],
                  archive=config['archive']['path'], runtime_files={name: item['path'] for name, item in config['runtime']['files'].items()},
                  node_config=config['runtime']['node_config']['path'], coordinator_config=config['runtime']['coordinator_config']['path'],
                  tls=config['tls'], publishers=config['publishers'], successor_receiver=config['successor_receiver'],
                  api_bindings=config['api_bindings'],
                  read_checks=config['read_checks'], python=config['python'], unit_prefix=config['unit_prefix'],
                  restricted_dir=config['restricted_dir'])
    destination = prepared.base / 'produced.json'
    observed = target.prepare_configuration(destination, **inputs)
    assert observed == target.prepare_configuration(destination, **inputs)
    assert json.loads(target.pinned(observed))['mapping']['sha256'] is None
    assert not prepared.root.exists()


def test_native_archive_is_separately_pinned_and_never_replaced_by_http(prepared):
    native = prepared.base / 'maintenance-api.pyz'
    with zipfile.ZipFile(native, 'w') as archive:
        archive.writestr('control/friends/profile_store.py', 'pass\n')
    native_pin = dict(path=str(native), sha256=target.digest(native.read_bytes()))
    prepared.config['runtime']['native_archive'] = native_pin
    original = json.loads(target.pinned(prepared.config['runtime']['node_config']))
    original.update(api_archive=str(native), api_sha256=native_pin['sha256'])
    prepared.config['runtime']['node_config'] = store(prepared.base / 'native-node.json', original)
    rebind(prepared)
    receipt = target.stage(prepared.path, prepared.pin)
    node = json.loads((prepared.root / 'config/node.json').read_bytes())
    assert node['api_archive'] == str(prepared.root / 'application/native-api.pyz')
    assert node['api_sha256'] == native_pin['sha256'] == receipt['pins']['native_archive']
    assert node['api_sha256'] != receipt['pins']['archive']
    assert (prepared.root / 'application/native-api.pyz').read_bytes() == native.read_bytes()


def test_logical_gateway_routes_use_only_new_physical_receiver_transports(prepared, monkeypatch):
    from control.friends import gateway_dispatch
    monkeypatch.setattr(gateway_dispatch, 'registration_command', gateway_dispatch.registration_command)
    module = runner_module()
    module.bind_gateway_routes(prepared.config)
    for logical, physical in (('185.251.89.19', '10.254.93.11'), ('185.10.158.196', '10.254.93.13')):
        command = gateway_dispatch.registration_command(logical, '185.10.158.212')
        assert command[-2:] == ['root@' + physical, 'register']
        assert 'root@' + logical not in command and 'BatchMode=yes' in command
    assert gateway_dispatch.registration_command('185.10.158.212', '185.10.158.212')[-1] == 'register'
    with pytest.raises(ValueError):
        gateway_dispatch.registration_command('10.254.93.12', '185.10.158.212')


def test_dynamic_mapping_pins_only_capture_slots_then_freezes_snapshot(prepared):
    mapping = json.loads(Path(prepared.config['mapping']['path']).read_bytes())
    template = dict(mapping, plan_sha256=None, capture_sha256=None)
    prepared.config['mapping'].update(sha256=None, template=store(prepared.base / 'mapping-template.json', template))
    rebind(prepared)
    response = target.stage(prepared.path, prepared.pin)
    assert response['configuration_sha256'] is None
    target.bind(prepared.path, prepared.pin)
    ready = target.readiness(prepared.path, prepared.pin)
    assert ready['configuration_sha256'] == target.digest(Path(prepared.config['mapping']['path']).read_bytes())
    assert prepared.config['mapping']['sha256'] is None
    mapping['root'] = 'state/other'
    Path(prepared.config['mapping']['path']).write_bytes(target.canonical(mapping))
    with pytest.raises(ValueError, match='TEMPLATE_CHANGED'):
        target.readiness(prepared.path, prepared.pin)


def test_pre_capture_stage_uses_only_template_and_seals_binding_later(prepared):
    mapping_path = Path(prepared.config['mapping']['path'])
    mapping_raw = mapping_path.read_bytes()
    applied_raw = (prepared.state / 'applied.json').read_bytes()
    template = dict(json.loads(mapping_raw), plan_sha256=None, capture_sha256=None)
    prepared.config['mapping'].update(sha256=None, template=store(prepared.base / 'template.json', template))
    rebind(prepared)
    mapping_path.unlink()
    (prepared.state / 'applied.json').unlink()
    response = target.stage(prepared.path, prepared.pin)
    staged_raw = (prepared.root / 'staged.json').read_bytes()
    assert response['capture_binding'] == 'PENDING_APPLIED_MAPPING' and response['applied_sha256'] is None
    assert not prepared.commands and not (prepared.root / 'gate').exists()
    assert target.status(prepared.path, prepared.pin)['capture_binding'] == 'PENDING_APPLIED_MAPPING'
    with pytest.raises(FileNotFoundError):
        target.readiness(prepared.path, prepared.pin)
    mapping_path.write_bytes(mapping_raw)
    (prepared.state / 'applied.json').write_bytes(applied_raw)
    with pytest.raises(ValueError, match='CAPTURE_NOT_BOUND'):
        target.readiness(prepared.path, prepared.pin)
    assert not (prepared.root / 'capture-binding.json').exists()
    assert target.bind(prepared.path, prepared.pin)['result'] == 'BOUND_INACTIVE'
    ready = target.readiness(prepared.path, prepared.pin)
    assert ready['capture_binding'] == 'BOUND_APPLIED_MAPPING'
    assert (prepared.root / 'staged.json').read_bytes() == staged_raw
    assert target.stage(prepared.path, prepared.pin) == response
    assert ready['pins']['artifacts'] == response['pins']['artifacts']


def test_expired_history_never_seals_capture_binding(prepared, monkeypatch):
    target.stage(prepared.path, prepared.pin)
    before = {path: path.read_bytes() for path in prepared.root.rglob('*') if path.is_file()}
    monkeypatch.setattr(target.time, 'time', lambda: prepared.plan['expires_at'] + 1)
    assert target.status(prepared.path, prepared.pin)['capture_binding'] == 'PENDING_APPLIED_MAPPING'
    with pytest.raises(ValueError, match='CAPTURE_NOT_BOUND'):
        target.readiness(prepared.path, prepared.pin)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        target.bind(prepared.path, prepared.pin)
    assert before == {path: path.read_bytes() for path in prepared.root.rglob('*') if path.is_file()}


def test_real_publisher_units_use_private_new_routes_not_captured_runtime(prepared):
    target.stage(prepared.path, prepared.pin)
    api = (prepared.root / 'units/fc-mesh-successor-fixture-api.service').read_text()
    chat = (prepared.root / 'units/fc-mesh-successor-fixture-chat.service').read_text()
    assert 'Wants=' not in api
    assert 'api-register.py:/opt/apps/family_connect/friends-awg/awg-gateway.py' in api
    assert 'config/api/registration_key:/opt/apps/family_connect/friends-awg/registration-key' in api
    assert 'config/paid-commands.json:' + str(prepared.state / 'state/access/transport-commands.json') in api
    assert 'BindPaths=' not in chat and 'BindPaths=' not in api
    assert str(prepared.state / 'state/access/chat-sync-key') in chat
    assert 'chat-imports:' + target.LEGACY_CHAT_ROOT + '/app' in chat
    assert 'Restart=no' in chat and 'Persistent=false' in (prepared.root / 'units/fc-mesh-successor-fixture-paid.timer').read_text()
    assert not list(prepared.root.glob('activation*'))
    directory = (prepared.root / 'units/fc-mesh-successor-fixture-directory.timer').read_text()
    assert 'Wants=fc-mesh-successor-fixture-chat.timer' in directory
    for role in ('paid', 'chat', 'directory'):
        timer = (prepared.root / ('units/fc-mesh-successor-fixture-' + role + '.timer')).read_text()
        assert 'ConditionPathExists=' + str(prepared.root / 'initial-publications.json') in timer


@pytest.mark.parametrize('fault', ['expired', 'nan', 'machine', 'archive', 'port', 'mapping', 'live', 'database', 'coordinator'])
def test_stage_rejects_bad_bindings_before_writes(prepared, fault):
    if fault == 'expired':
        prepared.plan['expires_at'] = 1
    elif fault == 'nan':
        prepared.plan['expires_at'] = float('nan')
    elif fault == 'machine':
        prepared.config['machine_id'] = 'b' * 32
    elif fault == 'archive':
        prepared.config['archive']['sha256'] = 'f' * 64
    elif fault == 'port':
        prepared.config['tls']['port'] = 443
    elif fault == 'mapping':
        prepared.config['mapping']['sha256'] = 'f' * 64
    else:
        binding = prepared.config['runtime']['coordinator_config' if fault == 'coordinator' else 'node_config']
        source = Path(binding['path'])
        data = json.loads(source.read_bytes())
        data['coordinator_state' if fault == 'coordinator' else fault] = '/var/lib/old-captured-state'
        source.write_bytes(target.canonical(data))
        binding['sha256'] = target.digest(source.read_bytes())
    rebind(prepared)
    with pytest.raises(ValueError):
        target.stage(prepared.path, prepared.pin)
    assert not prepared.root.exists() and not prepared.commands


def test_stage_partial_and_tampered_staging_are_never_repaired(prepared):
    prepared.root.mkdir()
    with pytest.raises(ValueError, match='PARTIAL_STAGE'):
        target.stage(prepared.path, prepared.pin)
    prepared.root.rmdir()
    target.stage(prepared.path, prepared.pin)
    (prepared.root / 'runner.py').write_bytes(b'changed')
    with pytest.raises(ValueError, match='STAGED_BYTES_CHANGED'):
        target.stage(prepared.path, prepared.pin)


@pytest.mark.parametrize('field,value', [('operation', 'other'), ('plan_sha256', 'f' * 64),
                                       ('effect_id', 'f' * 64), ('activation_permitted', False), ('expires_at', 1)])
def test_activation_rejects_unbound_admission(prepared, field, value):
    response = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, response, **{field: value})
    with pytest.raises(ValueError, match='SEPARATE_ADMISSION'):
        target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    assert not (prepared.root / 'activation-intent.json').exists()
    assert not any('start' in command for command in prepared.commands)


def test_activation_intent_precedes_every_effect_and_refuses_replay(prepared, monkeypatch):
    response = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, response)
    original = target.command

    def command(arguments, budget):
        if 'initialize-gate' in arguments:
            assert (prepared.root / 'activation-intent.json').exists()
            raise TimeoutError('lost response')
        return original(arguments, budget)

    monkeypatch.setattr(target, 'command', command)
    with pytest.raises(TimeoutError):
        target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    with pytest.raises(ValueError, match='ALREADY_ATTEMPTED'):
        target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    assert target.status(prepared.path, prepared.pin)['result'] == 'ACTIVATION_UNKNOWN'


def test_activation_dispatch_is_not_effect_acceptance(prepared, monkeypatch):
    response = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, response)
    mock_publications(monkeypatch, prepared)
    activated = target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    assert activated['result'] == 'ACTIVATION_DISPATCHED'
    observed = target.status(prepared.path, prepared.pin)
    assert observed['first_effect']['result'] == 'NOT_ATTEMPTED'
    for evidence in (activated, observed, observed['first_effect']):
        assert evidence['first_effect_scope'] == 'NATIVE_OWNER_ONLY'
        assert evidence['earlier_api_publication_effects_possible']
        assert not evidence['authoritative_effect_absence_proven']
        assert not evidence['old_writer_reopen_permitted']
    starts = [command for command in prepared.commands if 'start' in command]
    assert len(starts) == 11 and starts[-1][-1].endswith('-coordinator.timer')
    assert not any(command[-1].endswith('-coordinator.service') for command in starts)
    services = [next(index for index, command in enumerate(starts)
                if command[-1].endswith('-' + role + '.service')) for role in ('paid', 'chat', 'directory')]
    timers = [next(index for index, command in enumerate(starts)
              if command[-1].endswith('-' + role + '.timer')) for role in ('paid', 'chat', 'directory')]
    assert max(services) < min(timers)
    assert observed['initial_publications']['result'] == 'CONFIRMED'
    assert not activated['continuity_qualified'] and not activated['production_freeze_permitted']


def test_receiver_lost_response_retains_unknown_and_starts_no_services(prepared, monkeypatch):
    receipt = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, receipt)
    original = target.command
    def command(arguments, budget):
        result = original(arguments, budget)
        if 'activate' in arguments:
            raise TimeoutError('receiver effect completed but response lost')
        return result
    monkeypatch.setattr(target, 'command', command)
    with pytest.raises(TimeoutError):
        target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    observed = target.status(prepared.path, prepared.pin)
    assert observed['result'] == 'ACTIVATION_UNKNOWN' and observed['receivers']['result'] == 'ACTIVE'
    assert not observed['old_writer_reopen_permitted'] and not observed['authoritative_effect_absence_proven']
    assert not (prepared.root / 'gate').exists() and not (prepared.root / 'activation.json').exists()
    assert not any('start' in arguments for arguments in prepared.commands)
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])


@pytest.mark.parametrize('file_output', [False, True])
def test_publisher_command_ledger_hashes_actual_native_io(prepared, monkeypatch, file_output):
    import tempfile
    specification = importlib.util.spec_from_file_location('successor_publisher', RUNNER.with_name('publisher.py'))
    publisher = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(publisher)
    receipt = target.stage(prepared.path, prepared.pin)
    cycle = prepared.root / 'records/publications/paid/observed'
    cycle.mkdir(parents=True)
    now = time.time()
    intent = dict(role='paid', effect_id=receipt['effect_id'], created_at=now, expires_at=now + 60)
    store(cycle / 'intent.json', intent)
    payload, response = b'{"operation":"reconcile"}', b'{"result":"applied"}'
    def native(arguments, **options):
        assert (cycle / 'command-0.intent.json').exists()
        assert options['input'] == payload
        if file_output:
            options['stdout'].write(response)
        return subprocess.CompletedProcess(arguments, 0, stdout=None if file_output else response)
    monkeypatch.setattr(publisher.subprocess, 'run', native)
    _, invoke, commands = publisher.command_recorder(cycle, target.Budget(now + 60))
    with tempfile.TemporaryFile() as output:
        invoke(['/usr/bin/ssh', 'new-forced-successor'], input=payload, stdout=output if file_output else subprocess.PIPE)
    native_pin = store(cycle / 'native-result.json', dict(intent_sha256=target.digest((cycle / 'intent.json').read_bytes()),
                       value=dict(result='PAID_PUBLISHED'), commands=commands, at=time.time()))
    store(cycle / 'result.json', dict(intent_sha256=target.digest((cycle / 'intent.json').read_bytes()),
          native_result_sha256=native_pin['sha256'], value=dict(result='PAID_PUBLISHED'), effect_id=receipt['effect_id'], at=time.time()))
    observed = target.publication_history(prepared.root, 'paid', receipt['effect_id'])
    assert observed['result'] == 'NATIVE_PUBLICATION_RECORDED'
    assert (cycle / 'command-0.request').read_bytes() == payload
    assert (cycle / 'command-0.response').read_bytes() == response
    (cycle / 'command-0.response').write_bytes(b'tampered')
    with pytest.raises(ValueError, match='COMMAND_BINDING'):
        target.publication_history(prepared.root, 'paid', receipt['effect_id'])


def test_paid_reconciliation_is_not_blocked_by_renewal_maintenance(prepared, monkeypatch):
    receipt = target.stage(prepared.path, prepared.pin)
    module = runner_module()
    maintenance = module.maintenance_lock(prepared.root, exclusive=True)
    def reached_history(*args):
        raise RuntimeError('paid bypasses renewal maintenance; native publication not attempted')
    monkeypatch.setattr(target, 'publication_history', reached_history)
    try:
        with pytest.raises(RuntimeError, match='bypasses renewal maintenance'):
            module.publish(prepared.config, receipt, 'paid')
    finally:
        os.close(maintenance)


def test_load_contract_never_uses_historical_or_partial_data(prepared):
    assert target.load_observation(prepared.config) == dict(result='UNAVAILABLE', current=False)
    identity = pwd.getpwnam('fc-load')
    output = prepared.base / 'derived-load.json'
    script = ROOT / 'scripts/mesh_successor_load.py'
    if not script.exists():
        pytest.skip('main successor load publisher not supplied')
    config = dict(prepared.config, load_publisher=dict(output=str(output), identity=dict(uid=identity.pw_uid),
                  config=dict(sha256='a' * 64), script=dict(path=str(script), sha256=target.digest(script.read_bytes()))))
    now = time.time()
    samples = {identifier: dict(country=country, gateway_id=identifier, observed_at=int(now), cpu_percent=1,
        rx_mbps=1, tx_mbps=1, capacity_mbps=None, capacity_direction='duplex', capacity_basis='not-measured',
        channel_percent=None, load_percent=None, reason='capacity-unknown') for identifier, country in
        (('ru', 'ru'), ('nl-amsterdam-1', 'nl'), ('nl-amsterdam-2', 'nl'))}
    sample = dict(schema='fc-mesh-successor-load-v1', result='CURRENT', roles=['RU', 'NL', 'NL2'],
                  config_sha256='a' * 64, sampled_at=now, expires_at=now + 60,
                  public=dict(schema=1, gateways=dict(ru=samples['ru'], nl=samples['nl-amsterdam-1']),
                      nodes={name: samples[name] for name in ('nl-amsterdam-1', 'nl-amsterdam-2')}))
    output.write_bytes(target.canonical(sample))
    output.chmod(0o644)
    os.chown(output, identity.pw_uid, identity.pw_gid)
    assert target.load_observation(config)['current']
    for changed in (dict(sample, expires_at=now - 1), dict(sample, roles=['RU', 'NL']),
                    dict(sample, result='UNAVAILABLE'), dict(sample, config_sha256='b' * 64)):
        output.write_bytes(target.canonical(changed))
        assert not target.load_observation(config)['current']
    samples['ru']['observed_at'] -= 46
    output.write_bytes(target.canonical(sample))
    assert not target.load_observation(config)['current']


def test_load_interpreter_requires_exact_operational_pin(monkeypatch):
    executable = str(Path(sys.executable).resolve())
    config = dict(python='/private/inaccessible/venv/bin/python',
                  runtime_namespace=dict(executable=executable), operational_files={executable: 'a' * 64})
    monkeypatch.setattr(target, 'operational_digest', lambda value: 'a' * 64)
    monkeypatch.setattr(target, 'interpreter', lambda value: Path(value))
    assert target.load_interpreter(config) == executable
    config['operational_files'][executable] = 'b' * 64
    with pytest.raises(ValueError, match='TARGET_LOAD_INTERPRETER_PIN'):
        target.load_interpreter(config)


def test_load_unit_declares_only_required_ambient_capability():
    text = (RUNNER.parent / 'load.service.in').read_text()
    assert 'CapabilityBoundingSet=CAP_SETUID CAP_SETGID CAP_SETPCAP\n' in text
    assert 'AmbientCapabilities=CAP_SETUID\n' in text
    assert text.count('AmbientCapabilities=') == 1
    assert 'NoNewPrivileges=yes' in text and 'RestrictSUIDSGID=yes' in text
    assert 'RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6' in text


def test_load_probe_uses_exact_service_sandbox_before_capture(prepared):
    config = dict(prepared.config, load_publisher=dict(
        script=store(prepared.base / 'load-script.py', 'public probe fixture'),
        config=store(prepared.base / 'load-config.json', {}), identity=dict(name='fc-load', uid=993, gid=980),
        output=str(prepared.base / 'derived-load/snapshot.json')))
    plan, _, mapping, _ = target.load(prepared.path, prepared.pin, stage_only=True)
    files = target.artifacts(prepared.path, prepared.pin, plan, config, mapping)
    unit = files['units/fc-mesh-successor-fixture-load.service'].decode()
    expected = unit.replace('ConditionPathExists=' + str(prepared.root) + '/activation.json\n', '')
    expected = expected.replace('Description=Admitted successor physical-role load samples',
                                'Description=Read-only successor load sandbox qualification')
    expected = expected.replace('/config/binding.json load\n', '/config/binding.json load-check\n')
    assert files['units/fc-mesh-successor-fixture-load-probe.service'] == expected.encode()
    assert 'Wants=' not in expected and 'ConditionPathExists=' not in expected
    assert not (prepared.root / 'capture-binding.json').exists()


@pytest.mark.parametrize('kind', ['direct', 'stdout', 'stderr'])
@pytest.mark.parametrize('reason', ['TARGET_UNIT_BINDING', '/private/user/key', 'token=secret', 'X'*97])
def test_failure_reason_exposes_only_bounded_codes(kind, reason):
    if kind == 'direct':
        error = ValueError(reason)
    elif kind == 'stdout':
        error = target.subprocess.CalledProcessError(1, ['private-command'],
            output=json.dumps(dict(reason=reason)).encode(), stderr=b'private stderr')
    else:
        error = target.subprocess.CalledProcessError(1, ['private-command'],
            output=b'', stderr=('Traceback with private input\nValueError: '+reason+'\n').encode())
    assert target.failure_reason(error) == (reason if reason == 'TARGET_UNIT_BINDING' else 'PRECONDITION_OR_RUNTIME_EXCEPTION')


def test_load_runner_uses_system_python_without_changing_normal_python(monkeypatch, tmp_path):
    module = runner_module()
    cycle = tmp_path / 'records/publications/load/load-sample-load-identity-test'
    cycle.mkdir(mode=0o700, parents=True)
    settings = dict(script=dict(path='/public/load.py', sha256='a' * 64),
                    config=dict(path='/public/plan.json', sha256='b' * 64), output='/derived/load.json',
                    identity=dict(name='fc-load', uid=993, gid=980))
    config = dict(root=str(tmp_path), python='/private/venv/bin/python', load_publisher=settings)
    receipt = dict(effect_id='c' * 64)
    calls = []
    monkeypatch.setattr(module, 'process_identity', lambda: dict(pid=123))
    monkeypatch.setattr(module.target, 'runtime_identity', lambda value: dict(kind='unit-test-parent-identity'))
    monkeypatch.setattr(module.target, 'pinned', lambda binding: b'public')
    monkeypatch.setattr(module.target, 'load_interpreter', lambda value: '/usr/bin/python3.14')
    monkeypatch.setattr(module.target.pwd, 'getpwnam', lambda name: SimpleNamespace(pw_uid=993, pw_gid=980))
    monkeypatch.setattr(module.target, 'load_observation', lambda value: dict(result='CURRENT', current=True))
    monkeypatch.setattr(module.target, 'save', lambda path, value: path.write_bytes(target.canonical(value)))
    monkeypatch.setattr(module.target, 'read', lambda path: Path(path).read_bytes())
    def completed(arguments, **options):
        calls.append((arguments, options))
        return subprocess.CompletedProcess(arguments, 0)
    monkeypatch.setattr(module.subprocess, 'run', completed)
    module.sample_load_cycle(config, receipt, cycle)
    assert len(calls) == 1
    assert calls[0][0][:4] == ['/usr/bin/python3.14', '-I', '-B', '/public/load.py']
    assert callable(calls[0][1]['preexec_fn'])
    assert config['python'] == '/private/venv/bin/python'
    intent = json.loads((cycle / 'intent.json').read_bytes())
    assert intent['sample_id'] == cycle.name
    assert intent['effect_id'] == receipt['effect_id']
    assert intent['runtime_identity'] == dict(kind='unit-test-parent-identity') and intent['business_replay'] is False


def test_actual_load_exec_has_no_capabilities_and_private_venv_is_not_needed(prepared):
    service = dict(name='fc-load', uid=993, gid=980)
    for parent in (prepared.base, *prepared.base.parents):
        if parent == Path('/tmp'):
            break
        parent.chmod(0o755)
    public = prepared.base / 'load-public'
    public.mkdir(mode=0o755)
    source = public / 'load.py'
    source.write_bytes((ROOT / 'scripts/mesh_successor_load.py').read_bytes())
    source.chmod(0o644)
    output_parent = public / 'derived'
    output_parent.mkdir(mode=0o755)
    os.chown(output_parent, 993, 980)
    output = output_parent / 'load.json'
    key = public / 'synthetic-key'
    key.write_bytes(b'PUBLIC TEST BYTES, NOT A KEY')
    key.chmod(0o640)
    os.chown(key, 0, 980)
    hosts = public / 'synthetic-hosts'
    hosts.write_bytes(b'PUBLIC TEST BYTES, NOT A HOST PIN')
    hosts.chmod(0o640)
    os.chown(hosts, 0, 980)
    def binding(path):
        info = path.stat()
        return dict(path=str(path), sha256=target.digest(path.read_bytes()), uid=info.st_uid,
                    gid=info.st_gid, mode=stat.S_IMODE(info.st_mode))
    plan = dict(schema='fc-mesh-successor-load-plan-v1', identity=dict(uid=993, gid=980),
        output=str(output), ssh=binding(Path('/usr/bin/ssh')), nodes={
            name: dict(host='192.0.2.' + str(index), key=binding(key), known_hosts=binding(hosts),
                       country=country, gateway_id=name)
            for index, (name, country) in enumerate((('ru', 'ru'), ('nl-amsterdam-1', 'nl'),
                                                     ('nl-amsterdam-2', 'nl')), 1)})
    configuration = public / 'load-config.json'
    configuration.write_bytes(target.canonical(plan))
    configuration.chmod(0o640)
    os.chown(configuration, 0, 980)
    private = prepared.base / 'private-access'
    private.mkdir(mode=0o700)
    python = private / 'python'
    python.symlink_to(Path(sys.executable).resolve())
    executable = str(Path(sys.executable).resolve())
    config = dict(python=str(python), runtime_namespace=dict(executable=executable),
                  operational_files={executable: target.operational_digest(executable)}, load_publisher=dict(
        identity=service, output=str(output),
        script=dict(path=str(source), sha256=target.digest(source.read_bytes())),
        config=dict(path=str(configuration), sha256=target.digest(configuration.read_bytes()))))
    with pytest.raises(PermissionError):
        subprocess.run([str(python), '-I', '-B', '-c', 'pass'], timeout=5,
                       preexec_fn=lambda: target.drop_load_identity(service))
    before = sorted(public.rglob('*'))
    observed = target.load_preflight(config, target.Budget(time.time() + 10))
    assert observed['uid'] == 993 and observed['gid'] == 980 and observed['groups'] == []
    assert observed['capabilities'] == dict(CapInh=0, CapEff=0, CapPrm=0, CapBnd=0, CapAmb=0)
    assert observed['executable'] == executable and observed['business_effect'] is False
    assert not output.exists() and sorted(public.rglob('*')) == before
    hosts.chmod(0o600)
    with pytest.raises(ValueError, match='TARGET_LOAD_EXEC_PREFLIGHT'):
        target.load_preflight(config, target.Budget(time.time() + 10))
    assert not output.exists()


def test_actual_drop_clears_explicitly_inherited_and_ambient_setuid(prepared):
    code = '''import ctypes,json,os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from scripts.mesh_normal_target import drop_load_identity
library=ctypes.CDLL(None,use_errno=True)
header=(ctypes.c_uint32*2)(0x20080522,0)
values=(ctypes.c_uint32*6)()
assert library.capget(ctypes.byref(header),ctypes.byref(values))==0
assert values[1] & (1<<7) and values[1] & (1<<8)
values[2] |= (1<<7)|(1<<8)
assert library.capset(ctypes.byref(header),ctypes.byref(values))==0
assert library.prctl(47,2,7,0,0)==0
drop_load_identity(dict(uid=993,gid=980))
status=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines())
assert all(int(status[name],16)==0 for name in ('CapInh','CapPrm','CapEff','CapBnd','CapAmb'))
assert os.geteuid()==993 and os.getegid()==980 and os.getgroups()==[]
assert status['NoNewPrivs'].strip()=='1'
print('ACTUAL_INHERITED_AMBIENT_DROP_NO_SAMPLE')
'''
    completed = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(ROOT)], capture_output=True, timeout=5)
    assert completed.returncode == 0, completed.stderr.decode()[-1500:]
    assert completed.stdout.strip() == b'ACTUAL_INHERITED_AMBIENT_DROP_NO_SAMPLE'


def test_readiness_refuses_a_live_unit(prepared, monkeypatch):
    target.stage(prepared.path, prepared.pin)
    target.bind(prepared.path, prepared.pin)
    original = target.command
    monkeypatch.setattr(target, 'command', lambda args, budget: original(args, budget).replace('ActiveState=inactive', 'ActiveState=active'))
    with pytest.raises(ValueError, match='NOT_INACTIVE'):
        target.readiness(prepared.path, prepared.pin)


def test_actual_uid_read_uses_traversal_not_mode_arithmetic(prepared):
    identity = pwd.getpwnam('fc-load')
    assert (identity.pw_uid, identity.pw_gid) == (993, 980)
    root = prepared.base
    secret = root / 'mapped'
    secret.write_bytes(b'test')
    secret.chmod(0o400)
    os.chown(secret, 993, 980)
    service = dict(name='fc-load', uid=993, gid=980)
    with pytest.raises(ValueError, match='ACTUAL_UID_READ_DENIED'):
        target.actual_readable(secret, service, target.Budget(time.time() + 10))
    for parent in (root, *root.parents):
        if parent == Path('/tmp'):
            break
        parent.chmod(0o711)
    target.actual_readable(secret, service, target.Budget(time.time() + 10))
    with pytest.raises(ValueError, match='UID_CHANGED'):
        target.actual_readable(secret, dict(name='fc-load', uid=994, gid=982), target.Budget(time.time() + 10))


def test_tls_live_lineage_symlink_is_confined(prepared):
    root = Path(prepared.config['tls']['root'])
    (root / 'live').mkdir()
    (root / 'live/cert.pem').symlink_to(root / 'fullchain.pem')
    prepared.config['tls']['certificate'] = str(root / 'live/cert.pem')
    target.tls_context(prepared.config)
    (root / 'live/cert.pem').unlink()
    (root / 'live/cert.pem').symlink_to(prepared.path)
    with pytest.raises(ValueError, match='MAPPING_ESCAPE'):
        target.tls_context(prepared.config)


def test_real_dispatch_ledger_retains_unknown_and_never_replays(prepared, monkeypatch):
    module = runner_module()
    receipt = target.stage(prepared.path, prepared.pin)
    effects = []

    def dispatch(node, request):
        effects.append(request['action'])
        raise RuntimeError('effect may have happened')

    monkeypatch.setitem(sys.modules, 'node', SimpleNamespace(dispatch=dispatch))
    sys.path.insert(0, str(ARCHIVE))
    from control.capture_gate import initialize
    gate = initialize(prepared.root / 'rpc-gate')
    request = dict(action='prepare', operation_id=prepared.plan['operation'])
    with pytest.raises(RuntimeError):
        module.execute_rpc(None, request, gate, prepared.root, receipt)
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        module.execute_rpc(None, request, gate, prepared.root, receipt)
    assert effects == ['prepare']
    assert target.first_effect_status(prepared.root, receipt['effect_id'])['result'] == 'UNKNOWN'


def test_real_dispatch_completed_result_is_readback_not_reexecution(prepared, monkeypatch):
    module = runner_module()
    receipt = target.stage(prepared.path, prepared.pin)
    effects = []

    def dispatch(node, request):
        effects.append(request['action'])
        return dict(actual_counter=len(effects))

    monkeypatch.setitem(sys.modules, 'node', SimpleNamespace(dispatch=dispatch))
    sys.path.insert(0, str(ARCHIVE))
    from control.capture_gate import initialize
    gate = initialize(prepared.root / 'rpc-gate')
    request = dict(action='acquire', operation_id=prepared.plan['operation'])
    assert module.execute_rpc(None, request, gate, prepared.root, receipt) == dict(actual_counter=1)
    assert module.execute_rpc(None, request, gate, prepared.root, receipt) == dict(actual_counter=1)
    assert effects == ['acquire']
    assert target.first_effect_status(prepared.root, receipt['effect_id'])['result'] == 'FIRST_EFFECT_OBSERVED'


def test_units_restarts_only_listener_processes_not_business_cycles():
    for path in RUNNER.parent.glob('*.service.in'):
        text = path.read_text()
        assert ('Restart=on-failure' if path.name in ('api.service.in', 'signer.service.in') else 'Restart=no') in text
        assert '[Install]' not in text
        assert 'ProtectSystem=strict' in text and 'NoNewPrivileges=yes' in text
        if path.name not in ('tls-reload.service.in', 'load.service.in', 'namespace-probe.service.in'):
            assert 'SendSIGKILL=no' in text and 'TimeoutStopSec=infinity' in text
    assert 'Persistent=false' in (RUNNER.parent / 'coordinator.timer.in').read_text()


def test_rpc_framing_has_size_limit():
    module = runner_module()
    connection, peer = socket.socketpair()
    with connection, peer:
        with pytest.raises(ValueError, match='RPC_SIZE'):
            module.send(connection, 'x' * module.MAX_RPC)


@pytest.mark.parametrize('role', ['paid', 'chat', 'directory', 'coordinator', 'load'])
def test_periodic_dispatch_does_not_accumulate_standalone_start_records(prepared, monkeypatch, role):
    receipt = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, receipt)
    mock_publications(monkeypatch, prepared)
    target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    module = runner_module()
    seen = []
    monkeypatch.setattr(target, 'runtime_identity', lambda config: seen.append('identity-verified'))
    monkeypatch.setattr(module, 'publish', lambda config, receipt, selected: seen.append(selected))
    monkeypatch.setattr(module, 'coordinate', lambda *args: seen.append('coordinator'))
    monkeypatch.setattr(module, 'sample_load', lambda *args: seen.append('load'))
    module.run(SimpleNamespace(action=role, plan=prepared.path, plan_sha256=prepared.pin))
    assert seen == ['identity-verified', role]
    assert not list((prepared.root / 'records').glob(role + '-start-*.json'))


def test_admitted_listener_restarts_after_transfer_expiry_without_replay(prepared, monkeypatch):
    receipt = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, receipt)
    mock_publications(monkeypatch, prepared)
    target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    module = runner_module()
    monkeypatch.setattr(target, 'runtime_identity', lambda config: dict(result='COMPONENT_TEST_ONLY'))
    seen = []
    monkeypatch.setattr(target.time, 'time', lambda: prepared.plan['expires_at'] + 100)
    monkeypatch.setattr(module, 'serve_api', lambda *args: seen.append('listener'))
    args = SimpleNamespace(action='api', plan=prepared.path, plan_sha256=prepared.pin)
    monkeypatch.setattr(module, 'invocation', lambda: 'invocation-one')
    module.run(args)
    monkeypatch.setattr(module, 'invocation', lambda: 'invocation-two')
    module.run(args)
    assert seen == ['listener', 'listener']
    assert len(list((prepared.root / 'records').glob('api-start-*.json'))) == 2
    assert target.first_effect_status(prepared.root, receipt['effect_id'])['result'] == 'NOT_ATTEMPTED'
    before = len([command for command in prepared.commands if 'start' in command or 'activate' in command])
    repeated = target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    assert repeated['result'] == 'ACTIVATION_DISPATCHED' and repeated['observation_mode'] == 'READ_ONLY_NO_REPLAY'
    assert before == len([command for command in prepared.commands if 'start' in command or 'activate' in command])


def test_cycle_expiry_allows_only_bounded_readback(monkeypatch):
    module = runner_module()
    monkeypatch.setattr(module.time, 'time', lambda: 1000)
    intent = dict(created_at=900, expires_at=950)
    module.cycle_deadline(dict(cycle_seconds=60), intent, 'inspect').remaining()
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        module.cycle_deadline(dict(cycle_seconds=60), intent, 'acquire')
    with pytest.raises(ValueError, match='CYCLE_DEADLINE'):
        module.cycle_deadline(dict(cycle_seconds=30), intent, 'inspect')
    monkeypatch.setattr(module.time, 'time', lambda: 1071)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        module.cycle_deadline(dict(cycle_seconds=60), intent, 'inspect')


def test_expired_after_native_dispatch_preserves_unknown_not_success(prepared, monkeypatch):
    receipt = target.stage(prepared.path, prepared.pin)
    module = runner_module()
    calls = []

    def dispatch(node, request):
        calls.append(request)
        monkeypatch.setattr(module.time, 'time', lambda: 2000)
        return dict(state='ACQUIRED')

    monkeypatch.setitem(sys.modules, 'node', SimpleNamespace(dispatch=dispatch))
    from control.capture_gate import initialize
    gate = initialize(prepared.root / 'rpc-gate')
    monkeypatch.setattr(module.time, 'time', lambda: 1000)
    budget = target.Budget(1100)
    request = dict(action='acquire', operation_id='scheduled-native-unknown')
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        module.execute_rpc(None, request, gate, prepared.root, receipt, budget=budget)
    assert len(calls) == 1
    assert target.first_effect_status(prepared.root, receipt['effect_id'])['result'] == 'UNKNOWN'
    assert not list((prepared.root / 'records').glob('rpc-*-result.json'))


def test_actual_accepted_archive_tls_mapping_and_real_reload(prepared, record_property):
    if not ARCHIVE.exists():
        pytest.skip('accepted private archive not supplied')
    assert target.digest(ARCHIVE.read_bytes()) == '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'
    prepared.config['tls'].update(bind='127.0.0.1', probe_host='127.0.0.1')
    rebind(prepared)
    receipt = target.stage(prepared.path, prepared.pin)
    (prepared.state / 'state/access/access.db').unlink()
    sys.path.insert(0, str(ARCHIVE))
    specification = importlib.util.spec_from_file_location('identity_fixture', ROOT / 'tests/test_friends_restricted.py')
    fixture = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(fixture)
    service, device, _ = fixture.configured(prepared.state / 'state/access', int(time.time()))
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
    from cryptography.x509.oid import NameOID
    material = {'issuer.json': json.dumps(service.manifest).encode(),
                'issuer.key': service.signing_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()),
                'anchor.pub': base64.b64encode(service.anchor),
                'admission.json': json.dumps(dict(devices=[device.reference])).encode(),
                'revocations.pem': service.crl_source(), 'directory.json': service.seed_source()}
    for name, raw in material.items():
        path = prepared.state / 'state/restricted' / name
        path.write_bytes(raw)
        path.chmod(0o600)
    code = """
import importlib.util,json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1]);sys.path.insert(0,sys.argv[2])
spec=importlib.util.spec_from_file_location('runner',sys.argv[3]);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
config=json.loads(Path(sys.argv[4]).read_bytes());mapping=json.loads(Path(config['mapping']['path']).read_bytes())
config.pop('successor_receiver')
from control.capture_gate import initialize
initialize(Path(config['root'])/'gate')
receipt=json.loads((Path(config['root'])/'staged.json').read_bytes())
module.serve_api(config,mapping,receipt)
"""
    process = subprocess.Popen([sys.executable, '-I', '-B', '-c', code, str(ROOT), str(ARCHIVE), str(RUNNER),
                                str(prepared.base / 'normal.json')], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 15

        def fingerprint():
            context = ssl.create_default_context(cafile=prepared.config['tls']['certificate'])
            with socket.create_connection(('127.0.0.1', 8443), timeout=1) as connection:
                with context.wrap_socket(connection, server_hostname='localhost') as secured:
                    secured.sendall(b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n')
                    assert secured.recv(4096).startswith(b'HTTP/')
                    return hashlib.sha256(secured.getpeercert(binary_form=True)).hexdigest()

        def request(route, value):
            context = ssl.create_default_context(cafile=prepared.config['tls']['certificate'])
            connection = http.client.HTTPSConnection('localhost', 8443, context=context, timeout=5)
            try:
                connection.request('POST', route, body=json.dumps(value), headers={'Content-Type': 'application/json'})
                response = connection.getresponse()
                return response.status, json.loads(response.read(65537))
            finally:
                connection.close()

        def issuance():
            status, challenge = request('/friends/restricted-readiness/challenge',
                                        dict(public_identity=device.public_identity,
                                             wireguard_public_key=device.wireguard_public_key))
            assert status == 200
            proof = device.prove_transport_key(challenge['challenge'])
            status, value = request('/friends/restricted-readiness', proof)
            assert status == 200
            _, authority = fixture.delegation(value['issuer'], service.anchor, int(time.time()))
            leaf = x509.load_pem_x509_certificate(value['certificate'].encode())
            leaf.verify_directly_issued_by(authority)
            assert leaf.subject.get_attributes_for_oid(NameOID.SERIAL_NUMBER)[0].value == device.reference
            assert value['device'] == device.reference and value['minimum_crl'] == 1
            return proof, leaf.serial_number

        while True:
            try:
                first = fingerprint()
                break
            except OSError:
                assert process.poll() is None, process.communicate(timeout=1)[1].decode()
                assert time.monotonic() < deadline
                time.sleep(.1)
        proof, serial = issuance()
        assert request('/friends/restricted-readiness', proof)[0] == 403
        assert issuance()[1] == serial
        certificate(Path(prepared.config['tls']['root']))
        process.send_signal(signal.SIGHUP)
        time.sleep(.05)
        second = fingerprint()
        assert first != second and process.poll() is None
        assert issuance()[1] == serial
        assert target.first_effect_status(prepared.root, receipt['effect_id'])['result'] == 'NOT_ATTEMPTED'
        observed = json.loads(next((prepared.root / 'records').glob('api-listener-*-result.json')).read_bytes())
        assert observed['observed']['listener'] == ['127.0.0.1', 8443]
        assert observed['observed']['process']['pid'] == process.pid
        assert observed['observed']['database_inode'] == (prepared.state / 'state/access/access.db').stat().st_ino
    finally:
        if process.poll() is None:
            process.terminate()
        try:
            process.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=5)
        assert process.returncode is not None
        states = [line.split()[3] for line in Path('/proc/net/tcp').read_text().splitlines()[1:]
                  if line.split()[1] == '0100007F:20FB']
        record_property('tls_server_exit_code', process.returncode)
        record_property('tls_post_exit_8443_states', json.dumps(states))
        assert '0A' not in states, 'Actual TLS child exited but a listener remains on its isolated address'


def test_actual_installed_node_acquire_persists_owner_and_first_effect(tmp_path):
    native = Path(os.environ.get('FC_TEST_NATIVE', '/accepted'))
    if not native.joinpath('node.py').exists() or not ARCHIVE.exists():
        pytest.skip('accepted installed runtime and API archive not supplied')
    code = '''
import base64,importlib.util,json,os,sys,time
from pathlib import Path
root=Path(sys.argv[4]);native=root/'runtime';native.mkdir(mode=0o700)
for source_path in Path(sys.argv[1]).glob('*.py'):
    destination=native/source_path.name;destination.write_bytes(source_path.read_bytes());destination.chmod(0o600)
sys.path[:0]=[str(native),sys.argv[2],str(Path(sys.argv[3])/'tests'),sys.argv[3]]
from test_friends_restricted import configured
from cryptography.hazmat.primitives.serialization import Encoding,PrivateFormat,NoEncryption
from scripts import mesh_normal_target as target
from node import NODE_MODULES,construct
root=Path(sys.argv[4]);live=root/'live';live.mkdir(mode=0o700);(root/'node-state').mkdir(mode=0o700)
service,device,_=configured(root,int(time.time()))
from grant_cutover import OVERLAY_SCHEMA
with service.access.db() as database:
    database.execute(OVERLAY_SCHEMA['restricted_crl_sequence'])
    database.execute('INSERT INTO restricted_crl_sequence VALUES (1,1)')
material={'issuer.json':json.dumps(service.manifest).encode(),'issuer.key':service.signing_key.private_bytes(Encoding.PEM,PrivateFormat.PKCS8,NoEncryption()),'anchor.pub':base64.b64encode(service.anchor),'admission.json':json.dumps({'devices':[device.reference]}).encode(),'revocations.pem':service.crl_source(),'directory.json':service.seed_source()}
for name,raw in material.items():
    path=live/name;path.write_bytes(raw);path.chmod(0o600)
files={name:target.digest((Path(sys.argv[1])/name).read_bytes()) for name in NODE_MODULES}
source=target.digest(target.canonical(files))
settings=dict(schema=1,role='RU',live=str(live),state=str(root/'node-state'),database=str(root/'access.db'),anchor=str(live/'anchor.pub'),anchor_sha256=target.digest(service.anchor),api_archive=sys.argv[2],api_sha256=target.ARCHIVE_SHA256,source_files=files,source_sha256=source,service_units=['fc-mesh-successor-native-'+name for name in ['api.service','chat.timer','chat.service','directory.timer','directory.service']])
target.write_bytes(root/'node.json',target.canonical(settings))
node,observed_source=construct(root/'node.json')
spec=importlib.util.spec_from_file_location('runner',sys.argv[5]);runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
from control.capture_gate import initialize
gate=initialize(root/'gate');(root/'records').mkdir(mode=0o700)
receipt=dict(effect_id='e'*64,operation='transfer-native-acquisition')
request=dict(schema=1,role='RU',action='acquire',operation_id='scheduled-native-acquisition',expected_source_sha256=observed_source,payload=node.inspect())
value=runner.execute_rpc(node,request,gate,root,receipt,budget=target.Budget(time.time()+60))
owner=target.read(root/'node-state/owner.json')
assert value==json.loads(owner) and value['state']=='ACQUIRED'
assert value['operation_id']==request['operation_id']
assert runner.execute_rpc(node,request,gate,root,receipt)==value
assert target.read(root/'node-state/owner.json')==owner
effect=target.first_effect_status(root,receipt['effect_id'])
assert effect['kind']=='SIGNER_DISPATCH'
result=json.loads(target.read(effect['observed']['result_path']))
assert result['value']==value
print(json.dumps(dict(result='ACTUAL_NATIVE_ACQUIRE_OBSERVED',node_sha256=target.digest(Path(sys.argv[1]+'/node.py').read_bytes()),owner_sha256=target.digest(owner),business_completion='NOT_COMMITTED')))
os.close(node.pinned_archive_descriptor)
'''
    completed = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(native), str(ARCHIVE), str(ROOT),
                                str(tmp_path), str(RUNNER)], capture_output=True, timeout=30)
    assert completed.returncode == 0, completed.stderr.decode()[-1500:]
    observed = json.loads(completed.stdout)
    assert observed['result'] == 'ACTUAL_NATIVE_ACQUIRE_OBSERVED'
    assert observed['node_sha256'] == target.digest((native / 'node.py').read_bytes())
    assert observed['business_completion'] == 'NOT_COMMITTED'


def test_operational_digest_allows_own_atime_update(prepared, monkeypatch):
    source = prepared.base / 'dependency.py'
    source.write_bytes(b'actual pinned dependency')
    original = target.os.fstat
    observed_times = []
    def fstat(descriptor):
        observed = original(descriptor)
        fields = {name: getattr(observed, name) for name in dir(observed) if name.startswith('st_')}
        fields['st_atime_ns'] = len(observed_times) + 1
        fields['st_atime'] = fields['st_atime_ns'] / 1e9
        observed_times.append(fields['st_atime_ns'])
        return SimpleNamespace(**fields)
    monkeypatch.setattr(target.os, 'fstat', fstat)
    assert target.operational_digest(source) == target.digest(source.read_bytes())
    assert observed_times == [1, 2]


def test_operational_digest_rejects_in_read_content_change(prepared, monkeypatch):
    source = prepared.base / 'dependency.py'
    source.write_bytes(b'actual pinned dependency')
    original = target.os.fstat
    calls = []
    def fstat(descriptor):
        observed = original(descriptor)
        fields = {name: getattr(observed, name) for name in dir(observed) if name.startswith('st_')}
        fields['st_mtime_ns'] += len(calls)
        calls.append(True)
        return SimpleNamespace(**fields)
    monkeypatch.setattr(target.os, 'fstat', fstat)
    with pytest.raises(ValueError, match='OPERATIONAL_FILE_CHANGED'):
        target.operational_digest(source)


@pytest.mark.parametrize('change', [None, 'bytes', 'permissions'])
def test_distributed_receiver_checks_large_executable_with_operational_contract(prepared, change):
    executable = prepared.base / 'distributed-python'
    executable.write_bytes(b'\x7fELF' + b'\x00' * (2 * 1024 * 1024))
    executable.chmod(0o700)
    binding = dict(path=str(executable), sha256=target.digest(executable.read_bytes()))
    with pytest.raises(ValueError, match='INPUT_BINDING'):
        target.pinned(binding)
    prepared.config['successor_receiver']['plan'] = store(prepared.base / 'distributed-receiver.json',
        dict(schema='fc-mesh-successor-distributed-v2', python=binding))
    if change == 'bytes':
        with executable.open('ab') as stream:
            stream.write(b'changed')
    elif change == 'permissions':
        executable.chmod(0o777)
    if change is not None:
        with pytest.raises(ValueError, match='OPERATIONAL_PIN_CHANGED|INTERPRETER_OWNER'):
            target.receiver_command(prepared.config, target.Budget(time.time() + 10))
        assert not prepared.commands
    else:
        observed = target.receiver_command(prepared.config, target.Budget(time.time() + 10))
        assert observed['result'] == 'INACTIVE'
        assert prepared.commands[0][0] == str(executable)


def test_operational_manifest_rejects_changed_or_unpinned_python(prepared):
    source = prepared.base / 'dependency.py'
    source.write_bytes(b'accepted')
    prepared.config['operational_files'][str(source)] = target.digest(source.read_bytes())
    rebind(prepared)
    source.write_bytes(b'changed!')
    with pytest.raises(ValueError, match='OPERATIONAL_PIN_CHANGED'):
        target.stage(prepared.path, prepared.pin)
    assert not prepared.root.exists()
    source.write_bytes(b'accepted')
    del prepared.config['operational_files'][str(Path(sys.executable).resolve())]
    rebind(prepared)
    with pytest.raises(ValueError, match='RUNTIME_NAMESPACE'):
        target.stage(prepared.path, prepared.pin)


@pytest.mark.parametrize('field', ['operation', 'plan_sha256', 'effect_id', 'admission_sha256'])
def test_initial_publication_marker_not_merely_path_authority(prepared, monkeypatch, field):
    staged = target.stage(prepared.path, prepared.pin)
    approval = admission(prepared, staged)
    mock_publications(monkeypatch, prepared)
    target.activate(prepared.path, prepared.pin, approval['path'], approval['sha256'])
    marker = prepared.root / 'initial-publications.json'
    value = json.loads(marker.read_bytes())
    value[field] = 'f' * 64
    marker.write_bytes(target.canonical(value))
    before = list(prepared.commands)
    with pytest.raises(ValueError, match='INITIAL_PUBLICATIONS_BINDING'):
        target.status(prepared.path, prepared.pin)
    assert not any('start' in command for command in prepared.commands[len(before):])


def test_namespace_probe_is_readonly_private_app_binding(prepared):
    target.stage(prepared.path, prepared.pin)
    unit = (prepared.root / 'units/fc-mesh-successor-fixture-namespace-probe.service').read_text()
    assert 'namespace-check' in unit and 'ConditionPathExists=' not in unit
    assert 'ReadWritePaths=' not in unit and 'Wants=' not in unit and 'Restart=no' in unit
    assert 'BindReadOnlyPaths=' + str(prepared.root / 'chat-imports') + ':' + target.LEGACY_CHAT_ROOT + '/app' in unit
    assert not (prepared.root / 'capture-binding.json').exists()


@pytest.mark.parametrize('fault', ['missing_service_pid', 'timer_pid', 'timer_active'])
def test_units_actual_timer_shape_does_not_weaken_service_pid(prepared, monkeypatch, fault):
    target.stage(prepared.path, prepared.pin)
    observed = target.units(prepared.config, target.Budget(time.time() + 10), inactive=True)
    assert 'MainPID' not in observed['schedule'] and 'Restart' not in observed['schedule']
    original = target.command
    def command(arguments, budget):
        value = original(arguments, budget)
        if arguments[1:2] == ['show']:
            if fault == 'missing_service_pid' and arguments[2].endswith('-api.service'):
                value = value.replace('MainPID=0\n', '')
            elif fault == 'timer_pid' and arguments[2].endswith('-coordinator.timer'):
                value += 'MainPID=123\n'
            elif fault == 'timer_active' and arguments[2].endswith('-coordinator.timer'):
                value = value.replace('ActiveState=inactive', 'ActiveState=active')
        return value
    monkeypatch.setattr(target, 'command', command)
    with pytest.raises(ValueError, match='SERVICE_PROPERTIES|NONPROCESS_UNIT_PROPERTIES|NOT_INACTIVE'):
        target.units(prepared.config, target.Budget(time.time() + 10), inactive=True)


def test_actual_native_barrier_resume_restores_only_post_initial_timers(prepared):
    native = Path(os.environ.get('FC_TEST_NATIVE', '/accepted'))
    if not (native / 'production_transport.py').is_file():
        pytest.skip('installed native SystemdBarrier source not supplied')
    target.stage(prepared.path, prepared.pin)
    code = '''
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from production_transport import SystemdBarrier
root=Path(sys.argv[2]);root.mkdir(mode=0o700);units=json.loads(sys.argv[3]);stage=Path(sys.argv[4])
barrier=SystemdBarrier('RU',root,units=units)
states={name:'active' for name in units};calls=[];marker=False
assert 'Wants='+units[1] in (stage/'units'/units[3]).read_text()
assert 'Wants=' not in (stage/'units'/units[0]).read_text()
def state(unit): return dict(ActiveState=states[unit],SubState='running',MainPID='0')
def invoke(action,unit):
    calls.append((action,unit))
    if action=='stop': states[unit]='inactive';return
    if unit.endswith('.timer') and not marker: return
    states[unit]='active'
    if unit==units[3]: states[units[1]]='active'
barrier.state=state;barrier.invoke=invoke
barrier.quiesce();assert all(value=='inactive' for value in states.values())
invoke('start',units[0]);assert states[units[1]]=='inactive'
invoke('start',units[3]);assert states[units[1]]==states[units[3]]=='inactive'
states[units[0]]='inactive';calls.clear();marker=True
barrier.resume(commit_decided=True,equality_verified=True)
assert calls==[('start',units[0]),('start',units[3])]
assert states[units[1]]==states[units[3]]=='active'
assert states[units[2]]==states[units[4]]=='inactive'
previous=list(calls);barrier.resume(commit_decided=True,equality_verified=True);assert calls==previous
print('ACTUAL_NATIVE_BARRIER_COMPONENT_NO_PID1_CLAIM')
'''
    completed = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(native),
        str(prepared.base / 'barrier'), json.dumps(prepared.config['barrier_units']), str(prepared.root)],
        capture_output=True, timeout=15)
    assert completed.returncode == 0, completed.stderr.decode()[-1500:]
    assert completed.stdout.strip() == b'ACTUAL_NATIVE_BARRIER_COMPONENT_NO_PID1_CLAIM'
