import json
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse
from django.utils import timezone
import pytest

from apps.console import telegram_worker
from fc_control_plane.telegram_support import serve
from apps.console.models import AuditRecord, TelegramBot, TelegramChat, TelegramMessage

TOKEN = '1234567890:' + 'synthetic_' * 4


class Telegram(ThreadingHTTPServer):
    """An imitated Telegram: keeps updates until they are confirmed, as the real one does."""
    daemon_threads = True

    def __init__(self):
        super().__init__(('127.0.0.1', 0), Handler)
        self.updates, self.sent, self.failures = [], [], []

    def write(self, number, text='help', chat=501, **message):
        kind = message.pop('kind', 'private')
        self.updates.append(dict(update_id=number, message=dict(
            chat=dict(id=chat, type=kind, first_name='Анна', username='anna'), **(dict(text=text) if text else {}), **message)))


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        method = self.path.rsplit('/', 1)[1]
        assert self.path == f'/bot{TOKEN}/{method}'
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        code, result = 200, None
        if method == 'getMe':
            result = dict(username='fc_test_bot')
        elif method == 'getUpdates':
            self.server.updates = [item for item in self.server.updates if item['update_id'] >= body['offset']]
            result = self.server.updates
        elif self.server.failures:
            code = self.server.failures.pop(0)
            if code == 'lost':
                self.server.sent.append(body)
                self.connection.close()
                return
        else:
            self.server.sent.append(body)
            result = dict(message_id=len(self.server.sent))
        answer = dict(ok=code == 200, result=result)
        if code == 429:
            answer['parameters'] = dict(retry_after=7)
        raw = json.dumps(answer).encode()
        self.send_response(code)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture
def telegram():
    with Telegram() as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield server
        server.shutdown()
        thread.join(5)


def worker(telegram):
    result = telegram_worker.Worker(telegram_worker.Api(TOKEN, f'http://127.0.0.1:{telegram.server_port}'), poll=0)
    result.start()
    return result


@pytest.fixture
def client(console):
    client = Client()
    client.force_login(console)
    return client


def answer(client, chat, text, token=None):
    url = reverse('console:telegram_history', args=[chat.pk])
    token = token or client.get(url).context['token']
    return token, client.post(url + 'send/', dict(token=token, text=text))


def test_conversation(telegram, client):
    telegram.write(7, '/start')
    telegram.write(8, 'Не подключается <b>')
    bot = worker(telegram)
    bot.cycle()
    bot.cycle()
    assert [item['text'] for item in telegram.sent] == [telegram_worker.GREETING]
    chat = TelegramChat.objects.get()
    assert (chat.chat, chat.name, chat.username) == (501, 'Анна', 'anna')
    page = client.get(reverse('console:support_inbox')).content.decode()
    assert '@fc_test_bot' in page and 'работает' in page and 'ждёт ответа' in page
    page = client.get(reverse('console:telegram_history', args=[chat.pk])).content.decode()
    assert 'Не подключается &lt;b&gt;' in page and '<b>' not in page
    token, response = answer(client, chat, 'Обновите\r\nприложение')
    assert response.status_code == 302
    answer(client, chat, 'Обновите\nприложение', token)
    assert answer(client, chat, 'Другое', token)[1].status_code == 400
    bot.cycle()
    bot.cycle()
    assert [(item['chat_id'], item['text']) for item in telegram.sent[1:]] == [(501, 'Обновите\nприложение')]
    assert TelegramMessage.objects.get(text='Обновите\nприложение').status == 'sent'
    assert 'ждёт ответа' not in client.get(reverse('console:support_inbox')).content.decode()
    assert AuditRecord.objects.filter(action='telegram.queued').count() == 1
    assert 'приложение' not in str(AuditRecord.objects.values_list('details'))


def test_nothing_is_lost_or_doubled(telegram, console, monkeypatch):
    bot = worker(telegram)
    telegram.write(3, 'one')
    telegram.write(4, 'two')
    whole = telegram_worker.store

    def broken(update):
        whole(update)
        if update['update_id'] == 4:
            raise RuntimeError
    with monkeypatch.context() as patch:
        patch.setattr(telegram_worker, 'store', broken)
        with pytest.raises(RuntimeError):
            bot.receive()
    assert TelegramBot.objects.get().next_update == 4
    worker(telegram).receive()
    bot.receive()
    assert list(TelegramMessage.objects.filter(outgoing=False).values_list('text', flat=True)) == ['one', 'two']


@pytest.mark.parametrize('failure,status', [(403, 'refused'), (400, 'refused'), (429, 'queued'), (401, 'queued'),
                                            (500, 'unknown'), ('lost', 'unknown')])
def test_failures(telegram, client, failure, status):
    telegram.write(1)
    bot = worker(telegram)
    bot.cycle()
    bot.cycle()
    chat = TelegramChat.objects.get()
    answer(client, chat, 'reply')
    telegram.failures = [failure]
    bot.send()
    message = TelegramMessage.objects.get(text='reply')
    assert message.status == status
    before = len(telegram.sent)
    bot.send()
    assert len(telegram.sent) == before  # Never again by itself, and not before the time Telegram asked for.
    url = reverse('console:telegram_retry', args=[chat.pk, message.pk])
    if status == 'queued':
        assert client.post(url).status_code == 400
        bot.resume_at = 0
    else:
        assert client.post(url).status_code == 302
    bot.send()
    message.refresh_from_db()
    assert message.status == 'sent' and telegram.sent[-1]['text'] == 'reply'


def test_restart_does_not_repeat(telegram, client):
    telegram.write(1)
    worker(telegram).cycle()
    TelegramMessage.objects.update(status='sending')
    bot = worker(telegram)
    bot.send()
    assert not telegram.sent and set(TelegramMessage.objects.values_list('status', flat=True)) == {'unknown'}


