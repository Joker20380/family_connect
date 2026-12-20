import ast
import hashlib
import copy
import json
import os
from pathlib import Path
import time
import threading

import pytest

from scripts import owner_week_native_plan as native
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_preflight as preflight
from scripts import owner_week_backend_primitives as primitives
from test_owner_week_generation import emergency


def offline_runtime_profile():
    result = {}
    package = '/var/lib/fc-profile-control/mesh2-fcb3116414571654'
    for role in ('RU', 'NL1', 'NL2'):
        names = ['node-fleet.json'] + (['controller-fleet.json', 'gateway-routes.json'] if role == 'RU' else [])
        result[role] = dict(schema='fc-disposable-native-runtime-binding-v1', role=role, read_only=True,
            scope='DISPOSABLE_RUNTIME_CONFIGURATION_ONLY', production_authorization=False,
            boot_id={'RU': 'a', 'NL1': 'b', 'NL2': 'c'}[role] * 8 + '-0000-0000-0000-' + '0' * 12,
            configurations={name: dict(path=package + '/' + name, uid=0, gid=0, mode=0o600,
                sha256=hashlib.sha256((role + name).encode()).hexdigest()) for name in names},
            source_sha256=contract.RUNTIME14, source_capsule_sha256='1' * 64,
            live='/opt/fc-issuance/' + role + '/live', state='/opt/fc-issuance/' + role + '/state',
            coordinator='/opt/fc-issuance/coordinator' if role == 'RU' else None, package=package,
            interpreter='/opt/apps/family_connect/friends-access/venv/bin/python',
            publisher_unit=None if role == 'RU' else 'fc-test-gateway.service')
    return result


def offline_profile_predecessor(profile, origin='OFFLINE_ACCEPTED_GENERATION'):
    return contract.Predecessor(contract.FrozenDocument.freeze(dict(disposable_runtime=profile, simulation_only=True)),
        '1' * 64, '2' * 64, ('offline-only',), origin)


@pytest.mark.parametrize('defect', ['production-origin', 'live', 'scope', 'uid', 'foreign-config', 'capsule'])
def test_offline_runtime_profile_refuses_wrong_scope_or_configuration(defect):
    profile = offline_runtime_profile()
    origin = 'OFFLINE_ACCEPTED_GENERATION'
    if defect == 'production-origin':
        origin = 'NATIVE_ACCEPTED_GENERATION'
    elif defect == 'live':
        profile['NL1']['live'] = '/opt/apps/family_connect/friends-restricted'
    elif defect == 'scope':
        profile['NL1']['production_authorization'] = True
    elif defect == 'uid':
        profile['NL1']['configurations']['node-fleet.json']['uid'] = 991
    elif defect == 'foreign-config':
        profile['NL2']['configurations']['controller-fleet.json'] = profile['RU']['configurations']['controller-fleet.json']
    else:
        profile['NL2']['source_capsule_sha256'] = '2' * 64
    with pytest.raises(core.Rejected, match='NATIVE_RUNTIME_PROFILE'):
        native.disposable_runtime_profile(offline_profile_predecessor(profile, origin))


@pytest.mark.parametrize('changed', [None, 'sha256', 'path', 'mode', 'uid'])
def test_native_stage_checks_actual_predecessor_manifest_binding(native_package, changed):
    composition = native.composition(**native_package)
    recovery = composition['recovery']
    tree = ast.parse(recovery.stage_source)
    guards = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and
        isinstance(node.func, ast.Name) and node.func.id == 'require' and len(node.args) == 2 and
        isinstance(node.args[1], ast.Constant) and node.args[1].value == 'ACCEPTED_CARRIER_PLAN_CHANGED']
    assert len(guards) == 1
    expected = recovery.plan['predecessor']['consumer_manifest_binding']
    actual = dict(expected)
    if changed == 'sha256': actual['sha256'] = '0' * 64
    elif changed == 'path': actual['path'] = '/foreign'
    elif changed == 'mode': actual['mode'] ^= 0o040
    elif changed == 'uid': actual['uid'] += 1
    calls = []
    def binding(path):
        calls.append(path)
        return actual
    program = compile(ast.Expression(guards[0]), '<native-stage-carrier-binding>', 'eval')
    scope = dict(P=recovery.payload(), binding=binding, require=core.require)
    if changed:
        with pytest.raises(core.Rejected, match='ACCEPTED_CARRIER_PLAN_CHANGED'):
            eval(program, scope)
    else:
        eval(program, scope)
    assert calls == [expected['path']]
    assert recovery.manifest_sha256 == core.digest(core.canonical(recovery.manifest))
    assert recovery.provenance['stage_sha256'] == core.digest(recovery.stage_source.encode())


def test_native_consumer_programs_reference_existing_bound_plan_fields(native_package):
    recovery = native.composition(**native_package)['recovery']
    payload = recovery.payload()
    for field in ('remote', 'stage', 'qualify', 'finish', 'status', 'rebind_start', 'rebind_worker'):
        source = getattr(recovery, field + '_source')
        for expression in ast.walk(ast.parse(source)):
            if not isinstance(expression, ast.Subscript):
                continue
            names = []
            current = expression
            while isinstance(current, ast.Subscript) and isinstance(current.slice, ast.Constant):
                names.insert(0, current.slice.value)
                current = current.value
            if isinstance(current, ast.Name) and current.id == 'P' and names[:1] == ['plan']:
                value = payload
                for name in names:
                    assert name in value, (field, names)
                    value = value[name]


def test_offline_layout_preserves_guards_and_actual_resource_names():
    profile = native.disposable_runtime_profile(offline_profile_predecessor(offline_runtime_profile()))
    source = "CR_BASE=Path('/opt/apps/family_connect/friends-restricted')\n"
    source += "require(binding(CR_BASE/'renewal-coordinator/transaction.json')==expected,'TRANSACTION_CHANGED')\n"
    source += "require(not (CR_BASE/'renewal-state/owner.json').exists(),'OPERATION_OWNER_PRESENT')\n"
    rendered = native.disposable_layout(source, profile)
    assert "Path('/opt/fc-issuance/coordinator/transaction.json')" in rendered
    assert 'CR_Path' not in rendered
    assert "CR_BASE/'state/owner.json'" in rendered
    assert 'TRANSACTION_CHANGED' in rendered and 'OPERATION_OWNER_PRESENT' in rendered
    assert 'NATIVE_RUNTIME_CONFIG_CHANGED' in rendered and 'NATIVE_RUNTIME_CONFIG_RACE' in rendered
    assert native.disposable_layout(source, None) == source


