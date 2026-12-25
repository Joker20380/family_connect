"""The screen where a person connects a Meshtastic radio to the messenger and sees how it is.

The message service owns the device (``provisioning.chat_radio``). This screen shows what the
service says, offers the serial ports that it found and a field for a network address, and tells
the service the person's choice. While the screen is open it looks again every few seconds, so
that a cable plugged in or pulled out shows without a press.
"""
from gi.repository import GLib, Gtk

TCP_PORT = 4403
WATCH = 3       # Seconds between two looks at the device while its screen is open.


def address(text):
    """What a person types for a device on the network, as the service takes it: a name or an address,
    with a port after a colon when it is not the usual one, an IPv6 address with a port in brackets.
    None when the text cannot be one; the service checks the rest."""
    text = text.strip()
    host, port = text, str(TCP_PORT)
    if text.startswith('['):
        host, bracket, rest = text[1:].partition(']')
        if not bracket or (rest and not rest.startswith(':')):
            return None
        port = rest[1:] if rest else port
    elif text.count(':') == 1:
        host, port = text.split(':')
    if not host or not port.isascii() or not port.isdigit() or len(port) > 5 or not 1 <= int(port) <= 65535:
        return None
    return dict(kind='tcp', host=host, port=int(port))


def typed(device):
    """The network address of a choice, as a person would type it."""
    if device['port'] == TCP_PORT:
        return device['host']
    return ('[%s]:%d' if ':' in device['host'] else '%s:%d') % (device['host'], device['port'])


