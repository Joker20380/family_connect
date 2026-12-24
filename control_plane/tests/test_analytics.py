from datetime import timedelta
import json

from django.core.cache import cache
from django.db import DatabaseError, transaction
from django.utils import timezone
import pytest

from apps.console import activity, activity_collector, analytics, inventory, measurements, panel
from apps.console.inventory import SnapshotError
from apps.console.models import ActivitySnapshot, RegionSample
from tests.test_objects import metrics
from tests.test_observability import snapshot


def sample(source='nl-amsterdam-1', at=None, **changes):
    return dict(dict(schema=1, source=source, observed_at=int((at or timezone.now()).timestamp()), tcp_status='ok',
        tcp_connections=20, tcp_clients=2, mesh_status='ok', mesh_active=3, regions=[dict(transport='TCP', country='RU',
            region='North Ossetia', city='Vladikavkaz', organization='Example ISP', clients=2)]), **changes)


def test_scanner_is_not_a_client_and_addresses_are_grouped():
    row = '0 0 10.0.0.1:443 {}:5{} \n\t cubic bytes_received:{} segs_in:2'
    text = '\n'.join([row.format('198.51.100.7', 1, 1024), row.format('198.51.100.7', 2, 1024),
                      row.format('203.0.113.9', 1, 141), '0 0 [::1]:443 [2001:db8::5]:77 \n\t bytes_received:9000'])
    assert activity_collector.tcp_peers(text) == {'198.51.100.7': 2, '2001:db8::5': 1}
    assert activity_collector.tcp_peers('') == {}


def test_awg_peers_need_a_recent_handshake():
    endpoints = 'A 198.51.100.7:1\nB 203.0.113.9:2\nC (none)\nD [2001:db8::5]:3'
    assert activity_collector.awg_peers(endpoints, 'A 1000\nB 700\nC 1000\nD 990', 1010) == ['198.51.100.7', '2001:db8::5']


def test_mesh_sessions_are_opened_minus_closed():
    lines = [json.dumps(dict(event=name)) for name in ('ACTIVE', 'ACTIVE', 'FAILED', 'dedicated_resources_closed')]
    assert activity_collector.mesh_active('\n'.join(lines + ['not json "ACTIVE"', '[1]'])) == 1
    with pytest.raises(ValueError):
        activity_collector.mesh_active(lines[3])


def test_import_is_strict_idempotent_and_immutable(db):
    value = sample()
    first = activity.ingest(value)
    assert activity.ingest(value).pk == first.pk
    assert ActivitySnapshot.objects.count() == RegionSample.objects.count() == 1
    with pytest.raises(DatabaseError), transaction.atomic():
        ActivitySnapshot.objects.update(tcp_clients=9)


@pytest.mark.parametrize('change', [dict(peers={'TCP': ['198.51.100.7']}), dict(source='unknown'), dict(tcp_clients=21),
    dict(tcp_status='unavailable'), dict(mesh_active=True), dict(mesh_active=-1),
    dict(regions=[dict(transport='TCP', country='RU', region=None, city='X', organization=None, clients=1, address='198.51.100.7')]),
    dict(regions=[dict(transport='TCP', country='ru', region=None, city='X', organization=None, clients=1)]),
    dict(regions=[dict(transport='TCP', country='RU', region=None, city='X', organization=None, clients=0)])])
def test_import_refuses_addresses_and_wrong_shapes(db, change):
    with pytest.raises(SnapshotError):
        activity.ingest(sample(**change))
    assert not ActivitySnapshot.objects.exists() and not RegionSample.objects.exists()


def test_old_city_totals_expire(db):
    now = timezone.now()
    activity.ingest(sample(at=now - timedelta(days=181)))
    activity.ingest(sample(at=now))
    assert RegionSample.objects.count() == 1 and ActivitySnapshot.objects.count() == 2


def test_old_live_address_leads_to_the_overview(console, client):
    client.force_login(console)
    answer = client.get('/live/')
    assert answer.status_code == 302 and answer['Location'] == '/'


