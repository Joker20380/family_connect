import os
import time

import pytest

pytest.importorskip('gi')
pytestmark = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='Real GTK display required')

from app import Adw, Gdk, GLib, Gtk
from app import App
from messenger_widgets import Bubble, preview
from messenger_fixture import ChatFixture


def pump(seconds=.1):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        time.sleep(.005)


def settle(pane):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        pump()
        if not (pane.busy or pane.network_busy or pane.voice.busy or getattr(pane, 'status_busy', False)):
            return
    raise AssertionError('UI operation did not settle')


@pytest.fixture
def window():
    Adw.init()
    Gtk.Settings.get_default().set_property('gtk-enable-animations', False)
    fixture = ChatFixture()
    created = []
    def factory():
        created.append(fixture)
        return fixture
    app = App(smoke=True)
    window = app.window
    window.pane = app.chat_pane
    window.app = app
    window.pane.owner_factory = factory
    app.select_page('messenger')
    app.present()
    window.pane.activate(True, True)
    settle(window.pane)
    window.pane.conversation(fixture.cards[0])
    settle(window.pane)
    yield window, fixture, created
    app.close(True)
    for attempt in range(100):
        pump(.02)
        if app.closed:
            break
    assert app.closed


def test_emoji_at_cursor_and_replaces_selection(window):
    pane = window[0].pane
    pane.compose.set_text('Привет мир')
    buffer = pane.compose.get_buffer()
    buffer.place_cursor(buffer.get_iter_at_offset(7))
    pane.compose.insert_emoji('🙂')
    assert pane.compose.get_text() == 'Привет 🙂мир'
    buffer.select_range(buffer.get_iter_at_offset(7), buffer.get_end_iter())
    pane.compose.insert_emoji('👩🏽‍💻🌿')
    assert pane.compose.get_text() == 'Привет 👩🏽‍💻🌿'
    assert window[0].get_focus() == pane.compose


@pytest.mark.parametrize('text', ['🙂' * 1024, 'я' * 2048, 'я🙂' * 682 + 'аб', 'a' * 4096])
def test_byte_boundary(text, window):
    composer = window[0].pane.compose
    composer.set_text(text)
    assert len(composer.get_text().encode()) == 4096
    assert not composer.insert_emoji('✨')
    assert composer.get_text() == text
    buffer = composer.get_buffer()
    buffer.insert_at_cursor('x')
    assert composer.get_text() == text
    buffer.select_range(buffer.get_start_iter(), buffer.get_end_iter())
    assert composer.insert_emoji('🙂')
    assert composer.get_text() == '🙂'


def test_mixed_text_no_normalization_or_duplicate_send(window):
    pane, fixture = window[0].pane, window[1]
    text = '  Привет 👨‍👩‍👧‍👦🙂🇧🇪 е\u0301\n✨  '
    pane.compose.set_text(text)
    pane.compose.emit('activate')
    pane.send()
    settle(pane)
    assert [arguments['text'] for operation, arguments in fixture.calls if operation == 'queue'] == [text]
    assert fixture.messages[-1]['text'] == text
    assert pane.compose.get_text() == ''
    assert fixture.cards[0]['address'] not in pane.drafts


def test_draft_survives_switch_failure_and_close(window):
    messenger, fixture, created = window
    pane = messenger.pane
    pane.compose.set_text('Черновик 🙂')
    pane.conversation(fixture.cards[1])
    settle(pane)
    pane.compose.set_text('Другой')
    pane.conversation(fixture.cards[0])
    settle(pane)
    assert pane.compose.get_text() == 'Черновик 🙂'
    fixture.fail_send = True
    pane.send()
    settle(pane)
    assert pane.compose.get_text() == 'Черновик 🙂'
    assert pane.composer_box.get_sensitive()
    messenger.app.select_page('status')
    settle(pane)
    assert messenger.get_visible() and not pane.get_mapped()
    assert fixture.heartbeats[-1]['visible'] is False
    messenger.app.select_page('messenger')
    settle(pane)
    assert pane.compose.get_text() == 'Черновик 🙂'
    assert len(created) == fixture.open_count == 1
    assert fixture.close_count == 0


def test_enter_shift_enter_and_whitespace(window):
    pane = window[0].pane
    pane.compose.set_text('  \n')
    assert pane.compose.key_pressed(None, Gdk.KEY_Return, 0, 0)
    assert not any(operation == 'queue' for operation, _ in window[1].calls)
    assert not pane.compose.key_pressed(None, Gdk.KEY_Return, 0, Gdk.ModifierType.SHIFT_MASK)
    pane.compose.set_text('yes')
    assert pane.compose.key_pressed(None, Gdk.KEY_KP_Enter, 0, 0)
    settle(pane)
    assert sum(operation == 'queue' for operation, _ in window[1].calls) == 1


