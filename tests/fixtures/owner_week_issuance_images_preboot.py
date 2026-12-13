"""Reproducible final ext4 image preparation, with no KVM device or launch path."""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

if Path('/source/scripts').is_dir():
    sys.path.insert(0, '/source')
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import owner_week_issuance_images as images
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox


def stage_boot(root):
    root = Path(root)
    base = root / 'clean-base/boot'
    kernels, initrds = list(base.glob('vmlinuz-*')), list(base.glob('initrd.img-*'))
    sandbox.require(len(kernels) == len(initrds) == 1, 'ISSUANCE_UNIQUE_BOOT_ASSETS')
    destination = root / 'boot'
    destination.mkdir(mode=0o700)
    hashes = {}
    for source in (*kernels, *initrds):
        target = destination / source.name
        shutil.copyfile(source, target)
        target.chmod(0o600)
        hashes[source.name] = issuance.core.digest(target.read_bytes())
        sandbox.require(hashes[source.name] == issuance.core.digest(source.read_bytes()), 'ISSUANCE_BOOT_ASSET_COPY')
    issuance.write(root / 'boot-assets.json', hashes)
    return hashes


def inside():
    root = Path('/work')
    issuance.write('/opt/fc-test/issuance-mode.json', issuance.read(root / 'issuance-mode.json'))
    audit = issuance.read(root / 'source-audit.json')
    for path, digest in audit['files'].items():
        raw = (Path('/inputs/sources') / path.lstrip('/')).read_bytes()
        sandbox.require(issuance.core.digest(raw) == digest, 'ISSUANCE_EXECUTABLE_PIN')
        issuance.write(path, raw)
    dependencies = issuance.read('/inputs/dependencies.private.json')
    for relative, expected in dependencies.items():
        sandbox.require(issuance.core.digest((Path('/inputs/dependencies') / relative).read_bytes()) == expected,
                        'ISSUANCE_DEPENDENCY_PIN')
    shutil.copytree('/inputs/dependencies', runtime.native.PUBLIC)
    for path in (Path(runtime.native.PUBLIC), *Path(runtime.native.PUBLIC).rglob('*')):
        path.chmod(0o755 if path.is_dir() else 0o644)
    initial = issuance.materials(runtime.ROOT, audit['source_files'])
    issuance.write(root / 'fresh-initial.json', initial)
    runtime.install_config_paths()
    from scripts import owner_week_issuance_validator as validator
    public = {'RU': validator.snapshot_role('RU', physical=False)}
    for role in ('NL1', 'NL2'):
        runtime.bind_publisher(role, '/inputs/mesh-core-publisher')
        public[role] = validator.snapshot_role(role, physical=False)
    issuance.write(root / 'public-initial.json', public)
    observed = validator.public_materials(public, require_due=True, minimum_remaining=300)
    negatives = []
    for role in ('NL1', 'NL2'):
        for field in ('anchor', 'source_sha256', 'directory', 'canonical', 'gateway'):
            corrupt = copy.deepcopy(public)
            if field == 'canonical':
                corrupt[role]['canonical']['mode'] = '0600'
            elif field == 'gateway':
                corrupt[role]['profile']['gateway'] = '0' * 32
            else:
                corrupt[role][field] = 'invalid'
            try:
                validator.public_materials(corrupt, require_due=True)
            except Exception:
                negatives.append(role + ':' + field)
            else:
                raise AssertionError('INDEPENDENT_PUBLIC_VALIDATOR_ACCEPTED_CORRUPTION')
    issuance.write(root / 'public-validator-preboot.json', dict(scope='OFFLINE_PUBLIC_ONLY_NOT_PHYSICAL',
        initial=observed, rejected=negatives, private_keys_transferred=False))
    images.prepare_images(root)
    stage_boot(root)
    seals = {}
    for role in issuance.ROLES:
        with (root / (role + '.img')).open('rb') as stream:
            seals[role] = hashlib.file_digest(stream, 'sha256').hexdigest()
    issuance.write(root / 'image-seals.json', seals)
    print(json.dumps(dict(final_role_images='PASS', boot_bindings='PENDING_REAL_BOOT', physical_attempts=0)))


