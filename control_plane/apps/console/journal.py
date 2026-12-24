"""One log for people: access events, what happened to the servers, messages. Built from stored observations only."""
from datetime import timedelta
import json

from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from .analytics import cached, query
from .collector import ACTIVE_SOURCES
from .models import AuditRecord, DeviceLabel, SubscriptionEventObservation, SystemMessage
from .objects import SERVICE_LABELS
from .panel import NAMES, day_text, plural
from .threads import threads
from .views import staff

DAYS = 14
KINDS = {'': 'Всё', 'event': 'Доступ', 'observation': 'Серверы', 'message': 'Сообщения'}
ACCESS = {'payment': ('доступ продлён', 'ok'), 'grace': ('срок закончился, начался льготный период', 'warn'),
          'expire': ('срок закончился, доступ закрыт', 'bad'), 'revoke': ('доступ отозван', 'bad')}
ATTEMPTS = {'collection_failed': 'сбор правил доступа не удался', 'import_failed': 'правила доступа не удалось прочитать',
            'unavailable': 'источник правил доступа недоступен', 'not_installed': 'проверка правил доступа не установлена'}


def entry(at, kind, css, text, **values):
    return dict(dict(pseudonym=None, event_id=None, source=None, message=None, name=None), at=at, kind=kind, tag=KINDS[kind],
                css=css, text=text, **values)


def access(labels, pseudonym=None):
    events = SubscriptionEventObservation.objects.all()
    if pseudonym:
        events = events.filter(pseudonym=pseudonym)
    result = []
    for event in events.order_by('-occurred_at', '-pk')[:500]:
        text, css = ACCESS[event.details['event_type']]
        if event.details['event_type'] == 'payment' and event.details.get('previous_state') is None:
            text = 'доступ открыт'
        if event.details.get('new_state') == 'trial':
            text = 'начался пробный период'
        result.append(entry(event.occurred_at, 'event', css, text, pseudonym=event.pseudonym, event_id=event.event_id,
                            name=labels.get(event.pseudonym, 'Устройство ' + event.pseudonym[:10])))
    return result


def outages(now):
    """Runs of at least three failed outside checks. All servers at once usually means the computer of the panel."""
    runs = query('''
        WITH checks AS (
          SELECT source, observed_at, outcome = 'reachable' AS good,
            count(*) FILTER (WHERE outcome = 'reachable') OVER (PARTITION BY source ORDER BY observed_at) AS run
          FROM console_networkprobe WHERE scope = 'production' AND observed_at BETWEEN %(since)s AND %(now)s)
        SELECT source, min(observed_at) AS start, max(observed_at) AS finish FROM checks WHERE NOT good
        GROUP BY source, run HAVING count(*) >= 3 ORDER BY 2''', since=now - timedelta(days=DAYS), now=now)
    latest = {row['source']: row['at'] for row in query(
        'SELECT source, max(observed_at) AS at FROM console_networkprobe WHERE observed_at <= %(now)s GROUP BY source', now=now)}
    result, used = [], set()
    for index, run in enumerate(runs):
        if index in used:
            continue
        together = [other for other, item in enumerate(runs) if other not in used and abs((item['start'] - run['start']).total_seconds()) <= 150]
        minutes = plural(max(1, round((run['finish'] - run['start']).total_seconds() / 60)), 'минуту', 'минуты', 'минут')
        if {runs[other]['source'] for other in together} == set(ACTIVE_SOURCES):
            used.update(together)
            result.append(entry(run['start'], 'observation', 'warn',
                f'Панель не видела ни одного сервера {minutes}. Скорее всего, пропадал интернет на её компьютере'))
            continue
        used.add(index)
        ended = latest.get(run['source']) and latest[run['source']] > run['finish']
        result.append(entry(run['start'], 'observation', 'bad', source=run['source'], text=NAMES[run['source']] +
            (f' не отвечал {minutes}, потом заработал' if ended else f' не отвечает уже {minutes}')))
    return result


def services(now):
    """Every change of an observed process within the period."""
    rows = query('''
        SELECT source, observed_at, services, previous FROM (
          SELECT i.source, i.observed_at, s.services, lag(s.services) OVER (PARTITION BY i.source ORDER BY i.observed_at) AS previous
          FROM console_inventorysnapshot i JOIN console_serverobservation s ON s.snapshot_id = i.id
          WHERE i.scope = 'production' AND i.observed_at BETWEEN %(since)s AND %(now)s) samples
        WHERE previous IS NOT NULL AND services <> previous''', since=now - timedelta(days=DAYS), now=now)
    result = []
    for row in rows:
        if row['source'] not in ACTIVE_SOURCES:
            continue
        for unit, label in SERVICE_LABELS.items():
            before, after = (parse(row[name]).get(unit, 'unknown') for name in ('previous', 'services'))
            if before == after or 'unknown' in (before, after) or after in ('activating', 'deactivating'):
                continue
            good = after == 'active'
            result.append(entry(row['observed_at'], 'observation', 'ok' if good else 'bad', source=row['source'],
                text=f'{NAMES[row["source"]]}: {label.split(" · ")[0]} ' + ('снова работает' if good else 'остановлен')))
    return result


