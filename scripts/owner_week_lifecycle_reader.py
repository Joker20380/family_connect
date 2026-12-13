"""Read-only kernel-event reconciliation; no collection, dispatch or replay."""

import hashlib
import base64
import json
import re
import zlib


LINE = re.compile(r'^.*-(?P<tid>\d+)\s+\[(?P<cpu>\d+)\]\s+\S+\s+(?P<seconds>\d+)\.(?P<fraction>\d+): (?P<kind>\w+): (?P<body>.*)$')
FORMAT_HASHES = {
    'sched_process_exec': 'ec13f6958609bb4d70a33f32dd7494a9a3e164a3a5ca7c9319731ed0a3a4d9a5',
    'sched_process_exit': '024732b41242a41552487691b4555e26a0c4c1430feddf627bae7d954185d432',
    'sched_process_fork': 'd85f002f83a83d036033bf28f199854dad982be94f7044dcaf719338711255d5',
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(value):
    raw = value.encode() if isinstance(value, str) else json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def unpack(value):
    if value.get('schema') == 'guest-lifecycle-v1':
        return value
    require(value.get('schema') == 'guest-lifecycle-envelope-v1' and type(value.get('bytes')) is int and
            0 < value['bytes'] <= 32 * 1024 * 1024 and len(value['gzip_base64']) <= 1400000,
            'LIFECYCLE_ENVELOPE_BOUND')
    compressed = base64.b64decode(value['gzip_base64'], validate=True)
    decoder = zlib.decompressobj(31)
    raw = decoder.decompress(compressed, 32 * 1024 * 1024 + 1)
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
            len(raw) == value['bytes'] and hashlib.sha256(raw).hexdigest() == value['sha256'],
            'LIFECYCLE_ENVELOPE_DIGEST')
    result = json.loads(raw)
    require(result['schema'] == 'guest-lifecycle-v1', 'LIFECYCLE_ENVELOPE_SCHEMA')
    return result


def parse(raw):
    events = []
    for line in raw.splitlines():
        matched = LINE.fullmatch(line)
        require(matched is not None, 'LIFECYCLE_PARSE_UNKNOWN')
        fields = matched.groupdict()
        fraction = fields['fraction']
        require(len(fraction) <= 9, 'LIFECYCLE_CLOCK_PRECISION')
        event = dict(sequence=len(events) + 1, tid=int(fields['tid']), cpu=int(fields['cpu']),
            ns=int(fields['seconds']) * 1000000000 + int(fraction.ljust(9, '0')), kind=fields['kind'])
        body = fields['body']
        if event['kind'] == 'sched_process_fork':
            match = re.fullmatch(r'comm=.* pid=(\d+) child_comm=.* child_pid=(\d+)', body)
            require(match is not None, 'LIFECYCLE_FORK_FORMAT')
            event.update(parent=int(match[1]), child=int(match[2]))
            require(event['tid'] == event['parent'], 'LIFECYCLE_FORK_ACTOR')
        elif event['kind'] == 'sched_process_exec':
            match = re.fullmatch(r'filename=(.*) pid=(\d+) old_pid=(\d+)', body)
            require(match is not None, 'LIFECYCLE_EXEC_FORMAT')
            event.update(filename=match[1], pid=int(match[2]), old_pid=int(match[3]))
            require(event['tid'] == event['pid'], 'LIFECYCLE_EXEC_ACTOR')
        elif event['kind'] == 'sched_process_exit':
            match = re.fullmatch(r'comm=.* pid=(\d+) prio=\d+', body)
            require(match is not None, 'LIFECYCLE_EXIT_FORMAT')
            event['pid'] = int(match[1])
            require(event['tid'] == event['pid'], 'LIFECYCLE_EXIT_ACTOR')
        elif event['kind'] == 'tracing_mark_write':
            event['marker'] = body
        else:
            raise ValueError('LIFECYCLE_EVENT_UNKNOWN')
        require(event['cpu'] == 0, 'LIFECYCLE_CPU_UNCOVERED')
        require(not events or event['ns'] >= events[-1]['ns'], 'LIFECYCLE_EVENT_ORDER')
        events.append(event)
    return events


