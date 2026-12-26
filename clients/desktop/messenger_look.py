"""The look of the chats: their style sheet in units of the look, their painted signs and their small windows.

The window gives its own parts (drawing, colours, scrolling pages) as ``parts``. The chats never import it: app.py is
one file for the small archive and may run as __main__, so an import would load the whole window a second time.
"""
from gi.repository import Gtk, Pango

# Sizes are units of the look, $names are its colours; ``style`` of the window turns them into pixels. The height of a
# line and the room above and below a text are written so that they fall on whole pixels at the usual size.
CSS = '''
.chat-page { padding: 0 10px 10px; }
.chat-page.talk { padding: 8px 10px; }
.chat-text { font-size: 15px; line-height: 20.58px; padding: 7px 0 6px; }
.chat-text > selection { background: $frame; color: $text; }
.chat-status { font-size: 11px; line-height: 15.9px; padding: 7px 10px 6px; color: $muted; }
.fc-caption, .fc-chat-key-caption { font-size: 12px; line-height: 17px; color: $muted; }
.fc-chat-key-value { font-size: 13px; line-height: 18.24px; }
.fc-chat-notice-date { font-size: 11px; line-height: 15.9px; color: $muted; }
.fc-chat-notice-title { font-size: 18px; line-height: 24.1px; padding-top: 8px; color: $mint; }
.fc-chat-notice-section { font-size: 16px; line-height: 21.75px; padding-top: 8px; color: $amber; }
.fc-chat-notice-hint { font-size: 13px; line-height: 18.24px; color: $muted; }
.fc-chat-amber { font-size: 14px; line-height: 19.4px; color: $amber; }
.fc-chat-key-caption.fc-chat-amber { font-size: 12px; line-height: 17px; }
.chat-more { margin-top: 6px; }
.chat-quiet { color: $muted; }
.chat-text.little { font-size: 14px; line-height: 19.4px; }
.chat-heading { padding: 0 10px; min-height: 48px; }
.chat-title { font-size: 20px; line-height: 24px; padding: 2px 11px 0; }
.chat-title.alone { padding-left: 0; }
.chat-search { margin-top: 10px; }
.chat-card { margin: 0 10px; }

.chat-form { border: 1hr solid $frame; background: $surface; padding: 9px 13px 13px; margin-bottom: 8px; }
.chat-form.hot { border-color: $amber; }
.chat-key { all: unset; min-height: 46px; padding: 0 16px; margin-top: 10px; border: 1hr solid $frame; font-size: 14px; letter-spacing: .28px; }
.chat-key:hover, .chat-key:active { background: $chosen; }
.chat-key:disabled { border-color: $line; }
.chat-key:disabled > label { opacity: .45; }
.chat-bit { all: unset; min-width: 46px; min-height: 46px; border: 1hr solid $frame; font-size: 14px; }
.chat-bit.tall { min-height: 50px; }
.chat-bit.wide { min-width: 50px; min-height: 50px; }
.chat-bit.word { padding: 0 13px; min-width: 20px; }
.chat-bit.dim { border-color: $line; }
.chat-bit:hover, .chat-bit:active { background: $chosen; }
.chat-bit:disabled { border-color: $line; }
.chat-bit:disabled > * { opacity: .45; }
.chat-key:focus-visible, .chat-bit:focus-visible, .chat-row:focus-visible, .chat-pick:focus-visible, .chat-foot:focus-visible,
.chat-face:focus-visible, .chat-check:focus-visible { outline: 2px solid $text; outline-offset: -2px; }

.chat-list, .chat-list > row { all: unset; }
.chat-list > row.chat-row { border: 1hr solid $frame; background: $surface; padding: 11px; }
.chat-list > row.chat-row:hover { background: $hover; }
.chat-list > row.chat-row:active { background: $pressed; }
.chat-list > row.chat-row:focus-visible { outline: 2px solid $text; outline-offset: -2px; }
.chat-code { font-family: "FC Matrix"; font-size: 25px; min-width: 48px; color: $amber; }
.chat-name { font-size: 16px; line-height: 21.75px; padding: 8px 0 6px; }
.chat-preview { font-size: 13px; line-height: 18.24px; padding: 7px 0 6px; color: $muted; }
.chat-stamp { font-size: 12px; line-height: 17px; padding: 7px 0 6px; color: $muted; }
.chat-find { all: unset; min-height: 46px; padding: 0 14px; border: 1hr solid $frame; font-size: 14px; caret-color: $mint; }
.chat-find:focus-within { border-color: $mint; }
.chat-find + .chat-bit { border-left-width: 0; }
.chat-find > text > placeholder, .chat-entry > text > placeholder { color: $muted; opacity: 1; }
.chat-find > text > selection, .chat-entry > text > selection, .chat-writing > text > selection { background: $frame; color: $text; }

.chat-under { margin: 0 4px 8px; padding: 22px 0 11px; border-bottom: 1hr solid $muted; }
.chat-under.many { padding: 18px 0 6px; }
.chat-under.many > * { min-height: 62px; }
.chat-under:focus-within { border-color: $mint; }
.chat-entry { all: unset; min-height: 19px; font-size: 16px; caret-color: $mint; }
.chat-entry.key { font-family: monospace; }
.chat-entry.address { font-size: 14px; }
.chat-writing, .chat-writing > text { all: unset; color: $text; caret-color: $mint; }
.chat-writing { font-size: 16px; }
.chat-hint { font-size: 16px; color: $muted; }
.chat-check { all: unset; min-height: 48px; padding-left: 7px; border-spacing: 7px; font-size: 14px; }
.chat-check > check { all: unset; min-width: 14px; min-height: 14px; border: 2px solid $amber; border-radius: 3px;
 -gtk-icon-source: none; -gtk-icon-size: 14px; }
.chat-check > check:checked { background: $mint; border-color: $mint; color: $background; -gtk-icon-source: -gtk-icontheme("object-select-symbolic"); }
.chat-toggle { border: 1hr solid $frame; background: $surface; min-height: 46px; padding: 0 10px 0 11px; margin-bottom: 10px; font-size: 14px; }
.chat-toggle > label { line-height: 20.3px; padding: 6px 12px 6px 0; }

.chat-bubble { border: 1hr solid $rim; background: $surface; padding: 9px; margin-top: 6px; min-width: 302px; }
.chat-bubble.incoming { margin-right: 38px; }
.chat-bubble.outgoing { margin-left: 38px; border-color: $frame; background: #1b3430; }
.chat-words { font-size: 17px; line-height: 19.92px; padding-top: 2px; min-height: 46px; }
.chat-words > selection { background: $frame; color: $text; }
.chat-words:focus-visible { outline: 2px solid $text; outline-offset: 4px; }
.chat-meta { font-size: 12px; line-height: 16.5px; color: $muted; }
.chat-play { all: unset; min-width: 48px; min-height: 48px; }
.chat-play:hover, .chat-mic:hover { opacity: .9; }
.chat-play:focus-visible, .chat-mic:focus-visible, .chat-file:focus-visible { outline: 2px solid $text; outline-offset: 1px; }
.chat-track { all: unset; margin: 0 16px; min-height: 48px; }
.chat-track > trough { all: unset; min-height: 2px; background: #4a5d58; }
.chat-track > trough > highlight { all: unset; min-height: 2px; background: $mint; }
.chat-track > trough > slider { all: unset; min-width: 4px; min-height: 4px; margin: -3px -4px; border: 2px solid $mint; border-radius: 50%; background: $surface; }
.outgoing .chat-track > trough > slider { background: #1b3430; }
.chat-track.on > trough > slider { min-width: 10px; min-height: 10px; margin: -6px -7px; background: $mint; }
.chat-track.draft { margin: 0 10px 0 7px; min-height: 18px; }
.chat-track:focus-visible > trough > slider { outline: 2px solid $text; outline-offset: 1px; }
.chat-clock { font-size: 12px; line-height: 16.5px; color: $mint; }
.chat-sound { border-spacing: 12px; }
.chat-file { all: unset; min-height: 48px; font-size: 16px; color: $mint; }
.chat-line { border-spacing: 4px; }
.chat-file:hover { color: $text; }
.chat-file label { line-height: 19.2px; }

.chat-write { padding: 6px 10px 7px; }
.chat-bytes { font-size: 11px; line-height: 15.9px; padding: 0 4px 6px; color: $muted; }
.chat-field { margin: 0 4px 9px; padding: 16px 0 7px; border-bottom: 1hr solid $muted; }
.chat-field:focus-within { border-color: $mint; }
.chat-mic { all: unset; min-width: 52px; min-height: 52px; }
.chat-mic:disabled { opacity: .45; }
.chat-recording { font-size: 12px; line-height: 15px; padding: 0 6px; color: $mint; }

.chat-small { border: 1hr solid $frame; background: $surface; }
.chat-small.faces { background: $background; }
.chat-pick { all: unset; min-height: 36px; padding: 6px 24px; border-top: 1hr solid $line; font-size: 16px; }
.chat-pick:first-child { border-top-width: 0; }
.chat-pick:hover, .chat-pick:active { background: $chosen; }
.chat-pick label { line-height: 21.75px; }
.chat-asked { font-size: 20px; font-weight: 500; line-height: 26px; padding: 18px 24px 0; }
.chat-question { font-size: 16px; line-height: 20.8px; padding: 18px 24px 8px; color: $muted; }
.chat-question > selection { background: $frame; color: $text; }
.chat-asked + .chat-question { padding-top: 10px; }
.chat-feet { padding: 8px 8px 8px 24px; border-spacing: 8px; }
.chat-foot { all: unset; min-width: 44px; min-height: 48px; padding: 0 10px; font-size: 14px; font-weight: 500; letter-spacing: .84px; color: $mint; }
.chat-foot > label { text-transform: uppercase; }
.chat-foot:hover, .chat-foot:active { background: $chosen; }
.chat-faces { padding: 0 24px; }
.chat-face { all: unset; min-width: 50px; min-height: 50px; border: 1hr solid $frame; background: $surface; }
.chat-face:hover, .chat-face:active { background: $chosen; }

.chat-sign-clip { min-width: 20px; min-height: 20px; }
.chat-sign-clip.little { min-width: 15px; min-height: 15px; }
.chat-sign-send { min-width: 13px; min-height: 11px; }
.chat-sign-face { min-width: 18px; min-height: 18px; }
.chat-sign-hear { min-width: 12px; min-height: 12px; }
.chat-sign-play { min-width: 48px; min-height: 48px; }
.chat-sign-mic { min-width: 52px; min-height: 52px; }
'''

