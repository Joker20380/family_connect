"""Bounded, bracketed observation of pinned automatic oneshot collector pairs."""
from collections import deque
from contextlib import contextmanager
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import subprocess
import time
import uuid

from control.capture_native import require
from control.docker_cold import boot, publish
from control.publisher_deadline import bounded, remaining

COMMON = ('Id', 'LoadState', 'ActiveState', 'SubState', 'UnitFileState', 'FragmentPath',
          'DropInPaths', 'NeedDaemonReload')
SERVICE = COMMON + ('Type', 'InvocationID', 'ExecMainStartTimestampMonotonic',
    'ExecMainExitTimestampMonotonic', 'InactiveExitTimestampMonotonic', 'Result',
    'ExecMainCode', 'ExecMainStatus', 'MainPID', 'ControlPID', 'TriggeredBy')
TIMER = COMMON + ('Unit', 'LastTriggerUSecMonotonic', 'Result')
DEADLINE = 'APPLICATION_TIMER_OBSERVATION_DEADLINE'


def monotonic_usec(value):
    if value == '0':
        return '0'
    scales = {'us':1, 'µs':1, 'ms':1000, 's':1000000, 'min':60000000,
              'h':3600000000, 'd':86400000000, 'w':604800000000}
    total = Decimal(0)
    previous = float('inf')
    for part in value.split():
        match = re.fullmatch(r'(\d+(?:\.\d+)?)(us|µs|ms|s|min|h|d|w)', part)
        require(match is not None, 'APPLICATION_TIMER_TRIGGER_FORMAT')
        amount, unit = match.groups()
        require(scales[unit] < previous, 'APPLICATION_TIMER_TRIGGER_FORMAT')
        previous = scales[unit]
        total += Decimal(amount)*scales[unit]
    require(value and total == int(total), 'APPLICATION_TIMER_TRIGGER_FORMAT')
    return str(int(total))


def timer_unit(index):
    return ('[Timer]\nOnActiveSec='+('1' if index == 0 else '6')+
            '\nOnUnitActiveSec=20\nAccuracySec=1\n[Install]\nWantedBy=fc-installed-normal.target\n')


def diagnostic_note(errors):
    for line in errors[:131072].splitlines():
        if not line.startswith(b'APPLICATION_TIMER_DIAGNOSTIC '):
            continue
        try:
            value = json.loads(line.split(b' ', 1)[1])
            require(value['schema'] == 'fc-timer-observation-v1', 'APPLICATION_TIMER_DIAGNOSTIC_SCHEMA')
            events = []
            for event in value['events'][-8:]:
                require(re.fullmatch(r'[a-z.-]{1,80}', event['stage']) and
                        re.fullmatch(r'fc-[a-z0-9.-]{1,100}', event['unit']), 'APPLICATION_TIMER_DIAGNOSTIC_STAGE')
                vector = {name: item for name, item in event['vector'].items()
                          if name in SERVICE+TIMER and name not in ('FragmentPath', 'DropInPaths')}
                require(all(type(item) is str and re.fullmatch(r'[A-Za-z0-9_. -]{0,128}', item)
                            for item in vector.values()), 'APPLICATION_TIMER_DIAGNOSTIC_VECTOR')
                timing = {name:event[name] for name in ('started','ended','remaining')}
                require(all(type(item) in (int,float) and math.isfinite(item) and item >= 0
                            for item in timing.values()), 'APPLICATION_TIMER_DIAGNOSTIC_TIME')
                events.append(dict(stage=event['stage'],unit=event['unit'],vector=vector,**timing))
            return dict(schema=value['schema'],events=events)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
            return None
    return None


def state(unit, *, deadline):
    properties = TIMER if unit.endswith('.timer') else SERVICE
    with bounded(deadline, DEADLINE):
        try:
            result = subprocess.run(['systemctl', 'show', unit, '--property='+','.join(properties)],
                capture_output=True, timeout=remaining(deadline, 10, DEADLINE))
        except subprocess.TimeoutExpired as error:
            raise ValueError('APPLICATION_UNIT_IO_TIMEOUT') from error
        require(result.returncode == 0, 'APPLICATION_UNIT_READ_EXIT_'+str(result.returncode))
        require(len(result.stdout) <= 16384, 'APPLICATION_UNIT_READ_SIZE')
        rows = result.stdout.decode().splitlines()
        require(all('=' in row for row in rows), 'APPLICATION_UNIT_READ_FORMAT')
        value = dict(row.split('=', 1) for row in rows)
        require(set(value) == set(properties) and len(value) == len(rows), 'APPLICATION_UNIT_FIELDS')
        if unit.endswith('.timer'):
            value['LastTriggerUSecMonotonic'] = monotonic_usec(value['LastTriggerUSecMonotonic'])
        return value