def test_overview_counts_and_unknown_is_not_zero(console, client):
    client.force_login(console)
    page = client.get('/')
    assert page.status_code == 200 and page.context['live']['total'] is None
    cache.clear()
    data = snapshot(); data['source'] = 'nl-amsterdam-1'; data['registry_status'] = 'not_collected'; data['devices'] = []
    inventory.ingest(data)
    value = metrics('nl-amsterdam-1')
    value['devices'][0]['last_handshake'] = value['observed_at'] - 60
    value['devices'].append(dict(value['devices'][0], pseudonym='c' * 64, last_handshake=value['observed_at'] - 600))
    measurements.ingest(value, value['source'])
    activity.ingest(sample())
    page = client.get('/')
    assert {row['name']: row['value'] for row in page.context['live']['totals']} == dict(AWG=1, TCP=2, MESH=3)
    assert page.context['live']['total'] == 6 and len(page.context['live']['people']) == 1
    assert 'Владикавказ' in page.content.decode()


def test_stale_counts_are_not_shown_as_online(console, client):
    activity.ingest(sample(at=timezone.now() - timedelta(minutes=10)))
    client.force_login(console)
    page = client.get('/')
    assert page.context['live']['total'] is None and not page.context['places']


def test_analytics_periods_rates_and_permissions(console, client, django_user_model):
    now = timezone.now().replace(minute=0, second=0, microsecond=0)
    for index in range(3):
        value = metrics('nl-amsterdam-1')
        value['observed_at'] = int((now - timedelta(minutes=20 - 10 * index)).timestamp())
        value['node'].update(rx=100 + 6000 * index, tx=200, cpu_total=1000 + 100 * index, cpu_idle=700 + 75 * index)
        value['devices'][0].update(last_handshake=value['observed_at'] - 5, rx=10 + 500 * index)
        measurements.ingest(value, value['source'])
        activity.ingest(sample(at=now - timedelta(minutes=20 - 10 * index)))
    assert client.get('/analytics/').status_code == 302
    client.force_login(django_user_model.objects.create_user('plain', password='synthetic-test-password-only'))
    assert client.get('/analytics/').status_code == client.get('/live/').status_code == 403
    client.force_login(console)
    for period in ('24h', '7d', '30d', 'bad'):
        page = client.get('/analytics/', dict(period=period))
        assert page.status_code == 200 and page.context['period'] == (period if period != 'bad' else '7d')
        connections, cpu, speed = page.context['graphs']
        assert max(point.get('awg', 0) for point in connections['points']) == 1
        assert round(cpu['points'][-1]['cpu:nl-amsterdam-1']) == 25
        assert round(speed['points'][-1]['speed:nl-amsterdam-1']) == 10
        assert page.context['traffic'][0]['value'] == 1000
        assert round(page.context['regions']['cities'][0]['value'], 2) == 2
        assert page.context['heat']['top'] == 1
    assert client.post('/analytics/').status_code == 405


def test_bars_fold_the_tail():
    rows = analytics.bars([(str(index), 1) for index in range(12)], limit=5)
    assert len(rows) == 5 and rows[-1]['value'] == 8 and rows[-1]['label'] == 'Остальные (8)'


def test_missing_transport_marks_the_total_as_partial(console, client):
    activity.ingest(sample())
    client.force_login(console)
    page = client.get('/')
    assert page.context['live']['total'] == 5 and page.context['live']['partial'] is True
    assert 'Неполно' in page.content.decode()


def test_one_city_on_two_servers_is_one_row(console, client):
    for source in ('nl-amsterdam-1', 'nl-amsterdam-2'):
        activity.ingest(sample(source))
    client.force_login(console)
    places = client.get('/').context['places']
    assert len(places) == 1 and places[0]['clients'] == 4


def test_load_scale_lights_its_share_of_marks():
    lit = lambda share: panel.ticks(share)['on'].count('M')
    assert [lit(share) for share in (None, 0, .01, .24, .5, 1)] == [0, 0, 1, 5, 10, 20]
    assert all(panel.ticks(share)['on'].count('M') + panel.ticks(share)['rest'].count('M') == 20 for share in (None, .3, 1))
