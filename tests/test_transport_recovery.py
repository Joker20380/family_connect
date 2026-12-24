import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/'deploy/friends/recovery'
spec = importlib.util.spec_from_file_location('transport_recovery', FOLDER/'transport-recovery.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
AWG, TCP = module.ENGINES


class Node:
    """systemd as this script sees it: three units, one start transaction."""

    def __init__(self, tmp_path):
        self.now, self.calls, self.messages = 1000000.0, [], []
        self.starts_work, self.notifier_works = True, True
        order = module.WATCH + ' network-online.target'
        self.units = {module.WATCH: self.unit(Type='notify'), AWG: self.unit(After=order, BindsTo=module.WATCH),
                      TCP: self.unit(After=order, BindsTo=module.WATCH)}
        self.gateway = tmp_path/'friends-awg/awg-gateway.py'
        self.gateway.parent.mkdir()
        self.enforcement = tmp_path/'transport-enforcement.json'
        self.enforcement.write_text('{"node": "nl-amsterdam-1"}')
        self.notifier = tmp_path/'notify.py'
        self.notifier.write_text('')
        self.state = tmp_path/'state.json'
        self.recovery = module.Recovery(run=self.run, clock=lambda: self.now, monotonic=lambda: self.now,
            sleep=self.sleep, state=self.state, gateway=self.gateway, notifier=self.notifier,
            enforcement=self.enforcement)

    @staticmethod
    def unit(**values):
        return dict(dict(LoadState='loaded', ActiveState='active', SubState='running', Result='success',
                         Type='simple', Job='', After='network-online.target', BindsTo=''), **values)

    def set(self, state, *units, **values):
        for name in units or module.UNITS:
            self.units[name].update(ActiveState=state, **values)

    def watcher_failed(self, result='watchdog'):
        self.set('inactive', AWG, TCP)
        self.set('failed', module.WATCH, Result=result)

    def sleep(self, seconds):
        self.now += seconds

    def run(self, arguments, *, timeout=10, input=None):
        if arguments[:2] == ['systemctl', 'show']:
            return ''.join(name + '=' + value + '\n' for name, value in self.units[arguments[2]].items())
        if arguments[2:] == [str(self.notifier)]:
            if not self.notifier_works:
                raise subprocess.CalledProcessError(1, arguments)
            self.messages.append(json.loads(input))
            return ''
        self.calls.append(arguments[1] if arguments[0] == 'systemctl' else arguments[-1])
        if arguments[1:2] == ['stop']:
            self.set('inactive', Result='success')
        if arguments[1:2] == ['start']:
            assert arguments[2:] == list(module.UNITS)
            if not self.starts_work:
                self.watcher_failed('exit-code')
                raise subprocess.CalledProcessError(1, arguments)
            self.set('active', Result='success')
        return ''


@pytest.fixture
def node(tmp_path):
    return Node(tmp_path)


def test_healthy_node_is_never_touched(node):
    assert node.recovery.step() == 0
    assert node.calls == [] and not node.state.exists()


@pytest.mark.parametrize('result', ['watchdog', 'exit-code', 'oom-kill', 'timeout'])
def test_failed_watcher_brings_all_three_units_back_in_one_transaction(node, result):
    node.watcher_failed(result)
    began = node.now
    assert node.recovery.step() == 0
    assert node.calls == ['stop', 'reset-failed', 'start']
    assert all(unit['ActiveState'] == 'active' for unit in node.units.values())
    assert node.now - began <= 60


def test_unloaded_unit_without_a_failed_state_does_not_stop_the_recovery(node):
    node.watcher_failed()
    original = node.recovery.run

    def run(arguments, **options):
        result = original(arguments, **options)
        if arguments[1] == 'reset-failed':
            raise subprocess.CalledProcessError(1, arguments)  # "Unit ... not loaded" on a real systemd 255
        return result

    node.recovery.run = run
    assert node.recovery.step() == 0
    assert node.calls == ['stop', 'reset-failed', 'start']


def test_old_watcher_that_restarts_forever_without_engines_is_recovered(node):
    node.set('inactive', AWG, TCP)
    node.set('activating', module.WATCH, SubState='auto-restart', Result='exit-code')
    assert node.recovery.step() == 0
    assert node.calls == ['stop', 'reset-failed', 'start']


def test_latch_is_cleared_only_by_the_gateway_itself(node):
    (node.gateway.parent/'application-failed').mkdir()
    node.watcher_failed()
    assert node.recovery.step() == 0
    assert node.calls == ['stop', 'reset-failed', 'paid-recover', 'start']
    assert (node.gateway.parent/'application-failed').exists()  # removed by paid-recover, never by this script


@pytest.mark.parametrize('restarted, cause', [(False, 'watchdog'), (True, 'не установлена')])
def test_failed_state_check_never_starts_engines(node, restarted, cause):
    (node.gateway.parent/'application-incomplete').mkdir()
    node.watcher_failed()
    if restarted:  # systemd has already replaced the watcher, so its result is gone
        node.set('active', module.WATCH, Result='success')
    original = node.recovery.run

    def run(arguments, **options):
        if arguments[-1] == 'paid-recover':
            raise subprocess.CalledProcessError(1, arguments)
        return original(arguments, **options)

    node.recovery.run = run
    assert node.recovery.step() == 1
    # Our own stop left clean units behind. It must not look like an operator's stop.
    assert node.units[module.WATCH]['ActiveState'] == 'inactive' and node.units[module.WATCH]['Result'] == 'success'
    for later in range(4):
        node.sleep(10)
        assert node.recovery.step() == 1
    assert 'start' not in node.calls and node.calls.count('stop') == 3
    assert len(node.messages) == 1 and 'причина ' + cause + '.' in node.messages[0]['text']


def test_operator_stop_after_a_successful_recovery_is_respected(node):
    node.watcher_failed()
    assert node.recovery.step() == 0
    node.set('inactive', *module.UNITS)
    calls = len(node.calls)
    node.sleep(10)
    assert node.recovery.step() == 0 and len(node.calls) == calls


def test_late_success_of_an_interrupted_attempt_closes_it(node):
    node.watcher_failed()
    node.recovery.restart = lambda: 'start:timeout'
    assert node.recovery.step() == 1 and json.loads(node.state.read_text())['unfinished'] is True
    node.set('active', Result='success')
    assert node.recovery.step() == 0 and json.loads(node.state.read_text())['unfinished'] is False


@pytest.mark.parametrize('prepare', [
    lambda node: node.set('inactive', *module.UNITS),                                    # systemctl stop
    lambda node: node.set('inactive', TCP, LoadState='masked'),
    lambda node: node.set('inactive', *module.UNITS, LoadState='not-found'),
    lambda node: node.set('inactive', AWG, TCP, Job='411'),                              # a normal start is under way
    lambda node: (node.watcher_failed(), node.units[AWG].update(After='network-online.target')),
    lambda node: (node.watcher_failed(), node.units[TCP].update(BindsTo='')),
    lambda node: (node.watcher_failed(), node.units[module.WATCH].update(Type='simple')),
])
def test_deliberate_stop_or_unproven_order_is_left_alone(node, prepare):
    prepare(node)
    assert node.recovery.step() == 0
    assert node.calls == []


@pytest.mark.parametrize('content', ['{"node": "gateway-ru"}', '{"node": "nl-new"}', '{}', '[]', 'broken', None])
def test_russian_or_unknown_node_is_never_started(node, content):
    if content is None:
        node.enforcement.unlink()
    else:
        node.enforcement.write_text(content)
    node.watcher_failed()
    assert node.recovery.step() == 0
    assert node.calls == []


def test_storage_stall_of_24_december(node):
    """Unit states of both Dutch servers from 14:32:33 UTC; AWG and TCP stayed down until a manual restart."""
    node.set('deactivating', module.WATCH, SubState='stop-watchdog', Result='watchdog')
    node.set('deactivating', AWG, SubState='stop-sigterm', Job='411')
    node.set('inactive', TCP, SubState='dead')
    for tick in range(2):  # processes survive SIGKILL; systemd is still working on the stop
        assert node.recovery.step() == 0
        node.sleep(10)
    assert node.calls == []
    node.set('failed', AWG, SubState='failed', Result='timeout', Job='')
    node.set('active', module.WATCH, SubState='running', Result='success')  # restarted, but without the engines
    assert node.recovery.step() == 0
    assert node.calls == ['stop', 'reset-failed', 'start']
    assert all(unit['ActiveState'] == 'active' for unit in node.units.values())


def test_stop_limit_covers_a_process_that_survives_sigkill():
    paid = (ROOT/'deploy/friends/paid-transport/paid-dependency.conf').read_text()
    watch = (ROOT/'deploy/friends/paid-transport/family-connect-paid-watch.service').read_text()
    assert 'TimeoutStopSec=5\n' in paid and 'TimeoutStopSec=5\n' in watch
    assert module.STOP_SECONDS > 4*5 + 1


def test_short_transition_is_not_a_failure(node):
    node.set('activating', TCP)
    node.recovery.sleep = lambda seconds: node.set('active', TCP)
    assert node.recovery.step() == 0
    assert node.calls == []


def test_three_attempts_in_ten_minutes_then_one_alert(node):
    node.starts_work = False
    node.watcher_failed()
    for attempt in range(3):
        assert node.recovery.step() == 1
        node.sleep(10)
    assert node.calls.count('start') == 3 and node.messages == []
    for later in range(5):
        assert node.recovery.step() == 1
        node.sleep(10)
    assert node.calls.count('start') == 3
    assert len(node.messages) == 1 and 'не восстановились' in node.messages[0]['title']
    # A new window allows a new attempt; the incident is closed after ten quiet minutes.
    node.starts_work = True
    node.sleep(600)
    assert node.recovery.step() == 0
    assert node.calls.count('start') == 4 and len(node.messages) == 1
    node.sleep(300)
    assert node.recovery.step() == 0 and len(node.messages) == 1
    node.sleep(301)
    assert node.recovery.step() == 0
    assert len(node.messages) == 2 and 'снова работают' in node.messages[1]['title']
    state = json.loads(node.state.read_text())
    assert state['attempts'] == [] and not state['alerted'] and not state['unfinished']


def test_flapping_node_counts_successful_restarts_too(node):
    for failure in range(5):
        node.watcher_failed()
        node.recovery.step()
        node.sleep(30)
    assert node.calls.count('start') == 3 and len(node.messages) == 1


def test_undelivered_alert_is_repeated(node):
    node.starts_work, node.notifier_works = False, False
    node.watcher_failed()
    for attempt in range(5):
        node.recovery.step()
        node.sleep(10)
    assert node.messages == [] and json.loads(node.state.read_text())['alerted'] is False
    node.notifier_works = True
    node.recovery.step()
    assert len(node.messages) == 1


def test_units_do_not_bypass_the_watcher_or_its_limits():
    service = (FOLDER/'family-connect-transport-recovery.service').read_text()
    timer = (FOLDER/'family-connect-transport-recovery.timer').read_text()
    assert 'Type=oneshot' in service and 'ConditionPathExists=!/run/family-connect-transport-recovery.hold' in service
    assert 'StateDirectory=family-connect-transport-recovery' in service
    assert 'OnUnitInactiveSec=10' in timer and 'WantedBy=timers.target' in timer
    longest = module.CONFIRM_SECONDS + module.STOP_SECONDS + 10 + 30 + module.START_SECONDS + module.STABLE_READS*module.READ_SECONDS
    assert longest < 180 and 'TimeoutStartSec=180' in service
