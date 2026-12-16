"""Unwired review candidate, not an installer, admission, or acceptance resolver.

Expected scope, digests and lifetime witness must come from a trusted independent
collector. Hashes alone do not authenticate that collector. Production integration
requires a separately reviewed protocol and cannot reuse this review verdict.
"""

import hashlib
import json
import re


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def require(condition, reason):
    if not condition:
        raise RuntimeError('REVIEW_REFUSED:' + reason)


def command_record(observation):
    basic = observation['typed_start']
    extended = observation['typed_extended']
    require(basic['type'] == 'a(sasbttttuii)' and extended['type'] == 'a(sasasttttuii)', 'DBUS_TYPES')
    require(len(basic['data']) == len(extended['data']) == 1, 'COMMAND_COUNT')
    legacy, record = basic['data'][0], extended['data'][0]
    require(len(legacy) == len(record) == 10, 'COMMAND_FIELDS')
    require(type(record[0]) is str and record[0].startswith('/') and type(record[1]) is list
            and bool(record[1]) and all(type(value) is str for value in record[1]), 'COMMAND_ARGUMENTS')
    require(type(record[2]) is list and all(type(value) is str for value in record[2])
            and len(record[2]) == len(set(record[2])), 'COMMAND_FLAGS')
    require(type(legacy[2]) is bool and legacy[:2] == record[:2] and legacy[3:] == record[3:]
            and legacy[2] == ('ignore-failure' in record[2]), 'DBUS_CONTRADICTION')
    require(all(type(value) is int and value >= 0 for value in record[3:]), 'RUNTIME_TYPES')
    require(observation['typed_confirm'] == extended, 'DBUS_CHANGED_DURING_READ')
    return dict(executable=record[0], argv=record[1], flags=record[2]), record[3:]


def review_invariance(expected, before, after, *, observed_digests, lifetime, now):
    try:
        return _review(expected, before, after, observed_digests, lifetime, now)
    except (KeyError, TypeError, ValueError, IndexError) as error:
        raise RuntimeError('REVIEW_REFUSED:INCOMPLETE_OR_MALFORMED_EVIDENCE') from error


def _review(expected, before, after, observed_digests, lifetime, now):
    require(expected['scope'] == 'SOURCE_REVIEW_ONLY', 'NOT_PRODUCTION_ADMISSION')
    scope = expected['binding']
    require(type(scope['operation']) is str and bool(scope['operation']) and
            re.fullmatch('[a-f0-9]{64}', scope['plan_sha256']) and
            re.fullmatch('[a-f0-9]{64}', scope['config_sha256']) and
            type(scope['expires_at']) is int and now < scope['expires_at'], 'SCOPE_OR_EXPIRY')
    require(before['binding'] == after['binding'] == scope, 'OPERATION_PLAN_TARGET')
    require(observed_digests == [digest(before), digest(after)], 'READBACK_DIGEST')
    require(lifetime['pidfd_held_continuously'] is True and lifetime['readable'] is False and
            lifetime['pid'] == before['observation']['process']['pid'], 'PROCESS_LIFETIME')
    observations = [before['observation'], after['observation']]
    first, last = observations
    require(first['reader_pid'] == last['reader_pid'] == lifetime['reader_pid'] and
            first['boot_id'] == last['boot_id'] == lifetime['boot_id'], 'OBSERVER_IDENTITY')
    require(lifetime['start_ns'] <= first['started_monotonic_ns'] < first['finished_monotonic_ns'] <=
            last['started_monotonic_ns'] < last['finished_monotonic_ns'] <= lifetime['end_ns'], 'CAUSAL_ORDER')
    stable = ('Id', 'LoadState', 'ActiveState', 'SubState', 'Type', 'Transient', 'FragmentPath',
              'DropInPaths', 'MainPID', 'InvocationID', 'ControlGroup', 'ExecMainStartTimestampMonotonic')
    identity = ('pid', 'starttime', 'argv', 'cgroup', 'executable', 'executable_sha256', 'uid')
    runtime = []
    for envelope in (before, after):
        value = envelope['observation']
        require(0 <= now - value['observed_at'] <= 5, 'STALE_OBSERVATION')
        require(value['pidfd_alive_before'] is True and value['pidfd_alive_after'] is True, 'PROCESS_EXITED')
        unit, process = value['unit'], value['process']
        require(value['unit_confirm'] == unit and value['raw_confirm'] == value['raw'] and
                'ExecStart=' + unit['ExecStart'] in value['raw'].splitlines(), 'RAW_READBACK_CHANGED')
        require(all(unit[key] == expected['unit'][key] for key in stable) and
                unit['Id'] == scope['target'] and unit['LoadState'] == 'loaded' and
                unit['ActiveState'] == 'active' and unit['SubState'] == 'running' and
                unit['Type'] == 'exec' and unit['NeedDaemonReload'] == 'no' and
                bool(unit['InvocationID']), 'UNIT_OR_INVOCATION_CHANGED')
        require(type(process['pid']) is int and process['pid'] > 0 and unit['MainPID'] == str(process['pid'])
                and process['starttime'].isdecimal() and int(process['starttime']) > 0 and
                all(process[key] == expected['process'][key] for key in identity), 'PROCESS_IDENTITY_CHANGED')
        require(process['cgroup'].splitlines() == ['0::' + unit['ControlGroup']], 'CGROUP_CONTRADICTION')
        require(value['files'] == expected['files'] and set(value['files']) == {'source', 'config', 'unit'} and
                value['files']['config']['sha256'] == scope['config_sha256'] and
                value['files']['unit']['path'] == unit['FragmentPath'], 'SOURCE_CONFIG_UNIT_CHANGED')
        effective, accounting = command_record(value)
        require(effective == expected['command'] and process['argv'] == effective['argv'], 'EFFECTIVE_COMMAND_CHANGED')
        require(all(value['files'][key]['path'] in effective['argv'] for key in ('source', 'config')),
                'COMMAND_FILE_BINDING')
        require(accounting == [0] * 7 or
                (accounting[0] > 0 and accounting[1] == int(unit['ExecMainStartTimestampMonotonic']) and
                 accounting[2:4] == [0, 0] and accounting[4] == process['pid'] and accounting[5:] == [0, 0]),
                'CONTRADICTORY_RUNTIME_ACCOUNTING')
        runtime.append(accounting)
    require(runtime[1] == runtime[0] or runtime[1] == [0] * 7, 'UNEXPLAINED_ACCOUNTING_TRANSITION')
    return dict(verdict='REVIEW_ONLY_OWNER_INVARIANT', runtime_accounting_reset=runtime[0] != runtime[1],
                full_r2_acceptance=False, production_admission=False)
