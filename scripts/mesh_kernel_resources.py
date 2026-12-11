"""Resource contracts and bounded, RPC-independent physical-fixture observations."""
import json
from pathlib import Path
import subprocess
import threading
import time

MIB = 1024**2
UNKNOWN = 'UNKNOWN'
PREFIX = 'FC_MEMORY_SAMPLE '


def resource_profile(*, closure=False, normal_runtime=False):
    memory = dict(RU=512, NL1=1024 if closure and normal_runtime else 512, NL2=512)
    profile = dict(guest_memory_mib=memory, container_memory_mib=sum(memory.values())+864,
                   experimental=closure and normal_runtime)
    validate_profile(profile)
    return profile


def validate_profile(profile):
    assert isinstance(profile, dict) and set(profile) == {'guest_memory_mib', 'container_memory_mib', 'experimental'}, 'INVALID_RESOURCE_PROFILE'
    memory = profile['guest_memory_mib']
    assert isinstance(memory, dict), 'INVALID_RESOURCE_PROFILE'
    assert set(memory) == {'RU', 'NL1', 'NL2'}, 'INVALID_RESOURCE_PROFILE'
    assert all(type(value) is int and value > 0 for value in memory.values()), 'INVALID_RESOURCE_PROFILE'
    assert memory['RU'] == memory['NL2'] == 512 and memory['NL1'] in (512, 1024), 'INVALID_RESOURCE_PROFILE'
    assert type(profile['container_memory_mib']) is int, 'INVALID_RESOURCE_PROFILE'
    assert profile['container_memory_mib'] == sum(memory.values())+864, 'INVALID_RESOURCE_PROFILE'
    assert type(profile['experimental']) is bool and profile['experimental'] == (memory['NL1'] == 1024), 'INVALID_RESOURCE_PROFILE'
    return profile


def docker_resources(profile):
    validate_profile(profile)
    return ['--cpus=3', '--memory='+str(profile['container_memory_mib'])+'m', '--pids-limit=160']


def cgroup_roots():
    try:
        membership = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
        for line in Path('/proc/self/mountinfo').read_text().splitlines():
            fields = line.split()
            if ' - cgroup2 ' not in line:
                continue
            mount = Path(fields[4])
            relative = Path(membership).relative_to(fields[3])
            current = mount/relative
            if '..' in current.parts:
                continue
            return [current, *[parent for parent in current.parents if parent == mount or mount in parent.parents]]
    except (OSError, ValueError, StopIteration, IndexError):
        pass
    return []


def cgroup_memory(root):
    result = {}
    for name in ('current', 'peak', 'max', 'events'):
        try:
            raw = (root/('memory.'+name)).read_text().strip()
            result[name] = ({key: int(value) for key, value in (line.split() for line in raw.splitlines())}
                            if name == 'events' else raw if raw == 'max' else int(raw))
        except (OSError, ValueError):
            result[name] = UNKNOWN
    return result


def parent_memory_headroom():
    remaining = []
    for root in cgroup_roots():
        sample = cgroup_memory(root)
        if type(sample['max']) is int and type(sample['current']) is int:
            remaining.append(max(0, sample['max']-sample['current']))
    return min(remaining) if remaining else UNKNOWN


def container_limit_check(profile):
    validate_profile(profile)
    roots = cgroup_roots()
    actual = cgroup_memory(roots[0])['max'] if roots else UNKNOWN
    if actual != UNKNOWN:
        assert actual == profile['container_memory_mib']*MIB, 'CONTAINER_MEMORY_PROFILE_MISMATCH'
    return dict(expected_bytes=profile['container_memory_mib']*MIB, actual_bytes=actual,
                result='PASS' if actual != UNKNOWN else UNKNOWN)