@pytest.mark.parametrize('scope', ['DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION', 'NATIVE_ACCEPTED_GENERATION'])
def test_offline_scoped_transition_renderer_reads_the_bound_plan_not_legacy_history(emergency, scope):
    from scripts import owner_week_adapter as adapter
    descriptor = dict(emergency['previous'], acceptance_scope=scope)
    observations = json.loads(Path(os.environ['FC_SCOPED_NATIVE_OBSERVATIONS']).read_bytes())
    candidate = core.prepare_generation(emergency['previous'], descriptor['created_at'] + 100,
        'recovery-20261214-160000-01234567', dict(nl1=53212, nl2=53196))
    result = adapter.prepare_consumer_transition(descriptor, candidate,
        {'RU': {'units': observations['RU']['prestate']['units']}}, emergency['tools'], emergency['root'])
    assert set(result['units']) == set(adapter.UNITS.values())
    descriptor['plan_sha256'] = '0' * 64
    with pytest.raises(core.Rejected, match='RENDERER_PREDECESSOR_PLAN_CHANGED'):
        adapter.prepare_consumer_transition(descriptor, candidate,
            {'RU': {'units': observations['RU']['prestate']['units']}}, emergency['tools'], emergency['root'])


@pytest.fixture
def native_package(emergency, tmp_path):
    location = os.environ.get('FC_SCOPED_NATIVE_OBSERVATIONS')
    if not location:
        pytest.skip('Retained current-generation native readback required')
    observations = json.loads(Path(location).read_bytes())
    descriptor = emergency['previous']
    previous = contract.Predecessor(contract.FrozenDocument.freeze(descriptor), descriptor['plan_sha256'],
        descriptor['accepted_evidence_sha256'], (descriptor['operation'],), 'SCOPED_FINITE_EMERGENCY')
    candidate = contract.issue_candidate(previous, descriptor['created_at'] + 100,
        'recovery-20261214-160000-01234567', dict(nl1=53212, nl2=53196),
        observations['RU']['prestate']['units'], emergency['tools'], emergency['root'])
    parent = json.loads((emergency['root'] / 'plan.json').read_bytes())
    directory = tmp_path / 'native'
    sources = {'test-only': '1' * 64}
    plan = native.issue(previous, candidate, parent, observations, directory, sources)
    directory.mkdir(mode=0o700)
    for name in ('journal', 'receipts', 'evidence'):
        (directory / name).mkdir(mode=0o700)
    raw = core.canonical(plan)
    (directory / 'plan.json').write_bytes(raw)
    (directory / 'plan.sha256').write_text(core.digest(raw) + '\n')
    (directory / 'plan.json').chmod(0o600)
    (directory / 'plan.sha256').chmod(0o600)
    return dict(directory=directory, previous=previous, candidate=candidate, tools=emergency['tools'], sources=sources)


@pytest.mark.parametrize('failed', [False, True])
def test_native_read_batch_is_bounded_ordered_and_joins_failed_siblings(monkeypatch, failed):
    reader = object.__new__(primitives.PinnedPrimitives)
    barrier = threading.Barrier(3, timeout=2)
    lock = threading.Lock()
    completed = set()
    active = []
    peak = []
    def observe(command, intent, *, stage_intent):
        assert intent == dict(index=command) and stage_intent == dict(stage='read-only')
        with lock:
            active.append(command)
            peak.append(len(active))
        barrier.wait()
        with lock:
            active.remove(command)
            completed.add(command)
        if failed and command == 1:
            raise RuntimeError('READ_UNKNOWN')
        return command
    monkeypatch.setattr(reader, 'read_command', observe)
    requests = [dict(command=index, intent=dict(index=index), stage_intent=dict(stage='read-only'))
                for index in range(6)]
    original = copy.deepcopy(requests)
    if failed:
        with pytest.raises(RuntimeError, match='READ_UNKNOWN'):
            reader.read_command_batch(requests)
    else:
        assert reader.read_command_batch(requests) == list(range(6))
    assert requests == original and completed == set(range(6))
    assert max(peak) == 3 and active == []


def test_native_plan_initializes_real_pinned_services_without_external_effects(native_package):
    result = native.composition(**native_package)
    recovery = result['recovery']
    assert recovery.manifest['files'] == native_package['candidate'].value['generation']['carriers']['files']
    assert recovery.plan['_sha256'] == core.digest((native_package['directory'] / 'plan.json').read_bytes())
    assert 'actual-switch-intent.json' in recovery.rebind_worker_source
    assert 'def week_transport_guard' in recovery.route.REMOTE_COMMON
    assert recovery.successor.get_route(recovery.plan) is recovery.route
    assert all(callable(getattr(recovery, phase)) for phase in ('stage', 'qualify', 'rebind', 'status', 'finish_current'))


def test_command_catalog_rechecks_each_host_once_per_catalog(native_package, emergency, monkeypatch):
    package = native_package
    login_source = Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    pinned = primitives.PinnedPrimitives(package['tools'], emergency['root'], package['directory'], login_source,
        scoped=dict(previous=package['previous'], candidate=package['candidate'], sources=package['sources']))
    route = pinned.scoped_composition()['route']
    original = route._ssh_argv
    calls = []
    def checked(plan, node):
        calls.append(node)
        return original(plan, node)
    monkeypatch.setattr(route, '_ssh_argv', checked)
    first = pinned.commands(package['candidate'])
    assert sorted(calls) == ['NL1', 'NL2', 'RU']
    calls.clear()
    assert pinned.commands(package['candidate']) == first
    assert sorted(calls) == ['NL1', 'NL2', 'RU']