def host(arguments):
    from scripts import owner_week_adapter as adapter
    root = Path(arguments.output).absolute()
    sandbox.require(not root.exists(), 'ISSUANCE_FRESH_OUTPUT')
    capacity = sandbox.resource_admission(root)
    root.mkdir(mode=0o700)
    operation = 'preview-sandbox-' + uuid.uuid4().hex[:16]
    issuance.write(root / 'capacity-before.json', capacity)
    audit = issuance.audit_sources(arguments.package, arguments.finite)
    issuance.write(root / 'source-audit.json', audit)
    properties = issuance.read(Path(arguments.package) / 'inventory.private.json')['consumers']
    issuance.write(root / 'properties.json', {name: properties[name]['installed_properties'] for name in ('renewal', 'directory')})
    trust = issuance.read(arguments.trust)
    now = int(time.time())
    predecessor = issuance.core.load_predecessor(trust['root'], arguments.tools, trust, now)
    before = issuance.core.digest(issuance.core.canonical(predecessor))
    inventory = issuance.read(arguments.inventory)
    old = issuance.core.prepare_generation(predecessor, now, operation + '-old', dict(nl1=51212, nl2=51196))
    new = issuance.core.prepare_generation(old, now + 1, operation + '-new', dict(nl1=52212, nl2=52196))
    for name, value in (('old', old), ('new', new)):
        transition = adapter.prepare_consumer_transition(predecessor, value, inventory, arguments.tools, trust['root'])
        overrides = {unit: {key: entry[key] for key in ('override_b64', 'sha256')}
                     for unit, entry in transition['units'].items()}
        issuance.write(root / (name + '.json'), sandbox.fixture_spec(value, overrides))
        carrier = runtime.native.selected_inputs(arguments.package, value, transition['units'],
            dict(uid=0, gid=0, groups=[0], environment_files=[]))
        issuance.write(root / ('issuance-carrier-' + name + '.json'), carrier)
    issuance.write(root / 'issuance-mode.json', dict(scope='FRESH_TEST_ONLY', operation=operation,
        expires_at=min(old['expires_at'], new['expires_at']), physical_launch_allowed=False))
    manifest = runtime.stage_capsule(root / 'source')
    runtime.verify_capsule(root / 'source', manifest)
    fixture = root / 'images-preboot.py'
    issuance.write(fixture, Path(__file__).read_bytes(), 0o644)
    image = images.checked(['docker', 'image', 'inspect', sandbox.BASE_IMAGE, '--format', '{{.Id}}']).stdout.decode().strip()
    name = 'fc-issuance-images-' + uuid.uuid4().hex[:12]
    images.checked(['docker', 'create', '--network', 'none', '--name', name + '-export', image])
    try:
        images.checked(['docker', 'export', '-o', str(root / 'rootfs.tar'), name + '-export'])
    finally:
        images.checked(['docker', 'rm', name + '-export'])
    try:
        subprocess.run(['docker', 'run', '--rm', '--name', name, '--network', 'none',
            '--cap-add', 'SYS_ADMIN', '--security-opt', 'apparmor=unconfined',
            '--cpus', '2', '--memory', '2g', '--pids-limit', '256',
            '-v', str(root) + ':/work', '-v', str(root / 'source') + ':/source:ro',
            '-v', str(Path(arguments.package) / 'executable_sources') + ':/inputs/sources:ro',
            '-v', str(Path(arguments.dependencies).absolute()) + ':/inputs/dependencies:ro',
            '-v', str(Path(arguments.dependencies).parent / 'dependencies.private.json') + ':/inputs/dependencies.private.json:ro',
            '-v', arguments.publisher + ':/inputs/mesh-core-publisher:ro', '--workdir', '/source',
            '--entrypoint', '/usr/bin/python3.14', image, '-B', '/work/images-preboot.py', '--inside'],
            check=True, timeout=600)
    finally:
        images.checked(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
            '--entrypoint', 'chown', image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work'])
        after = issuance.core.load_predecessor(trust['root'], arguments.tools, trust, now)
        issuance.write(root / 'preservation.json', dict(pins=len(trust['files']),
            unchanged=before == issuance.core.digest(issuance.core.canonical(after)),
            production_connections=0, production_mutations=0, physical_attempts=0))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--inside', action='store_true')
    for name in ('output', 'package', 'finite', 'dependencies', 'publisher', 'trust', 'tools', 'inventory'):
        parser.add_argument('--' + name)
    arguments = parser.parse_args()
    if arguments.inside:
        sys.path.insert(0, '/source')
        inside()
    else:
        host(arguments)
