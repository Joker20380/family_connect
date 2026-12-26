"""The messenger in the window: the list of conversations or one page of it, always one of them at a time."""
import base64
import os
from pathlib import Path

from gi.repository import Gdk, Gio, GLib, Gtk

from chat_strings import STRINGS
from chat_ui import ChatPane, ERRORS
from messenger_widgets import Bubble, Composer, DialogRow, accessible, file_size, reconcile, title_of
from smiley_widgets import AnimationClock, SmileyPicker
from messenger.v2.model import MAX_FILE, MAX_TEXT, safe_name

# Messages in one page of a conversation, and how many earlier pages one conversation keeps on the screen.
PAGE = 50
MAX_DEPTH = 40


def attachment(selected):
    """The name and the size of a file that the person chose to send. It is not opened for that."""
    try:
        info = selected.query_info('standard::type,standard::display-name,standard::size', Gio.FileQueryInfoFlags.NONE, None)
    except GLib.Error:
        raise RuntimeError('file_unreadable') from None
    if info.get_file_type() != Gio.FileType.REGULAR:
        raise RuntimeError('file_unreadable')
    size = info.get_size()
    if size > MAX_FILE:
        raise RuntimeError('file_too_large')
    if not size:
        raise RuntimeError('file_empty')
    return safe_name(info.get_display_name()), size


def read_attachment(selected):
    """The name and the bytes of a file that the person chose to send. Never more than the core takes."""
    name, _ = attachment(selected)
    try:
        stream = selected.read(None)
        try:
            parts, size = [], 0
            while size <= MAX_FILE:
                part = stream.read_bytes(MAX_FILE + 1 - size, None).get_data()
                if not part:
                    break
                parts.append(part)
                size += len(part)
        finally:
            stream.close(None)
    except GLib.Error:
        raise RuntimeError('file_unreadable') from None
    if size > MAX_FILE:
        raise RuntimeError('file_too_large')
    if not size:
        raise RuntimeError('file_empty')
    return name, b''.join(parts)


def preparation_status():
    from backend import system_component_status
    component = system_component_status()
    prepared = all((Path('/run') / directory / (str(os.getuid()) + '.chat.sock')).is_socket()
                   for directory in ('family-connect-chat-direct', 'family-connect-chat-mesh'))
    return component, prepared


