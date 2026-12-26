"""GTK-only presentation helpers; message text is never normalized."""
from datetime import datetime

from gi.repository import Gdk, GObject, Gtk, Pango

from messenger.v2.model import MAX_TEXT
from smiley_catalog import insertion
from smiley_widgets import SmileyLabel


def accessible(widget, label):
    widget.set_tooltip_text(label)
    widget.update_property([Gtk.AccessibleProperty.LABEL], [label])
    return widget


def title_of(card, words):
    """The name of a contact: the one given here, or its number while there is none."""
    if card.get('official_support'):
        return words('✓ Поддержка Tact VPN', '✓ Tact VPN support')
    if card.get('support_unavailable'):
        return words('Поддержка · подтверждение недоступно', 'Support · verification unavailable')
    return card.get('name', '').strip() or words('Собеседник ', 'Contact ') + card['address'][:8]


def preview(message, ru=True):
    if message is None:
        return 'Начните разговор' if ru else 'Start a conversation'
    if message.get('kind') == 'audio':
        return 'Голосовое сообщение' if ru else 'Voice message'
    if message.get('kind') == 'file':
        caption = ' '.join(message.get('text', '').split())
        return ('Файл' if ru else 'File') + (': ' + caption if caption else '')
    return ' '.join(message['text'].split())


def file_size(size, ru=True):
    if size < 1024:
        return f'{size} ' + ('Б' if ru else 'B')
    number = f'{size / 1024:.1f}'
    return (number.replace('.', ',') + ' КБ') if ru else number + ' KB'


def reconcile(old, new, remove, insert):
    """Brings a list of widgets to ``new`` by touching only what differs.

    ``old`` is a list of (key, widget) as this function returned it, ``new`` a list of (key, build).
    Equal keys at the start and at the end keep their widgets: a status that changed rebuilds one
    row, a new message adds one, an earlier page is put in front. ``insert(widget, position, previous)``
    gets the place of the new widget as a number and as the widget before it, None for the first place.
    """
    start = 0
    while start < len(old) and start < len(new) and old[start][0] == new[start][0]:
        start += 1
    end = 0
    while end < len(old) - start and end < len(new) - start and old[-1 - end][0] == new[-1 - end][0]:
        end += 1
    for key, widget in old[start:len(old) - end]:
        remove(widget)
    built = []
    previous = old[start - 1][1] if start else None
    for offset, (key, build) in enumerate(new[start:len(new) - end]):
        widget = build()
        insert(widget, start + offset, previous)
        previous = widget
        built.append((key, widget))
    return old[:start] + built + old[len(old) - end:]


def moment(timestamp):
    try:
        return datetime.fromtimestamp(timestamp)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def stamp(timestamp, ru=True):
    """The time of a message. The half of the day is written here, because a Russian system has no words for it."""
    when = moment(timestamp)
    if when is None:
        return '—'
    return f'{when:%H:%M}' if ru else f'{when.hour % 12 or 12}:{when:%M} ' + ('PM' if when.hour >= 12 else 'AM')


def date_and_time(timestamp, ru=True):
    when = moment(timestamp)
    if when is None:
        return '—'
    return (f'{when:%d.%m.%Y}' if ru else f'{when.month}/{when.day}/{when:%y}') + ', ' + stamp(timestamp, ru)


def length(milliseconds):
    seconds = int(milliseconds) // 1000
    return f'{seconds // 60}:{seconds % 60:02}'


