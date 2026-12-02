"""One loopback connection to a pinned NL reverse endpoint, without retries."""
import os
import signal
import socket
import sys
import threading
import time


def copy_input(connection, descriptor):
    try:
        while True:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                connection.shutdown(socket.SHUT_WR)
                return
            connection.sendall(chunk)
    except OSError:
        try:
            connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) != 2 or arguments[0] not in ('40212', '40196'):
        return 255
    try:
        remaining = int(arguments[1]) - int(time.time())
    except ValueError:
        return 255
    if remaining <= 0 or remaining > 31 * 86400:
        return 255
    signal.alarm(min(120, remaining))
    with socket.socket(socket.AF_INET) as connection:
        connection.settimeout(8)
        connection.connect(('127.0.0.1', int(arguments[0])))
        connection.settimeout(None)
        threading.Thread(target=copy_input, args=(connection, 0), daemon=True).start()
        while True:
            chunk = connection.recv(65536)
            if not chunk:
                return 0
            view = memoryview(chunk)
            while view:
                written = os.write(1, view)
                view = view[written:]


if __name__ == '__main__':
    raise SystemExit(main())
