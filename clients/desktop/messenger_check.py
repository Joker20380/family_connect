"""Ubuntu GTK/Xvfb UX evidence; only synthetic in-memory conversations."""
import json
from pathlib import Path
import sys

from app import Adw, App, Gtk
from layout_check import parts, settled_size, whole_text
from mesh_ui_check import capture, pump

sys.path.insert(0, str(Path(__file__).parent / 'tests'))
from messenger_fixture import ChatFixture
from test_messenger_ux import bubbles_of, settle


def main(destination, scale):
    destination.mkdir(parents=True, exist_ok=False)
    Adw.init()
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
    Gtk.Settings.get_default().set_property('gtk-enable-animations', False)
    Gtk.Settings.get_default().set_property('gtk-xft-dpi', round(96 * scale * 1024))
    fixture = ChatFixture()
    fixture.messages[0]['text'] = 'Привет! :) *LOL* @}->-- *DANCE*\nОбычный текст и Unicode 🙂'
    app = App(smoke=True)
    app.ru = True
    app.paint()
    window = app.window
    pane = app.chat_pane
    pane.owner_factory = lambda: fixture
    app.present()
    size = settled_size(window)
    capture(app, destination / 'status.png')
    app.select_page('messenger')
    pane.activate(True, True)
    settle(pane)
    pane.conversation(fixture.cards[0])
    settle(pane)
    pump(.3)
    sizes = {}
    def shot(name):
        pump(.3)
        # Everything stays in one window of one size: menus, questions and the smileys lie over the page.
        assert len([item for item in Gtk.Window.get_toplevels() if item.get_visible()]) == 1
        assert app.window is window
        sizes[name] = [window.get_width(), window.get_height()]
        assert tuple(sizes[name]) == size
        assert pane.composer_box.get_mapped() if pane.screen == 'conversation' else True
        for label in parts(app.small or pane, Gtk.Label):
            assert whole_text(label), (name, label.get_text())
        capture(app, destination / (name + '.png'))
    def leave():
        app.leave()
        pump(.2)
        assert app.small is None and pane.get_mapped()
    shot('conversation')
    pane.emoji_button.emit('clicked')
    pump(.3)
    assert pane.smileys.get_mapped() and len(pane.smileys.buttons) == 49
    shot('icq-picker')
    leave()
    bubbles_of(pane)[2].open_menu()
    shot('message-menu')
    app.small.keys['delete'].emit('clicked')
    shot('question')
    leave()
    pane.header_menu.emit('clicked')
    shot('conversation-menu')
    leave()
    pane.contacts()
    settle(pane)
    assert not pane.detail.get_mapped()
    shot('contacts')
    pane.list_menu()
    shot('list-menu')
    leave()
    fixture.cards = []
    pane.contacts()
    settle(pane)
    shot('empty')
    pane.opened = False
    pane.open_error = 'identity_unavailable'
    pane.welcome()
    shot('onboarding')
    app.close(True)
    while not app.closed:
        pump(.03)
    (destination / 'result.json').write_text(json.dumps(dict(scale=scale, rendering='real GTK/X11/Xvfb widget snapshots',
        synthetic=True, one_toplevel=True, same_window=True, sizes=sizes, screenshots=sorted(path.name for path in destination.glob('*.png'))), indent=2) + '\n')


if __name__ == '__main__':
    main(Path(sys.argv[1]), float(sys.argv[2]))