@pytest.mark.parametrize('producer', ['absent', 'matching', 'contradictory'])
def test_fresh_grants_validate_each_receipt_once_without_caching_reads(native_package, emergency, monkeypatch, producer):
    package = native_package
    pinned = primitives.PinnedPrimitives(package['tools'], emergency['root'], package['directory'],
        emergency['manifest']['login_source']['path'],
        scoped=dict(previous=package['previous'], candidate=package['candidate'], sources=package['sources']))
    composition = pinned.scoped_composition()
    route, plan = composition['route'], composition['plan']
    pinned.execution_context = ('OFFLINE_NO_EFFECT',)
    calls = []
    def resolved(current, phase, *, fresh=False):
        assert current == plan
        calls.append((phase, fresh))
        return dict(operation=plan['operation'], plan_sha256=plan['_sha256'], phase=phase)
    monkeypatch.setattr(pinned, 'resolved_native_receipt', resolved)
    if producer != 'absent':
        receipts = package['directory'] / 'receipts'
        receipts.mkdir(mode=0o700, exist_ok=True)
        for node in ('NL1', 'NL2'):
            phase = 'grants-' + node
            result = dict(operation=plan['operation'], phase=phase if producer == 'matching' else 'foreign')
            route.write_new(receipts / (phase + '.json'), core.canonical(dict(
                operation=plan['operation'], plan_sha256=plan['_sha256'], result=result)))
    if producer == 'contradictory':
        with pytest.raises(core.Rejected, match='NATIVE_RECEIPT_CONTRADICTS_READBACK'):
            route._verify_grants(plan)
        return
    for iteration in range(2):
        calls.clear()
        result = route._verify_grants(plan)
        assert set(result) == {'NL1', 'NL2'}
        assert calls == [('grants-NL1', True), ('grants-NL2', True)]


def test_native_material_verifier_uses_causal_reader_for_later_reads(native_package, monkeypatch):
    composition = native.composition(**native_package)
    calls = []
    expected = object()
    def observe(verify, plan, route, evidence, *, bundle=None):
        calls.append((verify, plan, route, evidence, bundle))
        return expected
    monkeypatch.setattr(preflight, 'observe_material', observe)
    assert composition['verifier'].strict_verify_current(composition['plan']) is expected
    assert calls[0][1:] == (composition['plan'], composition['bridge'],
        Path(composition['plan']['local']['root']) / 'evidence', None)
    assert callable(calls[0][0])


def test_offline_disposable_runtime_composes_all_pinned_sources_without_relaxing_checks(native_package, tmp_path):
    package = native_package
    original = json.loads((package['directory'] / 'plan.json').read_bytes())
    retained_root = Path(original['local']['owner_config_input']['path']).parent.parent
    parent_root = tmp_path / 'offline-parent'
    (parent_root / 'owner-package').mkdir(mode=0o700, parents=True)
    for name in ('owner.json', 'continuity_transport.py'):
        target = parent_root / 'owner-package' / name
        target.write_bytes((retained_root / 'owner-package' / name).read_bytes())
        target.chmod(0o600)
    parent = json.loads((retained_root / 'plan.json').read_bytes())
    parent['local']['root'] = str(parent_root)
    profile = offline_runtime_profile()
    parent['disposable_runtime'] = profile
    parent_raw = core.canonical(parent)
    (parent_root / 'plan.json').write_bytes(parent_raw)
    (parent_root / 'plan.sha256').write_text(core.digest(parent_raw) + '\n')
    descriptor = package['previous'].descriptor.value
    descriptor.update(disposable_runtime=profile, simulation_only=True,
        plan_sha256=core.digest(parent_raw))
    previous = contract.Predecessor(contract.FrozenDocument.freeze(descriptor), descriptor['plan_sha256'],
        package['previous'].evidence_sha256, package['previous'].lineage, 'OFFLINE_ACCEPTED_GENERATION')
    observations = json.loads(Path(os.environ['FC_SCOPED_NATIVE_OBSERVATIONS']).read_bytes())
    observations['RU']['predecessor']['plan_sha256'] = previous.plan_sha256
    candidate = contract.issue_candidate(previous, descriptor['created_at'] + 100,
        'recovery-20261214-160000-01234567', dict(nl1=53212, nl2=53196),
        observations['RU']['prestate']['units'], package['tools'], parent_root)
    directory = tmp_path / 'disposable-native'
    plan = native.issue(previous, candidate, parent, observations, directory, package['sources'])
    directory.mkdir(mode=0o700)
    for name in ('journal', 'receipts', 'evidence'):
        (directory / name).mkdir(mode=0o700)
    raw = core.canonical(plan)
    (directory / 'plan.json').write_bytes(raw)
    (directory / 'plan.sha256').write_text(core.digest(raw) + '\n')
    for name in ('plan.json', 'plan.sha256'):
        (directory / name).chmod(0o600)
    composition = native.composition(directory, previous, candidate, package['tools'], package['sources'])
    assert composition['plan']['disposable_runtime'] == profile
    recovery = composition['recovery']
    assert "Path('/opt/fc-issuance/coordinator/transaction.json')" in recovery.rebind_start_source
    assert 'NATIVE_RUNTIME_CONFIG_CHANGED' in recovery.remote_source
    assert 'SWITCH_ADMISSION_EXPIRED' in recovery.rebind_worker_source
    assert 'expires-started<=120000000000' in recovery.rebind_worker_source
    reference = composition['verifier']._reference(composition['plan'])
    renewal = composition['bridge'].load_components(plan['successor']['bundle'])[2]
    strict = reference.strict_program(renewal)
    for guard in ('CURRENT_NOT_COMMITTED', 'CURRENT_LOCATOR_CHANGED', 'CURRENT_ARCHIVE_CHANGED_DURING_VERIFY',
                  'SOURCE_MANIFEST_CHANGED', 'RENEWAL_WRITER_ACTIVE', 'NATIVE_RUNTIME_CONFIG_CHANGED'):
        assert guard in strict
    assert 'leaf_sha256=' in strict and 'minimum_crl=' in strict and 'minimum_revision=' in strict
    assert "rr_unit('fc-test-gateway.service')" in strict
    assert reference.PACKAGES['NL2'][1] == profile['NL2']['configurations']['node-fleet.json']['sha256']
    assert set(renewal.BASES.values()) == {profile['RU']['package']}
    compile(strict, '<offline-profile-strict>', 'exec')
    compile(reference.REMOTE, '<offline-profile-diagnostic>', 'exec')
    changed = copy.deepcopy(plan)
    changed['disposable_runtime']['NL1']['configurations']['node-fleet.json']['sha256'] = '0' * 64
    (directory / 'plan.json').write_bytes(core.canonical(changed))
    (directory / 'plan.sha256').write_text(core.digest(core.canonical(changed)) + '\n')
    with pytest.raises(core.Rejected, match='NATIVE_RUNTIME_PROFILE_CHANGED'):
        native.load_bound_plan(directory, candidate, previous, package['sources'])


