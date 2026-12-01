from pathlib import Path
from types import SimpleNamespace

import pytest

from control import application_legacy as legacy
from control.application_installed import Driver
from scripts.control_ha_initial import save
from scripts import control_ha_mailbox_rollover as rollover


@pytest.mark.parametrize('fault', ['same-boot', 'clean-exit', 'live', 'wrong-operation'])
def test_retirement_requires_the_cold_proof_not_closed_or_pid_only(tmp_path, monkeypatch, fault):
    backend = object.__new__(legacy.Legacy)
    backend.operation = tmp_path
    save(tmp_path/'plan.json', dict(old_boot=legacy.boot() if fault == 'same-boot' else 'old-kernel'))
    monkeypatch.setattr(legacy.docker_boot, 'selected', lambda root: tmp_path/'foreign' if fault == 'wrong-operation' else tmp_path)
    proof = dict(reason='CLEAN_UNIT_EXIT' if fault == 'clean-exit' else 'BOOT_CHANGED', boot=legacy.boot(),
                 service_empty=fault != 'live', uid_census_empty=True)
    monkeypatch.setattr(legacy.resume, 'absence', lambda previous: proof)
    with pytest.raises(ValueError, match='LEGACY_'):
        backend.retired(object(), dict(runtime=str(tmp_path)))


def test_unknown_ssh_response_is_not_a_validation_refusal(monkeypatch):
    def unavailable(*args, **kwargs):
        raise ConnectionError('NL1_RESPONSE_UNKNOWN')
    monkeypatch.setattr(legacy.SSHMailbox, 'call', unavailable)
    with pytest.raises(TimeoutError, match='LEGACY_REMOTE_RESPONSE_UNKNOWN'):
        object.__new__(legacy.Channel).call('resume', {})


def test_application_selects_actual_legacy_observer_without_initial(monkeypatch):
    driver = object.__new__(Driver)
    driver.legacy = True
    driver.backend = SimpleNamespace(observe=lambda: {'authority': 'independently-observed'})
    monkeypatch.setattr('control.application_installed.Initial', lambda *args: pytest.fail('Initial must remain separate'))
    assert driver.support_observe() == {'authority': 'independently-observed'}


def test_legacy_collectors_cannot_wait_for_the_service_that_awaits_their_cycles():
    rendered = legacy.collector_unit('/etc/fc/legacy.json', '/opt/fc/bin/python', 'notifications',
                                     aliases='/etc/fc/aliases.json')
    assert 'After=fc-installed-application' not in rendered
    assert 'TimeoutStartSec=25' in rendered
    assert 'Environment=FC_PSEUDONYM_ALIASES=/etc/fc/aliases.json' in rendered
    assert 'User=root' in rendered and 'application_legacy_collect.py' in rendered


def test_completed_normal_observation_still_checks_actual_legacy_notification_history(tmp_path):
    driver = object.__new__(Driver)
    driver.legacy = True
    driver.operation = tmp_path
    driver.contract = dict(collector_units=['fc-bindings', 'fc-feed'])
    save(tmp_path/'installed-automatic-cycles.json', {})
    driver.observe_collectors = lambda *args, **kwargs: None
    def refused(*, automatic):
        assert automatic is True
        raise ValueError('LEGACY_NOTIFICATION_TERMINAL_ROLLBACK')
    driver.backend = SimpleNamespace(notification_readback=refused)
    with pytest.raises(ValueError, match='LEGACY_NOTIFICATION_TERMINAL_ROLLBACK'):
        driver._normal('observe', {}, None, None, None)


@pytest.mark.parametrize('restarted', [False, True])
def test_rollover_pins_the_validated_running_command_after_restart(monkeypatch, restarted):
    process = {'pid': 123}
    old, guarded = ['python', 'old-startup'], ['python', 'new-startup', '--manifest', '/new']
    controller = SimpleNamespace(plan=dict(argv=old, restart_argv=guarded), validate=lambda: process)
    monkeypatch.setattr(rollover.admission, 'read', lambda path: b'\0'.join(item.encode() for item in (guarded if restarted else old))+b'\0')
    assert rollover.active_arguments(controller, {'observed': {'ticket': {'process': process}}}) == (guarded if restarted else old)
    with pytest.raises(ValueError, match='ROLLOVER_PROCESS_CHANGED'):
        rollover.active_arguments(controller, {'observed': {'ticket': {'process': {'pid': 124}}}})


def test_same_sized_unpinned_command_is_not_a_restart_guard(monkeypatch):
    controller = SimpleNamespace(plan=dict(argv=['old'], restart_argv=['guard']), validate=lambda: {'pid': 123})
    monkeypatch.setattr(rollover.admission, 'read', lambda path: b'other\0')
    with pytest.raises(ValueError, match='ROLLOVER_ACTIVE_COMMAND'):
        rollover.active_arguments(controller, {'observed': {'ticket': {'process': {'pid': 123}}}})
