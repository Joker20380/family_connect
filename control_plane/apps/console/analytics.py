"""Read-only aggregates for the live and analytics screens. Gaps stay gaps, never zeros."""
from collections import Counter, defaultdict
from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.db.models import Count, Max, Sum
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from .collector import ACTIVE_SOURCES, SOURCES
from .models import (ActivitySnapshot, DeviceLabel, InventorySnapshot, MeasurementSnapshot, RegionSample,
    TechnicalMetadata)
from .names import PLATFORMS, city
from .views import staff

TRANSPORTS = ('AWG', 'TCP', 'MESH')
FRESH = 300
HANDSHAKE = 180
# period: title, seconds, bucket seconds, AWG snapshot sampling step in minutes
PERIODS = {'24h': ('Сутки', 86400, 900, 1), '7d': ('7 дней', 604800, 3600, 10), '30d': ('30 дней', 2592000, 21600, 10)}
NETWORK_LABELS = {'WIFI': 'Wi-Fi', 'CELLULAR': 'Мобильная сеть', 'ETHERNET': 'Кабель', 'OFFLINE': 'Нет сети', 'UNKNOWN': 'Не определена'}
RADIO_LABELS = {'LTE_4G': '4G / LTE', 'UNKNOWN': 'Не определено'}
ERROR_LABELS = {'NONE': 'Без ошибок', 'CANCELLED': 'Отменено пользователем', 'AUTH': 'Авторизация', 'READINESS': 'Не готов к передаче',
    'NETWORK': 'Сеть', 'TIMEOUT': 'Время ожидания', 'TRANSPORT': 'Транспорт', 'PERMISSION': 'Нет разрешения', 'UNKNOWN': 'Неизвестно'}
WEEKDAYS = ('Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс')
BUSIEST = ('в понедельник', 'во вторник', 'в среду', 'в четверг', 'в пятницу', 'в субботу', 'в воскресенье')
BLANK = 'Не определено'


