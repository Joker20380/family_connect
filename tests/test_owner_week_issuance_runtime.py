import json
import base64
import copy
import os
import hashlib
import re
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_execution as execution


@pytest.mark.parametrize('role', issuance.ROLES)
def test_native_verifier_inputs_are_role_local_and_never_copy_ru_authority(role):
    configurations = runtime.verifier_configuration_sources(role)
    assert configurations['node-fleet.json'] == runtime.ROOT / role / (
        'node.json' if role == 'RU' else 'private/node.json')
    if role != 'RU':
        assert set(configurations) == {'node-fleet.json'}
        assert '/RU/' not in str(configurations)


def test_native_verifier_unknown_role_refused():
    with pytest.raises(Exception, match='ISSUANCE_VERIFIER_ROLE'):
        runtime.verifier_configuration_sources('../RU')


def test_native_runtime_binding_requires_actual_fixture_before_reading_configs(monkeypatch):
    def refuse():
        raise RuntimeError('NOT_AN_ACTUAL_FIXTURE')
    monkeypatch.setattr(issuance, 'fixture_boundary', refuse)
    with pytest.raises(RuntimeError, match='NOT_AN_ACTUAL_FIXTURE'):
        runtime.native_runtime_binding('RU')


def test_units_use_actual_argv_and_not_callback():
    audit = dict(exec_argv={name: ['/test/python', '-I', '/test/' + name + '.py', '--config',
        '/test/config.json'] for name in ('renewal', 'directory')})
    properties = {name: dict(ProtectHome='yes', ProtectSystem='strict', NoNewPrivileges='yes',
        ReadWritePaths='/production', EnvironmentFiles=None, SystemCallFilter='~') for name in audit['exec_argv']}
    units = runtime.renewal_units(audit, properties)
    for name in ('family-connect-credential-renewal.service', 'family-connect-restricted-directory-sync.service'):
        assert 'ExecStart=/test/python -I /test/' in units[name]
        assert 'ProtectHome=yes' in units[name] and 'ProtectSystem=strict' in units[name]
        assert '/production' not in units[name] and 'owner_week_timer_sandbox' not in units[name]
    assert 'OnActiveSec=3s' in units['family-connect-credential-renewal.timer']
    assert 'OnUnitInactiveSec' not in units['family-connect-credential-renewal.timer']


def test_publisher_contract_uses_actual_binary_not_inspect_receiver():
    for role in ('NL1', 'NL2'):
        units = runtime.gateway_units(role)
        assert 'receiver.pyz' not in str(units)
        assert '-directory-export /opt/fc-issuance/' + role + '/live/directory.json' in units['fc-test-gateway.service']
        assert '-family-config /opt/fc-issuance/' + role + '/canonical/profile.json' in units['fc-test-gateway.service']
        assert 'User=family-restricted' in units['fc-test-gateway.service']


def test_canonical_receiver_source_is_unchanged():
    root = Path(__file__).resolve().parents[1]
    assert issuance.core.digest((root / 'control/friends/profile_snapshot.py').read_bytes()) == issuance.SNAPSHOT_SOURCE_SHA
    assert issuance.core.digest((root / 'scripts/run_serialized_renewal.py').read_bytes()) == issuance.LAUNCHER_SHA


