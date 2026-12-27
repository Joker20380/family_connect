"""Plain words and drawings for the everyday screens. Reads stored observations and never decides access."""
from datetime import datetime, timedelta, timezone as utc
import math
from zoneinfo import ZoneInfo

from .analytics import ERROR_LABELS, FRESH, HANDSHAKE, NETWORK_LABELS, TRANSPORTS, query
from .collector import ACTIVE_SOURCES
from .models import MeasurementSnapshot, NetworkProbe
from .names import PLATFORMS, SERVERS as NAMES, city

MOSCOW = ZoneInfo('Europe/Moscow')
MONTHS = ('января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря')
WEEKDAYS = ('пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс')
SOON = 7
FAILURES = ('AUTH', 'READINESS', 'NETWORK', 'TIMEOUT', 'TRANSPORT', 'PERMISSION')
SUBSCRIPTIONS = {'active': ('Активна', 'ok'), 'trial': ('Пробный период', 'ok'), 'grace': ('Льготный период', 'warn'),
    'expired': ('Срок истёк', 'bad'), 'revoked': ('Отозвана', 'bad'), 'noncohort': ('Без срока', 'off'),
    'unknown': ('Нет данных', 'off')}


# Words

def plural(number, one, few, many):
    tail, pair = number % 10, number % 100
    word = one if tail == 1 and pair != 11 else few if 2 <= tail <= 4 and not 12 <= pair <= 14 else many
    return f'{number} {word}'


def date_text(value, now=None):
    value = value.astimezone(MOSCOW)
    current = (now or datetime.now(utc.utc)).astimezone(MOSCOW)
    return f'{value.day} {MONTHS[value.month - 1]}' + ('' if value.year == current.year else f' {value.year}')


def day_text(value, now=None):
    current = (now or datetime.now(utc.utc)).astimezone(MOSCOW)
    distance = (current.date() - value.astimezone(MOSCOW).date()).days
    return {0: 'сегодня', 1: 'вчера', 2: 'позавчера', -1: 'завтра'}.get(distance) or date_text(value, now)


def clock(value):
    return value.astimezone(MOSCOW).strftime('%H:%M')


def when(value, now=None):
    return f'{day_text(value, now)}, {clock(value)}'


def since(value, now=None):
    """«с 18:02» for today, «со вчера, 23:50», «с 24 декабря, 14:54»."""
    word = day_text(value, now)
    return 'с ' + clock(value) if word == 'сегодня' else f'{"со" if word == "вчера" else "с"} {word}, {clock(value)}'


def brief(value, now=None):
    """The shortest form for a narrow list: «22:28», «вчера», «22 декабря». Ten minutes ago is a time after midnight too."""
    word = day_text(value, now)
    recent = timedelta(0) <= (now or datetime.now(utc.utc)) - value < timedelta(hours=12)
    return clock(value) if word == 'сегодня' or recent else word