class Composer(Gtk.TextView):
    __gsignals__ = {'activate': (GObject.SignalFlags.RUN_LAST, None, ())}

    def __init__(self, text='', *, changed=lambda text: None, rejected=lambda: None):
        super().__init__(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, hexpand=True, css_classes=['chat-writing'])
        self.rejected = rejected
        buffer = self.get_buffer()
        buffer.connect('insert-text', self.inserting)
        self.set_text(text)
        buffer.connect('changed', lambda *_: changed(self.get_text()))
        self.keys = Gtk.EventControllerKey()
        self.keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        self.keys.connect('key-pressed', self.key_pressed)
        self.add_controller(self.keys)

    def get_text(self):
        buffer = self.get_buffer()
        return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

    def set_text(self, text):
        if len(text.encode('utf-8')) <= MAX_TEXT:
            self.get_buffer().set_text(text)
        else:
            self.rejected()

    def inserting(self, buffer, location, text, length):
        if len(self.get_text().encode('utf-8')) + len(text.encode('utf-8')) > MAX_TEXT:
            GObject.signal_stop_emission_by_name(buffer, 'insert-text')
            self.rejected()

    def insert_emoji(self, emoji):
        buffer = self.get_buffer()
        selection = buffer.get_selection_bounds()
        selected = buffer.get_text(*selection, True) if selection else ''
        if len(self.get_text().encode('utf-8')) - len(selected.encode('utf-8')) + len(emoji.encode('utf-8')) > MAX_TEXT:
            self.rejected()
            return False
        buffer.begin_user_action()
        if selection:
            buffer.delete(*selection)
        buffer.insert_at_cursor(emoji)
        buffer.end_user_action()
        self.grab_focus()
        return True

    def insert_smiley(self, token):
        buffer = self.get_buffer()
        selection = buffer.get_selection_bounds()
        if selection:
            start, end = (iterator.get_offset() for iterator in selection)
        else:
            start = end = buffer.get_iter_at_mark(buffer.get_insert()).get_offset()
        return self.insert_emoji(insertion(self.get_text(), start, end, token))

    def key_pressed(self, controller, keyval, keycode, modifiers):
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not modifiers & Gdk.ModifierType.SHIFT_MASK:
            if not modifiers & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
                self.emit('activate')
                return True
        return False


class DialogRow(Gtk.ListBoxRow):
    """A conversation in the list: the number of the contact, its name, the last message and when it was."""

    def __init__(self, pane, card):
        super().__init__(css_classes=['chat-row'])
        look, message, unread = pane.look, card.get('last'), card.get('unread', 0)
        self.card = card
        name = title_of(card, pane.words)
        self.search_name = name.casefold()
        self.code = look.label(card['address'][:2].upper(), 'chat-code', False, valign=Gtk.Align.CENTER,
                               accessible_role=Gtk.AccessibleRole.PRESENTATION)
        title = Gtk.Box()
        title.append(look.label(name, 'chat-name', False, ellipsize=Pango.EllipsizeMode.END))
        dot = look.label(' · ', 'chat-name', False, visible=bool(unread))
        self.badge = look.label(str(unread), 'chat-name', False, visible=bool(unread))
        title.append(dot)
        title.append(self.badge)
        text = Gtk.Box()
        if message and message.get('kind') == 'file':
            text.append(look.sign('clip', css='little'))
        self.preview = look.label(preview(message, pane.ru), 'chat-preview', False, ellipsize=Pango.EllipsizeMode.END)
        text.append(self.preview)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        labels.append(title)
        labels.append(text)
        self.stamp = look.label('', 'chat-stamp', False, visible=message is not None)
        if message is not None:
            self.stamp.set_text(stamp(message['timestamp'], pane.ru) +
                                (' · ' + pane.delivery_label(message['status']) if message.get('outgoing') else ''))
        labels.append(self.stamp)
        row = Gtk.Box()
        row.append(self.code)
        row.append(labels)
        self.set_child(row)
        self.update_property([Gtk.AccessibleProperty.LABEL], [
            name + (f' · {unread} ' + pane.words('непрочитанных', 'unread') if unread else '') + ' · ' + self.preview.get_text()])


