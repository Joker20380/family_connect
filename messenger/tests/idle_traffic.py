#!/usr/bin/env python3
"""What the mailbox link of the Android application sends while nothing happens. A measurement, run by hand.

The Python of the application (``android_peer.py``, the real source in phone conditions) keeps its link to a local
node (``v2_peer.py``) and neither sends nor receives a message. Every packet between the application and the node is
counted on the loopback interface with its IP and TCP headers, as a mobile operator counts it.

Three things stand in for what is absent here:

* Java. Its tick is repeated as ``ChatRuntime.tick`` does it: the state of the network every six seconds, and a
  check of the mailbox at most every fifteen seconds while the node does not tell about new mail by itself.
* The network. A relay between the application and the node holds every byte for ``--delay-ms`` in each direction.
* The node's end of the connection. The application talks to the relay, so the socket of the relay gets the options
  that RNS sets on every TCP socket of an interface on Linux, the accepted ones of a node included (keepalive after
  five seconds of silence). The application sets them on its own socket by itself, through RNS.

Not a phone: the process never sleeps, Android does not restrict it, and nothing here says how much energy a radio
spends. The route is the direct one; the channel of the native carrier (MESH) is not measured.

    sudo python messenger/tests/idle_traffic.py --node node1 --seconds 600
    sudo python messenger/tests/idle_traffic.py --node node --seconds 600

``node1`` is the format of the node as it is deployed, ``node`` the one that hints about new mail. The raw socket
needs root; the interpreter needs the packages of ``messenger/requirements.lock``.
"""
import argparse
import json
import os
import queue
import selectors
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TICK = 6            # ChatRuntime: scheduleWithFixedDelay(tick, 0, 6 s)
MAILBOX = 15        # ChatRuntime.tick: the next check of the mailbox, 60 s after an error
BURST = 1           # Packets closer than this belong to one waking of the radio.


class Peer:
    """A helper script of the tests in a process of its own, spoken to by lines of JSON."""

    def __init__(self, script, role, directory, port, extra=()):
        self.process = subprocess.Popen(
            [sys.executable, str(ROOT / 'messenger/tests' / script), role, str(directory), str(port), *extra],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env={**os.environ, 'PYTHONPATH': str(ROOT)})
        self.info = self.read()

    def read(self, timeout=40):
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            if not selector.select(timeout):
                raise RuntimeError('peer timed out')
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError('peer exited')
            return json.loads(line)

    def call(self, op, **request):
        self.process.stdin.write(json.dumps(dict(op=op, **request)) + '\n')
        self.process.stdin.flush()
        return self.read()

    def invoke(self, operation, **arguments):
        result = self.call('invoke', operation=operation, arguments=arguments)
        if not result.get('ok'):
            raise RuntimeError(f'{operation}: {result}')
        return result['value']

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def as_rns_sets(sock):
    """RNS 1.5.1, TCPClientInterface.set_timeouts_linux: what a node's accepted socket carries."""
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, 24000)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 5)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 2)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 12)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


