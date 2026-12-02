"""One bounded byte stream to a pre-authorized Unix socket; no reconnect or RPC replay."""
import os
from pathlib import Path
import signal
import socket
import stat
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


def main():
    path = Path(sys.argv[1])
    remaining = int(sys.argv[2]) - int(time.time())
    if path.parent != Path('/run/fc-mesh-owner-control-20261202') or path.name not in ('nl1.sock', 'nl2.sock') or remaining <= 0:
        return 255
    metadata = path.lstat()
    if not stat.S_ISSOCK(metadata.st_mode) or metadata.st_uid != 0 or stat.S_IMODE(metadata.st_mode) != 0o660:
        return 255
    signal.alarm(min(120, remaining))
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(8)
        connection.connect(str(path))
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