CLIP = ('M16.8 9.3L9.7 16.2A3.9 3.9 0 0 1 4.2 10.7L11.6 3.4A2.7 2.7 0 0 1 15.4 7.2L8.5 14'
        'A1.3 1.3 0 0 1 6.6 12.1L12.4 6.4')
SEND = 'M.5 .5L12.5 5.5L.5 10.5L3.2 5.5Z'
PLAY, PAUSE = 'M19 14L34 24L19 34Z', 'M17 15H22V33H17ZM26 15H31V33H26Z'
HEAR, HUSH = 'M1.5 1L11 6L1.5 11Z', 'M1.5 1H4.8V11H1.5ZM7.2 1H10.5V11H7.2Z'
SMILE = ('M4.2 7.9C4.8 6.6 6.4 6.6 7 7.9M11 7.9C11.6 6.6 13.2 6.6 13.8 7.9'
         'M5.6 11.2C7 13.4 11 13.4 12.4 11.2')
VOICE = 'M26 14A4 4 0 0 1 30 18V26A4 4 0 0 1 22 26V18A4 4 0 0 1 26 14Z'
STAND = 'M18 28C18 31.866 21.582 35 26 35C30.418 35 34 31.866 34 28M26 35V39M21 39H31'
STOP = 'M21 19H31A2 2 0 0 1 33 21V31A2 2 0 0 1 31 33H21A2 2 0 0 1 19 31V21A2 2 0 0 1 21 19Z'
AWAY = 'M19 16L38 26L19 36L23 26Z'


