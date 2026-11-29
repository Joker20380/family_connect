import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def runtime(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent / 'fixtures'))
    spec = importlib.util.spec_from_file_location('application_runtime_fixture', Path(__file__).parent / 'fixtures/application_runtime.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_new_invocation_is_not_a_completed_cycle(runtime):
    running = dict(ExecMainStartTimestampMonotonic='2', ActiveState='activating', Result='success', ExecMainStatus='0')
    assert not runtime.completed_cycle(running, '1')
    assert runtime.completed_cycle(dict(running, ActiveState='inactive'), '1')
    assert not runtime.completed_cycle(dict(running, ActiveState='inactive', Result='exit-code', ExecMainStatus='1'), '1')
    assert not runtime.completed_cycle(dict(running, ActiveState='inactive'), '2')


def test_relocated_adapter_does_not_replace_predecessor_home(runtime):
    assert runtime.HOME == Path(runtime.__file__).resolve().parent