def guest_sample():
    result = dict(guest_at=time.time())
    try:
        values = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    except (OSError, ValueError):
        values = {}
    for name in ('MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'):
        try:
            result[name+'_kib'] = int(values[name].split()[0])
        except (KeyError, ValueError, IndexError):
            result[name+'_kib'] = UNKNOWN
    try:
        result['boot_id'] = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        result['boot_id'] = UNKNOWN
    try:
        process = subprocess.run(['systemctl', 'show', 'fc-kernel-fixture.service',
            '--property=MainPID,NRestarts,InvocationID,Result,ActiveState'],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1)
        result['agent'] = (dict(line.split('=', 1) for line in process.stdout.decode().splitlines())
                           if process.returncode == 0 else UNKNOWN)
    except (OSError, ValueError, subprocess.SubprocessError):
        result['agent'] = UNKNOWN
    return result


def guest_samples():
    for unused in range(400):
        print(PREFIX+json.dumps(guest_sample(), sort_keys=True), flush=True)
        time.sleep(2)


def boot_memory(path):
    samples = []
    oom = []
    try:
        with path.open('rb') as stream:
            stream.seek(0, 2)
            size = stream.tell()
            stream.seek(max(0, size-4*1024**2))
            lines = stream.read(4*1024**2).decode(errors='replace').splitlines()
        for line in lines:
            if PREFIX in line:
                try:
                    sample = json.loads(line.split(PREFIX, 1)[1])
                    if isinstance(sample, dict):
                        samples.append(sample)
                except ValueError:
                    pass
            if any(marker in line for marker in ('invoked oom-killer', 'Out of memory: Killed process', 'global_oom', 'oom-kill')):
                oom.append(line[:1024])
    except OSError:
        size = 0
    available = [sample['MemAvailable_kib'] for sample in samples if type(sample.get('MemAvailable_kib')) is int]
    return dict(samples=samples[-800:], minimum_observed_MemAvailable_kib=min(available) if available else UNKNOWN,
                guest_global_oom='OBSERVED' if any('global_oom' in line for line in oom) else UNKNOWN,
                guest_kernel_oom_evidence=oom[-32:] or UNKNOWN, log_tail_truncated=size > 4*1024**2,
                coverage='2s nominal samples; bounded; gaps/absence do not exclude OOM')


class MemoryObserver:
    def __init__(self, root):
        self.root = root
        self.roots = cgroup_roots()
        self.samples = []
        self.finished = threading.Event()
        self.thread = threading.Thread(target=self.collect, daemon=True)
        self.thread.start()

    def collect(self):
        for unused in range(400):
            sample = dict(host_at=time.time(), cgroups=[dict(path=str(root), **cgroup_memory(root))
                for root in self.roots] or UNKNOWN)
            self.samples.append(sample)
            try:
                with (self.root/'container-memory-samples.jsonl').open('a') as output:
                    output.write(json.dumps(sample, sort_keys=True)+'\n')
            except OSError:
                sample['persistence'] = UNKNOWN
            if self.finished.wait(2):
                return

    def observe(self, stage):
        guests = {role: boot_memory(self.root/(role+'.boot.log')) for role in ('RU', 'NL1', 'NL2')}
        for observed in guests.values():
            samples = observed.pop('samples')
            observed.update(sample_count=len(samples), latest_sample=samples[-1] if samples else UNKNOWN)
        return dict(stage=stage, host_at=time.time(), container=[cgroup_memory(root) for root in self.roots] or UNKNOWN,
            container_events_scope='cumulative cgroup counters; compare initial/final, not guest kernel OOM',
            guests=guests)

    def stop(self):
        self.finished.set()
        self.thread.join(timeout=3)
        (self.root/'container-memory-samples.json').write_text(json.dumps(dict(
            coverage='2s nominal, maximum400 samples; not continuous', samples=self.samples), sort_keys=True)+'\n')
        (self.root/'guest-memory-samples.json').write_text(json.dumps({role: boot_memory(self.root/(role+'.boot.log'))
            for role in ('RU', 'NL1', 'NL2')}, sort_keys=True)+'\n')


if __name__ == '__main__':
    guest_samples()
