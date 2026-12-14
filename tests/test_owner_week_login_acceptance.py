"""Offline login semantic fixtures; never a user-systemd or login qualification."""

import copy
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess

import pytest

from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_command_acceptance as acceptance
from scripts import owner_week_login_adapter as login
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from test_owner_week_command_acceptance import grant
from test_owner_week_login_adapter import populate_catalog


@pytest.fixture
def login_readback(grant, tmp_path, monkeypatch):
    original, _, _, _ = grant
    source = Path.home() / '.local/lib/family-connect/owner-autostart-20261208/fc_owner_autostart.py'
    assert source.is_file(), 'Retained accepted login source required'
    generation = original.candidate.value['generation']
    generation['owner'] = dict(scope='OFFLINE_OWNER_CONFIG_FIXTURE')
    candidate = contract.FrozenDocument.freeze(dict(operation=generation['operation'], generation=generation))
    plan = copy.deepcopy(original.plan)
    plan.update(created_at=100, expires_at=604900, forward_expires_at=604899,
                local=dict(root=str(tmp_path / 'generation'), agent_socket='/offline/not-an-agent'))
    plan['r1'] = dict(candidate_sha256=candidate.sha256, ports=generation['ports'])
    configuration = contract.sha(generation['owner'])
    raw = login.render(source.read_bytes(), plan, configuration)
    package = Path(plan['local']['root']) / 'owner-package'
    package.mkdir(mode=0o700, parents=True)
    script = package / 'scoped-login.py'
    script.write_bytes(raw)
    script.chmod(0o400)
    config = package / 'owner.json'
    config.write_bytes(core.canonical(generation['owner']))
    config.chmod(0o400)
    namespace = dict(__name__='_offline_login_readback', __file__=str(script))
    exec(compile(raw, '<bound-offline-login>', 'exec'), namespace)
    root = tmp_path / 'installation' / plan['operation']
    root.parent.mkdir(mode=0o700)
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'configuration'))
    units = tmp_path / 'configuration/systemd/user'
    units.mkdir(mode=0o700, parents=True)
    (units / 'default.target.wants').mkdir(mode=0o700)
    namespace['locations'] = lambda: (root, units)
    namespace['r2_linger'] = lambda: 'no'
    owner = dict(Id=plan['paths']['owner_unit'], LoadState='loaded', ActiveState='active',
        SubState='running', MainPID='123', InvocationID='a' * 32, ExecStart='offline-source-bound-owner')
    launcher = dict(Id=namespace['LAUNCHER_UNIT'], LoadState='not-found', ActiveState='inactive',
                    SubState='dead', MainPID='0')
    namespace['state'] = lambda unit: dict(owner if unit == namespace['OWNER_UNIT'] else launcher)
    def forbidden(*args, **kwargs):
        pytest.fail('NATIVE_EFFECT_IN_OFFLINE_LOGIN_TEST')
    monkeypatch.setattr(subprocess, 'run', forbidden)
    populate_catalog((namespace, raw, plan, root, units, owner, launcher))
    paths = namespace['r2_paths']()
    settings = json.loads(paths['settings'].read_bytes())
    launcher['ExecStart'] = 'path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -I ' + str(paths['script']) + \
        ' --run --settings ' + str(paths['settings']) + ' --settings-sha ' + contract.sha(settings) + \
        ' --self-sha ' + core.digest(raw) + ' ; ignore_errors=no'
    status = namespace['r2_catalog_status'](dict(launcher=launcher, owner=owner, expires_at=plan['expires_at']))
    observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
        observed_at=102, monotonic_ns=1000000000, boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        status=status, intent=json.loads(namespace['r2_catalog_intent_path']().read_bytes()), settings=settings,
        actual_resources={name: namespace['r2_resource'](path) for name, path in paths.items()},
        script_binding=namespace['binding'](script), config_binding=namespace['binding'](config),
        process=dict(pid=123, invocation=owner['InvocationID'], operation=plan['operation'],
            plan_sha256=plan['_sha256'], config_sha256=configuration, expires_at=plan['forward_expires_at'],
            boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', starttime='456'))
    command = primitives.Command('PREPARE_LOGIN_LAUNCHER', 'login-install', 'OWNER',
        'BOUND_ACCEPTED_LOGIN_INSTALLER', (), (str(script), str(root)), True, core.digest(raw), plan['_sha256'])
    intent = dict(operation=plan['operation'], recorded_at=100, admission_sha256='3' * 64,
        stage_intent_sha256='4' * 64, command=asdict(command))
    verifier = acceptance.NativeCommandAcceptance(candidate, plan, 'cleanup-fixture', login_source=raw)
    return verifier, command, intent, verifier.envelope(command, intent, observed)


def test_offline_login_acceptance_binds_real_temporary_files_and_unit_definition(login_readback):
    verifier, command, intent, evidence = login_readback
    result = verifier.verify(command, intent, evidence, 102)
    assert result['target'] == 'OWNER'
    assert len(result['resources']) == 1
    assert len(result['catalog']['resources']) == 7
    assert result['runtime_resources'] == {}
    assert 'verdict' not in evidence['observation']
    compile(acceptance.LOGIN_READBACK, '<independent-login-readback>', 'exec')


@pytest.mark.parametrize('changed', ['no-source', 'source', 'config', 'scope', 'prestate', 'file',
    'mode', 'symlink', 'settings', 'unit', 'launcher', 'exec', 'owner', 'process', 'boot', 'expiry',
    'parents', 'linger', 'catalog-hash', 'missing-resource', 'json-verdict'])
def test_login_ack_or_incomplete_conflicting_resources_cannot_be_applied(login_readback, changed):
    verifier, command, intent, evidence = login_readback
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    catalog = observed['status']['resource_catalog']
    if changed == 'no-source': verifier.login_source = None
    elif changed == 'source': observed['script_binding']['sha256'] = '0' * 64
    elif changed == 'config': observed['config_binding']['sha256'] = '0' * 64
    elif changed == 'scope': catalog['plan_sha256'] = '0' * 64
    elif changed == 'prestate': observed['intent']['resources']['root']['present'] = True
    elif changed == 'file': observed['actual_resources']['script']['sha256'] = '0' * 64
    elif changed == 'mode': observed['actual_resources']['unit']['mode'] = 0o644
    elif changed == 'symlink': observed['actual_resources']['enablement']['target'] = '/foreign'
    elif changed == 'settings': observed['settings']['agent_hint'] = '/foreign'
    elif changed == 'unit': observed['actual_resources']['unit']['sha256'] = '0' * 64
    elif changed == 'launcher': observed['status']['launcher']['ActiveState'] = 'inactive'
    elif changed == 'exec': observed['status']['launcher']['ExecStart'] = 'foreign'
    elif changed == 'owner': observed['status']['owner']['InvocationID'] = 'b' * 32
    elif changed == 'process': observed['process']['pid'] = True
    elif changed == 'boot': observed['process']['boot_id'] = 'previous-boot'
    elif changed == 'expiry': observed['process']['expires_at'] += 1
    elif changed == 'parents': catalog['preserved_parents'] = {}
    elif changed == 'linger': catalog['linger'] = 'yes'
    elif changed == 'catalog-hash': observed['status']['resource_catalog_binding']['sha256'] = '0' * 64
    elif changed == 'missing-resource': del observed['actual_resources']['unit']
    else: observed['status'] = dict(result='PASS')
    with pytest.raises((core.Rejected, KeyError)):
        verifier.verify(command, intent, evidence, 102)


@pytest.mark.parametrize('changed', ['script', 'unit', 'symlink', 'mode', 'settings', 'prestate'])
def test_coherently_rehashed_login_catalog_does_not_replace_native_semantics(login_readback, changed):
    verifier, command, intent, evidence = login_readback
    evidence = copy.deepcopy(evidence)
    observed = evidence['observation']
    actual = observed['actual_resources']
    catalog = observed['status']['resource_catalog']
    if changed in ('script', 'unit'):
        actual[changed]['sha256'] = '0' * 64
    elif changed == 'symlink':
        actual['enablement']['target'] = '/foreign'
    elif changed == 'mode':
        actual['unit']['mode'] = 0o644
    elif changed == 'settings':
        observed['settings']['operation'] = 'foreign'
        actual['settings']['sha256'] = contract.sha(observed['settings'])
    else:
        observed['intent']['resources']['root']['present'] = True
        catalog['intent_sha256'] = contract.sha(observed['intent'])
    catalog['resources'] = copy.deepcopy(actual)
    observed['status']['resource_catalog_binding']['sha256'] = contract.sha(catalog)
    with pytest.raises(core.Rejected):
        verifier.verify(command, intent, evidence, 102)