def test_native_observer_accepts_actual_install_intent_schema_not_an_invented_plan(native_package):
    from scripts import owner_week_issuance_execution as execution
    result = native.composition(**native_package)
    plan, manifest = result['plan'], result['recovery'].manifest
    configuration = dict(operation=plan['operation'], native_plan_sha256=plan['_sha256'],
        consumer=dict(sockets=plan['paths']['sockets'],
            wrapper_sha256=manifest['files'][manifest['roots']['root'] + '/ssh']['sha256']))
    operation = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], paths=plan['paths'], expires_at=plan['expires_at'])
    installation = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], unit_files=[], units=[],
        forward_expires_at=plan['forward_expires_at'])
    execution.native_observation_inputs(configuration, operation, installation, manifest)
    with pytest.raises(ValueError, match='ISSUANCE_NATIVE_INSTALLED_PLAN'):
        execution.native_observation_inputs(configuration, operation, dict(installation, plan_sha256='0' * 64), manifest)


def test_native_strict_material_reads_actual_leaf_and_floor_without_mutating_legacy_verifier(native_package):
    result = native.composition(**native_package)
    verifier, plan = result['verifier'], result['plan']
    reference = verifier._reference(plan)
    renewal = result['bridge'].load_components(plan['successor']['bundle'])[2]
    source = reference.strict_program(renewal)
    assert "leaf_sha256=rr_digest(material['certificate'].encode())" in source
    assert "minimum_crl=public.get('minimum_crl')" in source
    assert "minimum_revision=public.get('minimum_revision')" in source
    assert source.count("leaf_sha256=rr_digest(material['certificate'].encode())") == 1
    compile(source, '<native-strict-material>', 'exec')


def test_scoped_strict_and_scheduled_verifier_never_select_legacy_route(native_package):
    result = native.composition(**native_package)
    verifier = result['verifier']
    selected, observed, bundle = verifier._context(native_package['directory'])
    assert selected is result['bridge']
    assert observed == result['plan']
    assert bundle == Path(result['plan']['successor']['bundle'])
    assert selected.load_components(bundle)[2].__file__ == str(bundle / 'fc_renewal_recovery.py')
    imported = result['services'].import_file('_fc_services_week_verify',
        Path(native_package['tools']) / 'fc_week_verify.py')
    assert imported is verifier
    assert verifier.__loaded_sha256__ == core.TOOL_HASHES['fc_week_verify.py']
    assert contract.sha(result['plan']) == contract.sha(observed)
    with pytest.raises(core.Rejected, match='NATIVE_VERIFIER_EXPECTED_SOURCE'):
        result['services'].import_file('_fc_services_week_verify',
            Path(native_package['tools']) / 'fc_week_verify.py', expected='0' * 64)


def test_existing_primitives_use_scoped_plan_but_readiness_stays_closed(native_package, emergency):
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    readiness = native_primitives.compatibility(value['previous'], value['candidate'])
    assert readiness['production_plan_available'] is True and readiness['status'] == 'NOT_READY'
    assert 'EXACT_SOURCE_FULL_PHYSICAL_QUALIFICATION_REQUIRED' in readiness['blockers']
    assert 'PRODUCTION_OPERATOR_SIGNATURE_REQUIRED' in readiness['blockers']
    commands = native_primitives.commands(value['candidate'])
    assert [entry.target for entry in commands['PREPARE_NEW_GENERATION']] == ['NL1', 'NL2']
    assert all(entry.primitive == 'PINNED_SCOPED_STDIN_PROGRAM' for entry in commands['PREPARE_NEW_GENERATION'])
    assert commands['STAGE_NEW_ROUTE'][0].name == 'prepare'
    assert set(commands) == set(contract.adapter.STAGES)
    assert all(commands[stage] for stage in contract.adapter.STAGES)
    assert commands['ACCEPT_NEW_GENERATION'][0].modifying is True
    assert commands['ACCEPT_NEW_GENERATION'][0].paths == (str(value['directory'] / 'accepted-native.json'),)
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        native_primitives.install_successor_grant('NL1')


def test_scoped_modules_construct_once_with_concurrent_readers(native_package, emergency, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    value = native_package
    reader = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    original = native.composition
    constructions = []
    barrier = threading.Barrier(6, timeout=5)
    def construct(*args, **kwargs):
        constructions.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(native, 'composition', construct)
    def observe(index):
        barrier.wait()
        return reader.scoped_composition()
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(observe, range(6)))
    assert len(constructions) == 1
    assert all(result is results[0] for result in results)


