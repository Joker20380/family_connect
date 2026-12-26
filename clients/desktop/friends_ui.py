"""Invitations of the paired Linux program, with GTK 4/libadwaita.

The ordinary six-file archive works without this module. It is packaged with its Python core,
rather than downloading executable components at runtime.
"""
import concurrent.futures
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, Gdk

# The page of the main window uses the classes of its style; this one is for a window of its own.
CSS = b'''
.fc-friends { background-color: #071211; color: #e2eee8; }
.fc-friends label { color: #e2eee8; }
.fc-friends button, .fc-friends entry, .fc-friends dropdown {
 background-image: none; background-color: #102321; color: #e2eee8;
 border: 1px solid #416861; border-radius: 0; min-height: 32px;
}
.fc-friends entry text { background-color: transparent; color: #e2eee8; }
.fc-friends button:hover { background-color: #183b33; }
.fc-friends button:disabled { background-color: #102321; color: #66867a; }
'''
# Why there is no link, by the code of the core.
REASONS = {
    'access_rejected': ('Сначала нужен доступ: вставьте ссылку приглашения в разделе «Подписка».', 'You need access first: paste an invitation link in “Subscription”.'),
    'rate_limited': ('Подождите минуту и повторите.', 'Wait a minute and try again.'),
    'service_unavailable': ('Сервер регистрации не отвечает. Проверьте интернет и повторите.', 'The registration server does not answer. Check the internet connection and try again.'),
}
REASONS['timeout'] = REASONS['service_unavailable']


def paint_code(cr, matrix, left, top, side, one):
    """The code in a square. The edges of its squares stand on whole pixels, so none is blurred."""
    edges = [round((left + side * at / len(matrix)) * one) / one for at in range(len(matrix) + 1)]
    down = [round((top + side * at / len(matrix)) * one) / one for at in range(len(matrix) + 1)]
    for y, row in enumerate(matrix):
        x = 0
        while x < len(row):
            end = x
            while end < len(row) and row[end]:
                end += 1
            if end > x:     # Neighbours in a row are painted as one piece.
                cr.rectangle(edges[x], down[y], edges[end] - edges[x], down[y + 1] - down[y])
            x = end + 1
    cr.fill()


