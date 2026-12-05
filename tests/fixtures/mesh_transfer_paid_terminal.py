"""Read-only evidence for a recorded paid invocation whose unit was collected."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time


UNIT = 'family-connect-paid-reconcile.service'
START = '7d4958e842da4a758f6c1cdc7b36dcc5'
DEACTIVATED = '7ad2d189f7e94e70a38c781354912448'
FINISHED = '39f53479d3a045ac8e11786248231fbf'
EXPECTED = {'gateway-ru': 'applied', 'nl-amsterdam-1': 'applied', 'nl-amsterdam-2': 'applied'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def live_identity(intent, unknown):
    require(unknown['result'] == 'UNKNOWN' and
            unknown['error'] == 'AssertionError:PAID_SOURCE_CYCLE_NOT_SUCCESSFUL', 'TERMINAL_REFUSAL_SCOPE')
    return observed_identity(intent, unknown['observations'], unknown['observed_at'])


def observed_identity(intent, observations, observed_at):
    samples = []
    for observation in observations:
        state = observation.get('state')
        if state is None:
            continue
        invocation = state['unit']['InvocationID']
        if not invocation:
            continue
        require(invocation != intent['before']['unit']['InvocationID'], 'TERMINAL_OLD_INVOCATION')
        process = [value for value in state['group']['processes']
                   if str(value['pid']) == state['unit']['MainPID']]
        require(len(process) == 1, 'TERMINAL_LIVE_LEADER_MISSING')
        process = process[0]
        require(state['outcome']['ExecMainPID'] == str(process['pid']) and process['ppid'] == 1 and
                process['uid'] == ['0'] * 4 and process['gid'] == ['0'] * 4 and
                process['cgroup'] == '0::/system.slice/' + UNIT, 'TERMINAL_LIVE_LEADER_IDENTITY')
        expected_argv = intent['before']['unit']['ExecStart'][1]
        require(process['argv_sha256'] == hashlib.sha256(
            ('\0'.join(expected_argv) + '\0').encode()).hexdigest(), 'TERMINAL_LIVE_ARGV')
        samples.append(dict(invocation=invocation, process={key: value for key, value in process.items()
                                                          if key != 'state'}, observed_at=observation['observed_at']))
    require(bool(samples), 'TERMINAL_NO_RETAINED_LIVE_IDENTITY')
    require(all(value['invocation'] == samples[0]['invocation'] and
                value['process'] == samples[0]['process'] for value in samples), 'TERMINAL_MULTIPLE_INVOCATIONS')
    require(intent['started_at'] <= samples[0]['observed_at'] <= observed_at, 'TERMINAL_LIVE_TIME')
    return dict(samples[0], last_observed_at=samples[-1]['observed_at'])


def verify_journal(records, live, started_at, ended_at, boot, manager_executable):
    require(len(records) == 4, 'TERMINAL_COMPLETE_FOUR_RECORD_SEQUENCE_REQUIRED')
    require(live['process']['boot'].replace('-', '') == boot, 'TERMINAL_BOOT_CHANGED')
    require(len({record['__CURSOR'] for record in records}) == 4, 'TERMINAL_DUPLICATE_CURSOR')
    monotonic = [int(record['__MONOTONIC_TIMESTAMP']) for record in records]
    require(all(left < right for left, right in zip(monotonic, monotonic[1:])), 'TERMINAL_EVENT_ORDER')
    for record in records:
        timestamp = int(record['__REALTIME_TIMESTAMP']) / 1000000
        require(started_at <= timestamp <= ended_at and record['_BOOT_ID'] == boot,
                'TERMINAL_JOURNAL_BOUNDARY')
    start, acknowledgement, deactivated, finished = records
    for record, identifier in ((start, START), (deactivated, DEACTIVATED), (finished, FINISHED)):
        require(record.get('MESSAGE_ID') == identifier and record.get('UNIT') == UNIT and
                record.get('INVOCATION_ID') == live['invocation'] and record.get('_PID') == '1' and
                record.get('_UID') == '0' and record.get('_GID') == '0' and
                record.get('_EXE') == manager_executable and record.get('_TRANSPORT') == 'journal' and
                record.get('_SYSTEMD_UNIT') == 'init.scope', 'TERMINAL_MANAGER_IDENTITY')
    require(start.get('JOB_TYPE') == finished.get('JOB_TYPE') == 'start' and
            start.get('JOB_ID') and start['JOB_ID'] == finished.get('JOB_ID') and
            finished.get('JOB_RESULT') == 'done', 'TERMINAL_JOB_NOT_SUCCESSFUL')
    require(acknowledgement.get('_PID') == str(live['process']['pid']) and
            acknowledgement.get('_EXE') == live['process']['executable'] and
            acknowledgement.get('_UID') == '0' and acknowledgement.get('_GID') == '0' and
            acknowledgement.get('_SYSTEMD_UNIT') == UNIT and
            acknowledgement.get('_SYSTEMD_INVOCATION_ID') == live['invocation'] and
            acknowledgement.get('_TRANSPORT') == 'stdout', 'TERMINAL_ACK_IDENTITY')
    require(json.loads(acknowledgement['MESSAGE']) == EXPECTED, 'TERMINAL_ALL_NATIVE_ACKS_REQUIRED')
    require(int(start['__REALTIME_TIMESTAMP']) / 1000000 <= live['observed_at'] <=
            int(acknowledgement['__REALTIME_TIMESTAMP']) / 1000000, 'TERMINAL_LIVE_EVENT_ORDER')
    return dict(invocation=live['invocation'], job_id=start['JOB_ID'], acknowledgements=EXPECTED,
                records=records, records_sha256=hashlib.sha256(canonical(records)).hexdigest())


def read_terminal(stage, intent, observations, budget):
    budget.remaining()
    live = observed_identity(intent, observations, time.time())
    manager = stage.receiver.process_read(1)
    require(manager['uid'] == ['0'] * 4 and manager['executable'] == '/usr/lib/systemd/systemd',
            'TERMINAL_PID1_IDENTITY')
    manager_file = stage.file_pin(manager['executable'])
    require(live['process']['executable'] == str(Path(stage.sender.launch_arguments()[UNIT][0]).resolve()),
            'TERMINAL_INSTALLED_INTERPRETER')
    properties = dict(line.split('=', 1) for line in stage.http.command(
        '/usr/bin/systemctl', 'show', UNIT, '-p', 'Type,RemainAfterExit', budget=budget).splitlines())
    require(properties == dict(Type='oneshot', RemainAfterExit='no'), 'TERMINAL_ONESHOT_PROFILE')
    ended_at = time.time()
    raw = stage.http.command('/usr/bin/journalctl', '--no-pager', '-o', 'json', '-n', '129',
        '--since=@' + str(intent['started_at']), '--until=@' + str(ended_at), '-u', UNIT,
        '_BOOT_ID=' + manager['boot'].replace('-', ''), budget=budget)
    require(len(raw.encode()) <= 2 * 1024 * 1024, 'TERMINAL_JOURNAL_SIZE_BOUND')
    records = [json.loads(line) for line in raw.splitlines()]
    require(len(records) < 129, 'TERMINAL_JOURNAL_COUNT_BOUND')
    terminal = verify_journal(records, live, intent['started_at'], ended_at,
                              manager['boot'].replace('-', ''), manager['executable'])
    stage.receiver.process_matches(stage.receiver.process_read(1), manager)
    require(stage.file_pin(manager['executable']) == manager_file, 'TERMINAL_MANAGER_FILE_CHANGED')
    budget.remaining()
    return dict(terminal, live=live, manager=manager, manager_file=manager_file,
        journal=dict(raw_sha256=stage.http.digest(raw.encode()), since=intent['started_at'], until=ended_at))


def load_stage(binding):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts import mesh_http_retirement as http
    source = http.read(binding['path'])
    require(http.digest(source) == binding['sha256'], 'TERMINAL_STAGE_SOURCE_PIN')
    specification = importlib.util.spec_from_file_location('retained_paid_stage', binding['path'])
    stage = importlib.util.module_from_spec(specification)
    previous_path, previous_bytecode = sys.path[:], sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        specification.loader.exec_module(stage)
    finally:
        sys.path[:] = previous_path
        sys.dont_write_bytecode = previous_bytecode
    require(http.digest(http.read(binding['path'])) == binding['sha256'], 'TERMINAL_STAGE_SOURCE_CHANGED')
    return stage


def inactive(stage, current, before):
    require(current['runtime'] == before['runtime'] and
            stage.sender.profile(current['unit']) == stage.sender.profile(before['unit']), 'TERMINAL_RUNTIME_CHANGED')
    require(current['unit']['ActiveState'] == 'inactive' and current['unit']['MainPID'] == '0' and
            not current['group']['populated'] and not current['group']['processes'], 'TERMINAL_SOURCE_NOT_DRAINED')
    require(current['unit']['InvocationID'] == '' and current['outcome'] == dict(
        Result='success', ExecMainPID='0', ExecMainCode='0', ExecMainStatus='0', NRestarts='0'),
        'TERMINAL_GC_STATE_CHANGED')


def observer_read(stage, budget):
    source = str(Path(__file__).resolve())
    binding = dict(path=source, sha256=stage.http.digest(stage.http.read(source)))
    budget.remaining()
    return binding


def observe(root, stage_source, operation, manifest_sha256, expires_at):
    stage = load_stage(stage_source)
    root = stage.guarded(root)
    budget = stage.http.Budget(expires_at)
    budget.remaining()
    require(not any((root / name).exists() for name in
                    ('paid-sender-staged.json', 'late-inputs.json', 'build-intent.json')), 'TERMINAL_PREMANUAL_ONLY')
    paths = [root / name for name in ('paid-sender-intent.json', 'paid-sender-unknown.json',
                                      'paid-witnesses-ready.json', 'readiness.json')]
    bindings = [dict(path=str(path), sha256=stage.http.digest(stage.http.read(path))) for path in paths]
    intent, unknown, witnessed, readiness = [stage.read(path) for path in paths]
    context = dict(operation=operation, manifest_sha256=manifest_sha256, expires_at=expires_at,
                   source_sha256=stage_source['sha256'])
    require(all(all(value[name] == expected for name, expected in context.items())
                for value in (intent, unknown, witnessed)), 'TERMINAL_SHARED_BINDING')
    require(readiness['source_sha256'] == stage_source['sha256'] and
            all(value['readiness'] == bindings[3] for value in (intent, unknown, witnessed)),
            'TERMINAL_READINESS_PIN')
    require(unknown['witnesses'] == witnessed['witnesses'], 'TERMINAL_WITNESSES_CHANGED')
    live = live_identity(intent, unknown)
    def fresh():
        value = stage.paid_source_state(budget)
        inactive(stage, value, intent['before'])
        require(stage.sender.unit_read(stage.sender.TIMERS[1], budget)['ActiveState'] == 'inactive',
                'TERMINAL_TIMER_NOT_INACTIVE')
        require(stage.paid_sessions_drained(stage.sessions_read(), intent['baseline']) and
                stage.paid_pam_drained(stage.paid_pam_census(budget), intent['pam_baseline']),
                'TERMINAL_PAM_NOT_DRAINED')
        stage.paid_chat_guard(root, budget)
        stage.paid_witnesses_read(witnessed, budget)
        return value
    current = fresh()
    nodes = stage.paid_node_observations(readiness, budget)
    for role in stage.native.NODES:
        for field in ('engines', 'allocator', 'allocator_identity'):
            require(canonical(nodes[role][field]) == canonical(intent['node_before'][role][field]),
                    'TERMINAL_PREMANUAL_BASELINE_CHANGED')
    terminal = read_terminal(stage, intent, unknown['observations'], budget)
    require(canonical(fresh()) == canonical(current), 'TERMINAL_FINAL_STATE_CHANGED')
    repeated = read_terminal(stage, intent, unknown['observations'], budget)
    require(repeated['records_sha256'] == terminal['records_sha256'], 'TERMINAL_LATER_INVOCATION')
    require(all(stage.http.digest(stage.http.read(binding['path'])) == binding['sha256']
                for binding in [*bindings, stage_source]), 'TERMINAL_INPUT_CHANGED')
    observer = observer_read(stage, budget)
    budget.remaining()
    return dict(context, result='SOURCE_PAID_TERMINAL_VERIFIED_NOT_CLOSURE',
        observer=observer,
        stage_source=stage_source, evidence=bindings, live=live, terminal=terminal,
        journal=repeated['journal'],
        current=current, node_states={role: value['state'] for role, value in nodes.items()},
        node_readbacks=nodes, witnesses=witnessed, observed_at=time.time(),
        original_outcome='UNKNOWN_RETAINED', activation_permitted=False, continuation_permitted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('observe',))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--stage-source', required=True)
    parser.add_argument('--stage-source-sha256', required=True)
    parser.add_argument('--operation', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--expires-at', type=int, required=True)
    args = parser.parse_args()
    result = observe(args.root, dict(path=args.stage_source, sha256=args.stage_source_sha256),
                     args.operation, args.manifest_sha256, args.expires_at)
    print(json.dumps(result, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
