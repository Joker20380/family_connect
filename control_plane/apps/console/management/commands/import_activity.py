import sys

from django.core.management.base import BaseCommand, CommandError

from apps.console.activity import ingest
from apps.console.inventory import SnapshotError, strict_load


class Command(BaseCommand):
    help = 'Импорт обезличенных счётчиков подключений из stdin; без доступа к серверам'

    def handle(self, **options):
        try:
            sample = ingest(strict_load(sys.stdin.buffer.read(1_000_001)))
        except SnapshotError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(f'Подключения {sample.pk}: {sample.source}')
