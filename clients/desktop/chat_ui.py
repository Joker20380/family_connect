"""GTK front end for the shared encrypted chat owner; no keys enter widget state."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gi.repository import Gtk, Gio, GLib, Gdk, Pango

from chat_strings import STRINGS
from chat_notifications import Notifications
from messenger_look import CSS, Look
from messenger_widgets import date_and_time


ERRORS = {
    'identity_unavailable': ('Сначала активируйте этот компьютер в настройках.', 'Activate this computer in Settings first.'),
    'keyring_unavailable': ('Разблокируйте системное хранилище ключей. История не изменена.', 'Unlock the system keyring. History is unchanged.'),
    'identity_mismatch': ('История принадлежит другому устройству. Ключи не заменены.', 'History belongs to another device. Keys were not replaced.'),
    'store_unavailable': ('Не удалось открыть историю. Данные не сброшены.', 'History could not be opened. Data was not reset.'),
    'invalid_input': ('Проверьте введённые данные.', 'Check the entered values.'),
    'own_contact': ('Это ваша карточка.', 'This is your own contact card.'),
    'fingerprint_mismatch': ('Отпечаток не совпадает.', 'The fingerprint does not match.'),
    'unverified_contact': ('Сначала проверьте контакт.', 'Verify the contact first.'),
    'message_not_saved': ('Сообщение не сохранено. Черновик оставлен.', 'Message was not saved. Your draft is retained.'),
    'contact_not_saved': ('Контакт не сохранён: список контактов заполнен.', 'The contact was not saved: the contact list is full.'),
    'contact_changed': ('Этот адрес уже сохранён с другим ключом. Контакт не изменён.', 'This address is already saved with another key. The contact was not changed.'),
    'close_pending': ('Завершаем доставку перед закрытием…', 'Stopping delivery before closing…'),
    'runtime_unavailable': ('Компоненты мессенджера не установлены.', 'Messaging components are not installed.'),
    'service_unavailable': ('Пользовательская служба мессенджера недоступна. История и ключи сохранены.', 'The user messaging service is unavailable. History and keys are preserved.'),
    'operation_outcome_unknown': ('Ответ службы потерян. Проверьте историю перед повторной отправкой; сообщение могло сохраниться.', 'The service reply was lost. Check history before resending; the message may have been saved.'),
    'busy': ('Служба занята. Повторите после завершения текущей операции.', 'The service is busy. Retry after the current operation completes.'),
    'request_expired': ('Запрос устарел. Обновите экран и повторите.', 'The request expired. Refresh the view and retry.'),
    'response_too_large': ('Ответ слишком большой. Откройте отдельную страницу истории.', 'The reply is too large. Open an individual history page.'),
    'file_too_large': ('Файл больше 120 КБ. Он не отправлен.', 'The file is over 120 KB. It was not sent.'),
    'file_empty': ('Файл пуст. Он не отправлен.', 'The file is empty. It was not sent.'),
    'file_unreadable': ('Файл не удалось прочитать. Он не отправлен.', 'The file could not be read. It was not sent.'),
    'file_not_saved': ('Файл не удалось сохранить. Сообщение осталось в истории.', 'The file could not be saved. The message stays in history.'),
}


class Notice:
    """The line under the header, on the page of the list and on the pages inside alike.

    While there is nothing to tell, ``get_text`` is empty and the line shows the usual state of the messenger.
    """

    def __init__(self, look):
        self.labels = [look.label(css='chat-status', selectable=True, focusable=False) for _ in range(2)]
        self.text = self.usual = ''

    def get_text(self):
        return self.text

    def set_text(self, text):
        self.text = text
        self.show()

    def rest(self, usual):
        self.usual = usual
        self.show()

    def show(self):
        for label in self.labels:
            if label.get_text() != (self.text or self.usual):
                label.set_text(self.text or self.usual)


class ChatPane(Gtk.Box):
    """The chats of the window.

    parts: the module of the window with its drawing and its colours; show_small(panel) lays a menu or a question over
    the window; moves() tells whether anything may move now; layout_changed() lets the header follow the page.
    """
    css = CSS

    def __init__(self, *, parts, show_small, moves=lambda: False, owner_factory=None, audio_source=None, audio_sink=None,
                 notification_factory=Notifications, show_chat=None, show_settings=None, layout_changed=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.look = Look(parts)
        self.show_small, self.moves = show_small, moves
        self.owner_factory = owner_factory
        self.owner = None
        self.show_chat = show_chat
        self.show_settings = show_settings
        self.layout_changed = layout_changed or (lambda: None)
        self.notifications = notification_factory(self.notification_open)
        self.notices_busy = False
        self.posting = set()
        self.pending_notice = None
        self.foreground = False
        self.events_unavailable = False
        self.delivery_state = {}
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='fc-chat-owner')
        self.network_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='fc-chat-registration')
        self.network_busy = False
        # ``background``: the running request only refreshes the page, so a press is answered as usual.
        self.busy = self.background = self.closing = self.active = self.opened = False
        self.ru = True
        self.screen = 'welcome'
        self.view_revision = 0
        self.held = None        # Where the keyboard was when the page began to wait.
        self.peer = None
        self.offset = 0
        self.drafts = {}
        self.last_snapshot = None
        from chat_voice import VoiceControls
        self.voice = VoiceControls(self, source_factory=audio_source, sink_factory=audio_sink)
        self.back_action = self.menu_action = None
        self.title = self.look.label(css='chat-title', wrap=False, ellipsize=Pango.EllipsizeMode.END, hexpand=True,
                                     accessible_role=Gtk.AccessibleRole.HEADING)
        self.header_back = self.look.bit('‹', '', lambda: self.back_action() if self.back_action and self.free else None)
        self.header_menu = self.look.bit('', '', lambda: self.menu_action() if self.menu_action and self.free else None, 'chat-bit word')
        self.heading = Gtk.Box(css_classes=['chat-heading'])
        for part in (self.header_back, self.title, self.header_menu):
            self.heading.append(part)
        # ``place`` is where the next text or key goes: the page itself or the last frame on it.
        self.content = self.place = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['chat-page'])
        self.notice = Notice(self.look)
        from chat_announcements import Announcements
        self.announcements = Announcements(self)
        self.timer = GLib.timeout_add_seconds(6, self.poll)
        keys = Gtk.EventControllerKey()
        keys.connect('key-pressed', self.key_pressed)
        self.add_controller(keys)

    @property
    def free(self):
        """Whether a press can be answered now."""
        return not self.closing and (not self.busy or self.background)

    @property
    def ready(self):
        """Whether the chats are open and the menu of their list can be used."""
        return self.opened and self.free

    def t(self, name):
        return STRINGS[name][0 if self.ru else 1]

    def words(self, ru, en):
        return ru if self.ru else en

    def clear(self, screen, title):
        self.view_revision += 1
        if screen != 'conversation':
            self.voice.leave()
        self.screen = screen
        self.title.set_text(title)
        self.place = self.content
        window = self.get_root()
        focused = window.get_focus() if window is not None else None
        if focused is not None and focused.is_ancestor(self.content) and not self.header_back.grab_focus():
            window.set_focus(None)      # A field is never taken away with the keyboard still in it.
        while self.content.get_first_child() is not None:
            self.content.remove(self.content.get_first_child())

    def toolbar(self, *, back=None, menu=None):
        self.back_action, self.menu_action = back, menu
        self.header_back.set_visible(back is not None)
        (self.title.remove_css_class if back else self.title.add_css_class)('alone')
        self.header_menu.set_visible(menu is not None)
        self.header_menu.set_label(self.words('Опции', 'Options'))
        self.look.say(self.header_back, self.t('chat_dialogs'))
        self.look.say(self.header_menu, self.t('chat_menu'))

    def section(self, css=''):
        """A frame on the page: what is added next goes into it."""
        self.place = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['chat-form', *css.split()])
        self.content.append(self.place)
        return self.place

    def label(self, text, selectable=False):
        widget = self.look.label(text, selectable=selectable)
        self.place.append(widget)
        return widget

    def button(self, text, action):
        widget = self.look.key(text, action)
        self.place.append(widget)
        return widget

    def entry(self, text='', maximum=4096, hint='', css=''):
        """A field with a line under it; the line shows where the keyboard is."""
        widget = Gtk.Entry(text=text, max_length=maximum, hexpand=True, css_classes=['chat-entry', *css.split()])
        if hint:
            widget.set_placeholder_text(hint)
            self.look.say(widget, hint)
        self.under(widget)
        return widget

    def under(self, widget, css=''):
        line = Gtk.Box(css_classes=['chat-under', *css.split()])
        line.append(widget)
        self.place.append(line)
        return line

    def ask(self, text, accept, accepted, title='', cancel=None):
        """A question over the page. Nothing happens before it is accepted."""
        panel = self.look.question(text, accept, accepted, self.words('Отмена', 'Cancel') if cancel is None else cancel, title)
        self.show_small(panel)
        return panel

    def submit(self, action, callback, *, interactive=True):
        if self.busy or self.closing:
            return
        self.busy = True
        if interactive:
            # The page waits for the answer. The keyboard leaves it first and comes back to the same place.
            window = self.get_root()
            focused = window.get_focus() if window is not None else None
            self.held = focused if focused is not None and focused.is_ancestor(self.content) else None
            if self.held is not None:
                window.set_focus(None)
            self.content.set_sensitive(False)
        future = self.pool.submit(action)
        future.add_done_callback(lambda result: GLib.idle_add(self.complete, result, callback))

    def complete(self, future, callback):
        self.busy = False
        if self.closing:
            return False
        self.content.set_sensitive(True)
        held, self.held = self.held, None
        if held is not None and held.get_mapped() and self.get_root().get_focus() is None:
            held.grab_focus()
        try:
            result = future.result()
        except Exception as failure:
            code = 'runtime_unavailable' if isinstance(failure, ImportError) else str(failure)
            if code == 'not_created':
                self.welcome()
            else:
                self.notice.set_text(ERRORS.get(code, ERRORS['store_unavailable'])[0 if self.ru else 1])
        else:
            callback(result)
        self.notice.rest(self.usual())
        if self.pending_notice is not None and not self.busy:
            self.notification_open(self.pending_notice)
        self.layout_changed()
        return False

    def activate(self, active, ru):
        changed = self.ru != ru
        self.ru, self.active = ru, active
        if not active:
            self.view_revision += 1
            self.voice.leave()
        if active and self.owner is None and not self.busy:
            self.open(False)
        elif changed and not self.busy:
            if not self.opened:
                self.welcome()
            elif self.screen in ('contacts', 'conversation', 'service'):
                self.last_snapshot = None
                self.refresh()
            elif self.screen == 'profile':
                self.profile()
            elif self.screen == 'notifications':
                self.notification_settings()
            elif self.screen in ('add', 'verify', 'rename', 'edit'):
                self.contacts()     # A form in two languages would lose what was typed anyway.
            elif self.screen.startswith('notice-'):
                self.announcements.localize()
        if changed:
            self.notice.rest(self.usual())
        if self.opened:
            self.poll()
        if active and self.opened and not self.busy:
            self.refresh()

    def open(self, create):
        self.open_mode = create
        def work():
            if self.owner is None:
                if self.owner_factory is not None:
                    self.owner = self.owner_factory()
                else:
                    from provisioning.chat_client import ChatClient
                    self.owner = ChatClient()
            return self.owner.open(create=create)
        def ready(_):
            self.opened = True
            if getattr(self.owner, 'owns_notifications', False):
                self.notifications.close()
            if hasattr(self.owner, 'listen'):
                # The owner speaks from a thread of its own or from the main loop; widgets are touched in the main loop only.
                self.owner.listen(lambda revision: GLib.idle_add(self.changed, revision))
            self.notice.set_text('')
            self.contacts()
        self.submit(work, ready)

    def changed(self, revision):
        """The owner says that something this screen shows may have changed."""
        if not self.closing:
            self.refresh()
        return False

    def resized(self):
        """The letters have another size now: what was measured for the old one is made again."""

    def usual(self):
        """What the line under the header says while there is nothing else to tell."""
        return ''

    def outdated(self, state):
        """Whether the screen has to ask for its data again after a round of the delivery state."""
        return True

    def abilities(self, address):
        """The contact's card with what its application can do, as this screen last saw it; None while unknown."""
        return None

    def voice_mode(self):
        """The chosen quality of voice messages, or None while the chats are closed: then it can be neither read nor changed."""
        return self.voice.settings['mode'] if self.voice.known and self.opened and not self.closing else None

    def choose_voice(self, mode):
        self.voice.choose(mode)

    def resume_existing(self):
        if not self.closing and self.owner is None and (Path.home() / '.local/share/family-connect/chat/account.json').exists():
            self.open(False)
        return False

    def visible_peer(self):
        root = self.get_root()
        if not self.active or not self.get_mapped() or root is None or not root.is_active():
            return None
        if self.screen == 'service':
            return 'service'
        if self.screen == 'conversation' and self.peer:
            return self.peer['address']
        return None

    def notification_open(self, peer):
        if self.closing or not self.opened:
            return
        present = self.pending_notice is None
        self.pending_notice = peer
        if present and self.show_chat:
            self.show_chat()
        if self.busy:
            return
        self.pending_notice = None
        self.notifications.withdraw(peer)
        if peer == 'service':
            self.service_events()
        else:
            def opened(cards):
                card = next((card for card in cards if card['address'] == peer), None)
                if card:
                    self.conversation(card)
            self.submit(lambda: self.owner.invoke('contacts'), opened)

    def refresh_notifications(self):
        if not self.opened or self.closing or self.notices_busy or getattr(self.owner, 'owns_notifications', False):
            return
        self.notices_busy = True
        future = self.pool.submit(self.owner.invoke, 'notification_snapshot')
        def complete(result):
            self.notices_busy = False
            if self.closing:
                return False
            try:
                snapshot = result.result()
            except Exception:
                return False
            visible = self.visible_peer()
            enabled = snapshot['settings']['notifications']
            self.notifications.retain(set(snapshot['peers']) - {visible} if enabled else set())
            if enabled:
                for batch in snapshot['batches']:
                    peer = batch['peer']
                    if peer == visible or peer in self.posting:
                        continue
                    self.posting.add(peer)
                    self.notifications.notify(peer, batch['unread'], self.ru,
                        lambda accepted, batch=batch: self.notification_posted(batch, accepted))
            return False
        future.add_done_callback(lambda result: GLib.idle_add(complete, result))

    def notification_posted(self, batch, accepted):
        peer = batch['peer']
        if not accepted or self.closing:
            self.posting.discard(peer)
            return
        future = self.pool.submit(self.owner.invoke, 'notification_posted', peer=peer, receipts=batch['receipts'])
        def completed(result):
            self.posting.discard(peer)
            try:
                result.result()
            except Exception:
                pass
            return False
        future.add_done_callback(lambda result: GLib.idle_add(completed, result))

    def contacts(self):
        self.view_revision += 1
        self.voice.leave()
        self.peer = None
        self.offset = 0
        self.screen = 'contacts'
        self.last_snapshot = None
        self.refresh()

    def refresh(self):
        if self.active and self.opened and self.screen in ('contacts', 'conversation', 'service'):
            revision, offset = self.view_revision, self.offset
            address = 'service' if self.screen == 'service' else self.peer['address'] if self.peer else None
            def display(result):
                if revision == self.view_revision:
                    self.display(result)
                else:
                    self.refresh()
            self.submit(lambda: self.snapshot(address, offset), display, interactive=False)

    def service_events(self):
        self.clear('service', self.t('service_events'))
        self.peer = None
        self.offset = 0
        self.last_snapshot = None
        self.refresh()

    def display_events(self, result):
        self.clear('service', self.t('service_events'))
        self.toolbar(back=self.contacts, menu=self.announcements.listing)
        events = result['events']
        if not events:
            self.label(self.t('service_events_empty')).add_css_class('fc-text-muted')
        if self.offset:
            self.button(self.words('Предыдущие', 'Previous'), lambda: self.page(max(0, self.offset - 50)))
        for event in events:
            self.section()
            kind = event.get('kind', 'information')
            if event.get('publisher'):
                publisher = self.label(self.t('exit_official'))
                publisher.add_css_class('fc-chat-key-caption')
                publisher.add_css_class('fc-chat-amber')
            self.label(self.t('event_' + kind)).add_css_class('fc-chat-key-caption')
            self.label(event['title']).add_css_class('fc-chat-notice-title')
            self.label(event['body'], True)
            targets = ' · '.join(event['platforms'])
            if 'min_version' in event:
                targets += ' · ' + self.t('event_builds').replace('%1$s', str(event['min_version'])).replace('%2$s', str(event['max_version']))
            lines = [self.t('event_valid_until').replace('%1$s', self.event_date(event['expires'])), targets]
            if event.get('revision', 1) > 1:
                lines.append(self.t('notice_edited'))
            lines.append(event['author'] + ' · ' + self.event_date(event['created']))
            self.label('\n'.join(lines)).add_css_class('fc-chat-notice-date')
            if kind == 'update' and self.show_settings:
                self.button(self.t('update_check'), self.show_settings)
        self.place = self.content
        if result['next_offset'] is not None:
            self.button(self.words('Следующие', 'Next'), lambda: self.page(result['next_offset']))
        if self.events_unavailable:
            self.label(self.t('service_events_unavailable')).add_css_class('fc-chat-notice-hint')
        receipts = [{'id': event['id'], 'revision': event.get('revision', 1)} for event in events if not event['read']]
        if receipts and self.visible_peer() == 'service':
            self.submit(lambda: self.owner.invoke('visible_read', peer='service', receipts=receipts), lambda _: self.refresh(), interactive=False)

    def event_date(self, timestamp):
        return date_and_time(timestamp, self.ru)

    def notification_settings(self):
        def display(settings):
            self.clear('notifications', self.t('chat_notifications'))
            self.delivery_switches = {}
            for field, operation, label in (
                    ('background', 'background_delivery', self.t('chat_background_hint')),
                    ('notifications', 'notification_settings', self.t('chat_enable_notifications'))):
                row = Gtk.Box(css_classes=['chat-toggle'])
                caption = self.look.label(label, '', hexpand=True)
                toggle = self.look.parts.switch(label)
                toggle.set_active(settings[field])
                row.append(caption)
                row.append(toggle)
                self.delivery_switches[field] = toggle
                def changed(widget, spec, operation=operation, field=field):
                    if self.busy:
                        widget.set_active(settings[field])
                        return
                    enabled = widget.get_active()
                    if enabled == settings[field]:
                        return
                    def saved(result):
                        settings.update(result)
                        widget.set_active(result[field])
                        self.settings_changed()
                    self.submit(lambda: self.owner.invoke(operation, enabled=enabled), saved, interactive=False)
                toggle.connect('notify::active', changed)
                click = Gtk.GestureClick()
                click.connect('released', lambda *_, toggle=toggle: toggle.activate())
                caption.add_controller(click)
                self.content.append(row)
            for text in (
                    self.words('Фоновая доставка работает в пользовательской службе после закрытия окна. Отключите её здесь, чтобы остановить доставку без открытого чата.',
                               'Background delivery continues in the user service after the window closes. Disable it here to stop delivery when no chat window is open.')
                    if getattr(self.owner, 'owns_notifications', False) else
                    self.words('Доставка продолжается на других вкладках и при свёрнутом окне. Выход из приложения останавливает мессенджер.',
                               'Delivery continues on other tabs and while minimized. Quitting the app stops messaging.'),
                    self.words('Системные уведомления не содержат текст, аудио или имя контакта.',
                               'System notifications contain no message text, audio or contact name.')):
                self.label(text).add_css_class('fc-chat-notice-hint')
            if self.owner_factory is None:
                from backend import CANDIDATE_SETUP
                if CANDIDATE_SETUP is not None:
                    self.button(self.words('Установить системный компонент (без VPN)', 'Install system component (no VPN)'), self.setup_system)
                self.button(self.words('Подготовить защищённый доступ чатов (без VPN)', 'Prepare protected chat access (no VPN)'), self.prepare_services)
        self.submit(lambda: self.owner.invoke('delivery_settings'), display)

    def prepare_services(self):
        from backend import prepare_chat_services
        self.submit(prepare_chat_services, lambda _: self.notice.set_text(self.words(
            'Службы чатов готовы. VPN не включён; настройки фоновой доставки сохранены.',
            'Chat services are ready. VPN is unchanged; background delivery settings are preserved.')))

    def setup_system(self):
        from backend import setup_candidate_system
        self.submit(setup_candidate_system, lambda _: self.notice.set_text(self.words(
            'Системный компонент установлен. Подготовьте службы чатов отдельно.',
            'System component installed. Prepare chat services separately.')))

    def settings_changed(self):
        self.refresh_notifications()
        self.poll()

    def delivery_label(self, status):
        labels = {'queued': ('В очереди', 'Queued'), 'sending': ('Отправляется', 'Sending'),
                  'relayed': ('Принято узлом; получатель ещё не подтвердил', 'Accepted by relay; not yet confirmed by recipient'),
                  'recipient_stored': ('Сохранено получателем', 'Stored by recipient'),
                  'delivered': ('Доставлено', 'Delivered'), 'received': ('Получено', 'Received'),
                  'failed': ('Не доставлено', 'Not delivered'), 'expired': ('Срок доставки истёк', 'Delivery expired')}
        return labels.get(status, (status, status))[0 if self.ru else 1]

    def conversation(self, card):
        self.view_revision += 1
        if self.voice.address != card['address']:
            self.voice.leave()
        self.peer = card
        self.offset = 0
        self.screen = 'conversation'
        self.last_snapshot = None
        self.refresh()

    def page(self, offset):
        self.view_revision += 1
        self.offset = offset
        self.last_snapshot = None
        self.refresh()

    def profile(self):
        def display(card):
            self.clear('profile', self.t('chat_profile'))
            self.section()
            self.show_card(card)
            def copy():
                self.get_clipboard().set(card['public'])
                self.notice.set_text(self.t('chat_copied'))
            self.button(self.t('chat_copy_key'), copy)
            self.button(self.t('chat_contacts'), self.contacts)
        self.submit(lambda: self.owner.invoke('profile'), display)

    @staticmethod
    def fingerprint(card):
        value = card['fingerprint']
        return ' '.join(value[index:index + 4] for index in range(0, len(value), 4))

    def show_card(self, card):
        for title, value in (('chat_address', card['address']), ('chat_fingerprint', self.fingerprint(card)),
                             ('chat_public_key', card['public'])):
            self.label(self.t(title)).add_css_class('fc-chat-key-caption')
            self.label(value, True).add_css_class('fc-chat-key-value')

    def add_contact(self):
        self.clear('add', self.t('chat_add'))
        self.section()
        self.public_input = self.entry(maximum=128, hint=self.t('chat_key_hint'), css='key')
        def preview():
            public = self.public_input.get_text().strip().lower()
            self.submit(lambda: self.owner.invoke('preview_contact', public=public), self.verify)
        self.public_input.connect('activate', lambda *_: preview())
        self.button(self.t('chat_preview'), preview)
        self.button(self.t('chat_contacts'), self.contacts)
        self.public_input.grab_focus()

    def verify(self, card):
        self.clear('verify', self.t('chat_verify'))
        self.section()
        self.show_card(card)
        self.label(self.t('chat_verify_hint')).add_css_class('fc-chat-amber')
        self.verified = Gtk.CheckButton(label=self.t('chat_verified'), css_classes=['chat-check'])
        self.place.append(self.verified)
        def save():
            if self.verified.get_active():
                self.submit(lambda: self.owner.invoke('trust_contact', public=card['public'], fingerprint=card['fingerprint']), self.conversation)
        self.save_contact = self.button(self.t('chat_save_contact'), save)
        self.save_contact.set_sensitive(False)
        self.verified.connect('toggled', lambda button: self.save_contact.set_sensitive(button.get_active()))
        self.button(self.t('chat_contacts'), self.contacts)

    def rename(self):
        card = self.peer
        self.clear('rename', self.t('chat_rename'))
        self.toolbar(back=lambda: self.conversation(card))
        value = self.entry(card.get('name', ''), 80, self.words('Имя собеседника или чата', 'Contact or conversation name'), 'key')
        self.label(self.words('Только на этом устройстве. Пустое поле вернёт исходное имя.',
                              'Only on this device. Leave blank to restore the default name.')).add_css_class('fc-chat-notice-hint')
        def save():
            name = value.get_text()
            self.submit(lambda: self.owner.invoke('rename_contact', address=card['address'], name=name), self.conversation)
        value.connect('activate', lambda *_: save())
        self.button(self.words('Сохранить имя', 'Save name'), save)
        value.grab_focus()

    def poll(self):
        if self.closing:
            return False
        root = self.get_root()
        foreground = bool(self.active and self.get_mapped() and root and root.is_active())
        if foreground != self.foreground:
            self.foreground = foreground
            self.last_snapshot = None
            self.refresh()
        if self.opened and not self.network_busy:
            online = Gio.NetworkMonitor.get_default().get_network_available()
            self.network(online, foreground)
        self.refresh_notifications()
        return True

    def network(self, online, visible):
        if self.network_busy or self.closing:
            return
        self.network_busy = True
        peer = self.visible_peer()
        def work():
            if hasattr(self.owner, 'foreground'):
                self.owner.foreground(peer)
            return self.owner.tick(online=online, visible=visible, background=True)
        future = self.network_pool.submit(work)
        future.add_done_callback(lambda result: GLib.idle_add(self.network_complete, result))

    def network_complete(self, future):
        self.network_busy = False
        if self.closing:
            return False
        try:
            state = future.result()
        except Exception:
            state = {'registration_error': 'delivery_unavailable'}
        self.delivery_state = state
        self.notice.rest(self.usual())
        changed = self.events_unavailable != bool(state.get('events_unavailable'))
        self.events_unavailable = bool(state.get('events_unavailable'))
        if changed and self.screen == 'service':
            self.last_snapshot = None
        if self.active and not self.screen.startswith('notice-'):
            self.notice.set_text(self.delivery_text())
            if self.outdated(state):
                self.refresh()
        self.refresh_notifications()
        return False

    def key_pressed(self, controller, keyval, keycode, modifiers):
        """Escape stops a recording or a voice message, then leads back like the key beside the title."""
        if keyval != Gdk.KEY_Escape or not self.opened:
            return False
        if self.voice.state != 'idle' or self.voice.player is not None:
            self.voice.cancel()
            return True
        if self.back_action is None:
            return False
        if self.free:
            self.back_action()
        return True

    def request_close(self, callback):
        if self.closing:
            return
        self.closing = True
        self.notifications.close()
        self.voice.close()
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.owner is None and not self.busy:
            self.voice.join()
            self.network_pool.shutdown(wait=False, cancel_futures=True)
            self.pool.shutdown(wait=False, cancel_futures=True)
            callback()
            return
        self.content.set_sensitive(False)
        closing_text = (self.words('Закрываем окно. Фоновая доставка управляется настройками чатов.',
                                  'Closing window. Chat settings control background delivery.')
                        if getattr(self.owner, 'owns_notifications', False) else ERRORS['close_pending'][0 if self.ru else 1])
        self.notice.set_text(closing_text)
        def finish(result):
            try:
                result.result()
            except Exception:
                self.closing = False
                self.content.set_sensitive(True)
                self.notice.set_text(closing_text)
                return False
            self.pool.shutdown(wait=False, cancel_futures=True)
            callback()
            return False
        def close_owner():
            self.voice.join()
            self.network_pool.shutdown(wait=True, cancel_futures=True)
            if self.owner:
                self.owner.close()
        future = self.pool.submit(close_owner)
        future.add_done_callback(lambda result: GLib.idle_add(finish, result))
