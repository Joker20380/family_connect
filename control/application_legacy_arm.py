"""Publish a verified dedicated legacy stage for the next guarded boot only."""
import argparse
import ctypes
import errno
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control.application_installed import execute, load
from control.application_installed_arm import inspect_mapping, units
from control.application_installed_runtime import render, PREFIX
from control.capture_native import require
from control.docker_cold import boot, digest, publish
from scripts import fc_legacy_stage as staging
from scripts.control_ha_initial import read, serialized


UNIT_ROOT = Path('/etc/systemd/system')
APPLICATION = 'fc-installed-application.service'
WANTS = 'multi-user.target.wants/'+APPLICATION


def directory(path):
    require(all(not parent.is_symlink() for parent in (path, *path.parents)), 'LEGACY_ARM_DIRECTORY_LINK')
    if not path.exists():
        directory(path.parent)
        path.mkdir(mode=0o755)
        path.chmod(0o755)
        sync(path.parent)
    info = path.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
            'LEGACY_ARM_DIRECTORY_OWNER')


def sync(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def unit_path(name):
    path = Path(name)
    require(not path.is_absolute() and '..' not in path.parts and len(path.parts) <= 2,
            'LEGACY_ARM_UNIT_PATH')
    return UNIT_ROOT/path


def check_file(path, expected):
    require(all(not parent.is_symlink() for parent in (path, *path.parents)), 'LEGACY_ARM_FILE_LINK')
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1 and
            stat.S_IMODE(info.st_mode) == 0o644 and digest(path) == expected, 'LEGACY_ARM_UNIT_DRIFT')


def validate_stage(contract_path, inputs_path, manifest_path):
    require(os.geteuid() == 0 and Path(__file__).resolve() == staging.SOURCE/'control/application_legacy_arm.py',
            'LEGACY_INSTALLED_ARM_REQUIRED')
    contract = load(contract_path)
    require(contract.get('support_backend') == 'legacy-resume' and
            Path(contract_path) == Path('/etc/fc-installed/application.json'), 'LEGACY_ARM_CONTRACT')
    delivered = read(staging.EVIDENCE/'delivery-complete.json')
    staging.delivery(delivered['package'])
    staging.owned_tree(staging.SOURCE)
    closure = read(staging.EVIDENCE/'delivery-intent.json')['source_files']
    require({str(path.relative_to(staging.SOURCE)): digest(path) for path in staging.SOURCE.rglob('*')
             if path.is_file()} == closure, 'LEGACY_ARM_SOURCE_DRIFT')
    stage_path = staging.EVIDENCE/'application-intent.json'
    stage = read(stage_path)
    completed = read(staging.EVIDENCE/'application-complete.json')
    require(stage['schema'] == 'fc-legacy-application-stage-v1' and stage['armed'] is False and
            stage['package'] == delivered['package'] and
            completed['result'] == 'LEGACY_APPLICATION_STAGED_NOT_ARMED' and
            completed['intent_sha256'] == digest(stage_path), 'LEGACY_ARM_STAGE_BINDING')
    require(stage['contract_sha256'] == digest(contract_path) and stage['inputs_sha256'] == digest(inputs_path)
            and stage['manifest_sha256'] == digest(manifest_path), 'LEGACY_ARM_INPUT_DRIFT')
    from control.application_legacy import Legacy
    backend = Legacy(contract['support_configuration'])
    backend.validate()
    require(backend.adapter.plan_sha256 == stage['preparation_sha256'], 'LEGACY_ARM_PREPARATION_DRIFT')
    manifest = read(manifest_path)
    require(manifest['runtime'] == contract['runtime'], 'LEGACY_ARM_RUNTIME')
    mappings = [inspect_mapping(row) for row in read(inputs_path)['persistent']]
    require(mappings == stage['persistent'] == manifest['persistent'], 'LEGACY_ARM_MAPPING_DRIFT')
    planned = render(staging.SOURCE, '/opt/basic-python/bin/python', contract['runtime'])
    planned.update(units(contract, read(contract['support_configuration']), contract_path, manifest_path, PREFIX+'.service'))
    require(planned == stage['units'], 'LEGACY_ARM_RENDER_DRIFT')
    for name, content in planned.items():
        expected = hashlib.sha256(content.encode()).hexdigest()
        check_file(staging.EVIDENCE/'units'/name, expected)
        require(manifest['sources'].get(str(unit_path(name))) == expected, 'LEGACY_ARM_UNIT_BINDING')
    destinations = {str(unit_path(name)) for name in planned}
    for name, expected in manifest['sources'].items():
        if name not in destinations:
            require(digest(name) == expected, 'LEGACY_ARM_SOURCE_DRIFT')
    blueprint = read(Path(contract['runtime'])/'blueprint.json')
    require(manifest['sources'].get(str(Path(contract['runtime'])/'blueprint.json')) ==
            digest(Path(contract['runtime'])/'blueprint.json'), 'LEGACY_ARM_BLUEPRINT_BINDING')
    return dict(schema='fc-legacy-application-arming-v1', manifest=manifest, units=planned,
                manifest_path=str(manifest_path), contract_path=str(contract_path), inputs_path=str(inputs_path),
                stage_sha256=digest(stage_path), stage_complete_sha256=digest(staging.EVIDENCE/'application-complete.json'),
                package=stage['package'], preparation_sha256=stage['preparation_sha256'],
                armed_boot=blueprint['armed_boot'], capture_lease=None)


