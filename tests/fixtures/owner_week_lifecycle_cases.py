"""Disposable bounded A-J runtime cases; run only inside the qualification guest."""

import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.owner_week_lifecycle import Collector, file_identity, executable_catalog
from scripts.owner_week_lifecycle_reader import reconcile
from scripts import owner_week_lifecycle_reader as reader
from scripts import owner_week_process_evidence as processes


def image(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        return file_identity(descriptor)
    finally:
        os.close(descriptor)


def child(mode):
    if mode == 'controller' or mode == 'final':
        time.sleep(.15)
    elif mode == 'launcher':
        time.sleep(.15)
        subprocess.run([sys.executable, '-B', __file__, 'controller'], check=True)
        time.sleep(.1)
    elif mode == 'repeat':
        time.sleep(.15)
        os.execv(sys.executable, [sys.executable, '-B', __file__, 'final'])
    elif mode == 'same':
        target = Path('/opt/lifecycle-qualification/same-' + str(os.getpid()))
        before = dict(pid=os.getpid(), starttime=Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19],
                      argv=sys.argv)
        if target.exists():
            previous = json.loads(target.read_text())
            assert previous == before
            target.with_suffix('.confirmed.json').write_text(json.dumps(before))
        else:
            target.write_text(json.dumps(before))
            time.sleep(.15)
            os.execv(sys.executable, [sys.executable, '-B', __file__, 'same'])


def fork_target(mode):
    pid = os.fork()
    if pid == 0:
        if mode == 'thread-exec':
            worker = threading.Thread(target=lambda: os.execv('/usr/bin/true', ['/usr/bin/true']))
            worker.start()
            worker.join()
            os._exit(1)
        if mode in ('launcher', 'repeat', 'same'):
            os.execv(sys.executable, [sys.executable, '-B', __file__, mode])
        count = 8 if mode == 'helpers' else 500 if mode == 'overflow' else 1
        def children():
            for unused in range(count):
                descendant = os.fork()
                if descendant == 0:
                    if mode in ('exec', 'helpers'):
                        os.execv('/usr/bin/true', ['/usr/bin/true'])
                    os._exit(0)
                os.waitpid(descendant, 0)
        if mode == 'threads':
            worker = threading.Thread(target=children)
            worker.start()
            worker.join()
        else:
            children()
        os._exit(0)
    return pid


def main():
    assert Path('/opt/lifecycle-qualification/scope').read_text() == 'TECHNICAL_ONLY_NO_AUTHORITY'
    baseline_fds = len(list(Path('/proc/self/fd').iterdir()))
    python_image = image(sys.executable)
    helper_image = image('/usr/bin/true')
    catalog = executable_catalog([sys.executable, '/usr/bin/true'])
    interpreters = {entry['executable']['sha256']: entry['interpreter'] for entry in catalog}
    results = []
    definitions = [('A', 'noexec'), ('B', 'exec'), ('C', 'same'), ('D', 'helpers'), ('E', 'launcher'),
                   ('F', 'launcher'), ('G', 'noexec'), ('H', 'repeat'), ('I', 'noexec'), ('J', 'overflow'),
                   ('K', 'threads'), ('L', 'thread-exec'), ('M', 'noexec'), ('N', 'launcher')]
    for label, mode in definitions:
        started = time.monotonic_ns()
        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        collector = Collector('technical-' + label.lower() + '-' + str(started),
                              buffer_kb=4 if label == 'J' else 1024, fanotify=label != 'J', consume=label != 'J')
        time.sleep(.12)
        if label == 'I':
            collector.finished.set()
            collector.worker.join(timeout=2)
            assert not collector.worker.is_alive()
        roots = [fork_target(mode)]
        zombie = None
        if label == 'M':
            os.waitid(os.P_PID, roots[0], os.WEXITED | os.WNOWAIT)
            zombie = processes.sample([Path('/proc') / str(roots[0])], [[]], collector.boot)
        if label == 'F':
            roots.append(fork_target(mode))
        if label in ('G', 'N'):
            independent = os.fork()
            if independent == 0:
                if label == 'N':
                    os.execv(sys.executable, [sys.executable, '-B', __file__, 'launcher'])
                os.execv('/usr/bin/true', ['/usr/bin/true'])
            os.waitpid(independent, 0)
        for pid in roots:
            assert os.waitpid(pid, 0)[1] == 0
        time.sleep(.12)
        evidence = collector.close()
        python_pids = [entry['tid'] for entry in evidence['files'] if entry['executable'] == python_image]
        expected = label not in ('C', 'F', 'H', 'I', 'J', 'L', 'N')
        try:
            verdict = reconcile(evidence, roots, [python_image, helper_image],
                                python_pids=python_pids, python_identity=python_image, interpreter_map=interpreters)
            passed = True
        except ValueError as error:
            passed = False
            verdict = dict(result='REJECTED', reason=str(error))
        if zombie is not None and passed:
            kinds = {entry['pid']: entry['kind'] for entry in verdict['relevant']}
            nodes = reader.graph(evidence)
            assert zombie['events'] and all(processes.resolve_lifecycle_event(event, evidence, nodes, kinds,
                set(roots), dict(executable=None)) for event in zombie['events']), 'ZOMBIE_LIFECYCLE_UNRESOLVED'
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        same_identity = None
        if label == 'C':
            target = Path('/opt/lifecycle-qualification/same-' + str(roots[0]))
            same_identity = dict(before=json.loads(target.read_text()),
                                 after=json.loads(target.with_suffix('.confirmed.json').read_text()))
        results.append(dict(case=label, expected_accept=expected, observed_accept=passed, correct=passed == expected,
            roots=roots, python_pids=python_pids, python_identity=python_image, allowlist=[python_image, helper_image],
            interpreter_map=interpreters, catalog=catalog,
            zombie=zombie, same_identity=same_identity,
            verdict=verdict, elapsed_ns=time.monotonic_ns() - started,
            child_cpu_seconds=usage_after.ru_utime + usage_after.ru_stime - usage_before.ru_utime - usage_before.ru_stime,
            max_child_rss_kb=usage_after.ru_maxrss, evidence=evidence))
        (Path('/opt/lifecycle-qualification') / (collector.operation + '.json')).write_text(json.dumps(results[-1]))
    leak = len(list(Path('/proc/self/fd').iterdir())) - baseline_fds
    try:
        unexpected = os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        unexpected = None
    print(json.dumps(dict(results=results, fd_delta=leak, unexpected_child=unexpected,
                         same_identity_confirmations=len(list(Path('/opt/lifecycle-qualification').glob('same-*.confirmed.json'))))))


if __name__ == '__main__':
    if len(sys.argv) > 1:
        child(sys.argv[1])
    else:
        main()
