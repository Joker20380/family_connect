"""Private offline ledger. Never performs or authorizes production effects."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import stat

from scripts import owner_week_adapter as adapter
from scripts import owner_week_production_contract as contract


class LedgerUncertain(RuntimeError):
    pass


def private(metadata, mode):
    contract.require(metadata.st_uid == os.geteuid() and metadata.st_gid == os.getegid() and stat.S_IMODE(metadata.st_mode) == mode,
                     'LEDGER_PRIVATE_OWNERSHIP')
    if mode == 0o600:
        contract.require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1, 'LEDGER_FILE_TYPE')


class DurableLedger:
    def __init__(self, root):
        self.root = Path(root).absolute()

    @contextmanager
    def locked(self):
        directory = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
        lock = None
        try:
            for part in self.root.parts[1:]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                os.close(directory)
                directory = child
            private(os.fstat(directory), 0o700)
            lock = os.open('.writer-lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            private(os.fstat(lock), 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield directory
        finally:
            if lock is not None:
                os.close(lock)
            os.close(directory)

    def name(self, operation):
        contract.require(type(operation) is str and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,100}', operation),
                         'LEDGER_OPERATION')
        return operation

    def write(self, directory, name, value):
        contract.require(name not in os.listdir(directory), 'LEDGER_EXCLUSIVE_NO_REPLAY')
        pending = name + '.pending'
        marker = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        descriptor = None
        try:
            os.fsync(marker)
            os.fsync(directory)
            descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            private(os.fstat(descriptor), 0o600)
            raw = contract.core.canonical(value)
            with os.fdopen(descriptor, 'wb', closefd=False) as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(descriptor)
            os.fsync(directory)
            os.unlink(pending, dir_fd=directory)
            os.fsync(directory)
        except BaseException as error:
            try:
                uncertain = os.open(name + '.uncertain', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                    0o600, dir_fd=directory)
                os.close(uncertain)
            except OSError:
                pass
            raise LedgerUncertain('UNKNOWN_NO_REPLAY:' + name) from error
        finally:
            os.close(marker)
            if descriptor is not None:
                os.close(descriptor)

    def read(self, directory, name):
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            private(os.fstat(descriptor), 0o600)
            with os.fdopen(descriptor, 'rb', closefd=False) as stream:
                raw = stream.read(1024 * 1024 + 1)
            contract.require(len(raw) <= 1024 * 1024, 'LEDGER_SIZE')
            value = json.loads(raw)
            contract.require(raw == contract.core.canonical(value), 'LEDGER_CANONICAL')
            return value
        finally:
            os.close(descriptor)

    def reserve_operation_id(self, operation, plan_sha256, admission_sha256):
        operation = self.name(operation)
        record = dict(schema='fc-owner-offline-ledger-v1', scope=contract.SCOPE, operation=operation,
            plan_sha256=contract.checksum(plan_sha256), admission_sha256=contract.checksum(admission_sha256))
        with self.locked() as directory:
            self.write(directory, operation + '.reservation.json', record)
        return record

    def inspect_locked(self, directory, operation):
        result = dict(operation=operation, reservation=None, intents=[], terminals=[], resolutions=[],
                      effective_terminals=[], unknown=[])
        names = sorted(name for name in os.listdir(directory) if name.startswith(operation + '.'))
        for name in names:
            try:
                value = self.read(directory, name)
                if name == operation + '.reservation.json':
                    result['reservation'] = value
                elif name.endswith('.intent.json'):
                    contract.require(value['stage'] in adapter.STAGES and
                        name == operation + f'.{adapter.STAGES.index(value["stage"]):02}.intent.json',
                        'LEDGER_INTENT_NAME')
                    result['intents'].append(value)
                elif name.endswith('.terminal.json'):
                    contract.require(value['stage'] in adapter.STAGES and
                        name == operation + f'.{adapter.STAGES.index(value["stage"]):02}.terminal.json',
                        'LEDGER_TERMINAL_NAME')
                    result['terminals'].append(value)
                elif re.fullmatch(re.escape(operation) + r'\.\d{2}\.resolution-\d{3}\.json', name):
                    contract.require(type(value['index']) is int and type(value['sequence']) is int and
                        name == operation + f'.{value["index"]:02}.resolution-{value["sequence"]:03}.json',
                        'LEDGER_RESOLUTION_NAME')
                    result['resolutions'].append(value)
                else:
                    result['unknown'].append(name)
            except (OSError, ValueError, KeyError, TypeError, contract.Rejected):
                result['unknown'].append(name)
        try:
            if result['reservation'] is not None:
                self.scope(result['reservation'], result['reservation'])
            for index, intent in enumerate(result['intents']):
                self.scope(intent, result['reservation'])
                contract.require(intent['stage'] == adapter.STAGES[index], 'LEDGER_STAGE')
            for index, terminal in enumerate(result['terminals']):
                self.scope(terminal, result['reservation'])
                intent = result['intents'][index]
                contract.require(terminal['stage'] == intent['stage'] and terminal['intent_sha256'] == contract.sha(intent) and
                    terminal['outcome'] in ('APPLIED', 'NOT_APPLIED', 'PARTIAL', 'UNKNOWN') and
                    (terminal['outcome'] != 'APPLIED' or terminal['independent_readback'] is True), 'LEDGER_CHAIN')
            result['effective_terminals'] = list(result['terminals'])
            chains = {}
            for record in result['resolutions']:
                self.scope(record, result['reservation'])
                index = record['index']
                contract.require(type(index) is int and 0 <= index < len(result['terminals']), 'LEDGER_RESOLUTION_INDEX')
                chain = chains.setdefault(index, [])
                intent = result['intents'][index]
                terminal = record['terminal']
                self.scope(terminal, result['reservation'])
                contract.require(record['sequence'] == len(chain) and
                    record['original_terminal_sha256'] == contract.sha(result['terminals'][index]) and
                    record['previous_resolution_sha256'] == (contract.sha(chain[-1]) if chain else None) and
                    record['terminal_sha256'] == contract.sha(terminal) and
                    record['evidence_sha256'] == contract.sha(record['evidence']) and
                    terminal['stage'] == intent['stage'] and terminal['intent_sha256'] == contract.sha(intent) and
                    terminal['outcome'] in ('APPLIED', 'NOT_APPLIED', 'PARTIAL', 'UNKNOWN') and
                    (terminal['outcome'] != 'APPLIED' or terminal['independent_readback'] is True), 'LEDGER_RESOLUTION_CHAIN')
                result['effective_terminals'][index] = terminal
                chain.append(record)
        except (KeyError, IndexError, TypeError, contract.Rejected):
            result['unknown'].append('INVALID_CHAIN')
        return result

    def inspect_operation(self, operation):
        operation = self.name(operation)
        with self.locked() as directory:
            return self.inspect_locked(directory, operation)

    def scope(self, record, reservation):
        contract.require(reservation is not None and reservation['scope'] == contract.SCOPE and
            reservation['schema'] == 'fc-owner-offline-ledger-v1' and
            all(record[key] == reservation[key] for key in ('operation', 'plan_sha256', 'admission_sha256')),
            'LEDGER_SCOPE')

    def persist_intent(self, intent):
        operation = self.name(intent['operation'])
        with self.locked() as directory:
            current = self.inspect_locked(directory, operation)
            self.scope(intent, current['reservation'])
            contract.require(not current['unknown'] and len(current['intents']) == len(current['terminals']) and
                all(terminal['outcome'] == 'APPLIED' for terminal in current['effective_terminals']), 'UNKNOWN_NO_REPLAY')
            index = len(current['intents'])
            contract.require(index < len(adapter.STAGES) and intent['stage'] == adapter.STAGES[index], 'LEDGER_STAGE_ORDER_NO_REPLAY')
            self.write(directory, operation + f'.{index:02}.intent.json', intent)
        return contract.sha(intent)

    def persist_terminal(self, terminal):
        operation = self.name(terminal['operation'])
        with self.locked() as directory:
            current = self.inspect_locked(directory, operation)
            self.scope(terminal, current['reservation'])
            contract.require(not current['unknown'] and len(current['intents']) == len(current['terminals']) + 1,
                             'UNKNOWN_NO_REPLAY')
            index = len(current['terminals'])
            intent = current['intents'][index]
            contract.require(terminal['stage'] == intent['stage'] and terminal['intent_sha256'] == contract.sha(intent) and
                terminal['outcome'] in ('APPLIED', 'NOT_APPLIED', 'PARTIAL', 'UNKNOWN') and
                (terminal['outcome'] != 'APPLIED' or terminal['independent_readback'] is True), 'LEDGER_TERMINAL')
            self.write(directory, operation + f'.{index:02}.terminal.json', terminal)

    def persist_resolution(self, terminal, evidence):
        operation = self.name(terminal['operation'])
        with self.locked() as directory:
            current = self.inspect_locked(directory, operation)
            self.scope(terminal, current['reservation'])
            contract.require(not current['unknown'] and current['terminals'] and
                len(current['intents']) == len(current['terminals']), 'LEDGER_RESOLUTION_PENDING')
            index = len(current['terminals']) - 1
            intent = current['intents'][index]
            contract.require(terminal['stage'] == intent['stage'] and
                terminal['intent_sha256'] == contract.sha(intent) and
                terminal['outcome'] in ('APPLIED', 'NOT_APPLIED', 'PARTIAL', 'UNKNOWN') and
                (terminal['outcome'] != 'APPLIED' or terminal['independent_readback'] is True), 'LEDGER_RESOLUTION_TERMINAL')
            chain = [entry for entry in current['resolutions'] if entry['index'] == index]
            contract.require(len(chain) < 1000, 'LEDGER_RESOLUTION_LIMIT')
            record = dict(operation=operation, plan_sha256=terminal['plan_sha256'],
                admission_sha256=terminal['admission_sha256'], index=index, sequence=len(chain),
                original_terminal_sha256=contract.sha(current['terminals'][index]),
                previous_resolution_sha256=contract.sha(chain[-1]) if chain else None,
                terminal=terminal, terminal_sha256=contract.sha(terminal), evidence=evidence,
                evidence_sha256=contract.sha(evidence))
            self.write(directory, operation + f'.{index:02}.resolution-{len(chain):03}.json', record)
        return record

    def load_pending(self, operation):
        current = self.inspect_operation(operation)
        if current['unknown']:
            raise LedgerUncertain('UNKNOWN_NO_REPLAY:UNREADABLE_PENDING')
        finished = {terminal['stage'] for terminal in current['effective_terminals'] if terminal['outcome'] == 'APPLIED'}
        return [intent for intent in current['intents'] if intent['stage'] not in finished]

    def classify_recovery(self, operation):
        current = self.inspect_operation(operation)
        uncertain = (not current['reservation'] or current['unknown'] or
            len(current['intents']) != len(current['terminals']) or
            any(terminal['outcome'] != 'APPLIED' for terminal in current['effective_terminals']))
        return dict(state='RECONCILIATION_REQUIRED' if uncertain else 'READBACK_ONLY',
                    automatic_replay=False, destructive_cleanup=False)