def ago(seconds):
    seconds = max(0, int(seconds))
    if seconds < 60:
        return plural(seconds, 'секунду', 'секунды', 'секунд') + ' назад'
    if seconds < 3600:
        return plural(seconds // 60, 'минуту', 'минуты', 'минут') + ' назад'
    if seconds < 86400:
        return plural(seconds // 3600, 'час', 'часа', 'часов') + ' назад'
    return plural(seconds // 86400, 'день', 'дня', 'дней') + ' назад'


def decimal(value, digits=1):
    text = f'{value:.{digits}f}'
    return (text.rstrip('0').rstrip('.') if '.' in text else text).replace('.', ',')


def size(value):
    for unit in ('Б', 'КБ', 'МБ', 'ГБ', 'ТБ'):
        if value < 1024 or unit == 'ТБ':
            return decimal(value, 0 if unit in ('Б', 'КБ') else 1) + ' ' + unit
        value /= 1024


def listing(names, limit=3):
    names = list(names)
    if len(names) > limit:
        return ', '.join(names[:limit]) + f' и ещё {len(names) - limit}'
    return ' и '.join(filter(None, (', '.join(names[:-1]), names[-1]))) if names else ''


def capital(text):
    return text[:1].upper() + text[1:]


def inside(text):
    """The same words in the middle of a sentence; «AWG остановлен» keeps its capitals."""
    return text[:1].lower() + text[1:] if text[1:2].islower() else text


# Drawings: paths of SVG elements, because the page allows no inline styles

def lit(share):
    """The lit part of a scale 200 units long. Even the smallest value shows its first mark."""
    return max(4, min(200, round(200 * share))) if share else 0


def ring(totals, devices=0):
    """Arcs of the wheel, one for each transport in use. The 64 sections of its circle are all devices,
    so the circle closes only when everybody is on line."""
    known = [row for row in totals if row['value']]
    total = sum(row['value'] for row in known)
    whole = 64 if total >= devices else min(63, max(len(known), round(64 * total / devices)))
    point = lambda index: f'{100 * math.sin(index * math.pi / 32):.2f} {-100 * math.cos(index * math.pi / 32):.2f}'
    start, passed, result = 0, 0, []
    for number, row in enumerate(known, 1):
        passed += row['value']
        # Every transport in use has a section of its own, however few people it serves.
        end = min(whole - len(known) + number, max(start + 1, round(whole * passed / total)))
        # One arc never spans more than half of the circle: a longer one would be ambiguous.
        stops = [index for index in (start, start + 32) if index < end] + [end]
        result.append(dict(key=row['key'], count=end - start, path='M' + 'A100 100 0 0 1 '.join(point(index) for index in stops)))
        start = end
    return result


def ceiling(value, tops=(2, 4, 6, 10, 20)):
    """The nearest round top of a scale whose middle is a round number too."""
    step = 10 ** math.floor(math.log10(max(value, 1)))
    return next(top * step for top in tops if top * step >= value)


def day_chart(history, now, current):
    """Half-hour columns of the last day on a board 20 lamps high. A missing half-hour stays empty and says so."""
    last = int(now.timestamp()) // 1800
    slots = {}
    for point in history['points']:
        slot = slots.setdefault(point['at'] // 1800, {})
        for key in ('awg', 'tcp', 'mesh'):
            if point.get(key) is not None:
                slot[key] = max(slot.get(key, 0), point[key])
    columns = [slots.get(last - 47 + index, {}) for index in range(48)]
    # With these tops one connection is a whole number of lamps, as long as there are no more than twenty.
    top = ceiling(max([sum(column.values()) for column in columns], default=1) or 1, (2, 4, 10, 20))
    paths = dict.fromkeys(('awg', 'tcp', 'mesh'), '')
    texts, board = [], ''
    for index, column in enumerate(columns):
        base, left = 200.0, f'{index * 20 + 2.2:.1f}'
        board += f'M{left} 0h15.6V200h-15.6Z' if column else ''
        for key in ('awg', 'tcp', 'mesh'):
            height = 200 * column.get(key, 0) / top
            if height:
                paths[key] += f'M{left} {base:g}V{base - height:g}h15.6V{base:g}Z'
                base -= height
        start = clock(datetime.fromtimestamp((last - 47 + index) * 1800, utc.utc))
        texts.append(f'В {start} ' + (f'{sum(column.values())}: ' + ', '.join(f'{key.upper()} {column[key]}' for key in paths if key in column)
                                     if column else 'данных нет'))
    known = [row for row in current['totals'] if row['value'] is not None]
    text = 'Сейчас данных нет' if not known else f'Сейчас {current["total"]}: ' + ', '.join(f'{row["name"]} {row["value"]}' for row in known)
    begins = [datetime.fromtimestamp((last - 47 + index) * 1800, utc.utc) for index in (0, 12, 24, 36)]
    return dict(paths=[dict(key=key, path=path) for key, path in paths.items()], board=board, texts=texts, text=text,
        marks=[when(begins[0], now)] + [clock(moment) for moment in begins[1:]],
        top=top, half=top // 2, empty=not any(columns))


# Devices

def contacts():
    """The latest AWG handshake of every device and the server that saw it."""
    result = {}
    for source in ACTIVE_SOURCES:
        sample = MeasurementSnapshot.objects.filter(source=source, awg_status='ok').order_by('-observed_at', '-pk').first()
        for entry in sample.devices if sample else []:
            if (entry['last_handshake'] or 0) > result.get(entry['pseudonym'], (0, ''))[0]:
                result[entry['pseudonym']] = entry['last_handshake'], source
    return result


def version_key(row):
    """Platform and a comparable version. The code of a build wins over its name."""
    profile, entry = row['technical']['profile'], row['inventory']
    platform = (row['metadata'].get('platform') or ('android' if profile else '')).casefold()
    code = profile.get('version_code') or (entry.version_code if entry else None)
    return platform, code


def newest_versions(rows):
    result = {}
    for row in rows:
        platform, code = version_key(row)
        if code and code > result.get(platform, (0, ''))[0]:
            result[platform] = code, row['technical']['profile'].get('app_version') or row['metadata'].get('app_version') or f'сборка {code}'
    return result


def device_view(row, now, seen, newest):
    """Everything the list and the card say about one device."""
    technical, state = row['technical'], row['state_key']
    profile, network, mobile, session = (technical[name] for name in ('profile', 'network', 'mobile', 'session'))
    handshake, source = seen.get(row['pseudonym'], (0, None))
    transport = 'AWG' if handshake and 0 <= now.timestamp() - handshake <= HANDSHAKE else None
    report = technical['observations'].get('session')
    if transport is None and report and report['age_seconds'] <= HANDSHAKE and session.get('state') == 'CONNECTED' and session.get('transport') in TRANSPORTS:
        transport, source = session['transport'], session.get('gateway')
    moments = [datetime.fromtimestamp(handshake, utc.utc)] if handshake else []
    if row['last_seen']:
        moments.append(row['last_seen'])
    last = max(moments, default=None)

    platform, code = version_key(row)
    version = profile.get('app_version') or row['metadata'].get('app_version') or (f'сборка {code}' if code else None)
    latest = newest.get(platform)
    old = bool(code and latest and code < latest[0])
    model = ' '.join(part for part in (profile.get('manufacturer'), profile.get('model')) if part)
    if profile.get('android_version'):
        model += f', Android\u00a0{profile["android_version"]}'
    model = model or PLATFORMS.get(platform, row['metadata'].get('platform') or '') or 'Модель неизвестна'

    entitled = (row['subscription'] or {}).get('entitlement_until')
    seconds = (entitled - now).total_seconds() if entitled else None
    days = None if seconds is None else max(0, math.ceil(seconds / 86400))
    rest = None if days is None or state in ('expired', 'revoked') else 'меньше суток' if 0 < seconds < 86400 else plural(days, 'день', 'дня', 'дней')
    soon = state in ('active', 'trial') and days is not None and days <= SOON

    error = technical['observations'].get('diagnostic', {}).get('values', {}).get('error')
    failed_at = technical['error_time']
    broken = (error in FAILURES and failed_at is not None and transport is None and failed_at > now - timedelta(days=3)
              and (not handshake or failed_at.timestamp() > handshake))
    waiting = [binding['server'] for binding in row['nodes'] if binding['server']['transport_fresh'] and not binding['server']['resting'] and not binding['fresh']]
    hint = advise(state, rest, soon, broken, error, old, version, latest, session.get('preference'), waiting)

    place = city((technical['geoip'] or {}).get('city'))
    mobile_name = mobile.get('registered_operator') or mobile.get('sim_operator')
    radio = {'LTE_4G': '4G', 'UNKNOWN': None}.get(mobile.get('radio'), mobile.get('radio'))
    net = [mobile_name or NETWORK_LABELS['CELLULAR'], radio] if network.get('kind') == 'CELLULAR' else [NETWORK_LABELS.get(network.get('kind'))]
    net = ', '.join(part for part in (*net, place) if part)
    label, css = SUBSCRIPTIONS[state]
    share = 1 if days is None else min(1, days / 30)
    return dict(row, name=row['label'], model=model, version=version, old=old, latest=latest[1] if latest else None,
        online=transport is not None, transport=transport, server=NAMES.get(source), hint=hint, soon=soon, days=days,
        sub=label, sub_css=css, last=last, rest=rest, rest_css='warn' if days is not None and days <= SOON else 'off', term_css='warn' if days is not None and days <= SOON else 'ok',
        until=date_text(entitled, now) if rest else {'noncohort': 'Без срока', 'unknown': 'Нет данных'}.get(state, 'Закрыт'),
        term=lit(share if state not in ('expired', 'revoked', 'unknown') else 0),
        net=net or None, error=None if error in (None, 'NONE') else ERROR_LABELS.get(error, 'Неизвестно'), error_at=failed_at,
        # A device whose own report exists but shows no failure had none within the last seven days.
        calm=error == 'NONE', reports=technical['status'] == 'available',
        rank=(4 if state in ('expired', 'revoked') else 0 if hint and hint['care'] else 1 if soon else 2 if transport else 3, row['label'].casefold()))


def advise(state, rest, soon, broken, error, old, version, latest, preference, waiting):
    """What is wrong and what a person can do about it. The first matching reason wins."""
    note = lambda title, text, css='warn', care=True: dict(title=title, text=text, css=css, care=care)
    if state == 'revoked':
        return note('Доступ отозван', 'Устройство больше не подключится. Вернуть его можно только новым приглашением.', 'bad')
    if state == 'expired':
        return note('Доступ закрыт', 'Срок подписки закончился, устройство не подключится.', 'bad')
    if broken:
        if error == 'PERMISSION':
            return note('Не подключается', 'Телефон не дал приложению разрешение на VPN. Попросите открыть приложение и согласиться на запрос системы.')
        if error == 'AUTH':
            return note('Не подключается', 'Сервер не принял устройство. Сверьте срок доступа и правила на странице «Серверы».')
        if error == 'NETWORK':
            return note('Не подключается', 'У устройства пропадала сеть. Попросите проверить, открываются ли сайты без VPN.')
        steps = [] if preference in (None, 'AUTO') else ['включить режим «Авто»']
        if old:
            steps.append(f'обновить приложение: стоит {version}, а есть {latest[1]}')
        return note('Не подключается', 'Посоветуйте ' + ' и '.join(steps) + '.' if steps else
            'Сервер не ответил или сеть не пропускает VPN. Попросите попробовать другую сеть и прислать журнал.')
    if state == 'grace':
        return note('Оплаченный срок закончился', f'Льготный период ещё {rest}, потом доступ закроется.' if rest else 'Льготный период подходит к концу.')
    if waiting:
        return note('Правила доступа ещё не применены', 'Ждём подтверждения: ' + listing(NAMES[server['source']] for server in waiting) +
            '. Обычно это занимает пару минут.')
    if soon:
        return note('Доступ скоро закончится', f'Осталось {rest}. Можно напомнить сообщением.', care=False)
    return None


CHIPS = {'all': 'Все', 'now': 'Сейчас на связи', 'care': 'Нужно внимание', 'soon': 'Доступ кончается', 'closed': 'Срок истёк', 'old': 'Старая версия'}
CHECKS = {'all': lambda row: True, 'now': lambda row: row['online'], 'care': lambda row: bool(row['hint'] and row['hint']['care']),
    'soon': lambda row: row['soon'] or row['state_key'] == 'grace', 'closed': lambda row: row['state_key'] == 'expired', 'old': lambda row: row['old']}


def people(data, now):
    seen, newest = contacts(), newest_versions(data['devices'])
    return sorted((device_view(row, now, seen, newest) for row in data['devices']), key=lambda row: row['rank'])


def week_traffic(pseudonym, now):
    """AWG bytes of one device by Moscow day; a day without measurements is None."""
    today = now.astimezone(MOSCOW).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = {row['day']: row['bytes'] for row in query('''
        WITH samples AS (
          SELECT m.source, m.observed_at, d->>'epoch' AS epoch, (d->>'rx')::numeric + (d->>'tx')::numeric AS bytes
          FROM console_measurementsnapshot m, jsonb_array_elements(m.devices) d
          WHERE m.observed_at BETWEEN %(since)s AND %(now)s AND m.awg_status = 'ok'
            AND extract(minute FROM m.observed_at)::int %% 10 = 0 AND d->>'pseudonym' = %(pseudonym)s),
        steps AS (
          SELECT observed_at, epoch = lag(epoch) OVER w AS same, bytes - lag(bytes) OVER w AS bytes
          FROM samples WINDOW w AS (PARTITION BY source ORDER BY observed_at))
        SELECT (observed_at AT TIME ZONE 'Europe/Moscow')::date AS day, sum(bytes) FILTER (WHERE same AND bytes > 0) AS bytes
        FROM steps GROUP BY 1''', since=today - timedelta(days=6), now=now, pseudonym=pseudonym)}
    days = [(today - timedelta(days=distance)).date() for distance in range(6, -1, -1)]
    values = [None if day not in rows else int(rows[day] or 0) for day in days]
    top = max([value for value in values if value], default=0)
    return dict(total=size(sum(value or 0 for value in values)) if any(value is not None for value in values) else None,
        days=[dict(name=WEEKDAYS[day.weekday()], value=value, text='нет данных' if value is None else size(value)) for day, value in zip(days, values)],
        path=''.join(f'M{index * 40 + 8.8:.1f} 96V{96 - max(4, 88 * value / top):.1f}h22.4V96Z' for index, value in enumerate(values) if value))


# Servers

METERS = {'Память': 'Память почти заполнена', 'Диск': 'Диск почти заполнен', 'Процессор': 'Процессор перегружен'}


def server_view(row, node, probe, now):
    """One server in words: production state joined with its live counters and the outside check."""
    load = node['load']
    meters = [dict(name=item['name'], value=item['value'], text='нет данных' if item['value'] is None else f'{item["value"]:.0f}%',
        css='warn' if item['value'] is not None and item['value'] >= 90 else '',
        width=lit((item['value'] or 0) / 100)) for item in (load['meters'] if load else [])]
    down = [service['name'].split(' · ')[0] for service in row['services']
            if service['state'] in ('failed', 'inactive', 'deactivating') and not service['resting']]
    hot = next((item for item in meters if item['css'] == 'warn'), None)
    silent = bool(probe) and all(outcome != 'reachable' for outcome in probe)
    note = ''
    if row['snapshot'] is None:
        css, state = 'off', 'Данных ещё нет'
    elif down:
        css, state = 'bad', listing(down) + (': остановлены' if len(down) > 1 else ' остановлен')
        note = 'Этим способом к серверу сейчас не подключиться. Службу нужно запустить на сервере.'
    elif silent:
        css, state, note = 'bad', 'Не отвечает', 'Последние проверки подряд не дождались ответа.'
    elif row['state'] in ('stale', 'clock_skew'):
        css, state = 'warn', 'Данные устарели'
    elif hot:
        css, state = 'warn', METERS[hot['name']]
        note = f'{"Загружен на" if hot["name"] == "Процессор" else "Занято"} {hot["text"]}'
    elif row['state'] == 'degraded':
        css, state, note = 'warn', 'Не все службы работают', 'Откройте сервер, чтобы увидеть, какая именно.'
    elif row['transport_fresh'] and row['pending_count']:
        css, state = 'warn', 'Правила доступа ждут сверки'
        note = 'Ещё не подтверждены для ' + plural(row['pending_count'], 'устройства', 'устройств', 'устройств') + '. Обычно это занимает пару минут.'
    elif row['issue']:
        css, state, note = 'warn', 'Правила доступа не подтверждены', 'Новые оплаты и отзывы могут примениться с задержкой.'
    else:
        css, state = 'ok', 'Работает'
    foot = []
    if load and load['rx'] is not None:
        foot.append(f'Приём {size(load["rx"])}/с, отдача {size(load["tx"])}/с.')
    uptime = row['snapshot'].server.uptime_seconds if row['snapshot'] else None
    if load and uptime is not None:
        foot.append('Работает ' + (plural(uptime // 86400, 'день', 'дня', 'дней') if uptime >= 86400 else
                                   plural(uptime // 3600, 'час', 'часа', 'часов')) + ' без перезапуска.')
    if not load and row['snapshot']:
        foot.append(f'Последние данные {when(row["snapshot"].observed_at, now)}.')
    words = {'active': ('работает', 'ok'), 'activating': ('запускается', 'warn'), 'deactivating': ('останавливается', 'warn'),
             'inactive': ('остановлен', 'bad'), 'failed': ('ошибка службы', 'bad'), 'not_found': ('не установлен', 'off')}
    services = [dict(name=service['name'].split(' · ')[0], text=text, css=mark) for service in row['services']
                for text, mark in [('не используется', 'off') if service['resting'] else words.get(service['state'], ('нет данных', 'off'))]]
    transport = row['transport']
    if row['resting']:
        rules = 'не используются', 'off'
    elif row['transport_fresh'] and not row['pending_count']:
        rules = 'применены в ' + clock(transport.observed_at), 'ok'
    elif row['transport_fresh']:
        rules = 'ждут сверки: ' + str(row['pending_count']), 'warn'
    elif row['attempt'] and row['attempt'].details.get('status') == 'not_installed':
        rules = 'проверка не установлена', 'off'
    else:
        rules = 'нет подтверждения', 'warn' if row['attempt'] else 'off'
    services.append(dict(name='Правила доступа', text=rules[0], css=rules[1]))
    speed = load['rx'] + load['tx'] if load and load['rx'] is not None else None
    return dict(row, name=NAMES[row['source']], total=node['total'], counts=node['counts'], css=css, status=state, note=note, hot=hot, meters=meters, speed=speed,
        foot=' '.join(foot), services_view=services, answers=css in ('ok', 'warn') and row['state'] not in ('stale', 'clock_skew'))


def recent_probes(now):
    """Outcomes of the last three outside checks of every server, newest first."""
    result = {}
    for source in ACTIVE_SOURCES:
        rows = NetworkProbe.objects.filter(source=source, scope='production', observed_at__gte=now - timedelta(minutes=10),
            observed_at__lte=now + timedelta(seconds=15)).order_by('-observed_at').values_list('outcome', flat=True)[:3]
        result[source] = list(rows) if len(rows) > 1 else []
    return result


def servers_now(data, live, now):
    probes, nodes = recent_probes(now), {node['source']: node for node in live['nodes']}
    return [server_view(row, nodes[row['source']], probes[row['source']], now) for row in data['servers']]


METRICS = {'cpu': 'Процессор', 'memory': 'Память', 'speed': 'Скорость', 'delay': 'Задержка'}


def server_history(now):
    """Quarter-hour memory and delay of the last day, half-hour answers to the outside check."""
    since = now - timedelta(days=1)
    memory = query('''
        SELECT i.source, floor(extract(epoch FROM i.observed_at) / 900)::bigint * 900 AS bucket, avg(s.memory_used_percent) AS value
        FROM console_inventorysnapshot i JOIN console_serverobservation s ON s.snapshot_id = i.id
        WHERE i.scope = 'production' AND i.observed_at BETWEEN %(since)s AND %(now)s AND s.memory_used_percent IS NOT NULL
        GROUP BY 1, 2 ORDER BY 2''', since=since, now=now)
    probes = query('''
        SELECT source, floor(extract(epoch FROM observed_at) / 900)::bigint * 900 AS bucket, count(*) AS total,
          count(*) FILTER (WHERE outcome = 'reachable') AS good,
          percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms) FILTER (WHERE outcome = 'reachable') AS delay
        FROM console_networkprobe WHERE scope = 'production' AND observed_at BETWEEN %(since)s AND %(now)s
        GROUP BY 1, 2 ORDER BY 2''', since=since, now=now)
    result = {source: dict(memory=[], delay=[], slots={}) for source in NAMES}
    for row in memory:
        result[row['source']]['memory'].append((row['bucket'], float(row['value'])))
    for row in probes:
        if row['delay'] is not None:
            result[row['source']]['delay'].append((row['bucket'], float(row['delay'])))
        slot = result[row['source']]['slots'].setdefault(row['bucket'] // 1800, [0, 0])
        slot[0] += row['total']
        slot[1] += row['good']
    return result


def line(points, now, top, text):
    """A line over the last day, 320 by 130 units. A pause longer than half an hour breaks it."""
    start = int(now.timestamp()) - 86400
    place = lambda at, value: f'{max(0, min(320, (at + 450 - start) / 270)):.1f} {130 - 128 * min(1, value / top):.1f}'
    path, areas, run = '', '', []
    for index, (at, value) in enumerate(points):
        run.append((at, value))
        if index + 1 == len(points) or points[index + 1][0] - at > 1800:
            joined = 'L'.join(place(*item) for item in run)
            path += 'M' + joined + ('h.1' if len(run) == 1 else '')
            areas += f'M{place(run[0][0], 0)}L{joined}L{place(run[-1][0], 0)}Z'
            run = []
    return dict(line=path, area=areas, points=[[round(max(0, min(320, (at + 450 - start) / 270)), 1),
        text(value), f'в {clock(datetime.fromtimestamp(at, utc.utc))}'] for at, value in points])


def server_charts(servers, history, graphs, metric, now):
    """The chosen metric of every server on one common scale, and the strip of answers."""
    series = {}
    for server in servers:
        source = server['source']
        if metric in ('cpu', 'speed'):
            graph = graphs[0 if metric == 'cpu' else 1]
            series[source] = [(point['at'], point[f'{metric}:{source}']) for point in graph['points'] if point.get(f'{metric}:{source}') is not None]
        else:
            series[source] = history[source][metric]
    peak = max([value for points in series.values() for _, value in points], default=0)
    megabyte = 1048576
    if metric in ('cpu', 'memory'):
        top, text = 100, lambda value: f'{value:.0f}%'
    elif metric == 'speed':
        top, text = ceiling(max(1, peak / megabyte)) * megabyte, lambda value: size(value) + '/с'
    else:
        top, text = ceiling(max(10, peak)), lambda value: f'{value:.0f} мс'
    last = int(now.timestamp()) // 1800
    for server in servers:
        points = series[server['source']]
        chart = line(points, now, top, text)
        # The same number as on the scales below; a point of the line is an average of several minutes.
        latest = server['speed'] if metric == 'speed' else next((item['value'] for item in server['meters'] if item['name'] == METRICS[metric]), None)
        if latest is None and points and now.timestamp() - points[-1][0] < 1800:
            latest = points[-1][1]
        chart.update(id='line-' + server['source'], now='нет данных' if latest is None else text(latest), at='' if latest is None else 'сейчас', empty=not points)
        slots = history[server['source']]['slots']
        good, bad, total, answered = '', '', 0, 0
        for index in range(48):
            slot = slots.get(last - 47 + index)
            if slot:
                total, answered = total + slot[0], answered + slot[1]
                mark = f'M{index * 6} 0h3V20h-3Z'
                good, bad = (good + mark, bad) if slot[1] >= .9 * slot[0] else (good, bad + mark)
        rest = ''.join(f'M{index * 6} 0h3V20h-3Z' for index in range(48) if last - 47 + index not in slots)
        share = 100 * answered / total if total else None
        server.update(chart=chart, up=None if share is None else ('100%' if answered == total else decimal(min(99.9, share)) + '%'), good=good, bad=bad, rest=rest)
    return 'шкала до ' + text(top)


def freshness(now, observed):
    """The line of the top bar: how old the newest data of the three servers is."""
    known = [value for value in observed if value is not None]
    if not known:
        return dict(css='off', text='Данных ещё нет')
    ages = [(now - value).total_seconds() for value in known]
    if min(ages) > FRESH:
        return dict(css='bad', text='Данные устарели, последние ' + ago(min(ages)))
    if len(known) < len(observed) or max(ages) > FRESH:
        return dict(css='warn', text='Часть данных устарела')
    return dict(css='ok', text='Данные свежие, ' + ago(min(ages)))


# The list of things to do

def todo(rows, servers, waiting, data, now):
    items = []
    add = lambda icon, what, note, act, name, **params: items.append(dict(icon=icon, what=what, note=note, act=act, url=(name, params)))
    for thread in waiting[:2]:
        add('message', thread['name'] + ' ждёт ответа', f'«{thread["text"]}», {ago((now - thread["at"]).total_seconds())}', 'Ответить', 'thread', href=thread['href'])
    if len(waiting) > 2:
        add('message', f'Ждут ответа: ещё {len(waiting) - 2}', listing(thread['name'] for thread in waiting[2:]), 'Открыть', 'messages')
    broken = [row for row in rows if row['hint'] and row['hint']['title'] == 'Не подключается']
    if broken:
        one = len(broken) == 1
        add('link', broken[0]['name'] + ' не подключается' if one else 'Не подключаются: ' + plural(len(broken), 'устройство', 'устройства', 'устройств'),
            broken[0]['hint']['text'] if one else listing(row['name'] for row in broken), 'Показать', 'devices', show='care', device=broken[0]['pseudonym'])
    ending = sorted((row for row in rows if row['soon'] or row['state_key'] == 'grace'), key=lambda row: row['days'] or 0)
    if ending:
        first, last = ending[0]['days'] or 0, ending[-1]['days'] or 0
        grace = all(row['state_key'] == 'grace' for row in ending)
        add('clock', ('Льготный период: ' if grace else 'Доступ кончается: ') + plural(len(ending), 'устройство', 'устройства', 'устройств'),
            listing(row['name'] for row in ending) + ', ' + (ending[0]['rest'] or 'меньше суток' if first == last else f'от {first} до {plural(last, "дня", "дней", "дней")}'),
            'Показать', 'devices', show='soon', device=ending[0]['pseudonym'])
    troubles = {}
    for server in servers:
        if server['css'] in ('warn', 'bad') and server['state'] not in ('stale', 'clock_skew'):
            troubles.setdefault((server['status'], server['note']), []).append(server)
    for (status, note), group in troubles.items():
        metric = 'memory' if group[0]['hot'] and group[0]['hot']['name'] == 'Память' else 'cpu'
        add('server', f'{listing(server["name"] for server in group)}: {inside(status)}', note, 'Проверить', 'servers', metric=metric)
    if not data['registry_fresh'] or not data['canonical_fresh'] or any(server['state'] in ('stale', 'clock_skew') for server in servers):
        if data['registry'] or data['canonical'] or any(server['snapshot'] for server in servers):
            add('server', 'Панель давно не получала данных', 'Показано последнее, что сохранилось. Проверьте, что сбор данных запущен.', 'Проверить', 'sources')
    return items


def headline(servers):
    """The state of the whole VPN in two words, one sentence about it and the colour of the words."""
    answering, broken = [server for server in servers if server['answers']], any(server['css'] == 'bad' for server in servers)
    if not any(server['snapshot'] for server in servers):
        return 'Данных ещё нет', 'Панель ждёт первого снимка серверов.', 'off'
    if not answering:
        if broken:
            return 'VPN не отвечает', 'Ни один сервер не ответил на последнюю проверку.', 'bad'
        return 'Нет свежих данных', 'Состояние серверов сейчас неизвестно.', 'warn'
    if len(answering) == len(servers):
        return 'VPN работает', 'Все три сервера отвечают.', 'ok'
    title, css = ('Есть перебои', 'warn') if broken else ('VPN работает', 'ok')
    word = 'Отвечает' if len(answering) == 1 else 'Отвечают'
    return title, f'{word} {len(answering)} из {len(servers)}: ' + listing(server['name'] for server in answering) + '.', css


def deeds(count):
    if not count:
        return 'Срочных дел нет.'
    names = dict(enumerate(('одно дело', 'два дела', 'три дела', 'четыре дела', 'пять дел', 'шесть дел', 'семь дел', 'восемь дел', 'девять дел'), 1))
    return 'На сегодня ' + names.get(count, plural(count, 'дело', 'дела', 'дел')) + ':'
