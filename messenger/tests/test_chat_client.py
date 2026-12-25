import subprocess

import pytest

from messenger.v2.local import LocalError
from provisioning import chat_client


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    root = tmp_path / 'bundle'
    (root / 'provisioning').mkdir(parents=True)
    monkeypatch.setattr(chat_client, '__file__', str(root / 'provisioning/chat_client.py'))
    monkeypatch.delenv('APPIMAGE', raising=False)
    monkeypatch.delenv('APPDIR', raising=False)
    return root


def test_source_and_full_bundle_entry_are_fixed(bundle):
    assert chat_client.entry_command() == [chat_client.sys.executable, str(bundle / 'clients/desktop/chat_daemon.py')]
    (bundle / 'launcher.py').touch()
    assert chat_client.entry_command() == [chat_client.sys.executable, str(bundle / 'launcher.py')]


def test_appimage_service_reopens_original_image_not_transient_mount(bundle, monkeypatch, tmp_path):
    image = tmp_path / 'Family Connect.AppImage'
    image.touch()
    monkeypatch.setenv('APPIMAGE', str(image))
    monkeypatch.setenv('APPDIR', str(bundle))
    assert chat_client.entry_command() == [str(image)]
    monkeypatch.setenv('APPDIR', str(tmp_path / 'other-image'))
    assert chat_client.entry_command()[-1] == str(bundle / 'clients/desktop/chat_daemon.py')
    monkeypatch.setenv('APPDIR', str(bundle))
    image.unlink()
    assert chat_client.entry_command()[-1] == str(bundle / 'clients/desktop/chat_daemon.py')


def test_session_environment_forwards_paths_not_credentials(monkeypatch):
    monkeypatch.setenv('XDG_CONFIG_HOME', '/synthetic/config with spaces')
    monkeypatch.setenv('XDG_DATA_HOME', '/synthetic/data')
    monkeypatch.setenv('FC_PRIVATE_TOKEN', 'must-not-be-forwarded')
    monkeypatch.setenv('PYTHONPATH', '/untrusted/library')
    values = chat_client.session_environment()
    assert '--setenv=XDG_CONFIG_HOME=/synthetic/config with spaces' in values
    assert '--setenv=XDG_DATA_HOME=/synthetic/data' in values
    assert all('FC_PRIVATE_TOKEN' not in value and 'PYTHONPATH' not in value for value in values)


def test_start_is_user_session_fixed_dbus_unit_without_shell(bundle, monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, 'run', lambda command, **kwargs: calls.append((command, kwargs)))
    chat_client.start_service()
    command, options = calls[0]
    assert command[:5] == ['systemd-run', '--user', '--collect', '--quiet', '--unit=family-connect-chat']
    assert '--property=Type=dbus' in command
    assert '--property=BusName=com.familyconnect.Chat1' in command
    assert '--property=Restart=on-failure' in command
    assert '--property=StartLimitBurst=3' in command
    assert '--property=KillMode=control-group' in command
    assert '--property=UMask=0077' in command
    assert command[-3:] == [chat_client.sys.executable, str(bundle / 'clients/desktop/chat_daemon.py'), '--chat-service']
    assert options['timeout'] == 8 and not options.get('shell')


def test_start_failure_is_stable_and_never_uses_local_owner(monkeypatch):
    def unavailable(*args, **kwargs):
        raise OSError('private process failure')
    monkeypatch.setattr(subprocess, 'run', unavailable)
    with pytest.raises(LocalError, match='^service_unavailable$'):
        chat_client.start_service()


def test_client_close_does_not_restart_service_and_releases_connection(monkeypatch):
    client = chat_client.ChatClient(starter=lambda: pytest.fail('close restarted daemon'))
    calls = []
    class Connection:
        def close_sync(self, cancellable):
            calls.append('closed')
    client.connection = Connection()
    def request(operation, arguments, **kwargs):
        calls.append((operation, arguments, kwargs))
        raise LocalError('service_unavailable')
    monkeypatch.setattr(client, 'request', request)
    client.close()
    assert calls == [('detach', {}, {'start': False}), 'closed']
    assert client.closed


