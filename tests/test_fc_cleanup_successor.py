import copy

import pytest

from scripts import fc_cleanup_successor as successor
from test_fc_current_baseline import arguments
from test_fc_only_contract import fc_only


@pytest.fixture
def cleanup(fc_only):
    snapshot, contract, pins, before, observations = arguments(fc_only)
    for row in [*snapshot.values(), *before]:
        row['State']['StartedAt'] = 'unchanged-start'
        if row['Id'] in contract['excluded']:
            row['Config']['Labels']['com.docker.compose.project'] = 'microtrader'
    deleted = set(contract['excluded'])
    return dict(accepted=dict(snapshot=snapshot, contract=contract, backing_pins=pins),
        authorization=dict(schema='owner-microtrader-delete-v1', checkpoint=successor.CHECKPOINT,
            additional_disposable_container_ids=[], force=False, production_fc_actions=False,
            deleted_container_ids=sorted(deleted)), before=before,
        after=copy.deepcopy([row for row in before if row['Id'] not in deleted]),
        root_before=dict(euid=0, errors=[], identities=observations),
        root_after=dict(euid=0, completed=True, backing=copy.deepcopy(observations),
                        ipc=dict(operation='notification_cursor', ok=True)),
        effects=[dict(code=0, kind='container', argv=['docker', 'container', 'rm', identifier], identifier=identifier)
                 for identifier in sorted(deleted)],
        networks=copy.deepcopy(fc_only['evidence']['networks']), volumes=copy.deepcopy(fc_only['evidence']['volumes']))


def test_exact_removal_preserves_all_other_dispositions_and_historical_unknown(cleanup):
    result = successor.check(**cleanup)
    assert (result['objects'], result['active'], result['inactive']) == (177, 3, 174)
    assert len(result['excluded_from_enrollment']) == 30
    assert len(result['retained_dispositions']) == 174
    assert all(row['disposition'] == 'RETAIN_PRIOR_DISPOSITION' for row in result['retained_dispositions'])
    assert not result['historical_gate_closed'] and not result['installation_package'] and not result['business_backup']
    assert not result['inactive_automatic_enrollment']


@pytest.mark.parametrize('change', ['extra_deletion', 'added_id', 'duplicate_id', 'active', 'config', 'binding',
    'backing', 'missing_backing', 'pending_root', 'restart', 'unhealthy', 'image', 'network', 'volume',
    'old_sixteen_omitted', 'unauthorized_extra', 'failed_effect', 'missing_effect', 'ipc'])
def test_unauthorized_changes_refused(cleanup, change):
    row = cleanup['after'][0]
    if change == 'extra_deletion':
        cleanup['after'].pop()
    elif change == 'added_id':
        cleanup['after'][-1]['Id'] = 'unexpected'
    elif change == 'duplicate_id':
        cleanup['after'].append(copy.deepcopy(row))
    elif change == 'active':
        cleanup['after'][-1]['State']['Running'] = True
    elif change == 'config':
        row['Config']['Env'].append('CHANGED=1')
    elif change == 'binding':
        row['Mounts'][0]['Source'] += '-replacement'
    elif change == 'backing':
        next(iter(cleanup['root_after']['backing'].values()))['identity'][1] += 1
    elif change == 'missing_backing':
        cleanup['root_after']['backing'].popitem()
    elif change == 'pending_root':
        cleanup['root_after']['completed'] = False
    elif change == 'restart':
        row['State']['StartedAt'] = 'new-start'
    elif change == 'unhealthy':
        row['State']['Health']['Status'] = 'unhealthy'
    elif change == 'image':
        row['Image'] = 'changed-image'
    elif change == 'network':
        cleanup['networks'][0]['Internal'] = False
    elif change == 'volume':
        cleanup['volumes'][0]['Mountpoint'] += '-empty'
    elif change == 'old_sixteen_omitted':
        cleanup['authorization']['deleted_container_ids'] = cleanup['authorization']['deleted_container_ids'][:14]
    elif change == 'unauthorized_extra':
        cleanup['authorization']['additional_disposable_container_ids'] = [cleanup['after'][-1]['Id']]
    elif change == 'failed_effect':
        cleanup['effects'][0]['code'] = 1
    elif change == 'missing_effect':
        cleanup['effects'].pop()
    elif change == 'ipc':
        cleanup['root_after']['ipc']['ok'] = False
    with pytest.raises(ValueError):
        successor.check(**cleanup)
