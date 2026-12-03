import json
import os
from pathlib import Path
import signal
import subprocess
import time

import pytest

from control.capture_receiver import close_admission
from scripts import mesh_receiver_entrypoint as entrypoint
from scripts import mesh_receiver_retirement as retirement
from test_mesh_receiver_entrypoint import installed, sha

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned isolated receiver fixture')


@pytest.fixture
def legacy(installed, tmp_path, monkeypatch):
    entry_path, entry, gate = installed
    native = Path(entry['native']['path'])
    native.write_text('import sys\nfrom pathlib import Path\n'
                      f'Path({str(tmp_path/"ready")!r}).touch()\n'
                      f'Path({str(tmp_path/"effect")!r}).write_text(sys.stdin.read())\n')
    entry['native']['sha256'] = sha(native)
    binding = Path(entry['binding']['path'])
    value = json.loads(binding.read_text());value['entry_sha256'] = sha(native)
    binding.write_text(json.dumps(value));entry['binding']['sha256'] = sha(binding)
    Path(entry['entrypoint']).write_bytes(native.read_bytes())
    entry_path.write_text(json.dumps(entry))
    monkeypatch.setitem(entrypoint.RECEIVERS, 'NL1', (sha(native), entry['paid']['sha256']))
    process = subprocess.Popen([entry['python']['path'], entry['entrypoint'], 'register'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic()+3
        while not (tmp_path/'ready').exists():
            assert process.poll() is None and time.monotonic() < deadline
            time.sleep(.01)
        entrypoint.install(entry_path, sha(entry_path))
        close_admission(gate, Path(entry['policy']['path']), entry['policy']['sha256'], 'legacy-test', 'a'*64)
        monkeypatch.setattr(retirement, 'SYSTEMD_ROOT', tmp_path/'systemd')
        monkeypatch.setattr(retirement, 'CGROUP_ROOT', tmp_path/'cgroup')
        retirement.SYSTEMD_ROOT.mkdir()
        fragment = retirement.SYSTEMD_ROOT/'fc-mesh-legacy-test.service'
        fragment.write_text('isolated test fragment')
        def unit_read(unit, budget):
            budget.remaining()
            active = process.poll() is None
            fields = dict.fromkeys(retirement.PROPERTIES, '')
            fields.update(LoadState='loaded', ActiveState='active' if active else 'inactive',
                MainPID=str(process.pid) if active else '0', InvocationID='b'*32,
                ControlGroup='/system.slice/fc-mesh-legacy-test.service', ExecStart='pinned-native',
                FragmentPath=str(fragment), NeedDaemonReload='no', Restart='no', KillMode='mixed',
                SendSIGKILL='no', TimeoutStopUSec='infinity', ProtectControlGroups='yes', NoNewPrivileges='yes')
            fence = fragment.with_name(fragment.name+'.d')/'90-legacy-retirement.conf'
            fields['DropInPaths'] = str(fence) if fence.exists() else ''
            return fields
        monkeypatch.setattr(retirement, 'unit_read', unit_read)
        monkeypatch.setattr(retirement, 'command', lambda *args, **kwargs: '')
        def group_read(group, budget):
            budget.remaining()
            return dict(identity=[1, 2], events='populated 1\nfrozen 0\n',
                        processes=[retirement.process_read(process.pid)] if process.poll() is None else [])
        monkeypatch.setattr(retirement, 'group_read', group_read)
        plan = dict(schema='fc-mesh-legacy-local-plan-v1', operation='legacy-test', participant='NL1',
            manifest_sha256='a'*64, source_sha256=sha(Path(retirement.__file__)),
            entrypoint_plan=dict(path=str(entry_path), sha256=sha(entry_path)), unit=fragment.name,
            processes=[retirement.process_read(process.pid)], expires_at=int(time.time())+20,
            term_after=int(time.time()), termination='qualified-stdin-sigterm')
        path = tmp_path/'retirement-plan.json';path.write_text(json.dumps(plan));path.chmod(0o600)
        yield dict(plan=plan, path=path, process=process, root=tmp_path/'retirement',
                   gate=gate, entry=entry, directory=tmp_path)
    finally:
        if process.poll() is None:
            process.terminate()
        process.communicate(timeout=3)


def prepare(value):
    return retirement.prepare(value['root'], value['path'], sha(value['path']))


def test_bound_stdin_retirement_and_read_only_completed_repeat(legacy):
    first = prepare(legacy)
    assert prepare(legacy) == first
    result = retirement.retire(legacy['root'], sha(legacy['path']))
    assert result['result'] == 'RETIRING' and result['local_workloads'] == 'QUIESCENT'
    assert result['downstream_effects'] == 'NOT_ATTESTED' and result['activation_permitted'] is False
    assert not (legacy['directory']/'effect').exists()
    before = {path.name: path.read_bytes() for path in legacy['root'].iterdir() if path.is_file()}
    assert retirement.observe(legacy['root'], sha(legacy['path'])) == result
    assert retirement.retire(legacy['root'], sha(legacy['path'])) == result
    assert before == {path.name: path.read_bytes() for path in legacy['root'].iterdir() if path.is_file()}


def test_late_accepted_effect_is_preserved_not_rolled_back(legacy):
    prepare(legacy)
    legacy['process'].communicate(b'accepted-after-CLOSE', timeout=3)
    result = retirement.retire(legacy['root'], sha(legacy['path']))
    assert result['historical_outcomes'] == 'PRESERVED_UNKNOWN'
    assert (legacy['directory']/'effect').read_text() == 'accepted-after-CLOSE'
    assert not (legacy['root']/'signal-intent.json').exists()


def test_lost_controller_after_signal_intent_never_resends(legacy, monkeypatch):
    prepare(legacy)
    original = signal.pidfd_send_signal
    monkeypatch.setattr(signal, 'pidfd_send_signal', lambda *args: (_ for _ in ()).throw(SystemExit()))
    with pytest.raises(SystemExit):
        retirement.retire(legacy['root'], sha(legacy['path']))
    monkeypatch.setattr(signal, 'pidfd_send_signal', original)
    with pytest.raises(ValueError, match='SIGNAL_DELIVERY_UNKNOWN'):
        retirement.retire(legacy['root'], sha(legacy['path']))
    assert legacy['process'].poll() is None
    legacy['process'].communicate(b'allowed-completion', timeout=3)
    assert retirement.retire(legacy['root'], sha(legacy['path']))['local_workloads'] == 'QUIESCENT'


@pytest.mark.parametrize('field', ['start', 'boot', 'argv_sha256', 'uid', 'gid', 'cgroup', 'session', 'ppid'])
def test_substituted_process_binding_refuses_before_signal(legacy, field):
    legacy['plan']['processes'][0][field] = 'changed'
    legacy['path'].write_text(json.dumps(legacy['plan']))
    with pytest.raises(ValueError, match='PROCESS_BINDING_CHANGED'):
        prepare(legacy)
    assert legacy['process'].poll() is None and not legacy['root'].exists()


def test_shared_domain_is_not_signaled(legacy, monkeypatch):
    original = retirement.group_read
    def shared(group, budget):
        value = original(group, budget)
        value['processes'].append(retirement.process_read(os.getpid()))
        return value
    monkeypatch.setattr(retirement, 'group_read', shared)
    with pytest.raises(ValueError, match='SHARED_OR_UNCLASSIFIED_DOMAIN'):
        prepare(legacy)
    assert legacy['process'].poll() is None


def test_late_readback_cannot_accept_terminal(legacy, monkeypatch):
    prepare(legacy)
    legacy['process'].communicate(b'accepted', timeout=3)
    original = retirement.unit_read
    def late(unit, budget):
        value = original(unit, budget)
        budget.monotonic_end = time.monotonic()-1
        return value
    monkeypatch.setattr(retirement, 'unit_read', late)
    with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
        retirement.retire(legacy['root'], sha(legacy['path']))
    assert not (legacy['root']/'local-quiescent.json').exists()


def test_completed_repeat_does_not_restore_removed_fence(legacy):
    prepare(legacy)
    retirement.retire(legacy['root'], sha(legacy['path']))
    fence = retirement.SYSTEMD_ROOT/(legacy['plan']['unit']+'.d')/'90-legacy-retirement.conf'
    fence.unlink()
    with pytest.raises(FileNotFoundError):
        retirement.retire(legacy['root'], sha(legacy['path']))
    assert not fence.exists()


def test_domain_disappears_between_unit_and_cgroup_read(legacy, monkeypatch):
    prepare(legacy)
    def completed(group, budget):
        legacy['process'].communicate(b'accepted', timeout=3)
        raise FileNotFoundError('domain released by PID1')
    monkeypatch.setattr(retirement, 'group_read', completed)
    assert retirement.retire(legacy['root'], sha(legacy['path']))['local_workloads'] == 'QUIESCENT'
    assert not (legacy['root']/'signal-intent.json').exists()


def test_missing_domain_with_live_pid_refuses(legacy, monkeypatch):
    prepare(legacy)
    monkeypatch.setattr(retirement, 'group_read', lambda *args: (_ for _ in ()).throw(FileNotFoundError()))
    with pytest.raises(ValueError, match='LIVE_DOMAIN_DISAPPEARED'):
        retirement.retire(legacy['root'], sha(legacy['path']))
    assert legacy['process'].poll() is None
