import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import uuid
import time

import pytest

pytest.importorskip('gi')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import chat_daemon
from messenger.v2.local import LocalError


def bare_service():
    service = object.__new__(chat_daemon.ChatService)
    service.stopping = False
    service.support = None
    service.support_pending = False
    service.pending = 0
    service.clients = {}
    service.state = {'attached': False}
    service.owner = SimpleNamespace(local=None, revision=lambda: 0)
    service.idle_since = 0
    service.next_resume = 1000
    service.notifier = SimpleNamespace(withdraw=lambda _: None)
    return service


def request(service, operation, arguments, sender=':1.20', uid=None):
    value = dict(id=uuid.uuid4().hex, created=int(time.time()), operation=operation, arguments=arguments)
    replies = []
    connection = SimpleNamespace(call_sync=lambda *args: SimpleNamespace(unpack=lambda: (os.getuid() if uid is None else uid,)))
    parameters = SimpleNamespace(unpack=lambda: (json.dumps(value),))
    invocation = SimpleNamespace(return_value=lambda response: replies.append(json.loads(response.unpack()[0])))
    service.request(connection, sender, '/', 'ignored', 'Request', parameters, invocation)
    return replies[0]


def test_session_credentials_and_queue_bounds_checked_before_owner_access():
    service = bare_service()
    assert request(service, 'status', {}, uid=os.getuid() + 1)['error'] == 'invalid_input'
    service.pending = 8
    assert request(service, 'status', {})['error'] == 'busy'
    service.pending = 0
    assert request(service, 'execute', {'command': 'not-allowed'})['error'] == 'invalid_input'


def test_clients_have_independent_leases_and_departure_cannot_detach_replacement():
    service = bare_service()
    for index in range(4):
        assert request(service, 'heartbeat', dict(visible=True, peer='service'), sender=':1.' + str(index))['ok']
    assert request(service, 'heartbeat', dict(visible=False, peer=None), sender=':1.extra')['error'] == 'busy'
    assert request(service, 'heartbeat', dict(visible='yes', peer=None))['error'] == 'invalid_input'
    assert request(service, 'heartbeat', dict(visible=True, peer='https://untrusted/'))['error'] == 'invalid_input'
    assert request(service, 'detach', {}, sender=':1.0')['ok']
    assert ':1.0' not in service.clients and len(service.clients) == 3
    parameters = SimpleNamespace(unpack=lambda: (':1.1', ':1.1', ''))
    service.name_changed(None, None, None, None, None, parameters)
    assert set(service.clients) == {':1.2', ':1.3'}


def test_absent_or_locked_store_does_not_leave_idle_daemon_forever(monkeypatch):
    service = bare_service()
    service.loop = SimpleNamespace(quit=lambda: None)
    monkeypatch.setattr(chat_daemon.time, 'monotonic', lambda: 61)
    assert service.poll() is False and service.stopping
    service = bare_service()
    service.clients = {':1.2': (70, False, None)}
    assert service.poll() is True and service.idle_since == 61