@pytest.mark.parametrize('defect', ['plan', 'source', 'bundle', 'scope', 'memory-plan'])
def test_reused_scoped_modules_reverify_bound_inputs(native_package, emergency, monkeypatch, defect):
    value = native_package
    reader = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    composition = reader.scoped_composition()
    if defect == 'plan':
        location = value['directory'] / 'plan.json'
        document = json.loads(location.read_bytes())
        document['r1']['ports']['nl1'] += 1
        raw = core.canonical(document)
        location.write_bytes(raw)
        (value['directory'] / 'plan.sha256').write_text(core.digest(raw))
    elif defect == 'source':
        def changed():
            raise core.Rejected('SOURCE_CHANGED')
        monkeypatch.setattr(reader, 'verify_sources', changed)
    elif defect == 'bundle':
        route, _, _ = core.legacy_components(value['tools'])
        def changed(*args):
            raise core.Rejected('FROZEN_COMPONENT_CHANGED')
        monkeypatch.setattr(route, 'load_components', changed)
    elif defect == 'scope':
        reader.scoped['sources'] = dict(changed='0' * 64)
    else:
        composition['plan']['r1']['ports']['nl1'] += 1
    with pytest.raises(core.Rejected, match='NATIVE_|SOURCE_CHANGED|FROZEN_COMPONENT_CHANGED'):
        reader.scoped_composition()


def test_offline_isolated_capability_never_substitutes_for_signature_or_production_readiness(native_package, emergency, tmp_path):
    from dataclasses import asdict
    from scripts import owner_week_operator_approval as approval
    from scripts import owner_week_production_backend as backend
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        emergency['manifest']['login_source']['path'], scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    commands = {stage: [asdict(command) for command in values]
                for stage, values in native_primitives.commands(value['candidate']).items()}
    request = approval.DisposableApprovalRequest(tmp_path / 'unsigned', tmp_path / 'no-signature', {},
        value['candidate'], value['previous'], commands, backend.source_manifest(), '1' * 64,
        contract.FrozenDocument.freeze({}), tmp_path)
    native_primitives.authorization = request
    capability = native_primitives.isolated_readiness()
    assert capability['status'] == 'ISOLATED_EXECUTION_CAPABLE'
    assert capability['physical_qualification'] == 'NOT_YET_PROVEN'
    assert native_primitives.compatibility(value['previous'], value['candidate'])['status'] == 'NOT_READY'
    with pytest.raises(FileNotFoundError):
        native_primitives.native_plan()
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        contract.authorize_production(request)


def test_offline_preboot_compiles_same_all_stage_actions_without_claiming_execution(native_package, emergency, tmp_path):
    from scripts import owner_week_production_backend as backend
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        emergency['manifest']['login_source']['path'], scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    executor = backend.StageExecutor(native_primitives, value['candidate'], value['previous'], {},
        contract.FrozenDocument.freeze({}), tmp_path / 'preboot-ledger')
    proof = executor.native_preboot()
    assert set(proof['stages']) == set(contract.adapter.STAGES)
    assert proof['stages']['PREPARE_NEW_GENERATION']['commands'] == 2
    assert proof['stages']['STAGE_NEW_ROUTE']['commands'] == 2
    assert proof['effects_executed'] is proof['physical_acceptance'] is proof['production_authorization'] is False
    assert proof['scope'] == 'SOURCE_COMPLETENESS_ONLY'


def test_missing_native_receipt_needs_verified_dispatch_not_file_presence(native_package, emergency):
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    composition = native_primitives.scoped_composition()
    for phase in ('grants-NL1', 'grants-NL2', 'prepare', 'forward'):
        with pytest.raises(core.Rejected, match='NATIVE_RECEIPT_UNRESOLVED'):
            composition['route']._receipt(composition['plan'], phase)
    assert not list((value['directory'] / 'receipts').iterdir())


def test_scoped_reconciliation_reads_bound_plan_without_effect_authorization(native_package, emergency, monkeypatch):
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    composition = native_primitives.scoped_composition()
    monkeypatch.setattr(native_primitives, 'scoped_composition', lambda: composition)
    def forbidden(*args, **kwargs):
        pytest.fail('RECONCILIATION_ATTEMPTED_EFFECT_AUTHORIZATION')
    monkeypatch.setattr(native_primitives, 'native_plan', forbidden)
    assert native_primitives.read_only_plan() == composition['plan']
    assert native_primitives.read_only_consumers() is composition['recovery']
    observed = dict(operation=composition['plan']['operation'], plan_sha256=composition['plan']['_sha256'],
                    remote_mutations=False, record_bindings={})
    calls = []
    monkeypatch.setattr(composition['recovery'], 'remote', lambda program, **kwargs: calls.append(program) or observed)
    assert native_primitives.read_timer_holds() == observed
    assert calls == [primitives.TIMER_READBACK]


def test_scoped_prepare_readback_uses_bound_resources_without_effect_authorization(native_package, emergency, monkeypatch):
    from dataclasses import asdict
    from scripts import owner_week_command_acceptance as acceptance
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    composition = native_primitives.scoped_composition()
    monkeypatch.setattr(native_primitives, 'scoped_composition', lambda: composition)
    def forbidden(*args, **kwargs):
        pytest.fail('RECONCILIATION_ATTEMPTED_EFFECT_AUTHORIZATION')
    monkeypatch.setattr(native_primitives, 'native_plan', forbidden)
    observed, calls = dict(read_only=True), []
    def read(plan, node, source, parameters, **kwargs):
        calls.append((plan, node, source, parameters, kwargs))
        return observed
    monkeypatch.setattr(composition['route'], 'remote_json', read)
    command = native_primitives.commands(value['candidate'])['STAGE_NEW_ROUTE'][0]
    intent = dict(admission_sha256='1' * 64, stage_intent_sha256='2' * 64, command=asdict(command))
    result = native_primitives.read_command(command, intent)
    assert result['observation'] == observed
    assert calls[0][:3] == (composition['plan'], 'RU', acceptance.ROUTE_PREPARE_READBACK)
    assert calls[0][3]['files'] == acceptance.route_prepare_files(value['candidate'], composition['plan'])
    assert calls[0][4]['timeout'] == 30


