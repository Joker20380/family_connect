import copy
import json
from pathlib import Path

import pytest

from scripts import owner_week_lifecycle_reader as reader


def document():
    raw = ''.join([
        ' collector-10 [000] ..... 1.000000: tracing_mark_write: FC_test_BEGIN\n',
        ' collector-10 [000] ..... 1.100000: sched_process_fork: comm=collector pid=10 child_comm=collector child_pid=20\n',
        ' helper-20 [000] ..... 1.200000: sched_process_exec: filename=/usr/bin/true pid=20 old_pid=20\n',
        ' helper-20 [000] ..... 1.300000: sched_process_exit: comm=helper pid=20 prio=120\n',
        ' collector-10 [000] ..... 1.400000: tracing_mark_write: FC_test_END\n'])
    events = ['sched_process_fork', 'sched_process_exec', 'sched_process_exit']
    config = dict(clock='[mono]', cpu_mask='1', online='0', buffer_kb='1024',
        formats=json.loads((Path(__file__).parent / 'fixtures/owner_week_lifecycle_formats.json').read_text()),
        filters={name: 'none' for name in events},
        enabled={name: '1' for name in events})
    executable = dict(device=1, inode=2, size=3, sha256='a' * 64)
    files = [dict(tid=20, executable=executable, source='FAN_OPEN_EXEC_FD', observed_ns=1250000000)]
    stats = {'entries': '0', 'overrun': '0', 'commit overrun': '0', 'dropped events': '0', 'read events': '0'}
    return dict(schema='guest-lifecycle-v1', operation='test', kernel='6.1.0-53-amd64',
        clock_ticks_per_second=100,
        boot='01234567-0123-0123-0123-012345678901', boot_after='01234567-0123-0123-0123-012345678901',
        reader_exited=True, final_drain=True, errors=[], active_before_close='1',
        start_before_ns=999000000, ready_ns=1001000000, close_before_ns=1399000000, closed_ns=1401000000,
        config=config, config_after=copy.deepcopy(config), trace=raw, trace_sha256=reader.digest(raw),
        files=files, files_sha256=reader.digest(files), before={'cpu0': stats},
        after={'cpu0': dict(stats, **{'read events': '5'})},
        seed_tasks=[dict(tid=10, ppid=1, tgid=10, starttime='12', cgroup='0::/fixture')],
        checks=[dict(at_ns=1050000000, tracing_on='1', configuration_sha256=reader.digest(config))])


def validate(value):
    return reader.reconcile(value, [20], [dict(device=1, inode=2, size=3, sha256='a' * 64)])


def issuance_document(parent, child, boot, operation):
    value = document()
    image = parent['executable']
    value.update(operation=operation, boot=boot, boot_after=boot, start_before_ns=1490000000,
        ready_ns=1510000000, close_before_ns=15005000000, closed_ns=15020000000,
        seed_tasks=[dict(tid=1, ppid=0, tgid=1, starttime='1', cgroup='0::/init.scope'),
                    dict(tid=99, ppid=1, tgid=99, starttime='100', cgroup='0::/observer')])
    value['trace'] = ''.join([
        f' observer-99 [000] ..... 1.500000: tracing_mark_write: FC_{operation}_BEGIN\n',
        ' systemd-1 [000] ..... 9.100000: sched_process_fork: comm=systemd pid=1 child_comm=systemd child_pid=100\n',
        ' python-100 [000] ..... 9.105000: sched_process_exec: filename=/venv/python pid=100 old_pid=100\n',
        ' python-100 [000] ..... 9.200000: sched_process_fork: comm=python pid=100 child_comm=python child_pid=101\n',
        ' python-101 [000] ..... 9.205000: sched_process_exec: filename=/venv/python pid=101 old_pid=101\n',
        ' python-101 [000] ..... 10.900000: sched_process_exit: comm=python pid=101 prio=120\n',
        ' python-100 [000] ..... 10.990000: sched_process_exit: comm=python pid=100 prio=120\n',
        f' observer-99 [000] ..... 15.010000: tracing_mark_write: FC_{operation}_END\n'])
    value['trace_sha256'] = reader.digest(value['trace'])
    value['files'] = [dict(tid=process['pid'], executable=image, source='FAN_OPEN_EXEC_FD',
                           observed_ns=process['observed_monotonic_ns']) for process in (parent, child)]
    value['files_sha256'] = reader.digest(value['files'])
    value['after']['cpu0']['read events'] = '8'
    value['checks'] = [dict(at_ns=stamp, tracing_on='1', configuration_sha256=reader.digest(value['config']))
                       for stamp in range(1600000000, 15000000000, 500000000)]
    return value


