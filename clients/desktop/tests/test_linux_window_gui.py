"""The window of the Linux program under a real mouse and a real keyboard.

The service of the VPN and the registration only keep notes here: nothing is connected and no server is asked.
"""
import json
import os
import threading

import pytest

pytest.importorskip('gi')
pytestmark = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='Real GTK display required')

import app as module
from app import Gdk, GLib, Gtk, INNER, MAIN, px
from layout_check import parts
from mouse import ENTER, ESCAPE, SPACE, TAB, Input, wait, wait_for

LINK = 'https://185.251.89.19:8443/invite/#' + '0123456789abcdef' * 4
SHORT = LINK.replace('/invite/', '/i/')     # The service has given out links in this form too.


class Driver:
    """The system part of the VPN."""

    def __init__(self):
        self.on, self.calls = False, []

    def profiles(self):
        return [('fcawg1', 'AWG 3.1')] if self.on else []

    def active(self, _):
        return self.on

    def healthy(self, _):
        return True

    def disconnect(self, _):
        self.calls.append('off')
        self.on = False


class Owner:
    """The registration of this computer."""
    driver, refusal, gate, tokens = None, None, None, []

    def __init__(self, *_):
        pass

    def recover(self, _):
        pass

    def cached_support_id(self):
        return 'FC-7K3M-Q9TR'

    def register(self, token):
        Owner.tokens.append(token)
        if Owner.refusal:
            raise RuntimeError(Owner.refusal)

    def connect(self, target, driver, *, transport):
        driver.calls.append((target, transport))
        if Owner.gate is not None:
            Owner.gate.wait(10)
        driver.on = True

    def referral(self):
        return dict(url=LINK, pool_limit=500, remaining=3)


@pytest.fixture
def start(monkeypatch, tmp_path):
    """Starts the program as a person does; its files lie in a folder of the test."""
    module.Adw.init()
    settings, windows = Gtk.Settings.get_default(), []
    usual = settings.get_property('gtk-xft-dpi')
    settings.set_property('gtk-enable-animations', False)
    for name, folder in (('HOME', ''), ('XDG_CONFIG_HOME', '.config'), ('XDG_STATE_HOME', '.local/state'), ('XDG_DATA_HOME', '.local/share')):
        monkeypatch.setenv(name, str(tmp_path / folder))
    monkeypatch.setattr(module.sys, 'argv', ['app.py'])
    monkeypatch.setattr(module.App, 'refresh_load', lambda self: GLib.SOURCE_CONTINUE)
    import messenger_window
    monkeypatch.setattr(messenger_window.MessengerPane, 'resume_existing', lambda self: GLib.SOURCE_REMOVE)
    import provisioning.friends_owner
    monkeypatch.setattr(provisioning.friends_owner, 'FriendsOwner', Owner)
    Owner.refusal, Owner.gate, Owner.tokens = None, None, []

    def begin(ru=True, **options):
        driver = Driver()
        monkeypatch.setattr(module, 'backend', lambda: driver)
        app = module.App(**options)
        app.wires = driver
        if ru is not None:
            app.ru = app.system_ru = ru
        app.meter.take = lambda: None
        app.meter.kind = 'wire'
        app.present()
        if app.driver is None and not app.busy:     # A start for a check asks nobody by itself.
            app.submit(app.initialize, 'initialized')
        wait_for(lambda: app.driver is driver and not app.busy)
        wait(.1)
        windows.append(app)
        return app
    yield begin
    if Owner.gate is not None:
        Owner.gate.set()
    for app in windows:
        wait_for(lambda: not app.busy)
        app.close(True)
        wait_for(lambda: app.closed)
    settings.set_property('gtk-xft-dpi', usual)


@pytest.fixture
def hand():
    """The mouse and the keyboard."""
    pointer = Input()
    yield pointer
    pointer.close()


def go(app, page):
    app.select_page(page)
    wait(.1)


