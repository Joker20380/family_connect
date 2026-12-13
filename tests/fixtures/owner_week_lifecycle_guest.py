"""Private one-guest qualification agent, reachable only over virtio serial."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


ROOT = Path('/opt/lifecycle-qualification')


def probe():
    assert Path('/proc/1/comm').read_text().strip() == 'systemd'
    assert os.uname().release == '6.1.0-53-amd64'
    assert sorted(path.name for path in Path('/sys/class/net').iterdir()) == ['lo']
    trace = Path('/sys/kernel/tracing')
    if not (trace / 'trace').exists():
        subprocess.run(['mount', '-t', 'tracefs', 'tracefs', str(trace)], check=True, timeout=5)
    instance = trace / 'instances' / 'fc-lifecycle-probe'
    instance.mkdir()
    result = dict(kernel=os.uname().release, boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                  pid1=Path('/proc/1/comm').read_text().strip(), interfaces=['lo'], events={})
    try:
        (instance / 'tracing_on').write_text('0')
        (instance / 'trace_clock').write_text('mono')
        result['clock'] = (instance / 'trace_clock').read_text()
        result['cpumask'] = (instance / 'tracing_cpumask').read_text().strip()
        result['buffer_size_kb'] = (instance / 'buffer_size_kb').read_text().strip()
        for name in ('sched_process_fork', 'sched_process_exec', 'sched_process_exit'):
            event = instance / 'events/sched' / name
            result['events'][name] = dict(format=(event / 'format').read_text(),
                                          filter=(event / 'filter').read_text())
            (event / 'enable').write_text('1')
        result['before'] = {path.parent.name: path.read_text() for path in (instance / 'per_cpu').glob('cpu*/stats')}
        (instance / 'tracing_on').write_text('1')
        (instance / 'trace_marker').write_text('FC_PROBE_BEGIN')
        subprocess.run(['/usr/bin/true'], check=True, timeout=3)
        (instance / 'trace_marker').write_text('FC_PROBE_END')
        (instance / 'tracing_on').write_text('0')
        result['trace'] = (instance / 'trace').read_text()
        result['after'] = {path.parent.name: path.read_text() for path in (instance / 'per_cpu').glob('cpu*/stats')}
        result['available_options'] = (instance / 'trace_options').read_text().splitlines()
        result['reader_error'] = None
        return result
    finally:
        (instance / 'tracing_on').write_text('0')
        instance.rmdir()


def main():
    os.umask(0o077)
    assert (ROOT / 'scope').read_text() == 'TECHNICAL_ONLY_NO_AUTHORITY'
    subprocess.run(['/usr/sbin/modprobe', 'virtio_console'], check=True, timeout=5)
    channel = None
    deadline = time.monotonic() + 30
    while channel is None and time.monotonic() < deadline:
        for port in Path('/sys/class/virtio-ports').glob('*'):
            if (port / 'name').read_text().strip() == 'fc.lifecycle':
                channel = Path('/dev') / port.name
        time.sleep(0.1)
    assert channel is not None
    with channel.open('r+b', buffering=0) as stream:
        while True:
            raw = stream.readline(1048576)
            if not raw:
                time.sleep(0.1)
                continue
            try:
                request = json.loads(raw)
                action = request['action']
                if action == 'hello':
                    result = dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                                  kernel=os.uname().release, pid1=Path('/proc/1/comm').read_text().strip())
                elif action == 'probe':
                    result = probe()
                elif action == 'qualify':
                    source = request['source'].encode()
                    assert hashlib.sha256(source).hexdigest() == request['sha256']
                    destination = ROOT / ('qualification-' + request['sha256'] + '.py')
                    destination.write_bytes(source)
                    run = subprocess.run(['/usr/bin/python3.14', '-B', str(destination)],
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
                    assert len(run.stdout) + len(run.stderr) < 524288
                    result = dict(code=run.returncode, stdout=run.stdout.decode(), stderr=run.stderr.decode())
                elif action == 'shutdown':
                    os.sync()
                    result = dict(flushed=True)
                else:
                    raise ValueError('UNKNOWN_ACTION')
                response = dict(ok=True, result=result)
            except Exception as error:
                response = dict(ok=False, error_type=type(error).__name__, error=str(error))
            encoded = json.dumps(response).encode() + b'\n'
            offset = 0
            while offset < len(encoded):
                written = stream.write(encoded[offset:offset + 4096])
                if written is None or written <= 0:
                    raise OSError('QUALIFICATION_SERIAL_WRITE_INCOMPLETE')
                offset += written
            if request['action'] == 'shutdown':
                subprocess.Popen(['systemctl', 'poweroff'])
                break


if __name__ == '__main__':
    main()