def window(value):
    require(value['schema'] == 'guest-lifecycle-v1' and value['kernel'] == '6.1.0-53-amd64', 'LIFECYCLE_SCHEMA_KERNEL')
    require(re.fullmatch('[a-f0-9-]{36}', value['boot']) and value['boot_after'] == value['boot'], 'LIFECYCLE_BOOT')
    require(value['reader_exited'] is True and value['final_drain'] is True and value['errors'] == [], 'LIFECYCLE_READER_INCOMPLETE')
    require(value['active_before_close'] == '1', 'LIFECYCLE_EARLY_DISABLED')
    config = value['config']
    require(config == value['config_after'] and '[mono]' in config['clock'] and
            config['cpu_mask'] == '1' and config['online'] == '0', 'LIFECYCLE_CONFIG_CHANGED')
    expected_events = {'sched_process_fork', 'sched_process_exec', 'sched_process_exit'}
    require(set(config['formats']) == set(config['filters']) == set(config['enabled']) == expected_events and
            all(item == 'none' for item in config['filters'].values()) and
            all(item == '1' for item in config['enabled'].values()), 'LIFECYCLE_FILTER_OR_ENABLE')
    require({name: digest(raw) for name, raw in config['formats'].items()} == FORMAT_HASHES, 'LIFECYCLE_EVENT_FORMATS')
    require(value['trace_sha256'] == digest(value['trace']) and value['files_sha256'] == digest(value['files']),
            'LIFECYCLE_EVIDENCE_DIGEST')
    require(set(value['before']) == set(value['after']) == {'cpu0'}, 'LIFECYCLE_CPU_STATS')
    for stats in (value['before']['cpu0'], value['after']['cpu0']):
        require(all(int(stats[name]) == 0 for name in ('overrun', 'commit overrun', 'dropped events')),
                'LIFECYCLE_KERNEL_LOSS')
        require(int(stats['entries']) == 0, 'LIFECYCLE_UNDRAINED')
    events = parse(value['trace'])
    require(int(value['before']['cpu0']['read events']) == 0 and
            int(value['after']['cpu0']['read events']) == len(events), 'LIFECYCLE_EVENT_COUNT')
    begin = 'FC_' + value['operation'] + '_BEGIN'
    end = 'FC_' + value['operation'] + '_END'
    markers = [event for event in events if event['kind'] == 'tracing_mark_write']
    require([event['marker'] for event in markers] == [begin, end], 'LIFECYCLE_WINDOW_MARKERS')
    require(value['start_before_ns'] <= events[0]['ns'] + 1000 and
            events[-1]['ns'] <= value['closed_ns'], 'LIFECYCLE_WINDOW_BOUNDARY')
    require(value['start_before_ns'] <= markers[0]['ns'] + 1000 <= value['ready_ns'] + 1000 and
            value['ready_ns'] < value['close_before_ns'] <= markers[1]['ns'] + 1000 <= value['closed_ns'] + 1000,
            'LIFECYCLE_WINDOW_TIME')
    require(value['checks'] and all(check['tracing_on'] == '1' and check['configuration_sha256'] == digest(config)
            for check in value['checks']), 'LIFECYCLE_CONTINUITY_CHECK')
    points = [value['ready_ns']] + [check['at_ns'] for check in value['checks'] if check['at_ns'] >= value['ready_ns']] + [value['close_before_ns']]
    require(all(0 <= right - left <= 1000000000 for left, right in zip(points, points[1:])), 'LIFECYCLE_CONTINUITY_GAP')
    return events


def graph(value):
    events = window(value)
    live = {}
    nodes = []
    for seed in value['seed_tasks']:
        require(type(seed['tid']) is int and seed['tid'] > 0 and seed['tid'] not in live,
                'LIFECYCLE_SEED_IDENTITY')
        node = dict(pid=seed['tid'], parent=None, born=None, exit=None, execs=[], seed=seed, sequence=0)
        live[node['pid']] = node
        nodes.append(node)
    for event in events:
        if event['kind'] == 'sched_process_fork':
            require(event['parent'] in live and event['child'] not in live, 'LIFECYCLE_FORK_LINEAGE')
            node = dict(pid=event['child'], parent=live[event['parent']], born=event['ns'], exit=None,
                        execs=[], seed=None, sequence=event['sequence'])
            live[node['pid']] = node
            nodes.append(node)
        elif event['kind'] == 'sched_process_exec':
            require(event['old_pid'] == event['pid'], 'LIFECYCLE_THREAD_EXEC_IDENTITY_UNKNOWN')
            require(event['pid'] in live, 'LIFECYCLE_EXEC_WITHOUT_FORK')
            live[event['pid']]['execs'].append(event)
        elif event['kind'] == 'sched_process_exit':
            require(event['pid'] in live, 'LIFECYCLE_EXIT_WITHOUT_BIRTH')
            live.pop(event['pid'])['exit'] = event['ns']
    return nodes


