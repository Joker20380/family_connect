import pytest

from scripts import owner_week_issuance_validator as validator


def test_offline_material_reports_cannot_be_promoted_to_distributed_acceptance():
    reports = {role: dict(scope='OFFLINE_ONLY', role=role, owner_present=False)
               for role in validator.issuance.ROLES}
    with pytest.raises(Exception, match='ISSUANCE_PHYSICAL_SNAPSHOTS'):
        validator.distributed_materials(reports, reports, 'scheduled-1797160000-' + '2' * 16)


def test_missing_participant_is_not_distributed_material_validation():
    with pytest.raises(Exception, match='ISSUANCE_MATERIAL_ROLES'):
        validator.distributed_materials({}, {}, 'scheduled-1797160000-' + '2' * 16)


def test_manual_operation_cannot_be_scheduled_validation():
    with pytest.raises(Exception, match='ISSUANCE_SCHEDULED_OPERATION'):
        validator.distributed_materials({}, {}, 'manually-triggered')