def test_complete_helper_not_filename_authority():
    value = document()
    assert validate(value)['result'] == 'PASS'
    value['files'][0]['executable']['sha256'] = 'b' * 64
    value['files_sha256'] = reader.digest(value['files'])
    with pytest.raises(ValueError, match='EXECUTABLE_NOT_APPROVED'):
        validate(value)


@pytest.mark.parametrize('defect', ['trace-digest', 'files-digest', 'missing-fd', 'unrelated-fd', 'fd-source',
    'loss', 'commit-loss', 'dropped', 'undrained', 'reader-live', 'reader-error', 'drain-false', 'drain-integer',
    'count', 'cpu', 'filter', 'disabled', 'boot', 'early-off', 'check-gap', 'check-disabled', 'root',
    'missing-fork', 'missing-exec', 'missing-exit', 'unknown-line', 'old-pid', 'order', 'missing-end'])
def test_independent_mutations_rejected(defect):
    value = document()
    if defect == 'trace-digest': value['trace_sha256'] = 'f' * 64
    elif defect == 'files-digest': value['files_sha256'] = 'f' * 64
    elif defect == 'missing-fd': value['files'].clear()
    elif defect == 'unrelated-fd': value['files'][0]['tid'] = 99
    elif defect == 'fd-source': value['files'][0]['source'] = 'FILENAME_ONLY'
    elif defect == 'loss': value['after']['cpu0']['overrun'] = '1'
    elif defect == 'commit-loss': value['after']['cpu0']['commit overrun'] = '1'
    elif defect == 'dropped': value['after']['cpu0']['dropped events'] = '1'
    elif defect == 'undrained': value['after']['cpu0']['entries'] = '1'
    elif defect == 'reader-live': value['reader_exited'] = False
    elif defect == 'reader-error': value['errors'] = ['reader lost']
    elif defect == 'drain-false': value['final_drain'] = False
    elif defect == 'drain-integer': value['final_drain'] = 1
    elif defect == 'count': value['after']['cpu0']['read events'] = '4'
    elif defect == 'cpu': value['config']['online'] = '0-1'
    elif defect == 'filter': value['config']['filters']['sched_process_exec'] = 'pid == 20'
    elif defect == 'disabled': value['config']['enabled']['sched_process_exec'] = '0'
    elif defect == 'boot': value['boot_after'] = 'foreign'
    elif defect == 'early-off': value['active_before_close'] = '0'
    elif defect == 'check-gap': value['checks'].clear()
    elif defect == 'check-disabled': value['checks'][0]['tracing_on'] = '0'
    elif defect == 'root': value['seed_tasks'][0]['tid'] = 99
    elif defect.startswith('missing-'):
        kind = {'missing-fork': 'sched_process_fork', 'missing-exec': 'sched_process_exec',
                'missing-exit': 'sched_process_exit', 'missing-end': 'FC_test_END'}[defect]
        value['trace'] = ''.join(line + '\n' for line in value['trace'].splitlines() if kind not in line)
    elif defect == 'unknown-line': value['trace'] += 'lost events\n'
    elif defect == 'old-pid': value['trace'] = value['trace'].replace('old_pid=20', 'old_pid=21')
    elif defect == 'order': value['trace'] = value['trace'].replace('1.300000', '1.050000')
    if defect != 'files-digest': value['files_sha256'] = reader.digest(value['files'])
    if defect != 'trace-digest': value['trace_sha256'] = reader.digest(value['trace'])
    with pytest.raises(ValueError):
        validate(value)