def status_text(words, status):
    state = status['state']
    if state == 'ready':
        node = '!%08x' % status['node'] if type(status.get('node')) is int else ''
        text = words('Рация на связи: %s.', 'The radio is connected: %s.') % ' · '.join(
            part for part in (status.get('name') or '', node) if part)
        if status.get('transmits') is False:
            return text + ' ' + words(
                'На ней не выбран регион или выключена передача: настройте её в приложении Meshtastic.',
                'It has no region set or its transmitter is off: set it up in the Meshtastic application.')
        heard = status.get('heard')
        if type(heard) is int:
            text += ' ' + (words('Собеседник только что был слышен по радио.', 'A contact was just heard on the air.')
                           if heard < 120 else
                           words('Собеседник был слышен по радио %d мин назад.', 'A contact was heard on the air %d min ago.')
                           % (heard // 60))
        return text
    if state == 'denied':
        group = status.get('group')
        if group:
            return words('Нет доступа к порту. Добавьте себя в группу %s командой «sudo usermod -aG %s $USER», '
                         'затем выйдите из системы и войдите снова.',
                         'No access to the port. Add yourself to the group %s with “sudo usermod -aG %s $USER”, '
                         'then sign out and in again.') % (group, group)
        return words('Нет доступа к порту. Проверьте права на устройство.', 'No access to the port. Check its permissions.')
    return {
        'off': words('Рация не подключена.', 'No radio is connected.'),
        'connecting': words('Подключение к рации…', 'Connecting to the radio…'),
        'busy': words('Порт занят другой программой. Закройте её: приложение подключится само.',
                      'Another program holds the port. Close it: the application connects by itself.'),
        'missing': words('Рация не найдена. Подключите её кабелем: приложение подключится само.',
                         'The radio is not found. Plug it in: the application connects by itself.'),
        'unreachable': words('Рация не отвечает по сети. Проверьте адрес и питание: приложение повторяет попытки само.',
                             'The radio does not answer on the network. Check the address and its power: '
                             'the application keeps trying by itself.'),
        'silent': words('На этом порту никто не отвечает как Meshtastic. Выберите другой порт.',
                        'Nothing on this port answers as Meshtastic. Choose another port.'),
    }.get(state, words('Состояние рации неизвестно.', 'The state of the radio is unknown.'))


def port_title(port):
    return ' · '.join(part for part in (port.get('name') or '', port['port']) if part)


class RadioScreen:
    def __init__(self, pane):
        self.pane = pane
        self.timer = None
        self.view = None
        self.shown = None

    def show(self):
        pane = self.pane

        def display(result):
            pane.clear('radio', pane.words('Рация Meshtastic', 'Meshtastic radio'))
            self.view, self.shown = pane.view_revision, None
            self.status = pane.label('', True)      # A command in it can be copied.
            self.chosen = pane.label('')
            self.chosen.add_css_class('fc-caption')
            self.ports = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            pane.content.append(self.ports)
            hint = pane.words('Адрес рации в сети, например 192.168.1.20', 'Address of the radio on the network, e.g. 192.168.1.20')
            self.address = pane.entry(maximum=255)
            self.address.set_placeholder_text(hint)
            self.address.update_property([Gtk.AccessibleProperty.LABEL], [hint])
            self.address.connect('activate', lambda *_: self.network())
            pane.button(pane.words('Подключить по сети', 'Connect over the network'), self.network)
            self.off = pane.button(pane.words('Отключить рацию', 'Disconnect the radio'), lambda: self.choose(None))
            pane.label(pane.words(
                'Рация Meshtastic доставляет короткие сообщения без интернета: текст, голос «рации» до 22 секунд '
                'в режиме 700 бит/с и файлы до 2 КБ. По радио они идут, когда сервер недоступен или сообщение '
                'десять минут не подтверждается, и только тем, у кого рация тоже подключена к приложению.',
                'A Meshtastic radio delivers short messages without the internet: text, radio voice up to 22 seconds '
                'at 700 bit/s and files up to 2 KB. They go on the air when the server is out of reach or a message '
                'stays unconfirmed for ten minutes, and only to contacts whose application has a radio connected too.'
            )).add_css_class('fc-caption')
            pane.button(pane.t('chat_contacts'), pane.contacts)
            device = result.get('device')
            if device and device['kind'] == 'tcp':
                self.address.set_text(typed(device))
            self.render(result)
            if self.timer is None:
                self.timer = GLib.timeout_add_seconds(WATCH, self.follow)
        pane.submit(lambda: pane.owner.invoke('radio_settings'), display)

    def current(self):
        pane = self.pane
        return not pane.closing and pane.screen == 'radio' and self.view == pane.view_revision

    def follow(self):
        """Looks again while the screen is open; the timer ends with the screen."""
        if not self.current():
            self.timer = None
            return False
        self.pane.submit(lambda: self.pane.owner.invoke('radio_settings'), self.render, interactive=False)
        return True

    def render(self, result):
        if not self.current():
            return
        pane = self.pane
        device = result.get('device')
        self.status.set_text(status_text(pane.words, result))
        if device is None:
            chosen = ''
        elif device['kind'] == 'tcp':
            chosen = pane.words('Выбрана рация в сети: %s', 'Chosen: the radio on the network at %s') % typed(device)
        else:
            port = next((port for port in result['ports'] if port['path'] == device['path']), None)
            chosen = pane.words('Выбрана рация на USB: %s', 'Chosen: the radio on USB, %s') % (
                port_title(port) if port else device['path'].rsplit('/', 1)[-1])
        self.chosen.set_text(chosen)
        self.chosen.set_visible(bool(chosen))
        self.off.set_visible(device is not None)
        offered = [port for port in result['ports'] if device is None or device.get('path') != port['path']]
        shown = (offered, bool(result['ports']), pane.ru)
        if shown == self.shown:
            return      # The buttons stay as they are: what the person is about to press does not move.
        self.shown = shown
        while self.ports.get_first_child() is not None:
            self.ports.remove(self.ports.get_first_child())
        for port in offered:
            button = pane.button_class(label=pane.words('Подключить по USB: %s', 'Connect by USB: %s') % port_title(port))
            button.add_css_class('fc-action')
            button.add_css_class('fc-secondary')
            child = button.get_child()
            if isinstance(child, Gtk.Label):
                child.set_wrap(True)
            button.connect('clicked', lambda *_, path=port['path']: self.choose(dict(kind='serial', path=path)))
            self.ports.append(button)
        if not result['ports']:
            note = Gtk.Label(xalign=0, wrap=True, label=pane.words(
                'Рация на USB не найдена. Подключите её кабелем, который передаёт данные.',
                'No radio is found on USB. Plug it in with a cable that carries data.'))
            note.add_css_class('fc-caption')
            self.ports.append(note)
        pane.layout_changed()

    def network(self):
        device = address(self.address.get_text())
        if device is None:
            self.pane.notice.set_text(self.pane.words('Проверьте адрес рации.', 'Check the address of the radio.'))
            return
        self.choose(device)

    def choose(self, device):
        pane = self.pane
        pane.notice.set_text('')
        pane.submit(lambda: pane.owner.invoke('radio_device', device=device), self.render)
