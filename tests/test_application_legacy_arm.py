import hashlib
import json
import os
from pathlib import Path
import stat

import pytest

from control import application_legacy_arm as arm
from control import application_installed_bootstrap as bootstrap
from control.docker_cold import digest


@pytest.fixture
def staged(tmp_path, monkeypatch):
    units = tmp_path/'units'
    units.mkdir()
    runtime = tmp_path/'runtime'
    runtime.mkdir(mode=0o700)
    contract = tmp_path/'contract.json'
    contract.write_text(json.dumps(dict(support_backend='legacy-resume', runtime=str(runtime),
                                       support_configuration=str(tmp_path/'support.json'))))
    contract.chmod(0o600)
    source = tmp_path/'source.py'
    source.write_text('pass\n')
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(schema=1, runtime=str(runtime), persistent=[],
        sources={str(source): digest(source)})))
    manifest.chmod(0o600)
    plan = dict(schema='fc-legacy-application-arming-v1', manifest=json.loads(manifest.read_text()),
        manifest_path=str(manifest), contract_path=str(contract), inputs_path=str(tmp_path/'inputs.json'),
        units={arm.APPLICATION: '[Service]\nType=oneshot\nExecStart=/bin/false\n',
               'docker.service.d/fc-cold.conf': '[Unit]\nConditionPathExists=/run/fc-no-legacy-runtime-authority\n'},
        stage_sha256='a'*64, stage_complete_sha256='b'*64, package='c'*64,
        preparation_sha256='d'*64, armed_boot='original-boot', capture_lease=None)
    monkeypatch.setattr(arm, 'UNIT_ROOT', units)
    monkeypatch.setattr(arm, 'load', lambda path: json.loads(Path(path).read_text()))
    monkeypatch.setattr(bootstrap, 'load', arm.load)
    monkeypatch.setattr(arm, 'validate_stage', lambda *args: plan)
    monkeypatch.setattr(arm, 'boot', lambda: 'original-boot')
    calls = []
    monkeypatch.setattr(arm.staging, 'application', lambda *args: calls.append('live-preflight'))
    def command(arguments):
        calls.append(tuple(arguments))
        if arguments[1] == 'show':
            return ('FragmentPath='+str(units/arguments[2])+'\nNeedDaemonReload=no\nDropInPaths=\nLoadState=loaded\n').encode()
        assert arguments == ['systemctl', 'daemon-reload']
        return b''
    monkeypatch.setattr(arm, 'execute', command)
    if os.geteuid() != 0:
        real_require = arm.require
        def ownership(condition, reason):
            if reason == 'LEGACY_ARM_DIRECTORY_OWNER':
                return
            real_require(condition, reason)
        monkeypatch.setattr(arm, 'require', ownership)
        def check(path, expected):
            info = path.lstat()
            assert info.st_uid == os.getuid()
            assert info.st_nlink == 1
            arm.require(not path.is_symlink() and stat.S_IMODE(info.st_mode) == 0o644 and
                        digest(path) == expected, 'LEGACY_ARM_UNIT_DRIFT')
        monkeypatch.setattr(arm, 'check_file', check)
        def verify(plan):
            for name, content in plan['units'].items():
                check(arm.unit_path(name), hashlib.sha256(content.encode()).hexdigest())
            wanted = units/arm.WANTS
            arm.require(wanted.is_symlink() and os.readlink(wanted) == '../'+arm.APPLICATION,
                        'LEGACY_ARM_ENABLEMENT_DRIFT')
        monkeypatch.setattr(arm, 'verify_publication', verify)
    return contract, tmp_path/'inputs.json', manifest, plan, calls