def test_real_shift_enter_key_and_keyboard_send(window):
    import ctypes
    import ctypes.util
    from chat_notifications_check import key
    pane = window[0].pane
    pane.compose.set_text('первая')
    pane.compose.get_buffer().place_cursor(pane.compose.get_buffer().get_end_iter())
    pane.compose.grab_focus()
    pump()
    x11 = ctypes.CDLL(ctypes.util.find_library('X11'))
    xtest = ctypes.CDLL(ctypes.util.find_library('Xtst'))
    x11.XOpenDisplay.argtypes, x11.XOpenDisplay.restype = [ctypes.c_char_p], ctypes.c_void_p
    x11.XKeysymToKeycode.argtypes, x11.XKeysymToKeycode.restype = [ctypes.c_void_p, ctypes.c_ulong], ctypes.c_uint
    x11.XFlush.argtypes = x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    xtest.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    display = x11.XOpenDisplay(os.environ['DISPLAY'].encode())
    try:
        shift = x11.XKeysymToKeycode(display, Gdk.KEY_Shift_L)
        xtest.XTestFakeKeyEvent(display, shift, 1, 0)
        x11.XFlush(display)
        key(Gdk.KEY_Return)
        xtest.XTestFakeKeyEvent(display, shift, 0, 0)
        x11.XFlush(display)
        pump()
        assert pane.compose.get_text() == 'первая\n'
        pane.compose.insert_emoji('🙂')
        key(Gdk.KEY_Return)
        settle(pane)
        assert window[1].messages[-1]['text'] == 'первая\n🙂'
        assert sum(operation == 'queue' for operation, _ in window[1].calls) == 1
    finally:
        x11.XCloseDisplay(display)


def test_pagination_keeps_composer_and_local_search(window):
    pane, fixture = window[0].pane, window[1]
    fixture.messages = [dict(fixture.messages[0], id=f'{index:064x}', text=f'Сообщение {index}', timestamp=1793008800 + index)
                        for index in range(65)]
    pane.compose.set_text('Черновик')
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    composer = pane.compose
    bubbles = [child for child in children(pane.content) if isinstance(child, Bubble)]
    assert [bubble.message['text'] for bubble in bubbles] == [f'Сообщение {index}' for index in range(15, 65)]
    pane.earlier()
    settle(pane)
    assert pane.compose is composer and composer.get_text() == 'Черновик'
    earlier = [child for child in children(pane.content) if isinstance(child, Bubble)]
    assert [bubble.message['text'] for bubble in earlier] == [f'Сообщение {index}' for index in range(65)]
    # What was on the screen stays as it is, every bubble of it, and the earlier page is put above it.
    assert earlier[15:] == bubbles
    # The search is opened from the menu of the list, looks at the names on the screen only, and Escape ends it.
    pane.header_back.emit('clicked')
    settle(pane)
    calls = len(fixture.calls)
    choose(window[0].app, pane.list_menu, 'find')
    assert pane.search.get_mapped() and pane.search_row.get_visible()
    pane.search.set_text('МИХАИЛ')
    pump(.3)
    assert not pane.dialogs.get_row_at_index(0).get_child_visible()
    assert pane.dialogs.get_row_at_index(1).get_child_visible()
    assert not pane.nobody.get_visible()
    pane.search.set_text('Никого такого')
    pump(.3)
    assert not any(pane.dialogs.get_row_at_index(index).get_child_visible() for index in range(2))
    assert pane.nobody.get_mapped()
    assert pane.key_pressed(None, Gdk.KEY_Escape, 0, 0)
    pump(.3)
    assert not pane.search_row.get_visible() and pane.search.get_text() == '' and not pane.nobody.get_visible()
    assert all(pane.dialogs.get_row_at_index(index).get_child_visible() for index in range(2))
    assert not any(operation not in ('view', 'visible_read') for operation, _ in fixture.calls[calls:])


def test_last_bubble_is_above_fixed_composer_after_allocation(window):
    messenger = window[0]
    pane, tall, size = messenger.pane, [], (messenger.get_width(), messenger.get_height())
    # A long text makes the writing row higher, not the window; the newest message stays above it.
    for text in ('', 'строка\n' * 3 + 'строка', 'строка\n' * 40, 'я' * 1700):
        pane.compose.set_text(text)
        pump(.3)
        last = pane.content.get_last_child().compute_bounds(messenger)[1]
        composer = pane.composer_box.compute_bounds(messenger)[1]
        assert last.get_y() + last.get_height() <= composer.get_y()
        assert composer.get_y() + composer.get_height() <= messenger.get_height()
        assert (messenger.get_width(), messenger.get_height()) == size
        tall.append(composer.get_height())
    assert tall[0] < tall[1] <= tall[2] and tall[2] < size[1] / 3


def choose(app, opened, key):
    """Opens a menu and presses one of its actions."""
    opened()
    pump()
    menu = app.small
    assert menu is not None and menu.get_mapped() and menu.keys[key].get_mapped()
    menu.keys[key].emit('clicked')
    pump()
    assert app.small is not menu