def pressable(app):
    """All parts that the keyboard has to reach now."""
    def reachable(widget):
        while widget is not None:
            if not widget.get_can_focus():
                return False
            widget = widget.get_parent()
        return True
    return [part for part in parts(app.window, Gtk.Widget)
            if part.get_focusable() and part.is_sensitive() and reachable(part) and not isinstance(part, (Gtk.ScrolledWindow, Gtk.Window))]


@pytest.mark.parametrize('simple', [False, True])
def test_the_round_button_answers_inside_its_circle_only(start, hand, simple):
    app = start()
    if simple:
        app.simplify(True)
        wait(.1)
    dial, corner = app.gauge, lambda part, right, down: (dial.get_width() / 2 + right * part * px(dial.radius), dial.get_height() / 2 + down * part * px(dial.radius))
    for right in (-1, 1):
        for down in (-1, 1):
            hand.click(dial, *corner(.9, right, down))      # Just beside the outer ring.
    assert app.wires.calls == [] and app.stand == 'off'
    hand.click(dial, *corner(.8, 1, -1))
    wait_for(lambda: app.stand == 'on')
    assert app.wires.calls == [('nl-amsterdam-1', 'awg')] and app.status.get_text() == 'VPN включён'
    hand.click(dial)
    wait_for(lambda: app.stand == 'off')
    assert app.wires.calls == [('nl-amsterdam-1', 'awg'), 'off'] and app.status.get_text() == 'VPN выключен'


@pytest.mark.parametrize('key', [SPACE, ENTER])
def test_the_keyboard_stands_on_the_round_button_first(start, hand, key):
    app = start()
    hand.move(app.window, 5, 5)
    assert app.window.get_focus() is app.gauge
    hand.key(key)
    wait_for(lambda: app.stand == 'on')
    assert app.wires.calls == [('nl-amsterdam-1', 'awg')]


def test_nothing_is_pressed_twice_while_it_connects(start, hand):
    app = start()
    Owner.gate = threading.Event()
    hand.click(app.gauge)
    wait_for(lambda: app.stand == 'busy' and app.wires.calls)
    assert app.status.get_text() == 'Подключение'
    hand.click(app.gauge, times=3)
    assert len(app.wires.calls) == 1
    Owner.gate.set()
    wait_for(lambda: app.stand == 'on')
    wait(.2)
    assert len(app.wires.calls) == 1 and app.stand == 'on'


def test_diagnostics_name_the_installed_version(start, monkeypatch):
    import backend
    monkeypatch.setattr(backend, 'CANDIDATE_VERSION', '0.2.12~l03.2.17')
    app = start()
    # The service takes three numbers only, so the mark of the internal build is left out.
    assert app.version == '0.2.12~l03.2.17' and json.loads(app.diagnostics.export(app.diagnostics.environment()))['ring']['app_version'] == '0.2.12'


def test_the_window_says_how_long_mesh_takes(start):
    app = start()
    app.service_starting = True
    app.mesh_state = {'state': 'CONNECTING', 'desired_connected': True}
    assert 'паролем' in app.message()[1] and 'паролем' in app.easier()[1]
    app.service_starting = False
    app.accept_mesh_state({'state': 'CONNECTING', 'desired_connected': True})
    since = app.mesh_since
    assert since is not None and 'до минуты' in app.message()[1] and app.cancellable
    app.accept_mesh_state({'state': 'RESTORING', 'desired_connected': True})
    assert app.mesh_since == since      # Another attempt belongs to the same wait.
    app.mesh_since -= 90
    app.paint()
    assert 'прошло 90 с' in app.message()[1] and 'прошло 90 с' in app.easier()[1]
    app.accept_mesh_state({'state': 'CONNECTED', 'desired_connected': True})
    assert app.mesh_since is None and app.stand == 'on'
    app.accept_mesh_state({'state': 'FAILED', 'desired_connected': True, 'reason': 'NETWORK_SETUP_FAILED'})
    app.watch()
    assert app.stand == 'failed' and 'Tailscale' in app.message()[1]
    app.accept_mesh_state({'state': 'DISCONNECTED', 'desired_connected': False})
    app.paint()


