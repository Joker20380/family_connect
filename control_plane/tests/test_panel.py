"""The everyday screens: plain words, honest gaps, the list of things to do and notes that stay inside the panel."""
from datetime import UTC, datetime, timedelta
import hashlib
from html.parser import HTMLParser
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse
from django.utils import timezone
import pytest

from apps.console import activity, inventory, journal, measurements, network_probe, objects, panel, subscriptions, threads
from apps.console.models import AuditRecord, DeviceLabel, NetworkProbe, SystemMessage, TelegramChat, TelegramMessage
from tests.test_analytics import sample
from tests.test_objects import metrics
from tests.test_observability import snapshot
from tests.test_subscriptions import observation

NOON = datetime(2026, 12, 24, 9, tzinfo=UTC)
A, B = 'a' * 64, 'b' * 64


def staff(*names):
    user = get_user_model().objects.create_user(username='person-' + str(len(names)), is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=names))
    client = Client()
    client.force_login(user)
    return client


def chat(*texts, name='Анна'):
    """A Telegram conversation; a text that starts with «> » is an answer, with «* » an automatic note."""
    row = TelegramChat.objects.create(chat=TelegramChat.objects.count() + 1, name=name, changed_at=timezone.now())
    for number, text in enumerate(texts):
        say(row, text, minutes=len(texts) - number)
    return row


def say(row, text, minutes=0):
    message = TelegramMessage.objects.create(chat=row, outgoing=text[0] in '>*', automatic=text[0] == '*', text=text, status='sent' if text[0] in '>*' else 'received')
    TelegramMessage.objects.filter(pk=message.pk).update(created_at=timezone.now() - timedelta(minutes=minutes))
    return message


def test_words_follow_russian_and_moscow():
    days = [panel.plural(number, 'день', 'дня', 'дней') for number in (1, 3, 5, 11, 14, 21, 112)]
    assert days == ['1 день', '3 дня', '5 дней', '11 дней', '14 дней', '21 день', '112 дней']
    night = datetime(2026, 12, 24, 21, 30, tzinfo=UTC)  # half past midnight on 25 December in Moscow
    assert panel.when(night - timedelta(minutes=40), night) == 'вчера, 23:50'
    assert [panel.since(night - timedelta(minutes=value), night) for value in (0, 40, 4320)] == ['с 00:30', 'со вчера, 23:50', 'с 22 декабря, 00:30']
    assert panel.brief(night, night) == '00:30' and panel.brief(night - timedelta(days=30), night) == '25 ноября'
    assert panel.brief(night - timedelta(minutes=40), night) == '23:50' and panel.brief(night - timedelta(hours=13), night) == 'вчера'
    assert panel.date_text(datetime(2027, 2, 3, tzinfo=UTC), night) == '3 февраля 2027'
    assert [panel.ago(value) for value in (59, 60, 7200, 86400 * 3)] == ['59 секунд назад', '1 минуту назад', '2 часа назад', '3 дня назад']
    assert [panel.size(value) for value in (512, 1536, 5 * 1024 ** 3)] == ['512 Б', '2 КБ', '5 ГБ'] and panel.decimal(99.95) == '100'
    assert panel.listing('АБВГД') == 'А, Б, В и ещё 2' and panel.listing('АБ') == 'А и Б' and panel.listing('') == ''
    assert panel.inside('AWG остановлен') == 'AWG остановлен' and panel.inside('Не отвечает') == 'не отвечает'
    assert [panel.deeds(count) for count in (0, 1, 5, 12)] == ['Срочных дел нет.', 'На сегодня одно дело:', 'На сегодня пять дел:', 'На сегодня 12 дел:']


