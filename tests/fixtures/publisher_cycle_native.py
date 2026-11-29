"""Faults in the single synthetic publisher process, never a production path."""
import copy
import errno
import json
import os
from pathlib import Path

from application_readback import independent_cycle
from control import publisher_cycle
from control.publisher_lifecycle import digest
from run_docker_authz import wait


def qualify(engine, socket, binding, case, row, responses):
    data = case / 'data'
    assert case.name == 'case-0' and data.is_dir()
    marker = Path('/proc') / str(row['State']['Pid']) / 'root/tmp/publisher-cycle'
    (data / 'pause').touch()
    wait(lambda: (data / 'paused').exists())
    results = []
    def readers(expected):
        for name, read in (
            ('adapter', lambda: publisher_cycle.CycleReader(engine, binding, case, seconds=.2)(row)),
            ('independent', lambda: independent_cycle(socket, binding, case, row, responses, seconds=.2))):
            try:
                read()
            except (ValueError, AssertionError) as error:
                assert expected in str(error), (expected, str(error))
                results.append(dict(reader=name, expected=expected, actual=str(error)))
            else:
                raise AssertionError('NATIVE_CYCLE_FALSE_PASS_' + expected)
    try:
        readers('NOT_ADVANCING_DEADLINE')
        marker.unlink()
        readers('MISSING_DEADLINE')
        marker.write_bytes(b'')
        readers('WRITE_WINDOW_DEADLINE')
        marker.write_bytes(b'malformed\n')
        readers('FORMAT')
        marker.write_bytes(b'1' * 33)
        readers('FILE_SIZE')
        marker.unlink()
        marker.symlink_to('/etc/passwd')
        readers('SYMLINK')
        marker.unlink()
        os.mkfifo(marker)
        readers('FILE_TYPE')
        marker.unlink()
        for field in ('operation', 'runtime'):
            incorrect = copy.deepcopy(binding)
            incorrect[field] = 'wrong'
            incorrect['binding'] = digest({key: value for key, value in incorrect.items() if key != 'binding'})
            try:
                publisher_cycle.CycleReader(engine, incorrect, case, seconds=.2)(row)
            except ValueError as error:
                assert str(error) == 'PUBLISHER_CYCLE_BINDING'
                results.append(dict(reader='adapter', fault=field, actual=str(error)))
            else:
                raise AssertionError('NATIVE_BINDING_FALSE_PASS')
        opened = publisher_cycle.os.pidfd_open
        def refused(*args):
            raise PermissionError(errno.EACCES, 'synthetic permission fault')
        try:
            publisher_cycle.os.pidfd_open = refused
            readers('PERMISSION')
        finally:
            publisher_cycle.os.pidfd_open = opened
    finally:
        if marker.is_symlink() or marker.exists():
            marker.unlink()
        (data / 'pause').unlink()
    wait(lambda: not (data / 'paused').exists())
    assert publisher_cycle.CycleReader(engine, binding, case)(row)
    assert independent_cycle(socket, binding, case, row, responses)
    (case / 'cycle-faults.json').write_text(json.dumps(results, indent=2))
    return results
