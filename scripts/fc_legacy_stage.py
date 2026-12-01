"""Dedicated legacy delivery: complete offline closure, no arming or writer startup."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fc_existing_installer import (checksum, delivery_directory, file_conflicts, prerequisites,
                                   require, rootfs_stage, service_read_probe, source_tree, stage_source)
from fc_software_directory import verify, LEGACY_SCHEMA


SOURCE = Path('/opt/fc-legacy-source')
PACKAGE = Path('/opt/fc-legacy-payload')
EVIDENCE = Path('/var/lib/fc-legacy-stage')


def legacy_source_tree(capsule, destination, revision):
    source_tree(capsule, destination, revision)
    with tarfile.open(capsule, 'r:') as archive:
        for name in ('deploy/support-chat/support-capture-v1.json', 'deploy/support-chat/support-capture-v2.json'):
            member = archive.getmember(name)
            require(member.isfile() and member.size <= 65536, 'LEGACY_PACKAGE_CONTRACT_TYPE')
            path = Path(destination)/name
            delivery_directory(path.parent)
            with archive.extractfile(member) as incoming, path.open('xb') as outgoing:
                outgoing.write(incoming.read())
                os.fchmod(outgoing.fileno(), 0o644)
                outgoing.flush()
                os.fsync(outgoing.fileno())


def owned_tree(root):
    require(root.resolve(strict=True) == root and root.stat().st_uid == 0, 'LEGACY_DELIVERY_ROOT')
    for path in (root, *root.rglob('*')):
        info = path.lstat()
        require(info.st_uid == 0 and (stat.S_ISLNK(info.st_mode) or not info.st_mode & 0o022),
                'LEGACY_DELIVERY_OWNER_MODE')
        require(stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or
                (stat.S_ISREG(info.st_mode) and info.st_nlink == 1), 'LEGACY_DELIVERY_TYPE')
        if path.is_symlink():
            require(path.resolve(strict=True).is_relative_to(root), 'LEGACY_DELIVERY_LINK')


def delivery(expected, *, apply=False):
    require(os.geteuid() == 0, 'LEGACY_STAGE_ROOT_REQUIRED')
    owned_tree(PACKAGE)
    receipt = verify(PACKAGE, expected)
    require(receipt['schema'] == LEGACY_SCHEMA, 'LEGACY_PACKAGE_BACKEND_REQUIRED')
    prerequisites()
    file_conflicts(PACKAGE/'rootfs')
    with tempfile.TemporaryDirectory(prefix='fc-legacy-source-') as temporary:
        prepared = Path(temporary)
        legacy_source_tree(PACKAGE/'components/initial.tar', prepared, receipt['initial'])
        require((prepared/'control/application_legacy.py').is_file() and
                (prepared/'scripts/control_ha_legacy_mailbox.py').is_file() and
                checksum(prepared/'scripts/fc_legacy_stage.py') == checksum(__file__),
                'LEGACY_PACKAGE_STAGE_BINDING')
        expected_source = {str(path.relative_to(prepared)): checksum(path) for path in prepared.rglob('*')
                           if path.is_file()}
        for path in prepared.rglob('*'):
            path.chmod(0o755 if path.is_dir() else 0o644)
        intent = dict(schema='fc-legacy-delivery-v1', package=expected, source=receipt['initial'],
                      source_files=expected_source, activation='NOT_ARMED', capture_lease=None)
        if not apply:
            return dict(result='LEGACY_DELIVERY_PREFLIGHT_ONLY', package=expected, source=receipt['initial'])
        delivery_directory(EVIDENCE, 0o700)
        require(EVIDENCE.stat().st_uid == 0 and stat.S_IMODE(EVIDENCE.stat().st_mode) == 0o700,
                'LEGACY_STAGE_EVIDENCE_OWNER')
        sys.path.insert(0, str(prepared))
        from scripts.control_ha_initial import read, save, serialized
        with serialized(EVIDENCE):
            intent_path = EVIDENCE/'delivery-intent.json'
            if intent_path.exists():
                require(read(intent_path) == intent, 'LEGACY_DELIVERY_INTENT_CHANGED')
            else:
                require(not SOURCE.exists() and not SOURCE.is_symlink(), 'LEGACY_DELIVERY_UNACCOUNTED_SOURCE')
                save(intent_path, intent)
            stage_source(prepared, SOURCE)
            owned_tree(SOURCE)
            require({str(path.relative_to(SOURCE)): checksum(path) for path in SOURCE.rglob('*') if path.is_file()}
                    == expected_source, 'LEGACY_DELIVERY_SOURCE_CHANGED')
            rootfs_stage(PACKAGE/'rootfs')
            file_conflicts(PACKAGE/'rootfs')
            completion = dict(intent_sha256=checksum(intent_path), result='LEGACY_DELIVERED_NOT_ARMED',
                              package=expected, source=receipt['initial'], capture_lease=None)
            path = EVIDENCE/'delivery-complete.json'
            if path.exists():
                require(read(path) == completion, 'LEGACY_DELIVERY_COMPLETION_CHANGED')
            else:
                save(path, completion)
            return completion


def application(contract_path, inputs_path, manifest_path, *, apply=False, declare=False):
    require(os.geteuid() == 0 and Path(__file__).resolve() == SOURCE/'scripts/fc_legacy_stage.py',
            'LEGACY_INSTALLED_STAGE_REQUIRED')
    sys.path.insert(0, str(SOURCE))
    from control.application_installed import load
    from control.application_installed_arm import inspect_mapping, units, PHASE_LIMITS
    from control.application_installed_runtime import render, PREFIX
    from control.application_legacy import Legacy
    from control.docker_cold import boot
    from scripts.control_ha_initial import read, save, serialized
    owned_tree(SOURCE)
    delivery_record = read(EVIDENCE/'delivery-complete.json')
    delivery(delivery_record['package'])
    intent = read(EVIDENCE/'delivery-intent.json')
    require({str(path.relative_to(SOURCE)): checksum(path) for path in SOURCE.rglob('*') if path.is_file()}
            == intent['source_files'], 'LEGACY_INSTALLED_SOURCE_DRIFT')
    contract = load(contract_path)
    require(Path(contract_path) == Path('/etc/fc-installed/application.json'), 'LEGACY_STAGE_BOOTSTRAP_CONTRACT')
    require(contract.get('support_backend') == 'legacy-resume', 'LEGACY_STAGE_BACKEND')
    support = read(contract['support_configuration'])
    require(support['schema'] == 'fc-legacy-application-v1', 'LEGACY_STAGE_SUPPORT_SCHEMA')
    external = read(inputs_path)
    require(set(external) == {'schema', 'persistent', 'postgres'} and
            external['schema'] == 'fc-existing-application-inputs-v1' and
            1 <= len(external['persistent']) <= 32, 'LEGACY_STAGE_INPUTS')
    mappings = [inspect_mapping(row) for row in external['persistent']]
    postgres = external['postgres']
    require(set(postgres) == {'data', 'major', 'uid', 'gid'} and
            any(row['source'] == postgres['data'] and row['disposition'] == 'business' for row in mappings),
            'LEGACY_STAGE_PG_MAPPING')
    pgdata = Path(postgres['data'])
    require((pgdata/'PG_VERSION').read_text().strip() == str(postgres['major']), 'LEGACY_STAGE_PG_VERSION')
    for name in ('PG_VERSION', 'global/pg_control'):
        info = (pgdata/name).lstat()
        require(stat.S_ISREG(info.st_mode) and (info.st_uid, info.st_gid) ==
                (postgres['uid'], postgres['gid']), 'LEGACY_STAGE_PG_OWNERSHIP')
    require(all(value['python'] == '/opt/basic-python/bin/python' for value in support['collectors'].values()),
            'LEGACY_STAGE_INTERPRETER')
    require(contract['images_archive'] == str(PACKAGE/'images.tar') and
            checksum(contract['images_archive']) == contract['archive_sha256'], 'LEGACY_STAGE_IMAGES')
    for member in contract['containers'].values():
        for binding in member['spec']['HostConfig'].get('Binds', []):
            origin = Path(binding.split(':', 1)[0])
            require(origin.resolve(strict=True) == origin and any(origin == Path(row['source']) or
                    origin.is_relative_to(row['source']) for row in mappings), 'LEGACY_STAGE_BIND_UNDECLARED')
    blueprint = read(Path(contract['runtime'])/'blueprint.json')
    require(blueprint['armed_boot'] == boot() and blueprint['mode'] == 'fresh-root-every-boot' and
            blueprint['configuration']['live-restore'] is False and blueprint['socket'] == contract['socket'] and
            blueprint['bridges'] == contract['bridges'] and blueprint['publisher'] == contract['containers']['publisher']
            and checksum(blueprint['engine']) == blueprint['engine_sha256'], 'LEGACY_STAGE_BLUEPRINT')
    planned = render(SOURCE, '/opt/basic-python/bin/python', contract['runtime'])
    planned.update(units(contract, support, contract_path, manifest_path, PREFIX+'.service'))
    pins = {str(SOURCE/name): value for name, value in intent['source_files'].items()}
    pins.update({str(Path('/')/path.relative_to(PACKAGE/'rootfs')): checksum(path)
                 for path in (PACKAGE/'rootfs').rglob('*') if path.is_file()})
    pins.update({str(path): checksum(path) for path in (contract_path, inputs_path,
        Path(contract['support_configuration']), Path(contract['runtime'])/'blueprint.json',
        EVIDENCE/'delivery-complete.json', PACKAGE/'manifest.json')})
    import hashlib
    pins.update({str(Path('/etc/systemd/system')/name): hashlib.sha256(content.encode()).hexdigest()
                 for name, content in planned.items()})
    manifest = dict(schema=1, runtime=contract['runtime'], sources=pins, driver=['/opt/basic-python/bin/python',
        str(SOURCE/'control/application_installed.py'), '--contract', str(contract_path)],
        timeouts=PHASE_LIMITS, persistent=mappings)
    require(all((pins[name] if name in pins else checksum(name)) == value
                for name, value in blueprint['sources'].items()), 'LEGACY_STAGE_BLUEPRINT_SOURCES')
    if declare:
        require(not apply, 'LEGACY_STAGE_DECLARE_ONLY')
        if manifest_path.exists():
            require(read(manifest_path) == manifest, 'LEGACY_STAGE_DECLARATION_CHANGED')
        else:
            save(manifest_path, manifest)
        return dict(result='LEGACY_DECLARED_NOT_PREPARED', manifest_sha256=checksum(manifest_path),
                    normal_accepted=False, opening_permitted=False, capture_lease=None)
    backend = Legacy(contract['support_configuration'])
    previous, target = backend.validate()
    backend.adapter.preflight()
    require(mappings == backend.adapter.plan['target_observation']['mappings'], 'LEGACY_STAGE_MAPPING_CHANGED')
    service_read_probe(dict(python='/opt/basic-python/bin/python', source=str(SOURCE),
        archive=previous.plan['artifact'], uid=previous.plan['uid'], gid=previous.plan['gid']))
    require(read(manifest_path) == manifest and target['files']['application']['path'] == str(manifest_path),
            'LEGACY_STAGE_DECLARED_MANIFEST')
    operation = dict(schema='fc-legacy-application-stage-v1', manifest_sha256=checksum(manifest_path),
        contract_sha256=checksum(contract_path), inputs_sha256=checksum(inputs_path),
        preparation_sha256=backend.adapter.plan_sha256, package=delivery_record['package'],
        units=planned, persistent=mappings, armed=False, capture_lease=None)
    for name, content in planned.items():
        path = Path('/etc/systemd/system')/name
        require(not path.exists() and not path.is_symlink(), 'LEGACY_STAGE_INSTALLED_UNIT_CONFLICT')
    if apply:
        with serialized(EVIDENCE):
            path = EVIDENCE/'application-intent.json'
            if path.exists():
                require(read(path) == operation, 'LEGACY_STAGE_INTENT_CHANGED')
            else:
                save(path, operation)
            unit_root = EVIDENCE/'units'
            delivery_directory(unit_root)
            for name, content in planned.items():
                destination = unit_root/name
                delivery_directory(destination.parent)
                if destination.exists() or destination.is_symlink():
                    require(not destination.is_symlink() and destination.read_text() == content and
                            stat.S_IMODE(destination.stat().st_mode) == 0o644, 'LEGACY_STAGE_UNIT_DRIFT')
                else:
                    descriptor = os.open(destination, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o644)
                    with os.fdopen(descriptor, 'w') as stream:
                        os.fchmod(stream.fileno(), 0o644)
                        stream.write(content)
                        stream.flush()
                        os.fsync(stream.fileno())
            completion = dict(result='LEGACY_APPLICATION_STAGED_NOT_ARMED', intent_sha256=checksum(path),
                              application_qualified=False, capture_lease=None)
            completed = EVIDENCE/'application-complete.json'
            if completed.exists():
                require(read(completed) == completion, 'LEGACY_STAGE_COMPLETION_CHANGED')
            else:
                save(completed, completion)
    return dict(result='LEGACY_APPLICATION_STAGED_NOT_ARMED' if apply else 'LEGACY_APPLICATION_PREFLIGHT_ONLY',
                application_qualified=False, capture_lease=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('verify-delivery', 'deliver', 'declare', 'preflight', 'stage'))
    parser.add_argument('--expected-manifest')
    for name in ('contract', 'inputs', 'manifest'):
        parser.add_argument('--'+name, type=Path)
    args = parser.parse_args()
    if args.action in ('verify-delivery', 'deliver'):
        require(args.expected_manifest is not None, 'LEGACY_STAGE_PACKAGE_PIN_REQUIRED')
        result = delivery(args.expected_manifest, apply=args.action == 'deliver')
    else:
        require(all((args.contract, args.inputs, args.manifest)), 'LEGACY_STAGE_ARGUMENTS')
        result = application(args.contract, args.inputs, args.manifest, apply=args.action == 'stage',
                             declare=args.action == 'declare')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
