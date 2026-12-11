from contextlib import ExitStack
import json
import os
from pathlib import Path
import threading
import time

import pytest

from scripts import mesh_closure_proof as closure
from scripts import mesh_cohort_retirement as cohort
from scripts import mesh_whole_state as whole
from test_mesh_whole_state import prepared

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='isolated root-owned proof fixture')


def write(path, value):
    raw = value if isinstance(value, bytes) else cohort.canonical(value)+b'\n'
    path.write_bytes(raw)
    path.chmod(0o600)
    return cohort.digest(raw)


@pytest.fixture(autouse=True)
def machine(tmp_path, monkeypatch):
    path = tmp_path/'machine-id'
    write(path, b'a'*32+b'\n')
    monkeypatch.setattr(cohort, 'MACHINE', path)


def operation(root, config, step='closure', operation='synthetic-closure-operation', expires_at=None,
              manifest_sha256='a'*64):
    source = cohort.digest(Path(closure.__file__).read_bytes())
    config.update(source_sha256=source)
    if step == 'closure':
        config['effective_bindings_sha256'] = cohort.digest(cohort.canonical(config))
    value = dict(schema=cohort.SCHEMA, operation=operation, manifest_sha256=manifest_sha256,
                 expires_at=expires_at or int(time.time())+120, source_sha256=source,
                 participants={role: dict(machine_id=cohort.MACHINE.read_text().strip(),
                     boot_id=cohort.BOOT.read_text().strip()) for role in ('OWNER', 'RU', 'NL1', 'NL2')},
                 steps={step: config})
    return value, write(root/'plan.json', value)


@pytest.fixture
def synthetic_finalizer(prepared, tmp_path):
    capture, path, output = prepared
    root = tmp_path/'finalizer'
    root.mkdir(mode=0o700)
    for binding in capture['proofs'].values():
        binding['sha256'] = None
    template = tmp_path/'capture-template.json'
    checksum = write(template, capture)
    config = dict(participant='RU', template=dict(path=str(template), sha256=checksum),
                  proofs={role: dict(path=binding['path']) for role, binding in capture['proofs'].items()},
                  output=str(path))
    value, pin = operation(root, config, 'finalize', capture['operation'], capture['expires_at'], capture['manifest_sha256'])
    return root, pin, config, value, capture


@pytest.mark.parametrize('defect', ['', 'controller', 'participant', 'machine-alias', 'extra-owner', 'changed-existing-reader'])
def test_independent_proof_reader_is_bound_to_physical_nl1_without_rewriting_source_template(defect):
    plan = dict(controller='NL1', participants={role: dict(machine_id=letter*32) for role, letter in
        (('RU','a'), ('NL1','b'), ('NL2','c'))})
    route = dict(peer=dict(path='/pinned/nl1-reader.json', sha256='d'*64), observation='closure-proof-ru')
    config = dict(participant='NL1', live={'RU': dict(rpc=route)})
    binding = dict(path='/source/proof.json', sha256=None, source_sha256='e'*64)
    if defect == 'controller': plan['controller'] = 'RU'
    if defect == 'participant': config['participant'] = 'RU'
    if defect == 'machine-alias': plan['participants']['RU'] = plan['participants']['NL1']
    if defect == 'extra-owner': plan['participants']['OWNER'] = dict(machine_id='f'*32)
    if defect == 'changed-existing-reader': binding['rpc'] = dict(route, observation='closure-proof-nl-one')
    before = json.loads(json.dumps(binding))
    if defect:
        with pytest.raises(ValueError, match='LIVE_RPC_'): closure.proof_reader(plan, config, 'RU', binding)
    else:
        assert closure.proof_reader(plan, config, 'RU', binding) == dict(binding, rpc=route)
    assert binding == before


def test_finalizer_changes_only_six_hash_slots_and_is_repeatable(synthetic_finalizer):
    root, pin, config, value, capture = synthetic_finalizer
    receipt = closure.finalize(root, pin)
    assert receipt['result'] == 'CAPTURE_PLAN_FINALIZED'
    final = whole.plan_read(Path(config['output']), receipt['capture_plan_sha256'])
    assert whole.proofs_read(final, whole.Budget(value['expires_at'])) == receipt['proofs']
    for binding in final['proofs'].values():
        binding['sha256'] = None
    assert final == capture
    assert closure.finalize(root, pin) == receipt
    assert closure.status(root, pin) == receipt


@pytest.mark.parametrize('bad', ['partial', 'expiry', 'participant', 'fence', 'source', 'outstanding', 'paidwatch'])
def test_partial_or_foreign_receipts_never_finalize(synthetic_finalizer, bad):
    root, pin, config, value, capture = synthetic_finalizer
    path = Path(capture['proofs']['RU']['path'])
    proof = cohort.parsed(path)
    if bad == 'partial':
        proof['result'] = 'RETIRING'
    elif bad == 'expiry':
        proof['expires_at'] -= 1
    elif bad == 'participant':
        proof['participant'] = 'NL1'
    elif bad == 'fence':
        proof['fence_id'] = 'other'
    elif bad == 'source':
        proof['source_sha256'] = 'b'*64
    elif bad == 'outstanding':
        proof['outstanding_workloads'] = [123]
    else:
        proof['paid_watch_preserved'] = False
    write(path, proof)
    with pytest.raises(ValueError):
        closure.finalize(root, pin)
    assert not Path(config['output']).exists()
    assert not (root/'finalized.json').exists()