@pytest.mark.parametrize('simple', [False, True])
def test_the_switch_of_the_modes_turns_once(start, hand, simple):
    """By the knob, by its words, and by the keyboard."""
    app = start()
    if simple:
        app.simplify(True)
        wait(.1)
    caption = next(label for label in parts(app.window, Gtk.Label) if label.get_text() == 'Простой режим')
    for press in (lambda: hand.click(app.flip), lambda: hand.click(caption_now(app)), lambda: (app.window.set_focus(app.flip), hand.key(SPACE))):
        before = app.simple
        press()
        wait_for(lambda: app.simple is not before)
        wait(.3)
        assert app.simple is not before and app.flip.get_active() is app.simple
    assert caption.get_text() == 'Простой режим'


def caption_now(app):
    return next(label for label in parts(app.window, Gtk.Label) if label.get_text() == 'Простой режим')


def test_the_switch_in_a_row_turns_once(start, hand):
    """A press on the row, on the switch in it, and on the keyboard."""
    app = start()
    go(app, 'look')
    toggle = app.spots['motion']
    row = toggle.get_ancestor(module.Line)
    asked = []
    toggle.connect('notify::active', lambda *_: asked.append(toggle.get_active()))
    for press in (lambda: hand.click(row, 60, None), lambda: hand.click(toggle), lambda: (app.window.set_focus(toggle), hand.key(SPACE)), lambda: hand.key(ENTER)):
        before = app.motion
        asked.clear()
        press()
        wait(.2)
        assert app.motion is not before and asked == [app.motion] and toggle.get_state() is app.motion


@pytest.mark.parametrize('simple', [False, True])
def test_tab_visits_everything_that_can_be_pressed(start, hand, simple):
    app = start()
    if simple:
        app.simplify(True)
        wait(.1)
    hand.move(app.window, 5, 5)
    for page in ('status',) if simple else (*MAIN, *INNER):
        if page == 'messenger':
            continue        # The chats have tests of their own.
        go(app, page)
        expected, visited, part = pressable(app), [], app.window.get_focus()
        assert len(expected) > 3
        while part not in visited and len(visited) < 40:
            visited.append(part)
            found, box = part.compute_bounds(app.window)
            assert found and box.get_y() >= 0 and box.get_y() + box.get_height() <= px(app.high) + 1, (page, part.get_name(), box.get_y())
            hand.key(TAB)
            part = app.window.get_focus()
        assert part is visited[0], page
        # A page where nothing can be pressed now takes the keyboard itself: the arrow keys scroll it then.
        visited = [part for part in visited if part is not app.scroll]
        assert len(set(visited)) == len(visited) and set(visited) == set(expected), (page, [part for part in expected if part not in visited])


def spot_of(app, name, key):
    """A row of the sheet that is open."""
    return next(row for row in parts(app.holder, module.Line) if row.get_label() == key)


@pytest.mark.parametrize('name, row, other', [('server', 'Амстердам 2', 'nl-amsterdam-2'), ('mode', 'TCP REALITY', 'tcp')])
def test_a_sheet_keeps_the_keyboard_and_gives_it_back(start, hand, name, row, other):
    app = start()
    opener = app.spots['pick-' + name]
    chosen = app.route_target if name == 'server' else app.transport_id
    first = chosen()
    # Escape, the cross and a press beside the sheet choose nothing.
    for close in (lambda: hand.key(ESCAPE), lambda: hand.click(next(part for part in parts(app.holder, module.Bare))), lambda: hand.click(app.veil, 100, 60)):
        hand.click(opener)
        wait_for(lambda: app.sheet == name)
        inside = pressable(app)
        assert app.window.get_focus() in inside and all(part.is_ancestor(app.holder) for part in inside)
        for _ in range(len(inside) + 1):
            hand.key(TAB)
            assert app.window.get_focus() in inside
        close()
        wait_for(lambda: not app.sheet)
        assert app.window.get_focus() is opener and chosen() == first
    app.window.set_focus(opener)
    hand.key(ENTER)
    wait_for(lambda: app.sheet == name)
    hand.click(spot_of(app, name, row))
    wait_for(lambda: not app.sheet)
    assert chosen() == other and app.window.get_focus() is opener and app.wires.calls == []


