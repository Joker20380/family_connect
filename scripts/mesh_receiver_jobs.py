"""Finite read-only systemd job witness; engine effects require a separate readback."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import time

from scripts.mesh_http_retirement import Budget, digest, read, require, save

DESTINATION = b'org.freedesktop.systemd1'
OBJECT = b'/org/freedesktop/systemd1'
INTERFACE = b'org.freedesktop.systemd1.Manager'


class Jobs:
    def __init__(self, budget, units, record):
        self.budget, self.units, self.record = budget, units, record
        self.bus, self.slot = ctypes.c_void_p(), ctypes.c_void_p()
        self.pending, self.completed, self.error = {}, {}, None
        self.library = ctypes.CDLL('libsystemd.so.0')
        library = self.library
        library.sd_bus_message_get_member.restype = ctypes.c_char_p
        library.sd_bus_message_get_member.argtypes = [ctypes.c_void_p]
        library.sd_bus_message_read.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        library.sd_bus_message_enter_container.argtypes = [ctypes.c_void_p, ctypes.c_char, ctypes.c_char_p]
        library.sd_bus_message_exit_container.argtypes = [ctypes.c_void_p]
        library.sd_bus_message_unref.argtypes = [ctypes.c_void_p]
        library.sd_bus_set_method_call_timeout.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        library.sd_bus_wait.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        library.sd_bus_process.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        library.sd_bus_unref.argtypes = [ctypes.c_void_p]
        library.sd_bus_slot_unref.argtypes = [ctypes.c_void_p]
        self.callback = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                        ctypes.c_void_p)(self.message)

    def checked(self, result):
        require(result >= 0, 'SYSTEMD_JOB_BUS_' + str(-result))
        if self.error is not None:
            raise self.error
        self.budget.remaining()
        return result

    def call(self, member):
        self.library.sd_bus_set_method_call_timeout(self.bus,
            int(min(5, self.budget.remaining())*1_000_000))
        reply = ctypes.c_void_p()
        self.checked(self.library.sd_bus_call_method(self.bus, DESTINATION, OBJECT, INTERFACE,
                     member, None, ctypes.byref(reply), b''))
        return reply

    def __enter__(self):
        try:
            self.checked(self.library.sd_bus_open_system(ctypes.byref(self.bus)))
            self.checked(self.library.sd_bus_match_signal(self.bus, ctypes.byref(self.slot),
                DESTINATION, OBJECT, INTERFACE, None, self.callback, None))
            reply = self.call(b'Subscribe')
            self.library.sd_bus_message_unref(reply)
            self.snapshot()
            self.pump()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def message(self, message, userdata, error):
        try:
            member = self.library.sd_bus_message_get_member(message)
            if member not in (b'JobNew', b'JobRemoved'):
                return 0
            number, path, unit, result = ctypes.c_uint(), ctypes.c_char_p(), ctypes.c_char_p(), ctypes.c_char_p()
            values = [ctypes.byref(number), ctypes.byref(path), ctypes.byref(unit)]
            if member == b'JobRemoved':
                values.append(ctypes.byref(result))
            self.checked(self.library.sd_bus_message_read(message,
                b'uoss' if member == b'JobRemoved' else b'uos', *values))
            if unit.value.decode() in self.units:
                self.event(member.decode(), number.value, unit.value.decode(),
                           result.value.decode() if result.value else None)
            return 0
        except Exception as failure:
            self.error = failure
            return 0

    def event(self, member, number, unit, result=None):
        require(number > 0 and unit in self.units, 'SYSTEMD_JOB_IDENTITY')
        if member == 'JobRemoved':
            require(number not in self.completed, 'DUPLICATE_JOB_TERMINAL')
            require(number not in self.pending or self.pending[number] == unit, 'JOB_UNIT_CHANGED')
            self.pending.pop(number, None)
            self.completed[number] = dict(unit=unit, result=result)
        else:
            require(number not in self.completed and
                    (number not in self.pending or self.pending[number] == unit), 'JOB_ID_REUSED')
            self.pending[number] = unit
        self.record(dict(event=member, job=number, unit=unit, result=result, at=time.time()))

    def snapshot(self):
        reply = self.call(b'ListJobs')
        active = {}
        try:
            self.checked(self.library.sd_bus_message_enter_container(reply, b'a', b'(usssoo)'))
            while self.checked(self.library.sd_bus_message_enter_container(reply, b'r', b'usssoo')):
                number = ctypes.c_uint()
                strings = [ctypes.c_char_p() for _ in range(5)]
                self.checked(self.library.sd_bus_message_read(reply, b'usssoo', ctypes.byref(number),
                                                              *(ctypes.byref(value) for value in strings)))
                unit = strings[0].value.decode()
                if unit in self.units:
                    active[number.value] = unit
                    if number.value not in self.pending:
                        self.event('ListJobs', number.value, unit)
                self.checked(self.library.sd_bus_message_exit_container(reply))
            self.checked(self.library.sd_bus_message_exit_container(reply))
        finally:
            self.library.sd_bus_message_unref(reply)
        self.record(dict(event='Snapshot', active=active, at=time.time()))
        return active

    def pump(self):
        while self.checked(self.library.sd_bus_process(self.bus, None)):
            pass

    def wait(self):
        self.checked(self.library.sd_bus_wait(self.bus, int(min(.05, self.budget.remaining())*1_000_000)))
        self.pump()

    def __exit__(self, kind, value, traceback):
        if self.slot:
            self.library.sd_bus_slot_unref(self.slot)
        if self.bus:
            self.library.sd_bus_unref(self.bus)


def watch(root, operation, manifest, units, expires_at):
    require(os.geteuid() == 0 and re.fullmatch('[a-z0-9-]{8,100}', operation) and
            re.fullmatch('[a-f0-9]{64}', manifest), 'JOB_WITNESS_BINDING')
    require(len(units) == len(set(units)) and 0 < len(units) <= 2 and all(
        unit in ('family-connect-friends-awg.service', 'family-connect-friends-tcp.service') or
        re.fullmatch(r'fc-mesh-downstream-[a-z0-9-]+\.service', unit) for unit in units), 'JOB_UNIT_SCOPE')
    require(0 < expires_at-time.time() <= 600, 'JOB_WITNESS_DEADLINE')
    budget = Budget(expires_at)
    root.mkdir(mode=0o700)
    with (root/'events.jsonl').open('xb') as output:
        os.chmod(root/'events.jsonl', 0o600)
        def record(value):
            output.write(json.dumps(value, sort_keys=True).encode()+b'\n')
            output.flush(); os.fsync(output.fileno())
        try:
            with Jobs(budget, units, record) as jobs:
                save(root/'ready.json', dict(schema=1, operation=operation, manifest_sha256=manifest,
                    source_sha256=digest(Path(__file__).read_bytes()), units=units, pid=os.getpid(),
                    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), expires_at=expires_at,
                    observed_at=time.time()))
                while True:
                    jobs.wait()
                    if (root/'seal-request.json').exists():
                        request = json.loads(read(root/'seal-request.json'))
                        require(request == dict(operation=operation, manifest_sha256=manifest), 'JOB_SEAL_BINDING')
                        active = jobs.snapshot()
                        jobs.pump()
                        if not active and not jobs.pending:
                            budget.remaining()
                            result = dict(schema='fc-mesh-systemd-jobs-v1', operation=operation,
                                manifest_sha256=manifest, source_sha256=digest(Path(__file__).read_bytes()),
                                result='OBSERVED_JOBS_DRAINED', units=units, outcomes=jobs.completed,
                                events_sha256=digest(read(root/'events.jsonl')), observed_at=time.time(),
                                expires_at=expires_at, engine_effects='NOT_ATTESTED', activation_permitted=False)
                            save(root/'terminal.json', result)
                            budget.remaining()
                            return result
        except Exception as error:
            save(root/'refused.json', dict(result='REFUSED', reason=str(error), at=time.time(),
                                          activation_permitted=False))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--operation', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--unit', action='append', required=True)
    parser.add_argument('--expires-at', type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(watch(args.root, args.operation, args.manifest_sha256, args.unit, args.expires_at), sort_keys=True))


if __name__ == '__main__':
    main()