def test_single_main_dispatch_and_no_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, 'JOURNAL', tmp_path)
    monkeypatch.setattr(runtime, 'snapshot_module', lambda: SimpleNamespace(
        SNAPSHOT_REQUEST=dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')))
    context = dict(role='NL1', sandbox_operation='preview-sandbox-' + '1' * 16,
                   generation='new', connection='127.0.0.1 3333 127.0.0.1 22')
    request = dict(schema=1, role='NL', action='acquire', operation_id='scheduled-1797160000-' + '2' * 16,
                   expected_source_sha256=runtime.native.SOURCE_SHA, payload={})
    wire = issuance.core.canonical(dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=request))
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        assert kwargs['input'] == wire and 'snapshot_module().main([])' in command[-1]
        return SimpleNamespace(returncode=0, stdout=issuance.core.canonical(dict(schema=1, role='NL',
            action='acquire', operation_id=request['operation_id'], source_sha256=runtime.native.SOURCE_SHA,
            result='PASS', payload={})))
    assert runtime.dispatch(wire, context, run=run)[0] == 0
    with pytest.raises(Exception, match='ISSUANCE_UNKNOWN_NO_REPLAY'):
        runtime.dispatch(wire, context, run=run)
    assert len(calls) == 1
    for path in tmp_path.glob('*.json'):
        assert not {'payload', 'stderr', 'private_key', 'request'} & set(json.loads(path.read_bytes()))


def test_capsule_contains_both_receiver_layers(tmp_path):
    result = runtime.stage_capsule(tmp_path)
    assert result['control/friends/profile_snapshot.py'] == issuance.SNAPSHOT_SOURCE_SHA
    assert {'scripts/owner_week_issuance_runtime.py', 'scripts/owner_week_issuance_sandbox.py'} <= set(result)


def initial_consumer_specifications():
    raw = b'[Service]\nBindReadOnlyPaths=/fixture/ssh:/usr/bin/ssh\n'
    transition = dict(override_b64=base64.b64encode(raw).decode(), sha256=issuance.core.digest(raw))
    load = dict(properties=dict(User='fc-load', Group='fc-load', ProtectSystem='strict',
        PrivateTmp='yes', EnvironmentFiles='', SystemCallFilter='~'), transition=transition)
    http = dict(properties=dict(User='root', Group='', ProtectSystem='strict', EnvironmentFiles='',
        SystemCallFilter='~'), transition=transition,
        installed_metadata=dict(environment_files_dbus=dict(type='a(sb)', data=[])))
    return load, http


def test_native_initial_consumers_use_actual_daemons_not_generation_pinned_fixture_clients():
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_http_sandbox as http
    units = execution.native_consumer_units(*initial_consumer_specifications())
    assert set(units) == {adapter.UNITS['load'], adapter.UNITS['http']}
    assert 'ExecStart=/usr/bin/python3.14 -I -B ' + load.MONITOR + ' ' + load.CONFIG in units[adapter.UNITS['load']]['definition']
    assert str(http.ARCHIVE) + ' --port 18086 --capture-gate ' in units[adapter.UNITS['http']]['definition']
    assert 'KillMode=mixed\nKillSignal=SIGTERM\nSendSIGKILL=no\nTimeoutStopSec=infinity' in units[adapter.UNITS['http']]['definition']
    assert '--client' not in str(units) and 'qualification' not in str(units)
    configuration = load.native_monitor_configuration()
    assert configuration['nodes'] == {'nl-amsterdam-1': '185.10.158.212', 'nl-amsterdam-2': '185.10.158.196'}
    assert configuration['capacity_basis'] == 'isolated-loopback-test'
    for role in ('NL1', 'NL2'):
        snapshot = load.native_snapshot_configuration(role)
        assert snapshot['gateway_id'] == 'nl-amsterdam-' + role[-1]
        assert snapshot['country'] == 'nl' and snapshot['snapshot'].endswith('/snapshot/snapshot.json')
        assert 'nodes' not in snapshot and 'remote_host' not in snapshot and 'key' not in snapshot
    with pytest.raises(Exception, match='LOAD_NATIVE_SNAPSHOT_ROLE'):
        load.native_snapshot_configuration('RU')


@pytest.mark.parametrize('defect', ['user', 'entrypoint', 'properties', 'override', 'environment-files'])
def test_native_initial_consumer_rendering_refuses_unbound_configuration(defect):
    load, http = copy.deepcopy(initial_consumer_specifications())
    if defect == 'user':
        load['properties']['User'] = 'root'
    elif defect == 'entrypoint':
        http['properties']['ExecStart'] = '/foreign'
    elif defect == 'properties':
        load['properties']['EnvironmentFiles'] = '/foreign'
    elif defect == 'override':
        http['transition']['sha256'] = '0' * 64
    else:
        http['installed_metadata']['environment_files_dbus']['data'] = [['/foreign', False]]
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL_CONSUMER|HTTP_ENVIRONMENT_FILES'):
        execution.native_consumer_units(load, http)


@pytest.fixture
def historical_native_carriers():
    from scripts import owner_week_issuance_images as images
    blueprint = os.environ.get('FC_NATIVE_RETAINED_BLUEPRINT')
    filesystem = os.environ.get('FC_NATIVE_RETAINED_CARRIERS')
    if not blueprint or not filesystem:
        pytest.skip('Historical image public carrier extraction not supplied; not physical acceptance')
    template = images.native_initial_template(issuance.read(blueprint))
    return template, Path(filesystem)


def test_historical_native_initial_carriers_are_real_files_not_generation_acceptance(historical_native_carriers):
    template, filesystem = historical_native_carriers
    observed = execution.read_native_initial_carriers(template, filesystem=filesystem)
    assert observed['read_only'] and observed['accepted_generation'] is False
    assert len(observed['carriers']['files']) == 11 and len(observed['load_view_files']) == 4
    assert all(record['uid'] == record['gid'] == 0 for record in observed['carriers']['files'].values())
    assert not {'owner', 'grant_specs', 'parent_plan', 'local', 'agent_module_b64'} & template.keys()
    assert execution.read_native_initial_carriers(template, filesystem=filesystem) == observed


@pytest.mark.parametrize('defect', ['scope', 'production', 'accepted', 'helper', 'window', 'path', 'load-view', 'uid', 'missing'])
def test_historical_initial_carrier_mutations_are_offline_refusals(historical_native_carriers, monkeypatch, tmp_path, defect):
    template, filesystem = historical_native_carriers
    template = copy.deepcopy(template)
    if defect == 'scope':
        template['scope'] = 'PRODUCTION'
    elif defect == 'production':
        template['production_credentials'] = ['forbidden']
    elif defect == 'accepted':
        template['accepted_generation'] = True
    elif defect == 'helper':
        template['approved_helpers']['root/owner_control_ssh.py'] = '0' * 64
    elif defect == 'window':
        template['expires_at'] += 1
    elif defect == 'path':
        template['carrier_roots']['root'] = '/foreign'
    elif defect == 'load-view':
        template['load_view'] = '/foreign'
    elif defect == 'missing':
        filesystem = tmp_path
    else:
        original = issuance.core.binding
        monkeypatch.setattr(issuance.core, 'binding', lambda path: dict(original(path), uid=991))
    with pytest.raises(Exception, match='ISSUANCE_NATIVE_INITIAL_'):
        execution.read_native_initial_carriers(template, filesystem=filesystem)


@pytest.fixture
def offline_initial_seed(historical_native_carriers, tmp_path):
    from scripts import owner_week_login_sandbox as login
    template, filesystem = historical_native_carriers
    template = copy.deepcopy(template)
    root = Path(os.environ['FC_NATIVE_RETAINED_BLUEPRINT']).parent
    blueprint = issuance.read(root / 'native-rendering-blueprint.json')
    template['helper_bundle'] = blueprint['parent_plan']['successor']['bundle']
    observation = execution.read_native_initial_carriers(template, filesystem=filesystem)
    public = issuance.read(root / 'native-consumer-public-keys.json')
    login_source = os.environ.get('FC_NATIVE_LOGIN_SOURCE')
    if not login_source:
        pytest.skip('Pinned login source required for offline rendering test')
    seed = tmp_path / 'offline-rendering-seed'
    seed.mkdir(mode=0o700)
    package = seed / 'owner-package'
    package.mkdir(mode=0o700)
    identity = seed / 'identity.pub'
    identity.write_bytes((root / 'fresh-ssh/native-admin.pub').read_bytes())
    identity.chmod(0o600)
    pins = seed / 'known-hosts'
    pins.write_text('offline-public-rendering-only\n')
    pins.chmod(0o600)
    owner = dict(schema=1, role='owner', issued_at=template['created_at'], expires_at=template['forward_expires_at'],
        ports=[template['ports'][node] for node in issuance.core.NODES],
        ssh=dict(path='/usr/bin/ssh', **issuance.core.binding('/usr/bin/ssh')),
        key=dict(path=str(identity), **issuance.core.binding(identity)),
        pins=dict(path=str(pins), **issuance.core.binding(pins)), host='root@185.251.89.19', ssh_port=22,
        targets=['185.10.158.212:22', '185.10.158.196:22'],
        guard=template['paths']['guard_package'] + '/continuity_transport.py',
        guard_config=template['paths']['guard_package'] + '/watchdog.json', guard_sha256='0' * 64,
        interpreter='/usr/bin/python3.14')
    issuance.write(package / 'owner.json', owner)
    issuance.write(package / 'continuity_transport.py', base64.b64decode(template['runtime']['source_b64']))
    local = dict(root=str(seed), owner_config_input=dict(path=str(package / 'owner.json'),
        **issuance.core.binding(package / 'owner.json')),
        ssh_binding=owner['ssh'], pins_binding=owner['pins'], public_identity_binding=owner['key'],
        nl_admin_identity=str(identity), agent_socket=login.AGENT)
    documents = execution.native_initial_seed_documents(template, observation, public, owner, local, Path(login_source).read_bytes())
    issuance.write(seed / 'plan.json', documents['plan'])
    issuance.write(seed / 'plan.sha256', documents['rendering_seed']['plan_sha256'].encode())
    return documents, template, seed, blueprint


def test_offline_initial_seed_is_rendering_not_accepted_history(offline_initial_seed):
    documents, template, seed, unused_blueprint = offline_initial_seed
    assert documents['scope'] == 'OFFLINE_RENDERING_SEED_ONLY'
    assert documents['production_authorization'] is documents['accepted_generation'] is False
    previous = documents['rendering_seed']['descriptor']
    assert previous['rendering_only'] and previous['accepted_generation'] is False
    assert previous['operation'] == template['operation'] and previous['simulation_only']
    assert not (seed / 'bootstrap-manifest.json').exists()
    for specifications in previous['grant_specs'].values():
        assert len(specifications) == 3 and len({entry['fingerprint'] for entry in specifications}) == 3


def test_offline_initial_seed_renders_existing_native_composition(offline_initial_seed, tmp_path):
    from scripts import owner_week_production_contract as contract
    from scripts import owner_week_production_backend as backend
    from scripts import owner_week_native_plan as native
    documents, template, seed, blueprint = offline_initial_seed
    reference = documents['rendering_seed']
    previous = contract.Predecessor(contract.FrozenDocument.freeze(reference['descriptor']), reference['plan_sha256'],
        reference['evidence_sha256'], tuple(reference['lineage']), reference['origin'])
    inventory = issuance.read(os.environ['FC_WEEK_SUCCESSOR_INVENTORY'])
    units = json.loads(json.dumps(inventory['RU']['units']).replace(blueprint['parent_plan']['operation'], template['operation']))
    tools = Path(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    candidate = contract.issue_candidate(previous, template['created_at'] + 1, 'recovery-20261215-003000-aabbccdd',
        dict(nl1=53212, nl2=53196), units, tools, seed)
    observations = dict(RU=dict(predecessor=dict(operation=template['operation'], plan_sha256=previous.plan_sha256),
        carriers=dict(files=previous.descriptor.value['carriers']['files']),
        prestate=dict(units=units, transaction=dict(state='COMMITTED', commit_decided=True))),
        **{role: dict(owner_absent=True, authorized_keys={entry['path']: {} for entry in previous.descriptor.value['grant_specs'][role]})
           for role in ('NL1', 'NL2')})
    directory = tmp_path / 'offline-native-plan'
    sources = backend.source_manifest()
    plan = native.issue(previous, candidate, documents['plan'], observations, directory, sources)
    directory.mkdir(mode=0o700)
    issuance.write(directory / 'plan.json', plan)
    issuance.write(directory / 'plan.sha256', issuance.core.digest(issuance.core.canonical(plan)).encode())
    composition = native.composition(directory, previous, candidate, tools, sources)
    assert composition['recovery'].manifest['operation'] == candidate.value['operation']
    assert composition['plan']['execution_admission'] == 'NOT_GRANTED_BY_ISSUING_PLAN'
    assert not (directory / 'receipts').exists()


def test_offline_initial_readback_uses_distinct_initial_records_and_actual_definitions(offline_initial_seed):
    documents, unused_template, unused_seed, unused_blueprint = offline_initial_seed
    route, unused_services, unused_verifier = issuance.core.legacy_components(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    frozen, unused_consumers, unused_renewal, unused_root = route.load_components(documents['plan']['successor']['bundle'])
    source = execution.native_initial_readback_source(frozen.READ_RU, dict(nl1=53212, nl2=53196))
    compile(frozen.REMOTE_COMMON + source, '<offline-initial-readback>', 'exec')
    assert 'INITIAL_CARRIERS_OBSERVED' in source and 'INITIAL_BINDINGS_OBSERVED' in source
    assert 'CONSUMERS_REBOUND' not in source and 'APPLIED' not in source
    assert "unit_state(unit,['DropInPaths'])" in source and 'import shlex' in source
    assert '53212' in source and '53196' in source and '48212' not in source and '48196' not in source


@pytest.mark.parametrize('action', [execution.prepare_native_initial_seed, execution.observe_native_initial_consumers])
def test_initial_preparation_refuses_before_writing_without_actual_guest_boundary(monkeypatch, action):
    def refused():
        raise RuntimeError('TEST_NO_ACTUAL_GUEST')
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', refused)
    with pytest.raises(RuntimeError, match='TEST_NO_ACTUAL_GUEST'):
        action({}) if action is execution.prepare_native_initial_seed else action()


def test_native_initial_owner_uses_existing_test_user_bus_and_agent():
    from scripts import owner_week_login_sandbox as login
    command = execution.native_initial_user_command(['systemctl', '--user', 'show', 'sample.service'])
    assert command[:4] == ['runuser', '-u', login.USER, '--']
    assert 'XDG_RUNTIME_DIR=/run/user/' + str(login.UID) in command
    assert 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/' + str(login.UID) + '/bus' in command
    assert 'SSH_AUTH_SOCK=' + login.AGENT in command
    assert command[-4:] == ['systemctl', '--user', 'show', 'sample.service']


def test_native_initial_owner_refuses_non_guest_before_creating_package(monkeypatch):
    def refused():
        raise RuntimeError('TEST_NO_ACTUAL_GUEST')
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', refused)
    with pytest.raises(RuntimeError, match='TEST_NO_ACTUAL_GUEST'):
        execution.start_native_initial_owner({}, {})


@pytest.mark.parametrize('defect', [None, 'finite-only', 'fingerprint', 'source-address'])
def test_offline_initial_grants_pass_the_unchanged_pinned_native_selector(offline_initial_seed, defect):
    from scripts import owner_week_issuance_images as images
    documents, template, unused_seed, unused_blueprint = offline_initial_seed
    root = Path(os.environ['FC_NATIVE_RETAINED_BLUEPRINT']).parent
    public = issuance.read(root / 'native-consumer-public-keys.json')
    rows = images.native_initial_authorized_lines(public, template['expires_at'])
    route, unused_services, unused_verifier = issuance.core.legacy_components(os.environ['FC_WEEK_SUCCESSOR_TOOLS'])
    frozen, unused_consumers, unused_renewal, unused_root = route.load_components(documents['plan']['successor']['bundle'])
    program = frozen.APPLY_GRANTS
    selector = textwrap.dedent(' ' + program[program.index('additions=[]'):program.index(' after=before+')])
    for path, lines in rows.items():
        plan = copy.deepcopy(documents['plan'])
        if defect == 'finite-only':
            lines = [line for line in lines if line.startswith('expiry-time=')]
        elif defect == 'source-address':
            lines = [line.replace('from="185.251.89.19"', 'from="127.0.0.1"') for line in lines]
        elif defect == 'fingerprint':
            for entry in plan['grant_specs']['NL1']:
                entry['fingerprint'] = 'SHA256:' + base64.b64encode(bytes.fromhex(entry['fingerprint'])).decode().rstrip('=')
        namespace = dict(plan=plan, node='NL1', path=path, before=('\n'.join(lines) + '\n').encode(),
            expiry='20261223000000Z', re=re, hashlib=hashlib, base64=base64, require=issuance.core.require)
        if defect:
            with pytest.raises(Exception, match='PERMANENT_GRANT_SCOPE' if defect == 'source-address' else 'PERMANENT_GRANT_NOT_UNIQUE'):
                exec(compile(selector, '<offline-pinned-grant-selector>', 'exec'), namespace)
            continue
        exec(compile(selector, '<offline-pinned-grant-selector>', 'exec'), namespace)
        added = namespace['additions']
        assert len(added) == (2 if path == '/root/.ssh/authorized_keys' else 1)
        assert all(line.count('expiry-time=') == 1 and 'from=' not in line for line in added)
        assert all(re.fullmatch('[a-f0-9]{64}', entry['fingerprint']) for entry in documents['plan']['grant_specs']['NL1'])
