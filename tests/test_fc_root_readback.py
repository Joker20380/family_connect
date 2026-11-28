import copy

import pytest

from scripts.fc_root_readback import configuration, reconcile_original
from scripts import fc_root_readonly


def records():
    identifier = 'a' * 64
    current = dict(Id=identifier, Name='/synthetic', Image='sha256:' + 'b' * 64,
        Path='python', Args=['-m', 'synthetic'], Config={'Env': ['SYNTHETIC=1']},
        HostConfig=dict(RestartPolicy={'Name': 'unless-stopped', 'MaximumRetryCount': 0}, CgroupParent=''),
        Mounts=[dict(Type='bind', Source='/synthetic/data', Destination='/data', RW=True)],
        NetworkSettings={'Networks': {}}, State={'Running': True})
    original = dict(id=identifier[:12], name=current['Name'], image=current['Image'], running=True,
        pid=123, parent='', restart=current['HostConfig']['RestartPolicy'],
        mounts=[dict(type='bind', source='/synthetic/data', destination='/data', rw=True)])
    return identifier, current, original


def test_short_id_is_correspondence_not_historical_full_identity():
    identifier, current, original = records()
    result = reconcile_original([original], {identifier: current})
    assert result[identifier]['recorded_fields'] == 'MATCH'
    assert result[identifier]['full_historical_id'] == 'UNKNOWN'


def test_ambiguous_prefix_refused():
    identifier, current, original = records()
    with pytest.raises(ValueError, match='ORIGINAL_ID_AMBIGUOUS_OR_MISSING'):
        reconcile_original([original], {identifier: current, identifier[:12] + 'b' * 52: current})


def test_mapping_change_refused():
    identifier, current, original = records()
    original['mounts'][0]['source'] = '/synthetic/replacement'
    with pytest.raises(ValueError, match='ORIGINAL_FIELD_MISMATCH:.*:mounts'):
        reconcile_original([original], {identifier: current})


def test_unreviewed_historical_fields_do_not_become_pass():
    identifier, current, original = records()
    original['Config'] = current['Config']
    with pytest.raises(ValueError, match='ORIGINAL_SCHEMA_REQUIRES_REVIEW'):
        reconcile_original([original], {identifier: current})


def test_current_effective_configuration_is_not_replaced_by_compact_history():
    _, current, _ = records()
    altered = copy.deepcopy(current)
    altered['Config']['Env'] = ['SYNTHETIC=2']
    assert configuration(current) != configuration(altered)


def test_collector_refuses_unprivileged_execution(monkeypatch):
    monkeypatch.setattr(fc_root_readonly.os, 'geteuid', lambda: 1000)
    with pytest.raises(ValueError, match='ROOT_AND_PINNED_REQUEST_REQUIRED'):
        fc_root_readonly.main()
