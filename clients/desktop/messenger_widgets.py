"""GTK-only presentation helpers; message text is never normalized."""
from datetime import datetime
import hashlib

from gi.repository import Gdk, GObject, Gtk, Pango

from messenger.v2.model import MAX_TEXT
from smiley_catalog import insertion
from smiley_widgets import SmileyLabel


def accessible(widget, label):
    widget.set_tooltip_text(label)
    widget.update_property([Gtk.AccessibleProperty.LABEL], [label])
    return widget


def icon_button(icon, label, action):
    button = accessible(Gtk.Button(icon_name=icon), label)
    button.connect('clicked', lambda *_: action())
    return button


def initials(card):
    name = card.get('name', '').strip()
    words = name.split()
    return ''.join(word[0] for word in words[:2]).upper() if words else card['address'][:2].upper()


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
    return f'{size / 1024:.0f} ' + ('КБ' if ru else 'KB')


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


def stamp(timestamp, pattern='%H:%M'):
    try:
        return datetime.fromtimestamp(timestamp).strftime(pattern)
    except (TypeError, ValueError, OverflowError, OSError):
        return '—'


class Composer(Gtk.TextView):
    __gsignals__ = {'activate': (GObject.SignalFlags.RUN_LAST, None, ())}

    def __init__(self, text='', *, changed=lambda text: None, rejected=lambda: None):
        super().__init__(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        self.add_css_class('messenger-input')
        self.set_top_margin(10)
        self.set_bottom_margin(10)
        self.set_left_margin(10)
        self.set_right_margin(10)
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
    def __init__(self, card, message, unread, ru):
        super().__init__()
        self.card = card
        name = card.get('name') or card['address'][:12]
        self.search_name = name.casefold()
        row = Gtk.Box(spacing=10)
        row.add_css_class('messenger-dialog')
        avatar = Gtk.Label(label=initials(card))
        avatar.add_css_class('messenger-avatar')
        avatar.add_css_class('avatar-' + str(hashlib.sha256(card['address'].encode()).digest()[0] % 4))
        row.append(avatar)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        title = Gtk.Label(label=name, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=18)
        title.add_css_class('heading')
        self.preview = Gtk.Label(label=preview(message, ru), xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=22)
        self.preview.add_css_class('dim-label')
        labels.append(title)
        labels.append(self.preview)
        row.append(labels)
        trailing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        timestamp = Gtk.Label(label=stamp(message['timestamp']) if message else '')
        timestamp.add_css_class('caption')
        trailing.append(timestamp)
        self.badge = Gtk.Label(label=str(unread), halign=Gtk.Align.END, visible=bool(unread))
        self.badge.add_css_class('messenger-unread')
        trailing.append(self.badge)
        row.append(trailing)
        self.set_child(row)
        accessible(self, name + (f' · {unread} ' + ('непрочитанных' if ru else 'unread') if unread else ''))


class Bubble(Gtk.Box):
    def __init__(self, pane, message, grouped=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.message = message
        self.set_halign(Gtk.Align.END if message['outgoing'] else Gtk.Align.START)
        self.set_margin_top(2 if grouped else 10)
        self.add_css_class('messenger-bubble')
        self.add_css_class('outgoing' if message['outgoing'] else 'incoming')
        if grouped:
            self.add_css_class('grouped')
        kind = message.get('kind', 'text')
        if kind == 'audio':
            duration = message.get('duration_ms', 0) // 1000
            label = pane.words('Голосовое сообщение', 'Voice message') + f' · {duration // 60}:{duration % 60:02}'
            self.play = icon_button('media-playback-start-symbolic', label, lambda: pane.play_voice(message['id']))
            audio = Gtk.Box(spacing=8)
            audio.append(self.play)
            audio.append(Gtk.Label(label=label, wrap=True, max_width_chars=24))
            self.append(audio)
        elif kind == 'file':
            # The name is what the sender wrote: it is shown, never opened or run from here.
            name, size = message.get('name', ''), file_size(message.get('size', 0), pane.ru)
            attachment = Gtk.Box(spacing=8)
            attachment.append(Gtk.Image(icon_name='mail-attachment-symbolic'))
            titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            titles.append(Gtk.Label(label=name, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=28))
            titles.append(Gtk.Label(label=size, xalign=0, css_classes=['caption', 'dim-label']))
            attachment.append(titles)
            self.save = icon_button('document-save-symbolic',
                                    pane.words('Сохранить файл', 'Save file') + ' · ' + name + ' · ' + size,
                                    lambda: pane.save_file(message))
            attachment.append(self.save)
            self.append(attachment)
            if message['text']:
                self.append(SmileyLabel(message['text'], pane.animation_clock))
        else:
            text = SmileyLabel(message['text'], pane.animation_clock)
            self.append(text)
        if message.get('hold') == 'contact_update':
            self.append(Gtk.Label(label=pane.words('Отправится, когда собеседник обновит приложение.',
                                                   'Will be sent once your contact updates the app.'),
                                  xalign=0, wrap=True, max_width_chars=32, css_classes=['caption', 'dim-label']))
        footer = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        timestamp = stamp(message['timestamp'])
        if message.get('revision', 0) > 0:
            timestamp += ' · ' + pane.words('изменено', 'edited')
        if message.get('via') == 'radio':
            timestamp += ' · ' + pane.words('по радио', 'by radio')
        footer.append(Gtk.Label(label=timestamp, css_classes=['caption', 'dim-label']))
        if message['outgoing']:
            label = pane.delivery_label(message['status'])
            symbols = {'queued': '◷', 'sending': '↑', 'relayed': '↥', 'recipient_stored': '✓', 'delivered': '✓', 'failed': '!', 'expired': '!'}
            footer.append(accessible(Gtk.Label(label=symbols.get(message['status'], '·')), label))
        self.menu = accessible(Gtk.MenuButton(icon_name='view-more-symbolic'), pane.words('Действия с сообщением', 'Message actions'))
        self.menu.add_css_class('flat')
        popover = Gtk.Popover()
        choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.actions = {}
        if message['outgoing'] and kind == 'text':
            self.actions['edit'] = (pane.words('Изменить', 'Edit'), pane.edit)
        self.actions['delete'] = (pane.words('Удалить у себя', 'Delete for me'), pane.delete_message)
        for name, (label, action) in self.actions.items():
            button = Gtk.Button(label=label)
            button.connect('clicked', lambda *_, action=action: (popover.popdown(), action(message)))
            choices.append(button)
            self.actions[name] = button
        popover.set_child(choices)
        self.menu.set_popover(popover)
        footer.append(self.menu)
        self.append(footer)