@pytest.mark.parametrize('changed', [False, True])
def test_readback_shares_preparation_but_revalidates_inputs_after_read(native_package, emergency, monkeypatch, changed):
    from dataclasses import asdict
    package = native_package
    reader = primitives.PinnedPrimitives(package['tools'], emergency['root'], package['directory'],
        emergency['manifest']['login_source']['path'],
        scoped={name: package[name] for name in ('candidate', 'previous', 'sources')})
    composition = reader.scoped_composition()
    command = reader.commands(package['candidate'])['STAGE_NEW_ROUTE'][0]
    intent = dict(admission_sha256='1' * 64, stage_intent_sha256='2' * 64, command=asdict(command))
    calls = []
    def checked_composition():
        calls.append('inputs')
        if changed and 'read' in calls:
            raise core.Rejected('NATIVE_COMPOSITION_PLAN_CHANGED')
        return composition
    original_catalog = reader._commands
    def catalog(candidate, current):
        calls.append('catalog')
        assert current is composition
        return original_catalog(candidate, current)
    def remote(*args, **kwargs):
        calls.append('read')
        return dict(read_only=True)
    monkeypatch.setattr(reader, 'scoped_composition', checked_composition)
    monkeypatch.setattr(reader, '_commands', catalog)
    monkeypatch.setattr(composition['route'], 'remote_json', remote)
    if changed:
        with pytest.raises(core.Rejected, match='NATIVE_COMPOSITION_PLAN_CHANGED'):
            reader.read_command(command, intent)
    else:
        assert reader.read_command(command, intent)['observation'] == dict(read_only=True)
    assert calls == ['inputs', 'catalog', 'read', 'inputs']
    calls.clear()
    if not changed:
        reader.read_command(command, intent)
        assert calls == ['inputs', 'catalog', 'read', 'inputs']


def test_offline_qualification_reader_observes_publication_before_gateway_batch(native_package, emergency, monkeypatch):
    from dataclasses import asdict
    value = native_package
    reader = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    composition = reader.scoped_composition()
    monkeypatch.setattr(reader, 'scoped_composition', lambda: composition)
    calls = []
    qualification = dict(final=dict(at=int(time.time()), result='OFFLINE_ONLY'))
    sources = {node: dict(node=node, observed_at=int(time.time()) + 1) for node in ('NL1', 'NL2')}
    original = copy.deepcopy(sources)
    def remote(*args, **kwargs):
        from scripts import owner_week_consumer_batch_reader as batch
        from scripts import owner_week_command_acceptance as acceptance
        expected = batch.derive(composition['recovery'].remote_source,
            acceptance.CONSUMERS_READBACK, acceptance.CONSUMER_UNITS_READBACK)
        assert args[0] == expected + acceptance.QUALIFICATION_READBACK + '\nprint(json.dumps(observation))'
        calls.append('publication')
        return dict(qualification=qualification)
    def source_proofs():
        calls.append('gateway batch')
        assert calls == ['publication', 'gateway batch']
        return sources
    monkeypatch.setattr(composition['recovery'], 'remote', remote)
    monkeypatch.setattr(composition['recovery'], '_source_proofs', source_proofs)
    command = reader.commands(value['candidate'])['QUALIFY_CONSUMERS'][0]
    intent = dict(admission_sha256='1' * 64, stage_intent_sha256='2' * 64, command=asdict(command))
    result = reader.read_command(command, intent)['observation']
    proof = result['gateway_source_read']
    assert proof['qualification_sha256'] == contract.sha(qualification)
    assert proof['response_sha256'] == contract.sha(original)
    assert proof['started_at'] <= proof['finished_at'] <= int(time.time())
    assert proof['started_monotonic_ns'] > 0 and proof['elapsed_ns'] >= 0
    assert sources == original and result['gateway_sources'] == original


def test_current_mixed_production_runtime_is_not_baseline_disposable_admission():
    profile = offline_runtime_profile()
    profile['RU']['source_sha256'] = 'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575'
    with pytest.raises(core.Rejected, match='NATIVE_RUNTIME_PROFILE_LAYOUT'):
        native.disposable_runtime_profile(offline_profile_predecessor(profile))


@pytest.mark.parametrize('method', ['install_successor_grants', 'install_ru_route', 'start_parallel_owner',
    'stage_consumers', 'qualify_consumers', 'switch_consumers_once', 'prepare_login_launcher', 'restore_owned_timers'])