def test_what_is_kept(telegram, console, monkeypatch):
    monkeypatch.setattr(telegram_worker, 'DAILY', 3)
    telegram.write(1, 'group', chat=-7, kind='group')
    telegram.write(2, None, photo=[{}], caption='экран\0')
    telegram.write(3, None, new_thing=1)
    for number in range(4, 9):
        telegram.write(number, str(number))
    bot = worker(telegram)
    bot.cycle()
    assert list(TelegramMessage.objects.filter(outgoing=False).values_list('text', flat=True)) == [
        '[картинка] экран', '[сообщение без текста]', '4']
    assert TelegramBot.objects.get().next_update == 9
    TelegramChat.objects.update(changed_at=timezone.now() - telegram_worker.KEEP - timedelta(days=1))
    bot.clean()
    assert TelegramChat.objects.exists()  # Once an hour is enough.
    bot.cleaned_at = None
    bot.clean()
    assert not TelegramChat.objects.exists() and not TelegramMessage.objects.exists()


def test_rights_and_form(telegram, client):
    telegram.write(1)
    worker(telegram).cycle()
    chat = TelegramChat.objects.get()
    assert answer(client, chat, ' ')[1].status_code == 400
    assert answer(client, chat, '😀' * 2049)[1].status_code == 400
    assert answer(client, chat, 'text', 'forged')[1].status_code == 400
    url = reverse('console:telegram_history', args=[chat.pk])
    assert Client().get(url).status_code == 302
    reader = get_user_model().objects.create_user('reader', password='synthetic', is_staff=True)
    other = Client()
    other.force_login(reader)
    assert other.get(url).status_code == 403
    reader.user_permissions.add(Permission.objects.get(codename='view_support_messages'))
    assert 'Ответить в Telegram' not in other.get(url).content.decode()
    assert other.post(url + 'send/', dict(text='x')).status_code == 403
    assert not TelegramMessage.objects.filter(outgoing=True, automatic=False).exists()


def test_silent_bot_is_shown(telegram, client):
    worker(telegram).cycle()
    TelegramBot.objects.update(seen_at=timezone.now() - timedelta(minutes=3))
    assert 'Бот не отвечает' in client.get(reverse('console:support_inbox')).content.decode()


def test_token(tmp_path, telegram):
    path = tmp_path / 'token'
    path.write_text(TOKEN + '\n')
    path.chmod(0o644)
    with pytest.raises(ValueError):
        telegram_worker.read_token(path)
    path.chmod(0o600)
    assert telegram_worker.read_token(path) == TOKEN
    telegram.shutdown()
    telegram.server_close()
    with pytest.raises(telegram_worker.NotSent) as failure:
        telegram_worker.Api(TOKEN, f'http://127.0.0.1:{telegram.server_port}').call('getMe')
    assert TOKEN not in repr(failure.getrepr(showlocals=False))


def test_service_survives_failures(telegram, console, tmp_path, monkeypatch):
    bot = telegram_worker.Worker(telegram_worker.Api(TOKEN, f'http://127.0.0.1:{telegram.server_port}'), poll=0)
    failures = [telegram_worker.Unknown(), OSError('gate'), telegram_worker.NotSent(0), telegram_worker.Refused(401), None, None]
    cycle, reports = bot.cycle, []

    class Stopped:
        def is_set(self):
            return not failures

        def wait(self, delay):
            pass

    def broken():
        failure = failures.pop(0)
        if failure:
            raise failure
        cycle()
    monkeypatch.setattr(bot, 'cycle', broken)
    serve(bot, tmp_path / 'alive', Stopped(), reports.append)
    assert reports == ['Telegram does not answer', 'The database is unavailable: OSError',
                       'Telegram is not reached or asks to wait', 'Telegram refuses the bot: 401', 'Works']
    assert (tmp_path / 'alive').exists() and TelegramBot.objects.get().seen_at


def test_alerts(telegram, client):
    telegram.write(1, 'mine', chat=900)
    bot = worker(telegram)
    bot.cycle()
    bot.cycle()
    mine = TelegramChat.objects.get()
    url = reverse('console:telegram_alerts', args=[mine.pk])
    assert Client().post(url, dict(alerts='on')).status_code == 302 and not TelegramChat.objects.filter(alerts=True).exists()
    assert client.post(url, dict(alerts='on')).status_code == 302
    telegram.sent.clear()
    telegram.write(2, '/start')
    telegram.write(3, 'x' * 600)
    telegram.write(4, 'again')
    telegram.write(5, 'my own', chat=900)
    bot.cycle()
    bot.cycle()
    [note] = [item['text'] for item in telegram.sent if item['chat_id'] == 900]
    assert 'Анна (@anna)' in note and 'x' * 500 + '…' in note and 'x' * 501 not in note
    TelegramMessage.objects.filter(outgoing=False).update(created_at=timezone.now() - telegram_worker.QUIET)
    telegram.write(6, 'later')
    bot.cycle()
    bot.cycle()
    assert 'later' in [item['text'] for item in telegram.sent if item['chat_id'] == 900][1]
    assert client.get(reverse('console:support_inbox')).content.decode().count('ждёт ответа') == 2
    old = timezone.now() - telegram_worker.KEEP - timedelta(days=1)
    TelegramChat.objects.update(changed_at=old)
    TelegramMessage.objects.update(created_at=old)
    bot.cleaned_at = None
    bot.clean()
    assert TelegramChat.objects.get() == mine and not TelegramMessage.objects.exists()
    client.post(url, dict(alerts='off'))
    telegram.write(7, 'quiet')
    bot.cycle()
    assert not TelegramMessage.objects.filter(chat=mine).exists()