def test_language_read_is_bounded_and_rejects_nonregular_files(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    monkeypatch.setenv('LANG', 'en_US.UTF-8')
    directory = tmp_path / 'family-connect'
    directory.mkdir()
    language = directory / 'ui-language'
    language.write_text('ru\n')
    assert chat_daemon.ChatService.russian() is True
    language.unlink()
    os.mkfifo(language)
    assert chat_daemon.ChatService.russian() is False
    language.unlink()
    language.symlink_to('/dev/zero')
    assert chat_daemon.ChatService.russian() is False


def test_notification_activation_launches_separate_fixed_gui_unit(monkeypatch):
    calls = []
    monkeypatch.setattr(chat_daemon, 'entry_command', lambda: ['/usr/bin/python3', '/bundle/clients/desktop/chat_daemon.py'])
    monkeypatch.setattr(chat_daemon, 'session_environment', lambda: ['--setenv=DISPLAY=:99'])
    monkeypatch.setattr(chat_daemon.subprocess, 'Popen', lambda command, **kwargs: calls.append((command, kwargs)))
    for invalid in (None, '../app', 'familyconnect://invite/' + '0' * 64):
        with pytest.raises(LocalError, match='invalid_input'):
            chat_daemon.open_window(invalid)
    assert not calls
    chat_daemon.open_window('service')
    command, options = calls[0]
    assert command[:4] == ['systemd-run', '--user', '--collect', '--quiet']
    assert command[4].startswith('--unit=family-connect-window-')
    assert command[-1] == 'familyconnect://chat/service'
    assert command[-2] == str(Path(chat_daemon.__file__).with_name('app.py'))
    assert options['start_new_session'] and not options.get('shell')


def test_the_window_has_one_size_that_only_a_low_monitor_lessens(monkeypatch):
    import app
    asked = []
    def window(*heights):
        """Knows its monitors only: another question, about the page, a chat or a message, is an error."""
        def monitor(index):
            asked.append(index)
            return SimpleNamespace(get_geometry=lambda: SimpleNamespace(height=heights[index]))
        monitors = SimpleNamespace(get_n_items=lambda: len(heights), get_item=monitor)
        return SimpleNamespace(window=SimpleNamespace(get_display=lambda: SimpleNamespace(get_monitors=lambda: monitors)))
    high = app.App.high.fget
    monkeypatch.setattr(app, 'zoom', lambda: 1.0)
    # The whole world needs 55 units more than a strip of it: a monitor without room for them gets the lower window.
    assert (app.WIDE, app.TALL, app.LOW, app.WORLD) == (380, 715, 660, 700)
    assert [high(window(*heights)) for heights in ((1080,), (775,), (768,), (760,), (759,), (720,), (719,), (480,), (300,), ())] == [
        715, 715, 708, 700, 660, 660, 659, 420, 360, 715]
    asked.clear()
    assert high(window(1080, 600, 1440)) == 540 and asked == [0, 1, 2]
    for scale, monitor, expected in ((1.25, 1080, 715), (1.5, 1080, 660), (2, 1080, 510), (2, 1440, 660), (2, 1600, 715), (2.5, 2160, 715)):
        monkeypatch.setattr(app, 'zoom', lambda: scale)
        assert high(window(monitor)) == expected
        assert expected * scale <= monitor - 60
    # Nothing in the program resizes the window: it has no edges to drag, and no part of it asks for another size.
    folder = Path(app.__file__).parent
    source = (folder / 'app.py').read_text()
    assert source.count('Adw.ApplicationWindow(') == source.count("title='Tact VPN',resizable=False)") == 1
    assert source.count('size.set_size_request(px(WIDE), px(self.high))') == 1
    for path in [folder / 'app.py', *folder.glob('chat_*.py'), *folder.glob('messenger_*.py')]:
        if not path.name.endswith('_check.py'):
            assert not any(word in path.read_text() for word in ('set_default_size', 'set_resizable', 'maximize(', 'fullscreen(')), path.name


def announcing_service(clients, revision=41):
    service = bare_service()
    service.owner = SimpleNamespace(local=object(), revision=lambda: revision, invoke=lambda operation: {})
    service.change_lock = chat_daemon.threading.Lock()
    service.announcing = service.notice_busy = service.notice_again = False
    service.clients = clients
    sent, snapshots = [], []
    service.connection = SimpleNamespace(emit_signal=lambda *arguments: sent.append(arguments))
    service.submit = lambda work, callback: snapshots.append(work) or True
    return service, sent, snapshots


def test_a_change_reaches_only_windows_with_a_lease_and_carries_only_a_number(monkeypatch):
    now = time.monotonic()
    service, sent, snapshots = announcing_service({':1.7': (now + 10, True, 'service'), ':1.8': (now - 1, True, None),
                                                   ':1.9': (now + 10, False, None)})
    timers = []
    monkeypatch.setattr(chat_daemon.GLib, 'timeout_add', lambda delay, callback: timers.append((delay, callback)))
    # Many changes of one exchange, from the thread that made them: one signal is asked for.
    for revision in range(30):
        service.changed(revision)
    assert len(timers) == 1 and timers[0][0] == chat_daemon.ANNOUNCE_DELAY and not sent
    assert timers[0][1]() is False
    assert [(name, path, interface, signal) for name, path, interface, signal, _ in sent] == [
        (name, chat_daemon.OBJECT_PATH, chat_daemon.BUS_NAME, 'Changed') for name in (':1.7', ':1.9')]
    assert all(value.get_type_string() == '(t)' and value.unpack() == (41,) for *_, value in sent)
    # A notification follows the change at once instead of at the next round.
    assert len(snapshots) == 1 and service.notice_busy
    service.changed(31)
    assert len(timers) == 2
    timers[1][1]()
    assert len(snapshots) == 1 and service.notice_again     # The running snapshot is followed by one more.


def test_a_stopping_service_announces_nothing(monkeypatch):
    service, sent, snapshots = announcing_service({':1.7': (time.monotonic() + 10, True, None)})
    timers = []
    monkeypatch.setattr(chat_daemon.GLib, 'timeout_add', lambda delay, callback: timers.append(callback))
    service.changed(1)
    service.stopping = True
    service.changed(2)
    assert len(timers) == 1 and timers[0]() is False and not sent and not snapshots


def test_the_heartbeat_tells_a_window_the_revision_to_have_drawn_and_the_generation_of_the_service():
    service = bare_service()
    service.owner = SimpleNamespace(local=None, revision=lambda: 17)
    reply = request(service, 'heartbeat', dict(visible=True, peer=None))
    assert reply['ok'] and reply['value'] == dict(attached=False, revision=17, generation=chat_daemon.GENERATION)
    assert service.state == {'attached': False}


def test_the_heartbeat_tells_a_window_how_the_radio_is(monkeypatch):
    from concurrent.futures import Future
    service = bare_service()
    service.network_busy = False
    service.online = lambda: True
    service.notify = lambda: None
    asked = []

    def tick(**arguments):
        asked.append(arguments)
        return dict(attached=True, running=False, pending=False, error=None, registration_error=None, route=None,
                    events_unavailable=False, radio='ready', revision=3, result=dict(detail='not for a window'))

    class AtOnce:
        def submit(self, work, **arguments):
            future = Future()
            future.set_result(work(**arguments))
            return future
    service.owner = SimpleNamespace(local=object(), revision=lambda: 3, tick=tick)
    service.network = AtOnce()
    waiting = []
    monkeypatch.setattr(chat_daemon.GLib, 'idle_add', lambda callback, *arguments: waiting.append((callback, arguments)))
    assert service.poll() is True and asked == [dict(online=True, visible=False, background=True)]
    for callback, arguments in waiting:
        callback(*arguments)
    reply = request(service, 'heartbeat', dict(visible=True, peer=None))
    assert reply['ok'] and reply['value']['radio'] == 'ready' and reply['value']['attached'] is True
    assert 'result' not in reply['value']