def query(sql, **values):
    with connection.cursor() as cursor:
        cursor.execute(sql, values)
        names = [column.name for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def bars(pairs, limit=10, total=None):
    """Ranked labelled bars; the tail folds into one explicit row."""
    ordered = sorted(((str(name or BLANK), value) for name, value in pairs if value), key=lambda item: (-item[1], item[0]))
    if len(ordered) > limit:
        ordered = ordered[:limit - 1] + [(f'Остальные ({len(ordered) - limit + 1})', sum(value for _, value in ordered[limit - 1:]))]
    top = max([value for _, value in ordered], default=0)
    whole = total or sum(value for _, value in ordered)
    return [dict(label=name, value=value, width=max(1, round(200 * value / top)), share=100 * value / whole) for name, value in ordered]


def presence(now):
    """Current connections of every node by transport; None means the node did not answer."""
    labels = dict(DeviceLabel.objects.values_list('pseudonym', 'label'))
    rows, people = [], []
    for source in ACTIVE_SOURCES:
        measured = MeasurementSnapshot.objects.filter(source=source).order_by('-observed_at', '-pk').first()
        activity = ActivitySnapshot.objects.filter(source=source).first()
        server = (InventorySnapshot.objects.filter(scope='production', source=source).select_related('server')
                  .order_by('-imported_at').first())
        fresh = lambda sample: sample is not None and abs((now - sample.observed_at).total_seconds()) <= FRESH
        counts = dict.fromkeys(TRANSPORTS)
        if fresh(measured) and measured.awg_status == 'ok':
            edge = measured.observed_at.timestamp() - HANDSHAKE
            active = [entry for entry in measured.devices if (entry['last_handshake'] or 0) >= edge]
            counts['AWG'] = len(active)
            people += [dict(pseudonym=entry['pseudonym'], label=labels.get(entry['pseudonym'], 'Устройство ' + entry['pseudonym'][:10]),
                server=SOURCES[source]['label'], transport='AWG', age=int(now.timestamp() - entry['last_handshake'])) for entry in active]
        if fresh(activity):
            counts['TCP'], counts['MESH'] = activity.tcp_clients, activity.mesh_active
        rows.append(dict(source=source, label=SOURCES[source]['label'], address=SOURCES[source]['host'],
            counts=[dict(name=name, value=counts[name], key=name.lower()) for name in TRANSPORTS],
            total=sum(value for value in counts.values() if value is not None) if any(value is not None for value in counts.values()) else None,
            fresh=fresh(server), observed=server.observed_at if server else None, activity=activity,
            load=server_load(server, measured) if fresh(server) else None))
    known = [count for row in rows for count in row['counts'] if count['value'] is not None]
    totals = [dict(name=name, key=name.lower(), value=sum(count['value'] for count in known if count['name'] == name)
        if any(count['name'] == name for count in known) else None) for name in TRANSPORTS]
    return dict(nodes=rows, people=people, totals=totals, partial=any(row['value'] is None for row in totals), total=sum(count['value'] for count in known) if known else None)


def meter(name, value, detail='', warn=75, bad=90):
    return dict(name=name, value=value, detail=detail,
        # Ten blocks, a started one is lit: the same scale as the server list of the application.
        blocks=[dict(x=index * 20, on=value is not None and value > index * 10) for index in range(10)],
        state='unknown' if value is None else 'bad' if value >= bad else 'warn' if value >= warn else 'good',
        word='нет данных' if value is None else 'критично' if value >= bad else 'высоко' if value >= warn else 'норма')


def server_load(snapshot, measured):
    server = snapshot.server
    cpu = rx = tx = None
    if measured and measured.node:
        previous = (MeasurementSnapshot.objects.filter(source=measured.source, observed_at__lt=measured.observed_at)
                    .order_by('-observed_at').first())
        if previous and previous.node and previous.node['boot'] == measured.node['boot']:
            seconds = (measured.observed_at - previous.observed_at).total_seconds()
            total = measured.node['cpu_total'] - previous.node['cpu_total']
            if 0 < seconds <= FRESH and total > 0:
                cpu = max(0, min(100, 100 * (1 - (measured.node['cpu_idle'] - previous.node['cpu_idle']) / total)))
                rx, tx = (max(0, measured.node[name] - previous.node[name]) / seconds for name in ('rx', 'tx'))
    cores = measured.node['cpu_count'] if measured and measured.node else None
    return dict(meters=[meter('Процессор', cpu, f'{cores} ядра' if cores else ''),
        meter('Память', server.memory_used_percent), meter('Диск', server.disk_used_percent, warn=80)],
        rx=rx, tx=tx, load=server.load_1m, uptime=None if server.uptime_seconds is None else f'{server.uptime_seconds // 86400} дн.' if server.uptime_seconds >= 86400
        else f'{server.uptime_seconds // 3600} ч')


def connection_history(now, period):
    _, seconds, bucket, step = PERIODS[period]
    since = now - timedelta(seconds=seconds)
    awg = query('''
        SELECT bucket, sum(top) AS top FROM (
          SELECT bucket, source, max(active) AS top FROM (
            SELECT floor(extract(epoch FROM m.observed_at) / %(bucket)s)::bigint * %(bucket)s AS bucket, m.source,
              (SELECT count(*) FROM jsonb_array_elements(m.devices) d
               WHERE (d->>'last_handshake')::bigint >= extract(epoch FROM m.observed_at) - %(handshake)s) AS active
            FROM console_measurementsnapshot m
            WHERE m.observed_at BETWEEN %(since)s AND %(now)s AND m.awg_status = 'ok'
              AND extract(minute FROM m.observed_at)::int %% %(step)s = 0) samples
          GROUP BY bucket, source) nodes GROUP BY bucket''', bucket=bucket, handshake=HANDSHAKE, since=since, now=now, step=step)
    other = query('''
        SELECT bucket, sum(tcp) AS tcp, sum(mesh) AS mesh FROM (
          SELECT floor(extract(epoch FROM observed_at) / %(bucket)s)::bigint * %(bucket)s AS bucket, source,
            max(tcp_clients) AS tcp, max(mesh_active) AS mesh
          FROM console_activitysnapshot WHERE observed_at BETWEEN %(since)s AND %(now)s GROUP BY 1, 2) nodes
        GROUP BY bucket''', bucket=bucket, since=since, now=now)
    points = defaultdict(dict)
    for row in awg:
        points[row['bucket']]['awg'] = int(row['top'])
    for row in other:
        points[row['bucket']].update({name: int(row[name]) for name in ('tcp', 'mesh') if row[name] is not None})
    return dict(title='Подключения одновременно', unit='подкл.', gap=bucket * 2,
        series=[dict(key=name.lower(), label=name) for name in TRANSPORTS],
        points=[dict(points[key], at=key) for key in sorted(points)])


def node_history(now, period):
    """CPU and traffic of the three nodes on one time grid, from counter differences."""
    _, seconds, bucket, step = PERIODS[period]
    rows = query('''
        WITH samples AS (
          SELECT source, extract(epoch FROM observed_at) AS at, node->>'boot' AS boot, (node->>'cpu_total')::numeric AS total,
            (node->>'cpu_idle')::numeric AS idle, (node->>'rx')::numeric AS rx, (node->>'tx')::numeric AS tx
          FROM console_measurementsnapshot WHERE observed_at BETWEEN %(since)s AND %(now)s AND node IS NOT NULL
            AND extract(minute FROM observed_at)::int %% %(step)s = 0),
        steps AS (
          SELECT source, at, boot = lag(boot) OVER w AS same, at - lag(at) OVER w AS seconds, total - lag(total) OVER w AS total,
            idle - lag(idle) OVER w AS idle, rx - lag(rx) OVER w AS rx, tx - lag(tx) OVER w AS tx
          FROM samples WINDOW w AS (PARTITION BY source ORDER BY at))
        SELECT floor(at / %(bucket)s)::bigint * %(bucket)s AS bucket, source, 100 * (1 - sum(idle) / sum(total)) AS cpu,
          sum(rx + tx) / sum(seconds) AS speed, sum(rx) AS rx, sum(tx) AS tx
        FROM steps WHERE same AND seconds BETWEEN 1 AND 1500 AND total > 0 AND rx >= 0 AND tx >= 0 GROUP BY 1, 2''',
        bucket=bucket, since=now - timedelta(seconds=seconds), now=now, step=step)
    points, volume = defaultdict(dict), Counter()
    for row in rows:
        points[row['bucket']]['cpu:' + row['source']] = float(row['cpu'])
        points[row['bucket']]['speed:' + row['source']] = float(row['speed'])
        volume[SOURCES.get(row['source'], {'label': row['source']})['label']] += int(row['rx'] + row['tx'])
    ordered = [dict(points[key], at=key) for key in sorted(points)]
    graph = lambda title, unit, prefix: dict(title=title, unit=unit, gap=bucket * 2, points=ordered,
        series=[dict(key=prefix + source, label=SOURCES[source]['label']) for source in ACTIVE_SOURCES])
    return graph('Процессор серверов', '%', 'cpu:'), graph('Скорость на сетевом интерфейсе', 'Б/с', 'speed:'), volume


def regions(now, period):
    since = now - timedelta(seconds=PERIODS[period][1])
    # Averages over all passes, so a connection that stayed all day outweighs a brief one.
    passes = dict(ActivitySnapshot.objects.filter(observed_at__gte=since, observed_at__lte=now)
                  .values_list('source').annotate(count=Count('pk')))
    cities, providers, countries = Counter(), Counter(), Counter()
    table = defaultdict(lambda: dict(AWG=0, TCP=0, peak=0, last=None))
    for row in (RegionSample.objects.filter(observed_at__gte=since, observed_at__lte=now)
                .values('source', 'transport', 'country', 'region', 'city', 'organization')
                .annotate(total=Sum('clients'), peak=Max('clients'), last=Max('observed_at'))):
        average = row['total'] / max(1, passes.get(row['source'], 1))
        place = ', '.join(part for part in (city(row['city']), None if row['city'] and row['country'] == 'RU' else row['country']) if part)
        cities[place] += average
        providers[row['organization']] += average
        countries[row['country']] += average
        entry = table[place or BLANK, row['region'], row['organization'] or BLANK]
        entry[row['transport']] += average
        entry['peak'] = max(entry['peak'], row['peak'])
        entry['last'] = max(filter(None, (entry['last'], row['last'])))
    rows = [dict(place=key[0], region=key[1], organization=key[2], awg=value['AWG'], tcp=value['TCP'], peak=value['peak'],
                 last=value['last'], total=value['AWG'] + value['TCP']) for key, value in table.items()]
    return dict(cities=bars(cities.items()), providers=bars(providers.items()), countries=bars(countries.items(), 6),
        rows=sorted(rows, key=lambda row: -row['total'])[:100], since=since,
        first=RegionSample.objects.order_by('observed_at').values_list('observed_at', flat=True).first())


def reported(now):
    """Latest device reports; only people who switched this on in the application."""
    groups = {name: Counter() for name in ('network', 'operator', 'radio', 'model', 'android', 'error')}
    pairs = defaultdict(Counter)
    current, devices = now.timestamp(), 0
    for row in TechnicalMetadata.objects.filter(consent='enabled'):
        values = {name: group['values'] for name, group in row.observations.items() if group['expires_at'] > current}
        if not values:
            continue
        devices += 1
        network, mobile = values.get('network', {}), values.get('mobile', {})
        profile, session = values.get('profile', {}), values.get('session', {})
        kind = NETWORK_LABELS.get(network.get('kind'), BLANK)
        operator = mobile.get('registered_operator') or mobile.get('sim_operator') or BLANK
        groups['network'][kind] += 1
        groups['operator'][operator] += 1
        groups['radio'][RADIO_LABELS.get(mobile.get('radio'), mobile.get('radio') or BLANK)] += 1
        groups['model'][' '.join(part for part in (profile.get('manufacturer'), profile.get('model')) if part) or BLANK] += 1
        groups['android']['Android ' + profile['android_version'] if profile.get('android_version') else BLANK] += 1
        error = ERROR_LABELS.get(values.get('diagnostic', {}).get('error'), BLANK)
        groups['error'][error] += 1
        pairs[operator, kind, session.get('preference') or BLANK][error] += 1
    rows = [dict(operator=key[0], network=key[1], mode=key[2], devices=sum(errors.values()),
                 errors=', '.join(f'{name}: {value}' for name, value in errors.most_common())) for key, errors in pairs.items()]
    failures = [(name, value) for name, value in groups['error'].items() if name != ERROR_LABELS['NONE']]
    return dict({name: bars(counter.items(), 8, devices) for name, counter in groups.items()}, failures=bars(failures, 6, devices),
        devices=devices, rows=sorted(rows, key=lambda row: (-row['devices'], row['operator'])))


def heatmap(now):
    """Average concurrent AWG connections by Moscow weekday and hour over four weeks."""
    rows = query('''
        SELECT extract(isodow FROM moment)::int AS day, extract(hour FROM moment)::int AS hour, avg(active) AS active FROM (
          SELECT moment, sum(active) AS active FROM (
            SELECT date_trunc('hour', m.observed_at AT TIME ZONE 'Europe/Moscow') AS moment, m.source,
              avg((SELECT count(*) FROM jsonb_array_elements(m.devices) d
                   WHERE (d->>'last_handshake')::bigint >= extract(epoch FROM m.observed_at) - %(handshake)s)) AS active
            FROM console_measurementsnapshot m WHERE m.observed_at >= %(since)s AND m.awg_status = 'ok'
              AND extract(minute FROM m.observed_at)::int %% 10 = 0 GROUP BY 1, 2) nodes GROUP BY moment) hours
        GROUP BY 1, 2''', handshake=HANDSHAKE, since=now - timedelta(days=28))
    values = {(row['day'], row['hour']): float(row['active']) for row in rows}
    top = max(values.values(), default=0)
    peak = max(values, key=values.get, default=None)
    return dict(top=top, peak=peak and f'{BUSIEST[peak[0] - 1]} около {peak[1]:02}:00', days=[dict(name=name, cells=[
        dict(x=hour * 40, hour=hour, value=values.get((index + 1, hour)),
             level='none' if (index + 1, hour) not in values else min(5, int(6 * values[index + 1, hour] / top)) if top else 0)
        for hour in range(24)]) for index, name in enumerate(WEEKDAYS)])


def shares(history):
    """How the average number of simultaneous connections divides between the transports."""
    values = {name: [point[name.lower()] for point in history['points'] if point.get(name.lower()) is not None] for name in TRANSPORTS}
    return bars([(name, sum(rows) / len(rows)) for name, rows in values.items() if rows])


def device_traffic(now, period):
    _, seconds, _, step = PERIODS[period]
    rows = query('''
        WITH samples AS (
          SELECT m.source, m.observed_at, d->>'pseudonym' AS pseudonym, d->>'epoch' AS epoch,
            (d->>'rx')::numeric + (d->>'tx')::numeric AS bytes
          FROM console_measurementsnapshot m, jsonb_array_elements(m.devices) d
          WHERE m.observed_at BETWEEN %(since)s AND %(now)s AND m.awg_status = 'ok'
            AND extract(minute FROM m.observed_at)::int %% %(step)s = 0),
        steps AS (
          SELECT pseudonym, epoch = lag(epoch) OVER w AS same, bytes - lag(bytes) OVER w AS bytes
          FROM samples WINDOW w AS (PARTITION BY source, pseudonym ORDER BY observed_at))
        SELECT pseudonym, sum(bytes) AS bytes FROM steps WHERE same AND bytes > 0
        GROUP BY pseudonym ORDER BY bytes DESC''', since=now - timedelta(seconds=seconds), now=now, step=max(step, 5))
    labels = dict(DeviceLabel.objects.values_list('pseudonym', 'label'))
    result = bars([(labels.get(row['pseudonym'], 'Устройство ' + row['pseudonym'][:10]), int(row['bytes'])) for row in rows])
    known = {labels.get(row['pseudonym'], 'Устройство ' + row['pseudonym'][:10]): row['pseudonym'] for row in rows}
    return [dict(row, pseudonym=known.get(row['label'])) for row in result], len(rows)


def versions(now):
    snapshot = (InventorySnapshot.objects.filter(scope='production', source='gateway-ru', registry_status='ok')
                .order_by('-imported_at').first())
    known, recent = Counter(), Counter()
    if snapshot is None:
        return dict(versions=[], recent=[], total=None)
    for entry in snapshot.devices.exclude(revoked=True):
        age = (now - entry.last_seen).total_seconds() if entry.last_seen else None
        recent['Ни разу' if age is None else 'За сутки' if age <= 86400 else 'За неделю' if age <= 604800
               else 'За месяц' if age <= 2592000 else 'Раньше'] += 1
        if age is not None and age <= 2592000:
            name, platform = entry.metadata.get('app_version'), PLATFORMS.get((entry.metadata.get('platform') or '').casefold())
            known[', '.join(filter(None, (name, platform))) if name else f'Сборка {entry.version_code}' if entry.version_code else BLANK] += 1
    order = ('За сутки', 'За неделю', 'За месяц', 'Раньше', 'Ни разу')
    top = max(recent.values(), default=1)
    return dict(versions=bars(known.items()), total=sum(recent.values()), recent=[dict(label=name, value=recent[name],
        width=max(1, round(200 * recent[name] / top)), share=100 * recent[name] / sum(recent.values())) for name in order if recent[name]])


def availability(now, period):
    rows = {row['source']: row for row in query('''
        SELECT source, count(*) AS total, count(*) FILTER (WHERE outcome = 'reachable') AS good,
          count(*) FILTER (WHERE outcome = 'refused') AS refused, count(*) FILTER (WHERE outcome IN ('timeout', 'network_error')) AS silent,
          percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms) FILTER (WHERE outcome = 'reachable') AS delay
        FROM console_networkprobe WHERE observed_at BETWEEN %(since)s AND %(now)s GROUP BY source''',
        since=now - timedelta(seconds=PERIODS[period][1]), now=now)}
    return [dict(rows[source], label=SOURCES[source]['label'], percent=100 * rows[source]['good'] / rows[source]['total'])
            for source in ACTIVE_SOURCES if source in rows]


def cached(name, seconds, build):
    value = cache.get('analytics:' + name)
    if value is None:
        value = build()
        cache.set('analytics:' + name, value, seconds)
    return value


def places(now):
    """Where the current connections come from. The same city on two servers is one row."""
    recent = list(RegionSample.objects.filter(observed_at__gte=now - timedelta(seconds=FRESH)).order_by('-observed_at'))
    newest = {}
    for row in recent:
        newest.setdefault(row.source, row.observed_at)
    merged = Counter()
    for row in recent:
        if row.observed_at == newest[row.source]:
            merged[row.city, row.country, row.region, row.organization, row.transport] += row.clients
    return [dict(zip(('city', 'country', 'region', 'organization', 'transport'), key), clients=value) for key, value in merged.most_common()]


@staff('view_inventorysnapshot')
@require_safe
def live(request):
    """The former page of its own is a part of the overview now."""
    return redirect('console:dashboard')


@staff('view_inventorysnapshot')
@require_safe
def analysis(request):
    now = timezone.now()
    period = request.GET.get('period') if request.GET.get('period') in PERIODS else '7d'

    def build():
        cpu, speed, volume = node_history(now, period)
        traffic, active = device_traffic(now, period)
        connections = connection_history(now, period)
        return dict(graphs=[connections, cpu, speed], shares=shares(connections), volume=bars(volume.items()), traffic=traffic,
            active=active, availability=availability(now, period), regions=regions(now, period), built=now)
    data = cached(period, 300, build)
    return render(request, 'console/analytics.html', dict(data, section='analytics', production_page=True, observed_now=now,
        period=period, periods=PERIODS, heat=cached('heat', 3600, lambda: heatmap(now)), reported=reported(now), fleet=versions(now)))