def test_the_lists_of_the_simple_mode_open_and_close_with_their_field(start, hand):
    app = start()
    app.simplify(True)
    wait(.1)
    server, mode = app.spots['field-server'], app.spots['field-mode']
    hand.click(server)
    wait_for(lambda: app.sheet == 'server')
    hand.click(mode)
    wait_for(lambda: app.sheet == 'mode')
    hand.click(mode)
    wait_for(lambda: not app.sheet)
    hand.click(server)
    wait_for(lambda: app.sheet == 'server')
    hand.click(spot_of(app, 'server', 'Амстердам 2'))
    wait_for(lambda: not app.sheet)
    assert app.route_target() == 'nl-amsterdam-2' and app.spots['field-server'].value.get_text() == 'Амстердам 2'


@pytest.mark.parametrize('page', ['status', 'route'])
def test_another_server_while_the_vpn_is_on_connects_again(start, hand, page):
    app = start()
    hand.click(app.gauge)
    wait_for(lambda: app.stand == 'on')
    go(app, page)
    if page == 'status':
        hand.click(app.spots['pick-server'])
        wait_for(lambda: app.sheet == 'server')
        row = spot_of(app, 'server', 'Амстердам 2')
    else:
        row = next(part for part in parts(app.pages['route'][0], module.Line) if part.get_label() == 'Амстердам 2')
    hand.click(row, 40, None)
    wait_for(lambda: len(app.wires.calls) == 3 and app.stand == 'on')
    assert app.wires.calls == [('nl-amsterdam-1', 'awg'), 'off', ('nl-amsterdam-2', 'awg')]
    assert app.route_target() == 'nl-amsterdam-2' and app.switching is None and not app.sheet


def test_the_ways_through_the_pages(start, hand):
    """The menu, the lines of the settings, the way back and Escape."""
    app = start()
    for page in ('route', 'settings', 'status'):
        hand.click(app.nav[page])
        assert app.page == page and app.window.get_focus() is app.nav[page]
    hand.click(app.dashboard_map)
    assert app.page == 'route'
    hand.key(ESCAPE)
    assert app.page == 'status' and app.window.get_focus() is app.gauge
    hand.click(app.nav['settings'])
    for page in ('sub', 'conn', 'voice', 'look', 'help', 'about', 'invite'):
        for back in (lambda: hand.click(app.spots['back']), lambda: hand.key(ESCAPE), lambda: hand.key(ENTER)):
            hand.click(app.spots['open-' + page], 100, None)
            wait_for(lambda: app.page == page)
            assert app.window.get_focus() is app.spots['back'] and app.scroll.get_vadjustment().get_value() == 0
            back()
            wait_for(lambda: app.page == 'settings')
            assert app.window.get_focus() is app.spots['open-' + page]
    hand.key(ESCAPE)
    assert app.page == 'status'


