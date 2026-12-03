import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import threading

import pytest

from scripts import ru_attribution_recorder as recorder


class Producer:
    def __init__(self, path, mode='burst', count=5001):
        self.payload = b''.join(f'E {index} 0 {index} {21 if index == count - 1 else 20} 0 0 0 0 0 0 0\n'.encode()
                                for index in range(count))
        self.payload_path = path / 'burst'
        self.payload_path.write_bytes(self.payload)
        self.mode = mode
        self.messages = []
        self.errors = []
        self.events = {phase: threading.Event() for phase in ('ready', 'prefix', 'completed', 'exit')}

    def __enter__(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='fc-recorder-')
        self.address = str(Path(self.temporary.name) / 'control')
        self.server = socket.socket(socket.AF_UNIX)
        self.server.settimeout(8)
        self.server.bind(self.address)
        self.server.listen(1)
        self.connection = None
        self.thread = threading.Thread(target=self.receive)
        self.thread.start()
        return self

    def receive(self):
        try:
            self.connection, _ = self.server.accept()
            self.connection.settimeout(8)
            with self.connection.makefile('rb') as stream:
                while True:
                    raw = stream.readline(2049)
                    if not raw:
                        break
                    assert len(raw) <= 2048 and len(self.messages) < 4
                    value = json.loads(raw)
                    self.messages.append(value)
                    self.events[value['phase']].set()
                    if value['phase'] == 'ready':
                        self.connection.sendall(b'G')
        except Exception as error:
            self.errors.append(type(error).__name__)

    def wait(self, phase):
        assert self.events[phase].wait(4), (phase, self.messages, self.errors)

    def command(self):
        return [sys.executable, '-u', str(Path(__file__).parent / 'fixtures/recorder_burst.py'),
                self.address, str(self.payload_path), self.mode]

    def __exit__(self, kind, value, traceback):
        self.thread.join(1)
        if self.connection is not None:
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.connection.close()
        self.server.close()
        self.thread.join(8)
        self.temporary.cleanup()
        print('RECORDER_PRODUCER ' + json.dumps(dict(messages=self.messages, errors=self.errors,
                                                    receiver_stopped=not self.thread.is_alive())), flush=True)
        assert not self.thread.is_alive()
        if self.messages:
            with pytest.raises(ProcessLookupError):
                os.kill(self.messages[0]['pid'], 0)
        if kind is None:
            assert not self.errors


def diagnostic(value):
    print('RECORDER_DIAGNOSTIC ' + json.dumps(value, sort_keys=True), flush=True)


def test_confirmed_full_burst(tmp_path):
    with Producer(tmp_path) as producer:
        result = recorder.record(producer.command(), tmp_path / 'failure', 5, diagnostic=diagnostic)
        producer.wait('completed')
        complete = next(item for item in producer.messages if item['phase'] == 'completed')
        assert complete['completed'] and complete['written'] == len(producer.payload)
        assert complete['written_sha256'] == hashlib.sha256(producer.payload).hexdigest()
        assert result['events_seen'] == result['wire_records'] == 5001
        assert result['evicted'] == 905 and len(result['events']) == 4096
        assert result['stdout_bytes'] == len(producer.payload)
        assert result['diagnostic']['pipe_eof'] == dict(stdout=True, stderr=True)
        assert result['drain_complete'] and result['end_marker'] and not result['partial_line_bytes']
        assert result['child_returncode'] == 0 and not result['forced'] and result['budget_ok']
        assert result['stderr_bytes'] == 10
        assert result['stderr_sha256'] == hashlib.sha256(b'test error').hexdigest()
        assert not result['complete'] and len(result['batches']) <= 60


@pytest.mark.parametrize('stop', ['requested', 'duration', 'batch'])
def test_unfinished_prefix_has_actual_not_planned_count(tmp_path, monkeypatch, stop):
    with Producer(tmp_path, 'prefix') as producer:
        def prefix_ready():
            producer.wait('prefix')
            if stop == 'batch':
                monkeypatch.setattr(recorder, 'CPU_LIMIT', 0)

        result = recorder.record(producer.command(), tmp_path / 'failure', 5,
            ready=prefix_ready,
            stop_requested=lambda: stop == 'requested' and producer.events['prefix'].is_set(),
            diagnostic=diagnostic)
        producer.wait('exit')
        final = producer.messages[-1]
        assert final['interrupted'] and not final['completed'] and final['written'] < final['planned']
        assert result['stdout_bytes'] == final['written']
        assert result['events_seen'] == 128 and not result['end_marker']
        assert result['eof'] and result['child_returncode'] == 0 and not result['forced']
        assert not result['complete'] and not result['drain_complete']
        expected = dict(requested='SIGTERM', duration='duration', batch='batch_cost_limit')[stop]
        assert result['diagnostic']['first_stop_trigger']['reason'] == expected
        assert result['diagnostic']['stop_actions'][0]['signal'] == 'SIGINT'


