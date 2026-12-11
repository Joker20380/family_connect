from types import SimpleNamespace
import json
import socket

import pytest

from scripts import test_mesh_host_rpc_kernel as kernel
from scripts import test_mesh_successor_kernel as successor
from scripts import test_mesh_closure_kernel as closure
from scripts import mesh_kernel_resources as resources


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
        assert arguments[arguments.index('-m')+1] == '512' and guest.memory_mib == 512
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


@pytest.mark.parametrize('normal,full,expected', [(False, False, 512), (True, False, 512),
    (False, True, 512), (True, True, 1024)])
def test_profile_matches_preflight_docker_and_qemu(tmp_path, monkeypatch, normal, full, expected):
    profile = resources.resource_profile(closure=full, normal_runtime=normal)
    assert profile['guest_memory_mib'] == dict(RU=512, NL1=expected, NL2=512)
    assert profile['container_memory_mib'] == 1024+expected+864
    monkeypatch.setattr(successor.os, 'sched_getaffinity', lambda pid: set(range(12)))
    monkeypatch.setattr(successor.os, 'getloadavg', lambda: (0, 0, 0))
    monkeypatch.setattr(successor.Path, 'read_text', lambda path: 'MemAvailable: 19922944 kB\n')
    monkeypatch.setattr(resources, 'parent_memory_headroom', lambda: resources.UNKNOWN)
    capacity = successor.host_capacity(profile)
    calls = []
    monkeypatch.setattr(successor.subprocess, 'run', lambda arguments, **options: calls.append((arguments, options)))
    successor.run_container(tmp_path, 'synthetic-only', profile, closure.__file__, None)
    arguments, options = calls.pop()
    assert '--memory='+capacity['memory_limit'] in arguments
    assert '--cpus=3' in arguments and '--pids-limit=160' in arguments and options['timeout'] == 600
    monkeypatch.setattr(kernel.subprocess, 'Popen', lambda arguments, **options: calls.append(arguments))
    for role, memory in profile['guest_memory_mib'].items():
        guest = kernel.Guest(tmp_path, role, tmp_path/'kernel', tmp_path/'initrd', memory_mib=memory)
        try:
            arguments = calls.pop()
            assert int(arguments[arguments.index('-m')+1]) == capacity['resource_profile']['guest_memory_mib'][role]
        finally:
            guest.log.close()


@pytest.mark.parametrize('change', [dict(guest_memory_mib=dict(RU=256, NL1=1024, NL2=512)),
    dict(guest_memory_mib=dict(RU=512, NL1=True, NL2=512)), dict(container_memory_mib=2400),
    dict(experimental=False), dict(guest_memory_mib=dict(RU=512, NL1=1024)), dict(container_memory_mib='2912')])
def test_invalid_profiles_are_rejected(change):
    profile = resources.resource_profile(closure=True, normal_runtime=True)
    profile.update(change)
    with pytest.raises(AssertionError, match='INVALID_RESOURCE_PROFILE'):
        resources.docker_resources(profile)


@pytest.mark.parametrize('memory', [0, -1, True, '1024', 4097])
def test_invalid_guest_memory_never_spawns(tmp_path, monkeypatch, memory):
    monkeypatch.setattr(kernel.subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('must not launch'))
    with pytest.raises(AssertionError, match='INVALID_GUEST_MEMORY'):
        kernel.Guest(tmp_path, 'NL1', None, None, memory_mib=memory)


@pytest.mark.parametrize('host_mib,parent_mib,accepted', [(6144, None, False), (6656, None, True),
    (19000, 6655, False), (19000, 6656, True), (6655, 19000, False)])
def test_enlarged_profile_preserves_host_reserve_and_parent_limits(monkeypatch, host_mib, parent_mib, accepted):
    monkeypatch.setattr(successor.os, 'sched_getaffinity', lambda pid: set(range(12)))
    monkeypatch.setattr(successor.os, 'getloadavg', lambda: (0, 0, 0))
    monkeypatch.setattr(successor.Path, 'read_text', lambda path: 'MemAvailable: '+str(host_mib*1024)+' kB\n')
    monkeypatch.setattr(resources, 'parent_memory_headroom', lambda: resources.UNKNOWN if parent_mib is None else parent_mib*resources.MIB)
    profile = resources.resource_profile(closure=True, normal_runtime=True)
    if accepted:
        assert successor.host_capacity(profile)['required_memory'] == 6656*resources.MIB
    else:
        with pytest.raises(AssertionError, match='ISOLATED_(CGROUP_)?MEMORY_HEADROOM'):
            successor.host_capacity(profile)