def publish_unit(name, content):
    path = unit_path(name)
    expected = hashlib.sha256(content.encode()).hexdigest()
    directory(path.parent)
    if path.exists() or path.is_symlink():
        check_file(path, expected)
        return
    descriptor, temporary = tempfile.mkstemp(prefix='.legacy-arm-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o644)
            stream.write(content.encode())
            stream.flush()
            os.fsync(stream.fileno())
        library = ctypes.CDLL(None, use_errno=True)
        rename = library.renameat2
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        if rename(-100, os.fsencode(temporary), -100, os.fsencode(path), 1) != 0:
            error = ctypes.get_errno()
            if error != errno.EEXIST:
                raise OSError(error, os.strerror(error))
    finally:
        Path(temporary).unlink(missing_ok=True)
    sync(path.parent)
    check_file(path, expected)


def verify_publication(plan):
    for name, content in plan['units'].items():
        check_file(unit_path(name), hashlib.sha256(content.encode()).hexdigest())
    wanted = UNIT_ROOT/WANTS
    require(wanted.is_symlink() and os.readlink(wanted) == '../'+APPLICATION and
            wanted.lstat().st_uid == 0, 'LEGACY_ARM_ENABLEMENT_DRIFT')


def system_readback(plan):
    for name in plan['units']:
        if '/' not in name:
            output = execute(['systemctl', 'show', name, '--property=FragmentPath,NeedDaemonReload,DropInPaths,LoadState'])
            values = dict(line.split('=', 1) for line in output.decode().splitlines() if '=' in line)
            require(values == dict(FragmentPath=str(unit_path(name)), NeedDaemonReload='no',
                                   DropInPaths='', LoadState='loaded'),
                    'LEGACY_ARM_SYSTEMD_PUBLICATION')


def arm(contract_path, inputs_path, manifest_path):
    plan = validate_stage(contract_path, inputs_path, manifest_path)
    require(boot() == plan['armed_boot'], 'LEGACY_ARM_WRONG_BOOT')
    home = Path(plan['manifest']['runtime'])/'application-arming'
    home.mkdir(mode=0o700, exist_ok=True)
    sync(home.parent)
    with serialized(home):
        intent = home/'arming-intent.json'
        if intent.exists():
            require(read(intent) == plan, 'LEGACY_ARM_INTENT_DRIFT')
        else:
            staging.application(contract_path, inputs_path, manifest_path)
            require(not (UNIT_ROOT/WANTS).exists() and not (UNIT_ROOT/WANTS).is_symlink(),
                    'LEGACY_ARM_UNACCOUNTED_ENABLEMENT')
            publish(intent, plan)
        for name, content in plan['units'].items():
            path = unit_path(name)
            if path.exists() or path.is_symlink():
                check_file(path, hashlib.sha256(content.encode()).hexdigest())
        if (home/'arming-complete.json').exists():
            verify_armed(contract_path)
            return dict(result='LEGACY_ARMED_NEXT_BOOT', application_qualified=False, capture_lease=None)
        for name, content in plan['units'].items():
            publish_unit(name, content)
        execute(['systemctl', 'daemon-reload'])
        system_readback(plan)
        wanted = UNIT_ROOT/WANTS
        directory(wanted.parent)
        if not wanted.is_symlink():
            require(not wanted.exists(), 'LEGACY_ARM_ENABLEMENT_CONFLICT')
            wanted.symlink_to('../'+APPLICATION)
            sync(wanted.parent)
        verify_publication(plan)
        publish(home/'arming-staged.json', dict(manifest_sha256=digest(manifest_path),
            units={name: hashlib.sha256(content.encode()).hexdigest() for name, content in plan['units'].items()},
            armed_boot=plan['armed_boot'], capture_lease=None))
        publish(home/'arming-complete.json', dict(intent_sha256=digest(intent),
            staged_sha256=digest(home/'arming-staged.json'), result='LEGACY_ARMED_NEXT_BOOT', capture_lease=None))
        verify_armed(contract_path)
        return dict(result='LEGACY_ARMED_NEXT_BOOT', application_qualified=False, capture_lease=None)


def verify_armed(contract_path):
    contract = load(contract_path)
    home = Path(contract['runtime'])/'application-arming'
    plan = read(home/'arming-intent.json')
    complete = read(home/'arming-complete.json')
    staged = read(home/'arming-staged.json')
    require(plan['schema'] == 'fc-legacy-application-arming-v1' and plan['contract_path'] == str(contract_path)
            and plan['manifest']['runtime'] == contract['runtime'] and
            complete == dict(intent_sha256=digest(home/'arming-intent.json'),
                staged_sha256=digest(home/'arming-staged.json'), result='LEGACY_ARMED_NEXT_BOOT', capture_lease=None)
            and staged == dict(manifest_sha256=digest(plan['manifest_path']),
                units={name: hashlib.sha256(content.encode()).hexdigest() for name, content in plan['units'].items()},
                armed_boot=plan['armed_boot'], capture_lease=None)
            and read(plan['manifest_path']) == plan['manifest'], 'LEGACY_ARM_COMPLETION_BINDING')
    verify_publication(plan)
    system_readback(plan)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('contract', 'inputs', 'manifest'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    print(arm(args.contract, args.inputs, args.manifest))


if __name__ == '__main__':
    main()
