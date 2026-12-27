import base64
import json
import os
import time
from pathlib import Path

import pytest

pytest.importorskip('gi')
pytestmark = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='Real GTK display required')

import app as module
from layout_check import parts


def pump():
    deadline = time.monotonic() + .15
    while time.monotonic() < deadline:
        while module.GLib.MainContext.default().iteration(False):
            pass
        time.sleep(.005)


@pytest.mark.parametrize('ru', [True, False])
def test_real_picker_has_two_nodes_with_distinct_metrics_and_exact_connection(monkeypatch, ru):
    module.Adw.init()
    application = module.App(smoke=True)
    connections = []
    class Owner:
        def connect(self, target, driver, *, transport):
            connections.append((target, transport))
    class Driver:
        def profiles(self):
            return []
    try:
        application.ru = ru
        application.driver = Driver()
        application.active = False
        application.friends_registered = True
        application.friends_owner_class = lambda *_: Owner()
        callbacks = []
        monkeypatch.setattr(application, 'submit', lambda callback, *args, **kwargs: callbacks.append(callback))
        application.present()
        pump()
        assert application.route_target() == 'nl-amsterdam-1'
        assert application.country.get_model().get_n_items() == len(module.GATEWAY_TARGETS) and 'ru' not in module.GATEWAY_TARGETS
        application.all_loads={target:dict(country=target,percent=percent,cpu=percent,rx=5,tx=2,capacity=5000,
            estimated=True,capacity_basis='operator-assumed-capacity',observed_at=time.time())
            for target,percent in zip(module.EXPLICIT_GATEWAYS,(23,7))}
        for target in module.EXPLICIT_GATEWAYS:
            index=module.GATEWAY_TARGETS.index(target)
            application.country.set_selected(index)
            application.route_changed()
            pump()
            assert application.route_target() == target
            assert application.country_label(target) == ('Амстердам ' if ru else 'Amsterdam ') + target[-1]
            assert application.route_options['gateway_id'] == target and application.route_options['country'] == 'nl'
            assert application.load_key() == 'gateway:'+target
            application.load_ident=application.load_key()
            application.load_sample=application.all_loads[target]
            application.render_server_load()
            assert ('23%' if target.endswith('1') else '7%') in application.load_label.get_text()
            assert '5000' in application.load_label.get_tooltip_text()
            # The list shows every server with a load of its own and marks the chosen one.
            application.cover('server')
            pump()
            rows = {row.get_label(): row for row in parts(application.holder, module.Line)}
            names = [('Амстердам ' if ru else 'Amsterdam ') + number for number in '12']
            assert [name for name in rows if name in names] == names
            shares = [[word for text in parts(rows[name], module.Gtk.Label) for word in text.get_text().split() if '%' in word] for name in names]
            assert shares == [['≈23%'], ['≈7%']]
            assert [name for name in rows if rows[name].has_css_class('chosen')] == [names[int(target[-1]) - 1]]
            application.uncover()
            pump()
            application.toggle_vpn()
            callbacks.pop()()
            assert connections[-1] == (target, 'awg')
        render = os.environ.get('FC_SELECTION_RENDER_DIR')
        if render:
            from gi.repository import Gsk
            paintable = module.Gtk.WidgetPaintable.new(application.window.get_content())
            deadline = time.monotonic() + 3
            node = None
            while node is None and time.monotonic() < deadline:
                pump()
                snapshot = module.Gtk.Snapshot()
                paintable.snapshot(snapshot, application.window.get_width(), application.window.get_height())
                node = snapshot.to_node()
            assert application.window.get_mapped() and node is not None
            renderer = Gsk.Renderer.new_for_surface(application.window.get_surface())
            try:
                destination = Path(render) / ('selection-' + ('ru' if ru else 'en') + '-' + os.environ.get('GDK_SCALE', '1') + '.png')
                assert renderer.render_texture(node, None).save_to_png(str(destination))
            finally:
                renderer.unrealize()
        monkeypatch.setattr(application, 'transport_id', lambda: 'auto')
        application.toggle_vpn()
        assert not callbacks and len(connections) == 2
        assert 'AWG' in application.detail_text
        application.configure_gateway_picker()
        application.route_changed()
        assert [application.country.get_model().get_string(index) for index in range(application.country.get_model().get_n_items())]==['nl']
        assert application.route_target()=='nl'
        assert application.load_key()=='country:nl'
        monkeypatch.setattr(application,'transport_id',lambda:'tcp')
        application.route_changed()
        assert application.country.get_model().get_n_items()==len(module.GATEWAY_TARGETS)
        assert application.route_target()=='nl-amsterdam-2'
        assert application.route_options['gateway_id']=='nl-amsterdam-2'
    finally:
        application.busy = False
        application.close(True)
        pump()


VECTORS = json.loads((Path(__file__).resolve().parents[3] / 'tests/vectors/server-list-v1.json').read_bytes())


def listed(name):
    """A list of the shared vectors, verified as the window verifies one."""
    from provisioning import server_list
    sample = next(sample for sample in VECTORS['lists'] if sample['name'] == name)
    return server_list.verify_list(sample['envelope'], base64.b64decode(VECTORS['anchor']))


def shares(application, names):
    rows = {row.get_label(): row for row in parts(application.holder, module.Line)}
    return {name: [word for text in parts(rows[name], module.Gtk.Label) for word in text.get_text().split() if '%' in word] for name in names}, \
        [name for name in rows if rows[name].has_css_class('chosen')]


