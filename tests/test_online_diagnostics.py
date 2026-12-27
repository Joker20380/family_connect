import hashlib
import json
import sqlite3

import pytest

from control.friends import diagnostics
from control.friends.access import Access, Rejected
from control.friends.referrals import RateLimited
from test_support_ids import enroll, proof


@pytest.fixture
def setup(tmp_path):
    clock = [1000]
    access = Access(tmp_path / 'access.db', clock=lambda: clock[0])
    access.initialize()
    device, support = enroll(access)
    return access, device, support, tmp_path / 'diag.sqlite', clock


def report(**changes):
    value = dict(schema=1, report_id='a'*32, platform='android', version_code=98,
                 sampled_at_ms=1000000, consent=True,
                 metrics=dict(protocol_errors=17, state='CONNECTED', session_tag='b'*64))
    value.update(changes)
    return json.dumps(value, separators=(',', ':'))


def submit(setup, raw):
    access, device, _, path, _ = setup
    purpose = 'diagnostics:' + hashlib.sha256(raw.encode()).hexdigest()
    return diagnostics.request(access, path, dict(report=raw, proof=proof(access, device, purpose)))


def attempt():
    return dict(id='c'*32, started_at_ms=1000000, mode='awg', gateway='nl-amsterdam-1',
                network='CELLULAR', state='FAILED', first_error='CONFIG_SERVICE', events=[
                    dict(stage='CONFIG_FETCH', at_ms=1000300, duration_ms=300, transport='awg',
                         gateway='nl-amsterdam-1', network='CELLULAR', result='FAILED',
                         code='CONFIG_SERVICE', source='SERVER', http_status=503)])


def test_optional_normal_attempt_is_authenticated_and_retains_first_cause(setup):
    value = attempt()
    value['events'].append(dict(value['events'][0], stage='TERMINATED', code='CANCELLED', result='CANCELLED'))
    submit(setup, report(version_code=129, attempt=value))
    saved = diagnostics.read(setup[3], setup[2], 1000)['report']['attempt']
    assert saved == value and saved['first_error'] == 'CONFIG_SERVICE'


@pytest.mark.parametrize('outcome', ['COMPLETE', 'INCOMPLETE', 'UNAVAILABLE', 'CANCELLED', 'NETWORK_CHANGED', 'ROUTE_UNAVAILABLE'])
def test_data_measurement_is_bounded_and_authenticated(setup, outcome):
    value = attempt()
    value['events'][0].update(stage='DATA', data_bytes=16384, data_outcome=outcome, code='NONE')
    submit(setup, report(version_code=129, attempt=value))
    assert diagnostics.read(setup[3], setup[2], 1000)['report']['attempt'] == value


@pytest.mark.parametrize('changes', [dict(data_bytes=-1), dict(data_bytes=65537), dict(data_bytes=True),
    dict(data_bytes='123'), dict(data_outcome='private.example'), dict(data_outcome=1), dict(stage='DNS')])
def test_data_measurement_rejects_private_or_malformed_fields(setup, changes):
    value = attempt()
    value['events'][0].update(stage='DATA', data_bytes=16384, data_outcome='INCOMPLETE', code='NONE')
    value['events'][0].update(changes)
    with pytest.raises(ValueError):
        submit(setup, report(version_code=129, attempt=value))


@pytest.mark.parametrize('missing', ['data_bytes', 'data_outcome'])
def test_data_measurement_requires_both_fields(setup, missing):
    value = attempt()
    value['events'][0].update(stage='DATA', data_bytes=0, data_outcome='UNAVAILABLE')
    del value['events'][0][missing]
    with pytest.raises(ValueError):
        submit(setup, report(version_code=129, attempt=value))


@pytest.mark.parametrize('code', ['SERVER_NO_REPLY', 'CONNECTION_RESET', 'CONNECTION_REFUSED', 'TLS_FAILED'])
def test_native_tcp_cause_keeps_authenticated_fixed_code(setup, code):
    value = attempt()
    value.update(mode='tcp', first_error=code)
    value['events'][0].update(stage='HANDSHAKE', transport='tcp', code=code, source='NONE', http_status=0)
    submit(setup, report(version_code=129, attempt=value))
    assert diagnostics.read(setup[3], setup[2], 1000)['report']['attempt'] == value


@pytest.mark.parametrize('actor', ['USER', 'SYSTEM', 'SERVICE', 'ACCESS', 'UNKNOWN'])
def test_termination_actor_is_optional_and_strict(setup, actor):
    value = attempt()
    value['events'][0].update(stage='TERMINATED', actor=actor)
    submit(setup, report(version_code=129, attempt=value))
    assert diagnostics.read(setup[3], setup[2], 1000)['report']['attempt'] == value


@pytest.mark.parametrize('stage,actor', [('ENGINE', 'USER'), ('TERMINATED', 'private-device'), ('TERMINATED', 1)])
def test_unknown_or_misplaced_actor_is_rejected(setup, stage, actor):
    value = attempt()
    value['events'][0].update(stage=stage, actor=actor)
    with pytest.raises(ValueError):
        submit(setup, report(version_code=129, attempt=value))


@pytest.mark.parametrize('field,value', [('id', '192.0.2.1'), ('mode', 'custom'),
    ('gateway', '192.0.2.1'), ('network', 'private-wifi-name'), ('first_error', 'arbitrary text'),
    ('started_at_ms', True), ('events', []), ('events', [attempt()['events'][0]]*9)])