def test_finalize_refuses_changed_template_and_foreign_output(synthetic_finalizer):
    root, pin, config, value, capture = synthetic_finalizer
    write(Path(config['output']), dict(capture, new_owner='OTHER'))
    with pytest.raises(ValueError, match='ALREADY_DIFFERS'):
        closure.finalize(root, pin)
    assert not (root/'finalized.json').exists()


def test_finalize_history_expiry_never_runs_live_readback(synthetic_finalizer, monkeypatch):
    root, pin, config, value, capture = synthetic_finalizer
    closure.finalize(root, pin)
    before = {path.name: path.read_bytes() for path in root.iterdir()}
    monkeypatch.setattr(closure.time, 'time', lambda: value['expires_at']+1)
    with pytest.raises(ValueError, match='DEADLINE'):
        closure.status(root, pin)
    assert closure.status(root, pin, history=True)['result'] == 'HISTORICAL_ONLY'
    assert before == {path.name: path.read_bytes() for path in root.iterdir()}


@pytest.fixture
def mailbox(tmp_path):
    root = tmp_path/'mailbox'
    root.mkdir(mode=0o700)
    write(root/'.members.lock', b'')
    write(root/'members.json', dict(sequence=7, expires_at=int(time.time())+90, public_keys=['a'*128]))
    write(root/'settings.json', dict(public_key='b'*128))
    write(root/'bootstrap.json', dict(server='127.0.0.1', port=4242, public_key='b'*128))
    info = (root/'.members.lock').stat()
    binding = dict(root=str(root), lock=[info.st_dev, info.st_ino])
    current = closure.mailbox_read(binding, whole.Budget(time.time()+60))
    binding['expected_sha256'] = cohort.digest(cohort.canonical(current))
    return root, binding


def test_independent_mailbox_readback_preserves_sequence_expiry_and_deny(mailbox):
    root, binding = mailbox
    config = dict(role='chat', readbacks={'mailbox': binding})
    before = {path.name: path.read_bytes() for path in root.iterdir()}
    assert closure.readbacks(config, whole.Budget(time.time()+60)) == {'mailbox': binding['expected_sha256']}
    assert before == {path.name: path.read_bytes() for path in root.iterdir()}
    members = cohort.parsed(root/'members.json')
    members['sequence'] += 1
    write(root/'members.json', members)
    with pytest.raises(ValueError, match='READBACK_MISMATCH'):
        closure.readbacks(config, whole.Budget(time.time()+60))


