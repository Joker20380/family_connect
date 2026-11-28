"""Owner-accepted current inputs, separate from immutable historical UNKNOWN receipts."""
import json
from pathlib import Path

from scripts.fc_only_contract import read_bound, unchanged
from scripts.verify_runtime_images import require


CHECKPOINT = 'bc01ca47dd0b69bc30e2c24ea0343f90bd8b54c6'
UNKNOWN = ['original.commands', 'original.full_configuration', 'original.filesystem_identities',
           'original.full_container_ids']


def read(reference):
    return read_bound({key: reference[key] for key in ('path', 'sha256')})


def load(path, sha256):
    record = read_bound(dict(path=str(Path(path).resolve()), sha256=sha256))
    require(record['schema'] == 'fc-current-baseline-v1' and record['checkpoint'] == CHECKPOINT,
            'CURRENT_BASELINE_SCHEMA')
    require(record['decision'] == 'OWNER_ACCEPTS_CURRENT_INPUTS_FOR_ISOLATED_FC_QUALIFICATION' and
            record['historical_unknown'] == UNKNOWN, 'CURRENT_BASELINE_DECISION')
    require(record['accepted_scope'] == ['current_FC_deployment_inputs', 'isolated_network_package_qualification'] and
            record['not_accepted'] == ['historical_equivalence', 'coherent_business_capture', 'backup',
                                      'installation_package', 'fleet_kit', 'production_transition'],
            'CURRENT_BASELINE_SCOPE')
    evidence = {name: read(reference) for name, reference in record['evidence'].items()}
    contract, manifest, root, successor = (evidence[name] for name in
                                         ('contract', 'manifest', 'root_observation', 'successor'))
    require(successor['contract'] == record['evidence']['contract'] and
            successor['manifest'] == record['evidence']['manifest'] and
            successor['root_observation'] == record['evidence']['root_observation'] and
            successor['after'] == record['evidence']['current_snapshot'] and
            manifest['deployment_contract']['contract'] == record['evidence']['contract'],
            'CURRENT_BASELINE_EVIDENCE_CHAIN')
    require(root['euid'] == 0 and successor['historical_unknown'] == UNKNOWN and
            successor['input_gate_closed'] is False and successor['current_full_configuration'] == 'MATCH_207' and
            successor['recorded_original_fields'] == 'MATCH', 'CURRENT_BASELINE_ROOT_READBACK')
    references = {name: read(reference) for name, reference in contract['references'].items()}
    snapshot = {row['Id']: row for row in evidence['current_snapshot']}
    require(len(snapshot) == len(evidence['current_snapshot']) == 207, 'CURRENT_BASELINE_OBJECT_SET')
    require(len(contract['active']) == 3 and len(set(contract['excluded'])) == 30 and
            len(references['prior_dispositions']['rows']) == 190, 'CURRENT_BASELINE_DISPOSITIONS')
    protected = {row['current']['path']: dict(path=row['current']['resolved'],
        identity=[row['current']['device'], row['current']['inode']], mode=row['current']['mode'])
        for row in successor['backing']}
    selected_paths = {mount['Source'] for identifier in contract['active'].values()
                      for mount in snapshot[identifier]['Mounts']}
    pins = {path: protected.get(path, references['backing']['identities'].get(path)) for path in selected_paths}
    require(len(protected) == 5 and len(pins) == 7 and all(value and 'identity' in value for value in pins.values()),
            'CURRENT_BASELINE_BACKING_INCOMPLETE')
    pins = {path: {key: value[key] for key in ('path', 'identity', 'mode')} for path, value in pins.items()}
    require(record['backing_pins'] == pins, 'CURRENT_BASELINE_BACKING_PIN_CHANGED')
    check_current(snapshot, contract, pins, evidence['current_snapshot'], pins)
    return dict(record=record, snapshot=snapshot, contract=contract, backing_pins=pins,
                historical_gate_closed=False, current_inputs_accepted=True, installation_package=False)


def check_current(snapshot, contract, pins, containers, observations):
    current = {row['Id']: row for row in containers}
    require(len(current) == len(containers) and current.keys() == snapshot.keys(), 'CURRENT_BASELINE_ID_SET_CHANGED')
    for identifier in snapshot:
        unchanged(snapshot[identifier], current[identifier])
    require({identifier for identifier, row in current.items() if
             row['State']['Running'] or row['State']['Restarting']} == set(contract['active'].values()),
            'CURRENT_BASELINE_ACTIVE_SET_CHANGED')
    require(set(observations) == set(pins), 'CURRENT_BASELINE_BACKING_OBSERVATION_SET')
    for path, expected in pins.items():
        require(all(observations[path].get(key) == value for key, value in expected.items()),
                'CURRENT_BASELINE_BACKING_CHANGED_OR_UNREADABLE:' + path)
    return dict(current_inputs_match=True, active=3, inactive=204, excluded=30,
                inactive_automatic_enrollment=False, historical_gate_closed=False)
