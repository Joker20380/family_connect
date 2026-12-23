"""The configuration API: distinct answers, quiet logs and a quick answer for an unchanged device."""
import importlib.util
import json
import logging
from pathlib import Path
import sqlite3
import stat
import subprocess
import threading
from types import SimpleNamespace

import pytest

from control.friends import issued_configuration as issued
from control.friends import transport_policy as policy
from control.friends.access import Access, Busy, Rejected, Stale
from device_identity.device import DeviceIdentity
from test_configuration_reply_overlay import serving_handler
from test_subscription_http import payment, post, proof, started

HOSTS = {'192.0.2.1': 'gateway-ru', '192.0.2.2': 'nl-amsterdam-1', '192.0.2.3': 'nl-amsterdam-2'}


@pytest.fixture(params=['main', 'serving'])
def runtime(request, tmp_path, monkeypatch):
    """The handler in main and the one for the running server, which has a capture gate, answer alike."""
    if request.param == 'main':
        yield from started(tmp_path)
    else:
        yield from started(tmp_path, serving_handler(tmp_path / 'serving', monkeypatch))


@pytest.fixture
def service(runtime, monkeypatch):
    """The real handler over loopback HTTP; only the VPN server command is synthetic."""
    module = runtime.module
    monkeypatch.setattr(module, 'configuration_catalog', lambda country, device: ({'fixture': True}, '192.0.2.1'))
    state = SimpleNamespace(calls=[], address='10.0.0.2/32', failure=None, background=[], runtime=runtime, module=module)
    def run(command, *, input, capture_output, timeout):
        record = json.loads(input)
        state.calls.append(record)
        if state.failure == 'timeout':
            raise subprocess.TimeoutExpired(command, timeout)
        if state.failure is not None:
            return SimpleNamespace(returncode=state.failure, stdout=b'')
        return SimpleNamespace(returncode=0, stdout=json.dumps(dict(public_key=record['public_key'],
            transport='amneziawg-3.1', address=state.address)).encode())
    monkeypatch.setattr(module, 'subprocess', SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
    monkeypatch.setattr(module.issued, 'submit', state.background.append)
    state.issue = lambda index=0, country='ru': answer(post(runtime.server, '/friends/configuration/' + country,
                                                            proof(runtime, index=index, purpose=country)))
    state.confirm = lambda: [state.background.pop(0)() for _ in range(len(state.background))]
    state.file = module.ROOT / 'issued-configurations.sqlite'
    return state


def answer(response):
    return response[0], json.loads(response[1])


def enforce(service):
    path = service.module.ROOT / 'transport-enforcement.json'
    path.write_text(json.dumps(dict(schema=1, profile=policy.PROFILE, enabled=True, hosts=HOSTS)))
    path.chmod(0o600)


def rows(service):
    with sqlite3.connect(service.file) as database:
        return database.execute('SELECT * FROM issued').fetchall()


def test_unchanged_device_is_answered_without_the_vpn_server(service):
    first = service.issue()
    assert first[0] == 200 and first[1]['address'] == '10.0.0.2/32' and len(service.calls) == 1
    service.failure = 'timeout'
    assert service.issue() == first
    assert len(service.calls) == 1 and not service.background


def test_another_device_or_country_still_waits_for_its_own_registration(service, monkeypatch):
    service.issue()
    service.address = '10.0.0.3/32'
    assert service.issue(index=1)[1]['address'] == '10.0.0.3/32'
    monkeypatch.setattr(service.module, 'configuration_catalog', lambda country, device: ({'fixture': True}, '192.0.2.2'))
    service.address = '10.83.0.9/32'
    assert service.issue(country='nl')[1]['address'] == '10.83.0.9/32'
    assert len(service.calls) == 3 and len(rows(service)) == 3


def test_moved_node_and_changed_access_are_registered_first(service, monkeypatch):
    enforce(service)
    assert service.issue()[0] == 200
    assert service.calls[-1]['paid']['decisions'][0]['state'] == 'noncohort'
    (service.module.ROOT / 'transport-commands.json').write_text(json.dumps({node: [node] for node in policy.NODES}))
    (service.module.ROOT / 'transport-commands.json').chmod(0o600)
    from control.friends import transport_membership
    monkeypatch.setattr(transport_membership, 'subprocess', SimpleNamespace(run=lambda command, *, input, **ignored:
        SimpleNamespace(stdout=json.dumps(dict(schema=1, node=command[0], result='prepared', token=json.loads(input)['token'])).encode())))
    payment(service.runtime)
    assert service.issue()[0] == 200 and len(service.calls) == 2
    assert service.calls[-1]['paid']['decisions'][0]['state'] == 'active'
    assert service.issue()[0] == 200 and len(service.calls) == 2
    monkeypatch.setattr(service.module, 'configuration_catalog', lambda country, device: ({'fixture': True}, '192.0.2.2'))
    assert service.issue()[0] == 200 and len(service.calls) == 3


def test_expired_subscription_is_refused_in_spite_of_a_saved_issue(service, monkeypatch):
    test_moved_node_and_changed_access_are_registered_first(service, monkeypatch)
    service.runtime.now[0] += 3600
    assert service.issue() == (403, {'error': 'access-rejected'})
    assert len(service.calls) == 3


def test_revoked_device_never_receives_a_saved_issue(service):
    service.issue()
    ownership = proof(service.runtime, purpose='ru')
    service.runtime.access.revoke_device(service.runtime.devices[0].reference)
    assert answer(post(service.runtime.server, '/friends/configuration/ru', ownership)) == (403, {'error': 'access-rejected'})
    assert len(service.calls) == 1


def test_confirmation_runs_after_the_answer_and_adopts_the_new_address(service):
    service.issue()
    service.runtime.now[0] += issued.CONFIRM_SECONDS
    service.address = '10.0.0.7/32'
    for _ in range(3):
        assert service.issue()[1]['address'] == '10.0.0.2/32'
    assert len(service.calls) == 1 and len(service.background) == 1  # One confirmation for one device at a time.
    service.confirm()
    assert len(service.calls) == 2
    assert service.issue()[1]['address'] == '10.0.0.7/32'
    assert not service.background


def test_unreachable_server_keeps_the_saved_issue_but_a_refusal_removes_it(service, caplog):
    service.issue()
    service.runtime.now[0] += issued.CONFIRM_SECONDS
    service.failure = 'timeout'
    service.issue()
    service.confirm()
    assert len(rows(service)) == 1 and service.issue()[0] == 200
    service.failure = 1
    service.confirm()
    assert rows(service) == []
    assert service.issue() == (503, {'error': 'unavailable'})
    assert [record.getMessage().split(' duration')[0] for record in caplog.records] == [
        'configuration stage=confirmation error=Unreachable', 'configuration stage=confirmation error=Refused',
        'configuration stage=registration error=Refused code=REGISTRATION_FAILED']


def test_ssh_client_failure_is_not_a_refusal(service, monkeypatch):
    monkeypatch.setattr(service.module, 'configuration_catalog', lambda country, device: ({'fixture': True}, '192.0.2.2'))
    service.issue(country='nl')
    service.runtime.now[0] += issued.CONFIRM_SECONDS
    service.failure = 255
    assert service.issue(country='nl')[0] == 200
    service.confirm()
    assert len(rows(service)) == 1


def test_revocation_between_answer_and_confirmation_stops_the_registration(service):
    service.issue()
    service.runtime.now[0] += issued.CONFIRM_SECONDS
    service.issue()
    service.runtime.access.revoke_device(service.runtime.devices[0].reference)
    service.confirm()
    assert len(service.calls) == 1 and rows(service) == []


def test_day_without_confirmation_asks_the_server_first_and_removes_old_rows(service):
    service.issue()
    service.issue(index=1)
    service.runtime.now[0] += issued.RETENTION
    service.issue()
    assert len(service.calls) == 3
    assert [row[0] for row in rows(service)] == [service.runtime.devices[0].reference]


def test_saved_file_is_private_and_holds_no_keys(service):
    service.issue()
    assert stat.S_IMODE(service.file.stat().st_mode) == 0o600
    raw = service.file.read_bytes()
    for secret in (service.calls[0]['public_key'], service.calls[0]['tcp_id']):
        assert secret.encode() not in raw


@pytest.mark.parametrize('damage', ['garbage', 'directory', 'link'])
def test_unusable_saved_file_never_costs_the_configuration(service, damage, tmp_path):
    if damage == 'garbage':
        service.file.write_bytes(b'not a database' * 1000)
    elif damage == 'directory':
        service.file.mkdir()
    else:
        service.file.symlink_to(tmp_path / 'elsewhere')
    assert service.issue()[0] == 200 and service.issue()[0] == 200
    assert len(service.calls) == 2 and not (tmp_path / 'elsewhere').exists()


@pytest.mark.parametrize('error', [ValueError('BINDING_CONFLICT'), AssertionError(), KeyError('192.0.2.1'), OSError(5, 'private path')])
def test_internal_failure_is_503_and_the_log_names_only_stage_code_and_time(service, monkeypatch, caplog, error):
    def broken(*ignored):
        raise error
    monkeypatch.setattr(service.module, 'configuration_catalog', broken)
    assert service.issue() == (503, {'error': 'unavailable'})
    message, = [record.getMessage() for record in caplog.records]
    code = 'BINDING_CONFLICT' if isinstance(error, ValueError) else 'UNCLASSIFIED'
    assert message.startswith('configuration stage=catalog error=' + type(error).__name__ + ' code=' + code + ' duration_ms=')
    assert int(message.rsplit('=', 1)[1]) >= 0
    device = service.runtime.devices[0]
    for private in (device.reference, device.wireguard_public_key, '192.0.2.1', 'private path'):
        assert private not in message


@pytest.mark.parametrize('failure,code', [('timeout', 'REGISTRATION_TIMEOUT'), (1, 'REGISTRATION_FAILED')])
def test_unavailable_vpn_server_is_503_for_a_new_device(service, caplog, failure, code):
    service.failure = failure
    assert service.issue() == (503, {'error': 'unavailable'})
    assert 'stage=registration' in caplog.text and 'code=' + code in caplog.text
    assert rows(service) == []


def test_wrong_registration_reply_is_not_saved(service, caplog):
    service.module.subprocess.run = lambda *ignored, **also: SimpleNamespace(returncode=0, stdout=b'{"public_key":"other"}')
    assert service.issue()[0] == 503 and 'INVALID_REGISTRATION_REPLY' in caplog.text
    assert rows(service) == []


def test_invalid_request_is_400_and_only_configuration_repeats_differ_from_a_refusal(service):
    server, runtime = service.runtime.server, service.runtime
    assert answer(post(server, '/friends/configuration/ru', {})) == (400, {'error': 'invalid-request'})
    ownership = proof(runtime, purpose='ru')
    assert post(server, '/friends/configuration/ru', ownership)[0] == 200
    assert answer(post(server, '/friends/configuration/ru', ownership)) == (400, {'error': 'stale-proof'})
    assert answer(post(server, '/friends/configuration/nl', proof(runtime, purpose='ru'))) == (400, {'error': 'stale-proof'})
    late = proof(runtime, purpose='ru')
    runtime.now[0] += 100
    assert answer(post(server, '/friends/configuration/ru', late)) == (400, {'error': 'stale-proof'})
    assert answer(post(server, '/friends/device/subscription', proof(runtime, purpose='ru')))[0] == 403
    assert len(service.calls) == 1


def test_too_many_unanswered_challenges_are_a_temporary_answer(service):
    device, server = service.runtime.devices[0], service.runtime.server
    request = dict(public_identity=device.public_identity, wireguard_public_key=device.wireguard_public_key, purpose='ru', invitation='')
    assert [post(server, '/friends/challenge', request)[0] for _ in range(8)] == [200] * 8
    assert answer(post(server, '/friends/challenge', request)) == (429, {'error': 'busy'})
    service.runtime.access.revoke_device(device.reference)
    assert answer(post(server, '/friends/challenge', request)) == (403, {'error': 'access-rejected'})


def test_new_reasons_remain_refusals_for_every_existing_caller(tmp_path):
    assert issubclass(Stale, Rejected) and issubclass(Busy, Rejected)
    access = Access(tmp_path / 'test.db', clock=lambda: 1000)
    access.initialize()
    device = DeviceIdentity.generate()
    assert access.allowed(device.reference) is False
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, 'activate', access.invite())
    access.complete(device.prove_transport_key(challenge['challenge']), 'activate')
    assert access.allowed(device.reference) is True
    access.revoke_device(device.reference)
    assert access.allowed(device.reference) is False