def test_attempt_rejects_unbounded_or_private_fields(setup, field, value):
    entry = attempt()
    entry[field] = value
    with pytest.raises(ValueError):
        submit(setup, report(attempt=entry))
    assert not setup[3].exists()


@pytest.mark.parametrize('field,value', [('profile', 'private'), ('site', 'private.example'),
    ('code', 'DPI_BLOCKING'), ('duration_ms', 86400001), ('http_status', 999),
    ('rx_bytes', True), ('tx_bytes', -1), ('handshake_at_ms', 2**53)])
def test_attempt_events_are_strict_and_numeric(setup, field, value):
    entry = attempt()
    entry['events'][0][field] = value
    with pytest.raises(ValueError):
        submit(setup, report(attempt=entry))
    assert not setup[3].exists()


def test_authenticated_bounded_idempotent_and_private(setup):
    result = submit(setup, report())
    assert result == submit(setup, report())
    assert setup[3].stat().st_mode & 0o777 == 0o600
    assert diagnostics.read(setup[3], setup[2], 1000)['report']['metrics']['protocol_errors'] == 17
    with pytest.raises(RateLimited):
        submit(setup, report(report_id='c'*32))
    setup[4][0] += 60
    submit(setup, report(report_id='c'*32))
    with sqlite3.connect(setup[3]) as database:
        assert database.execute('SELECT count(*) FROM snapshots').fetchone()[0] == 1
    assert diagnostics.read(setup[3], setup[2], 1000+diagnostics.RETENTION+61) is None
    diagnostics.prune(setup[3],1000+diagnostics.RETENTION+61)
    with sqlite3.connect(setup[3]) as database:
        assert database.execute('SELECT count(*) FROM snapshots').fetchone()[0] == 0


@pytest.mark.parametrize('changes', [dict(consent=False), dict(schema=True), dict(version_code=-1),
    dict(metrics={'secret': 'no'}), dict(metrics={'protocol_errors': True}),
    dict(metrics={'session_tag': 'https://host/room'}), dict(metrics={'protocol_errors': 2**53}),
    dict(metrics={'state': 'arbitrary error text'}), dict(metrics={'dns': ['private.example']})])
def test_reject_unknown_or_unsafe_fields(setup, changes):
    with pytest.raises((ValueError, TypeError)):
        submit(setup, report(**changes))
    assert not setup[3].exists()


def test_binding_replay_revocation_and_unregistered(setup):
    access, device, _, path, _ = setup
    raw = report()
    request = dict(report=raw, proof=proof(access, device, 'diagnostics:'+hashlib.sha256(raw.encode()).hexdigest()))
    with pytest.raises(Rejected):
        diagnostics.request(access, path, dict(request, report=report(version_code=99)))
    diagnostics.request(access, path, request)
    with pytest.raises(Rejected):
        diagnostics.request(access, path, request)
    pending = proof(access, device, 'diagnostics:'+hashlib.sha256(raw.encode()).hexdigest())
    with access.db() as database:
        database.execute('UPDATE devices SET revoked=1 WHERE device=?', (device.reference,))
    with pytest.raises(Rejected):
        diagnostics.request(access, path, dict(report=raw, proof=pending))


def test_conflicting_id_duplicate_json_and_size(setup):
    submit(setup, report())
    with pytest.raises(Rejected):
        submit(setup, report(version_code=99))
    for raw in ('{"schema":1,"schema":1}', ' '*4097, '{}'):
        with pytest.raises(ValueError):
            diagnostics.validate(raw)


@pytest.mark.parametrize('platform', ['android', 'linux', 'windows'])
def test_same_contract_all_platforms(setup, platform):
    assert submit(setup, report(platform=platform))['schema'] == 1


def test_variable_request_duration_needs_completion_based_cooldown(setup):
    setup[4][0] = 1014
    submit(setup, report())
    setup[4][0] = 1060
    with pytest.raises(RateLimited):
        submit(setup, report(report_id='c'*32))
    setup[4][0] = 1075
    assert submit(setup, report(report_id='d'*32))['stored_at'] == 1075


@pytest.mark.parametrize('gateway', ['de-frankfurt-1', 'fi-helsinki-12'])
def test_an_attempt_at_a_server_of_the_signed_list_is_kept(setup, gateway):
    """SERVER-LIST-20261226: an identifier of the form is accepted beside the names known before, in the attempt and in its events."""
    value = attempt()
    value['gateway'] = gateway
    value['events'][0]['gateway'] = gateway
    submit(setup, report(version_code=129, attempt=value))
    assert diagnostics.read(setup[3], setup[2], 1000)['report']['attempt'] == value


@pytest.mark.parametrize('gateway', ['DE-frankfurt-1', 'de-frankfurt-0', 'de_frankfurt_1', 'de-frankfurt-1 '])
@pytest.mark.parametrize('where', ['attempt', 'event'])
def test_a_name_not_of_the_form_is_still_rejected(setup, gateway, where):
    value = attempt()
    (value if where == 'attempt' else value['events'][0])['gateway'] = gateway
    with pytest.raises(ValueError):
        submit(setup, report(version_code=129, attempt=value))
    assert not setup[3].exists()
