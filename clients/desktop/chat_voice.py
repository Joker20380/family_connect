"""Voice controls for the existing GTK conversation; explicit capture and send."""
import base64
from concurrent.futures import ThreadPoolExecutor
import time

from gi.repository import Gtk, GLib, Graphene

from messenger.v2.model import LEGACY_RADIO
from messenger_widgets import length
from provisioning.chat_audio import COMMON, OPUS, RADIO, Recorder, Player, _wipe

# The voice modes, and the bits a second of every Codec2 one.
MODES = (OPUS, *RADIO)
RATES = {3: 700, 4: 1200, 7: 1600, 8: 2400, 9: 3200}
SHORTEST = .4       # Seconds: a shorter hold is a slip of the hand, not a message.


class VoiceControls(Gtk.Box):
    """The microphone at the end of the writing row. While something is recorded it takes the whole row:
    the cross, the key to listen, what is happening, and the microphone itself, which then stops or sends."""

    def __init__(self, pane, *, source_factory=None, sink_factory=None):
        super().__init__(valign=Gtk.Align.END)
        self.pane = pane
        self.source_factory, self.sink_factory = source_factory, sink_factory
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='fc-chat-voice')
        self.address = None
        self.generation = 0
        self.busy = self.closed = False
        self.state = 'idle'
        self.recorder = self.player = self.draft = None
        self.playing = None         # The message whose recording is loaded; None for the draft.
        self.sounding = None        # Its bubble.
        self.mode = 16
        self.settings, self.known = {'mode': 16, 'confirmed': []}, False
        self.started = 0
        self.recorded = 0           # Milliseconds.
        self.press_timer = 0
        self.pointer = False
        self.press_origin = None
        self.mouse_activation = False
        self.confirm = None
        look = pane.look
        self.cancel_button = look.bit('×', '', self.cancel, 'chat-bit tall')
        self.preview = look.bit(look.sign('hear'), '', self.play_draft, 'chat-bit tall')
        self.status = look.label(css='chat-recording')
        self.progress = look.track('', self.seek, 'draft')
        middle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        middle.append(self.status)
        middle.append(self.progress)
        self.record = look.bit(look.sign('mic'), '', self.keyboard, 'chat-mic')
        self.send = look.bit(look.sign('mic', 'ready'), '', self.send_draft, 'chat-mic')
        self.middle = middle
        for part in (self.cancel_button, self.preview, middle, self.record, self.send):
            self.append(part)
        gesture = Gtk.GestureDrag()
        gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        gesture.connect('drag-update', self.move)
        gesture.connect('drag-end', self.release)
        gesture.connect('cancel', self.gesture_cancel)
        self.add_controller(gesture)
        click = Gtk.GestureClick()
        click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        click.connect('pressed', lambda controller, count, position_x, position_y: self.press(controller, position_x, position_y))
        click.connect('released', self.release)
        self.add_controller(click)
        click.group(gesture)
        self.timer = GLib.timeout_add(200, self.tick)
        self.render()

    @property
    def idle(self):
        """Nothing is recorded: the row belongs to the written message."""
        return self.state in ('idle', 'confirm')

    def bind(self, address):
        if self.address == address:
            return
        self.leave()
        self.address = address
        self.recall()

    def recall(self):
        """Reads the chosen quality and the contacts that were confirmed for Codec2."""
        self.submit(lambda: self.pane.owner.invoke('voice_settings'), self.loaded)

    def loaded(self, settings):
        self.settings, self.known = settings, True
        self.render()
        self.pane.layout_changed()

    def submit(self, action, callback):
        if self.busy or self.closed:
            return
        self.busy = True
        expected = self.generation
        def work():
            if expected != self.generation:
                return None
            return action()
        future = self.pool.submit(work)
        future.add_done_callback(lambda result: GLib.idle_add(self.complete, expected, result, callback))
        self.render()

    def complete(self, expected, future, callback):
        if expected != self.generation or self.closed:
            return False
        self.busy = False
        previous = self.state
        try:
            result = future.result()
        except Exception:
            self.pane.notice.set_text(self.pane.t('chat_voice_failed'))
            self.cancel()
        else:
            callback(result)
        self.render()
        if previous == 'processing' and self.state == 'ready':
            self.preview.grab_focus()
        return False

    def render(self):
        text, look, state = self.pane.t, self.pane.look, self.state
        ready, recording = state in ('ready', 'sending'), state in ('holding', 'locked')
        window = self.get_root()
        focused = window.get_focus() if window is not None else None
        self.set_hexpand(not self.idle)
        self.middle.set_visible(not self.idle)
        self.cancel_button.set_visible(state in ('locked', 'processing', 'ready'))
        self.preview.set_visible(state == 'ready')
        self.preview.set_sensitive(not self.busy)
        self.record.set_visible(not ready)
        self.record.sign.turn(state if recording or state == 'starting' else 'locked' if state == 'processing' else '')
        self.record.set_sensitive(state in ('idle', 'starting', 'holding', 'locked') and (not self.busy or state == 'starting'))
        self.send.set_visible(ready)
        self.send.set_sensitive(not self.busy)
        look.say(self.cancel_button, text('chat_voice_cancel'))
        look.say(self.send, text('chat_send'))
        look.say(self.progress, text('chat_voice_progress'))
        chosen = self.settings['mode']
        mode = self.plan()[0] if self.address is not None else chosen
        hint = self.replaced_note() if mode != chosen else text('chat_voice_hint') if mode == OPUS else self.radio_hint(mode)
        look.say(self.record, text('voice_stop_preview') if recording else text('chat_voice_hold') + '\n' + self.pane.words(
            '↑ закрепить, ← отменить. Enter: начать и остановить.', '↑ lock, ← cancel. Enter: start and stop.') + '\n' + hint)
        self.status.set_text(hint if self.idle else self.telling())
        self.follow()
        self.pane.writing_changed()
        if focused is not None and focused.is_ancestor(self) and not (focused.get_visible() and focused.get_sensitive()):
            (self.send if ready else self.record).grab_focus()      # The key that was pressed has gone.

    def telling(self):
        """What is happening to the recording."""
        clock = '%s' + ' ' * 3
        if self.state in ('starting', 'holding'):
            text = '● ' + clock + self.pane.words('↑ Закрепить\n← Отмена', '↑ Lock\n← Cancel')
        elif self.state == 'locked':
            text = '● ' + clock + self.pane.words('Запись закреплена\nНажмите ➤ для отправки', 'Locked\nPress send when finished')
        elif self.state == 'processing':
            text = clock + self.pane.words('Обработка записи…', 'Processing recording…')
        elif self.state == 'sending':
            return self.pane.t('chat_voice_sending').replace('%1$s', length(self.recorded))
        else:
            text = clock + self.pane.words('Можно отправить', 'Ready to send')
            if self.mode != OPUS:
                text += '\n' + self.pane.words('Codec2, %d бит/с', 'Codec2, %d bit/s') % RATES[self.mode]
        return text.replace('%s', length(self.recorded))

    def follow(self):
        """The recording that is loaded shows where it is; every other voice message shows only its length."""
        position = playing = None
        duration = 0
        if self.player is not None and not self.busy:
            position, playing = self.player.position()
            duration, playing = self.player.duration_ms, playing and not self.player.paused
        bubble = self.pane.sound(self.playing) if self.player is not None and self.playing else None
        if self.sounding is not None and self.sounding is not bubble:
            self.sounding.sound()
        self.sounding = bubble
        if bubble is not None and position is not None:
            bubble.sound(position, duration, playing)
        draft = self.state == 'ready' and position is not None
        self.progress.set_visible(self.state == 'ready' and self.player is not None)
        if draft:
            self.progress.move(position, duration)
        self.preview.sign.turn('on' if draft and playing else '')
        self.pane.look.say(self.preview, self.pane.t('chat_voice_pause' if draft and playing else 'voice_preview'))

    def choose(self, mode):
        """Another quality for every recording; the chats remember it."""
        if not self.busy and self.state == 'idle' and mode != self.settings['mode']:
            self.submit(lambda: self.pane.owner.invoke('voice_mode', mode=mode), self.loaded)

    def plan(self):
        """How a recording for the open contact is made: (mode, whether the user confirms Codec2 first).

        An application with the second core says itself what it plays, so nothing is asked about it.
        A light mode that it has not named would wait for its update; the recording is made in the
        lightest mode that every application plays instead, and the message goes at once.
        """
        card = self.pane.abilities(self.address) or {}
        mode = self.settings['mode']
        if mode not in (OPUS, *LEGACY_RADIO) and mode not in (card.get('audio_modes') or ()):
            mode = COMMON
        known = card.get('files') is True
        return mode, mode != OPUS and not known and self.address not in self.settings['confirmed']

    def radio_hint(self, mode):
        return self.pane.words(
            'Рация Codec2 · %d бит/с · до 60 секунд. Перед отправкой можно прослушать. При выходе с экрана неотправленная запись удаляется.',
            'Radio Codec2 · %d bit/s · up to 60 seconds. Listen before sending. Leaving this screen cancels an unsent recording.') % RATES[mode]

    def replaced_note(self):
        return self.pane.words(
            'Приложение собеседника пока не воспроизводит выбранный режим. Запись будет сделана в Codec2 1600 бит/с, до 60 секунд.',
            'This contact’s application does not play the chosen mode yet. The recording will be made in Codec2 1600 bit/s, up to 60 seconds.')

    def ask_peer(self):
        """An application that has not said what it plays: the person confirms Codec2 once for this contact."""
        address, text = self.address, self.pane.t
        def confirm():
            self.submit(lambda: self.pane.owner.invoke('voice_confirm', address=address), self.loaded)
        def closed():
            if self.state == 'confirm':
                self.state = 'idle'
                self.render()
        self.state = 'confirm'
        panel = self.pane.ask(text('radio_confirm_body'), self.pane.words('ОК', 'OK'), confirm, text('radio_confirm'))
        panel.closed = closed
        self.confirm = panel.accept_button
        self.render()

    def start(self, locked=False):
        if self.busy or self.closed or not self.address or not self.pane.active or self.state != 'idle':
            return
        self.mode, ask = self.plan()
        if ask:
            self.ask_peer()
            return
        mode = self.mode
        self.state, self.recorded = 'starting', 0
        def begin():
            self.cleanup()
            self.recorder = Recorder(mode, source_factory=self.source_factory)
        def ready(_):
            self.started = time.monotonic()
            self.state = 'locked' if locked else 'holding'
            if not locked and not self.pointer:
                self.let_go()
        self.submit(begin, ready)

    def let_go(self):
        """The microphone is held no more: the recording is ready, unless it was only touched."""
        if time.monotonic() - self.started < SHORTEST:
            self.cancel()
            self.pane.notice.set_text(self.pane.t('chat_voice_hold'))
        else:
            self.finish()

    def keyboard(self):
        if self.pointer or self.mouse_activation:
            return
        if self.state == 'idle':
            self.start(locked=True)
        elif self.state in ('holding', 'locked'):
            self.finish()

    def press(self, gesture, start_x, start_y):
        success, bounds = self.record.compute_bounds(self)
        if not self.record.get_visible() or not success or not (bounds.get_x() <= start_x <= bounds.get_x() + bounds.get_width() and
                               bounds.get_y() <= start_y <= bounds.get_y() + bounds.get_height()):
            gesture.set_state(Gtk.EventSequenceState.DENIED)
            return
        if self.state != 'idle' or self.busy:
            return
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self.mouse_activation = True
        self.pointer = True
        root = self.get_root()
        success, origin = self.compute_point(root, Graphene.Point().init(0, 0)) if root else (False, None)
        self.press_origin = (origin.x, origin.y) if success else None
        def begin():
            self.press_timer = 0
            self.start()
            return False
        self.press_timer = GLib.timeout_add(180, begin)

    def move(self, gesture, delta_x, delta_y):
        if not self.pointer:
            return
        root = self.get_root()
        if root and self.press_origin is not None:
            success, origin = self.compute_point(root, Graphene.Point().init(0, 0))
            if success:
                delta_x += origin.x - self.press_origin[0]
                delta_y += origin.y - self.press_origin[1]
        if self.press_timer and (abs(delta_x) > 24 or abs(delta_y) > 24):
            self.cancel()
        elif self.state == 'holding':
            if -delta_x >= 80 and -delta_x >= -delta_y:
                self.cancel()
            elif -delta_y >= 64 and -delta_y > -delta_x:
                self.state = 'locked'
                self.render()

    def release(self, *_):
        GLib.idle_add(self.clear_mouse_activation)
        if not self.pointer:
            return
        self.pointer = False
        if self.press_timer:
            GLib.source_remove(self.press_timer)
            self.press_timer = 0
            self.pane.notice.set_text(self.pane.t('chat_voice_hold'))
        if self.state == 'holding':
            self.let_go()

    def clear_mouse_activation(self):
        self.mouse_activation = False
        return False

    def gesture_cancel(self, *_):
        if self.pointer and self.state in ('idle', 'starting', 'holding'):
            self.cancel()
        else:
            self.pointer = False
            GLib.idle_add(self.clear_mouse_activation)

    def finish(self):
        if self.busy or self.state not in ('holding', 'locked'):
            return
        self.state = 'processing'
        self.recorded = self.elapsed()
        def finish():
            try:
                self.draft = self.recorder.finish()
            finally:
                self.recorder = None
        self.submit(finish, lambda _: setattr(self, 'state', 'ready'))

    def play_draft(self):
        """Plays the recording that waits, or lets it pause and go on."""
        if self.state != 'ready':
            return
        if self.player is not None:
            self.submit(self.toggle_pause, lambda _: None)
            return
        self.playing = None
        self.submit(lambda: self.load_player(self.draft, self.mode), lambda _: None)

    def play_message(self, message_id):
        if self.state != 'idle' or self.busy:
            return
        self.playing = message_id
        def load():
            result = self.pane.owner.invoke('audio', message_id=message_id)
            self.load_player(base64.b64decode(result['audio'], validate=True), result['mode'])
        self.submit(load, lambda _: None)

    def load_player(self, raw, mode):
        if self.player:
            self.player.close()
            self.player = None
        self.player = Player(raw, mode, sink_factory=self.sink_factory)
        self.player.play()

    def toggle_pause(self):
        if self.player:
            if self.player.pipeline is None:
                self.player.play()
            else:
                self.player.pause()

    def seek(self, widget, scroll, position):
        if self.player is not None and not self.busy:
            self.submit(lambda: self.player.seek(position), lambda _: None)
        return True

    def send_draft(self):
        if self.state != 'ready' or self.busy:
            return
        address, mode = self.address, self.mode
        self.state = 'sending'
        def send():
            arguments = {'address': address, 'audio': base64.b64encode(self.draft).decode('ascii')}
            if mode != OPUS:
                # A Codec2 recording exists only after ``plan`` was settled, by the user or by the contact's application.
                arguments.update(mode=mode, confirmed=True)
            self.pane.owner.invoke('queue_audio' if mode == OPUS else 'queue_radio', **arguments)
            self.cleanup()
        def sent(_):
            self.state = 'idle'
            self.pane.last_snapshot = None
            self.pane.refresh()
        self.submit(send, sent)

    def elapsed(self):
        return min(60000, int((time.monotonic() - self.started) * 1000))

    def tick(self):
        if self.closed:
            return False
        if self.state in ('holding', 'locked'):
            self.recorded = self.elapsed()
            self.status.set_text(self.telling())
            if self.recorder is not None and self.recorder.finished.is_set():
                self.finish()
        if self.player is not None and not self.busy:
            try:
                self.follow()
            except Exception:
                self.cancel()
                self.pane.notice.set_text(self.pane.t('chat_voice_failed'))
        elif not self.known and self.pane.opened and not self.busy:
            self.recall()       # The page with the quality of recordings is true before a conversation is opened.
        return True

    def cleanup(self, player=None):
        """Lets go of everything that was recorded or loaded; ``player`` was taken from the page already."""
        if self.recorder is not None:
            self.recorder.finish(cancel=True)
            self.recorder = None
        for loaded in (player, self.player):
            if loaded is not None:
                loaded.close()
        self.player = None
        if self.draft is not None:
            _wipe(self.draft)
            self.draft = None

    def cancel(self):
        self.generation += 1
        self.busy = False
        self.state = 'idle'
        self.pointer = False
        GLib.idle_add(self.clear_mouse_activation)
        if self.press_timer:
            GLib.source_remove(self.press_timer)
            self.press_timer = 0
        player, self.player = self.player, None
        if not self.closed:
            self.pool.submit(self.cleanup, player)
        self.render()

    def leave(self):
        self.cancel()
        self.address = None

    def close(self):
        self.leave()
        self.closed = True
        GLib.source_remove(self.timer)

    def join(self):
        self.pool.shutdown(wait=True)
