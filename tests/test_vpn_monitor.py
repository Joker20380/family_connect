import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest

FOLDER = Path(__file__).resolve().parents[1]/'deploy/friends/monitoring'


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), FOLDER/(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


monitor, notify = load('vpn-monitor'), load('notify')
NOW = 1800000000
DAY = 86400


class Bench:
    """One gateway, replaceable checks and a phone that can be unreachable."""

    def __init__(self, tmp_path, **configuration):
        self.broken, self.messages, self.reachable, self.now, self.ends = {}, [], True, NOW, {}
        self.path = tmp_path/'state.json'
        self.configuration = dict(dict(schema=1, gateways=['nl-amsterdam-1'], programs={}, runtime=str(tmp_path)), **configuration)
        self.tools = {name: self.tool(name) for name in ('settings', 'saved', 'tcp', 'awg', 'network', 'command')}
        self.tools.update(certificate=lambda address: self.ends[address], catalog=lambda address: self.ends[address])

    def tool(self, name):
        def check(*arguments):
            if name in self.broken:
                raise monitor.Failed(self.broken[name])
            return 'profile'
        return check

    def cycle(self, minutes=5):
        result = monitor.cycle(self.configuration, self.path, tools=self.tools, deliver=self.deliver, now=self.now)
        self.now += minutes*60
        return result

    def deliver(self, heading, lines):
        if self.reachable:
            self.messages.append((heading, lines))
        return self.reachable

    @property
    def state(self):
        return json.loads(self.path.read_text())


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def test_everything_works_without_messages(bench):
    assert bench.cycle() and bench.cycle()
    assert bench.messages == []
    assert set(bench.state['checks']) == {'settings:nl-amsterdam-1', 'tcp:nl-amsterdam-1', 'awg:nl-amsterdam-1'}


def test_two_failures_send_one_alert_and_recovery_sends_one_more(bench):
    bench.broken['tcp'] = 'DATA_STALLED'
    bench.cycle()
    assert bench.messages == []  # one lost check is not an outage
    bench.cycle(), bench.cycle(), bench.cycle()
    assert bench.messages == [('VPN: есть проблема', ['Амстердам 1, TCP: соединение есть, но данные не доходят'])]
    bench.broken.clear()
    bench.cycle(), bench.cycle()
    assert bench.messages[1:] == [('VPN: снова работает', ['Амстердам 1, TCP: снова работает'])]


def test_silent_settings_server_does_not_hide_working_tunnels(bench):
    bench.broken['settings'] = 'SERVICE_UNAVAILABLE'
    bench.cycle(), bench.cycle()
    assert [line for heading, lines in bench.messages for line in lines] == [
        'Амстердам 1, выдача настроек: сервер настроек не отвечает или вернул ошибку']
    assert bench.state['checks']['tcp:nl-amsterdam-1']['ok'] and bench.state['checks']['awg:nl-amsterdam-1']['ok']
    bench.broken['saved'] = 'NO_SETTINGS'
    bench.cycle()
    assert bench.state['checks']['tcp:nl-amsterdam-1']['reason'] == 'NO_SETTINGS'


def test_offline_monitor_blames_nobody_and_keeps_the_last_state(bench):
    bench.cycle()
    before = bench.path.read_bytes()
    bench.broken.update(settings='SERVICE_UNAVAILABLE', tcp='NO_REPLY', awg='NO_REPLY', network='NO_REPLY')
    assert bench.cycle() is False and bench.cycle() is False
    assert bench.path.read_bytes() == before and bench.messages == []
    del bench.broken['network']  # this machine is online again and the VPN is still down
    bench.cycle(), bench.cycle()
    assert len(bench.messages) == 1 and len(bench.messages[0][1]) == 3


def test_undelivered_alert_and_recovery_are_repeated(bench):
    bench.broken['awg'], bench.reachable = 'NO_REPLY', False
    bench.cycle(), bench.cycle(), bench.cycle()
    assert bench.messages == []
    bench.reachable = True
    bench.cycle()
    assert bench.messages == [('VPN: есть проблема', ['Амстердам 1, AWG: нет ответа через VPN'])]
    bench.broken.clear()
    bench.reachable = False
    bench.cycle()
    bench.reachable = True
    bench.cycle(), bench.cycle()
    assert bench.messages[1:] == [('VPN: снова работает', ['Амстердам 1, AWG: снова работает'])]


def test_owner_is_announced_at_24_and_6_hours_and_at_the_end(tmp_path):
    bench = Bench(tmp_path, deadlines={'OWNER': '2027-01-20T08:00:00+00:00'})
    end = 1800432000
    for hours in (30, 23, 20, 12, 5, 3, 0, -1):
        bench.now = end - hours*3600
        bench.cycle()
    lines = [line for heading, lines in bench.messages for line in lines]
    assert lines == ['OWNER: осталось 23 ч., до 20.01.2027 08:00 UTC', 'OWNER: осталось 5 ч., до 20.01.2027 08:00 UTC',
                     'OWNER: срок закончился, до 20.01.2027 08:00 UTC']
    bench.configuration['deadlines'] = {'OWNER': '2027-01-21T08:00:00+00:00'}  # renewed: a new date starts afresh
    bench.now = end + 3600
    bench.cycle()
    assert bench.messages[-1][1] == ['OWNER: осталось 23 ч., до 21.01.2027 08:00 UTC'] and len(bench.state['warned']) == 1


def test_catalog_and_certificate_limits(tmp_path):
    bench = Bench(tmp_path, catalogs={'Linux': 'catalog'}, certificates={'сервера настроек': 'certificate'})
    bench.ends.update(catalog=NOW + 15*DAY, certificate=NOW + 100*DAY)
    bench.cycle()
    assert bench.messages == []
    bench.now = NOW + 2*DAY
    bench.cycle(), bench.cycle()
    assert bench.messages == [('VPN: скоро закончится срок', ['Каталог Linux: осталось 13 дн., до 30.01.2027 08:00 UTC'])]
    bench.now = NOW + 12*DAY + 60
    bench.cycle()
    assert 'осталось 2 дн.' in bench.messages[1][1][0]
    del bench.ends['certificate']
    bench.cycle(), bench.cycle()
    assert bench.messages[2] == ('VPN: есть проблема', ['Сертификат сервера настроек: не удалось прочитать срок'])


def test_attached_commands_cover_mesh_and_services(tmp_path):
    bench = Bench(tmp_path, commands={'mesh:nl-amsterdam-1': ['check']})
    bench.broken['command'] = 'COMMAND_FAILED'
    bench.cycle(), bench.cycle()
    assert bench.messages == [('VPN: есть проблема', ['Амстердам 1, MESH: проверка завершилась ошибкой'])]
    assert monitor.timed(monitor.check_command, ['true'])[0]
    assert monitor.timed(monitor.check_command, ['false'])[1] == 'COMMAND_FAILED'
    assert monitor.timed(monitor.check_command, ['/missing/program'])[1] == 'COMMAND_FAILED'


def test_unknown_error_is_a_failure_without_its_text(bench):
    def broken(*arguments):
        raise RuntimeError('PrivateKey = secret')
    bench.tools['awg'] = broken
    bench.cycle()
    assert bench.state['checks']['awg:nl-amsterdam-1']['reason'] == 'UNEXPECTED_RuntimeError'
    assert 'secret' not in bench.path.read_text()


@pytest.mark.parametrize('answers,reason', [
    (['ip=185.10.158.212\n', '87533'], ''),
    ([None], 'NO_REPLY'),
    (['ip=198.51.100.7\n'], 'WRONG_EXIT'),
    (['ip=185.10.158.2120\n'], 'WRONG_EXIT'),
    (['ip=185.10.158.212\n', None], 'DATA_STALLED'),
    (['ip=185.10.158.212\n', '16384'], 'DATA_STALLED'),
])
def test_traffic_needs_the_right_exit_and_more_than_64_kilobytes(monkeypatch, answers, reason):
    def run(arguments, *, timeout=20):
        answer = answers.pop(0)
        if answer is None:
            raise subprocess.CalledProcessError(28, 'curl')
        return answer
    monkeypatch.setattr(monitor, 'run', run)
    assert monitor.timed(monitor.traffic, [], [], '185.10.158.212')[1] == reason
    assert answers == []


def test_damaged_state_starts_afresh(bench):
    bench.path.write_text('{"checks": []')
    assert bench.cycle() and bench.state['checks']


def test_examples_and_units_match_the_code():
    example = json.loads((FOLDER/'vpn-monitor.example.json').read_text())
    assert set(example['gateways']) == set(monitor.SERVERS) and set(example['programs']) == {'xray', 'awg', 'amneziawg-go'}
    assert json.loads((FOLDER/'alerts.example.json').read_text())['channels'][0]['token'] == ''
    service, timer = ((FOLDER/('family-connect-vpn-monitor.' + kind)).read_text() for kind in ('service', 'timer'))
    assert 'OnCalendar=*:0/5' in timer and 'Type=oneshot' in service
    for name in ('StateDirectory', 'RuntimeDirectory'):
        assert name + '=family-connect-vpn-monitor' in service and name + 'Mode=0700' in service


def test_channels_are_tried_in_order_until_one_accepts():
    sent = []

    def send(address, headers, body):
        sent.append((address, headers, body))
        if 'telegram' in address:
            raise OSError('blocked')
    channels = [dict(type='telegram', token='123:AB_c-d', chat_id=42), dict(type='ntfy', topic='family', token='tk_x')]
    assert notify.deliver(channels, 'VPN', 'Текст', send=send) is None
    assert sent[0][0] == 'https://api.telegram.org/bot123:AB_c-d/sendMessage' and sent[0][2] == dict(chat_id=42, text='VPN\nТекст')
    assert sent[1] == ('https://ntfy.sh/', {'Authorization': 'Bearer tk_x'}, dict(topic='family', title='VPN', message='Текст', priority=4))
    assert notify.deliver(channels[:1], 'VPN', 'Текст', send=send) == ['1:OSError']


def test_message_fits_both_services_and_settings_are_checked():
    address, headers, body = notify.request(dict(type='ntfy', topic='family'), 'VPN', 'я'*9000)
    assert len(body['message'].encode()) <= 4096 and headers == {}
    for channel in (dict(type='telegram', token='', chat_id=1), dict(type='telegram', token='1:a/../b', chat_id=1),
                    dict(type='ntfy', topic='a/b'), dict(type='mail')):
        assert notify.deliver([channel], 'VPN', 'x', send=lambda *arguments: None) is not None


def test_only_https_and_no_redirects():
    class Connection:
        def __init__(self, host, port, timeout):
            pass

        def request(self, *arguments):
            pass

        def getresponse(self):
            return type('Response', (io.BytesIO,), dict(status=302))(b'')

        def close(self):
            pass
    with pytest.raises(ValueError, match='HTTPS_REQUIRED'):
        notify.post('http://ntfy.example/', {}, {}, connect=Connection)
    with pytest.raises(ValueError, match='HTTP_302'):
        notify.post('https://ntfy.example/', {}, {}, connect=Connection)


def test_shared_secret_file_is_refused_and_never_printed(tmp_path):
    path = tmp_path/'alerts.json'
    path.write_text('{"schema": 1, "channels": [{"type": "telegram", "token": "1:SECRET')
    path.chmod(0o644)
    command = [sys.executable, '-I', str(FOLDER/'notify.py'), '--config', str(path)]
    message = json.dumps(dict(title='a', text='b')).encode()
    result = subprocess.run(command, input=message, capture_output=True)
    assert result.returncode == 1 and b'CONFIGURATION_NOT_PRIVATE' in result.stderr
    path.chmod(0o600)
    result = subprocess.run(command, input=message, capture_output=True)
    assert result.returncode == 1 and b'SECRET' not in result.stderr + result.stdout