def test_cgroup_missing_metrics_and_effective_ancestor_headroom(tmp_path, monkeypatch):
    parent = tmp_path/'parent'
    child = parent/'child'
    child.mkdir(parents=True)
    (parent/'memory.max').write_text('10000')
    (parent/'memory.current').write_text('9000')
    (child/'memory.max').write_text('max')
    (child/'memory.current').write_text('100')
    (child/'memory.events').write_text('oom 2\noom_kill 1\n')
    monkeypatch.setattr(resources, 'cgroup_roots', lambda: [child, parent])
    assert resources.parent_memory_headroom() == 1000
    assert resources.cgroup_memory(child) == dict(current=100, peak='UNKNOWN', max='max', events=dict(oom=2, oom_kill=1))
    (child/'memory.events').write_text('invalid')
    assert resources.cgroup_memory(child)['events'] == 'UNKNOWN'
    assert resources.cgroup_memory(tmp_path/'missing') == dict.fromkeys(('current', 'peak', 'max', 'events'), 'UNKNOWN')


def test_cgroup_mount_namespace_resolves_ancestors(monkeypatch):
    def read(path):
        if path.name == 'cgroup':
            return '0::/tenant/session/leaf\n'
        return '1 2 0:1 /tenant /sys/fs/cgroup rw - cgroup2 cgroup rw\n'
    monkeypatch.setattr(resources.Path, 'read_text', read)
    assert [str(path) for path in resources.cgroup_roots()] == ['/sys/fs/cgroup/session/leaf', '/sys/fs/cgroup/session', '/sys/fs/cgroup']


@pytest.mark.parametrize('actual,expected', [('3053453312', 'PASS'), (None, 'UNKNOWN'), ('max', 'FAIL'), ('2516582400', 'FAIL')])
def test_container_limit_is_verified_without_inventing_missing_metrics(tmp_path, monkeypatch, actual, expected):
    monkeypatch.setattr(resources, 'cgroup_roots', lambda: [tmp_path])
    if actual is not None:
        (tmp_path/'memory.max').write_text(actual)
    profile = resources.resource_profile(closure=True, normal_runtime=True)
    if expected == 'FAIL':
        with pytest.raises(AssertionError, match='CONTAINER_MEMORY_PROFILE_MISMATCH'):
            resources.container_limit_check(profile)
    else:
        assert resources.container_limit_check(profile)['result'] == expected


def test_guest_oom_observation_does_not_require_live_agent(tmp_path):
    log = tmp_path/'NL1.boot.log'
    samples = [dict(MemTotal_kib=1000000, MemAvailable_kib=amount, SwapTotal_kib=0,
        agent=dict(MainPID='230' if index == 0 else '500', NRestarts=str(index))) for index, amount in enumerate((80000, 40000))]
    log.write_text('\n'.join(resources.PREFIX+json.dumps(sample) for sample in samples)+
        '\n[123] oom-kill:constraint=CONSTRAINT_NONE,global_oom,task=python3,pid=230\n')
    observed = resources.boot_memory(log)
    assert observed['minimum_observed_MemAvailable_kib'] == 40000
    assert observed['guest_global_oom'] == 'OBSERVED' and len(observed['samples']) == 2
    assert observed['samples'][1]['agent']['NRestarts'] == '1'
    assert resources.boot_memory(tmp_path/'absent')['guest_global_oom'] == 'UNKNOWN'


def test_guest_sampler_survives_unavailable_unit_and_meminfo(monkeypatch):
    def missing(path):
        raise FileNotFoundError()
    def timeout(*args, **kwargs):
        raise resources.subprocess.TimeoutExpired('systemctl', 1)
    monkeypatch.setattr(resources.Path, 'read_text', missing)
    monkeypatch.setattr(resources.subprocess, 'run', timeout)
    observed = resources.guest_sample()
    assert all(observed[name] == 'UNKNOWN' for name in ('agent', 'boot_id', 'MemAvailable_kib', 'MemTotal_kib', 'SwapTotal_kib', 'SwapFree_kib'))


def test_bounded_observer_uses_files_not_rpc(tmp_path, monkeypatch):
    monkeypatch.setattr(resources, 'cgroup_roots', lambda: [tmp_path/'missing'])
    observer = resources.MemoryObserver(tmp_path)
    try:
        observed = observer.observe('during-admission')
        assert observed['container'][0]['events'] == 'UNKNOWN'
        assert observed['guests']['NL1']['sample_count'] == 0
        assert observed['guests']['NL1']['latest_sample'] == 'UNKNOWN'
    finally:
        observer.stop()
    assert not observer.thread.is_alive()
    assert 1 <= len((tmp_path/'container-memory-samples.jsonl').read_text().splitlines()) <= 400
    assert 1 <= len(json.loads((tmp_path/'container-memory-samples.json').read_text())['samples']) <= 400
    assert set(json.loads((tmp_path/'guest-memory-samples.json').read_text())) == {'RU', 'NL1', 'NL2'}