def test_what_the_person_chose_is_kept_for_the_next_start(start, hand, tmp_path):
    folder = tmp_path / '.config/family-connect'
    language, look, route = folder / 'ui-language', folder / 'look.json', folder / 'route.json'
    app = start(ru=False)
    assert not language.exists() and not look.exists() and not app.simple and app.motion
    go(app, 'look')
    hand.click(app.spots['tongue-ru'])
    assert language.read_text() == 'ru' and app.word(module.TITLES['look']) == 'Вид'
    assert app.window.get_focus() is app.spots['tongue-ru'], 'the page is made anew, the keyboard stays'
    hand.click(app.spots['tongue-en'])
    assert language.read_text() == 'en' and [button.get_label() for button in app.nav.values()] == ['Home', 'Chats', 'Route', 'Settings']
    hand.click(app.spots['motion'])
    wait(.1)
    assert json.loads(look.read_text()) == dict(view='full', motion=False, place=False)
    app.pick(app.country, 'nl-amsterdam-2')
    app.pick(app.protocol, 'tcp')
    hand.click(app.spots['mode-simple'])
    wait(.1)
    assert json.loads(look.read_text()) == dict(view='simple', motion=False, place=False) and app.easy
    again = start(ru=None)
    assert not again.ru and again.simple and not again.motion and again.easy and not again.placed
    assert (again.route_target(), again.transport_id()) == ('nl-amsterdam-2', 'tcp')
    again.simplify(False)
    go(again, 'look')
    hand.click(again.spots['tongue-system'])
    assert not language.exists() and again.ru is again.system_ru and again.tongue == 'system'
    # A broken or a foreign file changes nothing and stops nothing.
    for content in (b'', b'[]', b'{"view": 3, "motion": "no", "place": "yes"}', b'{' * 5000, b'\xff\xfe'):
        look.write_bytes(content)
        again.simple, again.motion, again.placed = False, True, False
        again.recall()
        assert (again.simple, again.motion, again.placed) == (False, True, False)
    assert route.exists() and stat_of(folder) == ['look.json', 'route.json'], stat_of(folder)


def stat_of(folder):
    return sorted(path.name for path in folder.iterdir())


def test_a_check_leaves_no_files(start, hand, tmp_path):
    app = start(smoke=True)
    go(app, 'look')
    for spot in ('tongue-en', 'motion', 'mode-simple'):
        hand.click(app.spots[spot])
    app.pick(app.country, 'nl-amsterdam-2')
    app.flip_place()
    wait(.1)
    assert app.simple and not app.motion and not app.ru and app.placed
    assert not [path for path in tmp_path.rglob('*') if path.is_file()]


def test_another_text_size_keeps_the_conversation(start, hand):
    from messenger_fixture import ChatFixture
    app, fixture = start(smoke=True), ChatFixture()
    pane, settings = app.chat_pane, Gtk.Settings.get_default()
    ready = lambda: not (pane.busy or pane.network_busy or pane.voice.busy)
    pane.owner_factory = lambda: fixture
    app.select_page('messenger')
    pane.activate(True, True)
    wait_for(lambda: ready() and pane.owner is not None)
    pane.conversation(fixture.cards[0])
    wait_for(ready)
    pane.compose.set_text('Начатое сообщение')
    app.window.set_focus(pane.compose)
    pane.compose.get_buffer().place_cursor(pane.compose.get_buffer().get_iter_at_offset(7))
    for scale in (1.5, 1):
        settings.set_property('gtk-xft-dpi', round(98304 * scale))
        wait_for(lambda: app.provided == scale)
        wait_for(lambda: app.window.get_width() == px(380) and app.window.get_height() == px(app.high))
        wait_for(ready)
        assert app.page == 'messenger' and pane.get_mapped() and pane.peer['address'] == fixture.cards[0]['address']
        assert pane.compose.get_text() == 'Начатое сообщение' and app.window.get_focus() is pane.compose
        assert pane.compose.get_buffer().get_property('cursor-position') == 7
        assert len([part for part in parts(pane, Gtk.Label) if 'Возьму термос' in part.get_text()]) == 1
    app.speak('en')
    wait_for(lambda: ready() and pane.header_menu.get_label() == 'Options')
    wait(.2)
    assert pane.compose.get_text() == 'Начатое сообщение' and app.window.get_focus() is pane.compose
    assert not [call for call in fixture.calls if call[0] == 'queue']