def test_staged_armed_repeat_no_start(staged):
    contract, inputs, manifest, plan, calls = staged
    previous_umask = os.umask(0o077)
    try:
        assert arm.arm(contract, inputs, manifest)['result'] == 'LEGACY_ARMED_NEXT_BOOT'
        home = Path(plan['manifest']['runtime'])/'application-arming'
        retained = {path: (path.stat().st_ino, path.read_bytes()) for path in home.glob('*.json')}
        assert arm.verify_armed(contract) == plan
        arm.arm(contract, inputs, manifest)
        assert retained == {path: (path.stat().st_ino, path.read_bytes()) for path in retained}
        assert calls.count('live-preflight') == 1
        assert calls.count(('systemctl', 'daemon-reload')) == 1
        assert not any('start' in call or 'restart' in call for call in calls)
        assert stat.S_IMODE((arm.UNIT_ROOT/'docker.service.d').stat().st_mode) == 0o755
    finally:
        os.umask(previous_umask)


@pytest.mark.parametrize('point', ['intent', 'unit1', 'unit2', 'staged', 'reload', 'complete'])
def test_interrupted_publication_replacement(staged, monkeypatch, point):
    contract, inputs, manifest, plan, calls = staged
    original_publish, original_unit, original_execute = arm.publish, arm.publish_unit, arm.execute
    counter = 0
    def record(path, value):
        original_publish(path, value)
        if path.name == 'arming-'+point+'.json':
            raise TimeoutError('REPLY_LOST')
    def unit(name, content):
        nonlocal counter
        original_unit(name, content)
        counter += 1
        if point == 'unit'+str(counter):
            raise TimeoutError('REPLY_LOST')
    def command(arguments):
        result = original_execute(arguments)
        if point == 'reload' and arguments[1] == 'daemon-reload':
            raise TimeoutError('REPLY_LOST')
        return result
    monkeypatch.setattr(arm, 'publish', record)
    monkeypatch.setattr(arm, 'publish_unit', unit)
    monkeypatch.setattr(arm, 'execute', command)
    with pytest.raises(TimeoutError):
        arm.arm(contract, inputs, manifest)
    home = Path(plan['manifest']['runtime'])/'application-arming'
    intent = (home/'arming-intent.json').read_bytes()
    retained = {path: (path.stat().st_ino, path.read_bytes()) for path in arm.UNIT_ROOT.rglob('*')
                if path.is_file() and not path.is_symlink()}
    monkeypatch.setattr(arm, 'publish', original_publish)
    monkeypatch.setattr(arm, 'publish_unit', original_unit)
    monkeypatch.setattr(arm, 'execute', original_execute)
    assert arm.arm(contract, inputs, manifest)['result'] == 'LEGACY_ARMED_NEXT_BOOT'
    assert (home/'arming-intent.json').read_bytes() == intent
    assert retained == {path: (path.stat().st_ino, path.read_bytes()) for path in retained}
    assert calls.count('live-preflight') == 1


@pytest.mark.parametrize('field', ['package', 'preparation_sha256', 'units', 'manifest', 'stage_sha256'])
def test_intent_drift_refused(staged, field):
    contract, inputs, manifest, plan, calls = staged
    arm.arm(contract, inputs, manifest)
    if field == 'units':
        plan[field][arm.APPLICATION] += 'Restart=always\n'
    elif field == 'manifest':
        plan[field]['sources']['/foreign'] = 'f'*64
    else:
        plan[field] = 'f'*64
    with pytest.raises(ValueError, match='LEGACY_ARM_INTENT_DRIFT'):
        arm.arm(contract, inputs, manifest)
    assert calls.count(('systemctl', 'daemon-reload')) == 1


def test_installed_unit_drift_refused_before_reload(staged):
    contract, inputs, manifest, plan, calls = staged
    arm.arm(contract, inputs, manifest)
    (arm.UNIT_ROOT/arm.APPLICATION).write_text('drift')
    with pytest.raises(ValueError, match='LEGACY_ARM_UNIT_DRIFT'):
        arm.arm(contract, inputs, manifest)
    assert calls.count(('systemctl', 'daemon-reload')) == 1


