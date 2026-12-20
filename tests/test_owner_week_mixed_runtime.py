import copy
import json
from pathlib import Path

import pytest

from scripts import owner_week_mixed_runtime as mixed
from scripts import owner_week_native_plan as native
from scripts import owner_week_successor as core
from test_owner_week_native_plan import offline_runtime_profile, offline_profile_predecessor
from test_owner_week_native_plan import native_package
from test_owner_week_generation import emergency
from test_owner_week_full_timer_binding import full_disposable_executor


@pytest.fixture
def spec():
    path = Path('/mnt/data/family-connect-work/runtime14-preacquire-20261220T1340Z/candidate-final/candidate-manifest.json')
    if not path.exists():
        pytest.skip('retained exact candidate manifest required')
    manifest = json.loads(path.read_bytes())
    return mixed.verify_spec(dict(schema=mixed.SCHEMA, simulation_only=True, production_authorization=False,
        baseline_files=manifest['baseline_files'], candidate_files=manifest['source_files'], api_sha256=mixed.API,
        serializer_sha256=mixed.SERIALIZER, production_reference_sha256='1'*64, consumer_roles=mixed.consumer_roles()))


@pytest.fixture
def profile(spec):
    return {role:mixed.extend(value, spec, {name:dict(path=mixed.PACKAGE+'/'+name,
        uid=0,gid=0,mode=0o600,sha256=core.digest(name.encode())) for name in
        ('node-fleet.json','controller-fleet.json')} if role=='RU' else {})
        for role,value in offline_runtime_profile().items()}


def test_baseline_refusal_is_not_a_two_hash_allowlist():
    value = offline_runtime_profile()
    value['RU']['source_sha256'] = mixed.CANDIDATE
    with pytest.raises(core.Rejected, match='NATIVE_RUNTIME_PROFILE_LAYOUT'):
        native.disposable_runtime_profile(offline_profile_predecessor(value))


def test_explicit_mixed_profile_preserves_baseline_control_and_sources(profile):
    result = native.disposable_runtime_profile(offline_profile_predecessor(profile))
    assert result == profile
    assert result['RU']['source_sha256'] == mixed.BASELINE
    assert result['RU']['mixed_runtime']['renewal_source'] == mixed.CANDIDATE
    assert result['RU']['mixed_runtime']['directory_source'] == mixed.BASELINE
    assert result['NL1']['mixed_runtime']['renewal_source'] is None
    program = native.disposable_layout('pass\n', result)
    assert mixed.PACKAGE in program and 'MIXED_RUNTIME_PAYLOAD_CHANGED' in program
    compile(program, '<mixed>', 'exec')
    assert native.disposable_runtime_profile(offline_profile_predecessor(profile)) == result


@pytest.mark.parametrize('fault', ['nl-candidate','ru-runtime','swapped-configs','foreign-source','payload',
    'profile-mix','missing-simulation','production','missing-provenance','argv','origin','consumer-map'])
def test_mixed_profile_refuses_wrong_roles_and_provenance(profile, fault):
    value = copy.deepcopy(profile)
    ru = value['RU']['mixed_runtime']
    if fault=='nl-candidate': value['NL1']['source_sha256']=mixed.CANDIDATE
    if fault=='ru-runtime': ru['renewal_source']=mixed.BASELINE
    if fault=='swapped-configs': ru['candidate_configs']['node-fleet.json']['path']=mixed.PACKAGE+'/controller-fleet.json'
    if fault=='foreign-source': ru['specification']['candidate_files']['node.py']='0'*64
    if fault=='payload': ru['specification']['api_sha256']='0'*64
    if fault=='profile-mix': value['NL2'].pop('mixed_runtime')
    if fault=='missing-simulation': ru['specification']['simulation_only']=False
    if fault=='production': value['RU']['production_authorization']=True
    if fault=='missing-provenance': ru['specification_sha256']='0'*64
    if fault=='argv': ru['renewal_argv'][4]=mixed.BASE+'/renewal'
    if fault=='origin': ru['import_origins']['renewal']['node.py']=mixed.BASE+'/renewal/node.py'
    if fault=='consumer-map': ru['specification']['consumer_roles']['RU']['directory']['source']=mixed.CANDIDATE
    with pytest.raises(core.Rejected):
        native.disposable_runtime_profile(offline_profile_predecessor(value))


def test_generated_configs_preserve_db_authority_and_remote_sources(spec):
    node = dict(role='RU',source_sha256=mixed.BASELINE,source_files=spec['baseline_files'],api_sha256=mixed.API,
        database='/opt/fc-issuance/product.sqlite',state='/opt/fc-issuance/RU/state',authority='own-test-only')
    controller = dict(node_config=mixed.BASE+'/node-fleet.json',coordinator_state='/opt/fc-issuance/coordinator',
        nl_source_sha256=mixed.BASELINE,secondary=dict(source_sha256=mixed.BASELINE))
    result=mixed.configs(node,controller,spec)
    assert result['node'] == dict(node,source_files=spec['candidate_files'],source_sha256=mixed.CANDIDATE)
    assert result['controller'] == dict(controller,node_config=mixed.PACKAGE+'/node-fleet.json')
    with pytest.raises(core.Rejected, match='NODE_PREIMAGE'):
        mixed.configs(controller,node,spec)


def test_mixed_full_catalog_and_original_clock_reconstruction(profile, monkeypatch, request):
    import test_owner_week_full_timer_binding as fixtures
    from test_owner_week_full_login import test_full_reconstruction_restores_catalog_clock_not_lifetime
    monkeypatch.setattr(fixtures, 'offline_runtime_profile', lambda: copy.deepcopy(profile))
    executor = request.getfixturevalue('full_disposable_executor')
    test_full_reconstruction_restores_catalog_clock_not_lifetime(executor, monkeypatch)


def test_public_source_selector_is_readable_without_private_test_directory(tmp_path, spec, monkeypatch):
    from scripts import owner_week_issuance_sandbox as issuance
    monkeypatch.setattr(issuance, 'fixture_boundary', lambda: None)
    monkeypatch.setattr(mixed, 'selected', lambda: spec)
    mixed.stage_overlay(tmp_path, 'NL1', spec)
    path = tmp_path/str(mixed.MARKER).lstrip('/')
    assert mixed.MARKER.parent == Path('/opt/fc-root-runtime')
    assert path.stat().st_mode & 0o777 == 0o644
    assert json.loads(path.read_bytes()) == spec
    assert not (tmp_path/'opt/fc-test').exists()
