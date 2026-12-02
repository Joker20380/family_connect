import os
from pathlib import Path
import signal
import sys
from types import SimpleNamespace

import pytest

from scripts import control_ha_support_replace as replacement
from scripts import control_ha_support_settlement as settlement
from scripts import package_support_capture
from scripts.control_ha_initial import read, save
from tests.test_support_lifecycle import launch, assert_finished, wait_for


@pytest.fixture(autouse=True)
def exact_close(monkeypatch):
    monkeypatch.setenv('FC_TEST_SETTLEMENT_EXACT_CLOSE', '1')


def attach(process, tmp_path):
    archive = os.environ.get('FC_TEST_SUPPORT_ARCHIVE')
    if not archive:
        pytest.skip('exact accepted archive required')
    gate = tmp_path/'gate'
    participant = tmp_path/'participant'
    participant.mkdir(mode=0o700)
    recovery = tmp_path/'recovery'
    recovery.mkdir(mode=0o700)
    binding = replacement.admission.binding(process.pid)
    save(recovery/'plan.json', dict(observed=dict(local=dict(binding=binding))))
    baseline_pins = package_support_capture.contract(Path(__file__).resolve().parents[1])['baseline']
    previous = SimpleNamespace(participant=participant, baseline_variant=None,
        plan=dict(gate=str(gate), gate_pins=replacement.pins(gate), baseline_pins=baseline_pins,
        uid=os.getuid(), gid=os.getgid(), artifact=archive, baseline=os.environ['FC_TEST_SUPPORT_BASELINE']))
    directory = settlement.stage(previous, recovery, 'a'*64, settlement.inventory(previous.plan))
    sys.remote_exec(process.pid, str(directory/'invoke.py'))
    wait_for(lambda:(directory/'ready.json').exists() or process.poll() is not None, seconds=5)
    assert process.poll() is None
    return directory, previous


def test_attach_to_existing_v1_lifetime_and_observe_normal_terminal(launch, tmp_path):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    directory, previous = attach(process, tmp_path)
    ready = read(directory/'ready.json')
    original = settlement.file_pin(tmp_path/'gate/pending'/ready['marker'])
    assert ready['pin'] == original
    sys.remote_exec(process.pid, str(directory/'invoke.py'))
    process.terminate()
    assert_finished(process, tmp_path)
    terminal = read(directory/'terminal.json')
    assert terminal == dict(ready=ready, outcome='OWNED_WORK_DRAINED_AND_STORE_CLOSED')
    assert read(directory/'unlinked.json') == dict(ready=ready, terminal_sha256=settlement.checksum(directory/'terminal.json'))
    assert not (tmp_path/'gate/pending'/ready['marker']).exists()


@pytest.mark.parametrize('mode', ['exchange', 'exchange-failure', 'runtime-async'])
def test_witness_waits_for_descendants_and_does_not_settle_caught_failure(launch, tmp_path, mode):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch(mode)
    directory, previous = attach(process, tmp_path)
    process.terminate()
    wait_for(lambda:not (tmp_path/'worker.sock').exists())
    assert not (directory/'terminal.json').exists()
    assert process.poll() is None
    (tmp_path/'release').touch()
    assert_finished(process, tmp_path, committed=mode.startswith('exchange'))
    assert (directory/'unlinked.json').exists()
    if mode == 'exchange-failure':
        from control.capture_gate import Gate, GateError
        assert settlement.inventory(previous.plan)
        with pytest.raises(GateError, match='UNSETTLED_OPERATION'):
            with Gate(tmp_path/'gate').drain(.2):
                pytest.fail('child uncertainty was erased')


def test_caught_failure_in_the_owned_operation_remains_uncertain(launch, tmp_path):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    directory, previous = attach(process, tmp_path)
    probe = tmp_path/'caught.py'
    probe.write_text('from control.capture_gate import external_operation\n'
                     'try:\n with external_operation():raise TimeoutError("synthetic")\n'
                     'except TimeoutError:pass\n')
    sys.remote_exec(process.pid, str(probe))
    process.terminate()
    assert_finished(process, tmp_path)
    assert not (directory/'terminal.json').exists()
    ready = read(directory/'ready.json')
    assert settlement.inventory(previous.plan)[ready['marker']] == ready['pin']


def test_witness_never_settles_sigkill(launch, tmp_path):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    directory, previous = attach(process, tmp_path)
    ready = read(directory/'ready.json')
    process.kill()
    assert process.wait(10) == -signal.SIGKILL
    assert not (directory/'terminal.json').exists()
    assert settlement.file_pin(tmp_path/'gate/pending'/ready['marker']) == ready['pin']