def children(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        child = child.get_next_sibling()


def test_bubbles_delivery_preview_edit_voice_and_badge(window):
    pane = window[0].pane
    bubbles = [child for child in children(pane.content) if isinstance(child, Bubble)]
    assert len(bubbles) == 5
    assert bubbles[0].get_halign() == Gtk.Align.START
    assert bubbles[2].get_halign() == Gtk.Align.END
    assert bubbles[0].words.get_selectable() and bubbles[0].words.get_text() == window[1].messages[0]['text']
    # Every bubble tells its own day and time; one's own message also says how far it has got.
    assert [bubble.meta.get_text().split(' · ')[0] for bubble in bubbles] == [
        time.strftime('%d.%m.%Y, %H:%M', time.localtime(message['timestamp'])) for message in window[1].messages]
    assert [bubble.meta.get_text().split(' · ')[1:] for bubble in bubbles] == [
        [], [], ['Изменено', 'Сохранено получателем'], [], ['В очереди']]
    assert pane.dialogs.get_row_at_index(1).badge.get_text() == '1'
    assert pane.dialogs.get_row_at_index(1).badge.get_visible()
    assert pane.dialogs.get_selected_row().card['address'] == window[1].cards[0]['address']
    assert pane.dialogs.get_row_at_index(0).preview.get_text() == 'До завтра! ✨'
    assert preview(window[1].messages[3]) == 'Голосовое сообщение'
    assert [pane.dialogs.get_row_at_index(index).code.get_text() for index in range(2)] == ['A1', 'B2']
    played = []
    pane.voice.play_message = played.append
    bubbles[3].play.emit('clicked')
    assert played == [window[1].messages[3]['id']]
    assert pane.voice.get_visible()
    assert set(bubbles[0].actions) == {'copy', 'delete'} and set(bubbles[3].actions) == {'delete'}
    assert set(bubbles[2].actions) == {'copy', 'edit', 'delete'}
    choose(window[0].app, bubbles[2].open_menu, 'edit')
    assert pane.screen == 'edit' and pane.edited.get_text() == window[1].messages[2]['text']
    assert window[0].get_focus() == pane.edited
    pane.edited.set_text('Изменено 🙂')
    press(pane, 'Сохранить изменения')
    assert window[1].messages[2]['text'] == 'Изменено 🙂'
    assert window[1].messages[2]['revision'] == 2


def bubbles_of(pane):
    return [child for child in children(pane.content) if isinstance(child, Bubble)]


def test_reconcile_touches_only_what_differs():
    from messenger_widgets import reconcile
    for before, after in (('abcde', 'abcde'), ('abcde', 'abcdef'), ('abcde', 'zabcde'), ('abcde', 'abXde'),
                          ('abcde', 'abde'), ('abcde', ''), ('', 'abc'), ('abcde', 'xyz'), ('aaa', 'aa'), ('ab', 'abab')):
        shown, built, removed = [], [], []
        def insert(widget, position, previous):
            assert previous == (shown[position - 1] if position else None)
            shown.insert(position, widget)
        rows = reconcile([], [(key, lambda key=key: (built.append(key), object())[1]) for key in before], shown.remove, insert)
        kept = {id(widget) for _, widget in rows}
        built.clear()
        rows = reconcile(rows, [(key, lambda key=key: (built.append(key), object())[1]) for key in after],
                         lambda widget: (removed.append(widget), shown.remove(widget)), insert)
        assert [key for key, _ in rows] == list(after) and [widget for _, widget in rows] == shown
        common = 0
        while common < min(len(before), len(after)) and before[common] == after[common]:
            common += 1
        tail = 0
        while tail < min(len(before), len(after)) - common and before[-1 - tail] == after[-1 - tail]:
            tail += 1
        assert len(built) == len(after) - common - tail and len(removed) == len(before) - common - tail
        assert sum(id(widget) in kept for widget in shown) == common + tail


def test_a_change_draws_one_bubble_and_an_unchanged_revision_asks_for_nothing(window):
    pane, fixture = window[0].pane, window[1]
    fixture.revision = 5
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    assert pane.revision_seen == 5 and not pane.outdated({'revision': 5})
    assert pane.outdated({'revision': 6}) and pane.outdated({})
    before, views = bubbles_of(pane), sum(operation == 'view' for operation, _ in fixture.calls)
    pane.changed(5)
    settle(pane)
    assert sum(operation == 'view' for operation, _ in fixture.calls) == views
    # A message arrives: its bubble is added and every other bubble is the widget it was.
    fixture.messages.append(dict(id='0a' * 32, peer=fixture.cards[0]['address'], text='Новое', timestamp=1793095290,
                                 outgoing=False, status='received'))
    fixture.revision = 6
    pane.changed(6)
    settle(pane)
    after = bubbles_of(pane)
    assert after[:-1] == before and after[-1].message['text'] == 'Новое' and pane.revision_seen == 6
    assert pane.dialogs.get_row_at_index(0).preview.get_text() == 'Новое'
    # A status changes: only that bubble is made again.
    fixture.messages[4]['status'] = 'delivered'
    fixture.revision = 7
    pane.changed(7)
    settle(pane)
    final = bubbles_of(pane)
    assert [new is old for new, old in zip(final, after)] == [True, True, True, True, False, True]
    assert final[4].message['status'] == 'delivered'


def test_an_action_asked_for_while_a_request_runs_is_done_after_it(window):
    import threading
    pane, fixture = window[0].pane, window[1]
    entered, released = threading.Event(), threading.Event()
    original = fixture.invoke
    def slow(operation, **arguments):
        if operation == 'view' and not released.is_set():
            entered.set()
            assert released.wait(5)
        return original(operation, **arguments)
    fixture.invoke = slow
    pane.last_snapshot = None
    pane.refresh()
    deadline = time.monotonic() + 5
    while not entered.is_set() and time.monotonic() < deadline:
        pump(.02)
    assert entered.is_set() and pane.busy
    pane.compose.set_text('Не потеряно')
    pane.compose.emit('activate')
    pane.changed(99)
    assert not any(operation == 'queue' for operation, _ in fixture.calls) and pane.refresh_wanted
    released.set()
    settle(pane)
    assert [arguments['text'] for operation, arguments in fixture.calls if operation == 'queue'] == ['Не потеряно']
    assert pane.compose.get_text() == '' and bubbles_of(pane)[-1].message['text'] == 'Не потеряно'
    assert pane.waiting is None and not pane.refresh_wanted


def test_a_file_is_sent_with_its_caption_and_saved_where_the_person_chose(window, tmp_path):
    import base64
    from gi.repository import Gio
    pane, fixture = window[0].pane, window[1]
    content = os.urandom(1000)
    source = tmp_path / 'отчёт май.pdf'
    source.write_bytes(content)
    pane.compose.set_text('Подпись 🙂')
    pane.send_file(Gio.File.new_for_path(str(source)))
    settle(pane)
    sent = [arguments for operation, arguments in fixture.calls if operation == 'queue_file']
    assert sent == [dict(address=fixture.cards[0]['address'], name='отчёт май.pdf', text='Подпись 🙂',
                         data=base64.b64encode(content).decode())]
    assert pane.compose.get_text() == '' and fixture.cards[0]['address'] not in pane.drafts
    bubble = bubbles_of(pane)[-1]
    assert bubble.message['kind'] == 'file' and 'отчёт май.pdf' in bubble.save.get_tooltip_text()
    assert pane.dialogs.get_row_at_index(0).preview.get_text() == 'Файл: Подпись 🙂'
    target = tmp_path / 'saved.bin'
    pane.write_file(bubble.message, Gio.File.new_for_path(str(target)))
    settle(pane)
    assert target.read_bytes() == content and pane.notice.get_text() == 'Файл сохранён.'
    # The save dialog offers the name the file came with, never a hidden one, and stays one at a time.
    pane.save_file(dict(bubble.message, name='.profile'))
    chooser = pane.file_chooser
    assert chooser.get_action() == Gtk.FileChooserAction.SAVE and chooser.get_current_name() == 'profile'
    pane.save_file(bubble.message)
    pane.attach()
    assert pane.file_chooser is chooser
    chooser.emit('response', Gtk.ResponseType.CANCEL)
    assert pane.file_chooser is None
    # What the core would refuse is not read into the request, and the typed text is kept.
    for name, data, notice in (('large.bin', bytes(120001), 'Файл больше 120 КБ. Он не отправлен.'),
                               ('empty.bin', b'', 'Файл пуст. Он не отправлен.')):
        (tmp_path / name).write_bytes(data)
        pane.compose.set_text('Останется')
        pane.send_file(Gio.File.new_for_path(str(tmp_path / name)))
        settle(pane)
        assert pane.notice.get_text() == notice and pane.compose.get_text() == 'Останется'
        assert pane.composer_box.get_sensitive()
    pane.send_file(Gio.File.new_for_path(str(tmp_path)))
    settle(pane)
    assert pane.notice.get_text() == 'Файл не удалось прочитать. Он не отправлен.'
    pane.send_file(Gio.File.new_for_path(str(tmp_path / 'absent')))
    settle(pane)
    assert pane.notice.get_text() == 'Файл не удалось прочитать. Он не отправлен.'
    assert sum(operation == 'queue_file' for operation, _ in fixture.calls) == 1
    exact = tmp_path / 'exact.bin'
    exact.write_bytes(bytes(120000))
    pane.compose.set_text('')
    pane.send_file(Gio.File.new_for_path(str(exact)))
    settle(pane)
    assert [arguments['text'] for operation, arguments in fixture.calls if operation == 'queue_file'] == ['Подпись 🙂', '']


def test_only_messages_not_seen_yet_are_reported_as_read(window, monkeypatch):
    pane, fixture = window[0].pane, window[1]
    address = fixture.cards[0]['address']
    monkeypatch.setattr(pane, 'visible_peer', lambda: address)
    fixture.unread_ids = {'02' * 32, '04' * 32}
    fixture.calls.clear()
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    seen = [arguments for operation, arguments in fixture.calls if operation == 'visible_read']
    assert seen == [dict(peer=address, receipts=[dict(id='02' * 32, revision=0), dict(id='04' * 32, revision=0)])]
    # They are read now, and the bubbles stayed as they were: the view that follows reports nothing.
    bubbles = bubbles_of(pane)
    fixture.calls.clear()
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    assert not [operation for operation, _ in fixture.calls if operation == 'visible_read']
    assert bubbles_of(pane) == bubbles


def test_a_message_and_a_conversation_are_deleted_after_one_confirmation(window):
    pane, fixture = window[0].pane, window[1]
    app = window[0].app
    for refuse in (lambda: app.small.cancel_button.emit('clicked'), lambda: app.key_pressed(None, Gdk.KEY_Escape, 0, 0)):
        choose(app, bubbles_of(pane)[0].open_menu, 'delete')
        assert app.small.get_mapped() and 'только на этом устройстве' in app.small.text.get_text()
        refuse()
        settle(pane)
        assert app.small is None and pane.screen == 'conversation' and len(bubbles_of(pane)) == 5
    assert not any(operation.startswith('delete') for operation, _ in fixture.calls)
    choose(app, bubbles_of(pane)[4].open_menu, 'delete')
    assert 'перестанет его отправлять' in app.small.text.get_text()
    app.small.accept_button.emit('clicked')
    settle(pane)
    assert ('delete_message', dict(message_id='05' * 32)) in fixture.calls
    assert [bubble.message['id'] for bubble in bubbles_of(pane)] == ['01' * 32, '02' * 32, '03' * 32, '04' * 32]
    pane.header_menu.emit('clicked')
    pump()
    assert set(app.small.keys) == {'print', 'refresh', 'rename', 'clear'}
    app.small.keys['clear'].emit('clicked')
    pump()
    assert 'только на этом устройстве' in app.small.text.get_text() and len(bubbles_of(pane)) == 4
    app.small.accept_button.emit('clicked')
    settle(pane)
    assert ('delete_conversation', dict(address=fixture.cards[0]['address'])) in fixture.calls
    assert pane.screen == 'conversation' and not bubbles_of(pane) and pane.composer_box.get_visible()
    assert [pane.dialogs.get_row_at_index(index).card['address'] for index in range(2)] == [card['address'] for card in fixture.cards]
    assert pane.dialogs.get_row_at_index(0).preview.get_text() == 'Начните разговор'


def test_earlier_messages_are_put_above_what_is_being_read(window):
    pane, fixture = window[0].pane, window[1]
    fixture.messages = [dict(fixture.messages[0], id=f'{index:064x}', text=f'Сообщение {index}', timestamp=1793008800 + index * 400)
                        for index in range(130)]
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    pump(.3)
    adjustment = pane.messages_scroll.get_vadjustment()
    assert adjustment.get_value() >= adjustment.get_upper() - adjustment.get_page_size() - 1     # Opened at the newest message.
    adjustment.set_value(0)
    pump(.2)
    reading = bubbles_of(pane)[1]
    place = reading.compute_bounds(pane.messages_scroll)[1].get_y()
    pane.earlier()
    settle(pane)
    pump(.8)
    assert len(bubbles_of(pane)) == 100 and bubbles_of(pane)[51] is reading
    assert abs(reading.compute_bounds(pane.messages_scroll)[1].get_y() - place) <= 2
    assert pane.keep_distance is None
    pane.earlier()
    settle(pane)
    assert len(bubbles_of(pane)) == 130 and pane.depth == 2
    assert not any(isinstance(child, Gtk.Button) for child in children(pane.content))        # Nothing earlier is left.
    # A new message does not pull a reader of old messages down, and nothing is asked for twice.
    pages = sum(operation == 'page' for operation, _ in fixture.calls)
    value = adjustment.get_value()
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    pump(.3)
    assert adjustment.get_value() == value
    assert sum(operation == 'page' for operation, _ in fixture.calls) == pages + 2
    fixture.revision = 3
    for _ in range(2):
        pane.last_snapshot = None
        pane.refresh()
        settle(pane)
    assert sum(operation == 'page' for operation, _ in fixture.calls) == pages + 4      # Asked once for revision 3, then kept.


class Recording:
    """A recorder without a microphone: it tells the mode it was asked for and gives fixed frames."""
    made = []

    def __init__(self, mode, *, source_factory=None):
        import threading
        self.mode, self.finished = mode, threading.Event()
        Recording.made.append(mode)

    def finish(self, *, cancel=False):
        return None if cancel else bytearray(b'\x55' * 100)


def record_and_send(pane):
    voice = pane.voice
    voice.record.emit('clicked')
    settle(pane)
    assert voice.state == 'locked'
    voice.record.emit('clicked')
    settle(pane)
    assert voice.state == 'ready'
    voice.send.emit('clicked')
    settle(pane)
    assert voice.state == 'idle'


def test_the_voice_chooser_offers_the_light_modes_and_keeps_the_choice(window):
    pane, fixture, app = window[0].pane, window[1], window[0].app
    voice = pane.voice
    # The choice is made on the page of the settings, one row for each mode.
    app.ru = True
    app.select_page('voice')
    settle(pane)
    rows = {mode: app.spots[f'voice-{mode}'] for mode in (16, 9, 8, 7, 4, 3)}
    places = {mode: row.compute_bounds(app.body)[1].get_y() for mode, row in rows.items()}
    assert sorted(places, key=places.get) == [16, 9, 8, 7, 4, 3]
    assert [rows[mode].get_label() for mode in rows] == [
        'Обычное', 'Экономное, 3200 бит/с', 'Экономное, 2400 бит/с', 'Экономное, 1600 бит/с', 'Экономное, 1200 бит/с', 'Экономное, 700 бит/с']
    assert [mode for mode, row in rows.items() if row.has_css_class('chosen')] == [16]
    for mode in (3, 4, 7, 9, 16):
        rows[mode].emit('clicked')
        settle(pane)
        assert [call for call in fixture.calls if call[0] == 'voice_mode'][-1] == ('voice_mode', dict(mode=mode))
        assert voice.settings['mode'] == pane.voice_mode() == mode
        assert [other for other, row in rows.items() if row.has_css_class('chosen')] == [mode]


def test_a_light_mode_is_recorded_only_for_a_contact_whose_application_plays_it(window, monkeypatch):
    import chat_voice
    pane, fixture = window[0].pane, window[1]
    voice, address = pane.voice, fixture.cards[0]['address']
    monkeypatch.setattr(chat_voice, 'Recorder', Recording)
    Recording.made = []
    pane.choose_voice(3)        # Codec2 700C.
    settle(pane)
    # This contact's application has the second core and has not named the light modes: nothing is asked,
    # and the recording is made in the lightest mode that every application plays, so it goes at once.
    assert voice.plan() == (7, False)
    assert voice.status.get_text() == voice.replaced_note() and 'Codec2 1600' in voice.status.get_text()
    record_and_send(pane)
    assert Recording.made == [7]
    sent = [arguments for operation, arguments in fixture.calls if operation == 'queue_radio']
    assert len(sent) == 1 and sent[0]['mode'] == 7 and sent[0]['confirmed'] is True
    assert fixture.voice['confirmed'] == []      # The person was not asked and nothing was noted for them.
    # The application said that it plays them: the next recording is made in the chosen mode.
    fixture.abilities[address] = dict(audio_modes=[3, 4, 7, 8, 9, 16])
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    assert voice.plan() == (3, False)
    assert voice.status.get_text() == voice.radio_hint(3) and 'Codec2 · 700 бит/с' in voice.status.get_text()
    record_and_send(pane)
    assert Recording.made == [7, 3]
    sent = [arguments for operation, arguments in fixture.calls if operation == 'queue_radio']
    assert [arguments['mode'] for arguments in sent] == [7, 3] and sent[-1]['address'] == address


def test_codec2_is_confirmed_by_the_person_only_for_an_application_that_says_nothing(window, monkeypatch):
    import chat_voice
    pane, fixture = window[0].pane, window[1]
    voice, address = pane.voice, fixture.cards[0]['address']
    monkeypatch.setattr(chat_voice, 'Recorder', Recording)
    Recording.made = []
    fixture.abilities[address] = dict(files=False)      # An application of the first core.
    pane.choose_voice(4)        # Codec2 1200.
    settle(pane)
    pane.last_snapshot = None
    pane.refresh()
    settle(pane)
    assert voice.plan() == (7, True)
    voice.record.emit('clicked')
    settle(pane)
    app = window[0].app
    assert voice.state == 'confirm' and Recording.made == []
    assert voice.confirm.get_mapped() and app.small.text.get_text() == pane.t('radio_confirm_body')
    # Without an answer nothing is noted and nothing is recorded.
    assert app.key_pressed(None, Gdk.KEY_Escape, 0, 0)
    settle(pane)
    assert voice.state == 'idle' and fixture.voice['confirmed'] == [] and Recording.made == []
    voice.record.emit('clicked')
    settle(pane)
    voice.confirm.emit('clicked')
    settle(pane)
    assert voice.state == 'idle' and fixture.voice['confirmed'] == [address]
    assert voice.plan() == (7, False)
    record_and_send(pane)
    assert Recording.made == [7]
    # Opus needs no question for anyone.
    pane.choose_voice(16)
    settle(pane)
    assert voice.status.get_text() == pane.t('chat_voice_hint')
    fixture.voice['confirmed'].clear()
    voice.settings = dict(fixture.voice)
    assert voice.plan() == (16, False)


def test_the_window_draws_the_messenger_without_the_network_libraries():
    import subprocess
    import sys
    from pathlib import Path
    desktop = Path(__file__).resolve().parents[1]
    script = ('import sys\n'
              'import app, chat_ui, chat_voice, chat_announcements, messenger_look, messenger_window, messenger_widgets\n'
              'from provisioning import chat_audio, chat_client, support_client\n'
              'from messenger.v2.errors import LocalError\n'
              'from messenger.v2 import model\n'
              'heavy = sorted({name.split(".")[0] for name in sys.modules} & '
              '{"RNS", "LXMF", "cryptography", "sqlite3", "serial"})\n'
              'print(heavy)\n')
    result = subprocess.run([sys.executable, '-c', script], cwd=desktop, capture_output=True, text=True, timeout=120,
                            env=dict(os.environ, PYTHONPATH=os.pathsep.join((str(desktop), str(desktop.parents[1])))))
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip().splitlines()[-1] == '[]'


@pytest.mark.parametrize('status,label', [('queued', 'В очереди'), ('sending', 'Отправляется'), ('relayed', 'Принято узлом; получатель ещё не подтвердил'), ('recipient_stored', 'Сохранено получателем'), ('delivered', 'Доставлено'), ('failed', 'Не доставлено'), ('expired', 'Срок доставки истёк')])
def test_delivery_label_never_claims_read(window, status, label):
    assert window[0].pane.delivery_label(status) == label


@pytest.mark.parametrize('error,component,prepared,opened,expected', [
    ('identity_unavailable', 'MISSING', False, False, 'activation'),
    ('keyring_unavailable', 'READY', True, False, 'keyring'),
    (None, 'MISSING', False, True, 'system'),
    (None, 'READY', False, True, 'prepare'),
    ('not_created', 'READY', True, False, 'create'),
    (None, 'READY', True, True, 'ready'),
])
def test_onboarding_one_explicit_action(window, error, component, prepared, opened, expected):
    pane = window[0].pane
    pane.open_error, pane.component, pane.prepared, pane.opened = error, component, prepared, opened
    called = []
    pane.show_settings = lambda: called.append('activation')
    pane.setup_system = lambda: called.append('system')
    pane.prepare_services = lambda: called.append('prepare')
    pane.open = lambda create: called.append(('open', create))
    pane.onboarding()
    assert pane.onboarding_kind == expected
    assert pane.status_card.get_visible() == (expected != 'ready')
    pane.onboarding_action()
    assert called == ([] if expected == 'ready' else [('open', True)] if expected == 'create' else [('open', False)] if expected == 'keyring' else [expected])


def test_keyboard_labels_and_narrow_navigation(window):
    messenger, fixture, _ = window
    pane = messenger.pane
    # A key with a sign tells its name, a key with words is named by them.
    for button in (pane.emoji_button, pane.voice_button, pane.send_button, pane.attach_button, pane.header_menu, pane.header_back):
        assert button.get_tooltip_text()
    assert pane.add_button.get_label() and pane.events_button.get_label()
    pane.compose.grab_focus()
    assert messenger.child_focus(Gtk.DirectionType.TAB_FORWARD)
    # The list and a conversation are never on the screen together.
    assert pane.split.get_visible_child() == pane.detail and not pane.sidebar.get_mapped()
    assert pane.header_back.get_visible()
    assert pane.composer_box.get_mapped()
    pane.header_back.emit('clicked')
    settle(pane)
    assert pane.split.get_visible_child() == pane.sidebar and not pane.detail.get_mapped()
    pane.dialogs.emit('row-activated', pane.dialogs.get_row_at_index(0))
    settle(pane)
    assert pane.split.get_visible_child() == pane.detail


def radio_texts(pane):
    screen = pane.radio_screen
    return screen.status.get_text(), screen.chosen.get_text() if screen.chosen.get_visible() else None


def press(pane, label):
    def find(widget):
        for child in children(widget):
            if isinstance(child, Gtk.Button) and child.get_label() == label and child.get_visible():
                return child
            found = find(child) if isinstance(child, Gtk.Box) else None
            if found is not None:
                return found
    button = find(pane.content)
    assert button is not None, label
    button.emit('clicked')
    settle(pane)


def test_a_radio_is_chosen_from_the_ports_found_and_its_state_is_followed(window):
    pane, fixture = window[0].pane, window[1]
    pane.contacts()
    settle(pane)
    pane.list_menu()
    pump()
    assert list(window[0].app.small.keys) == ['add', 'card', 'background', 'find', 'radio']
    assert window[0].app.small.keys['radio'].get_child().get_text() == 'Рация Meshtastic'
    window[0].app.small.keys['radio'].emit('clicked')
    settle(pane)
    assert pane.screen == 'radio' and pane.title.get_text() == 'Рация Meshtastic'
    assert radio_texts(pane) == ('Рация не подключена.', None)
    assert not pane.radio_screen.off.get_visible()
    press(pane, 'Подключить по USB: RAK4631 · ttyACM0')
    assert fixture.calls[-1] == ('radio_device', dict(device=dict(kind='serial', path='/dev/serial/by-id/usb-RAK_4631-if00')))
    assert radio_texts(pane) == ('Подключение к рации…', 'Выбрана рация на USB: RAK4631 · ttyACM0')
    # The chosen port is no longer offered; the way out is.
    assert [child for child in children(pane.radio_screen.ports)] == [] and pane.radio_screen.off.get_visible()
    # The service reaches the device: the screen follows by itself, without a press.
    fixture.radio.update(state='ready', node=0x0b0b, name='Дача', transmits=True)
    assert pane.radio_screen.follow() is True
    settle(pane)
    assert radio_texts(pane)[0] == 'Рация на связи: Дача · !00000b0b.'
    fixture.radio.update(heard=30)
    pane.radio_screen.follow()
    settle(pane)
    assert radio_texts(pane)[0] == 'Рация на связи: Дача · !00000b0b. Собеседник только что был слышен по радио.'
    fixture.radio.update(heard=600, transmits=False)
    pane.radio_screen.follow()
    settle(pane)
    assert radio_texts(pane)[0] == ('Рация на связи: Дача · !00000b0b. На ней не выбран регион или выключена передача: '
                                    'настройте её в приложении Meshtastic.')
    for state, group, text in (
            ('denied', 'dialout', 'Нет доступа к порту. Добавьте себя в группу dialout командой «sudo usermod -aG dialout $USER», '
                                  'затем выйдите из системы и войдите снова.'),
            ('denied', None, 'Нет доступа к порту. Проверьте права на устройство.'),
            ('busy', None, 'Порт занят другой программой. Закройте её: приложение подключится само.'),
            ('missing', None, 'Рация не найдена. Подключите её кабелем: приложение подключится само.'),
            ('silent', None, 'На этом порту никто не отвечает как Meshtastic. Выберите другой порт.')):
        fixture.radio.update(state=state, group=group)
        pane.radio_screen.follow()
        settle(pane)
        assert radio_texts(pane)[0] == text
    # The cable is pulled out: the port leaves the list and the choice stays, named by its file.
    fixture.radio.update(ports=[], state='missing')
    pane.radio_screen.follow()
    settle(pane)
    assert radio_texts(pane)[1] == 'Выбрана рация на USB: usb-RAK_4631-if00'
    assert [child.get_text() for child in children(pane.radio_screen.ports)] == [
        'Рация на USB не найдена. Подключите её кабелем, который передаёт данные.']
    press(pane, 'Отключить рацию')
    assert fixture.calls[-1] == ('radio_device', dict(device=None))
    assert radio_texts(pane) == ('Рация не подключена.', None) and not pane.radio_screen.off.get_visible()
    # Leaving the screen ends the looking.
    press(pane, 'Контакты')
    assert pane.screen == 'contacts' and pane.radio_screen.follow() is False and pane.radio_screen.timer is None


def test_a_radio_on_the_network_is_chosen_by_its_address(window):
    from messenger_radio import address, typed
    assert address(' 192.168.1.20 ') == dict(kind='tcp', host='192.168.1.20', port=4403)
    assert address('meshtastic.local:14403') == dict(kind='tcp', host='meshtastic.local', port=14403)
    assert address('fe80::1%wlan0') == dict(kind='tcp', host='fe80::1%wlan0', port=4403)
    assert address('[fe80::1%wlan0]:14403') == dict(kind='tcp', host='fe80::1%wlan0', port=14403)
    assert address('[::1]') == dict(kind='tcp', host='::1', port=4403)
    for text in ('', '  ', ':4403', 'host:', 'host:0', 'host:65536', 'host:port', 'host:４４０３', '[::1', '[::1]4403', '[]:1'):
        assert address(text) is None, text
    for text in ('192.168.1.20', 'meshtastic.local:14403', 'fe80::1%wlan0', '[fe80::1%wlan0]:14403'):
        assert typed(address(text)) == text
    pane, fixture = window[0].pane, window[1]
    pane.radio_settings()
    settle(pane)
    screen = pane.radio_screen
    calls = len(fixture.calls)
    screen.address.set_text('host:port')
    screen.address.emit('activate')
    settle(pane)
    assert pane.notice.get_text() == 'Проверьте адрес рации.' and len(fixture.calls) == calls
    screen.address.set_text('not-a-host-')          # The service has the last word on what an address is.
    press(pane, 'Подключить по сети')
    assert pane.notice.get_text() == 'Проверьте введённые данные.' and pane.screen == 'radio'
    screen.address.set_text('192.168.1.20:14403')
    press(pane, 'Подключить по сети')
    assert fixture.calls[-1] == ('radio_device', dict(device=dict(kind='tcp', host='192.168.1.20', port=14403)))
    assert radio_texts(pane) == ('Подключение к рации…', 'Выбрана рация в сети: 192.168.1.20:14403')
    fixture.radio.update(state='unreachable')
    screen.follow()
    settle(pane)
    assert radio_texts(pane)[0] == ('Рация не отвечает по сети. Проверьте адрес и питание: '
                                    'приложение повторяет попытки само.')
    # Typing is not disturbed by the screen looking again, and the screen comes back with the choice in the field.
    screen.address.set_text('192.168.1.2')
    screen.follow()
    settle(pane)
    assert screen.address.get_text() == '192.168.1.2'
    pane.contacts()
    settle(pane)
    pane.radio_settings()
    settle(pane)
    assert pane.radio_screen.address.get_text() == '192.168.1.20:14403'
    # In English as well.
    pane.activate(True, False)
    settle(pane)
    assert pane.title.get_text() == 'Meshtastic radio'
    assert radio_texts(pane) == ('The radio does not answer on the network. Check the address and its power: '
                                 'the application keeps trying by itself.',
                                 'Chosen: the radio on the network at 192.168.1.20:14403')


def test_the_conversation_says_when_messages_go_by_radio(window):
    pane, fixture = window[0].pane, window[1]
    assert pane.delivery_text() == ''
    fixture.delivery = dict(attached=True, radio='ready')
    pane.poll()
    settle(pane)
    assert pane.notice.get_text() == ''                 # The server works: nothing to say.
    fixture.delivery = dict(attached=True, radio='ready', error='delivery_unavailable')
    pane.poll()
    settle(pane)
    assert pane.notice.get_text() == 'Сервер недоступен: короткие сообщения идут через рацию.'
    fixture.delivery = dict(attached=True, radio='connecting', error='delivery_unavailable')
    pane.poll()
    settle(pane)
    assert pane.notice.get_text() == 'Пока не удалось доставить сообщения. История и черновики сохранены.'
    # A computer with no network at all has never tried the server: the radio is the only way out.
    pane.delivery_state = dict(attached=False, radio='ready')
    pane.offline = True
    assert pane.delivery_text() == 'Сервер недоступен: короткие сообщения идут через рацию.'
    pane.offline = False
    assert pane.delivery_text() == ''


def test_app_navigation_and_deep_link_reuse_one_window(monkeypatch):
    from app import App
    fixture = ChatFixture()
    app = App(smoke=True)
    pane = app.chat_pane
    pane.owner_factory = lambda: fixture
    app.select_page('messenger')
    pane.activate(True, True)
    settle(pane)
    messenger = app.window
    app.present()
    original_size = app.window.get_default_size()
    app.open_chat(fixture.cards[0]['address'])
    pump(.3)
    settle(pane)
    assert pane.peer['address'] == fixture.cards[0]['address']
    app.select_page('route')
    app.open_chat(fixture.cards[1]['address'])
    pump(.3)
    settle(pane)
    assert app.window is messenger and fixture.open_count == 1
    assert not hasattr(app, 'messenger_window')
    assert len([window for window in Gtk.Window.get_toplevels() if window.get_visible()]) == 1
    assert app.window.get_default_size() == original_size
    app.close(True)
    for attempt in range(100):
        pump(.03)
        if app.closed:
            break
    assert app.closed and fixture.close_count == 1