@pytest.mark.parametrize('fault', ['dropin', 'load-error'])
def test_systemd_override_or_parse_failure_never_enables(staged, monkeypatch, fault):
    contract, inputs, manifest, plan, calls = staged
    original = arm.execute
    def command(arguments):
        output = original(arguments)
        if arguments[1] == 'show':
            output = (output.replace(b'DropInPaths=', b'DropInPaths=/foreign.conf') if fault == 'dropin'
                      else output.replace(b'LoadState=loaded', b'LoadState=error'))
        return output
    monkeypatch.setattr(arm, 'execute', command)
    with pytest.raises(ValueError, match='LEGACY_ARM_SYSTEMD_PUBLICATION'):
        arm.arm(contract, inputs, manifest)
    assert not (arm.UNIT_ROOT/arm.WANTS).exists()
    assert not (Path(plan['manifest']['runtime'])/'application-arming/arming-complete.json').exists()


@pytest.mark.parametrize('missing', ['arming-staged.json', 'arming-complete.json'])
def test_bootstrap_partial_refused(staged, monkeypatch, missing):
    contract, inputs, manifest, plan, calls = staged
    arm.arm(contract, inputs, manifest)
    (Path(plan['manifest']['runtime'])/'application-arming'/missing).unlink()
    monkeypatch.setattr(bootstrap, 'boot', lambda: 'new-boot')
    with pytest.raises((OSError, ValueError)):
        bootstrap.restore(contract)


def test_bootstrap_full_requires_new_boot_and_exact_sources(staged, monkeypatch):
    contract, inputs, manifest, plan, calls = staged
    arm.arm(contract, inputs, manifest)
    monkeypatch.setattr(bootstrap, 'boot', lambda: 'original-boot')
    with pytest.raises(ValueError, match='INSTALLED_BOOTSTRAP_ARMED_BOOT'):
        bootstrap.restore(contract)
    from control import application_legacy
    class Backend:
        def __init__(self, path):
            pass
        def validate(self):
            calls.append('legacy-validation')
    monkeypatch.setattr(application_legacy, 'Legacy', Backend)
    monkeypatch.setattr(bootstrap, 'boot', lambda: 'modelled-new-boot')
    bootstrap.restore(contract)
    assert calls.count('legacy-validation') == 1
    Path(next(iter(plan['manifest']['sources']))).write_text('drift')
    with pytest.raises(ValueError, match='APPLICATION_READER_SOURCE_CHANGED'):
        bootstrap.restore(contract)


@pytest.mark.parametrize('damage,reason', [
    ('none', None), ('package', 'LEGACY_ARM_STAGE_BINDING'),
    ('source', 'LEGACY_ARM_SOURCE_DRIFT'), ('config', 'LEGACY_ARM_INPUT_DRIFT'),
    ('manifest', 'LEGACY_ARM_INPUT_DRIFT'), ('mapping', 'LEGACY_ARM_MAPPING_DRIFT'),
    ('unit', 'LEGACY_ARM_UNIT_DRIFT'), ('preparation', 'LEGACY_ARM_PREPARATION_DRIFT'),
    ('blueprint', 'LEGACY_ARM_SOURCE_DRIFT')])