def test_only_a_well_formed_signal_of_an_open_client_reaches_the_listener():
    pytest.importorskip('gi')
    from gi.repository import GLib
    client = chat_client.ChatClient(starter=lambda: pytest.fail('a signal started the service'))
    heard = []
    client._signal(None, ':1.5', chat_client.OBJECT_PATH, chat_client.BUS_NAME, 'Changed', GLib.Variant('(t)', (7,)))
    client.listen(heard.append)
    client._signal(None, ':1.5', chat_client.OBJECT_PATH, chat_client.BUS_NAME, 'Changed', GLib.Variant('(t)', (8,)))
    for malformed in (GLib.Variant('(s)', ('8',)), GLib.Variant('(tt)', (8, 9)), GLib.Variant('()', ())):
        client._signal(None, ':1.5', chat_client.OBJECT_PATH, chat_client.BUS_NAME, 'Changed', malformed)
    assert heard == [8]
    client.closed = True
    client._signal(None, ':1.5', chat_client.OBJECT_PATH, chat_client.BUS_NAME, 'Changed', GLib.Variant('(t)', (9,)))
    assert heard == [8]


def scripted_client(replies):
    """A client whose service answers the heartbeat with ``replies`` in turn; returns it with what was asked and stopped."""
    calls, stopped = [], []
    client = chat_client.ChatClient(starter=lambda: pytest.fail('the scripted service is already there'),
                                    stopper=lambda: stopped.append(len(calls)))
    def request(operation, arguments, **kwargs):
        calls.append((operation, arguments))
        return replies.pop(0) if operation == 'heartbeat' else dict(address='aa' * 16)
    client.request = request
    return client, calls, stopped


def test_a_service_left_by_an_earlier_build_is_replaced_once_before_the_account_is_opened():
    current = dict(attached=False, revision=0, generation=chat_client.GENERATION)
    # The service before the change signal tells no generation at all.
    client, calls, stopped = scripted_client([dict(attached=False), current])
    assert client.open(create=False) == dict(address='aa' * 16)
    assert stopped == [1]
    assert calls == [('heartbeat', dict(visible=False, peer=None))] * 2 + [('open', dict(create=False))]


@pytest.mark.parametrize('generation', [chat_client.GENERATION, chat_client.GENERATION + 1])
def test_a_service_of_this_build_or_a_later_one_is_left_running(generation):
    client, calls, stopped = scripted_client([dict(attached=True, revision=5, generation=generation)])
    assert client.open(create=True) == dict(address='aa' * 16)
    assert not stopped and [operation for operation, _ in calls] == ['heartbeat', 'open']


@pytest.mark.parametrize('reply', [dict(attached=False), dict(attached=False, generation=chat_client.GENERATION - 1),
                                   dict(attached=False, generation=str(chat_client.GENERATION)), dict(generation=True), None])
def test_a_service_that_stays_older_is_not_used(reply):
    client, calls, stopped = scripted_client([reply, reply])
    with pytest.raises(LocalError, match='^service_unavailable$'):
        client.open(create=False)
    assert stopped == [1] and [operation for operation, _ in calls] == ['heartbeat', 'heartbeat']


def test_stop_is_the_fixed_user_unit_without_shell(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, 'run', lambda command, **kwargs: calls.append((command, kwargs)))
    chat_client.stop_service()
    command, options = calls[0]
    assert command == ['systemctl', '--user', 'stop', 'family-connect-chat.service']
    assert options['check'] and options['timeout'] == 50 and not options.get('shell')
    def unavailable(*args, **kwargs):
        raise subprocess.CalledProcessError(1, 'systemctl')
    monkeypatch.setattr(subprocess, 'run', unavailable)
    with pytest.raises(LocalError, match='^service_unavailable$'):
        chat_client.stop_service()
