"""One list of conversations: from the application and from Telegram. Reading marks nothing and sends nothing."""
from datetime import datetime, timezone as utc

from django.core.cache import cache
from django.urls import reverse

from . import objects, panel, support, telegram
from .models import DeviceLabel

LIMIT = 60


def short(text, length=90):
    text = ' '.join(text.split())
    return text if len(text) <= length else text[:length - 1].rstrip() + '…'


def from_application():
    labels = dict(DeviceLabel.objects.values_list('pseudonym', 'label'))
    rows = []
    for thread in support.invoke('inbox')[:LIMIT]:
        history = support.invoke('history', pseudonym=thread['pseudonym'])
        # Automatic subscription notes answer nobody, so they are not the last word.
        automatic = {job.get('message_id') for job in history.get('notifications', {}).get('jobs', [])}
        messages = [message for message in history['messages'] if message['id'] not in automatic]
        last = max(messages, key=lambda message: message['timestamp'], default=None)
        rows.append(dict(key=thread['pseudonym'], origin='app', name=labels.get(thread['pseudonym'], 'Устройство ' + thread['pseudonym'][:10]),
            href=reverse('console:support_history', args=[thread['pseudonym']]), text=short(last['text']) if last else 'Сообщений нет',
            at=datetime.fromtimestamp(last['timestamp'], utc.utc) if last else None,
            outgoing=bool(last and last['outgoing']), waiting=bool(last and not last['outgoing'])))
    return rows


def from_telegram(overview):
    rows = []
    for chat in overview['chats'][:LIMIT]:
        last = chat.messages.filter(automatic=False).order_by('-created_at').first()
        rows.append(dict(key=str(chat.pk), origin='telegram', name=chat.name or 'Без имени', username=chat.username,
            href=reverse('console:telegram_history', args=[chat.pk]), text=short(last.text) if last else 'Сообщений нет',
            at=last.created_at if last else chat.changed_at, outgoing=bool(last and last.outgoing), waiting=chat.waiting))
    return rows


def threads(user):
    """Everything this operator may read, newest first. A broken source is named, not shown as an empty list."""
    result = dict(rows=[], error=None, telegram=None)
    if not user.has_perm('console.view_support_messages'):
        return result
    result['telegram'] = telegram.overview()
    result['rows'] = from_telegram(result['telegram'])
    try:
        result['rows'] += from_application()
    except support.SupportUnavailable as failure:
        result['error'] = str(failure)
    oldest = datetime.min.replace(tzinfo=utc.utc)
    result['rows'].sort(key=lambda row: row['at'] or oldest, reverse=True)
    cache.set('threads:waiting', sum(row['waiting'] for row in result['rows']), 30)
    return result


def waiting(user):
    """The number in the menu, at most half a minute old."""
    if not user.has_perm('console.view_support_messages'):
        return 0
    value = cache.get('threads:waiting')
    return sum(row['waiting'] for row in threads(user)['rows']) if value is None else value


QUICK = [('Включить «Авто»', 'Откройте приложение и выберите режим «Авто»: оно само найдёт способ, который пропускает ваша сеть.'),
    ('Обновить приложение', 'Похоже, у вас старая версия. Обновите, пожалуйста, приложение и попробуйте подключиться ещё раз.'),
    ('Попросить Support ID', 'Пришлите, пожалуйста, Support ID: он есть в приложении в разделе «Поддержка».')]


def frame(request, now, *, key=None, pseudonym=None):
    """What stands around an open conversation: the list on the left and the device on the right."""
    result = threads(request.user)
    for row in result['rows']:
        row['open'] = row['key'] == key
    person = None
    if pseudonym:
        data = objects.production(now)
        person = next((row for row in panel.people(data, now) if row['pseudonym'] == pseudonym), None)
    return dict(threads=result['rows'], telegram=result['telegram'], worker_error=support.ERRORS.get(result['error']), person=person,
                quick=QUICK, tab='talks')