INKS = dict(clip='#aeb9b5', hear='#dcefe7', voice='#153d30', face='#ffc93f', cheek='#ff9d62', smile='#5a2f1c')


class Sign(Gtk.DrawingArea):
    """A painted sign. The style sheet gives its size, so it follows the size of the letters by itself."""

    def __init__(self, look, name, state='', css=''):
        super().__init__(css_classes=['chat-sign-' + name, *css.split()], can_target=False, halign=Gtk.Align.CENTER,
                         valign=Gtk.Align.CENTER, accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.state = state
        paint = getattr(look, 'paint_' + name)
        self.set_draw_func(lambda _, cr, width, height: paint(
            look.parts.Board(cr, width, height, self.get_scale_factor()), self.state))

    def turn(self, state):
        if state != self.state:
            self.state = state
            self.queue_draw()


class Track(Gtk.Scale):
    """The line of a recording. It can be moved only while the recording is loaded."""

    def __init__(self, look, name, seek, css=''):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, adjustment=Gtk.Adjustment(lower=0, upper=1, step_increment=1000, page_increment=5000),
                         draw_value=False, sensitive=False, css_classes=['chat-track', *css.split()])
        look.say(self, name)
        self.connect('change-value', seek)

    def move(self, position, duration=1):
        self.set_sensitive(position is not None)
        self.set_range(0, max(1, duration))
        self.set_value(position or 0)