def test_missing_measurements_are_holes_not_zeros():
    slot = int(NOON.timestamp()) // 1800 * 1800
    history = dict(points=[dict(at=slot, awg=3, tcp=1), dict(at=slot - 3 * 1800, awg=0, tcp=0, mesh=0)])
    chart = panel.day_chart(history, NOON, dict(total=4, totals=[dict(name='AWG', value=4), dict(name='TCP', value=None)]))
    assert chart['texts'][-1] == 'В 12:00 4: AWG 3, TCP 1' and chart['texts'][-2] == 'В 11:30 данных нет'
    assert chart['texts'][-4] == 'В 10:30 0: AWG 0, TCP 0, MESH 0' and chart['text'] == 'Сейчас 4: AWG 4'
    # Unlit lamps stand only where the panel measured something, so a hole looks like a hole.
    assert [path['path'].count('M') for path in chart['paths']] == [1, 1, 0] and chart['board'].count('M') == 2

    line = panel.line([(slot - 7200, 10), (slot - 5400, 20), (slot, 30)], NOON, 100, lambda value: f'{value}%')
    assert line['line'].count('M') == 2 and line['points'][-1][1:] == ['30%', 'в 12:00']


def test_chart_and_scales_of_a_server_say_the_same_number():
    slot = int(NOON.timestamp()) // 900 * 900
    history = {'gateway-ru': dict(memory=[(slot, 44.0)], delay=[], slots={slot // 1800: [30, 27]})}
    graphs = [dict(points=[{'at': slot, 'cpu:gateway-ru': 20}]), dict(points=[{'at': slot, 'speed:gateway-ru': 1048576}])]
    said = {}
    for metric in panel.METRICS:
        server = dict(source='gateway-ru', speed=3 * 1048576, meters=[dict(name='Процессор', value=61.2), dict(name='Память', value=None)])
        panel.server_charts([server], history, graphs, metric, NOON)
        said[metric] = server['chart']['now']
    # Without a fresh sample the last point of the line stands in; without both nothing is claimed.
    assert said == dict(cpu='61%', memory='44%', speed='3 МБ/с', delay='нет данных') and server['up'] == '90%'


def test_wheel_is_all_devices_and_every_transport_in_use_has_its_section():
    def sections(devices, **values):
        return {part['key']: part['count'] for part in panel.ring([dict(key=key, value=value) for key, value in values.items()], devices)}
    assert sections(22, awg=8, tcp=2, mesh=1) == dict(awg=23, tcp=6, mesh=3) and sections(500, awg=1, tcp=1, mesh=1) == dict(awg=1, tcp=1, mesh=1)
    # The circle closes only when everybody is on line; a session of MESH may belong to somebody who is not in the list.
    assert sum(sections(100, awg=99).values()) == 63 and sections(2, awg=97, tcp=3, mesh=0) == dict(awg=62, tcp=2)
    assert panel.ring([dict(key='awg', value=None)], 22) == []
    # An arc longer than half of the circle is drawn in two parts, otherwise it would be ambiguous.
    assert [part['path'].count('A') for part in panel.ring([dict(key='awg', value=97), dict(key='tcp', value=3)])] == [2, 1]


def test_headline_says_how_the_whole_vpn_is():
    def servers(*states):
        return [dict(name=name, css=css, answers=css in ('ok', 'warn'), snapshot=True) for name, css in zip(('Россия', 'Амстердам 1', 'Амстердам 2'), states)]
    assert panel.headline(servers('ok', 'warn', 'ok')) == ('VPN работает', 'Все три сервера отвечают.', 'ok')
    assert panel.headline(servers('ok', 'ok', 'bad')) == ('Есть перебои', 'Отвечают 2 из 3: Россия и Амстердам 1.', 'warn')
    assert panel.headline(servers('bad', 'bad', 'bad'))[::2] == ('VPN не отвечает', 'bad')


@pytest.mark.parametrize('changes,title,words', [
    (dict(state='revoked', broken=True, error='TIMEOUT'), 'Доступ отозван', 'новым приглашением'),
    (dict(state='expired'), 'Доступ закрыт', 'закончился'),
    (dict(broken=True, error='TIMEOUT', preference='AWG', old=True), 'Не подключается', 'режим «Авто» и обновить приложение: стоит 0.1.126, а есть 0.1.130'),
    (dict(broken=True, error='TIMEOUT', preference='AUTO'), 'Не подключается', 'другую сеть'),
    (dict(broken=True, error='PERMISSION'), 'Не подключается', 'разрешение'),
    (dict(state='grace', rest='2 дня'), 'Оплаченный срок закончился', 'ещё 2 дня'),
    (dict(waiting=[dict(source='nl-amsterdam-2')]), 'Правила доступа ещё не применены', 'Амстердам 2'),
    (dict(soon=True, rest='3 дня'), 'Доступ скоро закончится', 'Осталось 3 дня'),
    (dict(old=True), None, None)])
def test_hint_says_what_to_do(changes, title, words):
    values = dict(state='active', rest=None, soon=False, broken=False, error=None, old=False, version='0.1.126', latest=(130, '0.1.130'), preference=None, waiting=[])
    hint = panel.advise(**dict(values, **changes))
    assert (hint and hint['title']) == title and (title is None or words in hint['text'])


def test_same_trouble_of_two_servers_is_one_thing_to_do():
    server = dict(css='warn', state='active', status='Память почти заполнена', note='Занято 91%', hot=dict(name='Память'), snapshot=True)
    fine = dict(server, css='ok', status='Работает', note='', hot=None, name='Россия')
    data = dict(registry_fresh=True, canonical_fresh=True, registry=True, canonical=True)
    letters = [dict(name=name, text='Помогите', at=NOON - timedelta(minutes=5), href='/x/') for name in ('Анна', 'Олег', 'Зарина')]
    items = panel.todo([], [fine, dict(server, name='Амстердам 1'), dict(server, name='Амстердам 2')], letters, data, NOON)
    assert [item['what'] for item in items] == ['Анна ждёт ответа', 'Олег ждёт ответа', 'Ждут ответа: ещё 1', 'Амстердам 1 и Амстердам 2: память почти заполнена']
    assert items[0]['note'] == '«Помогите», 5 минут назад' and items[-1]['url'] == ('servers', dict(metric='memory'))
    assert panel.todo([], [fine], [], dict(data, registry_fresh=False), NOON)[0]['what'] == 'Панель давно не получала данных'


def test_overview_is_built_from_stored_observations(console, client):
    client.force_login(console)
    page = client.get('/')
    assert page.context['title'] == 'Данных ещё нет' and '>—<' in page.content.decode()
    value = snapshot()
    value['server']['memory_used_percent'] = 93.0
    inventory.ingest(value)
    subscriptions.ingest(observation(), attempt=True)
    now = int(timezone.now().timestamp())
    reading = metrics()
    reading['devices'][0]['last_handshake'] = now - 30
    measurements.ingest(reading, reading['source'])
    activity.ingest(sample())
    page = client.get('/')
    text = page.content.decode()
    # One device has a recent handshake, two addresses use TCP, three sessions are open in MESH.
    assert page.context['live']['total'] == 6 and 'память почти заполнена' in text and 'Занято 93%' in text
    # Six connections and one known device: «6 из 1» would be nonsense, so the wheel shows the number alone.
    assert page.context['fleet'] is None and page.context['mood'] == 'ok'
    assert [server['status'] for server in page.context['views']][0] == 'Память почти заполнена'


def test_device_list_filters_and_opens_the_card(console, client):
    data = snapshot()
    data['devices'].append(dict(data['devices'][0], pseudonym=B, version_code=130))
    inventory.ingest(data)
    subscriptions.ingest(observation(), attempt=True)
    client.force_login(console)
    page = client.get('/inventory/')
    assert {chip['label']: chip['count'] for chip in page.context['chips']} == {
        'Все': 2, 'Сейчас на связи': 0, 'Нужно внимание': 0, 'Доступ кончается': 1, 'Срок истёк': 0, 'Старая версия': 1}
    assert [row['pseudonym'] for row in client.get('/inventory/?show=old').context['page']] == [A]
    # The access of the first device ends within the hour, so its card is open at once; a closed card stays closed.
    assert page.context['card']['pseudonym'] == A and client.get('/inventory/?card=0').context.get('card') is None
    card = client.get(f'/inventory/{B}/')
    assert card.context['card']['pseudonym'] == B and card.context['chosen'] and 'срок не ограничен' in card.content.decode()


def test_new_name_needs_its_own_right_and_stays_in_the_panel(console, client):
    inventory.ingest(snapshot())
    address = reverse('console:device_rename', args=[A])
    assert staff('view_inventorysnapshot').post(address, dict(label='Чужое')).status_code == 403
    assert 'Переименовать' not in staff('view_inventorysnapshot', 'view_devicelabel').get(f'/inventory/{A}/').content.decode()
    client.force_login(console)
    assert client.get(address).status_code == 405 and client.post(address, dict(label='x' * 121)).status_code == 400
    assert client.post(address, dict(label='  Мамин   телефон ')).url == f'/inventory/{A}/'
    assert DeviceLabel.objects.get().label == 'Мамин телефон' and 'Мамин телефон' in client.get('/inventory/').content.decode()
    client.post(address, dict(label=''))
    assert not DeviceLabel.objects.exists()
    records = AuditRecord.objects.filter(action__startswith='devicelabel.').order_by('pk')
    assert [(record.action, record.details) for record in records] == [('devicelabel.update', {}), ('devicelabel.clear', {})]
    assert client.post(reverse('console:device_rename', args=['c' * 64]), dict(label='Кто это')).status_code == 404


def test_message_without_an_answer_stops_waiting_until_the_next_one(console, client):
    anna, oleg = chat('Не работает', name='Анна'), chat('Как дела?', '> Хорошо', '* Подписка продлена', name='Олег')
    client.force_login(console)
    page = client.get(reverse('console:telegram_history', args=[anna.pk]))
    assert page.context['bar']['waiting'] == 1 and 'Ответ не нужен' in page.content.decode()
    # An automatic note answers nobody: the last word of the second conversation is the operator's.
    assert {row['name']: (row['text'], row['waiting']) for row in page.context['threads']} == {'Анна': ('Не работает', True), 'Олег': ('> Хорошо', False)}
    settle, last = reverse('console:support_settle'), str(anna.messages.get().pk)
    assert client.get(settle).status_code == 405
    assert staff('view_support_messages').post(settle, dict(key=anna.pk, last=last)).status_code == 403
    client.post(settle, dict(key=anna.pk, last=str(oleg.messages.first().pk)))
    client.post(settle, dict(key=oleg.pk, last=last))
    assert not AuditRecord.objects.filter(action=threads.SETTLED).exists()
    assert client.post(settle, dict(key=anna.pk, last=last)).url == '/messages/'
    page = client.get('/messages/')
    assert page.context['bar']['waiting'] == 0 and 'ждёт ответа' not in page.content.decode()
    assert AuditRecord.objects.get(action=threads.SETTLED).details == dict(message=last)
    assert TelegramMessage.objects.count() == 4 and not TelegramMessage.objects.filter(status='queued').exists()
    say(anna, 'И снова не работает')
    assert client.get(reverse('console:telegram_history', args=[anna.pk])).context['current']['waiting']


def test_messages_and_their_number_are_only_for_those_who_may_read_them(console):
    chat('Личное сообщение')
    page = staff('view_inventorysnapshot').get('/')
    text = page.content.decode()
    assert page.context['bar']['waiting'] == 0 and 'Личное сообщение' not in text and '/messages/' not in text
    assert 'Личное сообщение' not in staff('view_inventorysnapshot', 'view_devicelabel').get('/events/').content.decode()


def test_announcement_keeps_the_line_breaks_of_a_browser(console, client):
    client.force_login(console)
    token = client.get('/system-messages/').context['token']
    answer = client.post(reverse('console:system_message_preview'), dict(token=token, title='Работы', body='Ночью обновим сервер.\r\nСвязь прервётся.',
        kind='maintenance', platforms=['android', 'linux'], days=2))
    assert answer.status_code == 302 and SystemMessage.objects.get().body == 'Ночью обновим сервер.\nСвязь прервётся.'
    text = client.get(answer.url).content.decode()
    assert 'Технические работы' in text and '2 дня' in text and 'Все, у кого Android, Linux' in text and 'Проверьте перед отправкой' in text


def probe(source, minutes, outcome):
    address, port = network_probe.ENDPOINTS[source]
    at = (timezone.now() - timedelta(minutes=minutes)).replace(second=0, microsecond=0)
    NetworkProbe.objects.create(source=source, scope='production', probe='tcp_connect', vantage='operator-workstation', address=address, port=port,
        observed_at=at, outcome=outcome, duration_ms=9, digest=hashlib.sha256(f'{source}{minutes}'.encode()).hexdigest())


def test_outage_is_three_failed_checks_and_all_at_once_is_our_own_network(db):
    for source in ('gateway-ru', 'nl-amsterdam-1', 'nl-amsterdam-2'):
        for minutes in range(12):
            failed = 2 <= minutes <= 4 or (source == 'nl-amsterdam-1' and minutes >= 9) or (source == 'nl-amsterdam-2' and minutes in (7, 8))
            probe(source, minutes, 'timeout' if failed else 'reachable')
    found = [entry['text'] for entry in journal.outages(timezone.now())]
    assert found == ['Амстердам 1 не отвечал 2 минуты, потом заработал',
                     'Панель не видела ни одного сервера 2 минуты. Скорее всего, пропадал интернет на её компьютере']


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.live, self.inline = [], [], []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        self.ids += [values['id']] if 'id' in values else []
        self.live += [values.get('id')] if 'data-live' in values else []
        script = tag == 'script' and 'src' not in values and values.get('type') != 'application/json'
        if tag == 'style' or script or any(name == 'style' or name.startswith('on') for name in values):
            self.inline.append((tag, attributes))


@pytest.mark.parametrize('path', ['/', '/inventory/', f'/inventory/{A}/', '/servers/', '/servers/gateway-ru/', '/messages/', '/messages/telegram/{chat}/',
                                  '/system-messages/', '/analytics/', '/events/', '/subscriptions/', '/observability/', '/demo/', '/no-such-page/'])
def test_every_page_keeps_the_content_policy_and_can_refresh_in_place(console, client, path):
    inventory.ingest(snapshot())
    subscriptions.ingest(observation(), attempt=True)
    reading = metrics()
    measurements.ingest(reading, reading['source'])
    activity.ingest(sample())
    client.force_login(console)
    text = client.get(path.format(chat=chat('Здравствуйте').pk)).content.decode()
    page = Page(text)
    # The content policy forbids inline styles and scripts; the minute refresh finds its blocks by unique ids.
    assert not page.inline and len(page.ids) == len(set(page.ids)) and all(page.live)
    assert not re.search(r'\{[{%]|None|undefined', re.sub(r'<(script|pre|code)\b.*?</\1>', '', text, flags=re.S))
    if path != '/no-such-page/':
        assert 'https://db-ip.com/' in text and 'IP Geolocation by DB-IP' in text


def test_services_stopped_on_purpose_are_no_trouble(db):
    def russia(**services):
        value = snapshot()
        value['server']['services'].update({f'family-connect-friends-{name}.service': state for name, state in services.items()})
        value['observed_at'] = timezone.now().isoformat()
        inventory.ingest(value)
        now = timezone.now()
        data = objects.production(now)
        [row] = [row for row in data['servers'] if row['source'] == 'gateway-ru']
        node = dict(load=None, total=None, counts={})
        return row, panel.server_view(row, node, ['reachable'] * 3, now)
    row, view = russia(awg='failed', tcp='inactive')
    assert row['issue'] is None and (view['css'], view['status']) == ('ok', 'Работает')
    assert [service['text'] for service in view['services_view'] if service['name'] in ('AWG', 'TCP', 'Правила доступа')] == [
        'не используется', 'не используется', 'не используются']
    row, view = russia(awg='active', tcp='failed')
    assert (view['css'], view['status']) == ('bad', 'TCP остановлен') and row['issue']
