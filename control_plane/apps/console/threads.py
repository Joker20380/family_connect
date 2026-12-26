"""One list of conversations: from the application and from Telegram. Reading marks nothing and sends nothing."""
from datetime import datetime, timezone as utc

from django.core.cache import cache
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import objects, panel, support, telegram
from .models import AuditRecord, DeviceLabel
from .views import staff

LIMIT = 60
SETTLED = 'support.settled'


def short(text, length=90):
    text = ' '.join(text.split())
    return text if len(text) <= length else text[:length - 1].rstrip() + '…'


def settled():
    """The last message of every conversation which the operator marked as needing no answer."""
    return dict(AuditRecord.objects.filter(action=SETTLED).order_by('pk').values_list('target', 'details__message'))


def from_application():
    labels = dict(DeviceLabel.objects.values_list('pseudonym', 'label'))
    rows = []
    for thread in support.invoke('inbox')[:LIMIT]:
        history = support.invoke('history', pseudonym=thread['pseudonym'])
        # Automatic subscription notes answer nobody, so they are not the last word.
        automatic = {job.get('message_id') for job in history.get('notifications', {}).get('jobs', [])}
        order = lambda message: (message['id'] not in automatic, message['timestamp'])
        last = max(history['messages'], key=order, default=None)
        rows.append(dict(key=thread['pseudonym'], origin='app', name=labels.get(thread['pseudonym'], 'Устройство ' + thread['pseudonym'][:10]),
            href=reverse('console:support_history', args=[thread['pseudonym']]), text=short(last['text']) if last else 'Сообщений нет',
            at=datetime.fromtimestamp(last['timestamp'], utc.utc) if last else None,
            last=last and last['id'],
            automatic=bool(last and last['id'] in automatic), outgoing=bool(last and last['outgoing']), waiting=bool(last and not last['outgoing'])))
    return rows


def from_telegram(overview):
    rows = []
    for chat in overview['chats'][:LIMIT]:
        last = chat.messages.filter(automatic=False).order_by('-created_at').first()
        rows.append(dict(key=str(chat.pk), origin='telegram', name=chat.name or 'Без имени', username=chat.username,
            href=reverse('console:telegram_history', args=[chat.pk]), text=short(last.text) if last else 'Сообщений нет',
            at=last.created_at if last else chat.changed_at,
            last=last and str(last.pk), alerts=chat.alerts, outgoing=bool(last and last.outgoing), waiting=chat.waiting))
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
    done = settled()
    for row in result['rows']:
        row['waiting'] = row['waiting'] and done.get(row['key']) != row['last']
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
    ('Попросить Support ID', 'Пришлите, пожалуйста, код поддержки (Support ID). Он есть в приложении: Настройки, раздел «Помощь». '
                             'В прежних версиях, на телефоне и на компьютере, это раздел «О приложении / Диагностика».')]


def frame(request, now, *, key=None, pseudonym=None):
    """What stands around an open conversation: the list on the left and the device on the right."""
    result = threads(request.user)
    for row in result['rows']:
        row['open'] = row['key'] == key
    person = None
    if pseudonym:
        data = objects.production(now)
        person = next((row for row in panel.people(data, now) if row['pseudonym'] == pseudonym), None)
    current = next((row for row in result['rows'] if row['open']), None)
    return dict(threads=result['rows'], current=current, telegram=result['telegram'], worker_error=support.ERRORS.get(result['error']), person=person,
                quick=QUICK, tab='talks')


@staff('send_support_message')
@staff('view_support_messages')
@require_POST
def settle(request):
    """«Ответ не нужен» is a note of this panel: nobody else hears of it, and a newer message waits for an answer again."""
    row = next((row for row in threads(request.user)['rows'] if row['key'] == request.POST.get('key')), None)
    if row and row['waiting'] and row['last'] == request.POST.get('last'):
        AuditRecord.objects.create(actor=request.user, action=SETTLED, target=row['key'], details=dict(message=row['last']))
        cache.delete('threads:waiting')
    return redirect('console:support_inbox')