@pytest.mark.parametrize('ru', [True, False])
def test_the_servers_of_the_list_are_offered_named_placed_loaded_and_connected(monkeypatch, ru):
    module.Adw.init()
    module.offer(listed('three-servers'))
    application = module.App(smoke=True)
    connections = []
    class Owner:
        def connect(self, target, driver, *, transport):
            connections.append((target, transport))
    class Driver:
        def profiles(self):
            return []
    try:
        application.ru = ru
        application.driver = Driver()
        application.active = False
        application.friends_registered = True
        application.friends_owner_class = lambda *_: Owner()
        callbacks = []
        monkeypatch.setattr(application, 'submit', lambda callback, *args, **kwargs: callbacks.append(callback))
        application.present()
        pump()
        frankfurt, first, second = ('Франкфурт', 'Амстердам 1', 'Амстердам 2') if ru else ('Frankfurt', 'Amsterdam 1', 'Amsterdam 2')
        assert application.keys_of(application.country) == ['nl-amsterdam-1', 'nl-amsterdam-2', 'de-frankfurt-1'] and application.route_target() == 'nl-amsterdam-1'
        # The names and the countries come from the list; the two built-in servers keep the words of the window.
        assert application.city_name('de-frankfurt-1') == frankfurt and application.city_name('nl-amsterdam-1') == first and application.city_name('nl') == ('Амстердам' if ru else 'Amsterdam')
        assert application.where('de-frankfurt-1') == ('Германия' if ru else 'Germany') and application.where('nl-amsterdam-2') == ('Нидерланды' if ru else 'Netherlands')
        assert application.where('nl') == ('Назначенный сервер' if ru else 'Assigned server') and application.where('ru') == ''
        assert module.server_place('de-frankfurt-1') is not None and module.server_place('de-frankfurt-1') != module.AMSTERDAM and module.server_place('nl-amsterdam-2') == module.AMSTERDAM
        # Frankfurt is picked in the sheet, as a person does.
        application.cover('server')
        pump()
        rows = {row.get_label(): row for row in parts(application.holder, module.Line)}
        assert [name for name in (first, second, frankfurt) if name in rows] == [first, second, frankfurt]
        rows[frankfurt].emit('clicked')
        pump()
        assert application.route_target() == 'de-frankfurt-1' and not application.sheet
        assert application.load_key() == 'server:de-frankfurt-1' and application.server_name == frankfurt and application.city == module.server_place('de-frankfurt-1')
        assert application.route_options['gateway_id'] == 'de-frankfurt-1' and application.route_options['country'] == 'de'
        # The load of every server of the list.
        now = time.time()
        application.all_loads = {target: dict(country=target, percent=percent, cpu=percent, rx=1, tx=1, capacity=1000, estimated=False, capacity_basis='configured', observed_at=now)
                                 for target, percent in (('de-frankfurt-1', 60), ('nl-amsterdam-2', 20))}
        application.load_ident = application.load_key()
        application.load_sample = application.all_loads['de-frankfurt-1']
        application.render_server_load()
        assert '60%' in application.load_label.get_text() and frankfurt in application.load_label.get_tooltip_text()
        application.cover('server')
        pump()
        loads, chosen = shares(application, (first, second, frankfurt))
        assert loads == {first: [], second: ['20%'], frankfurt: ['60%']} and chosen == [frankfurt]
        application.uncover()
        pump()
        # The connection goes to the server of the list with the chosen way.
        application.toggle_vpn()
        callbacks.pop()()
        assert connections == [('de-frankfurt-1', 'awg')]
        monkeypatch.setattr(application, 'transport_id', lambda: 'mesh')
        application.toggle_vpn()
        assert not callbacks and len(connections) == 1 and 'AWG' in application.detail_text and ('Амстердам' if ru else 'Amsterdam') not in application.detail_text
        monkeypatch.setattr(application, 'transport_id', lambda: 'awg')
        application.detail_text = ''
        # A list that still names the chosen server: nothing is said.
        module.offer(listed('one-server'))
        application.list_changed()
        pump()
        assert application.keys_of(application.country) == ['de-frankfurt-1'] and application.route_target() == 'de-frankfurt-1' and application.detail_text == ''
        # The chosen server leaves the list: the first server is chosen and the window says so once.
        module.offer(listed('three-servers'))
        application.list_changed()
        pump()
        application.pick(application.country, 'nl-amsterdam-2')
        pump()
        assert application.route_target() == 'nl-amsterdam-2'
        module.offer(listed('one-server'))
        application.list_changed()
        pump()
        assert application.route_target() == 'de-frankfurt-1' and application.route_options['gateway_id'] == 'de-frankfurt-1'
        assert application.detail_text == ('Выбранный раньше сервер больше не предлагается. Вместо него выбран Франкфурт.' if ru else
                                           'The server chosen before is no longer offered. Frankfurt is chosen instead.')
        # Without a list the two built-in servers are offered, as before.
        module.offer(None)
        application.list_changed()
        pump()
        assert application.keys_of(application.country) == list(module.GATEWAY_TARGETS) and application.route_target() == 'nl-amsterdam-1'
        assert application.detail_text.endswith('Амстердам 1.' if ru else 'Amsterdam 1 is chosen instead.') and application.load_key() == 'gateway:nl-amsterdam-1'
        assert module.server_place('de-frankfurt-1') is None and application.city_name('de-frankfurt-1') == 'de-frankfurt-1' and application.where('de-frankfurt-1') == ('Германия' if ru else 'Germany')
    finally:
        module.offer(None)
        application.busy = False
        application.close(True)
        pump()