def reconcile(value, roots, executable_allowlist, *, expected_roots=1, python_pids=(), python_identity=None,
              interpreter_map=None, launcher_prefix=None):
    nodes = graph(value)
    require(all(any(node['pid'] == entry['tid'] for node in nodes) for entry in value['files']),
            'LIFECYCLE_EXEC_FILE_WITHOUT_TASK')
    require(len(roots) == expected_roots and len(set(roots)) == len(roots), 'LIFECYCLE_EXTRA_LAUNCHER')
    selected_roots = [node for node in nodes if node['pid'] in roots]
    require(len(selected_roots) == expected_roots and all(node['seed'] is None for node in selected_roots),
            'LIFECYCLE_ROOT_UNKNOWN_OR_REUSED')
    relevant = []
    for node in nodes:
        origin = node
        while origin is not None and origin not in selected_roots:
            origin = origin['parent']
        if origin is not None:
            relevant.append(node)
    identities = [node['pid'] for node in relevant]
    require(len(identities) == len(set(identities)), 'LIFECYCLE_PID_REUSE_UNKNOWN')
    independent = []
    loaders = [identity for identity in (interpreter_map or {}).values() if identity is not None]
    for node in nodes:
        if node in relevant:
            continue
        bindings = [entry for entry in value['files'] if entry['tid'] == node['pid']]
        if not node['execs'] and not bindings:
            continue
        require(sum(other['pid'] == node['pid'] for other in nodes) == 1,
                'LIFECYCLE_FOREIGN_PID_REUSE_UNKNOWN')
        require(len(node['execs']) == 1 and bindings and
                all(entry['source'] == 'FAN_OPEN_EXEC_FD' for entry in bindings),
                'LIFECYCLE_FOREIGN_EXEC_UNKNOWN')
        executable = bindings[0]['executable']
        require(not python_identity or executable['sha256'] != python_identity['sha256'],
                'LIFECYCLE_UNOBSERVED_PYTHON_EXECUTION')
        require(not launcher_prefix or executable != launcher_prefix['executable'],
                'LIFECYCLE_UNOBSERVED_SYSTEMD_EXECUTOR')
        require(len(bindings) == 1 or len(bindings) == 2 and bindings[1]['executable'] in loaders,
                'LIFECYCLE_FOREIGN_EXEC_UNKNOWN')
        independent.append(dict(pid=node['pid'], parent=node['parent']['pid'] if node['parent'] else None,
                                executable=executable, proof='DISJOINT_LINEAGE_NON_TARGET_EXECUTABLE'))
    classifications = []
    executed_python = []
    for node in relevant:
        require(node['born'] >= value['ready_ns'] - 1000 and node['exit'] is not None and
                node['exit'] <= value['close_before_ns'], 'LIFECYCLE_RELEVANT_PROCESS_UNFINISHED')
        prefixed = len(node['execs']) == 2 and node in selected_roots and node['parent']['pid'] == 1 and launcher_prefix is not None
        require(len(node['execs']) <= 1 or prefixed, 'LIFECYCLE_ADDITIONAL_EXECUTION')
        bindings = [entry for entry in value['files'] if entry['tid'] == node['pid']]
        if not node['execs']:
            require(not bindings, 'LIFECYCLE_UNRESOLVED_EXEC_OPEN')
            kind = 'FORK_EXIT_NO_EXEC'
        else:
            require(bindings and all(entry['source'] == 'FAN_OPEN_EXEC_FD' for entry in bindings), 'LIFECYCLE_EXEC_FILE_UNKNOWN')
            if prefixed:
                prefix_count = 2 if launcher_prefix['interpreter'] else 1
                require(len(bindings) > prefix_count and bindings[0]['executable'] == launcher_prefix['executable'],
                        'LIFECYCLE_SYSTEMD_EXECUTOR_BINDING')
                require(prefix_count == 1 or bindings[1]['executable'] == launcher_prefix['interpreter'],
                        'LIFECYCLE_SYSTEMD_EXECUTOR_LOADER')
                bindings = bindings[prefix_count:]
                require(bindings[0]['executable'] == python_identity, 'LIFECYCLE_SYSTEMD_TARGET_BINDING')
            executable = bindings[0]['executable']
            require(executable in executable_allowlist, 'LIFECYCLE_EXECUTABLE_NOT_APPROVED')
            interpreter = (interpreter_map or {}).get(executable['sha256'])
            require(len(bindings) == (2 if interpreter else 1), 'LIFECYCLE_EXEC_FILE_UNKNOWN')
            require(not interpreter or bindings[1]['executable'] == interpreter, 'LIFECYCLE_ELF_INTERPRETER_MISMATCH')
            if executable == python_identity:
                executed_python.append(node['pid'])
                kind = 'PYTHON_OBSERVED'
            else:
                kind = 'HELPER_FD_BOUND'
        classifications.append(dict(pid=node['pid'], parent=node['parent']['pid'], kind=kind,
                                    born=node['born'], exit=node['exit']))
    require(sorted(executed_python) == sorted(python_pids), 'LIFECYCLE_EXTRA_OR_MISSING_PYTHON')
    return dict(result='PASS', relevant=classifications, unrelated_nodes=len(nodes) - len(relevant),
                independent_executions=independent,
                events=len(parse(value['trace'])), unknown=0)