class MessengerPane(ChatPane):
    def __init__(self, *, moves=lambda: False, **options):
        self.animation_clock = AnimationClock(moves)
        self.animation_root = None
        self.animation_signal = 0
        self.component, self.prepared = 'UNKNOWN', False
        self.open_error = None
        self.status_busy = False
        self.sidebar_snapshot = None
        self.loaded_contacts = 50
        self.displayed_address = self.compose = None
        self.rows, self.dialog_rows = [], []
        self.depth, self.older = 0, None
        self.revision_seen = None
        self.refresh_wanted = False
        self.background, self.waiting = False, None
        self.keep_distance = None
        self.file_chooser = None
        self.cards = {}
        self.unread_events = 0
        self.radio_screen = None
        self.offline = False
        self.writing = ()       # The parts of the writing row that give way to a recording.
        super().__init__(moves=moves, **options)
        look, parts = self.look, self.look.parts
        self.connect('map', self.animation_mapped)
        self.connect('unmap', lambda *_: self.animation_clock.set_active(False))
        self.split = Gtk.Stack(vexpand=True, hhomogeneous=False, vhomogeneous=False)
        self.append(self.split)
        self.sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.split.add_named(self.sidebar, 'dialogs')
        self.detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.split.add_named(self.detail, 'conversation')
        # The list: the search when it is wanted, the two keys, the conversations.
        self.search = Gtk.Entry(css_classes=['chat-find'], hexpand=True)
        self.search.connect('changed', self.searched)
        self.search_close = look.bit('×', '', self.close_search)
        self.search_row = Gtk.Box(css_classes=['chat-search'], visible=False)
        self.search_row.append(self.search)
        self.search_row.append(self.search_close)
        self.add_button = look.key('', self.add_contact)
        self.events_button = look.key('', self.service_events)
        self.nobody = look.label(css='chat-text chat-quiet', visible=False)
        self.empty = look.label(css='chat-text chat-quiet', visible=False)
        self.dialogs = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=['chat-list'])
        self.dialogs.set_filter_func(lambda row: self.search.get_text().strip().casefold() in row.search_name)
        self.dialogs.connect('row-activated', lambda box, row: self.conversation(row.card))
        self.more_contacts = look.key('', self.load_contacts)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['chat-page'])
        for part in (self.search_row, self.add_button, self.events_button, self.nobody, self.empty, self.dialogs, self.more_contacts):
            page.append(part)
        whole, self.sidebar_scroll = parts.scrolled(page)
        self.sidebar.append(self.notice.labels[0])
        self.sidebar.append(whole)
        # What is still missing before messages can go: over the list, or on the page inside while that one is open.
        self.status_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['chat-card'], visible=False)
        self.status_label = look.label()
        self.status_action = look.key('', self.onboarding_action)
        self.status_card.append(self.status_label)
        self.status_card.append(self.status_action)
        # A page inside: a conversation with its writing row, a card, a form, the notices, the radio.
        self.attach_button = look.bit(look.sign('clip'), '', self.attach)
        self.heading.insert_child_after(self.attach_button, self.title)
        whole, self.messages_scroll = parts.scrolled(self.content)
        self.follow_bottom = True
        self.messages_scroll.get_vadjustment().connect('changed', self.history_layout)
        self.messages_scroll.get_vadjustment().connect('value-changed', self.animation_clock.schedule)
        self.composer_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['chat-write'], visible=False)
        for part in (self.heading, self.notice.labels[1], whole, self.composer_box):
            self.detail.append(part)
        self.localize()
        self.welcome()

    @property
    def listed(self):
        """Whether the list of conversations is shown and not a page inside."""
        return self.split.get_visible_child() == self.sidebar

    def localize(self):
        self.add_button.set_label(self.t('chat_add'))
        self.more_contacts.set_label(self.words('Ещё контакты', 'More contacts'))
        self.nobody.set_text(self.words('Никого не нашлось. Проверьте имя.', 'Nobody found. Check the name.'))
        self.empty.set_text(self.t('chat_empty_simple'))
        self.search.set_placeholder_text(self.words('Найти контакт', 'Find a contact'))
        self.look.say(self.search, self.words('Найти контакт', 'Find a contact'))
        self.look.say(self.search_close, self.words('Закрыть поиск', 'Close the search'))
        self.look.say(self.attach_button, self.words('Отправить файл до 120 КБ', 'Send a file up to 120 KB'))
        self.count_events()

    def count_events(self):
        text = self.t('service_events') + (f' · {self.unread_events}' if self.unread_events else '')
        if self.events_button.get_label() != text:
            self.events_button.set_label(text)

    # ---------- menus ----------

    def menu(self, name, items):
        self.show_small(self.look.menu(name, items))

    def list_menu(self):
        self.menu(self.t('chat_menu'), [
            ('add', self.t('chat_add'), self.add_contact), ('card', self.t('chat_profile'), self.profile),
            ('background', self.t('chat_background'), self.notification_settings),
            ('find', self.words('Найти контакт', 'Find a contact'), self.find),
            ('radio', self.words('Рация Meshtastic', 'Meshtastic radio'), self.radio_settings)])

    def conversation_menu(self):
        self.menu(self.words('Действия с разговором', 'Conversation actions'), [
            ('print', self.t('chat_verify'), self.show_fingerprint),
            ('refresh', self.words('Обновить историю', 'Refresh history'), self.renew),
            ('rename', self.t('chat_rename'), self.rename),
            ('clear', self.words('Очистить переписку', 'Clear the conversation'), self.clear_conversation)])

    def show_fingerprint(self):
        if self.peer is not None:
            self.ask(self.fingerprint(self.peer), self.words('ОК', 'OK'), lambda: None, self.t('chat_fingerprint'), '')

    def renew(self):
        """Asks for the messages and for the state of the delivery again."""
        self.last_snapshot = self.older = None
        self.poll()
        self.refresh()

    def find(self):
        self.search_row.set_visible(True)
        self.search.grab_focus()

    def close_search(self):
        self.search.set_text('')
        self.add_button.grab_focus()
        self.search_row.set_visible(False)

    def searched(self, *_):
        self.dialogs.invalidate_filter()
        wanted = self.search.get_text().strip().casefold()
        self.nobody.set_visible(bool(wanted and self.dialog_rows) and not any(wanted in row.search_name for _, row in self.dialog_rows))

    # ---------- pages ----------

    def clear(self, screen, title):
        super().clear(screen, title)
        self.rows = []
        if screen != 'conversation':
            self.displayed_address = self.keep_distance = None
            self.follow_bottom = False      # Every page but a conversation begins at its top.
            self.composer_box.set_visible(False)
        self.show_side(screen)

    def show_side(self, screen):
        """The list, or the page inside with its title and its keys."""
        talk = screen == 'conversation'
        self.split.set_visible_child(self.sidebar if screen == 'contacts' and self.opened else self.detail)
        (self.content.add_css_class if talk else self.content.remove_css_class)('talk')
        self.attach_button.set_visible(talk)
        self.toolbar(back=self.contacts if self.opened and screen != 'contacts' else None, menu=self.conversation_menu if talk else None)
        if talk:
            self.look.say(self.header_menu, self.words('Действия с разговором', 'Conversation actions'))
        self.onboarding()
        self.layout_changed()

    def activate(self, active, ru):
        changed = self.ru != ru
        super().activate(active, ru)
        self.animation_active()
        if active and self.owner is not None and not self.opened and not self.busy:
            self.open(False)
        if changed:
            self.localize()
            self.voice.render()
            self.sidebar_snapshot = None
            self.displayed_address = None
            if self.screen == 'radio' and not self.busy:
                self.radio_settings()
        if active:
            self.check_preparation()

    def resized(self):
        self.displayed_address = self.last_snapshot = None
        self.refresh()

    def animation_mapped(self, *_):
        root = self.get_root()
        if root is not self.animation_root:
            if self.animation_signal:
                self.animation_root.disconnect(self.animation_signal)
            self.animation_root = root
            self.animation_signal = root.connect('notify::is-active', self.animation_active)
        self.animation_active()

    def animation_active(self, *_):
        root = self.get_root()
        foreground = bool(self.active and self.get_mapped() and root and root.is_active())
        self.animation_clock.set_active(foreground)
        if foreground and not self.foreground and self.opened and not self.closing:
            self.poll()     # The window is looked at again: what it shows is read now, not at the next round.

    def request_close(self, callback):
        if self.closing:
            return
        self.animation_clock.close()
        if self.animation_signal:
            self.animation_root.disconnect(self.animation_signal)
            self.animation_signal = 0
        super().request_close(callback)

    def check_preparation(self):
        if self.owner_factory is not None:
            self.component, self.prepared = 'READY', True
            self.onboarding()
            return
        if self.status_busy or self.closing:
            return
        self.status_busy = True
        future = self.pool.submit(preparation_status)
        def finished(result):
            self.status_busy = False
            if not self.closing:
                try:
                    self.component, self.prepared = result.result()
                except Exception:
                    self.component, self.prepared = 'UNKNOWN', False
                self.onboarding()
            return False
        future.add_done_callback(lambda result: GLib.idle_add(finished, result))

    def onboarding(self):
        self.onboarding_kind = ('activation' if self.open_error == 'identity_unavailable' else
                                'keyring' if self.open_error == 'keyring_unavailable' else
                                'system' if self.component != 'READY' else
                                'prepare' if not self.prepared else
                                'create' if not self.opened and self.open_error in (None, 'not_created') else
                                'retry' if not self.opened else 'ready')
        labels = {
            'activation': ('Активируйте этот компьютер', 'Activate this computer', 'Открыть настройки', 'Open Settings'),
            'system': ('Для сообщений нужны системные компоненты.', 'Messaging needs system components.', 'Установить компоненты сообщений', 'Install messaging components'),
            'prepare': ('Остался один шаг перед доставкой сообщений.', 'One more step before messages can be delivered.', 'Включить защищённые сообщения', 'Enable secure messaging'),
            'keyring': ('Разблокируйте системное хранилище ключей. История и ключи сохранены.', 'Unlock the system keyring. History and keys are preserved.', 'Повторить', 'Retry'),
            'create': (*STRINGS['chat_welcome'], *STRINGS['chat_create']),
            'retry': ('Сообщения пока недоступны. Сохранённые данные не изменены.', 'Messages are unavailable. Saved data is unchanged.', 'Повторить', 'Retry'),
        }
        self.status_card.set_visible(self.onboarding_kind != 'ready')
        for key in (self.add_button, self.events_button):
            key.set_sensitive(self.ready)
        if self.onboarding_kind in labels:
            ru, en, action_ru, action_en = labels[self.onboarding_kind]
            self.status_label.set_text(self.words(ru, en))
            self.status_action.set_label(self.words(action_ru, action_en))
            self.status_action.set_sensitive(not self.busy)
        side, line = (self.sidebar, self.notice.labels[0]) if self.listed else (self.detail, self.notice.labels[1])
        if self.status_card.get_parent() != side:
            if self.status_card.get_parent() is not None:
                self.status_card.get_parent().remove(self.status_card)
            side.insert_child_after(self.status_card, line)
        for name in ('chat-form', 'hot'):
            (self.status_card.add_css_class if self.opened else self.status_card.remove_css_class)(name)

    def onboarding_action(self):
        if self.busy or self.closing:
            return
        actions = {'activation': self.show_settings, 'system': self.setup_system,
                   'prepare': self.prepare_services, 'create': lambda: self.open(True),
                   'keyring': lambda: self.open(getattr(self, 'open_mode', False)), 'retry': lambda: self.open(False)}
        action = actions.get(self.onboarding_kind)
        if action:
            action()

    def prepare_services(self):
        from backend import prepare_chat_services
        self.submit(prepare_chat_services, lambda _: self.check_preparation())

    def setup_system(self):
        from backend import setup_candidate_system
        self.submit(setup_candidate_system, lambda _: self.check_preparation())

    def welcome(self):
        """The page before the first start: what is needed is told by the status card."""
        self.clear('welcome', self.t('chat_title'))
        self.notice.set_text('')
        self.notice.rest(self.usual())

    def contacts(self):
        self.clear('contacts', self.t('chat_dialogs'))
        super().contacts()

    def conversation(self, card):
        if self.peer is None or self.peer['address'] != card['address']:
            self.depth, self.older, self.keep_distance = 0, None, None
        super().conversation(card)

    def load_contacts(self):
        self.loaded_contacts += 50
        self.last_snapshot = None
        self.refresh()

    def usual(self):
        """The state of the messenger while there is nothing else to tell."""
        state = self.delivery_state
        if not self.opened:
            return self.t('chat_local_notice')
        if self.offline:
            return self.words('Ожидание сети. Сообщения в очереди сохранены.', 'Waiting for network. Queued messages are saved.')
        if state.get('attached') and state.get('online'):
            return self.words('На связи · Сообщения обновляются автоматически', 'Connected · Messages update automatically')
        return self.words('Проверяем связь…', 'Checking the connection…')

    def abilities(self, address):
        return self.cards.get(address)

    def radio_settings(self):
        """The screen of the Meshtastic radio. Its code is loaded when a person first asks for it."""
        if self.radio_screen is None:
            from messenger_radio import RadioScreen
            self.radio_screen = RadioScreen(self)
        self.radio_screen.show()

    def network(self, online, visible):
        self.offline = not online
        self.notice.rest(self.usual())
        super().network(online, visible)

    def changed(self, revision):
        if not self.closing and revision != self.revision_seen:
            self.refresh()
        return False

    def outdated(self, state):
        # The owner told its revision with the delivery state: a screen that drew it asks for nothing.
        return self.last_snapshot is None or state.get('revision') is None or state['revision'] != self.revision_seen

    def refresh(self):
        if self.busy:
            self.refresh_wanted = True      # Asked again as soon as the running request is answered.
            return
        self.refresh_wanted = False
        super().refresh()

    def submit(self, action, callback, *, interactive=True):
        if self.busy:
            # One request runs at a time. What the person asks for while the screen only refreshes itself
            # waits for that refresh instead of being lost; a second press during their own action is not repeated.
            if self.background and interactive and not self.closing:
                self.waiting = (action, callback)
            return
        self.background = not interactive
        super().submit(action, callback, interactive=interactive)

    def earlier(self):
        if self.peer is None or self.depth >= MAX_DEPTH:
            return
        adjustment = self.messages_scroll.get_vadjustment()
        # The message that is read now stays where it is while earlier ones are put above it.
        self.keep_distance = adjustment.get_upper() - adjustment.get_value()
        self.depth += 1
        self.view_revision += 1
        self.last_snapshot = None
        self.refresh()

    def history_layout(self, adjustment):
        def settled_layout():
            if self.closing:
                return False
            if self.follow_bottom:
                adjustment.set_value(max(0, adjustment.get_upper() - adjustment.get_page_size()))
            elif self.keep_distance is not None:
                adjustment.set_value(max(0, adjustment.get_upper() - self.keep_distance))
            return False
        GLib.idle_add(settled_layout)

    def snapshot(self, address, offset):
        """One request for everything the screen shows; earlier pages are asked for only when something changed."""
        if address in (None, 'service'):
            view = self.owner.invoke('view', address=None)
            page = self.owner.invoke('service_events_page', offset=offset, limit=50) if address else None
            older = None
        else:
            view = self.owner.invoke('view', address=address)
            page, older = view['page'], None
            depth, cache = self.depth, self.older
            if depth and page['before'] is not None:
                # Earlier pages are kept while the owner tells the same revision: nothing has changed then.
                key = (address, depth, page['before'], view['revision'])
                if cache is not None and cache['key'] == key and view['revision'] is not None:
                    older = cache
                else:
                    messages, before = [], page['before']
                    for _ in range(depth):
                        if before is None:
                            break
                        part = self.owner.invoke('page', address=address, before=before, limit=PAGE)
                        messages[:0] = part['messages']
                        before = part['before']
                    older = dict(key=key, messages=messages, before=before)
                page = dict(page, messages=older['messages'] + page['messages'], before=older['before'])
        return {'revision': view['revision'], 'older': older, 'page': page,
                'sidebar': {'conversations': view['conversations'], 'events': view['events']}}

    def display_sidebar(self, result):
        shown = (result, self.loaded_contacts, self.ru)
        if self.sidebar_snapshot == shown:
            return
        self.sidebar_snapshot = shown
        planned = self.voice.plan() if self.voice.address else None
        self.cards = {card['address']: card for card in result['conversations']}
        if self.voice.address and self.voice.plan() != planned:
            self.voice.render()     # What is recorded for the open contact follows what its application said.
        rows = [(('dialog', card, self.ru), lambda card=card: DialogRow(self, card))
                for card in result['conversations'][:self.loaded_contacts]]
        self.dialog_rows = reconcile(self.dialog_rows, rows, self.dialogs.remove,
                                     lambda row, position, previous: self.dialogs.insert(row, position))
        self.unread_events = result['events']['unread']
        self.count_events()
        self.empty.set_visible(not rows)
        self.more_contacts.set_visible(len(result['conversations']) > self.loaded_contacts)
        self.searched()
        self.onboarding()

    def message_rows(self, page):
        """What the conversation shows, top to bottom, as (key, build): a row is built again only when its key changed."""
        rows = []
        if page['before'] is not None:
            if self.depth < MAX_DEPTH:
                rows.append((('earlier', self.ru), lambda: self.look.key(self.words('Раньше', 'Earlier'), self.earlier)))
            else:
                rows.append((('limit', self.ru), lambda: self.look.label(self.words(
                    'Более ранние сообщения здесь не показаны.', 'Earlier messages are not shown here.'), 'chat-text chat-quiet little')))
        elif not page['messages']:
            rows.append((('none', self.ru), lambda: self.look.label(self.words('Сообщений пока нет.', 'No messages yet.'), 'chat-text chat-quiet little')))
        for message in page['messages']:
            rows.append((('message', message, self.ru), lambda message=message: Bubble(self, message)))
        return rows

    def sound(self, message_id):
        """The bubble of a voice message in the open conversation, or None."""
        return next((row for key, row in self.rows if key[0] == 'message' and row.message['id'] == message_id), None)

    def select_dialog(self):
        row = self.dialogs.get_first_child()
        selected = self.peer['address'] if self.peer else None
        self.dialogs.unselect_all()
        while row is not None:
            if row.card['address'] == selected:
                self.dialogs.select_row(row)
            row = row.get_next_sibling()

    def display(self, result):
        revision, older = result.pop('revision', None), result.pop('older', None)
        if older is not None:
            self.older = older
        self.display_sidebar(result['sidebar'])
        self.select_dialog()
        if self.voice.pointer or self.voice.press_timer or self.voice.state in ('starting', 'holding', 'locked'):
            self.revision_seen = None       # Not drawn while a recording is made: the next round asks again.
            return
        self.revision_seen = revision
        if result == self.last_snapshot:
            return
        self.last_snapshot = result
        if self.screen == 'service':
            self.display_events(result['page'])
            return
        if self.peer is None:
            return
        page = result['page']
        address = self.peer['address']
        new_conversation = self.displayed_address != address
        adjustment = self.messages_scroll.get_vadjustment()
        at_bottom = adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 30
        distance, self.keep_distance = self.keep_distance, None
        self.follow_bottom = new_conversation or (at_bottom and distance is None)
        if new_conversation:
            while self.content.get_first_child() is not None:
                self.content.remove(self.content.get_first_child())
            self.rows = []
            self.show_side('conversation')
        self.title.set_text(title_of(self.peer, self.words))
        # Only the rows that differ are touched: a new message adds one bubble and nothing else moves.
        self.rows = reconcile(self.rows, self.message_rows(page), self.content.remove,
                              lambda row, position, previous: self.content.insert_child_after(row, previous))
        if new_conversation:
            self.build_composer(address)
            self.displayed_address = address
        self.composer_box.set_visible(True)
        self.voice.bind(address)
        if distance is not None:
            self.keep_distance = distance
            def release():
                if self.keep_distance == distance:
                    self.keep_distance = None       # The layout has settled: the reader scrolls freely again.
                return False
            GLib.timeout_add(500, release)
        def scroll():
            if self.closing:
                return False
            if self.follow_bottom:
                adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
            elif distance is not None:
                adjustment.set_value(max(0, adjustment.get_upper() - distance))
            return False
        GLib.idle_add(scroll)
        unread = set(page.get('unread') or ())
        receipts = [{'id': message['id'], 'revision': message.get('revision', 0)} for message in page['messages']
                    if not message['outgoing'] and message['id'] in unread]
        if receipts and self.visible_peer() == address:
            self.submit(lambda: self.owner.invoke('visible_read', peer=address, receipts=receipts), lambda _: self.refresh(), interactive=False)

    def build_composer(self, address):
        """The writing row: smileys, the text, the key that sends it, the microphone."""
        writes = self.compose is not None and self.compose.is_focus()
        cursor = self.compose.get_buffer().get_property('cursor-position') if writes else 0
        if self.voice.get_parent() is not None:
            self.voice.get_parent().remove(self.voice)
        while self.composer_box.get_first_child() is not None:
            self.composer_box.remove(self.composer_box.get_first_child())
        look = self.look
        self.byte_count = look.label(css='chat-bytes', xalign=1, visible=False)
        hint = look.label(self.t('chat_message_hint'), 'chat-hint', False, valign=Gtk.Align.START, can_target=False)
        def changed(text):
            self.drafts[address] = text
            hint.set_visible(not text)
            size = len(text.encode('utf-8'))
            self.byte_count.set_text(f'{size} / {MAX_TEXT} ' + self.words('байт', 'bytes'))
            self.byte_count.set_visible(size >= 3500)
            (self.send_button.remove_css_class if text.strip() else self.send_button.add_css_class)('dim')
            self.send_button.sign.turn('' if text.strip() else 'dim')
        def rejected():
            self.notice.set_text(self.words('Не больше 4096 байт. Текст не отправлен.', 'Maximum 4096 bytes. Text was not sent.'))
        self.send_button = look.bit(look.sign('send', 'dim'), self.t('chat_send'), self.send, 'chat-bit wide dim')
        self.compose = accessible(Composer(self.drafts.get(address, ''), changed=changed, rejected=rejected),
                                  self.words('Сообщение. Enter — отправить, Shift+Enter — новая строка.', 'Message. Enter to send, Shift+Enter for a new line.'))
        self.compose.connect('activate', lambda *_: self.send())
        text = Gtk.ScrolledWindow(hexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                  min_content_height=look.parts.px(19), max_content_height=look.parts.px(76),
                                  propagate_natural_height=True, child=self.compose)
        field = Gtk.Overlay(css_classes=['chat-field'], valign=Gtk.Align.END, child=text)
        field.add_overlay(hint)
        self.smileys = SmileyPicker(look, self.words('Смайлики', 'Smileys'), self.words('Отмена', 'Cancel'), self.compose, self.animation_clock)
        self.emoji_button = look.bit(look.sign('face'), self.words('Смайлики ICQ-classic', 'ICQ-classic smileys'),
                                     lambda: self.show_small(self.smileys), 'chat-bit tall')
        self.voice_button = self.voice.record
        self.writing = (self.emoji_button, field, self.send_button)
        row = Gtk.Box()
        for part in (*self.writing, self.voice):
            row.append(part)
        for part in (self.emoji_button, self.send_button):
            part.set_valign(Gtk.Align.END)
        self.composer_box.append(self.byte_count)
        self.composer_box.append(row)
        self.voice.render()
        changed(self.compose.get_text())
        if writes:      # In letters of another size or in another language: whoever writes goes on writing.
            buffer = self.compose.get_buffer()
            buffer.place_cursor(buffer.get_iter_at_offset(cursor))
            self.compose.grab_focus()

    def writing_changed(self):
        """While something is recorded, the recording takes the whole row."""
        for part in self.writing:
            part.set_visible(self.voice.idle)

    def show_voice(self):
        self.voice.record.grab_focus()

    def send(self):
        if self.closing or self.peer is None or (self.busy and not self.background):
            return
        address, text = self.peer['address'], self.compose.get_text()
        if not text.strip() or len(text.encode('utf-8')) > MAX_TEXT:
            return
        self.composer_box.set_sensitive(False)
        def sent(_):
            self.drafts.pop(address, None)
            if self.peer and self.peer['address'] == address:
                self.compose.set_text('')
                self.drafts.pop(address, None)
                self.compose.grab_focus()
            self.last_snapshot = None
            self.refresh()
        def restored(result):
            self.composer_box.set_sensitive(True)
            sent(result)
        self.submit(lambda: self.owner.invoke('queue', address=address, text=text), restored)

    def attach(self):
        if self.closing or self.peer is None or self.file_chooser is not None:
            return
        address = self.peer['address']
        chooser = Gtk.FileChooserNative(title=self.words('Отправить файл', 'Send a file'), transient_for=self.get_root(),
                                        action=Gtk.FileChooserAction.OPEN, accept_label=self.words('Выбрать', 'Choose'),
                                        cancel_label=self.words('Отмена', 'Cancel'))
        def response(dialog, result):
            selected = dialog.get_file() if result == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            self.file_chooser = None
            if selected is not None and self.peer is not None and self.peer['address'] == address:
                self.offer_file(selected)
        self.file_chooser = chooser
        chooser.set_modal(True)
        chooser.connect('response', response)
        chooser.show()

    def offer_file(self, selected):
        """Names the chosen file and its size; it goes only after the answer."""
        address = self.peer['address']
        def found(result):
            if self.peer is None or self.peer['address'] != address:
                return
            text = self.words('Отправить файл «%s» (%s)?', 'Send the file “%s” (%s)?') % (result[0], file_size(result[1], self.ru))
            if self.compose.get_text().strip():
                text += ' ' + self.words('Набранный текст уйдёт вместе с файлом как подпись.', 'The text you typed goes with it as a caption.')
            self.ask(text, self.t('chat_send'),
                     lambda: self.send_file(selected) if self.peer is not None and self.peer['address'] == address else None)
        self.submit(lambda: attachment(selected), found)

    def send_file(self, selected):
        """Sends the chosen file; what is typed in the message field goes with it as its caption."""
        if self.closing or self.peer is None or (self.busy and not self.background):
            return
        address = self.peer['address']
        caption = self.compose.get_text()
        if not caption.strip():
            caption = ''
        self.composer_box.set_sensitive(False)
        def work():
            name, data = read_attachment(selected)
            return self.owner.invoke('queue_file', address=address, name=name,
                                     data=base64.b64encode(data).decode('ascii'), text=caption)
        def sent(_):
            self.composer_box.set_sensitive(True)
            if caption:
                self.drafts.pop(address, None)
                if self.peer and self.peer['address'] == address:
                    self.compose.set_text('')
                    self.drafts.pop(address, None)
            self.last_snapshot = None
            self.refresh()
        self.submit(work, sent)

    def save_file(self, message):
        if self.closing or self.file_chooser is not None:
            return
        chooser = Gtk.FileChooserNative(title=self.words('Сохранить файл', 'Save file'), transient_for=self.get_root(),
                                        action=Gtk.FileChooserAction.SAVE, accept_label=self.words('Сохранить', 'Save'),
                                        cancel_label=self.words('Отмена', 'Cancel'))
        # The name came from the contact. It is one component already; a leading dot would hide the file.
        chooser.set_current_name(safe_name(message.get('name', '')).lstrip('.') or 'file')
        def response(dialog, result):
            selected = dialog.get_file() if result == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            self.file_chooser = None
            if selected is not None:
                self.write_file(message, selected)
        self.file_chooser = chooser
        chooser.set_modal(True)
        chooser.connect('response', response)
        chooser.show()

    def write_file(self, message, selected):
        """Writes a received file where the person chose. Nothing is opened or run."""
        if self.closing:
            return
        def work():
            data = base64.b64decode(self.owner.invoke('file', message_id=message['id'])['data'], validate=True)
            try:
                selected.replace_contents(data, None, False, Gio.FileCreateFlags.NONE, None)
            except GLib.Error:
                raise RuntimeError('file_not_saved') from None
        self.submit(work, lambda _: self.notice.set_text(self.words('Файл сохранён.', 'The file is saved.')))

    def copy_text(self, message):
        self.get_clipboard().set(message['text'])
        self.notice.set_text(self.words('Текст скопирован.', 'The text is copied.'))

    def delete_message(self, message):
        if self.closing or self.peer is None:
            return
        card = self.peer
        # Only what the core does is promised: the copy of the contact is never touched, and a message
        # that waits for delivery leaves the queue, whether an earlier attempt reached the node or not.
        waits = message['outgoing'] and message['status'] in ('queued', 'sending')
        def delete():
            if self.voice.player is not None and self.voice.playing == message['id']:
                self.voice.cancel()
            self.submit(lambda: self.owner.invoke('delete_message', message_id=message['id']), lambda _: self.conversation(card))
        self.ask(self.words('Сообщение ещё не доставлено. После удаления приложение перестанет его отправлять.',
                            'The message has not been delivered yet. Once deleted, the app stops sending it.') if waits else
                 self.words('Сообщение будет удалено только на этом устройстве. У собеседника оно останется.',
                            'The message will be deleted on this device only. Your contact keeps their copy.'),
                 self.words('Удалить', 'Delete'), delete)

    def clear_conversation(self):
        if self.closing or self.peer is None:
            return
        card = self.peer
        def clear():
            if self.voice.player is not None:
                self.voice.cancel()
            self.submit(lambda: self.owner.invoke('delete_conversation', address=card['address']), lambda _: self.conversation(card))
        self.ask(self.words('Все сообщения этого разговора будут удалены только на этом устройстве. Контакт останется. '
                            'Сообщения, которые ещё не доставлены, приложение перестанет отправлять.',
                            'Every message of this conversation will be deleted on this device only. The contact stays. '
                            'Messages that have not been delivered yet stop being sent.'),
                 self.words('Удалить', 'Delete'), clear)

    def complete(self, future, callback):
        try:
            future.result()
        except Exception as failure:
            self.open_error = 'runtime_unavailable' if isinstance(failure, ImportError) else str(failure)
            if not self.opened and not self.closing:
                self.busy = False
                self.content.set_sensitive(True)
                self.welcome()
                if self.open_error not in ('not_created', 'identity_unavailable', 'keyring_unavailable'):
                    self.notice.set_text(ERRORS.get(self.open_error, ERRORS['store_unavailable'])[0 if self.ru else 1])
                return False
        else:
            self.open_error = None
        result = super().complete(future, callback)
        if self.notice.get_text() == self.t('chat_local_only'):
            self.notice.set_text('')
        if not self.closing:
            self.composer_box.set_sensitive(True)
        self.onboarding()
        if not self.closing and not self.busy:
            # What was asked for while the request ran: first the person's own action, then a fresh view.
            waiting, self.waiting = self.waiting, None
            if waiting is not None:
                self.submit(*waiting)
            if self.refresh_wanted and not self.busy:
                self.refresh()
        return result

    def edit(self, message):
        card = self.peer
        self.clear('edit', self.words('Редактировать сообщение', 'Edit message'))
        self.toolbar(back=lambda: self.conversation(card))
        self.edited = accessible(Composer(message['text'], rejected=lambda: self.notice.set_text(self.words('Не больше 4096 байт.', 'Maximum 4096 bytes.'))),
                                 self.words('Текст сообщения', 'Message text'))
        self.under(self.edited, 'many')
        def save():
            text = self.edited.get_text()
            if text.strip():
                self.submit(lambda: self.owner.invoke('edit_message', address=card['address'], message_id=message['id'], text=text),
                            lambda _: self.conversation(card))
        self.button(self.words('Сохранить изменения', 'Save changes'), save)
        self.edited.grab_focus()

    def play_voice(self, message_id):
        """The key of a voice message: it plays, lets it pause, and goes on where it stopped."""
        if self.voice.player is not None and self.voice.playing == message_id:
            self.voice.submit(self.voice.toggle_pause, lambda _: None)
        else:
            self.voice.play_message(message_id)

    def key_pressed(self, controller, keyval, keycode, modifiers):
        if keyval == Gdk.KEY_Escape and self.listed and self.search_row.get_visible():
            self.close_search()
            return True
        return super().key_pressed(controller, keyval, keycode, modifiers)

    def delivery_text(self):
        failed = self.delivery_state.get('registration_error') or self.delivery_state.get('error')
        if self.delivery_state.get('radio') == 'ready' and (failed or self.offline):
            return self.words('Сервер недоступен: короткие сообщения идут через рацию.',
                              'The server is out of reach: short messages go by radio.')
        if failed:
            return self.words('Пока не удалось доставить сообщения. История и черновики сохранены.', 'Messages cannot be delivered yet. History and drafts are safe.')
        return ''
