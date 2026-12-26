"""The process that talks to Telegram. The panel only reads and writes the database."""
import http.client
import json
import os
import re
import socket
import stat
import time
import urllib.error
import urllib.request
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from fc_control_plane.capture import operation

from .models import TelegramBot, TelegramChat, TelegramMessage
from .system_publisher import NoRedirect

GREETING = ('Здравствуйте! Это поддержка Tact VPN. Отвечает человек, обычно не сразу.\n\n'
            'Опишите, что случилось, на каком устройстве и в какой версии приложения. Если приложение уже подключалось, '
            'пришлите код поддержки (Support ID). Он есть в приложении: Настройки, раздел «Помощь». '
            'В прежних версиях, на телефоне и на компьютере, это раздел «О приложении / Диагностика».\n\n'
            'Не присылайте ссылки-приглашения, пароли и ключи. Картинки и голосовые бот пока не принимает, только текст.')
DAILY = 200  # Messages of one person that are kept in a day.
KEEP = timedelta(days=180)
QUIET = timedelta(minutes=10)  # One person causes one alert in this time.
KINDS = dict(photo='картинка', voice='голосовое', audio='звук', video='видео', video_note='видео', document='файл',
             sticker='стикер', animation='анимация', contact='контакт', location='место')


class Refused(Exception):
    pass


class NotSent(Exception):
    """Telegram certainly has not done it; delay is how long it asks to wait."""
    def __init__(self, delay=5):
        self.delay = delay


class Unknown(Exception):
    pass


def read_token(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, encoding='ascii') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
            raise ValueError('The token must be an owner-only regular file')
        token = stream.read(200).strip()
    if re.fullmatch('[0-9]{6,12}:[A-Za-z0-9_-]{30,60}', token) is None:
        raise ValueError('Invalid token')
    return token


class Api:
    """No exception carries the address of a request, as the token is a part of it."""
    def __init__(self, token, origin='https://api.telegram.org'):
        self.base = f'{origin}/bot{token}/'
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

    def call(self, method, arguments=None, wait=15):
        request = urllib.request.Request(self.base + method, json.dumps(arguments or {}).encode(),
                                         {'Content-Type': 'application/json'})
        try:
            with self.opener.open(request, timeout=wait) as response:
                raw = response.read(8_000_001)
        except urllib.error.HTTPError as failure:
            with failure:
                self.refuse(failure)
        except urllib.error.URLError as failure:
            if isinstance(failure.reason, (ConnectionRefusedError, socket.gaierror)):
                raise NotSent from None
            raise Unknown from None
        except (OSError, http.client.HTTPException):
            raise Unknown from None
        try:
            answer = json.loads(raw)
            if answer['ok'] is not True:
                raise ValueError
            return answer['result']
        except (ValueError, KeyError, TypeError):
            raise Unknown from None

    @staticmethod
    def refuse(failure):
        if failure.code == 429:
            try:
                delay = int(json.loads(failure.read(10_000))['parameters']['retry_after'])
            except (OSError, ValueError, KeyError, TypeError):
                delay = 30
            raise NotSent(min(max(delay, 1), 3600)) from None
        if 400 <= failure.code < 500:
            raise Refused(failure.code) from None
        raise Unknown from None


def clean(value, limit):
    value = value if type(value) is str else ''
    return value.replace('\0', '').encode('utf-8', 'replace').decode()[:limit]


def alert(chat, text, now):
    """Tells the operator, in the chats chosen in the panel. A message of the operator is no news."""
    if chat.alerts or chat.messages.filter(outgoing=False, created_at__gt=now - QUIET).exists():
        return
    name = (chat.name or 'Без имени') + (f' (@{chat.username})' if chat.username else '')
    note = f'Новое обращение в поддержку: {name}\n\n{text[:500]}{"…" if len(text) > 500 else ""}\n\nОтветить можно в панели, не здесь.'
    TelegramMessage.objects.bulk_create(TelegramMessage(chat=target, outgoing=True, automatic=True, text=note, status='queued')
                                        for target in TelegramChat.objects.filter(alerts=True))


