import os
from pathlib import Path

import pytest

from control.application_installed_arm import inspect_mapping, stage, units
from control.docker_cold import digest
from scripts.control_ha_initial import read


@pytest.mark.parametrize('fault',[None,'store','software','target_scope','gate'])
def test_first_boot_preserves_all_nonvolatile_inputs(fault):
    from copy import deepcopy
    from control.application_installed_bootstrap import existing_inputs
    prior = dict(store={'records':{'existing':'sealed'}},software={'entry':'hash'},target_scope={'pin':'original'},
                 pins={'runtime':{'ino':1},'gate':{'ino':2}})
    current = deepcopy(prior)
    current['pins']['runtime'] = None
    if fault == 'gate':
        current['pins']['gate']['ino'] = 3
    elif fault:
        current[fault] = {}
    if fault:
        with pytest.raises(ValueError,match='INSTALLED_INITIAL_INPUT_CHANGED'):
            existing_inputs(prior,current)
    else:
        existing_inputs(prior,current)


@pytest.fixture
def preparation(tmp_path):
    business = tmp_path/'business'
    business.mkdir(mode=0o700)
    (business/'keep').write_bytes(b'nonempty existing state')
    source = tmp_path/'entry.py'
    source.write_bytes(b'unchanged executable source')
    unit_root = tmp_path/'units'
    unit_root.mkdir()
    mapping = inspect_mapping(dict(source=str(business),disposition='business',uid=os.getuid(),gid=os.getgid(),
                                   mode=0o700,kind='directory'))
    manifest = dict(sources={str(source):digest(source)},persistent=[mapping])
    plan = dict(manifest=manifest,units={'fc-installed-application.service':'[Service]\nType=oneshot\n'},armed_boot='current')
    return plan,tmp_path/'application.json',tmp_path/'arming',unit_root,business


def test_staging_repeat_and_lost_return_keep_existing_data(preparation):
    plan,manifest,evidence,unit_root,business = preparation
    stage(plan,manifest,evidence,unit_root=unit_root)
    retained = {path: path.read_bytes() for path in (manifest,evidence/'arming-intent.json',evidence/'arming-staged.json')}
    stage(plan,manifest,evidence,unit_root=unit_root)
    assert all(path.read_bytes() == value for path,value in retained.items())
    assert (business/'keep').read_bytes() == b'nonempty existing state'


def test_interrupted_staging_resumes_only_identical_bytes(preparation,monkeypatch):
    from control import application_installed_arm as arm
    plan,manifest,evidence,unit_root,business = preparation
    real = arm.publish
    def interrupted(path,value):
        if path == manifest:
            raise RuntimeError('lost before manifest publication')
        return real(path,value)
    monkeypatch.setattr(arm,'publish',interrupted)
    with pytest.raises(RuntimeError,match='lost before'):
        stage(plan,manifest,evidence,unit_root=unit_root)
    assert (evidence/'arming-intent.json').exists() and not (evidence/'arming-staged.json').exists()
    original = (unit_root/'fc-installed-application.service').stat().st_ino
    monkeypatch.setattr(arm,'publish',real)
    stage(plan,manifest,evidence,unit_root=unit_root)
    assert (unit_root/'fc-installed-application.service').stat().st_ino == original
    assert read(manifest) == plan['manifest'] and (business/'keep').read_bytes() == b'nonempty existing state'


@pytest.mark.parametrize('fault',['input','source','unit','manifest'])
def test_drift_refuses_before_units_or_business_mutation(preparation,fault):
    plan,manifest,evidence,unit_root,business = preparation
    if fault == 'input':
        business.rename(business.with_name('original'))
        business.mkdir(mode=0o700)
    elif fault == 'source':
        Path(next(iter(plan['manifest']['sources']))).write_bytes(b'changed source')
    elif fault == 'unit':
        (unit_root/'fc-installed-application.service').write_bytes(b'foreign unit')
        plan['units'] = {'fc-earlier.service':'[Service]\n',**plan['units']}
    else:
        manifest.write_text('{}')
        manifest.chmod(0o600)
    before = {path: path.read_bytes() for path in unit_root.iterdir()}
    with pytest.raises(ValueError,match='INSTALLED_'):
        stage(plan,manifest,evidence,unit_root=unit_root)
    assert {path:path.read_bytes() for path in unit_root.iterdir()} == before
    assert not (evidence/'arming-intent.json').exists()
    data = business.with_name('original') if fault == 'input' else business
    assert (data/'keep').read_bytes() == b'nonempty existing state'