def test_scoped_effects_still_require_production_authorization(native_package, emergency, method):
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    if method == 'switch_consumers_once':
        native_primitives.live_inventory = object.__new__(preflight.LiveInventory)
    with pytest.raises(core.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
        getattr(native_primitives, method)()


def test_existing_foreign_receipt_is_not_replaced_by_resolution(native_package, emergency):
    value = native_package
    native_primitives = primitives.PinnedPrimitives(value['tools'], emergency['root'], value['directory'],
        Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py',
        scoped={name: value[name] for name in ('candidate', 'previous', 'sources')})
    composition = native_primitives.scoped_composition()
    path = value['directory'] / 'receipts/grants-NL1.json'
    raw = core.canonical(dict(operation='foreign', plan_sha256='0' * 64, result={}))
    path.write_bytes(raw)
    path.chmod(0o600)
    with pytest.raises(RuntimeError, match='PHASE_RECEIPT_MISMATCH'):
        composition['route']._receipt(composition['plan'], 'grants-NL1')
    assert path.read_bytes() == raw


@pytest.mark.parametrize('change', ['operation', 'ports', 'runtime', 'sources', 'parent', 'carrier'])
def test_modified_native_plan_refused_even_with_new_local_digest(native_package, change):
    root = native_package['directory']
    plan = json.loads((root / 'plan.json').read_bytes())
    if change == 'operation':
        plan['operation'] = 'foreign'
    elif change == 'ports':
        plan['r1']['ports']['nl1'] += 2
    elif change == 'runtime':
        plan['runtime']['sha256'] = 'f' * 64
    elif change == 'sources':
        plan['r1']['sources'] = {}
    elif change == 'parent':
        plan['predecessor']['operation'] = 'foreign'
    else:
        plan['carriers']['roots']['root'] = '/foreign'
    raw = core.canonical(plan)
    (root / 'plan.json').write_bytes(raw)
    (root / 'plan.sha256').write_text(core.digest(raw) + '\n')
    with pytest.raises(core.Rejected):
        native.composition(**native_package)


def test_exec_definition_ignores_only_systemd_execution_result_fields():
    before = '{ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -B /approved.py ; ignore_errors=no ; start_time=[Mon] ; stop_time=[Mon] ; pid=22 ; code=exited ; status=0 }'
    after = before.replace('[Mon]', '[Tue]').replace('pid=22', 'pid=33').replace('status=0', 'status=1')
    assert preflight.executable_binding(before) == preflight.executable_binding(after)
    assert preflight.executable_binding(before) != preflight.executable_binding(after.replace('/approved.py', '/foreign.py'))
    for malformed in (before + ' ' + before, before.replace('ignore_errors=no', 'ignore_errors=unknown'), before + '\nextra'):
        with pytest.raises(core.Rejected):
            preflight.executable_binding(malformed)


@pytest.mark.parametrize('change', [None, 'argv', 'ignore_errors', 'bind', 'environment', 'files', 'owner', 'route', 'grant'])
def test_stable_predecessor_ignores_timer_execution_metadata_but_preserves_configuration(change):
    from scripts import owner_week_transition_evidence as transition
    before = dict(owner={'pid': 17}, route={'path': '/old', 'observed_at': 100},
        grants={'NL1': {'expires_at': 500, 'observed_at': 100}},
        RU=dict(files={'/old': {'sha256': '1' * 64}}, units={'renewal.service': dict(
            ExecStart='{ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -B /approved.py ; ignore_errors=no ; start_time=[Mon] ; stop_time=[Mon] ; pid=22 ; code=exited ; status=0 }',
            BindPaths='/old /target', BindReadOnlyPaths='/carrier /ssh', EnvironmentFiles='/approved.env')}))
    after = copy.deepcopy(before)
    unit = after['RU']['units']['renewal.service']
    unit['ExecStart'] = unit['ExecStart'].replace('[Mon]', '[n/a]').replace('pid=22', 'pid=33').replace('code=exited', 'code=(null)').replace('status=0', 'status=0/0')
    if change == 'argv': unit['ExecStart'] = unit['ExecStart'].replace('/approved.py', '/foreign.py')
    elif change == 'ignore_errors': unit['ExecStart'] = unit['ExecStart'].replace('ignore_errors=no', 'ignore_errors=yes')
    elif change == 'bind': unit['BindPaths'] = '/foreign /target'
    elif change == 'environment': unit['EnvironmentFiles'] = '/foreign.env'
    elif change == 'files': after['RU']['files']['/old']['sha256'] = '2' * 64
    elif change == 'owner': after['owner']['pid'] = 18
    elif change == 'route': after['route']['path'] = '/new'
    elif change == 'grant': after['grants']['NL1']['expires_at'] += 1
    assert (transition.stable_predecessor(before) == transition.stable_predecessor(after)) is (change is None)


def test_json_and_offline_evidence_cannot_construct_live_collection():
    with pytest.raises(core.Rejected, match='DIRECT_LIVE_COLLECTION_REQUIRED'):
        preflight.LiveInventory({'result': 'READ_ONLY_PREFLIGHT_PASS'}, '0' * 64, time.monotonic_ns(), object())


def test_authenticated_route_records_local_causality_without_rewriting_remote_time(monkeypatch, tmp_path):
    from types import SimpleNamespace
    response = dict(observed_at=102, read_only=True)
    calls = []
    def remote(*args, **kwargs):
        calls.append((args, kwargs))
        return response
    wall = iter([100, 101])
    monotonic = iter([20, 30])
    monkeypatch.setattr(preflight.time, 'time', lambda: next(wall))
    monkeypatch.setattr(preflight.time, 'monotonic_ns', lambda: next(monotonic))
    route = preflight.EvidenceRoute(SimpleNamespace(remote_json=remote), tmp_path, started_monotonic_ns=10)
    assert route.remote_json({}, 'NL2', 'read-only program', {}, timeout=15) is response
    assert response == dict(observed_at=102, read_only=True)
    assert route.authenticated_reads == [dict(node='NL2', response_sha256=contract.sha(response),
        started_at=100, finished_at=101, started_elapsed_ns=10, finished_elapsed_ns=20)]
    assert calls == [(({}, 'NL2', 'read-only program', {}), dict(timeout=15, evidence_dir=tmp_path))]


@pytest.mark.parametrize('missing', [False, True])
def test_offline_material_reader_binds_exact_response_and_final_ru_read(tmp_path, missing):
    from types import SimpleNamespace
    responses = {name: dict(node=name, observed_at=int(time.time()) + 1)
        for name in ('RU', 'NL1', 'NL2')}
    original = copy.deepcopy(responses)
    recorded = []
    def remote(plan, node, program, payload, **keywords):
        assert keywords['evidence_dir'] == tmp_path
        return responses[node]
    def verify(plan, *, bundle, route_module):
        started = int(time.time())
        for node in ('RU', 'NL1', 'NL2', 'RU'):
            route_module.remote_json(plan, node, 'offline read', {})
        recorded.extend(route_module.authenticated_reads)
        result = copy.deepcopy(responses)
        if missing:
            result['NL2']['unread_field'] = True
        return dict(started_at=started, observed_at=int(time.time()), nodes=result)
    route = SimpleNamespace(remote_json=remote)
    if missing:
        with pytest.raises(core.Rejected, match='MATERIAL_AUTHENTICATED_READ_MISSING'):
            preflight.observe_material(verify, {}, route, tmp_path)
    else:
        health = preflight.observe_material(verify, {}, route, tmp_path)
        assert health['nodes'] == original
        assert health['authenticated_reads']['RU'] == recorded[-1]
        for node, reading in health['authenticated_reads'].items():
            assert reading['response_sha256'] == contract.sha(original[node])
            assert health['started_at'] <= reading['started_at'] <= reading['finished_at'] <= health['observed_at']
            assert 0 <= reading['started_elapsed_ns'] <= reading['finished_elapsed_ns'] <= health['reader_clock']['finished_elapsed_ns']
    assert responses == original


def test_accepted_parent_grant_readback_carries_actual_local_observation_time(monkeypatch):
    from types import SimpleNamespace
    receipt = dict(operation='offline-only', content='independent native receipt')
    def resolved(plan, phase, *, fresh):
        assert phase == 'grants-NL2' and fresh is True
        return receipt
    route = SimpleNamespace(native_predecessor_executor=SimpleNamespace(
        native=SimpleNamespace(resolved_native_receipt=resolved)))
    monkeypatch.setattr(preflight.time, 'time', lambda: 101)
    result = preflight.observe_parent_grant(dict(acceptance_scope='NATIVE_ACCEPTED_GENERATION'),
        route, None, dict(expires_at=500), 'NL2')
    assert result['observed_at'] == 101
    assert result['native_receipt_sha256'] == contract.sha(receipt)


def test_direct_collector_retains_immutable_source_and_window(native_package, monkeypatch):
    value = native_package
    native_plan = native.load_bound_plan(value['directory'], value['candidate'], value['previous'], value['sources'])
    clock = time.monotonic_ns()
    document = dict(candidate_sha256=contract.sha(value['candidate'].value['generation']),
        predecessor_sha256=value['previous'].descriptor.sha256,
        RU_window=dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                       monotonic_ns=clock, window_ns=119_000_000_000))
    monkeypatch.setattr(preflight, 'collect', lambda *args, **kwargs: document)
    result = preflight.collect_authenticated({}, {}, None, None, None, None)
    admission = result.switch_admission(value['candidate'], value['previous'], native_plan)
    assert admission['expires_monotonic_ns'] == clock + 119_000_000_000
    assert admission['collected_monotonic_ns'] == clock
    document['candidate_sha256'] = '0' * 64
    with pytest.raises(core.Rejected, match='LIVE_COLLECTOR_SOURCE_OR_DATA_CHANGED'):
        result.verify(document, contract.SOURCE_HASHES['owner_week_preflight.py'])
    with pytest.raises(AttributeError):
        result._raw = b'{}'
    monkeypatch.setattr(preflight.time, 'monotonic_ns', lambda: clock + 121_000_000_000)
    with pytest.raises(core.Rejected, match='LIVE_SWITCH_COLLECTION_EXPIRED'):
        result.switch_admission(value['candidate'], value['previous'], native_plan)