@pytest.mark.parametrize('scale', [1, 1.25, 1.5])
def test_the_code_for_a_friend_is_read_by_another_program(start, tmp_path, scale):
    from gi.repository import GdkPixbuf
    from mesh_ui_check import capture
    from test_friends_qr import decoded
    app = start()
    Gtk.Settings.get_default().set_property('gtk-xft-dpi', round(98304 * scale))
    wait_for(lambda: app.provided == scale)
    go(app, 'invite')
    wait_for(lambda: app.friends_window is not None and app.friends_window.picture.get_mapped())
    wait(.2)
    capture(app, tmp_path / 'page.png')
    page = GdkPixbuf.Pixbuf.new_from_file(str(tmp_path / 'page.png'))
    width, height, step, stride, data = page.get_width(), page.get_height(), page.get_n_channels(), page.get_rowstride(), page.get_pixels()
    assert (width, height) == (px(380) * app.window.get_scale_factor(), px(app.high) * app.window.get_scale_factor())
    grey = bytes(data[row * stride + column * step + 1] for row in range(height) for column in range(width))
    assert decoded(grey, width, height) == LINK


def test_a_question_before_the_window_closes_over_a_running_vpn(start, hand):
    app = start()
    close = app.spots['quit']
    hand.click(app.gauge)
    wait_for(lambda: app.stand == 'on')
    for stay in (lambda: hand.key(ESCAPE), lambda: hand.click(app.confirmation.cancel_button), lambda: hand.click(app.veil, 100, 60)):
        hand.click(close)
        wait_for(lambda: app.confirmation is not None)
        assert app.confirmation.title == 'Закрыть окно?' and 'VPN продолжит работать' in ''.join(label.get_text() for label in parts(app.confirmation, Gtk.Label))
        stay()
        wait_for(lambda: app.confirmation is None and not app.sheet)
        assert not app.closed and app.window.get_mapped()
    hand.click(close)
    wait_for(lambda: app.confirmation is not None)
    hand.click(app.confirmation.accept_button)
    wait_for(lambda: app.closed)
    assert app.wires.on and app.wires.calls == [('nl-amsterdam-1', 'awg')], 'the VPN goes on'


def test_the_window_closes_at_once_without_a_vpn(start, hand):
    app = start()
    hand.click(app.spots['quit'])
    wait_for(lambda: app.closed)
    assert app.wires.calls == []


def test_the_globe_is_turned_by_the_mouse_and_by_the_keys(start, hand):
    app = start()
    go(app, 'route')
    globe, view = app.globe, app.route_map
    at = lambda: (round(globe.now.lon, 3), round(globe.now.tilt, 3))
    home, middle = at(), (view.get_width() / 2, view.get_height() / 2)
    hand.drag(view, middle, (middle[0] + 40, middle[1] + 10), (middle[0] + 80, middle[1] + 20))
    turned = at()
    assert turned != home
    hand.click(view, *middle, times=2)
    wait_for(lambda: at() == home)
    app.window.set_focus(view)
    for key in (Gdk.KEY_Left, Gdk.KEY_Up):
        before = at()
        hand.key(key)
        assert at() != before
    hand.key(ENTER)
    wait_for(lambda: at() == home)
    hand.drag(view, (4, 4), (60, 30))
    assert at() == home, 'beside the ball nothing turns'


def test_an_invitation_is_refused_and_then_accepted(start, hand):
    Owner.refusal = 'access_rejected'
    app = start()
    assert app.stand == 'closed' and app.gauge.get_tooltip_text() == 'Получить доступ'
    hand.click(app.gauge)
    wait_for(lambda: app.sheet == 'enter')
    field, go_on = next(iter(parts(app.holder, Gtk.Entry))), next(iter(parts(app.holder, module.Key)))
    said = lambda: [label.get_text() for label in parts(app.holder, Gtk.Label) if label.has_css_class('fc-text-coral')]
    field.set_text('https://example.org/#' + 'a' * 64)
    asked = len(Owner.tokens)
    hand.click(go_on)
    assert len(said()) == 1 and 'полную ссылку' in said()[0] and len(Owner.tokens) == asked, 'a wrong link is not sent'
    field.set_text(SHORT)
    app.window.set_focus(field)
    hand.key(ENTER)
    wait_for(lambda: len(Owner.tokens) == asked + 1 and not app.busy and said())
    assert Owner.tokens[-1] == LINK[-64:] and app.sheet == 'enter' and field.get_text() == SHORT
    Owner.refusal = None
    hand.click(go_on)
    wait_for(lambda: not app.sheet and not app.busy)
    assert app.stand == 'off' and Owner.tokens[-1] == LINK[-64:] and app.detail_text.startswith('Доступ готов') and app.link_text == ''