def test_mailbox_accepted_writer_lock_is_not_closed(mailbox):
    import fcntl
    root, binding = mailbox
    with (root/'.members.lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            closure.mailbox_read(binding, whole.Budget(time.time()+60))


@pytest.fixture
def witness(tmp_path, monkeypatch):
    root, watch = tmp_path/'proof', tmp_path/'witness'
    root.mkdir(mode=0o700)
    watch.mkdir(mode=0o700)
    units = ['fc-mesh-downstream-awg-ru.service', 'fc-mesh-downstream-tcp-ru.service']
    plan = dict(operation='synthetic-witness-operation', manifest_sha256='a'*64, expires_at=int(time.time())+60)
    start = time.time()-.1
    ready = dict(plan, observed_at=start)
    write(watch/'ready.json', ready)
    prepared = dict(witness=dict(ready_sha256=cohort.digest(cohort.read(watch/'ready.json')), observed_at=start,
                                 process={'pid': 1234}))
    config = dict(witness=dict(root=str(watch), units=units))
    write(root/'closure-producers.json', dict(observed_at=start+.02))
    write(watch/'seal-request.json', dict(operation=plan['operation'], manifest_sha256=plan['manifest_sha256']))
    events = [dict(event='Snapshot', active={}, at=start-.01),
              dict(event='JobNew', job=42, unit=units[0], result=None, at=start+.01),
              dict(event='JobRemoved', job=42, unit=units[0], result='done', at=start+.03),
              dict(event='Snapshot', active={}, at=start+.04)]
    raw = b''.join(cohort.canonical(event)+b'\n' for event in events)
    write(watch/'events.jsonl', raw)
    terminal = dict(plan, schema='fc-mesh-systemd-jobs-v1',
                    source_sha256=cohort.digest(Path(closure.job_witness.__file__).read_bytes()),
                    result='OBSERVED_JOBS_DRAINED', units=units, activation_permitted=False,
                    observed_at=start+.05, events_sha256=cohort.digest(raw),
                    outcomes={'42': dict(unit=units[0], result='done')})
    write(watch/'terminal.json', terminal)
    return root, watch, plan, config, prepared, events, terminal


def test_pid1_witness_replay_checks_every_accepted_job(witness):
    root, watch, plan, config, prepared, events, terminal = witness
    assert closure.witness_seal(root, plan, config, prepared, whole.Budget(plan['expires_at'])) == cohort.digest(
        cohort.read(watch/'terminal.json'))


@pytest.mark.parametrize('bad', ['failed', 'gap', 'unfinished', 'early-seal', 'changed-events'])
def test_job_witness_unknown_or_incomplete_refuses(witness, bad):
    root, watch, plan, config, prepared, events, terminal = witness
    if bad == 'failed':
        events[2]['result'] = 'failed'
        terminal['outcomes']['42']['result'] = 'failed'
    elif bad == 'gap':
        del events[1]
    elif bad == 'unfinished':
        del events[2]
    elif bad == 'early-seal':
        terminal['observed_at'] = cohort.parsed(root/'closure-producers.json')['observed_at']-.01
    else:
        write(watch/'events.jsonl', b'{}\n')
    if bad != 'changed-events':
        raw = b''.join(cohort.canonical(event)+b'\n' for event in events)
        terminal['events_sha256'] = write(watch/'events.jsonl', raw)
    write(watch/'terminal.json', terminal)
    with pytest.raises(ValueError):
        closure.witness_seal(root, plan, config, prepared, whole.Budget(plan['expires_at']))


def test_engine_queries_are_fixed_read_only_and_independent(tmp_path, monkeypatch):
    binary = tmp_path/'engine'
    write(binary, b'pinned-test-reader')
    executable = cohort.runtime_file_read(binary)
    queries = []

    def query(binding, argv, budget):
        queries.append(argv)
        return 'public-key\t10.0.0.2/32\n' if argv[1] == 'show' else '{"users":[]}'

    process = closure.receiver.process_read(os.getpid())
    monkeypatch.setattr(closure, 'engine_live', lambda *args: process)
    monkeypatch.setattr(closure, 'engine_command', query)
    config = dict(role='RU', readbacks={
        'awg': dict(executable=executable, interface='fcopen31',
                    expected_sha256=cohort.digest(cohort.canonical({'public-key': '10.0.0.2/32'}))),
        'xray': dict(executable=executable, expected_sha256=cohort.digest(cohort.canonical({})))})
    closure.readbacks(config, whole.Budget(time.time()+60))
    assert queries == [[str(binary), 'show', 'fcopen31', 'allowed-ips'],
                       [str(binary), 'api', 'inbounduser', '--server=127.0.0.1:18085', '-tag=friends']]
    config['readbacks']['awg']['expected_sha256'] = 'f'*64
    with pytest.raises(ValueError, match='EFFECT_READBACK_MISMATCH'):
        closure.readbacks(config, whole.Budget(time.time()+60))


def test_component_missing_or_partial_cannot_attest(tmp_path, monkeypatch):
    root = tmp_path/'partial'
    root.mkdir(mode=0o700)
    config = dict(role='chat', components=[dict(kind='mailbox', root=str(root), plan_sha256='b'*64)])
    monkeypatch.setattr(closure, 'component_plan', lambda *args: {})
    with pytest.raises(ValueError, match='TERMINAL_REQUIRED'):
        closure.live_components({}, config, whole.Budget(time.time()+60))
    write(root/'sessions-quiescent.json', dict(result='SESSIONS_QUIESCENT'))
    monkeypatch.setattr(closure.ssh, 'observe', lambda *args: dict(result='RETIRING', activation_permitted=False))
    with pytest.raises(ValueError, match='NOT_QUIESCENT'):
        closure.live_components({}, config, whole.Budget(time.time()+60))


@pytest.fixture
def chat_producer(tmp_path, mailbox, monkeypatch):
    from control.capture_gate import initialize
    mailbox_root, mailbox_binding = mailbox
    root = tmp_path/'chat-proof'
    child = tmp_path/'chat-pam'
    root.mkdir(mode=0o700)
    child.mkdir(mode=0o700)
    gate = initialize(tmp_path/'gate')
    policy = tmp_path/'policy.json'
    write(policy, dict(capture_gate=str(gate.directory)))
    native = tmp_path/'native.py'
    write(native, b'raise SystemExit(75)\n')
    entry = tmp_path/'entry.json'
    write(entry, dict(policy=dict(path=str(policy)), entrypoint=str(native),
                     native=dict(path=str(native)), launcher=dict(path=str(native)), binding=dict(path=str(policy))))
    expires = int(time.time())+90
    op = 'synthetic-chat-proof-operation'
    manifest = 'a'*64
    child_plan = dict(operation=op, manifest_sha256=manifest, expires_at=expires,
                      source_sha256=cohort.digest(Path(closure.ssh.__file__).read_bytes()),
                      entrypoint_plan=dict(path=str(entry), sha256=cohort.digest(entry.read_bytes())))
    child_pin = write(child/'plan.json', child_plan)
    marker = gate.directory/'receiver-closed.json'
    closed_pin = write(marker, dict(operation=op, manifest_sha256=manifest))
    config = dict(role='chat', fence_id='synthetic-chat-fence',
                  components=[dict(kind='mailbox', root=str(child), plan_sha256=child_pin)],
                  gates=[dict(path=str(gate.directory), pins={name: list(pair) for name, pair in gate.pins.items()},
                              closed_sha256=closed_pin)], witness=None, paid_watch=None,
                  readbacks={'mailbox': mailbox_binding})
    plan, pin = operation(root, config, operation=op, expires_at=expires, manifest_sha256=manifest)
    monkeypatch.setattr(closure.ssh, 'observe', lambda *args: dict(result='SESSIONS_QUIESCENT',
        activation_permitted=False, outstanding_pids=[]))
    return root, child, gate, config, plan, pin


def test_real_gate_mailbox_join_produces_exact_consumable_schema(chat_producer):
    root, child, gate, config, plan, pin = chat_producer
    closure.prepare(root, pin)
    write(child/'sessions-quiescent.json', dict(result='SESSIONS_QUIESCENT'))
    proof = closure.attest(root, pin)
    assert proof['result'] == 'CLOSED' and proof['actions'] == ['chat-sync']
    binding = dict(path=str(root/'proof.json'), sha256=cohort.digest((root/'proof.json').read_bytes()),
                   source_sha256=config['source_sha256'], schema=proof['schema'], fence_id=config['fence_id'],
                   effective_bindings_sha256=config['effective_bindings_sha256'])
    assert whole.proofs_read(dict(plan, proofs={'chat': binding}), whole.Budget(plan['expires_at'])) == {
        'chat': binding['sha256']}
    assert closure.attest(root, pin) == proof
    before = {path.name: path.read_bytes() for path in root.iterdir()}
    observed = closure.observe(root, pin)
    assert observed['observed_at'] >= proof['observed_at']
    assert before == {path.name: path.read_bytes() for path in root.iterdir()}


def test_witness_preparation_cannot_follow_producer_terminal(chat_producer):
    root, child, gate, config, plan, pin = chat_producer
    write(child/'sessions-quiescent.json', dict(result='SESSIONS_QUIESCENT'))
    with pytest.raises(ValueError, match='PRECEDE_PRODUCERS'):
        closure.prepare(root, pin)
    assert not (root/'closure-prepared.json').exists()


def test_unsettled_gate_receipt_cannot_be_promoted(chat_producer):
    root, child, gate, config, plan, pin = chat_producer
    closure.prepare(root, pin)
    write(child/'sessions-quiescent.json', dict(result='SESSIONS_QUIESCENT'))
    write(gate.directory/'pending'/'unknown', b'uncertain effect')
    with pytest.raises(OSError, match='UNSETTLED_OPERATION'):
        closure.attest(root, pin)
    assert not (root/'proof.json').exists()


def test_final_proof_post_io_deadline_never_returns_closed(chat_producer, monkeypatch):
    root, child, gate, config, plan, pin = chat_producer
    closure.prepare(root, pin)
    write(child/'sessions-quiescent.json', dict(result='SESSIONS_QUIESCENT'))
    original = closure.save

    def delayed(path, value):
        original(path, value)
        if path.name == 'proof.json':
            monkeypatch.setattr(closure.time, 'time', lambda: plan['expires_at']+1)

    monkeypatch.setattr(closure, 'save', delayed)
    with pytest.raises(ValueError, match='DEADLINE'):
        closure.attest(root, pin)
    assert (root/'proof.json').exists()
    assert closure.observe(root, pin, history=True)['result'] == 'HISTORICAL_ONLY'


def test_composer_rejects_mutation_before_all_witnesses(synthetic_finalizer):
    root, pin, config, plan, capture = synthetic_finalizer
    config['sequence'] = [dict(kind='cohort', action='fence', root=str(root/'child'), plan_sha256='b'*64)]
    pin = write(root/'plan.json', plan)
    with pytest.raises(ValueError, match='ALL_FIVE_WITNESS'):
        closure.run(root, pin)
    assert not (root/'step-00-intent.json').exists()


def test_composer_never_accepts_arbitrary_shell_step(synthetic_finalizer):
    root, pin, config, plan, capture = synthetic_finalizer
    config['sequence'] = [dict(kind='shell', action='run', root=str(root/'child'), plan_sha256='b'*64)]
    pin = write(root/'plan.json', plan)
    with pytest.raises(ValueError, match='SEQUENCE_ACTION'):
        closure.run(root, pin)


@pytest.fixture
def entry_graph(tmp_path, monkeypatch):
    root = tmp_path/'entry'
    root.mkdir(mode=0o700)
    entry = dict(schema=1, operation='entry-graph-test', participant='NL1', entrypoint=str(root/'entry.py'))
    for role in ('native', 'paid', 'launcher', 'python'):
        path = root/(role+'.py')
        entry[role] = dict(path=str(path), sha256=write(path, (role+'\n').encode()))
    monkeypatch.setitem(whole.RECEIVERS, 'NL1', (entry['native']['sha256'], entry['paid']['sha256']))
    native_binding = dict(schema=1, kind='awg-register', capture_gate=str(root/'gate'),
        entry_path=entry['native']['path'], entry_sha256=entry['native']['sha256'], libraries=[entry['paid']])
    policy = dict(schema=1, generation='test', capture_gate=str(root/'gate'))
    for role, value in (('binding', native_binding), ('policy', policy)):
        path = root/(role+'.json')
        entry[role] = dict(path=str(path), sha256=write(path, value))
    write(Path(entry['entrypoint']), closure.receiver_entrypoint.render(entry))
    path = root/'plan.json'
    checksum = write(path, entry)
    child = dict(operation=entry['operation'], participant='NL1',
                 entrypoint_plan=dict(path=str(path), sha256=checksum))
    return root, child, entry


def test_entry_preflight_is_readonly_and_needs_no_closed_marker(entry_graph):
    root, child, entry = entry_graph
    before = {path.name: path.read_bytes() for path in root.iterdir()}
    assert closure.entry_plan_preflight(child, 'receiver', closure.Budget(time.time()+10)) == child['entrypoint_plan']
    assert before == {path.name: path.read_bytes() for path in root.iterdir()}
    assert not (root/'gate').exists()


@pytest.mark.parametrize('bad', ['operation', 'participant', 'pin', 'wrapper', 'native', 'policy', 'schema'])
def test_entry_preflight_rejects_mismatched_graph(entry_graph, bad):
    root, child, entry = entry_graph
    if bad == 'operation':
        entry['operation'] = 'fixture-staging'
    elif bad == 'participant':
        entry['participant'] = 'RU'
    elif bad == 'pin':
        child['entrypoint_plan']['sha256'] = 'f'*64
    elif bad == 'wrapper':
        write(Path(entry['entrypoint']), b'raise SystemExit(1)\n')
    elif bad == 'native':
        write(Path(entry['native']['path']), b'changed\n')
    elif bad == 'policy':
        write(Path(entry['policy']['path']), dict(schema=1, generation='other', capture_gate=str(root/'other')))
    else:
        entry['schema'] = 99
    if bad in ('operation', 'participant', 'schema'):
        child['entrypoint_plan']['sha256'] = write(root/'plan.json', entry)
    with pytest.raises(ValueError):
        closure.entry_plan_preflight(child, 'receiver', closure.Budget(time.time()+10))


def test_mailbox_preflight_uses_native_validator_without_install(entry_graph, monkeypatch):
    root, child, entry = entry_graph
    events = []
    monkeypatch.setattr(closure.mailbox_entrypoint, 'validate', lambda value: events.append(value))
    monkeypatch.setattr(closure.mailbox_entrypoint, 'render', closure.receiver_entrypoint.render)
    monkeypatch.setattr(closure.mailbox_entrypoint, 'install', lambda *args: pytest.fail('install during preflight'))
    closure.entry_plan_preflight(child, 'mailbox', closure.Budget(time.time()+10))
    assert events == [entry]
    entry['operation'] = 'fixture-staging'
    child['entrypoint_plan']['sha256'] = write(root/'plan.json', entry)
    with pytest.raises(ValueError, match='CLOSURE_ENTRY_OPERATION_PARTICIPANT'):
        closure.entry_plan_preflight(child, 'mailbox', closure.Budget(time.time()+10))
    assert events == [dict(entry, operation=child['operation'])]


def test_actual_mailbox_validator_reads_all_pins_before_closed_marker(entry_graph, monkeypatch):
    root, child, entry = entry_graph
    native = closure.mailbox_entrypoint.capture_mailbox
    monkeypatch.setattr(native, 'ROOT', root)
    monkeypatch.setattr(native, 'NATIVE', entry['native']['sha256'])
    (root/'app').mkdir(mode=0o700)
    checksum = write(root/'app/import.py', b'VALUE = 1\n')
    monkeypatch.setattr(native, 'IMPORTS', (('import.py', checksum),))
    entry.pop('paid')
    entry.update(schema='fc-mesh-mailbox-entrypoint-v1', entrypoint=str(root/'accept_membership.py'))
    binding = dict(schema='fc-mesh-mailbox-binding-v1', capture_gate=str(root/'gate'), native=entry['native'],
        python=entry['python'], imports=[dict(path=str(root/'app/import.py'), sha256=checksum)])
    entry['binding']['sha256'] = write(Path(entry['binding']['path']), binding)
    write(Path(entry['entrypoint']), closure.mailbox_entrypoint.render(entry))
    child['entrypoint_plan']['sha256'] = write(root/'plan.json', entry)
    closure.entry_plan_preflight(child, 'mailbox', closure.Budget(time.time()+10))
    assert not (root/'gate').exists()
    write(root/'app/import.py', b'VALUE = 2\n')
    with pytest.raises(ValueError):
        closure.entry_plan_preflight(child, 'mailbox', closure.Budget(time.time()+10))


@pytest.mark.parametrize('bad', ['operation', 'participant', 'entry_pin', 'child_pin', 'source', 'expiry', 'kind'])
def test_final_child_refusal_precedes_every_step_and_controller_intent(tmp_path, monkeypatch, bad):
    root = tmp_path/'finalizer'
    root.mkdir(mode=0o700)
    operation_id, expiry = 'source-graph-test', int(time.time())+90
    plan = dict(operation=operation_id, manifest_sha256='a'*64, expires_at=expiry)
    sequence, live = [], {}
    for role in closure.REQUIRED:
        directory = root/role
        directory.mkdir(mode=0o700)
        checksum = write(directory/'plan.json', dict(plan, role=role))
        item = dict(kind='proof', action='prepare', root=str(directory), plan_sha256=checksum)
        sequence.append(item)
        live[role] = dict(root=str(directory), plan_sha256=checksum)
    directory = root/'mailbox'
    directory.mkdir(mode=0o700)
    entry = dict(operation=operation_id, participant='NL1')
    if bad in ('operation', 'participant'):
        entry[bad] = 'fixture-staging' if bad == 'operation' else 'RU'
    checksum = write(directory/'entry.json', entry)
    child = dict(plan, schema=closure.ssh.MAILBOX_SCHEMA, participant='NL1',
        source_sha256=cohort.digest(Path(closure.ssh.__file__).read_bytes()),
        entrypoint_plan=dict(path=str(directory/'entry.json'), sha256=checksum), principal='root',
        authorized_key={}, journal='unused', sshd={}, sessions=[dict(session='c1')])
    if bad == 'entry_pin':
        child['entrypoint_plan']['sha256'] = 'f'*64
    elif bad == 'source':
        child['source_sha256'] = 'f'*64
    elif bad == 'expiry':
        child['expires_at'] -= 1
    elif bad == 'kind':
        child['schema'] = 'fc-mesh-ssh-retirement-plan-v1'
    checksum = write(directory/'plan.json', child)
    sequence.append(dict(kind='mailbox', action='prepare', root=str(directory),
                         plan_sha256='f'*64 if bad == 'child_pin' else checksum))
    config = dict(sequence=sequence, live=live)
    def plans(path, expected, **kwargs):
        if path == root:
            return plan, config, closure.Budget(expiry)
        return plan, dict(role=path.name, components=[]), closure.Budget(expiry)
    monkeypatch.setattr(closure, 'config_read', plans)
    monkeypatch.setattr(closure.mailbox_entrypoint, 'validate', lambda *args: pytest.fail('unbound entry validated'))
    monkeypatch.setattr(closure, 'prepare', lambda *args: pytest.fail('producer prepared before complete preflight'))
    with pytest.raises(ValueError):
        closure.run(root, 'b'*64)
    assert not list(root.glob('step-*')) and not (root/'cohort-controller.lock').exists()


@pytest.mark.parametrize('kind', ['receiver', 'ssh', 'mailbox', 'static', 'sender', 'cohort'])
def test_sequence_preflight_calls_each_typed_reader(tmp_path, monkeypatch, kind):
    root = tmp_path/'child'
    root.mkdir(mode=0o700)
    plan = dict(operation='typed-plan-test', manifest_sha256='a'*64, expires_at=int(time.time())+90)
    child = dict(plan, schema=closure.ssh.MAILBOX_SCHEMA if kind == 'mailbox' else 'fc-mesh-ssh-retirement-plan-v1')
    checksum = write(root/'plan.json', child)
    item = dict(kind=kind, root=str(root), plan_sha256=checksum)
    def typed(*args, **kwargs):
        raise ValueError('TYPED_READER_REACHED')
    module = closure.MODULES[kind]
    monkeypatch.setattr(module, 'load' if kind in ('sender', 'cohort') else 'load_plan', typed)
    with pytest.raises(ValueError, match='TYPED_READER_REACHED'):
        closure.sequence_child_preflight(plan, {}, item, closure.Budget(plan['expires_at']))


def test_remote_preflight_checks_every_item_with_one_worker_per_host(monkeypatch):
    from scripts import mesh_closure_step_rpc as remote
    from scripts.mesh_closure_rpc import ROLES
    barrier = threading.Barrier(3, timeout=5)
    lock = threading.Lock()
    active = set()
    checked = []
    sequence = [dict(kind='proof', action='prepare', role=role, rpc={}, step_sha256=str(index))
                for index, role in enumerate(('RU', 'NL1', 'NL2', 'http', 'chat', 'NL2'))]

    def observe(plan, item, budget):
        participant = ROLES[item['role']]
        with lock:
            assert participant not in active
            active.add(participant)
        barrier.wait()
        with lock:
            checked.append(item['step_sha256'])
            active.remove(participant)
        barrier.wait()

    monkeypatch.setattr(remote, 'preflight', observe)
    closure.source_graph_preflight({}, dict(sequence=sequence + [sequence[0]]), closure.Budget(time.time() + 10))
    assert sorted(checked) == [str(index) for index in range(6)]
    assert not active


def test_remote_preflight_failure_is_not_replaced_by_other_host_success(monkeypatch):
    from scripts import mesh_closure_step_rpc as remote
    sequence = [dict(kind='proof', action='prepare', role=role, rpc={}, step_sha256=role)
                for role in ('RU', 'NL1', 'NL2')]

    def observe(plan, item, budget):
        if item['role'] == 'NL1':
            raise ValueError('EXACT_REMOTE_REFUSAL')

    monkeypatch.setattr(remote, 'preflight', observe)
    with pytest.raises(ValueError, match='EXACT_REMOTE_REFUSAL'):
        closure.source_graph_preflight({}, dict(sequence=sequence), closure.Budget(time.time() + 10))


@pytest.mark.parametrize('failed_index', range(6))
def test_remote_preflight_failure_prevents_run_execution_and_step_intents(synthetic_finalizer, monkeypatch, failed_index):
    from scripts import mesh_closure_step_rpc as remote
    root, unused, config, plan, capture = synthetic_finalizer
    sequence = [dict(kind='proof', action='prepare', role=role, rpc={}, step_sha256=role)
                for role in closure.REQUIRED]
    sequence.append(dict(kind='receiver', action='fence', role='NL2', rpc={}, step_sha256='receiver'))
    config['sequence'] = sequence
    checksum = write(root/'plan.json', plan)
    checked, executed = [], []
    lock = threading.Lock()
    before_intents = {path.name: path.read_bytes() for path in root.glob('step-*-intent.json')}
    before_entries = set(root.iterdir())

    def observe(parent, item, budget):
        with lock:
            checked.append(item)
        if item == sequence[failed_index]:
            raise ValueError('EXACT_REMOTE_PREFLIGHT_REFUSAL')

    monkeypatch.setattr(remote, 'route', lambda parent, item: None)
    monkeypatch.setattr(remote, 'preflight', observe)
    monkeypatch.setattr(remote, 'execute', lambda *args: executed.append(args))
    monkeypatch.setattr(closure, 'execute_step', lambda *args: pytest.fail('closure started before preflight'))
    with pytest.raises(ValueError, match='^EXACT_REMOTE_PREFLIGHT_REFUSAL$'):
        closure.run(root, checksum)
    with lock:
        assert sequence[failed_index] in checked
    assert not executed
    assert {path.name: path.read_bytes() for path in root.glob('step-*-intent.json')} == before_intents
    assert set(root.iterdir()) == before_entries


def test_preflight_deadline_checked_after_last_read(tmp_path, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(closure.http.time, 'time', lambda: clock[0])
    budget = closure.Budget(110)
    def observed(*args):
        clock[0] = 111
    monkeypatch.setattr(closure, 'sequence_child_preflight', observed)
    with pytest.raises(ValueError, match='DEADLINE'):
        closure.source_graph_preflight({}, dict(sequence=[dict(kind='static', action='close')]), budget)


@pytest.mark.parametrize('fail_at', [None, 2, 7])
def test_run_dispatches_preflighted_sequence_and_finalizes_only_after_all_results(synthetic_finalizer, monkeypatch, fail_at):
    root, unused, config, plan, capture = synthetic_finalizer
    children, sequence, live = {}, [], {'http': {}}
    for role in closure.REQUIRED:
        directory = root/role
        directory.mkdir(mode=0o700)
        child_config = dict(role=role, components=[])
        child = dict(plan, steps={'closure': child_config})
        checksum = write(directory/'plan.json', child)
        children[directory] = (child, child_config)
        binding = dict(root=str(directory), plan_sha256=checksum)
        live[role] = binding
        sequence.append(dict(kind='proof', action='prepare', **binding))
    sequence += [dict(item, action='attest') for item in sequence]
    config.update(sequence=sequence, live=live)
    checksum = write(root/'plan.json', plan)
    original_config = closure.config_read
    def config_read(path, expected, **kwargs):
        if path in children:
            assert cohort.digest(closure.read(path/'plan.json')) == expected
            child, child_config = children[path]
            return child, child_config, closure.Budget(plan['expires_at'])
        return original_config(path, expected, **kwargs)
    monkeypatch.setattr(closure, 'config_read', config_read)
    checked, dispatched = [], []
    original_child = closure.sequence_child_preflight
    def child_read(*args):
        result = original_child(*args)
        checked.append(args[2]['root'])
        return result
    monkeypatch.setattr(closure, 'sequence_child_preflight', child_read)
    def dispatch(action, path, expected):
        index = len(dispatched)
        assert len(checked) == 5
        item = sequence[index]
        assert item['action'] == action and item['root'] == str(path) and item['plan_sha256'] == expected
        prefix = root/('step-'+str(index).zfill(2))
        intent = cohort.parsed(Path(str(prefix)+'-intent.json'))
        assert intent == dict(operation=plan['operation'], plan_sha256=checksum, step=item)
        dispatched.append((action, path.name))
        if index == fail_at:
            raise ValueError('CONTROLLED_CHILD_REFUSAL')
        return dict(result='TEST_CHILD_'+action.upper(), activation_permitted=False)
    monkeypatch.setattr(closure, 'prepare', lambda path, expected: dispatch('prepare', path, expected))
    monkeypatch.setattr(closure, 'attest', lambda path, expected: dispatch('attest', path, expected))
    monkeypatch.setattr(closure, 'http_observe', lambda *args: cohort.parsed(Path(config['proofs']['http']['path'])))
    def live_read(*args, **kwargs):
        assert len(dispatched) == 10 and len(list(root.glob('step-*-result.json'))) == 10
        return dict(result='TEST_LIVE_READBACK')
    monkeypatch.setattr(closure, 'live_status', live_read)
    if fail_at is not None:
        with pytest.raises(ValueError, match='CONTROLLED_CHILD_REFUSAL'):
            closure.run(root, checksum)
        assert len(dispatched) == fail_at+1
        assert len(list(root.glob('step-*-intent.json'))) == fail_at+1
        assert len(list(root.glob('step-*-result.json'))) == fail_at
        assert not (root/'finalized.json').exists()
        return
    receipt = closure.run(root, checksum)
    assert receipt['result'] == 'CAPTURE_PLAN_FINALIZED'
    assert dispatched == [(action, role) for action in ('prepare', 'attest') for role in closure.REQUIRED]
    for index, item in enumerate(sequence):
        result = cohort.parsed(root/('step-'+str(index).zfill(2)+'-result.json'))
        assert result == dict(operation=plan['operation'], plan_sha256=checksum, step=item,
            result=dict(result='TEST_CHILD_'+item['action'].upper(), activation_permitted=False))
    final = whole.plan_read(Path(config['output']), receipt['capture_plan_sha256'])
    assert whole.proofs_read(final, closure.Budget(plan['expires_at'])) == receipt['proofs']


def test_direct_file_cli_does_not_depend_on_pythonpath():
    import subprocess
    import sys
    for module in (cohort, closure):
        result = subprocess.run([sys.executable, '-I', str(Path(module.__file__).resolve()), '--help'],
                                env={'PATH': '/usr/bin:/bin'}, capture_output=True, timeout=5)
        assert result.returncode == 0, result.stderr


def test_staged_component_plan_does_not_forge_preparation(chat_producer):
    root, child, gate, config, plan, checksum = chat_producer
    original = config['components'][0]
    staged = root/'staged-child.json'
    staged.write_bytes((child/'plan.json').read_bytes())
    staged.chmod(0o600)
    item = dict(original, root=str(root/'not-created'), plan_path=str(staged))
    assert closure.component_plan(plan, item) == cohort.parsed(staged)
    assert not Path(item['root']).exists()
    write(staged, {'unbound': True})
    with pytest.raises(ValueError, match='COMPONENT_PLAN_PIN'):
        closure.component_plan(plan, item)


def test_component_runtime_is_pinned_and_restores_after_failure(tmp_path):
    path = tmp_path/'runtime-contract.json'
    checksum = write(path, {'schema': 'not-consumed-by-this-context-test'})
    item = dict(kind='sender', runtime_contract=dict(path=str(path), sha256=checksum))
    before = closure.sender.INPUT_CONTRACT, closure.sender.INPUT_CONTRACT_SHA256
    with pytest.raises(RuntimeError, match='injected'):
        with closure.component_runtime(item):
            assert closure.sender.INPUT_CONTRACT == path
            assert closure.sender.INPUT_CONTRACT_SHA256 == checksum
            raise RuntimeError('injected')
    assert (closure.sender.INPUT_CONTRACT, closure.sender.INPUT_CONTRACT_SHA256) == before
    item['kind'] = 'receiver'
    with pytest.raises(ValueError, match='RUNTIME_SCOPE'):
        with closure.component_runtime(item):
            pytest.fail('foreign runtime accepted')


@pytest.fixture
def restarted_engine(tmp_path, monkeypatch):
    current = closure.receiver.process_read(os.getpid())
    before = dict(current, pid=99999999, start='1')
    unit_file = tmp_path/'engine.service'
    write(unit_file, b'[Service]\n')
    properties = dict(ActiveState='active', SubState='running', Job='', MainPID=str(current['pid']),
                      NeedDaemonReload='no', FragmentPath=str(unit_file))
    monkeypatch.setattr(closure.receiver, 'unit_read', lambda *args: properties)
    monkeypatch.setattr(closure, 'engine_profile', lambda *args: {'immutable': True})
    native_read = closure.receiver.process_read

    def process_read(pid):
        if pid == before['pid']:
            raise FileNotFoundError()
        return native_read(pid)

    monkeypatch.setattr(closure.receiver, 'process_read', process_read)
    binding = dict(unit='fc-mesh-downstream-awg-ru.service', process=before,
        executable=cohort.runtime_file_read(Path(current['executable'])),
        witnessed_restart=dict(profile={'immutable': True}, files=[cohort.runtime_file_read(unit_file)]))
    witness = tmp_path/'witness'
    witness.mkdir(mode=0o700)
    age = float(Path('/proc/uptime').read_text().split()[0])-int(current['start'])/os.sysconf('SC_CLK_TCK')
    write(witness/'ready.json', dict(observed_at=time.time()-age-2))
    terminal = dict(result='OBSERVED_JOBS_DRAINED', observed_at=time.time(),
        outcomes={'1': dict(unit=binding['unit'], result='done')})
    write(witness/'terminal.json', terminal)
    return binding, dict(role='RU', witness={'root': str(witness)}), properties, terminal, current


def test_successful_witness_binds_actual_restarted_engine(restarted_engine):
    binding, config, properties, terminal, current = restarted_engine
    observed = closure.engine_live('awg', binding, config, whole.Budget(time.time()+60))
    closure.receiver.process_matches(observed, current)


@pytest.mark.parametrize('bad', ['job', 'unit', 'runtime', 'profile', 'startup'])
def test_restarted_engine_unknown_or_unpinned_refuses(restarted_engine, bad):
    binding, config, properties, terminal, current = restarted_engine
    if bad == 'job':
        terminal['outcomes']['1']['result'] = 'failed'
    elif bad == 'unit':
        terminal['outcomes']['1']['unit'] = 'other.service'
    elif bad == 'runtime':
        binding['witnessed_restart']['files'] = []
    elif bad == 'profile':
        binding['witnessed_restart']['profile'] = {'different': True}
    else:
        terminal['observed_at'] = 1
    write(Path(config['witness']['root'])/'terminal.json', terminal)
    with pytest.raises(ValueError):
        closure.engine_live('awg', binding, config, whole.Budget(time.time()+60))
