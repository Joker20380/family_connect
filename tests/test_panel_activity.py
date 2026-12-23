"""Addresses must disappear before anything reaches the panel."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from control_plane import monitor_activity as monitor


class Places:
    now = 1000
    def __init__(self, root=None):
        pass
    def lookup(self, address, *, origin, sampled_at):
        reason = 'known_vpn_exit' if address == '185.10.158.212' else 'none'
        return dict(reason=reason, country='RU', region='R', city='C', organization='O')
    def close(self):
        pass


def test_regions_hold_totals_only():
    rows = monitor.regions(dict(AWG=['198.51.100.7'], TCP=['198.51.100.8', '203.0.113.1', '185.10.158.212']), Places(), 1000)
    assert rows == [dict(transport='AWG', country='RU', region='R', city='C', organization='O', clients=1),
                    dict(transport='TCP', country='RU', region='R', city='C', organization='O', clients=2)]
    assert monitor.regions(dict(AWG=None, TCP=None), Places(), 1000) == []


def test_cycle_never_forwards_addresses(tmp_path, monkeypatch):
    known = tmp_path / 'known_hosts'; known.write_text('pin')
    monkeypatch.setattr(monitor.geoip, 'Database', Places)
    sent = []
    def run(command, **options):
        if command[0] == 'ssh':
            source = options['input'].decode().rsplit("collect_activity('", 1)[1].split("'")[0]
            if source == 'gateway-ru':
                raise subprocess.TimeoutExpired(command, 45)
            return subprocess.CompletedProcess(command, 0, json.dumps(dict(source=source,
                peers=dict(AWG=['198.51.100.7'], TCP=None))).encode(), b'')
        sent.append(options['input'].decode())
        return subprocess.CompletedProcess(command, 0, b'', b'')
    result = monitor.cycle(Path('/panel'), known, tmp_path, run)
    assert result == {'gateway-ru': 'FAILED', 'nl-amsterdam-1': 'IMPORTED', 'nl-amsterdam-2': 'IMPORTED'}
    assert len(sent) == 2 and all('198.51' not in text and 'peers' not in text for text in sent)


def test_database_refresh_is_monthly_and_at_most_daily(tmp_path, monkeypatch):
    import scripts.update_geoip as updater
    calls = []
    monkeypatch.setattr(updater, 'update', lambda root, version: calls.append(version))
    monitor.refresh_database(tmp_path, datetime(2027, 1, 2, tzinfo=timezone.utc))
    monitor.refresh_database(tmp_path, datetime(2027, 1, 5, tzinfo=timezone.utc))
    monitor.refresh_database(tmp_path, datetime(2027, 1, 5, tzinfo=timezone.utc))
    (tmp_path / 'last-attempt').unlink()
    (tmp_path / 'current.json').write_text('{"version": "2027-01"}')
    monitor.refresh_database(tmp_path, datetime(2027, 1, 6, tzinfo=timezone.utc))
    assert calls == ['2027-01']