class Look:
    """Makes the parts of the chats."""

    def __init__(self, parts):
        self.parts = parts
        self.ink = dict(parts.INK, **{name: parts.rgb(code) for name, code in INKS.items()})

    # ---------- texts and keys ----------

    def label(self, text='', css='chat-text', wrap=True, **options):
        widget = Gtk.Label(label=text, css_classes=css.split(), wrap=wrap, wrap_mode=Pango.WrapMode.WORD_CHAR,
                           **{'xalign': 0, **options})
        if options.get('selectable'):
            letters = Pango.AttrList()
            letters.insert(Pango.attr_insert_hyphens_new(False))
            widget.set_attributes(letters)
        return widget

    def key(self, text, action, css='chat-key'):
        """A key with words over the whole width."""
        button = Gtk.Button(label=text, css_classes=css.split())
        button.get_child().set_wrap(True)
        button.get_child().set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        button.get_child().set_justify(Gtk.Justification.CENTER)
        button.connect('clicked', lambda *_: action())
        return button

    def bit(self, inside, name, action, css='chat-bit'):
        """A small key with a letter or a sign; ``name`` is what it does."""
        button = Gtk.Button(css_classes=css.split(), valign=Gtk.Align.CENTER)
        if isinstance(inside, str):
            button.set_label(inside)
        else:
            button.set_child(inside)
            button.sign = inside
        button.connect('clicked', lambda *_: action())
        return self.say(button, name)

    def sign(self, name, state='', css=''):
        return Sign(self, name, state, css)

    def track(self, name, seek, css=''):
        return Track(self, name, seek, css)

    @staticmethod
    def say(widget, name):
        """What a part does, for the mouse and for a screen reader. Said again only when it is something else."""
        if widget.get_tooltip_text() != name:
            widget.set_tooltip_text(name)
            widget.update_property([Gtk.AccessibleProperty.LABEL], [name])
        return widget

    # ---------- signs ----------

    def paint_clip(self, board, _):
        board.sign(CLIP, self.ink['clip'], 1, 0, 0, board.width, 20, round_=True)

    def paint_send(self, board, state):
        board.solid(SEND, self.ink['faint' if state == 'dim' else 'text'], 0, 0, board.width, 13)

    def paint_hear(self, board, state):
        board.solid(HUSH if state == 'on' else HEAR, self.ink['hear'], 0, 0, board.width, 12)

    def paint_face(self, board, _):
        one = board.width / 18
        board.disc(self.ink['face'], 9 * one, 9 * one, 7.9 * one)
        for x in (4.5, 13.5):
            board.disc(self.ink['cheek'], x * one, 10.4 * one, 1.7 * one, .75)
        board.sign(SMILE, self.ink['smile'], 1.2, 0, 0, board.width, 18, round_=True)

    def paint_play(self, board, state):
        one = board.width / 48
        board.fill(self.ink['mint'], 3 * one, 3 * one, 42 * one, 42 * one)
        board.solid(PAUSE if state == 'on' else PLAY, self.ink['background'], 0, 0, board.width, 48)

    def paint_mic(self, board, state):
        """The microphone; a square while it records, an arrow when the recording can be sent."""
        one = board.width / 52
        board.disc(self.ink['coral' if state == 'holding' else 'mint'], 26 * one, 26 * one, 22 * one)
        if state == 'ready':
            board.solid(AWAY, self.ink['voice'], 0, 0, board.width, 52)
        elif state:
            board.solid(STOP, self.ink['voice'], 0, 0, board.width, 52)
        else:
            board.solid(VOICE, self.ink['voice'], 0, 0, board.width, 52)
            board.sign(STAND, self.ink['voice'], 2, 0, 0, board.width, 52, round_=True)

    # ---------- small windows ----------

    def menu(self, name, items):
        """A list of actions, (key, words, action). An action is done when the menu has gone."""
        panel = Small(Gtk.AccessibleRole.MENU, name)
        for key, words, action in items:
            button = Gtk.Button(css_classes=['chat-pick'], accessible_role=Gtk.AccessibleRole.MENU_ITEM,
                                child=self.label(words, ''))
            panel.add(key, button, action)
        return panel

    def question(self, text, accept, accepted, cancel='', title=''):
        """A question. Without ``cancel`` it only tells something."""
        panel = Small(Gtk.AccessibleRole.DIALOG, title or text)
        if title:
            panel.append(self.label(title, 'chat-asked', accessible_role=Gtk.AccessibleRole.HEADING))
        panel.text = self.label(text, 'chat-question', selectable=bool(title), focusable=False)
        panel.append(panel.text)
        feet = panel.feet()
        if cancel:
            panel.add('cancel', Gtk.Button(label=cancel, css_classes=['chat-foot']), lambda: None, feet)
        panel.add('accept', Gtk.Button(label=accept, css_classes=['chat-foot']), accepted, feet)
        panel.accept_button, panel.cancel_button = panel.keys['accept'], panel.keys.get('cancel')
        return panel


class Small(Gtk.Box):
    """A small window over the darkened page. ``close`` takes it away; the window that shows it sets it."""

    def __init__(self, role, name, css='', wide=360):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['chat-small', *css.split()], accessible_role=role)
        self.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.wide, self.keys = wide, {}
        self.close = self.closed = lambda: None

    def add(self, key, button, action, box=None):
        def pressed(*_):
            self.close()
            action()
        button.connect('clicked', pressed)
        self.keys[key] = button
        (box or self).append(button)

    def feet(self):
        feet = Gtk.Box(css_classes=['chat-feet'], halign=Gtk.Align.END)
        self.append(feet)
        return feet
