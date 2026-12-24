#!/usr/bin/env python3
"""Return AWG, TCP and their access watcher to work after a failure.

When the watcher fails it stops both engines, and systemd does not start units that
were stopped through BindsTo. This script is the missing step. It runs from
family-connect-transport-recovery.timer, separately from the watcher.

Access is still checked before any traffic: the three units start in one transaction,
both engines are ordered after the watcher, and the watcher reports ready only after it
has applied the saved access decisions. A node without that order is left untouched.
Nothing here changes a unit, a timeout, a profile or an access decision.

An operator keeps the script idle with /run/family-connect-transport-recovery.hold.
A masked unit or a watcher stopped with `systemctl stop` is also left alone.
So is the Russian gateway: its AWG and TCP stay stopped by the owner's decision.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

WATCH = 'family-connect-paid-watch.service'
ENGINES = ('family-connect-friends-awg.service', 'family-connect-friends-tcp.service')
UNITS = (WATCH, *ENGINES)
PROPERTIES = ('LoadState', 'ActiveState', 'SubState', 'Result', 'Type', 'Job', 'After', 'BindsTo')

GATEWAY = Path('/opt/apps/family_connect/friends-awg/awg-gateway.py')
# Names the node. AWG and TCP are started again only on these ones.
ENFORCEMENT = GATEWAY.with_name('transport-enforcement.json')
NODES = ('nl-amsterdam-1', 'nl-amsterdam-2')
# Left by the watcher after a failure; the gateway itself validates and removes them.
LATCHES = ('application-failed', 'application-incomplete')
NOTIFIER = Path('/opt/apps/family_connect/monitoring/notify.py')
STATE = Path('/var/lib/family-connect-transport-recovery/state.json')

ATTEMPTS = 3
WINDOW_SECONDS = 600
CONFIRM_SECONDS = 3
STOP_SECONDS = 30  # a unit whose process survives SIGKILL needs four times TimeoutStopSec=5
START_SECONDS = 50
READ_SECONDS = 2
STABLE_READS = 3


def execute(arguments, *, timeout=10, input=None):
    return subprocess.run(arguments, input=input, check=True, capture_output=True, timeout=timeout).stdout.decode()


def report(**value):
    print(json.dumps(dict(transport_recovery=value), sort_keys=True), flush=True)


def reason(error):
    """A short cause for the journal, without command output."""
    if isinstance(error, subprocess.TimeoutExpired):
        return 'timeout'
    if isinstance(error, subprocess.CalledProcessError):
        return 'exit-' + str(error.returncode)
    return type(error).__name__


def node_name(path):
    try:
        return json.loads(path.read_text())['node']
    except (OSError, ValueError, KeyError, TypeError):
        return None


def decide(units, node):
    """Name the situation. Only 'down' allows a restart."""
    watch = units[WATCH]
    if node not in NODES:
        return 'excluded-node'
    if any(unit['LoadState'] != 'loaded' for unit in units.values()):
        return 'not-managed'
    if watch['Type'] != 'notify' or any(
            WATCH not in units[engine][name].split() for engine in ENGINES for name in ('After', 'BindsTo')):
        return 'unsafe-order'
    if any(unit['Job'] not in ('', '0') for unit in units.values()):
        return 'changing'
    if all(unit['ActiveState'] == 'active' for unit in units.values()):
        return 'healthy'
    if watch['ActiveState'] == 'inactive' and watch['Result'] == 'success':
        return 'stopped-by-operator'
    return 'down'


class Recovery:
    def __init__(self, *, run=execute, clock=time.time, monotonic=time.monotonic, sleep=time.sleep,
                 state=STATE, gateway=GATEWAY, notifier=NOTIFIER, enforcement=ENFORCEMENT):
        self.run, self.clock, self.monotonic, self.sleep = run, clock, monotonic, sleep
        self.state, self.gateway, self.notifier, self.enforcement = state, gateway, notifier, enforcement

    def verdict(self, units):
        return decide(units, node_name(self.enforcement))

    def units(self):
        found = {}
        for unit in UNITS:
            raw = self.run(['systemctl', 'show', unit, '--property=' + ','.join(PROPERTIES)])
            values = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
            found[unit] = {name: values.get(name, '') for name in PROPERTIES}
        return found

    def observe(self):
        """A second look rejects short transitions, such as a planned TCP restart."""
        units = self.units()
        if self.verdict(units) == 'down':
            self.sleep(CONFIRM_SECONDS)
            units = self.units()
        return self.verdict(units), units

    def load(self):
        empty = dict(attempts=[], alerted=False, unfinished=False, cause='unknown')
        try:
            value = json.loads(self.state.read_text())
            if (set(value) != set(empty) or any(type(value[name]) is not type(empty[name]) for name in empty)
                    or any(type(item) not in (int, float) for item in value['attempts'])):
                raise ValueError()
            return value
        except (OSError, ValueError, TypeError):
            return empty

    def save(self, value):
        pending = self.state.with_suffix('.pending')
        pending.write_text(json.dumps(value))
        os.replace(pending, self.state)

    def notify(self, title, text):
        """True when the message left this node; otherwise the next run tries again."""
        if not self.notifier.is_file():
            report(event='alert-not-configured')
            return True
        try:
            self.run([sys.executable, '-I', str(self.notifier)], timeout=30,
                     input=json.dumps(dict(title=title, text=text)).encode())
            return True
        except (OSError, subprocess.SubprocessError) as error:
            report(event='alert-failed', error=reason(error))
            return False

    def restart(self):
        """One coordinated restart; returns None or the step that failed."""
        steps = [('stop', ['systemctl', 'stop', *reversed(UNITS)], STOP_SECONDS),
                 # Clears the start limit. systemd refuses it for a stopped unit that it has already unloaded.
                 ('reset', ['systemctl', 'reset-failed', *UNITS], 10)]
        if any(os.path.lexists(self.gateway.parent / name) for name in LATCHES):
            steps.append(('recover', [sys.executable, str(self.gateway), 'paid-recover'], 30))
        steps.append(('start', ['systemctl', 'start', *UNITS], START_SECONDS))
        for name, arguments, timeout in steps:
            try:
                self.run(arguments, timeout=timeout)
            except (OSError, subprocess.SubprocessError) as error:
                if name != 'reset':
                    return name + ':' + reason(error)
        for attempt in range(STABLE_READS):
            self.sleep(READ_SECONDS)
            if self.verdict(self.units()) not in ('healthy', 'changing'):
                return 'unstable'
        return None if self.verdict(self.units()) == 'healthy' else 'unstable'

    def step(self):
        verdict, units = self.observe()
        state, now = self.load(), self.clock()
        recent = [item for item in state['attempts'] if now - WINDOW_SECONDS < item <= now]
        if verdict == 'stopped-by-operator' and state['unfinished']:
            verdict = 'down'  # that was the stop of our own attempt, which then did not succeed
        if verdict == 'healthy':
            if state['unfinished']:
                state['unfinished'] = False
                self.save(state)
            # Close the incident only after a quiet window, so that flapping sends one alert.
            if state['attempts'] and not recent:
                if state['alerted'] and not self.notify('VPN: AWG и TCP снова работают',
                        socket.gethostname() + ': службы работают без сбоев 10 минут.'):
                    return 0
                self.save(dict(attempts=[], alerted=False, unfinished=False, cause='unknown'))
            return 0
        if verdict != 'down':
            report(event='skipped', verdict=verdict)
            return 0
        if units[WATCH]['Result'] not in ('', 'success'):
            state['cause'] = units[WATCH]['Result']
        if len(recent) >= ATTEMPTS:
            report(event='limit', attempts=len(recent), cause=state['cause'])
            if not state['alerted'] and self.notify('VPN: AWG и TCP не восстановились',
                    socket.gethostname() + ': 3 попытки за 10 минут не помогли, причина '
                    + ('не установлена' if state['cause'] == 'unknown' else state['cause']) + '. Нужна проверка сервера.'):
                state['alerted'] = True
                self.save(state)
            return 1
        # Recorded before the restart: an interrupted attempt still counts.
        state.update(attempts=[*recent, now], unfinished=True)
        self.save(state)
        started = self.monotonic()
        failure = self.restart()
        if failure is None:
            state['unfinished'] = False
            self.save(state)
        report(event='restarted' if failure is None else 'restart-failed', attempt=len(recent) + 1,
               cause=state['cause'], failure=failure, seconds=round(self.monotonic() - started, 1))
        return 0 if failure is None else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true', help='print what the script sees and change nothing')
    options = parser.parse_args()
    recovery = Recovery()
    if options.check:
        units = recovery.units()
        print(json.dumps(dict(verdict=recovery.verdict(units), units=units), indent=1, sort_keys=True))
        return 0
    if os.geteuid() != 0:
        raise SystemExit('Root is required')
    os.umask(0o077)
    return recovery.step()


if __name__ == '__main__':
    sys.exit(main())
