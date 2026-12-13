"""One-guest real serialized launcher, disposable controller, no renewal authority."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import owner_week_lifecycle as lifecycle
from scripts import owner_week_lifecycle_reader as reader
from scripts import owner_week_process_evidence as processes


UNIT = 'family-connect-credential-renewal.service'
DIRECTORY = 'family-connect-restricted-directory-sync'


def command(*arguments):
    return subprocess.check_output(arguments, timeout=5).decode()


def state():
    return dict(line.split('=', 1) for line in command('systemctl', 'show', UNIT,
        '-p', 'MainPID,ExecMainPID,InvocationID,ActiveState,Result,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic').splitlines())


def main():
    assert Path('/opt/lifecycle-qualification/scope').read_text() == 'TECHNICAL_ONLY_NO_AUTHORITY'
    root = Path('/opt/lifecycle-qualification/systemd-fixture-' + str(time.monotonic_ns()))
    root.mkdir()
    launcher = Path(__file__).resolve().parents[2] / 'scripts/run_serialized_renewal.py'
    assert hashlib.sha256(launcher.read_bytes()).hexdigest() == '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
    controller = root / 'runtime_controller.py'
    controller.write_text('import time\ntime.sleep(0.7)\n')
    config = root / 'config.json'
    config.write_text(json.dumps(dict(schema=2, approved_leaf_crl_schedule=True)))
    parent_argv = [sys.executable, '-I', str(launcher), '--runtime', str(root), '--config', str(config)]
    child_argv = [sys.executable, '-E', '-s', '-B', str(controller), '--config', str(config), '--mode', 'scheduled']
    units = Path('/etc/systemd/system')
    (units / UNIT).write_text('[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=' + ' '.join(parent_argv) + '\n')
    (units / (DIRECTORY + '.service')).write_text('[Service]\nType=oneshot\nExecStart=/usr/bin/true\n')
    (units / (DIRECTORY + '.timer')).write_text('[Timer]\nOnActiveSec=60\n')
    command('systemctl', 'daemon-reload')
    command('systemctl', 'start', DIRECTORY + '.timer')
    catalog = lifecycle.executable_catalog([sys.executable, '/usr/bin/systemctl', '/usr/bin/ssh',
                                           '/usr/lib/systemd/systemd-executor'])
    operation = 'technical-systemd-' + str(time.monotonic_ns())
    initial = state()
    collector = lifecycle.Collector(operation)
    observations, journal, states = {}, [], []
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    try:
        command('systemctl', 'start', '--no-block', UNIT)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            processes.retain_batch(observations, journal, processes.sample(Path('/proc').iterdir(), [parent_argv, child_argv], boot))
            current = state()
            if not states or states[-1] != current:
                states.append(current)
            if current['ActiveState'] == 'active' and current['MainPID'] == '0':
                break
            time.sleep(.005)
        else:
            raise ValueError('TECHNICAL_SYSTEMD_DEADLINE')
    finally:
        evidence = collector.close()
    rows = list(observations.values())
    parents = {row['pid'] for row in rows if row['argv'] == parent_argv and not row['fork_no_exec']}
    children = {row['pid'] for row in rows if row['argv'] == child_argv and not row['fork_no_exec']}
    try:
        verdict = reader.reconcile(evidence, list(parents), [entry['executable'] for entry in catalog[:3]],
            python_pids=list(parents | children), python_identity=catalog[0]['executable'],
            interpreter_map={entry['executable']['sha256']: entry['interpreter'] for entry in catalog}, launcher_prefix=catalog[3])
    except ValueError as error:
        verdict = dict(result='REJECTED', reason=str(error))
    assert len(parents) == len(children) == 1 and parents.isdisjoint(children)
    final = states[-1]
    assert int(final['ExecMainPID']) in parents and final['Result'] == 'success'
    assert all(row['invocation_id'] == final['InvocationID'] and row['boot_id'] == boot and
               row['cgroup'] == '0::/system.slice/' + UNIT for row in rows)
    assert all(row['ppid'] == 1 for row in rows if row['pid'] in parents)
    assert all(row['ppid'] in parents for row in rows if row['pid'] in children)
    assert any(int(item['MainPID']) in parents and item['InvocationID'] == final['InvocationID'] for item in states)
    if verdict['result'] == 'PASS':
        kinds = {entry['pid']: entry['kind'] for entry in verdict['relevant']}
        nodes = reader.graph(evidence)
        resolutions = [processes.resolve_lifecycle_event(event, evidence, nodes, kinds, parents, catalog[3])
                       for event in journal if event['kind'] != 'OBSERVED_STATE_CHANGE']
        if not all(resolutions):
            verdict.update(result='UNKNOWN', reason='TECHNICAL_PROC_TRANSITION_UNRESOLVED')
    else:
        resolutions = []
    command('systemctl', 'stop', UNIT, DIRECTORY + '.timer', DIRECTORY + '.service')
    print(json.dumps(dict(scope='TECHNICAL_ONLY_DISPOSABLE_CONTROLLER_NO_RENEWAL', operation=operation,
        initial=initial, final=final, states=states, observations=rows, process_journal=journal,
        evidence=evidence, catalog=catalog, verdict=verdict, resolutions=resolutions,
        source_hashes=dict(launcher=hashlib.sha256(launcher.read_bytes()).hexdigest(),
                           controller=hashlib.sha256(controller.read_bytes()).hexdigest()))))


if __name__ == '__main__':
    main()
