"""Offline OWNER contract preparation. Never installs, executes workloads or deletes data."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath

from scripts.verify_runtime_images import private_json, require, verify
from scripts import fc_only_contract


FC_IMAGES = {
    'sha256:35158514371e2a321643dbfe4b64b9a87a9b85b32228a5184d2c95e3b8ac19e8': 'FC-publisher',
    'sha256:3af9fbf95b36b33f1c0414ac41b84687f502391e311ff0bc35658cbf50da5cb1': 'FC-console',
    'sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73': 'FC-postgres',
}


def path_identity(path):
    try:
        resolved = Path(path).resolve(strict=True)
        info = resolved.stat()
        return dict(path=str(resolved), identity=[info.st_dev, info.st_ino], mode=info.st_mode)
    except OSError as error:
        return dict(path=str(path), errno=error.errno)


def build(inventory, archive, *, expected_counts=(207, 17, 190), deployment_contract=None, contract_sha256=None):
    inventory = Path(inventory).resolve()
    pins = {}
    def read(name):
        path = inventory / (name + '.private.json')
        require(path.stat().st_size <= 32 * 1024**2, 'INVENTORY_SIZE')
        raw = path.read_bytes()
        pins[path.name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)
    containers, networks, volumes, images = (read(name) for name in ('containers', 'networks', 'volumes', 'images'))
    require(len({row['Id'] for row in containers}) == len(containers), 'DUPLICATE_CONTAINER')
    selection = None
    require(bool(deployment_contract) == bool(contract_sha256), 'FC_ONLY_CONTRACT_PIN_REQUIRED')
    if deployment_contract:
        selection = fc_only_contract.select(deployment_contract, contract_sha256, containers, networks, volumes, FC_IMAGES)
    active = ([next(row for row in containers if row['Id'] == identifier)
               for identifier in selection['active'].values()] if selection else
              [row for row in containers if row['State']['Running']])
    stopped = [row for row in containers if not row['State']['Running']]
    require((len(containers), len(active), len(stopped)) == ((207, 3, 204) if selection else expected_counts),
            'OWNER_COHORT_CHANGED')
    require(Counter(row['Image'] for row in active if row['Image'] in FC_IMAGES) ==
            Counter(FC_IMAGES.keys()), 'OWNER_FC_SELECTION')
    available = {image['Id']: image for image in images}
    selected = sorted({row['Image'] for row in active} & set(available))
    if selection:
        require(set(FC_IMAGES) <= available.keys(), 'FC_ONLY_IMAGE_METADATA_MISSING')
    image_receipt = verify(archive, selected, allow_unselected_roots=bool(selection))
    archived = {value['image'] for value in image_receipt['images']}
    network_ids = {network['Id']: network for network in networks}
    volume_names = {volume['Name']: volume for volume in volumes}
    all_ids = {row['Id']: index for index, row in enumerate(containers)}
    def reference(row, pointer):
        return dict(file=str(inventory / 'containers.private.json'), sha256=pins['containers.private.json'],
                    pointer='/' + str(all_ids[row['Id']]) + ('/' + pointer if pointer else ''))
    def persistent(row, *, observe=True):
        result = []
        for mount in row['Mounts']:
            value = {key: mount[key] for key in ('Type', 'Source', 'Destination', 'RW')}
            baseline = selection['backing'][mount['Source']] if selection else None
            value['backing_readback'] = path_identity(mount['Source']) if observe else baseline
            if selection and observe and baseline.get('identity'):
                require(all(value['backing_readback'].get(key) == baseline.get(key)
                            for key in ('path', 'identity', 'mode')), 'FC_ONLY_BACKING_IDENTITY_CHANGED_OR_UNREADABLE')
            if selection:
                value['backing_observation'] = 'CURRENT_NOT_HISTORICAL_PROOF' if observe else 'SAVED_NOT_REPROBED'
            if mount['Type'] == 'volume':
                volume = volume_names.get(mount['Name'])
                value.update(name=mount['Name'], volume=volume,
                    backing_matches_inventory=volume is not None and volume['Mountpoint'] == mount['Source'])
            value.update(disposition='PRESERVE_IN_PLACE_NO_EMPTY_REPLACEMENT', data_archive_verified=False)
            result.append(value)
        return result
    neighbors = iter('N' + str(number).zfill(2) for number in range(1, 15))
    matrix = []
    for row in active:
        alias = (next(alias for alias, identifier in selection['active'].items() if identifier == row['Id'])
                 if selection else FC_IMAGES[row['Image']] if row['Image'] in FC_IMAGES else next(neighbors))
        host, state, config = row['HostConfig'], row['State'], row['Config']
        blockers = []
        mounts = persistent(row)
        if row['Image'] not in archived:
            blockers.append('EXACT_IMAGE_UNAVAILABLE')
        if state.get('Restarting') or state['Status'] != 'running':
            blockers.append('BASELINE_RESTART_LOOP_EXIT_' + str(state['ExitCode']))
        entrypoint = []
        for argument in row['Args']:
            if not argument.endswith('.py') or any(char.isspace() for char in argument):
                continue
            target = PurePosixPath(config.get('WorkingDir') or '/') / argument
            matches = [mount for mount in mounts if PurePosixPath(mount['Destination']) in target.parents]
            if matches:
                mount = max(matches, key=lambda value: len(value['Destination']))
                source = Path(mount['Source']) / target.relative_to(mount['Destination'])
                identity = path_identity(source)
                entrypoint.append(dict(target=str(target), source=identity))
                if 'errno' in identity:
                    blockers.append('ENTRYPOINT_BIND_UNREADABLE_ERRNO_' + str(identity['errno']))
        if any('errno' in mount['backing_readback'] for mount in mounts):
            blockers.append('PERSISTENT_BACKING_IDENTITY_UNVERIFIED')
        if any(mount.get('backing_matches_inventory') is False for mount in mounts):
            blockers.append('VOLUME_BACKING_MISMATCH')
        if host.get('Privileged') or host.get('Devices') or host.get('DeviceRequests') or host.get('CapAdd'):
            blockers.append('AUTHZ_PRIVILEGE_UNSUPPORTED')
        if any('docker.sock' in mount['Source'] or mount['Source'] in ('/', '/run', '/var/run', '/proc', '/sys', '/dev')
               for mount in mounts):
            blockers.append('AUTHZ_CONTROL_MOUNT_UNSUPPORTED')
        attachments = []
        for name, endpoint in row['NetworkSettings']['Networks'].items():
            network = network_ids.get(endpoint.get('NetworkID'))
            attachments.append(dict(name=name, endpoint=endpoint, network=network,
                membership_verified=network is not None and row['Id'] in (network.get('Containers') or {})))
            if network is None or network['Driver'] != 'bridge' or network.get('Options'):
                blockers.append('NETWORK_ID_OR_DRIVER_UNSUPPORTED')
            if not endpoint.get('EndpointID') or network is None or row['Id'] not in (network.get('Containers') or {}):
                blockers.append('NETWORK_ENDPOINT_NOT_ACTIVE')
        blockers.extend(['NETWORK_MUTATIONS_UNIMPLEMENTED',
                         'FC_PRODUCTION_SHAPED_READBACK_UNQUALIFIED' if selection else 'FULL_SET_OFFLINE_READBACK_UNQUALIFIED'])
        if selection:
            blockers.append('AUTHENTICATED_ROOT_INPUT_RECONCILIATION_PENDING')
        matrix.append(dict(alias=alias, container_id=row['Id'], name=row['Name'], image=row['Image'],
            image_archive=image_receipt['archive'] if row['Image'] in archived else None,
            archive_sha256=image_receipt['sha256'] if row['Image'] in archived else None,
            command_ref=reference(row, 'Config'), effective_host_ref=reference(row, 'HostConfig'),
            secret_refs=[reference(row, 'Config/Env/' + str(index)) for index, unused in enumerate(config.get('Env') or [])],
            persistent=mounts, entrypoint_readback=entrypoint, networks=attachments,
            ports=host['PortBindings'], dependencies=(config.get('Labels') or {}).get('com.docker.compose.depends_on'),
            restart=host['RestartPolicy'], required_fc_parent_restart='MANDATORY_PARENT_AND_NO' if alias.startswith('FC-') else None,
            readiness=dict(status=state['Status'], restarting=state.get('Restarting'), exit_code=state['ExitCode'],
                health=state.get('Health', {}).get('Status'),
                application_probe_ref=reference(row, 'Config/Healthcheck') if config.get('Healthcheck') else None,
                qualified_in_shared_runtime=False),
            result='BLOCKED', blockers=sorted(set(blockers))))
    dispositions = []
    for row in stopped:
        storage_field = next((field for field in ('Storage', 'GraphDriver') if row.get(field)), None)
        dispositions.append(dict(container_id=row['Id'], metadata_ref=reference(row, ''), image=row['Image'],
            image_present=row['Image'] in available, image_archive_verified=row['Image'] in archived,
            persistent=persistent(row, observe=not selection), writable_layer_ref=reference(row, storage_field) if storage_field else None,
            writable_layer_identity_verified=False, writable_layer_archived=False, restart=row['HostConfig']['RestartPolicy'],
            disposition='KEEP_LEGACY_METADATA_AND_DATA_IN_PLACE_DO_NOT_IMPORT_TASK_STATE',
            subsequent_launch='RECREATE_THROUGH_AUTHZ_ONLY_AFTER_EXACT_IMAGE_CONFIG_BACKING_AND_READINESS_QUALIFICATION',
            reactivation_supported=False))
        if selection:
            prior = selection['previous'].get(row['Id'])
            dispositions[-1].update(automatic_enrollment=False,
                image_presence_observation='PROVIDED_IMAGE_INVENTORY_ONLY',
                excluded_by_owner=row['Id'] in selection['excluded'],
                prior_disposition=prior, prior_disposition_evidence=selection['references']['prior_dispositions'],
                decision_evidence=selection['references']['decision'] if row['Id'] in selection['excluded'] else None)
            if prior:
                dispositions[-1]['disposition'] = prior['disposition']
            if row['Id'] in selection['excluded']:
                dispositions[-1]['subsequent_launch'] = 'OWNER_EXCLUDED_NO_AUTO_ENROLLMENT_NO_RECOVERY_WORK'
    require(all(hashlib.sha256((inventory / name).read_bytes()).hexdigest() == digest for name, digest in pins.items()),
            'INVENTORY_CHANGED')
    if selection:
        fc_only_contract.recheck(selection)
    return dict(schema=1, input_pins=pins, inventory_origin='FRESH_READ_ONLY_NOT_PREDECESSOR_ID_RECONCILIATION',
        deployment_contract=fc_only_contract.summary(selection) if selection else None,
        matrix=matrix, stopped=dispositions, image_receipt=image_receipt,
        counts=dict(total=len(containers), selected=len(matrix), stopped=len(stopped),
            baseline_healthy=sum(row['State'].get('Health', {}).get('Status') == 'healthy' for row in active),
            restarting=sum(bool(row['State'].get('Restarting')) for row in active),
            image_archived=sum(row['Image'] in archived for row in active), supported=0),
        required_api=['images/load', 'containers/create', 'containers/start', 'containers/inspect', 'containers/logs',
            'containers/exec', 'exec/start', 'containers/stop', 'containers/restart', 'containers/update', 'containers/delete',
            'networks/create:bridge', 'networks/connect', 'networks/disconnect', 'networks/delete',
            'volumes/create:local-bind-to-existing-backing', 'volumes/inspect'],
        not_required=['networks/prune', 'volumes/prune', 'images/prune', 'build', 'pull', 'swarm', 'plugins/install'],
        retention=dict(enabled=False, reason='FC_ONLY_PEAK_AND_BUSINESS_RESERVE_UNMEASURED' if selection else
                       'WHOLE_SET_PEAK_AND_BUSINESS_RESERVE_UNMEASURED',
            current_plus_previous_not_qualified=True, delete_legacy_data=False),
        installation_package=False, production_impact_packet_ready=False, fleet_recovery_kit=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--deployment-contract', type=Path)
    mode.add_argument('--historical-17-active', action='store_true')
    parser.add_argument('--contract-sha256')
    args = parser.parse_args()
    result = build(args.inventory, args.archive, deployment_contract=args.deployment_contract,
                   contract_sha256=args.contract_sha256)
    private_json(args.out, result)
    print(json.dumps(result['counts'], sort_keys=True))


if __name__ == '__main__':
    main()