def test_extra_exec_identical_pid_argv_not_deduplicated():
    value = document()
    lines = value['trace'].splitlines(keepends=True)
    lines.insert(3, lines[2].replace('1.200000', '1.250000'))
    value['trace'] = ''.join(lines)
    value['trace_sha256'] = reader.digest(value['trace'])
    value['after']['cpu0']['read events'] = '6'
    with pytest.raises(ValueError, match='ADDITIONAL_EXECUTION'):
        validate(value)


def test_fork_exit_without_exec_is_positive_evidence():
    value = document()
    value['trace'] = ''.join(line + '\n' for line in value['trace'].splitlines() if 'sched_process_exec' not in line)
    value['trace_sha256'] = reader.digest(value['trace'])
    value['files'] = []
    value['files_sha256'] = reader.digest([])
    value['after']['cpu0']['read events'] = '4'
    assert validate(value)['relevant'][0]['kind'] == 'FORK_EXIT_NO_EXEC'


def test_json_roundtrip_has_same_independent_verdict():
    assert validate(json.loads(json.dumps(document())))['result'] == 'PASS'


@pytest.mark.parametrize('defect', [None, 'hidden-python', 'missing-fd', 'unresolved-loader'])
def test_unobserved_sibling_needs_independent_executable_binding(defect):
    value = document()
    extra = ''.join([
        ' collector-10 [000] ..... 1.310000: sched_process_fork: comm=collector pid=10 child_comm=collector child_pid=30\n',
        ' helper-30 [000] ..... 1.320000: sched_process_exec: filename=/irrelevant pid=30 old_pid=30\n',
        ' helper-30 [000] ..... 1.330000: sched_process_exit: comm=helper pid=30 prio=120\n'])
    value['trace'] = value['trace'].replace(' collector-10 [000] ..... 1.400000:', extra + ' collector-10 [000] ..... 1.400000:')
    value['trace_sha256'] = reader.digest(value['trace'])
    value['after']['cpu0']['read events'] = '8'
    target = value['files'][0]['executable']
    foreign = dict(target, inode=77, sha256='b' * 64)
    if defect == 'hidden-python':
        foreign['sha256'] = target['sha256']
    if defect != 'missing-fd':
        value['files'].append(dict(value['files'][0], tid=30, executable=foreign))
    if defect == 'unresolved-loader':
        value['files'].append(dict(value['files'][0], tid=30, executable=dict(foreign, sha256='c' * 64)))
    value['files_sha256'] = reader.digest(value['files'])
    arguments = dict(python_pids=[20], python_identity=target)
    if defect:
        with pytest.raises(ValueError, match='UNOBSERVED_PYTHON|FOREIGN_EXEC_UNKNOWN'):
            reader.reconcile(value, [20], [target], **arguments)
    else:
        result = reader.reconcile(value, [20], [target], **arguments)
        assert result['independent_executions'][0]['pid'] == 30


def test_loader_fd_is_required_from_elf_catalog():
    value = document()
    loader = dict(device=1, inode=7, size=9, sha256='d' * 64)
    value['files'].append(dict(value['files'][0], executable=loader))
    value['files_sha256'] = reader.digest(value['files'])
    arguments = dict(interpreter_map={'a' * 64: loader})
    allowed = [dict(device=1, inode=2, size=3, sha256='a' * 64)]
    assert reader.reconcile(value, [20], allowed, **arguments)['result'] == 'PASS'
    value['files'][1]['executable'] = dict(loader, sha256='e' * 64)
    value['files_sha256'] = reader.digest(value['files'])
    with pytest.raises(ValueError, match='INTERPRETER_MISMATCH'):
        reader.reconcile(value, [20], allowed, **arguments)