@pytest.mark.parametrize('fault',['missing','ownership','mode','type','link'])
def test_existing_input_preconditions(tmp_path,fault):
    path = tmp_path/'existing'
    path.mkdir(mode=0o700)
    row = dict(source=str(path),disposition='business',uid=os.getuid(),gid=os.getgid(),mode=0o700,kind='directory')
    if fault == 'missing':
        path.rmdir()
    elif fault == 'ownership':
        row['uid'] += 1
    elif fault == 'mode':
        path.chmod(0o755)
    elif fault == 'type':
        row['kind'] = 'file'
    else:
        path.rename(tmp_path/'target')
        path.symlink_to(tmp_path/'target')
    with pytest.raises((FileNotFoundError,ValueError)):
        inspect_mapping(row)


def test_persistent_boot_and_collectors_have_no_startup_ordering_cycle():
    support = dict(source='/opt/fc/source',python='/opt/basic-python/bin/python',runtime='/run/fc-support',
        gate='/var/lib/fc/gate',projection_source={'kind':'restricted-ssh','gate':'/var/lib/fc/collector-gate'})
    contract = dict(collector_units=['fc-bindings','fc-feed'],runtime='/var/lib/fc/runtime',
        support_registry='/var/lib/fc/initial',support_configuration='/etc/fc/support.json')
    rendered = units(contract,support,Path('/etc/fc/application.json'),Path('/etc/fc/manifest.json'),'fc-runtime.service')
    assert 'control.application_boot' in rendered['fc-installed-application.service']
    for name in ('fc-bindings','fc-feed'):
        assert 'After=fc-installed-application' not in rendered[name+'.service']
        assert 'WantedBy=timers.target' not in rendered[name+'.timer']
        assert 'WantedBy=fc-installed-normal.target' in rendered[name+'.timer']
        assert '/var/lib/fc/collector-gate' in rendered[name+'.service']
        assert 'FC_INITIAL_SYSTEM_FIXTURE' not in rendered[name+'.service']


def test_legacy_renderer_does_not_require_initial_configuration_fields(tmp_path):
    support = dict(collectors={kind:dict(python='/opt/qualified/bin/python', aliases='/etc/fc/aliases.json')
                              for kind in ('bindings','notifications')})
    contract = dict(support_backend='legacy-resume', collector_units=['fc-bindings','fc-feed'],
        runtime='/var/lib/fc/runtime', support_registry='/var/lib/fc/legacy',
        support_configuration=str(tmp_path/'legacy.json'))
    rendered = units(contract, support, tmp_path/'application.json', tmp_path/'manifest.json', 'fc-runtime.service')
    assert 'control.application_boot' in rendered['fc-installed-application.service']
    assert '/opt/qualified/bin/python' in rendered['fc-installed-application.service']
    for name in contract['collector_units']:
        assert 'application_legacy_collect.py' in rendered[name+'.service']
        assert 'FC_PSEUDONYM_ALIASES=/etc/fc/aliases.json' in rendered[name+'.service']
        assert 'After=fc-installed-application' not in rendered[name+'.service']
        assert 'OnUnitActiveSec=20' in rendered[name+'.timer']
    support['collectors']['bindings']['python'] = '/opt/foreign/bin/python'
    with pytest.raises(ValueError, match='LEGACY_COLLECTOR_INTERPRETER'):
        units(contract, support, tmp_path/'application.json', tmp_path/'manifest.json', 'fc-runtime.service')