def parse(value):
    return json.loads(value) if isinstance(value, str) else value


def memory(now):
    """The moment memory or disk first passed 90 percent, once per server and Moscow day."""
    rows = query('''
        SELECT DISTINCT ON (source, day, name) source, name, observed_at FROM (
          SELECT i.source, i.observed_at, (i.observed_at AT TIME ZONE 'Europe/Moscow')::date AS day, m.name, m.value,
            lag(m.value) OVER (PARTITION BY i.source, m.name ORDER BY i.observed_at) AS previous
          FROM console_inventorysnapshot i JOIN console_serverobservation s ON s.snapshot_id = i.id
          CROSS JOIN LATERAL (VALUES ('память занята', s.memory_used_percent), ('диск занят', s.disk_used_percent)) AS m(name, value)
          WHERE i.scope = 'production' AND i.observed_at BETWEEN %(since)s AND %(now)s) samples
        WHERE value >= 90 AND previous < 90 ORDER BY source, day, name, observed_at''', since=now - timedelta(days=DAYS), now=now)
    return [entry(row['observed_at'], 'observation', 'warn', f'{NAMES[row["source"]]}: {row["name"]} больше чем на 90%', source=row['source'])
            for row in rows if row['source'] in ACTIVE_SOURCES]


def rules(now):
    """Changes of the result of reading the access rules back."""
    result = []
    for source in ACTIVE_SOURCES:
        previous = None
        rows = AuditRecord.objects.filter(action='transports.attempt', details__source=source, occurred_at__gte=now - timedelta(days=DAYS))
        for at, status in rows.order_by('pk').values_list('occurred_at', 'details__status'):
            if previous is not None and status != previous:
                good = status == 'ok'
                result.append(entry(at, 'observation', 'ok' if good else 'warn', source=source, text=f'{NAMES[source]}: ' +
                    ('правила доступа снова подтверждаются' if good else ATTEMPTS.get(status, 'неизвестный ответ о правилах доступа'))))
            previous = status
    return result


def announcements():
    words = {'published': ('Отправлено объявление', 'ok'), 'queued': ('Ждёт отправки объявление', 'warn'),
             'unknown': ('Неизвестно, вышло ли объявление', 'warn'), 'refused': ('Не принято объявление', 'bad')}
    return [entry(message.updated_at, 'message', words[message.status][1], f'{words[message.status][0]} «{message.title}»', message=message.pk)
            for message in SystemMessage.objects.exclude(status='draft').order_by('-updated_at')[:100]]


def collect(now, labels, *, system=False, threads=()):
    observed = cached('journal', 60, lambda: outages(now) + services(now) + memory(now) + rules(now))
    result = access(labels) + observed + (announcements() if system else [])
    result += [entry(thread['at'], 'message', 'warn' if thread['waiting'] else 'ok', thread['name'] + ': «' + thread['text'] + '»', href=thread['href'])
               for thread in threads if thread['at']]
    return sorted(result, key=lambda row: row['at'], reverse=True)


@staff('view_inventorysnapshot')
@require_safe
def index(request):
    now = timezone.now()
    labels = dict(DeviceLabel.objects.values_list('pseudonym', 'label'))
    kind = request.GET.get('kind') if request.GET.get('kind') in KINDS else ''
    search = request.GET.get('q', '').strip().casefold()[:128]
    messages = threads(request.user) if kind in ('', 'message') else dict(rows=[])
    rows = [row for row in collect(now, labels, system=request.user.has_perm('console.view_system_messages'), threads=messages['rows'])
            if (not kind or row['kind'] == kind)
            and (not search or search in ((row['name'] or '') + ' ' + row['text'] + ' ' + (row['pseudonym'] or '')).casefold())]
    page = Paginator(rows, 40).get_page(request.GET.get('page'))
    for row in page:
        row['day'] = day_text(row['at'], now)
    query_string = request.GET.copy()
    query_string.pop('page', None)
    return render(request, 'console/journal.html', dict(section='events', production_page=True, events=page, kinds=KINDS, kind=kind,
        query=request.GET.get('q', ''), querystring=query_string.urlencode()))
