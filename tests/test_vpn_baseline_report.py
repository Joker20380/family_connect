import csv
import io

import pytest

from scripts.vpn_baseline_report import (CONDITIONS, FIELDS, METRICS, describe, exclusive,
                                         markdown, read, summarize, template)


def save(tmp_path, mutate=None):
    rows = list(csv.DictReader(io.StringIO(template('phone-1'))))
    if mutate:
        mutate(rows)
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    target = tmp_path / 'matrix.csv'
    target.write_text(output.getvalue())
    return target


def test_rotated_complete_design_does_not_claim_unrun_measurements(tmp_path):
    rows = read(save(tmp_path))
    assert len(rows) == 70
    for network in ('WIFI', 'CELLULAR'):
        for repetition in range(1, 6):
            group = [r for r in rows if r['network'] == network and r['round'] == repetition]
            assert set((r['mode'], r['gateway']) for r in group) == set(CONDITIONS)
            assert (group[0]['mode'], group[0]['gateway']) == CONDITIONS[repetition - 1]
    report = summarize(rows)
    assert report['state'] == 'INCOMPLETE'
    assert all(c['attempt_count'] == 0 for c in report['cells'])
    assert '— / — (n=0)' in markdown(report)
    assert all(c['metrics']['download_1_mbps']['median'] is None for c in report['cells'])


def test_failures_and_aborts_remain_in_denominator_and_measurements(tmp_path):
    def fill(rows):
        rows[0].update(state='SUCCESS', download_1_mbps='10')
        same = [r for r in rows if r['network'] == 'WIFI' and r['mode'] == 'NONE']
        same[1].update(state='FAILED', failure_code='DATA_STALLED', download_1_mbps='0')
        same[2].update(state='ABORTED', failure_code='CANCELLED')
    report = summarize(read(save(tmp_path, fill)))
    cell = report['cells'][0]
    assert cell['attempt_count'] == 3 and cell['success_rate'] == pytest.approx(1 / 3)
    assert cell['metrics']['download_1_mbps'] == dict(n=2, median=5, p05=0, p95=10)
    assert [r['failure_code'] for r in cell['failures']] == ['DATA_STALLED', 'CANCELLED']
    assert not cell['complete']


def test_statistics_keep_observed_low_throughput_and_high_latency_tails():
    assert describe([5, 1, 3, 4, 2]) == dict(n=5, median=3, p05=1, p95=5)
    assert describe(list(range(1, 101))) == dict(n=100, median=50.5, p05=5, p95=95)
    assert describe([])['median'] is None


@pytest.mark.parametrize('bad', ['nan', 'inf', '-1', '1000000001'])
def test_invalid_numbers_never_become_statistics(tmp_path, bad):
    with pytest.raises(ValueError, match='Invalid measurement row'):
        read(save(tmp_path, lambda rows: rows[0].update(state='SUCCESS', download_1_mbps=bad)))


@pytest.mark.parametrize('changes', [
    dict(state='NOT_RUN', download_1_mbps='10'), dict(state='FAILED', failure_code='NONE'),
    dict(state='SUCCESS', failure_code='DNS_FAILED'), dict(device_alias='person@example.org'),
    dict(state='SUCCESS', loss_pct='101'), dict(state='SUCCESS', interruptions='1.5'),
    dict(state='SUCCESS', duration_s='0'),
])
def test_contradictory_or_private_fields_refuse_without_echo(tmp_path, changes):
    with pytest.raises(ValueError) as error:
        read(save(tmp_path, lambda rows: rows[0].update(**changes)))
    assert 'person@example.org' not in str(error.value)


def test_duplicates_mixed_devices_and_missing_columns_refuse(tmp_path):
    for mutate in [lambda rows: rows[1].update(order=rows[0]['order']),
                   lambda rows: rows[1].update(mode=rows[0]['mode'], gateway=rows[0]['gateway']),
                   lambda rows: rows[1].update(device_alias='phone-2')]:
        with pytest.raises(ValueError):
            read(save(tmp_path, mutate))
    path = save(tmp_path)
    path.write_text(path.read_text().replace('device_alias,', 'subscriber_ip,'))
    with pytest.raises(ValueError, match='columns'):
        read(path)


def test_complete_numeric_matrix_is_only_measurement_completeness(tmp_path):
    def fill(rows):
        for row in rows:
            row.update(state='SUCCESS', **{m: '1' for m in METRICS})
    rows = read(save(tmp_path, fill))
    report = summarize(rows)
    assert report['state'] == 'COMPLETE'
    assert report['scope'].endswith('NOT_RELEASE_ACCEPTANCE')
    assert report['optimization_decision'].startswith('NOT_ASSESSED')
    rows[0]['loaded_latency_ms'] = None
    assert summarize(rows)['state'] == 'INCOMPLETE'


def test_writer_is_private_and_never_overwrites_evidence(tmp_path):
    path = tmp_path / 'evidence.csv'
    exclusive(path, template())
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        exclusive(path, 'replacement')
    assert path.read_text().startswith('order,round,device_alias,')
