from types import SimpleNamespace

import pytest

from scripts import test_mesh_host_rpc_kernel as kernel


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