@pytest.mark.parametrize('fault', ['marker-inode', 'marker-rewrite', 'gate-inode', 'ready-marker', 'ready-process', 'ready-extra'])
def test_terminal_rejects_substitution_without_unlink(launch, tmp_path, fault):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    directory, previous = attach(process, tmp_path)
    ready = read(directory/'ready.json')
    marker = tmp_path/'gate/pending'/ready['marker']
    if fault == 'marker-inode':
        marker.rename(marker.with_name('retained-original'))
        marker.write_bytes(b'family-connect/capture-operation/v1\n')
        marker.chmod(0o600)
    elif fault == 'marker-rewrite':
        marker.write_bytes(marker.read_bytes())
    elif fault == 'gate-inode':
        (tmp_path/'gate').rename(tmp_path/'retained-gate')
        from control.capture_gate import initialize
        initialize(tmp_path/'gate')
        marker.write_bytes(b'family-connect/capture-operation/v1\n')
        marker.chmod(0o600)
    else:
        if fault == 'ready-marker':
            ready['marker'] = 'f'*32
        elif fault == 'ready-process':
            ready['binding']['pid'] += 1
        else:
            ready['extra'] = True
        save(directory/'ready.json', ready, replace=True)
    process.terminate()
    assert process.wait(10) != 0
    assert marker.exists()
    assert not (directory/'terminal.json').exists()
    assert not (directory/'unlinked.json').exists()


def test_foreign_same_body_marker_remains_protected(launch, tmp_path):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    foreign = tmp_path/'gate/pending'/('f'*32)
    foreign.write_bytes(b'family-connect/capture-operation/v1\n')
    foreign.chmod(0o600)
    before = settlement.file_pin(foreign)
    directory, previous = attach(process, tmp_path)
    assert read(directory/'ready.json')['marker'] != foreign.name
    process.terminate()
    assert_finished(process, tmp_path)
    assert settlement.file_pin(foreign) == before
    assert set(settlement.inventory(previous.plan)) == {foreign.name}


@pytest.mark.parametrize('point', ['before-terminal', 'after-terminal', 'after-unlink'])
def test_death_between_terminal_evidence_and_unlink_is_not_settlement(launch, tmp_path, point):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    directory, previous = attach(process, tmp_path)
    probe = tmp_path/'fault.py'
    acknowledged = tmp_path/'fault-installed'
    probe.write_text('import os\nfrom pathlib import Path\n'
        'namespace=os.unlink.__globals__\noriginal=namespace["write"]\n'
        f'point={point!r}\n'
        'def interrupted(path,value):\n'
        ' if point=="before-terminal" and path.name=="terminal.json":os._exit(79)\n'
        ' if point=="after-unlink" and path.name=="unlinked.json":os._exit(79)\n'
        ' original(path,value)\n'
        ' if point=="after-terminal" and path.name=="terminal.json":os._exit(79)\n'
        'namespace["write"]=interrupted\n'+f'Path({str(acknowledged)!r}).touch()\n')
    sys.remote_exec(process.pid, str(probe))
    wait_for(acknowledged.exists)
    process.terminate()
    assert process.wait(10) == 79
    assert not (directory/'unlinked.json').exists()
    assert (directory/'terminal.json').exists() == (point != 'before-terminal')
    ready = read(directory/'ready.json')
    assert (tmp_path/'gate/pending'/ready['marker']).exists() == (point != 'after-unlink')
    with pytest.raises(FileNotFoundError):
        settlement.terminal(directory, read(directory/'request.json'))


def test_controller_death_does_not_prevent_worker_terminal_evidence(launch, tmp_path):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('exchange')
    wait_for(lambda:(tmp_path/'child-pid').exists())
    directory, previous = attach(process, tmp_path)
    controller = os.fork()
    if controller == 0:
        os.kill(process.pid, signal.SIGTERM)
        os._exit(81)
    waited, status = os.waitpid(controller, 0)
    assert waited == controller and os.waitstatus_to_exitcode(status) == 81
    wait_for(lambda:not (tmp_path/'worker.sock').exists())
    assert process.poll() is None and not (directory/'terminal.json').exists()
    (tmp_path/'release').touch()
    assert_finished(process, tmp_path, committed=True)
    result = settlement.terminal(directory, read(directory/'request.json'))
    assert settlement.terminal(directory, read(directory/'request.json')) == result


def test_partial_stage_refuses_without_injection(launch, tmp_path, monkeypatch):
    if not os.environ.get('FC_TEST_SUPPORT_ARCHIVE'):
        pytest.skip('exact accepted archive required')
    process = launch('idle')
    directory, previous = attach(process, tmp_path)
    monkeypatch.setattr(sys, 'remote_exec', lambda *args:pytest.fail('readback injected code'))
    (directory/'admission.py').rename(directory/'retained-admission.py')
    with pytest.raises(FileNotFoundError):
        settlement.stage(previous, tmp_path/'recovery', 'a'*64, settlement.inventory(previous.plan), create=False)
    process.kill()
    process.wait(10)
