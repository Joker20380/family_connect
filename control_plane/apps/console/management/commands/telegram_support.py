import signal
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import Error as DatabaseError

from apps.console.telegram_worker import Api, NotSent, Refused, Unknown, Worker, read_token


class Command(BaseCommand):
    help = 'Carries messages between the support bot of Telegram and the panel. The token belongs only to this process.'

    def add_arguments(self, parser):
        parser.add_argument('--token-file', required=True)
        parser.add_argument('--alive-file', default='/tmp/telegram-cycle')

    def handle(self, *args, **options):
        try:
            worker = Worker(Api(read_token(options['token_file'])))
        except (OSError, ValueError):
            raise CommandError('The token is unavailable or invalid; it is not printed') from None
        self.stopped = False
        for number in (signal.SIGTERM, signal.SIGINT):
            signal.signal(number, self.stop)
        started, last = False, None
        while not self.stopped:
            try:
                if not started:
                    worker.start()
                    started = True
                worker.cycle()
                Path(options['alive_file']).touch()
                problem, delay = None, 0
            except Refused as failure:
                problem, delay = f'Telegram refuses the bot: {failure}', 30
            except NotSent as failure:
                problem, delay = 'Telegram is not reached or asks to wait', failure.delay
            except Unknown:
                problem, delay = 'Telegram does not answer', 5
            except (DatabaseError, OSError) as failure:
                problem, delay = 'The database is unavailable: ' + type(failure).__name__, 5
            if problem != last:
                self.stdout.write(problem or 'Works')
                self.stdout.flush()
                last = problem
            until = time.monotonic() + delay
            while not self.stopped and time.monotonic() < until:
                time.sleep(0.5)

    def stop(self, *_):
        self.stopped = True