class Bubble(Gtk.Box):
    """A message. A press, Enter or the Menu key opens what can be done with it; selecting its text does not."""

    def __init__(self, pane, message):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,
                         css_classes=['chat-bubble', 'outgoing' if message['outgoing'] else 'incoming'],
                         halign=Gtk.Align.END if message['outgoing'] else Gtk.Align.START)
        self.pane, self.message = pane, message
        look, words, kind = pane.look, pane.words, message.get('kind', 'text')
        self.words = SmileyLabel(message['text'], pane.animation_clock) if message.get('text') else None
        if kind == 'audio':
            self.build_sound(message)
        elif kind == 'file':
            # The name is what the sender wrote: it is shown, never opened or run from here.
            name = message.get('name', '') + ' · ' + file_size(message.get('size', 0), pane.ru)
            line = Gtk.Box(css_classes=['chat-line'])
            line.append(look.sign('clip'))
            line.append(look.label(name, '', max_width_chars=1, hexpand=True))
            self.save = Gtk.Button(css_classes=['chat-file'], child=line)
            look.say(self.save, words('Сохранить файл', 'Save the file') + ' · ' + name)
            self.save.connect('clicked', lambda *_: pane.save_file(message))
            self.append(self.save)
        if self.words is not None:
            self.append(self.words)
        if message.get('hold') == 'contact_update':
            self.append(look.label(words('Отправится, когда собеседник обновит приложение.',
                                         'Will be sent once your contact updates the app.'), 'chat-meta', max_width_chars=1))
        when = date_and_time(message['timestamp'], pane.ru)
        if message.get('revision', 0) > 0:
            when += ' · ' + words('Изменено', 'Edited')
        if message.get('via') == 'radio':
            when += ' · ' + words('по радио', 'by radio')
        if message['outgoing']:
            when += ' · ' + pane.delivery_label(message['status'])
        self.meta = look.label(when, 'chat-meta', xalign=1, justify=Gtk.Justification.RIGHT)
        self.append(self.meta)
        self.actions = {}
        if kind == 'file':
            self.actions['save'] = (words('Сохранить файл', 'Save the file'), lambda: pane.save_file(message))
        if message.get('text'):
            self.actions['copy'] = (words('Копировать текст', 'Copy the text'), lambda: pane.copy_text(message))
        if message['outgoing'] and kind == 'text':
            self.actions['edit'] = (words('Редактировать сообщение', 'Edit message'), lambda: pane.edit(message))
        self.actions['delete'] = (words('Удалить на этом устройстве', 'Delete on this device'), lambda: pane.delete_message(message))
        self.selected = False
        click = Gtk.GestureClick(button=0)
        click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        click.connect('pressed', self.pressed)
        click.connect('released', self.released)
        self.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect('key-pressed', self.key_pressed)
        self.add_controller(keys)

    def build_sound(self, message):
        """A voice message: the key, the line with the place in the recording, the time under it."""
        look, pane, ident = self.pane.look, self.pane, message['id']
        self.duration = message.get('duration_ms', 0)
        self.play = look.bit(look.sign('play'), pane.t('chat_voice_play'), lambda: pane.play_voice(ident), 'chat-play')
        self.track = look.track(pane.t('chat_voice_progress'), pane.voice.seek)
        self.clock = look.label(length(self.duration), 'chat-clock', False)
        grow = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        grow.append(self.track)
        grow.append(self.clock)
        sound = Gtk.Box(css_classes=['chat-sound'])
        sound.append(self.play)
        sound.append(grow)
        self.append(sound)

    def sound(self, position=None, duration=0, playing=False):
        """Where the recording is. Without a position it is not loaded: only its length is shown."""
        look, loaded = self.pane.look, position is not None
        self.play.sign.turn('on' if playing else '')
        look.say(self.play, self.pane.t('chat_voice_pause' if playing else 'chat_voice_play'))
        self.track.move(position, duration)
        (self.track.add_css_class if loaded else self.track.remove_css_class)('on')
        text = length(position) + ' / ' + length(max(duration, self.duration)) if loaded else length(self.duration)
        if self.clock.get_text() != text:
            self.clock.set_text(text)

    def marked(self):
        """Whether a part of the text is selected."""
        return self.words is not None and self.words.get_selection_bounds()[0]

    def pressed(self, gesture, count, x, y):
        if self.words is not None:
            self.words.start()      # A press lets the smileys of the message move again.
        self.selected = self.marked()
        part = self.pick(x, y, Gtk.PickFlags.DEFAULT)
        while part is not None and part is not self:
            if isinstance(part, (Gtk.Button, Gtk.Scale)) and gesture.get_current_button() != Gdk.BUTTON_SECONDARY:
                gesture.set_state(Gtk.EventSequenceState.DENIED)
                return
            part = part.get_parent()
        if gesture.get_current_button() == Gdk.BUTTON_SECONDARY and not self.selected:
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            self.open_menu()

    def released(self, gesture, count, x, y):
        # The first press after a selection only takes the selection away.
        if gesture.get_current_button() == Gdk.BUTTON_PRIMARY and not self.selected and not self.marked():
            self.open_menu()

    def key_pressed(self, controller, value, code, modifiers):
        menu = value == Gdk.KEY_Menu or value == Gdk.KEY_F10 and modifiers & Gdk.ModifierType.SHIFT_MASK
        enter = value in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) and self.words is not None and self.words.is_focus()
        if menu or enter:
            self.open_menu()
        return bool(menu or enter)

    def open_menu(self):
        self.pane.menu(self.pane.words('Действия с сообщением', 'Message actions'),
                       [(key, text, action) for key, (text, action) in self.actions.items()])
