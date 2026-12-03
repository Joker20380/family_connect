import pytest

from scripts.mesh_receiver_jobs import Jobs


@pytest.fixture
def jobs():
    value = Jobs.__new__(Jobs)
    value.units = ['family-connect-friends-tcp.service']
    value.pending, value.completed = {}, {}
    value.records = []
    value.record = value.records.append
    return value


def test_job_client_exit_is_not_terminal(jobs):
    jobs.event('JobNew', 42, jobs.units[0])
    assert jobs.pending == {42: jobs.units[0]} and not jobs.completed


@pytest.mark.parametrize('outcome', ['done', 'failed', 'canceled', 'dependency', 'timeout'])
def test_real_terminal_outcome_is_preserved_not_rewritten_as_success(jobs, outcome):
    jobs.event('ListJobs', 42, jobs.units[0])
    jobs.event('JobNew', 42, jobs.units[0])
    jobs.event('JobRemoved', 42, jobs.units[0], outcome)
    assert not jobs.pending and jobs.completed[42] == dict(unit=jobs.units[0], result=outcome)
    assert jobs.records[-1]['result'] == outcome
    with pytest.raises(ValueError, match='DUPLICATE_JOB_TERMINAL'):
        jobs.event('JobRemoved', 42, jobs.units[0], outcome)


def test_unrelated_unit_and_reused_identity_refuse(jobs):
    with pytest.raises(ValueError, match='SYSTEMD_JOB_IDENTITY'):
        jobs.event('JobNew', 42, 'unrelated.service')
    jobs.event('JobRemoved', 42, jobs.units[0], 'done')
    with pytest.raises(ValueError, match='JOB_ID_REUSED'):
        jobs.event('JobNew', 42, jobs.units[0])