def store(update):
    """Keeps one message. Runs together with the shift of the queue, so none is lost or doubled."""
    message = update.get('message')
    if type(message) is not dict or (message.get('chat') or {}).get('type') != 'private':
        return
    sender = message['chat']
    now = timezone.now()
    chat, created = TelegramChat.objects.get_or_create(chat=sender['id'], defaults=dict(changed_at=now))
    chat.name = clean(' '.join(filter(None, (sender.get('first_name'), sender.get('last_name')))), 160)
    chat.username = clean(sender.get('username'), 64)
    chat.changed_at = now
    if created:
        TelegramMessage.objects.create(chat=chat, outgoing=True, automatic=True, text=GREETING, status='queued')
    text = clean(message.get('text') or message.get('caption'), 4096)
    kind = next((name for field, name in KINDS.items() if field in message), None if text else 'сообщение без текста')
    if kind:
        text = f'[{kind}] {text}'.strip()
    recent = chat.messages.filter(outgoing=False, created_at__gt=now - timedelta(days=1)).count()
    if text != '/start' and recent < DAILY:
        alert(chat, text, now)
        TelegramMessage.objects.get_or_create(update=update['update_id'], defaults=dict(
            chat=chat, outgoing=False, text=text, status='received'))
    chat.save()


class Worker:
    def __init__(self, api, poll=5):
        self.api = api
        self.poll = poll
        self.resume_at = 0
        self.cleaned_at = None

    def start(self):
        """A message that was on its way when the process ended may have arrived."""
        username = clean(self.api.call('getMe').get('username'), 64)
        with operation():
            TelegramMessage.objects.filter(status='sending').update(status='unknown')
            TelegramBot.objects.update_or_create(pk=1, defaults=dict(username=username))

    def cycle(self):
        self.send()
        self.receive()
        self.clean()

    def receive(self):
        with operation():
            offset = TelegramBot.objects.get(pk=1).next_update
        updates = self.api.call('getUpdates', dict(offset=offset, limit=100, timeout=self.poll,
                                                   allowed_updates=['message']), wait=self.poll + 15)
        with operation():
            for update in sorted(updates, key=lambda item: item['update_id']):
                with transaction.atomic():
                    bot = TelegramBot.objects.select_for_update().get(pk=1)
                    if update['update_id'] < bot.next_update:
                        continue
                    store(update)
                    bot.next_update = update['update_id'] + 1
                    bot.save(update_fields=['next_update'])
            TelegramBot.objects.filter(pk=1).update(seen_at=timezone.now())

    def send(self, limit=20):
        for _ in range(limit):
            if time.monotonic() < self.resume_at:
                return
            with operation(), transaction.atomic():
                message = (TelegramMessage.objects.select_for_update(of=('self',)).select_related('chat')
                           .filter(status='queued').order_by('created_at').first())
                if message is None:
                    return
                message.status = 'sending'
                message.save(update_fields=['status'])
            try:
                self.api.call('sendMessage', dict(chat_id=message.chat.chat, text=message.text,
                                                  link_preview_options=dict(is_disabled=True)))
                status = 'sent'
            except Refused as failure:
                # Only these two are about the message; the others are about the bot itself.
                status = 'refused' if failure.args[0] in (400, 403) else 'queued'
                if status == 'queued':
                    self.resume_at = time.monotonic() + 30
            except NotSent as failure:
                status = 'queued'
                self.resume_at = time.monotonic() + failure.delay
            except Unknown:
                status = 'unknown'
            with operation():
                TelegramMessage.objects.filter(pk=message.pk).update(status=status)

    def clean(self):
        if self.cleaned_at is None or time.monotonic() - self.cleaned_at > 3600:
            with operation():
                old = timezone.now() - KEEP
                TelegramChat.objects.filter(changed_at__lt=old, alerts=False).delete()
                TelegramMessage.objects.filter(chat__alerts=True, created_at__lt=old).delete()  # Alerts quote others.
            self.cleaned_at = time.monotonic()
