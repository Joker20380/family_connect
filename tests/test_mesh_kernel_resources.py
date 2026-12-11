from types import SimpleNamespace

import pytest

from scripts import test_mesh_host_rpc_kernel as kernel
from scripts import test_mesh_successor_kernel as successor


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2'])
def test_guest_disk_uses_a_bounded_dedicated_thread_pool(tmp_path, monkeypatch, role):
    calls = []
    def launch(arguments, **keywords):
        calls.append((arguments, keywords))
        return SimpleNamespace(pid=123)
    monkeypatch.setattr(kernel.subprocess, 'Popen', launch)
    guest = kernel.Guest(tmp_path, role, tmp_path/'kernel', tmp_path/'initrd')
    try:
        arguments, keywords = calls[0]
        assert arguments.count('-drive') == 1
        assert 'format=raw,if=none,id=root-disk,cache=none' in arguments[arguments.index('-drive')+1]
        assert 'iothread,id=disk-io,thread-pool-min=1,thread-pool-max=4' in arguments
        assert 'virtio-blk-pci,drive=root-disk,iothread=disk-io' in arguments
        assert 'kvm' in arguments and arguments[arguments.index('-smp')+1] == '1'
        assert keywords['stdout'] is guest.log and len(calls) == 1
    finally:
        guest.log.close()


@pytest.mark.parametrize('cpus,load,memory,accepted', [
    (12, 2, 19, True), (6, 3, 6, True), (4, 0, 19, False),
    (12, 7, 19, False), (12, float('nan'), 19, False), (12, 0, 5, False),
])
def test_three_host_cpu_budget_preserves_owner_headroom(monkeypatch, cpus, load, memory, accepted):
    monkeypatch.setattr(successor.os, 'sched_getaffinity', lambda pid: set(range(cpus)))
    monkeypatch.setattr(successor.os, 'getloadavg', lambda: (load, load, load))
    monkeypatch.setattr(successor.Path, 'read_text', lambda path: 'MemAvailable: '+str(memory*1024**2)+' kB\n')
    if not accepted:
        with pytest.raises(AssertionError, match='ISOLATED_(CPU|MEMORY)_HEADROOM'):
            successor.host_capacity()
    else:
        observed = successor.host_capacity()
        assert observed['cpus'] == observed['guests'] == 3 and observed['guest_cpus'] == 1
        assert observed['memory_limit'] == '2400m' and observed['pids_limit'] == 160
        assert observed['cpus'] <= observed['available_cpus'] / 2


def test_cpu_accounting_retains_throttling_counters_without_changing_quota(monkeypatch):
    def read(path):
        return '300000 100000\n' if path.name == 'cpu.max' else 'usage_usec 123\nnr_throttled 7\nthrottled_usec 42\n'
    monkeypatch.setattr(successor.Path, 'read_text', read)
    observed = successor.cpu_accounting()
    assert observed == dict(quota='300000 100000', statistics=dict(usage_usec=123, nr_throttled=7, throttled_usec=42))
