"""Carries messages between the support bot of Telegram and the panel: python -m fc_control_plane.telegram_support

Not a command of manage.py, which admits a whole command as one operation: this process never ends and would hold
the capture gate forever. Here every use of the database is an operation of its own.
"""
import argparse
import os
import signal
import sys
import threading
from pathlib import Path


def serve(worker, alive, stopped, report):
    from django.db import Error as DatabaseError
    from apps.console.telegram_worker import NotSent, Refused, Unknown
    started, last = False, None
    while not stopped.is_set():
        try:
            if not started:
                worker.start()
                started = True
            worker.cycle()
            alive.touch()
            problem, delay = 'Works', 0
        except Refused as failure:
            problem, delay = f'Telegram refuses the bot: {failure}', 30
        except NotSent as failure:
            problem, delay = 'Telegram is not reached or asks to wait', failure.delay
        except Unknown:
            problem, delay = 'Telegram does not answer', 5
        except (DatabaseError, OSError) as failure:
            problem, delay = 'The database is unavailable: ' + type(failure).__name__, 5
        if problem != last:
            report(problem)
            last = problem
        stopped.wait(delay)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--token-file', required=True)
    parser.add_argument('--alive-file', type=Path, default='/tmp/telegram-cycle')
    options = parser.parse_args()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fc_control_plane.settings')
    import django
    django.setup()
    from apps.console.telegram_worker import Api, Worker, read_token
    try:
        worker = Worker(Api(read_token(options.token_file)))
    except (OSError, ValueError):
        sys.exit('The token is unavailable or invalid; it is not printed')
    stopped = threading.Event()
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: stopped.set())
    serve(worker, options.alive_file, stopped, lambda text: print(text, flush=True))


if __name__ == '__main__':
    main()
