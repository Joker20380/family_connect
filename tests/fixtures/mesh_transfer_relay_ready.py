"""Bounded, non-business socket readiness for the disposable native relay."""
import math
import os
from pathlib import Path
import socket
import time


def wait_for_relay(seconds=10):
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0 < seconds <= 10:
        raise ValueError('RELAY_READINESS_BUDGET')
    deadline = time.monotonic() + seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('RELAY_NOT_LISTENING_BEFORE_GATEWAY')
        try:
            with socket.create_connection(('127.0.0.1', 19090), timeout=min(.2, remaining)):
                if time.monotonic() >= deadline:
                    raise TimeoutError('RELAY_READINESS_DEADLINE')
                return
        except (ConnectionRefusedError, TimeoutError):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('RELAY_NOT_LISTENING_BEFORE_GATEWAY') from None
            time.sleep(min(.05, remaining))


if __name__ == '__main__':
    if os.environ.get('FC_LOCAL_CORE') != '1' or not Path('/.dockerenv').exists():
        raise SystemExit('DISPOSABLE_RELAY_ONLY')
    wait_for_relay()
