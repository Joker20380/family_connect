"""Read-only successor for the owner's exact thirty-object MicroTrader removal."""
import argparse
import json
from pathlib import Path

from scripts import fc_current_baseline as baseline
from scripts.fc_only_contract import indexed, read_bound, unchanged
from scripts.verify_runtime_images import private_json, require


CHECKPOINT = '52654ac133000772bdf07489eab7662947815c69'
REFERENCES = {'baseline', 'authorization', 'before', 'after', 'root_before', 'root_after',
              'effects', 'networks', 'volumes'}


def check(accepted, authorization, before, after, root_before, root_after, effects, networks, volumes):
    contract = accepted['contract']
    pins = accepted['backing_pins']
    require(authorization['schema'] == 'owner-microtrader-delete-v1' and
            authorization['checkpoint'] == CHECKPOINT, 'CLEANUP_AUTHORIZATION_SCOPE')
    require(authorization['additional_disposable_container_ids'] == [] and
            authorization['force'] is False and authorization['production_fc_actions'] is False,
            'CLEANUP_UNAUTHORIZED_EFFECT')
    deleted = set(authorization['deleted_container_ids'])
    require(len(deleted) == len(authorization['deleted_container_ids']) == 30 and
            deleted == set(contract['excluded']), 'CLEANUP_DELETION_ALLOWLIST')
    require(root_before['euid'] == 0 and not root_before['errors'] and
            root_after['euid'] == 0 and root_after['completed'] is True,
            'CLEANUP_ROOT_OBSERVATION_INCOMPLETE')
    baseline.check_current(accepted['snapshot'], contract, pins, before,
                           {path: root_before['identities'].get(path, {}) for path in pins})
    original = indexed(before, 'Id', 'CLEANUP_DUPLICATE_BEFORE_ID')
    current = indexed(after, 'Id', 'CLEANUP_DUPLICATE_AFTER_ID')
    require(current.keys() == original.keys() - deleted, 'CLEANUP_UNAUTHORIZED_ID_SET_CHANGE')
    require({identifier for identifier, row in original.items() if
             row['Config'].get('Labels', {}).get('com.docker.compose.project') == 'microtrader'} == deleted,
            'CLEANUP_PROJECT_IDENTITY')
    effect_ids = []
    for effect in effects:
        require(effect['kind'] == 'container' and effect['code'] == 0 and effect['argv'] ==
                ['docker', 'container', 'rm', effect['identifier']], 'CLEANUP_CONTAINER_EFFECT')
        effect_ids.append(effect['identifier'])
    require(len(effect_ids) == len(deleted) and set(effect_ids) == deleted, 'CLEANUP_EFFECT_SET')
    active = set(contract['active'].values())
    require({identifier for identifier, row in current.items() if
             row['State']['Running'] or row['State']['Restarting']} == active, 'CLEANUP_ACTIVE_SET')
    for identifier, row in current.items():
        unchanged(original[identifier], row)
        if identifier in active:
            require(row['State']['Health']['Status'] == 'healthy', 'CLEANUP_FC_NOT_HEALTHY:' + identifier)
            require(row['State']['StartedAt'] == original[identifier]['State']['StartedAt'],
                    'CLEANUP_FC_RESTARTED:' + identifier)
    require(set(root_after['backing']) == set(pins), 'CLEANUP_BACKING_OBSERVATION_SET')
    for path, expected in pins.items():
        require(all(root_after['backing'][path].get(key) == value for key, value in expected.items()),
                'CLEANUP_BACKING_CHANGED_OR_UNREADABLE:' + path)
    require(root_after['ipc']['operation'] == 'notification_cursor' and root_after['ipc']['ok'] is True,
            'CLEANUP_IPC_READBACK')
    prior = read_bound(contract['references']['prior_dispositions'])['rows']
    prior_by_id = indexed(prior, 'container_id', 'CLEANUP_DUPLICATE_DISPOSITION')
    require(len(prior_by_id) == 190 and len(prior_by_id.keys() & deleted) == 16 and
            prior_by_id.keys() - deleted == current.keys() - active, 'CLEANUP_DISPOSITION_SET')
    expected_networks = indexed(read_bound(contract['references']['networks']), 'Id', 'CLEANUP_NETWORK_DUPLICATE')
    actual_networks = indexed(networks, 'Id', 'CLEANUP_NETWORK_DUPLICATE')
    expected_volumes = indexed(read_bound(contract['references']['volumes']), 'Name', 'CLEANUP_VOLUME_DUPLICATE')
    actual_volumes = indexed(volumes, 'Name', 'CLEANUP_VOLUME_DUPLICATE')
    for identifier in active:
        for endpoint in current[identifier]['NetworkSettings']['Networks'].values():
            network_id = endpoint['NetworkID']
            require(network_id in expected_networks and network_id in actual_networks and
                    {key: value for key, value in expected_networks[network_id].items() if key != 'Containers'} ==
                    {key: value for key, value in actual_networks[network_id].items() if key != 'Containers'},
                    'CLEANUP_FC_NETWORK_CHANGED:' + network_id)
        for mount in current[identifier]['Mounts']:
            if mount['Type'] == 'volume':
                name = mount['Name']
                require(name in expected_volumes and name in actual_volumes and
                        actual_volumes[name] == expected_volumes[name] and
                        actual_volumes[name]['Mountpoint'] == mount['Source'], 'CLEANUP_FC_VOLUME_CHANGED:' + name)
    return dict(schema='owner-fc-cleanup-readback-v1', objects=len(current), active=len(active),
                inactive=len(current) - len(active), deleted_ids=sorted(deleted),
                excluded_from_enrollment=sorted(deleted), active_ids=contract['active'],
                retained_dispositions=[prior_by_id[identifier] for identifier in sorted(current.keys() - active)],
                historical_gate_closed=False, current_inputs_accepted=True,
                inactive_automatic_enrollment=False, business_backup=False, installation_package=False,
                fc_healthy=True, fc_started_at_unchanged=True, backing_pins_match=True, ipc_readback=True)


def load(path, sha256):
    record = read_bound(dict(path=str(Path(path).resolve()), sha256=sha256))
    require(set(record) == {'schema', 'checkpoint', 'references'} and
            record['schema'] == 'owner-fc-cleanup-successor-v1' and record['checkpoint'] == CHECKPOINT,
            'CLEANUP_SUCCESSOR_SCHEMA')
    references = record['references']
    require(set(references) == REFERENCES, 'CLEANUP_REFERENCE_SET')
    accepted = baseline.load(references['baseline']['path'], references['baseline']['sha256'])
    authorization = read_bound(references['authorization'])
    require(authorization['baseline'] == references['baseline'] and authorization['before'] == references['before'] and
            authorization['root_probe'] == references['root_before'],
            'CLEANUP_AUTHORIZATION_BINDING')
    evidence = {name: read_bound(reference) for name, reference in references.items()
                if name not in {'baseline', 'authorization'}}
    effects = [read_bound(reference) for reference in evidence.pop('effects')]
    return check(accepted, authorization, effects=effects, **evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    result = load(args.contract, args.sha256)
    private_json(Path(args.out), result)
    print(json.dumps({key: result[key] for key in ('objects', 'active', 'inactive', 'fc_healthy',
        'fc_started_at_unchanged', 'historical_gate_closed', 'installation_package')}, sort_keys=True))


if __name__ == '__main__':
    main()
