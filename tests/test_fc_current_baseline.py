import copy

import pytest

from scripts import fc_current_baseline as baseline
from test_fc_only_contract import fc_only


def arguments(fixture):
    rows = fixture['after']
    snapshot = {row['Id']: row for row in rows}
    pins = {str(path): dict(path=str(path), identity=[path.stat().st_dev, path.stat().st_ino], mode=path.stat().st_mode)
            for path in fixture['paths']}
    return snapshot, fixture['spec'], pins, copy.deepcopy(rows), copy.deepcopy(pins)


def test_accepted_current_inputs_do_not_close_historical_gate(fc_only):
    result = baseline.check_current(*arguments(fc_only))
    assert result == dict(current_inputs_match=True, active=3, inactive=204, excluded=30,
                          inactive_automatic_enrollment=False, historical_gate_closed=False)


@pytest.mark.parametrize('field', ['Id', 'Image', 'Config', 'Mounts'])
def test_changed_current_input_refused(fc_only, field):
    args = arguments(fc_only)
    if field == 'Config':
        args[3][0][field]['Env'].append('CHANGED=1')
    elif field == 'Mounts':
        args[3][0][field][0]['Source'] += '-replacement'
    else:
        args[3][0][field] += '-changed'
    with pytest.raises(ValueError):
        baseline.check_current(*args)


def test_new_active_participant_refused(fc_only):
    args = arguments(fc_only)
    args[3][3]['State']['Running'] = True
    with pytest.raises(ValueError, match='CURRENT_BASELINE_ACTIVE_SET_CHANGED'):
        baseline.check_current(*args)


@pytest.mark.parametrize('change', ['inode', 'unreadable', 'missing'])
def test_known_backing_drift_cannot_be_waived(fc_only, change):
    args = arguments(fc_only)
    path = next(iter(args[4]))
    if change == 'inode':
        args[4][path]['identity'][1] += 1
    elif change == 'unreadable':
        args[4][path] = dict(path=path, errno=13)
    else:
        del args[4][path]
    with pytest.raises(ValueError, match='CURRENT_BASELINE_BACKING_'):
        baseline.check_current(*args)