def relay(listen_port, node_port, delay):
    """Passes bytes between the application and the node, each held for ``delay`` seconds."""
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', listen_port))
    server.listen(8)

    def pump(source, target):
        waiting = queue.Queue()

        def write():
            while True:
                item = waiting.get()
                if item is None:
                    break
                due, data = item
                pause = due - time.monotonic()
                if pause > 0:
                    time.sleep(pause)
                try:
                    target.sendall(data)
                except OSError:
                    break
            for end in (source, target):
                try:
                    end.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        threading.Thread(target=write, daemon=True).start()
        try:
            while True:
                data = source.recv(65536)
                if not data:
                    break
                waiting.put((time.monotonic() + delay, data))
        except OSError:
            pass
        waiting.put(None)

    def accept():
        while True:
            client, _ = server.accept()
            as_rns_sets(client)     # This leg stands for the whole connection between the phone and the node.
            try:
                upstream = socket.create_connection(('127.0.0.1', node_port), timeout=3)
            except OSError:
                client.close()
                continue
            upstream.settimeout(None)
            upstream.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            for pair in ((client, upstream), (upstream, client)):
                threading.Thread(target=pump, args=pair, daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()


def capture(port, packets):
    """Appends (time, 'up' from the application or 'down' to it, bytes of the IP packet, bytes of data)."""
    raw = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
    raw.bind(('lo', 0))

    def read():
        while True:
            frame, address = raw.recvfrom(65535)
            if address[2] != 4:     # PACKET_OUTGOING: the loopback shows every packet twice, count it once.
                continue
            if len(frame) < 54 or frame[12:14] != b'\x08\x00' or frame[23] != 6:
                continue
            header = (frame[14] & 15) * 4
            total = struct.unpack('!H', frame[16:18])[0]
            tcp = 14 + header
            source, target = struct.unpack('!HH', frame[tcp:tcp + 4])
            if port not in (source, target):
                continue
            offset = (frame[tcp + 12] >> 4) * 4
            packets.append((time.monotonic(), 'up' if target == port else 'down', total, total - header - offset))

    threading.Thread(target=read, daemon=True).start()


def measure(role, seconds, delay, warm):
    """Runs the stand; returns the packets of the measured window, its length and what the application did."""
    packets = []
    root = Path(tempfile.mkdtemp(prefix='idle-traffic-'))
    node_port, relay_port = free_port(), free_port()
    allow = root / 'allowed.json'
    allow.write_text('[]')
    capture(relay_port, packets)
    relay(relay_port, node_port, delay)
    phone = Peer('android_peer.py', 'android', root / 'phone', relay_port, [str(allow)])
    allow.write_text(json.dumps([phone.info['public']]))
    node = Peer('v2_peer.py', role, root / 'node', node_port, [str(allow)])
    try:
        if phone.call('configure', public=node.info['public'], underlay=True,
                      expires=int(time.time()) + 4 * 3600) is not True:
            raise RuntimeError('the application refused the node')
        started = time.monotonic()
        begin, next_mailbox, attempts = None, 0, []
        while True:
            now = time.monotonic()
            if begin is None and now - started >= warm:
                begin = now
            if begin is not None and now - begin >= seconds:
                break
            # ChatRuntime.tick
            phone.call('lifecycle', online=True, foreground=True)
            state = phone.invoke('delivery_state')
            attempts.append((now, state.get('attempts')))
            if (not state['running'] and not state['pending'] and not state.get('watching')
                    and now >= next_mailbox):
                next_mailbox = now + (MAILBOX if state['error'] is None else 60)
                phone.invoke('request_sync')
            time.sleep(max(0, TICK - (time.monotonic() - now)))
        end = time.monotonic()
        counted = [count for at, count in attempts if at >= begin]
        return dict(role=role, seconds=end - begin, delay_ms=delay * 1000,
                    exchanges=counted[-1] - counted[0] if counted else 0,
                    route=phone.call('network').get('route'), connected=state.get('connected'),
                    packets=[(round(at - begin, 3), way, size, data)
                             for at, way, size, data in packets if begin <= at < end])
    finally:
        phone.close()
        node.close()


def summary(result):
    """The lines of the report: an hour and a day at the rate of the window."""
    packets, hour = result['packets'], 3600 / result['seconds']
    total = sum(size for _, _, size, _ in packets)
    groups = []
    for item in packets:
        if groups and item[0] - groups[-1][-1][0] < BURST:
            groups[-1].append(item)
        else:
            groups.append([item])
    probes = [group for group in groups if all(data == 0 for _, _, _, data in group)]
    probe_bytes = sum(size for group in probes for _, _, size, _ in group)
    gaps = [later[0] - earlier[0] for earlier, later in zip(packets, packets[1:])]
    lines = [
        f"node {result['role']}, route {result['route']}, {result['seconds']:.0f} s, "
        f"{result['delay_ms']:.0f} ms each way",
        f"checks of the mailbox: {result['exchanges']} ({result['exchanges'] * hour:.0f} an hour)",
        f"packets: {len(packets)} ({len(packets) * hour:.0f} an hour), "
        f"{sum(way == 'up' for _, way, _, _ in packets)} of them from the application",
        f"bytes with IP and TCP headers: {total} "
        f"({total * hour / 1024:.0f} KB an hour, {total * hour * 24 / 1048576:.2f} MB a day)",
        f"bytes of the application's own data: {sum(data for _, _, _, data in packets)}",
        f"wakings of the radio (a second of silence before): {len(groups)} ({len(groups) * hour:.0f} an hour), "
        f"{len(probes)} of them TCP probes alone",
        f"TCP probes alone: {probe_bytes} bytes ({100 * probe_bytes / total:.0f} % of all)" if total else 'no packets',
        f"longest silence: {max(gaps):.2f} s" if gaps else 'no silence to measure',
    ]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--node', choices=('node1', 'node'), default='node1',
                        help='node1: the deployed format; node: the format that hints about new mail')
    parser.add_argument('--seconds', type=float, default=600, help='the measured window')
    parser.add_argument('--delay-ms', type=float, default=40, help='the delay of the relay, one way')
    parser.add_argument('--warm', type=float, default=90, help='seconds before the window, for the link to settle')
    parser.add_argument('--json', type=Path, help='write the packets of the window here')
    arguments = parser.parse_args()
    result = measure(arguments.node, arguments.seconds, arguments.delay_ms / 1000, arguments.warm)
    if arguments.json:
        arguments.json.write_text(json.dumps(result))
    print(summary(result))


if __name__ == '__main__':
    main()