class TimerObservation:
    def __init__(self, deadline, sources, *, expected_boot):
        require(type(deadline) in (int, float) and math.isfinite(deadline), 'APPLICATION_TIMER_DEADLINE')
        self.deadline, self.sources, self.boot = deadline, sources, expected_boot
        self.events = deque(maxlen=24)
        self.successes = {}

    def check(self):
        remaining(self.deadline, 1, DEADLINE)
        require(boot() == self.boot, 'APPLICATION_TIMER_BOOT_CHANGED')

    def vector(self, unit, stage):
        self.check()
        started = time.monotonic()
        value = state(unit, deadline=self.deadline)
        self.events.append(dict(stage=stage, unit=unit, started=started, ended=time.monotonic(),
            remaining=max(0, self.deadline-time.monotonic()), vector=value))
        require(value['Id'] == unit and value['LoadState'] == 'loaded', 'APPLICATION_UNIT_IDENTITY_LOAD')
        require(value['UnitFileState'] not in ('masked', 'masked-runtime', 'not-found', 'bad'),
                'APPLICATION_UNIT_MASKED')
        require(value['NeedDaemonReload'] == 'no' and not value['DropInPaths'], 'APPLICATION_UNIT_CONFIGURATION')
        path = Path(value['FragmentPath'])
        require(str(path) in self.sources, 'APPLICATION_UNIT_SOURCE_UNPINNED')
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
                'APPLICATION_UNIT_SOURCE_MODE')
        require(hashlib.sha256(path.read_bytes()).hexdigest() == self.sources[str(path)],
                'APPLICATION_UNIT_SOURCE_CHANGED')
        require(value['ActiveState'] != 'failed' and value['Result'] == 'success',
                'APPLICATION_COLLECTOR_TERMINAL_FAILURE')
        if unit.endswith('.timer'):
            require(value['UnitFileState'] == 'enabled', 'APPLICATION_TIMER_DISABLED')
            require(value['ActiveState'] == 'active' and value['SubState'] in ('waiting', 'running'),
                    'APPLICATION_TIMER_NOT_ACTIVE')
            require(value['Unit'] == unit[:-6]+'.service', 'APPLICATION_TIMER_SERVICE_BINDING')
        else:
            require(value['Type'] == 'oneshot' and unit[:-8]+'.timer' in value['TriggeredBy'].split(),
                    'APPLICATION_SERVICE_TIMER_BINDING')
            require(value['ExecMainStatus'] == '0' and value['ExecMainCode'] in ('0', '1'),
                    'APPLICATION_COLLECTOR_EXIT_FAILURE')
            require((value['ActiveState'], value['SubState']) in
                    (('inactive', 'dead'), ('activating', 'start'), ('activating', 'start-pre'),
                     ('activating', 'start-post'), ('deactivating', 'stop'), ('deactivating', 'stop-post')),
                    'APPLICATION_SERVICE_STATE')
        self.check()
        return value

    def pair(self, unit, previous, stage):
        first_service = self.vector(unit+'.service', stage)
        first_timer = self.vector(unit+'.timer', stage)
        service = self.vector(unit+'.service', stage)
        timer = self.vector(unit+'.timer', stage)
        if service != first_service or timer != first_timer:
            return None
        if (service['ActiveState'], service['SubState']) != ('inactive', 'dead') or timer['SubState'] != 'waiting':
            return None
        fields = ('ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic',
                  'InactiveExitTimestampMonotonic', 'MainPID', 'ControlPID')
        require(all(service[name].isdigit() for name in fields) and
                timer['LastTriggerUSecMonotonic'].isdigit() and str(previous).isdigit(),
                'APPLICATION_INVOCATION_TIMESTAMPS')
        start, exit_time, entered, main, control = (int(service[name]) for name in fields)
        trigger = int(timer['LastTriggerUSecMonotonic'])
        if start == 0 and not service['InvocationID']:
            return None
        require(re.fullmatch('[0-9a-f]{32}', service['InvocationID']) is not None and
                0 < start <= exit_time and 0 < entered <= exit_time and not main and not control and
                service['ExecMainCode'] == '1' and exit_time <= time.monotonic()*1000000,
                'APPLICATION_INVOCATION_COMPLETION')
        if not 0 < trigger <= min(start, entered):
            return None
        if start <= int(previous) or trigger <= int(previous):
            return None
        return dict(service=service, timer=timer)

    def observe(self, units, previous, *, stage, progress=None):
        require(set(units) == set(previous), 'APPLICATION_AUTOMATIC_PROGRESS_BINDING')
        completed = {}
        with bounded(self.deadline, DEADLINE):
            while True:
                self.check()
                for unit in units:
                    value = self.pair(unit, previous[unit], stage)
                    if value is not None:
                        if unit in completed:
                            old = completed[unit]['service']
                            new = value['service']
                            require(int(new['ExecMainStartTimestampMonotonic']) >= int(old['ExecMainStartTimestampMonotonic']) and
                                (new['ExecMainStartTimestampMonotonic'] != old['ExecMainStartTimestampMonotonic'] or
                                 new['InvocationID'] == old['InvocationID']), 'APPLICATION_INVOCATION_REGRESSED')
                        completed[unit] = value
                if len(completed) == len(units) and (progress is None or progress()):
                    self.check()
                    self.successes[stage] = completed
                    return completed
                time.sleep(remaining(self.deadline, .1, DEADLINE))

    @contextmanager
    def recorded(self, operation):
        error = None
        proof = Path(operation)/'installed-automatic-cycles.json'
        proof_hash = None
        with bounded(self.deadline, DEADLINE):
            if proof.exists():
                proof_hash = hashlib.sha256(proof.read_bytes()).hexdigest()
        try:
            yield self
        except BaseException as caught:
            error = caught
            raise
        finally:
            value = dict(schema='fc-timer-observation-v1', boot=self.boot, deadline=self.deadline,
                operation=Path(operation).name, automatic_proof_sha256=proof_hash,
                events=list(self.events), successes=self.successes,
                result='OBSERVED' if error is None else type(error).__name__+':'+str(error)[:160])
            try:
                with bounded(self.deadline, DEADLINE):
                    value['automatic_proof_sha256'] = None
                    if proof.exists():
                        value['automatic_proof_sha256'] = hashlib.sha256(proof.read_bytes()).hexdigest()
                    require(proof_hash is None or value['automatic_proof_sha256'] == proof_hash,
                            'APPLICATION_AUTOMATIC_PROOF_CHANGED')
                    publish(Path(operation)/('timer-observation-'+uuid.uuid4().hex+'.json'), value)
            except BaseException:
                if error is None:
                    raise
                error.add_note('APPLICATION_TIMER_DIAGNOSTIC '+json.dumps(value, separators=(',', ':')))
