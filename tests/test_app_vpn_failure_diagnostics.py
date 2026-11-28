import importlib.util
import json
from pathlib import Path
import subprocess


def test_routing_failure_diagnostics_are_bounded_and_stage_specific(tmp_path, monkeypatch):
    filename = Path(__file__).resolve().parents[1] / 'pilot/android-app-vpn/run.py'
    spec = importlib.util.spec_from_file_location('routing_harness', filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls = []
    def run(arguments, **kwargs):
        calls.append(arguments)
        assert kwargs['timeout'] == 12 and kwargs['capture_output'] is True
        if 'input' in arguments:
            raise subprocess.TimeoutExpired(arguments, 12)
        return subprocess.CompletedProcess(arguments, 0, b'x' * 1048577, b'')
    monkeypatch.setattr(module.subprocess, 'run', run)
    module.failure_diagnostics(['adb', '-s', 'emulator-5554'], tmp_path)
    records = json.loads((tmp_path / 'failure-diagnostics.json').read_bytes())
    assert len(calls) == len(records) == 5
    assert records[2] == dict(name='input', category='DIAGNOSTIC_TIMEOUT')
    assert all(item['truncated'] for item in records if item['name'] != 'input')
    assert (tmp_path / 'failure-lastanr.log').stat().st_size == 1048576
