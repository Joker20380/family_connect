"""Bounded synthetic pipe producer with independent completion acknowledgements."""
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import sys


class Stopped(Exception):
    pass


def main():
    address, payload_path, mode = sys.argv[1:]
    payload = Path(payload_path).read_bytes()
    if len(payload) > 1024 * 1024:
        raise ValueError('synthetic payload bound')
    connection = socket.socket(socket.AF_UNIX)
    connection.settimeout(8)
    connection.connect(address)
    written = 0
    completed = False
    interrupted = False

    def report(phase):
        connection.sendall(json.dumps(dict(phase=phase, pid=os.getpid(), written=written,
            planned=len(payload), completed=completed, interrupted=interrupted,
            written_sha256=hashlib.sha256(payload[:written]).hexdigest())).encode() + b'\n')

    def stop(*unused):
        raise Stopped()

    def write_all(raw):
        nonlocal written
        remaining = memoryview(raw)
        while remaining:
            count = os.write(1, remaining)
            written += count
            remaining = remaining[count:]

    signal.signal(signal.SIGINT, signal.SIG_IGN if mode == 'forced' else stop)
    report('ready')
    assert connection.recv(1) == b'G'
    try:
        if mode in ('prefix', 'forced'):
            for line in payload.splitlines(keepends=True)[:128]:
                write_all(line)
            report('prefix')
            signal.pause()
        elif mode == 'tail':
            boundary = payload.index(b'\n') + 1
            write_all(payload[:boundary])
            assert connection.recv(1) == b'T'
            write_all(payload[boundary:])
            completed = True
            report('completed')
            signal.pause()
        else:
            write_all(payload)
            completed = True
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            report('completed')
            os.write(2, b'test error')
    except Stopped:
        interrupted = True
    finally:
        report('exit')
        connection.close()


if __name__ == '__main__':
    main()