def test_completed_write_tail_in_pipe_survives_stop(tmp_path):
    with Producer(tmp_path, 'tail', count=100) as producer:
        observed = []
        def prefix():
            producer.wait('ready')
            producer.connection.sendall(b'T')
            producer.wait('completed')
            observed.append('all written before prefix consumed')
        result = recorder.record(producer.command(), tmp_path / 'failure', 5, ready=prefix,
            stop_requested=lambda: bool(observed), diagnostic=diagnostic)
        assert observed and result['events_seen'] == 100
        assert result['stdout_bytes'] == len(producer.payload)
        assert result['drain_complete'] and result['complete'] and not result['forced']
        assert result['diagnostic']['first_stop_trigger']['reason'] == 'SIGTERM'


def test_forced_stop_preserves_first_trigger(tmp_path, monkeypatch):
    monkeypatch.setattr(recorder, 'STOP_SECONDS', 2.2)
    with Producer(tmp_path, 'forced') as producer:
        result = recorder.record(producer.command(), tmp_path / 'failure', 5,
            ready=lambda: producer.wait('prefix'), stop_requested=lambda: producer.events['prefix'].is_set(),
            diagnostic=diagnostic)
        detail = result['diagnostic']
        assert detail['first_stop_trigger']['reason'] == 'SIGTERM'
        assert [(item['signal'], item['stage']) for item in detail['stop_actions'][:2]] == [
            ('SIGINT', 'stop'), ('SIGKILL', 'drain_deadline')]
        assert all(item['signal'] == 'SIGKILL' and item['stage'] == 'cleanup'
                   for item in detail['stop_actions'][2:])
        assert result['child_returncode'] == -signal.SIGKILL and result['forced']
        assert not result['drain_complete'] and result['stop_elapsed'] < 1


def test_exception_emits_bounded_vector_and_reaps_child(tmp_path):
    receipts = []
    with Producer(tmp_path, 'prefix') as producer:
        def fail():
            producer.wait('prefix')
            raise RuntimeError('synthetic callback')
        with pytest.raises(RuntimeError, match='synthetic callback'):
            recorder.record(producer.command(), tmp_path / 'failure', 5, ready=fail,
                            diagnostic=receipts.append)
        assert len(receipts) == 1 and receipts[0]['forced']
        assert receipts[0]['first_stop_trigger']['reason'] == 'exception'
        assert receipts[0]['child_returncode'] == -signal.SIGKILL
        assert len(json.dumps(receipts[0])) < 4096


def test_diagnostic_failure_does_not_replace_primary_exception(tmp_path):
    def fail():
        raise RuntimeError('primary')
    def export(value):
        raise OSError('export')
    with pytest.raises(RuntimeError, match='primary'):
        recorder.record([sys.executable, '-c', "print('E 1 0 1 20 0 0 0 0 0 0 0',flush=True)"],
                        tmp_path / 'failure', 5, ready=fail, diagnostic=export)


def test_first_trigger_not_replaced_by_later_guard(tmp_path, monkeypatch):
    with Producer(tmp_path, count=100) as producer:
        def error(raw):
            monkeypatch.setattr(recorder, 'CPU_LIMIT', 0)
        result = recorder.record(producer.command(), tmp_path / 'failure', 5,
                                 error_received=error, diagnostic=diagnostic)
        assert result['diagnostic']['first_stop_trigger']['reason'] == 'tracer_error'
        assert result['stop_reason'] == 'batch_cost_limit' and not result['budget_ok']
        assert result['diagnostic']['guard_violations']


def test_partial_tail_is_visible_without_payload(tmp_path):
    result = recorder.record([sys.executable, '-c', "print('E 1 0 1 21 0 0 0 0 0 0 0',end='')"],
                             tmp_path / 'failure', 5, diagnostic=diagnostic)
    assert result['eof'] and result['partial_line_bytes'] > 0 and not result['drain_complete']
    assert result['diagnostic']['pipe_eof'] == dict(stdout=True, stderr=True)
    assert 'E 1 0' not in json.dumps(result['diagnostic'])
