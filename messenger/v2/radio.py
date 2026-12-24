"""The radio carrier of the v2 core: compact frames over a Meshtastic mesh.

The core decides what is due on the radio and seals it; this carrier paces the
frames into the device, acknowledges what arrived, asks for and resends lost
fragments, and reads the mesh's own delivery reports. It has no thread: the
application passes the bytes that it read from the device to ``feed`` (serial
port, TCP) or ``receive`` (Bluetooth) and calls ``tick`` about once a second.

A frame is a private-application packet (port 256). The mesh repeats it like
any other packet; devices that do not run this application ignore it. A contact
whose device is known gets it addressed to that device, which makes the mesh
confirm each hop; everyone else, and a contact that stopped answering there,
gets it on the channel, and only the contact's application can open it.

Sizes follow the device: 233 bytes is the most one packet carries, and after
what recent firmware adds for an addressed packet a 200-byte frame is safe.
Time on the air is scarce, so frames keep a distance from each other and one
message may not occupy the channel for more than ``AIRTIME`` seconds.
"""
import collections
import threading
import time

from . import cform, meshtastic
from .core import CoreError


class Radio:
    MTU = 200
    ACK_DELAY = 2       # Seconds a confirmation waits for more to confirm in the same frame.
    AIRTIME = 40        # Seconds on the air that one message may take.
    RESENDS = 8         # Times the missing fragments of one message are sent again on request.
    DETOUR = 600        # Seconds on the channel after the contact's device did not answer.

    def __init__(self, core, write, *, stream=True, channel=0, mtu=MTU, max_frames=12, server_ok=None,
                 clock=time.monotonic):
        """``write(data)`` hands bytes to the device and must not block for long.

        ``server_ok()`` says whether the mailbox works; while it does, the radio
        carries only what was asked of it. ``channel`` is the device's channel index.
        """
        if type(mtu) is not int or not cform.MIN_MTU <= mtu <= meshtastic.DATA_PAYLOAD_LEN - 14:
            raise ValueError('Invalid radio frame size')
        self.core, self.channel, self.mtu, self.max_frames = core, channel, mtu, max_frames
        self.server_ok = server_ok or (lambda: False)
        self.clock = clock
        self.client = meshtastic.Client(write, stream=stream, clock=clock)
        self._lock = threading.RLock()
        self._queue = collections.deque()   # Frames for the device, in order.
        self._acks = {}                     # Contact -> ids to confirm, the device they came from, when.
        self._packets = collections.OrderedDict()   # Device packet id -> the frame it carried.
        self._resends = {}
        self._detour = {}
        self._next = self._pause = self._reports_at = 0
        self._hold = 30
        self.heard = None                   # When a contact's frame last arrived.

    # The application's calls ---------------------------------------------------

    def start(self):
        with self._lock:
            self.client.start()

    def feed(self, data):
        """Bytes read from a serial port or a socket."""
        with self._lock:
            self._handle(self.client.feed(data))
            self._work()

    def receive(self, protobuf):
        """One value read from the Bluetooth FromRadio characteristic."""
        with self._lock:
            self._handle(self.client.receive(protobuf))
            self._work()

    def tick(self):
        with self._lock:
            self.client.tick()
            self._work()

    def stop(self):
        """The connection is going away; what was not confirmed is tried again later, by any carrier."""
        with self._lock:
            self.client.close()
            self._queue.clear()
            self._acks.clear()

    def status(self):
        with self._lock:
            now = self.clock()
            return dict(ready=self.client.ready, node=self.client.node, name=self.client.name,
                        transmits=self.client.transmits(), queued=len(self._queue), frames=self._limit(),
                        paused=max(0, round(self._pause - now)),
                        heard=None if self.heard is None else round(now - self.heard))

    # Pacing --------------------------------------------------------------------

    def _gap(self, size):
        """Distance between two frames: time for this one and for a neighbour to repeat it."""
        return max(1.0, 2 * meshtastic.airtime(size, self.client.lora) + .5)

    def _limit(self):
        return max(1, min(self.max_frames, int(self.AIRTIME / meshtastic.airtime(self.mtu, self.client.lora))))

    def _node(self, peer):
        if self.clock() - self._detour.get(peer, -self.DETOUR) < self.DETOUR:
            return None
        try:
            return self.core.capabilities(peer)['radio']
        except CoreError:
            return None

    def _put(self, frames, peer, node, ident=None, front=False):
        items = [dict(payload=payload, peer=peer, node=node, ident=ident, count=len(frames),
                      last=ident is not None and index == len(frames) - 1) for index, payload in enumerate(frames)]
        if front:
            self._queue.extendleft(reversed(items))
        else:
            self._queue.extend(items)

    # Incoming ------------------------------------------------------------------

    def _handle(self, events):
        now = self.clock()
        for event in events:
            kind = event[0]
            if kind == 'packet':
                packet = event[1]
                if packet['port'] == meshtastic.PRIVATE_APP:
                    self._frame(packet['payload'], packet['sender'], now)
            elif kind == 'report':
                _, ident, _, error = event
                sent = self._packets.get(ident)
                if error in (meshtastic.DUTY_CYCLE_LIMIT, meshtastic.RATE_LIMIT_EXCEEDED):
                    # The device may not transmit for a while: wait, longer each time.
                    self._pause = now + self._hold
                    self._hold = min(600, self._hold * 2)
                elif error and sent is not None and sent['node'] is not None:
                    self._detour[sent['peer']] = now    # Not reachable as a device: use the channel.
                elif not error:
                    self._hold = 30
            elif kind == 'queue':
                if event[2]:
                    self._pause = max(self._pause, now + 5)     # The device refused the packet: its queue is full.
            elif kind == 'rebooted':
                self._queue.clear()

    def _frame(self, payload, node, now):
        result = self.core.radio_receive(payload, node=node)
        if result is None:
            return
        self.heard = now
        peer = result['peer']
        if result['kind'] == 'message':
            state = self._acks.setdefault(peer, dict(ids=[], node=node, due=now + self.ACK_DELAY))
            prefix = bytes.fromhex(result['id'])[:cform.ID_PREFIX]
            if prefix not in state['ids']:
                state['ids'].append(prefix)
            state['node'] = node
            if len(state['ids']) >= 16:
                state['due'] = now
        elif result['kind'] == 'ack':
            confirmed = set(result['ids'])
            if confirmed:
                self._queue = collections.deque(item for item in self._queue if item['ident'] not in confirmed)
        elif result['kind'] == 'report':
            found = self.core.radio_report(peer, result['ref'], result['count'], result['have'])
            if found is not None and self._resends.get(found[0], 0) < self.RESENDS:
                ident, missing = found
                if any(item['ident'] == ident for item in self._queue):
                    return      # Still being sent: the report came early.
                self._resends[ident] = self._resends.get(ident, 0) + 1
                while len(self._resends) > 64:
                    del self._resends[next(iter(self._resends))]
                try:
                    _, frames = self.core.radio_frames(ident, self.mtu, only=missing)
                except ValueError:
                    return
                self._put(frames, peer, node)

    # Outgoing ------------------------------------------------------------------

    def _work(self):
        if not self.client.ready:
            return
        now = self.clock()
        for peer, state in list(self._acks.items()):
            if now >= state['due']:
                del self._acks[peer]
                try:
                    frames = self.core.radio_control(peer, dict(kind='ack', ids=state['ids'][:16]), self.mtu)
                except (ValueError, CoreError):
                    continue
                self._put(frames, peer, state['node'], front=True)
        if now >= self._reports_at:
            self._reports_at = now + 5
            for peer, content in self.core.radio_reports(max(20, 6 * self._gap(self.mtu))):
                try:
                    self._put(self.core.radio_control(peer, content, self.mtu), peer, self._node(peer))
                except (ValueError, CoreError):
                    pass
        if not any(item['ident'] for item in self._queue):
            # One message at a time, so that the fragments of two do not interleave on a slow channel.
            for ident in self.core.radio_pending(mtu=self.mtu, max_frames=self._limit(),
                                                 server_ok=bool(self.server_ok())):
                try:
                    peer, frames = self.core.radio_frames(ident, self.mtu)
                except (ValueError, CoreError):
                    continue
                self._put(frames, peer, self._node(peer), ident)
                break
        while self._queue and now >= self._next and now >= self._pause and self.client.room():
            item = self._queue.popleft()
            if item['ident'] is not None and self.core.store.outbox_entry(item['ident']) is None:
                continue        # Confirmed by another way in the meantime.
            # A message for a known device asks the mesh to confirm each hop.
            packet = self.client.send(item['payload'], item['node'], channel=self.channel,
                                      want_ack=item['node'] is not None and item['ident'] is not None)
            self._packets[packet] = item
            while len(self._packets) > 64:
                self._packets.popitem(last=False)
            self._next = now + self._gap(len(item['payload']))
            if item['last']:
                self.core.radio_sent(item['ident'], 20 + 3 * item['count'] * self._gap(self.mtu))