def test_closure_rejects_partial_inputs_or_mismatched_profile_before_boot(tmp_path):
    (tmp_path/'native').mkdir()
    (tmp_path/'native/normal-api.pyz').touch()
    with pytest.raises(AssertionError, match='INCOMPLETE_NORMAL_RUNTIME'):
        closure.closure_profile(tmp_path)
    for name in ('maintenance-api.pyz', 'snapshot-api.pyz', 'mesh-core'):
        (tmp_path/'native'/name).touch()
    (tmp_path/'resource-profile.json').write_text(json.dumps(resources.resource_profile()))
    with pytest.raises(AssertionError, match='RESOURCE_PROFILE_MISMATCH'):
        closure.closure_profile(tmp_path)


@pytest.mark.parametrize('response', [dict(flushed=True), {}, dict(result='admission'), None])
def test_flush_requires_actual_matching_ack(response):
    guest = kernel.Guest.__new__(kernel.Guest)
    guest.process = SimpleNamespace(poll=lambda: None)
    guest.request = lambda *args, **kwargs: response
    assert guest.flush_confirmed()['result'] == ('PASS' if response == dict(flushed=True) else 'UNKNOWN')


def test_dead_guest_flush_cannot_pass():
    guest = kernel.Guest.__new__(kernel.Guest)
    guest.process = SimpleNamespace(poll=lambda: 9)
    guest.request = lambda *args, **kwargs: pytest.fail('dead guest must not be queried')
    assert guest.flush_confirmed() == dict(result='UNKNOWN', reason='QEMU_EXITED')


def test_timed_out_stream_flush_cannot_pass():
    client, server = socket.socketpair()
    try:
        client.settimeout(0.001)
        with client.makefile('rb') as stream:
            with pytest.raises(TimeoutError):
                stream.readline()
            guest = kernel.Guest.__new__(kernel.Guest)
            guest.process = SimpleNamespace(poll=lambda: None)
            guest.request = lambda *args, **kwargs: stream.readline()
            guest.disconnect = lambda: None
            assert guest.flush_confirmed() == dict(result='UNKNOWN', error_type='OSError')
    finally:
        client.close()
        server.close()


@pytest.mark.parametrize('normal', [False, True])
def test_closure_selects_memory_before_launching_guests(tmp_path, monkeypatch, normal):
    profile = resources.resource_profile(closure=True, normal_runtime=normal)
    (tmp_path/'native').mkdir()
    if normal:
        for name in ('normal-api.pyz', 'maintenance-api.pyz', 'snapshot-api.pyz', 'mesh-core'):
            (tmp_path/'native'/name).touch()
    (tmp_path/'resource-profile.json').write_text(json.dumps(profile))
    (tmp_path/'host-resource-preflight.json').write_text(json.dumps(dict(resource_profile=profile)))
    calls = []
    class StopBeforeRPC(Exception):
        pass
    class FakeGuest:
        def __init__(self, root, role, kernel, initrd, *, networks, memory_mib):
            self.role, self.memory_mib = role, memory_mib
            calls.append((role, memory_mib))
        def ready(self):
            return dict(identity=dict(machine_id=self.role), boot_id=self.role)
        def request(self, *args, **kwargs):
            raise StopBeforeRPC()
        def flush_confirmed(self):
            return dict(result='UNKNOWN')
        def stop(self):
            pass
    def prepare(root, **options):
        assert options['memory_observation'] is normal
        return None, None
    monkeypatch.setattr(closure, 'sources', lambda: ())
    monkeypatch.setattr(successor, 'prepare', prepare)
    monkeypatch.setattr(successor, 'Guest', FakeGuest)
    monkeypatch.setattr(resources, 'MemoryObserver', lambda root: SimpleNamespace(observe=lambda stage: dict(stage=stage), stop=lambda: None))
    monkeypatch.setattr(resources, 'container_limit_check', lambda selected: dict(result='PASS'))
    with pytest.raises(StopBeforeRPC):
        closure.inside(tmp_path)
    assert dict(calls) == profile['guest_memory_mib']
    report = json.loads((tmp_path/'result.json').read_text())
    assert report['resource_profile'] == profile and report['guests_stopped']
    assert all(value['result'] == 'UNKNOWN' for value in report['flush'].values())
