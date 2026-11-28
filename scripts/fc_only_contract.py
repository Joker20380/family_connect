"""Bounded FC-only selection from explicitly pinned owner evidence, never lifecycle actions."""
import hashlib
import json
from pathlib import Path

from scripts.verify_runtime_images import require


CHECKPOINT = '32a47c875a2734d9f0ea3a0a2c9eedf80ec7e79d'
REFERENCES = ('before', 'after', 'decision', 'networks', 'volumes', 'backing',
              'prior_dispositions', 'root_pending')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bound(reference):
    require(set(reference) == {'path', 'sha256'}, 'FC_ONLY_REFERENCE_SCHEMA')
    path = Path(reference['path'])
    require(path.is_absolute() and path.stat().st_size <= 32 * 1024**2, 'FC_ONLY_REFERENCE_SIZE_OR_PATH')
    raw = path.read_bytes()
    require(digest(raw) == reference['sha256'], 'FC_ONLY_REFERENCE_HASH')
    return json.loads(raw)


def indexed(rows, key, reason):
    result = {row[key]: row for row in rows}
    require(len(rows) == len(result), reason)
    return result


def mounts(row):
    return sorted(row['Mounts'], key=lambda mount: json.dumps(mount, sort_keys=True))


def attachments(row):
    return {name: {key: endpoint.get(key) for key in ('NetworkID', 'Aliases', 'IPAMConfig', 'Links', 'DriverOpts')}
            for name, endpoint in row['NetworkSettings']['Networks'].items()}


def unchanged(before, after):
    require(before['Id'] == after['Id'] and before['Name'] == after['Name'] and
            before['Image'] == after['Image'], 'FC_ONLY_OBJECT_IDENTITY_CHANGED')
    require(before['Path'] == after['Path'] and before['Args'] == after['Args'], 'FC_ONLY_COMMAND_CHANGED')
    require(before['Config'] == after['Config'] and before['HostConfig'] == after['HostConfig'],
            'FC_ONLY_CONFIGURATION_CHANGED')
    require(mounts(before) == mounts(after), 'FC_ONLY_BACKING_MAPPING_CHANGED')
    require(attachments(before) == attachments(after), 'FC_ONLY_NETWORK_ATTACHMENT_CHANGED')
    require(all(before.get(key) == after.get(key) for key in ('Storage', 'GraphDriver')),
            'FC_ONLY_STORAGE_DESCRIPTOR_CHANGED')