def test_real_staged_files_are_rechecked(tmp_path, monkeypatch, damage, reason):
    from types import SimpleNamespace
    from control import application_legacy
    from scripts.control_ha_initial import save
    source, evidence, runtime, units = (tmp_path/name for name in ('source', 'evidence', 'runtime', 'units'))
    for path in (source, evidence, runtime, units):
        path.mkdir(mode=0o700)
    entry = source/'control/application_legacy_arm.py'
    entry.parent.mkdir()
    entry.write_text('unit-test-source\n')
    configuration, inputs, manifest = (tmp_path/(name+'.json') for name in ('contract', 'inputs', 'manifest'))
    support = tmp_path/'support.json'
    save(support, {})
    save(configuration, dict(support_backend='legacy-resume', runtime=str(runtime), support_configuration=str(support)))
    business = tmp_path/'business'
    business.mkdir(mode=0o700)
    save(inputs, dict(persistent=[dict(source=str(business), disposition='business', uid=os.getuid(),
        gid=os.getgid(), mode=0o700, kind='directory')]))
    mappings = [arm.inspect_mapping(row) for row in arm.read(inputs)['persistent']]
    save(runtime/'blueprint.json', dict(armed_boot='original-boot'))
    save(evidence/'delivery-complete.json', dict(package='c'*64))
    save(evidence/'delivery-intent.json', dict(source_files={str(entry.relative_to(source)): digest(entry)}))
    planned = {arm.APPLICATION: '[Service]\nType=oneshot\nExecStart=/bin/false\n'}
    (evidence/'units').mkdir()
    (evidence/'units'/arm.APPLICATION).write_text(planned[arm.APPLICATION])
    (evidence/'units'/arm.APPLICATION).chmod(0o644)
    save(manifest, dict(runtime=str(runtime), persistent=mappings, sources={str(entry): digest(entry),
        str(runtime/'blueprint.json'): digest(runtime/'blueprint.json'),
        str(units/arm.APPLICATION): hashlib.sha256(planned[arm.APPLICATION].encode()).hexdigest()}))
    save(evidence/'application-intent.json', dict(schema='fc-legacy-application-stage-v1', armed=False,
        package='c'*64, contract_sha256=digest(configuration), inputs_sha256=digest(inputs),
        manifest_sha256=digest(manifest), preparation_sha256='d'*64, persistent=mappings, units=planned))
    save(evidence/'application-complete.json', dict(result='LEGACY_APPLICATION_STAGED_NOT_ARMED',
        intent_sha256=digest(evidence/'application-intent.json')))
    monkeypatch.setattr(arm, '__file__', str(entry))
    monkeypatch.setattr(arm.staging, 'SOURCE', source)
    monkeypatch.setattr(arm.staging, 'EVIDENCE', evidence)
    monkeypatch.setattr(arm, 'UNIT_ROOT', units)
    monkeypatch.setattr(arm.staging, 'delivery', lambda package: None)
    monkeypatch.setattr(arm.staging, 'owned_tree', lambda path: None)
    monkeypatch.setattr(arm, 'load', lambda path: json.loads(Path(path).read_text()))
    monkeypatch.setattr(arm, 'render', lambda *args: {})
    monkeypatch.setattr(arm, 'units', lambda *args: planned)
    monkeypatch.setattr(application_legacy, 'Legacy', lambda path: SimpleNamespace(
        validate=lambda: None, adapter=SimpleNamespace(plan_sha256='f'*64 if damage == 'preparation' else 'd'*64)))
    require = arm.require
    def test_namespace(condition, code):
        if code not in ('LEGACY_INSTALLED_ARM_REQUIRED', 'LEGACY_ARM_CONTRACT'):
            require(condition, code)
    monkeypatch.setattr(arm, 'require', test_namespace)
    if os.getuid() != 0:
        monkeypatch.setattr(arm, 'check_file', lambda path, expected:
                            require(digest(path) == expected, 'LEGACY_ARM_UNIT_DRIFT'))
    if damage == 'source':
        entry.write_text('changed')
    elif damage in ('config', 'manifest'):
        target = configuration if damage == 'config' else manifest
        target.write_text(target.read_text()+'\n')
    elif damage == 'package':
        save(evidence/'delivery-complete.json', dict(package='f'*64), replace=True)
    elif damage == 'mapping':
        business.rename(tmp_path/'retained-business')
        business.mkdir(mode=0o700)
    elif damage == 'unit':
        (evidence/'units'/arm.APPLICATION).write_text('drift')
    elif damage == 'blueprint':
        save(runtime/'blueprint.json', dict(armed_boot='changed'), replace=True)
    if reason:
        with pytest.raises(ValueError, match=reason):
            arm.validate_stage(configuration, inputs, manifest)
    else:
        assert arm.validate_stage(configuration, inputs, manifest)['package'] == 'c'*64
    assert not list(units.iterdir())
    assert not (runtime/'application-arming').exists()