def test_programs_bind_current_parent_and_selected_ports(emergency):
    descriptor = emergency['previous']
    created = descriptor['created_at'] + 100
    previous = contract.Predecessor(contract.FrozenDocument.freeze(descriptor), descriptor['plan_sha256'],
        descriptor['accepted_evidence_sha256'], (descriptor['operation'],), 'SCOPED_FINITE_EMERGENCY')
    successor = core.prepare_generation(descriptor, created, 'recovery-20261214-160000-01234567',
                                        dict(nl1=53212, nl2=53196))
    candidate = contract.FrozenDocument.freeze(dict(operation=successor['operation'], generation=successor))
    plan = json.loads((emergency['root'] / 'plan.json').read_text())
    programs = native.programs(previous, candidate, emergency['tools'], plan['successor']['bundle'])
    assert descriptor['operation'] in programs['REMOTE_COMMON']
    assert candidate.sha256 in programs['REMOTE_COMMON']
    assert 'recovery-20261207-' not in programs['REMOTE_COMMON']
    for name in ('PREPARE_ROUTE', 'VERIFY_RU', 'STATUS_REMOTE'):
        assert '48212' not in programs[name] and '48196' not in programs[name]
        assert '53212' in programs[name] and '53196' in programs[name]
    worker = programs['REBIND_WORKER']
    assert worker.index('actual-switch-intent.json') < worker.index("audit/'overrides-intent.json'")
    assert "actual-http-switch-intent.json" in worker
    assert 'r2_write_override(CR_HTTP,stage)' in worker
    assert 'completed<guarded[\'expires_monotonic_ns\']' in worker


def switch_context():
    now = time.monotonic_ns()
    admission = dict(operation='operation-bound', plan_sha256='1' * 64,
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        collected_monotonic_ns=now, expires_monotonic_ns=now + 120_000_000_000)
    context = dict(time=time, Path=Path, hashlib=hashlib, canonical=core.canonical, require=core.require,
        P=dict(plan=dict(operation=admission['operation'], _sha256=admission['plan_sha256'],
            predecessor=dict(forward_expires_at=int(time.time()) + 3600)), switch_admission=admission))
    exec(compile(native.SWITCH_GUARD, '<exact-worker-switch-guard>', 'exec'), context)
    return context


def test_switch_guard_uses_same_boot_monotonic_clock_and_stamp_has_no_duplicate_keys():
    context = switch_context()
    result = context['r1_switch_guard']()
    assert result['collected_monotonic_ns'] <= result['effect_monotonic_ns'] < result['expires_monotonic_ns']
    assert 'operation' not in result and 'plan_sha256' not in result
    assert result['admission_sha256'] == contract.sha(context['P']['switch_admission'])


@pytest.mark.parametrize('kind', ['operation', 'plan', 'boot', 'expired', 'future', 'extend', 'boolean', 'headroom'])
def test_actual_switch_guard_refuses_without_effect(kind):
    context = switch_context()
    admission = context['P']['switch_admission']
    if kind == 'operation':
        admission['operation'] = 'foreign'
    elif kind == 'plan':
        admission['plan_sha256'] = '2' * 64
    elif kind == 'boot':
        admission['boot_id'] = 'different-boot'
    elif kind == 'expired':
        admission['expires_monotonic_ns'] = time.monotonic_ns() - 1
    elif kind == 'future':
        admission['collected_monotonic_ns'] = time.monotonic_ns() + 1_000_000_000
    elif kind == 'extend':
        admission['expires_monotonic_ns'] += 1
    elif kind == 'boolean':
        admission['collected_monotonic_ns'] = True
    else:
        context['P']['plan']['predecessor']['forward_expires_at'] = int(time.time()) + 1799
    with pytest.raises(core.Rejected):
        context['r1_switch_guard']()