def select(path, sha256, containers, networks, volumes, fc_images):
    reference = dict(path=str(Path(path).resolve()), sha256=sha256)
    contract = read_bound(reference)
    require(set(contract) == {'schema', 'checkpoint', 'active', 'excluded', 'authorized_stops', 'references'},
            'FC_ONLY_CONTRACT_SCHEMA')
    require(contract['schema'] == 'owner-fc-only-v1' and contract['checkpoint'] == CHECKPOINT,
            'FC_ONLY_DECISION_CHECKPOINT')
    require(set(contract['references']) == set(REFERENCES), 'FC_ONLY_REFERENCE_SET')
    evidence = {name: read_bound(value) for name, value in contract['references'].items()}
    before = indexed(evidence['before'], 'Id', 'FC_ONLY_DUPLICATE_BASELINE_ID')
    after = indexed(evidence['after'], 'Id', 'FC_ONLY_DUPLICATE_BASELINE_ID')
    current = indexed(containers, 'Id', 'FC_ONLY_DUPLICATE_CURRENT_ID')
    require(len(before) == 207 and before.keys() == after.keys() == current.keys(), 'FC_ONLY_OBJECT_SET_CHANGED')
    active = contract['active']
    require(set(active) == set(fc_images.values()) and len(set(active.values())) == 3,
            'FC_ONLY_EXPLICIT_ACTIVE_SELECTION')
    require(set(active.values()) <= before.keys(), 'FC_ONLY_ACTIVE_ID_UNKNOWN')
    for image, alias in fc_images.items():
        require(before[active[alias]]['Image'] == image, 'FC_ONLY_ACTIVE_IMAGE_BINDING')
    excluded, stops = set(contract['excluded']), set(contract['authorized_stops'])
    require(len(excluded) == len(contract['excluded']) == 30 and
            len(stops) == len(contract['authorized_stops']) == 14 and stops <= excluded and
            excluded <= before.keys() and not excluded.intersection(active.values()), 'FC_ONLY_EXCLUSION_SET')
    decision = evidence['decision']
    require(decision['before_sha256'] == contract['references']['before']['sha256'] and
            decision['includes_N14'] is True and set(decision['project_container_ids']) == excluded and
            set(decision['active_ids']) == stops, 'FC_ONLY_OWNER_DECISION_BINDING')
    projects = {before[identifier]['Config'].get('Labels', {}).get('com.docker.compose.project')
                for identifier in excluded}
    require(len(projects) == 1 and None not in projects and '' not in projects, 'FC_ONLY_EXCLUDED_PROJECT')
    require({identifier for identifier, row in before.items()
             if row['Config'].get('Labels', {}).get('com.docker.compose.project') in projects} == excluded,
            'FC_ONLY_EXCLUDED_PROJECT_INCOMPLETE')
    require({identifier for identifier, row in before.items() if row['State']['Running']} ==
            set(active.values()) | stops, 'FC_ONLY_PRESTOP_STATE')
    require({identifier for identifier, row in after.items() if row['State']['Running']} == set(active.values()),
            'FC_ONLY_POSTSTOP_STATE')
    require({identifier for identifier, row in current.items()
             if row['State']['Running'] or row['State'].get('Restarting')} == set(active.values()),
            'FC_ONLY_UNEXPECTED_ACTIVE_PARTICIPANT')
    for identifier in before:
        unchanged(before[identifier], after[identifier])
        unchanged(after[identifier], current[identifier])
        require(not after[identifier]['State'].get('Restarting'), 'FC_ONLY_POSTSTOP_RESTARTING')
    previous = indexed(evidence['prior_dispositions']['rows'], 'container_id', 'FC_ONLY_DUPLICATE_DISPOSITION')
    require(set(previous) == before.keys() - set(active.values()) - stops and len(previous) == 190,
            'FC_ONLY_PRIOR_DISPOSITION_LOST')
    baseline_networks = indexed(evidence['networks'], 'Id', 'FC_ONLY_DUPLICATE_NETWORK')
    observed_networks = indexed(networks, 'Id', 'FC_ONLY_DUPLICATE_NETWORK')
    for identifier in active.values():
        for endpoint in current[identifier]['NetworkSettings']['Networks'].values():
            network_id = endpoint['NetworkID']
            require(network_id in baseline_networks and network_id in observed_networks,
                    'FC_ONLY_NETWORK_IDENTITY_CHANGED')
            require({key: value for key, value in baseline_networks[network_id].items() if key != 'Containers'} ==
                    {key: value for key, value in observed_networks[network_id].items() if key != 'Containers'},
                    'FC_ONLY_NETWORK_CONFIGURATION_CHANGED')
    baseline_volumes = indexed(evidence['volumes'], 'Name', 'FC_ONLY_DUPLICATE_VOLUME')
    observed_volumes = indexed(volumes, 'Name', 'FC_ONLY_DUPLICATE_VOLUME')
    for row in current.values():
        for mount in row['Mounts']:
            if mount['Type'] == 'volume':
                name = mount['Name']
                require(name in baseline_volumes and name in observed_volumes and
                        baseline_volumes[name] == observed_volumes[name] and
                        observed_volumes[name]['Mountpoint'] == mount['Source'], 'FC_ONLY_VOLUME_MAPPING_CHANGED')
    backing = evidence['backing']['identities']
    require(set(backing) == {mount['Source'] for row in before.values() for mount in row['Mounts']},
            'FC_ONLY_BACKING_EVIDENCE_INCOMPLETE')
    fc_paths = {mount['Source'] for identifier in active.values() for mount in current[identifier]['Mounts']}
    pending = evidence['root_pending']
    require(pending['completed_root_operations'] == [] and pending['returncode'] != 0,
            'FC_ONLY_ROOT_RECEIPT_REQUIRES_REVIEW')
    protected = pending['remaining_FC_scope']['backing']
    require(len(protected) == 5 and {row['path'] for row in protected} ==
            {path for path in fc_paths if backing[path].get('errno') == 13}, 'FC_ONLY_ROOT_SCOPE_CHANGED')
    return dict(contract=reference, references=contract['references'], active=active, excluded=excluded,
                authorized_stops=stops, previous=previous, backing=backing,
                root_scope=pending['remaining_FC_scope'])


def recheck(selection):
    for reference in [selection['contract'], *selection['references'].values()]:
        read_bound(reference)


def summary(selection):
    return dict(schema='owner-fc-only-v1', contract=selection['contract'], references=selection['references'],
        active_ids=selection['active'], excluded_ids=sorted(selection['excluded']),
        authorized_stop_ids=sorted(selection['authorized_stops']), structural_contract='PASS',
        input_gate_closed=False, root_checks=dict(original_inventory='AUTHENTICATED_RECONCILIATION_PENDING',
            protected_FC_backing='FIVE_REFERENCES_PENDING', privileged_staging_launch_watch='PENDING'),
        root_scope=selection['root_scope'], historical_backing_identity='UNPROVEN',
        root_gate_reason='PINNED_PENDING_RECEIPT_IS_NOT_ROOT_QUALIFICATION',
        inactive_automatic_enrollment=False, data_preservation='IN_PLACE_NOT_VERIFIED_BACKUP',
        legacy_data_root_cleanup_allowed=False, writable_layer_cleanup_allowed=False,
        shared_backing_cleanup_allowed=False, installation_package=False)