@pytest.mark.parametrize('defect', ['digest', 'size', 'bool-size', 'truncated', 'trailing', 'schema'])
def test_compressed_evidence_is_bounded_and_sealed(defect):
    import base64
    from scripts.owner_week_lifecycle import pack
    original = document()
    envelope = pack(original)
    assert reader.unpack(envelope) == original
    if defect == 'digest': envelope['sha256'] = 'f' * 64
    elif defect == 'size': envelope['bytes'] += 1
    elif defect == 'bool-size': envelope['bytes'] = True
    elif defect == 'truncated': envelope['gzip_base64'] = envelope['gzip_base64'][:-4]
    elif defect == 'trailing': envelope['gzip_base64'] = base64.b64encode(base64.b64decode(envelope['gzip_base64']) + b'extra').decode()
    elif defect == 'schema': envelope['schema'] = 'unknown'
    with pytest.raises((ValueError, KeyError)):
        reader.unpack(envelope)


def test_unattributed_kernel_file_must_not_be_dropped():
    value = document()
    value['files'].append(dict(value['files'][0], tid=999))
    value['files_sha256'] = reader.digest(value['files'])
    with pytest.raises(ValueError, match='EXEC_FILE_WITHOUT_TASK'):
        validate(value)


def test_reused_pid_is_not_an_original_process():
    value = document()
    lines = value['trace'].splitlines(keepends=True)
    lines[-1:-1] = [lines[1].replace('1.100000', '1.310000'), lines[3].replace('1.300000', '1.350000')]
    value['trace'] = ''.join(lines)
    value['trace_sha256'] = reader.digest(value['trace'])
    value['after']['cpu0']['read events'] = str(len(lines))
    with pytest.raises(ValueError, match='ROOT_UNKNOWN_OR_REUSED'):
        validate(value)


@pytest.mark.parametrize('defect', [None, 'prefix-file', 'parent', 'extra-exec', 'swapped-files'])
def test_systemd_executor_is_a_specific_prefix_not_extra_python(defect):
    value = document()
    value['seed_tasks'].append(dict(tid=1, ppid=0, tgid=1, starttime='1', cgroup='0::/init.scope'))
    lines = value['trace'].splitlines(keepends=True)
    if defect != 'parent':
        lines[1] = lines[1].replace('collector-10', 'systemd-1').replace('pid=10 ', 'pid=1 ')
    lines.insert(2, ' executor-20 [000] ..... 1.150000: sched_process_exec: filename=/proc/self/fd/7 pid=20 old_pid=20\n')
    if defect == 'extra-exec':
        lines.insert(3, lines[2].replace('1.150000', '1.160000'))
    value['trace'] = ''.join(lines)
    value['trace_sha256'] = reader.digest(value['trace'])
    value['after']['cpu0']['read events'] = str(len(lines))
    executable = value['files'][0]['executable']
    prefix = dict(executable=dict(device=1, inode=8, size=6, sha256='d' * 64), interpreter=None)
    value['files'].insert(0, dict(value['files'][0], executable=dict(prefix['executable'])))
    if defect == 'prefix-file': value['files'][0]['executable']['sha256'] = 'f' * 64
    elif defect == 'swapped-files': value['files'].reverse()
    value['files_sha256'] = reader.digest(value['files'])
    def checked():
        return reader.reconcile(value, [20], [executable], python_pids=[20], python_identity=executable,
                                launcher_prefix=prefix)
    if defect is None:
        assert checked()['result'] == 'PASS'
    else:
        with pytest.raises(ValueError):
            checked()


def test_exited_zombie_requires_same_birth_and_complete_history():
    from scripts.owner_week_process_evidence import resolve_lifecycle_event
    value = document()
    result = validate(value)
    nodes = reader.graph(value)
    kinds = {entry['pid']: entry['kind'] for entry in result['relevant']}
    state = dict(pid=20, boot_id=value['boot'], starttime='110', observation_start_ns=1350000000)
    event = dict(kind='UNRESOLVED_READ', pid=20, boot_id=value['boot'], reason='FileNotFoundError',
                 observed_monotonic_ns=1360000000, states=[state])
    assert resolve_lifecycle_event(event, value, nodes, kinds, {20}, dict(executable=None))
    state['starttime'] = '900'
    assert not resolve_lifecycle_event(event, value, nodes, kinds, {20}, dict(executable=None))