def test_the_saved_list_and_the_saved_server_are_read_at_the_start(start, monkeypatch, tmp_path):
    """The list is kept between starts; a saved server that the list does not name gives way to the first server, said once."""
    import base64
    import httpx
    from pathlib import Path
    from provisioning import server_list_store
    vectors = json.loads((Path(__file__).resolve().parents[3] / 'tests/vectors/server-list-v1.json').read_bytes())
    answers = {}
    route = lambda request: httpx.Response(200, json=answers[request.url.path]) if request.url.path in answers else httpx.Response(404)
    factory = lambda: httpx.Client(base_url='https://stand.invalid', transport=httpx.MockTransport(route))
    folder = tmp_path / '.local/share/family-connect'
    monkeypatch.setattr(module, 'server_list_store', lambda: server_list_store.ServerListStore(folder, base64.b64decode(vectors['anchor']), http_factory=factory))
    saved = tmp_path / '.config/family-connect/route.json'
    saved.parent.mkdir(parents=True)
    saved.write_text(json.dumps(dict(country='de', transport='awg', mesh_profile='P0', gateway_id='de-frankfurt-1')))
    # No list has been seen yet: the saved server is not offered.
    app = start()
    assert app.keys_of(app.country) == list(module.GATEWAY_TARGETS) and app.route_target() == 'nl-amsterdam-1'
    assert app.detail_text == 'Выбранный раньше сервер больше не предлагается. Вместо него выбран Амстердам 1.'
    assert json.loads(saved.read_text())['gateway_id'] == 'nl-amsterdam-1'
    # The list arrives while the window is open: Frankfurt is offered, the choice stays.
    answers['/status/servers.json'] = next(sample for sample in vectors['lists'] if sample['name'] == 'three-servers')['envelope']
    app.refresh_list()
    wait_for(lambda: not app.list_pending)
    wait(.1)
    assert app.keys_of(app.country) == ['nl-amsterdam-1', 'nl-amsterdam-2', 'de-frankfurt-1'] and app.route_target() == 'nl-amsterdam-1'
    assert (folder / 'server-list.json').is_file() and app.list_next > 0
    go(app, 'route')
    assert next(part for part in parts(app.pages['route'][0], module.Line) if part.get_label() == 'Франкфурт') is not None
    app.pick(app.country, 'de-frankfurt-1')
    wait(.1)
    assert app.route_target() == 'de-frankfurt-1' and app.server_name == 'Франкфурт' and json.loads(saved.read_text())['gateway_id'] == 'de-frankfurt-1'
    # The next start reads the saved list and keeps the choice.
    again = start()
    assert again.keys_of(again.country) == ['nl-amsterdam-1', 'nl-amsterdam-2', 'de-frankfurt-1']
    assert again.route_target() == 'de-frankfurt-1' and again.server_name == 'Франкфурт' and again.detail_text == ''
    # A damaged list offers the built-in servers; the saved choice moves and the window says so once.
    (folder / 'server-list.json').write_bytes(b'{')
    third = start()
    assert third.keys_of(third.country) == list(module.GATEWAY_TARGETS) and third.route_target() == 'nl-amsterdam-1'
    assert third.detail_text.startswith('Выбранный раньше сервер больше не предлагается')