def test_waiting_confirmations_are_limited(tmp_path):
    waiting = []
    store = issued.IssuedConfigurations(lambda: tmp_path / 'saved.sqlite', lambda: 1000, waiting.append)
    for number in range(issued.MAX_PENDING + 5):
        store.confirm('%032x' % number, 'ru', '192.0.2.1', None, None)
    assert len(waiting) == issued.MAX_PENDING


def test_default_worker_confirms_outside_the_request(tmp_path):
    record = dict(device='a' * 32, public_key='key', tcp_id='tcp')
    now, done, threads = [1000], threading.Event(), []
    store = issued.IssuedConfigurations(lambda: tmp_path / 'saved.sqlite', lambda: now[0])
    assert store.address('ru', 'host', record, lambda current: '10.0.0.2/32', None) == '10.0.0.2/32'
    now[0] += issued.CONFIRM_SECONDS
    def register(current):
        threads.append(threading.current_thread())
        done.set()
        return '10.0.0.2/32'
    assert store.address('ru', 'host', record, register, lambda: record) == '10.0.0.2/32'
    assert done.wait(5) and threads != [threading.current_thread()]


def test_service_unit_keeps_the_log():
    unit = (Path(__file__).resolve().parents[1] / 'deploy/friends/restricted/family-connect-friends-http-candidate.service').read_text()
    assert 'StandardError=journal' in unit and 'StandardError=null' not in unit
