"""Answers an unchanged device at once and confirms its registration in the background.

Only a fingerprint, the assigned address and the time are kept: no keys, no profiles.
Every answer still needs a fresh device proof and a current access decision before this.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, nullcontext
import hashlib
import json
import logging
import os
import sqlite3
import threading
import time

RETENTION = 24 * 3600  # Without a confirmation for a day, the VPN server is asked first again.
CONFIRM_SECONDS = 600
WORKERS, MAX_PENDING = 2, 32
OBSERVED = ('observed_at', 'valid_until')  # These change with every request, the decision does not.


class Refused(RuntimeError):
    """The VPN server answered and did not register this device."""


class Unreachable(RuntimeError):
    """The VPN server did not answer; this says nothing about the device."""


def fingerprint(host, record):
    decisions = [{name: value for name, value in decision.items() if name not in OBSERVED}
                 for decision in record.get('paid', {}).get('decisions', [])]
    stable = [host, *(record[name] for name in ('device', 'public_key', 'tcp_id')), decisions]
    return hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()


class IssuedConfigurations:
    def __init__(self, path, clock=time.time, submit=None, admission=nullcontext):
        """path() and clock() are read for every use; submit(work) runs work outside the request.

        A confirmation is not part of the request that started it, so it enters admission() by itself.
        """
        self.path, self.clock, self.admission = path, clock, admission
        self.workers = ThreadPoolExecutor(WORKERS, thread_name_prefix='configuration-confirm')
        self.submit = submit or self.workers.submit
        self.pending = set()
        self.lock = threading.Lock()

    def database(self):
        path = self.path()
        os.close(os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600))
        connection = sqlite3.connect(path, timeout=3)
        connection.execute('CREATE TABLE IF NOT EXISTS issued(device TEXT NOT NULL, target TEXT NOT NULL, '
                           'fingerprint TEXT NOT NULL, address TEXT NOT NULL, confirmed INTEGER NOT NULL, '
                           'PRIMARY KEY(device, target))')
        return connection

    def find(self, device, target, mark):
        with closing(self.database()) as database:
            row = database.execute('SELECT fingerprint,address,confirmed FROM issued WHERE device=? AND target=?',
                                   (device, target)).fetchone()
        now = int(self.clock())
        return row[1:] if row and row[0] == mark and now - RETENTION < row[2] <= now else None

    def save(self, device, target, mark, address):
        now = int(self.clock())
        with closing(self.database()) as database, database:
            database.execute('DELETE FROM issued WHERE confirmed<=?', (now - RETENTION,))
            database.execute('INSERT OR REPLACE INTO issued VALUES(?,?,?,?,?)', (device, target, mark, address, now))

    def forget(self, device, target):
        with closing(self.database()) as database, database:
            database.execute('DELETE FROM issued WHERE device=? AND target=?', (device, target))

    def quietly(self, action, *arguments):
        """This file only saves time, so a problem with it must never cost a device its configuration."""
        try:
            return action(*arguments)
        except (OSError, sqlite3.Error) as error:
            logging.getLogger(__name__).warning('configuration stage=saved_issue error=%s', type(error).__name__)

    def address(self, target, host, record, register, renew):
        """register(record) asks the VPN server; renew() repeats the access decision for a later confirmation."""
        mark = fingerprint(host, record)
        known = self.quietly(self.find, record['device'], target, mark)
        if known is None:
            address = register(record)
            self.quietly(self.save, record['device'], target, mark, address)
            return address
        address, confirmed = known
        if int(self.clock()) - confirmed >= CONFIRM_SECONDS:
            self.confirm(record['device'], target, host, register, renew)
        return address

    def confirm(self, device, target, host, register, renew):
        with self.lock:
            if (device, target) in self.pending or len(self.pending) >= MAX_PENDING:
                return
            self.pending.add((device, target))

        def work():
            try:
                with self.admission():
                    self.ask_again(device, target, host, register, renew)
            except OSError as error:  # Closed for a backup: nothing was asked, the saved issue stays.
                logging.getLogger(__name__).warning('configuration stage=confirmation error=%s', type(error).__name__)
            finally:
                with self.lock:
                    self.pending.discard((device, target))
        try:
            self.submit(work)
        except RuntimeError:  # The service is stopping.
            with self.lock:
                self.pending.discard((device, target))

    def ask_again(self, device, target, host, register, renew):
        started = time.monotonic()
        try:
            record = renew()
            self.quietly(self.save, device, target, fingerprint(host, record), register(record))
        except Exception as error:
            if not isinstance(error, Unreachable):
                self.quietly(self.forget, device, target)
            logging.getLogger(__name__).warning('configuration stage=confirmation error=%s duration_ms=%d',
                                                type(error).__name__, (time.monotonic() - started) * 1000)

    def close(self):
        """For a graceful stop: finishes the confirmations that already run and drops the waiting ones."""
        self.workers.shutdown(cancel_futures=True)