class FriendsWindow:
    """Invites a friend. As a page of the main window it shows the code and the link at once.

    In a window of its own it can also ask for access and for a configuration.
    """
    SAID = 2400     # Milliseconds for the word «Скопировано».

    def __init__(self, parent, owner, ru=True, driver=None, on_close=None, embedded=False, button_class=Gtk.Button, invitation='', pool=None, px=round):
        """pool: the worker of the main window, which asks the core one question at a time; px: sizes of the look in pixels."""
        self.invitation, self.owner, self.ru, self.driver, self.on_closed = invitation, owner, ru, driver, on_close
        self.busy = self.closed = self.close_pending = False
        self.embedded, self.qr_window, self.own_pool, self.px, self.timer = embedded, None, pool is None, px, 0
        self.pool = pool or concurrent.futures.ThreadPoolExecutor(max_workers=1)
        if embedded:
            self.window = parent
            self.build_page()
        else:
            self.window = Adw.Window(title=self.t('Устройство и доступ', 'Device and access'), transient_for=parent, modal=True)
            self.build_window(button_class)

    def t(self, r, e):
        return r if self.ru else e

    # ---------- a page of the main window ----------

    def build_page(self):
        px = self.px
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['fc-frame'])

        def add(widget, top, bottom=0):
            widget.set_margin_top(px(top))
            widget.set_margin_bottom(px(bottom))
            for side in ('start', 'end'):
                getattr(widget, 'set_margin_' + side)(px(14))
            self.content.append(widget)
            return widget

        def words(text, css, **options):
            return Gtk.Label(label=text, wrap=True, css_classes=css.split(), **options)
        add(words(self.t('Покажите код другу: откроется страница, где можно скачать приложение.', 'Show this code to a friend: it opens the page where they can download the app.'), 'fc-text', xalign=0), 14, 16)
        self.matrix, self.url, self.copied = None, '', False
        self.picture = add(Gtk.DrawingArea(halign=Gtk.Align.CENTER, visible=False, accessible_role=Gtk.AccessibleRole.IMG), 0, 16)
        self.picture.set_content_width(px(232))
        self.picture.set_content_height(px(232))
        self.picture.set_draw_func(self.paint)
        self.picture.update_property([Gtk.AccessibleProperty.LABEL], [self.t('QR-код со ссылкой-приглашением', 'QR code with the invitation link')])
        self.status = add(words('', 'fc-text fc-text-muted', justify=Gtk.Justification.CENTER), 24, 40)
        self.share = add(Gtk.Button(label=self.t('Повторить', 'Try again'), css_classes=['fc-key', 'go'], visible=False), 0, 14)
        self.copy = add(Gtk.Button(label=self.t('Скопировать ссылку', 'Copy link'), css_classes=['fc-key', 'go'], visible=False), 0)
        self.remaining = add(words('', 'fc-note', justify=Gtk.Justification.CENTER, visible=False), 12, 16)
        self.share.connect('clicked', lambda *_: self.submit(self.owner.referral, 'referral'))
        self.copy.connect('clicked', lambda *_: self.copy_link())

    def paint(self, area, cr, width, height):
        cr.set_source_rgb(0xe2 / 255, 0xee / 255, 0xe8 / 255)
        cr.paint()
        if self.matrix:
            cr.set_source_rgb(0x07 / 255, 0x12 / 255, 0x11 / 255)
            paint_code(cr, self.matrix, width * 17 / 232, height * 17 / 232, width * 198 / 232, area.get_scale_factor())

    def copy_link(self):
        self.window.get_display().get_clipboard().set(self.url)
        self.copy.set_label(self.t('Скопировано', 'Copied'))
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(self.SAID, self.uncopied)

    def uncopied(self):
        self.timer = 0
        self.copy.set_label(self.t('Скопировать ссылку', 'Copy link'))
        return GLib.SOURCE_REMOVE

    def show_state(self, note='', failed=False):
        """The page while the link is asked for, with the link, or with the reason why there is none."""
        ready = bool(self.url) and not self.busy
        note = self.t('Готовим ссылку…', 'Preparing the link…') if self.busy else note
        self.picture.set_visible(ready and self.matrix is not None)
        self.copy.set_visible(ready)
        self.remaining.set_visible(ready)
        self.share.set_visible(failed)
        (self.status.add_css_class if failed else self.status.remove_css_class)('fc-text-coral')
        self.status.set_label(note)
        self.status.set_visible(bool(note))

    def shared(self, result):
        """The answer of the core: the link and how many invitations are left."""
        self.url, self.matrix, note = result['url'], None, ''
        try:
            from friends_qr import invitation_matrix
            self.matrix = invitation_matrix(self.url)
        except (ValueError, RuntimeError, OSError):
            note = self.t('QR-код недоступен. Можно скопировать ссылку.', 'QR code unavailable. You can copy the link.')
        self.remaining.set_label(self.t('В общем пуле осталось приглашений: ', 'Invitations left in the shared pool: ') + str(result['remaining']))
        self.picture.queue_draw()
        self.show_state(note)

    # ---------- a window of its own ----------

    def build_window(self, button_class):
        self.window.set_default_size(440, 520)
        self.window.add_css_class('fc-friends')
        self.provider = Gtk.CssProvider()
        self.provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(self.window.get_display(), self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.content = box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ('top', 'bottom', 'start', 'end'):
            getattr(box, 'set_margin_' + side)(20)
        self.back = button_class(label=self.t('Назад в настройки', 'Back to settings'))
        self.back.connect('clicked', lambda *_: self.request_close())
        shell, header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL), Adw.HeaderBar()
        header.set_show_end_title_buttons(True)
        header.pack_start(self.back)
        shell.append(header)
        shell.append(Gtk.ScrolledWindow(vexpand=True, child=box))
        self.window.set_content(shell)
        keys = Gtk.EventControllerKey()
        keys.connect('key-pressed', self.key_pressed)
        self.window.add_controller(keys)

        def label(text):
            widget = Gtk.Label(label=text, xalign=0, wrap=True)
            box.append(widget)
            return widget

        def button(ru, en, action, shown=True):
            widget = button_class(label=self.t(ru, en))
            widget.set_visible(shown)
            widget.connect('clicked', lambda *_: action())
            box.append(widget)
            return widget
        label(self.t('Откройте ссылку приглашения и нажмите «Открыть приложение». Личный ключ сохранится автоматически.', 'Open your invitation link and choose Open app. Your personal key is saved automatically.'))
        self.code = Gtk.Entry(visible=False)
        self.activate = button('Получить доступ', 'Get access', lambda: self.submit(self.owner.register, 'activate'))
        self.region = Gtk.DropDown.new_from_strings([self.t('Нидерланды', 'Netherlands'), self.t('Россия', 'Russia')])
        self.transport = Gtk.DropDown.new_from_strings(['TCP REALITY', 'AWG 3.1'])
        for choice in (self.region, self.transport):
            choice.set_visible(False)
        self.prepare = button('Получить настройки', 'Get configuration', self.prepare_configuration, False)
        self.connect_button = button('Подключиться', 'Connect', self.connect_vpn, False)
        self.connect_button.set_sensitive(self.driver is not None)
        self.share = button('Получить ссылку для друга', 'Get invitation link', lambda: self.submit(self.owner.referral, 'referral'))
        self.link = Gtk.Entry(editable=False)
        box.append(self.link)
        self.copy = button('Скопировать ссылку', 'Copy link', lambda: self.window.get_display().get_clipboard().set(self.link.get_text()))
        self.qr = button('Показать QR-код', 'Show QR code', self.show_qr)
        for control in (self.copy, self.qr):
            control.set_sensitive(False)
        self.status = label('')
        self.window.connect('close-request', self.close)

    def show_qr(self):
        if self.busy or self.closed or self.qr_window is not None:
            return
        try:
            from friends_qr import invitation_matrix
            matrix = invitation_matrix(self.link.get_text())
        except (ValueError, RuntimeError, OSError):
            self.status.set_text(self.t('QR-код недоступен. Можно скопировать ссылку.', 'QR code unavailable. You can copy the link.'))
            return
        box = self.qr_window = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        area.set_content_width(280)
        area.set_content_height(280)

        def draw(_, cr, width, height):
            # Integral modules and four white modules around every edge.
            size = len(matrix)
            scale = max(1, min(width, height) // (size + 8))
            cr.set_source_rgb(1, 1, 1)
            cr.paint()
            cr.set_source_rgb(0, 0, 0)
            paint_code(cr, matrix, (width - size * scale) // 2, (height - size * scale) // 2, size * scale, 1)
        area.set_draw_func(draw)
        box.append(area)
        box.append(Gtk.Label(label=self.t('Откройте камеру телефона и наведите её на код.', 'Point your phone camera at the code.'), wrap=True))
        close = Gtk.Button(label=self.t('Готово', 'Done'))
        box.append(close)

        def hide(*_):
            area.set_draw_func(None)
            self.content.remove(box)
            self.qr_window = None
        close.connect('clicked', hide)
        self.content.append(box)

    def prepare_configuration(self):
        country = 'ru' if self.region.get_selected() == 1 else 'nl'

        # Credentials stay in the worker/owner, not in GTK callback results.
        def action():
            config = self.owner.configuration(country)
            return config.country, config.sequence
        self.submit(action, 'configuration')

    def connect_vpn(self):
        if self.driver is None:
            return
        country = 'ru' if self.region.get_selected() == 1 else 'nl'
        transport = 'awg' if self.transport.get_selected() == 1 else 'tcp'
        self.submit(lambda: self.owner.connect(country, self.driver, transport=transport), 'connected')

    def key_pressed(self, controller, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape:
            self.request_close()
            return True
        return False

    # ---------- questions to the core, the same for both ----------

    def submit(self, action, kind):
        if self.busy or self.closed:
            return
        # Snapshot GTK input on the UI thread before creating the worker.
        if kind == 'activate':
            action = lambda: self.owner.register(self.invitation)
        self.busy = True
        self.sensitivity()
        if not self.embedded:
            self.status.set_text(self.t('Подождите…', 'Please wait…'))
        future = self.pool.submit(action)
        future.add_done_callback(lambda f: GLib.idle_add(self.complete, f, kind))

    def complete(self, future, kind):
        # A page may be left at any time; what comes later has no place to go.
        if self.closed or future.cancelled():
            return GLib.SOURCE_REMOVE
        failure = future.exception()
        self.busy = False
        if self.embedded:
            if failure is None:
                self.shared(future.result())
            else:
                general = ('Действие не выполнено. Проверьте соединение и повторите.', 'Could not complete the action. Check your connection and try again.')
                self.show_state(self.t(*REASONS.get(str(failure), general)), True)
            return GLib.SOURCE_REMOVE
        if failure is not None:
            text = self.t('Действие не выполнено. Проверьте соединение. Повреждённые данные требуют восстановления.', 'Could not complete the action. Check your connection. Damaged data requires recovery.')
        elif kind == 'activate':
            self.code.set_text('')
            text = self.t('Доступ готов. Подключитесь на главной.', 'Access is ready. Connect on the main screen.')
        elif kind == 'referral':
            self.link.set_text(future.result()['url'])
            text = self.t('Отправьте ссылку другу, чтобы скачать приложение.', 'Send this link to a friend to download the app.')
        elif kind == 'connected':
            text = self.t('VPN подключён. Доступ в интернет проверен.', 'VPN connected. Internet access verified.')
        else:
            text = self.t('Настройки проверены и сохранены.', 'Configuration verified and saved.')
        self.status.set_text(text)
        self.sensitivity()
        if self.close_pending:
            self.request_close()
        return GLib.SOURCE_REMOVE

    def sensitivity(self):
        if self.embedded:
            self.show_state()
            return
        for widget in (self.code, self.activate, self.region, self.transport, self.prepare, self.share):
            widget.set_sensitive(not self.busy)
        self.connect_button.set_sensitive(not self.busy and self.driver is not None)
        for widget in (self.copy, self.qr):
            widget.set_sensitive(not self.busy and bool(self.link.get_text()))

    def close(self, *_):
        if self.closed:
            return False
        if self.busy and not self.embedded:
            self.close_pending = True
            self.back.set_label(self.t('Ожидание…', 'Waiting…'))
            self.status.set_text(self.t('Дождитесь завершения текущей операции. Окно закроется автоматически.', 'Waiting for the current operation. This window will close automatically.'))
            return True
        self.closed = True
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.embedded:
            self.picture.set_draw_func(None)
            self.url, self.matrix = '', None
        else:
            if self.qr_window is not None:
                self.content.remove(self.qr_window)
                self.qr_window = None
            self.link.set_text('')
            Gtk.StyleContext.remove_provider_for_display(self.window.get_display(), self.provider)
        if self.own_pool:
            self.pool.shutdown(wait=False, cancel_futures=True)
        if self.on_closed:
            self.on_closed()
        return False

    def request_close(self):
        if self.embedded:
            return self.close()
        self.window.close()

    def present(self):
        if self.embedded:
            self.submit(self.owner.referral, 'referral')
        else:
            self.window.present()
