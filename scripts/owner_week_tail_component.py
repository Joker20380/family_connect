"""One-shot exact tail measurement in a fresh, network-isolated test fixture."""

import json
from collections import Counter
import os
from pathlib import Path
import subprocess
import time

from scripts import owner_week_successor as core
from scripts import owner_week_production_contract as contract
from scripts import owner_week_production_backend as backend
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_native_plan as native
from scripts import owner_week_preflight as preflight
from scripts import owner_week_operator_approval as approval
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox


SCOPE = 'DISPOSABLE_EXACT_TAIL_COMPONENT_ONLY'
NAMESPACE = 'family-connect-exact-tail-component-v1'
PRINCIPAL = 'family-connect-tail-test-authority'
HOME = Path('/home/fc-login')
WORKLOAD = dict(injected_http_requests=0, external_clients=0,
    description='Idle fixture HTTP publisher; no injected long request or production traffic. '
                'Normal fixture publishers remain active; maintenance timers held by the exact worker.')


def input_scope(value, specification, uid, home):
    config = value['configuration']
    core.require(uid == 993 and Path(home) == HOME and value.get('tail_component') is True and
        specification.get('tail_component') is True and specification.get('component_scope') == SCOPE and
        specification['production_credentials'] == [] and
        specification['scope'] == approval.DISPOSABLE_SCOPE and value['production_effects'] is False and
        config['scope'] == approval.DISPOSABLE_SCOPE and config['production_credentials'] == [] and
        config['fixture_operation'] == specification['fixture_operation'] and
        config['technical_pre_switch'] is True, 'TAIL_DISPOSABLE_ONLY')
    core.require(value['test_signing_key'] == str(HOME/'test-signing-key') and
        value['tools'] == '/opt/fc-native/tools' and
        value['login_source'] == '/opt/fc-native/login/fc_owner_autostart.py' and
        Path(value['ledger_root']) == HOME/'native'/config['operation'], 'TAIL_PRIVATE_PATHS')
    core.require(set(config['targets']) == {'RU', 'NL1', 'NL2'}, 'TAIL_ALL_TARGETS_REQUIRED')
    for role, links in sandbox.NATIVE_LINKS.items():
        expected = {mac: dict(address=address, peer=peer)
            for unused_name, mac, address, peer, unused_backend in links}
        core.require(config['targets'][role]['role'] == role and config['targets'][role]['links'] == expected,
                     'TAIL_EXACT_NETWORK_REQUIRED')


def save(path, value):
    sandbox.save(path, value)


def signed_authorization(root, label, value, key):
    public = key.with_suffix('.pub')
    raw_public = core.read_bound(public, core.binding(public))
    anchor = Path('/etc/fc-tail-component.pub')
    anchor_binding = core.binding(anchor)
    core.require(anchor_binding['uid'] == 0 and anchor_binding['mode'] == 0o644 and
        raw_public == core.read_bound(anchor, anchor_binding) and
        core.digest(raw_public) != approval.OPERATOR_PUBLIC_KEY_SHA256 and
        core.binding(key)['mode'] == 0o600, 'TAIL_TEST_AUTHORITY_ONLY')
    statement = root/(label+'.authorization.json')
    document = dict(value, scope=SCOPE, namespace=NAMESPACE, full_r2_admission=False,
        production_authorization=False, source_sha256=core.digest(Path(__file__).read_bytes()))
    save(statement, document)
    subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', str(key), '-n', NAMESPACE, str(statement)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10)
    signature = statement.with_suffix(statement.suffix+'.sig')
    signature.chmod(0o600)
    allowed = root/(label+'.allowed-signers')
    words = raw_public.decode('ascii').strip().split()
    core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'TAIL_TEST_PUBLIC_KEY')
    sandbox.put(allowed, PRINCIPAL+' namespaces="'+NAMESPACE+'" '+' '.join(words[:2])+'\n', 0o600)
    result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', str(allowed), '-I', PRINCIPAL,
        '-n', NAMESPACE, '-s', str(signature)], input=core.canonical(document), capture_output=True, timeout=10)
    core.require(result.returncode == 0, 'TAIL_TEST_SIGNATURE_REFUSED')
    return dict(document=document, statement=dict(path=str(statement), **core.binding(statement)),
        signature=dict(path=str(signature), **core.binding(signature)), public_sha256=core.digest(raw_public))


def authorization_current(authorization, now):
    document = authorization['document']
    core.require(document['scope'] == SCOPE and document['full_r2_admission'] is False and
        document['production_authorization'] is False and document['not_before'] <= now < document['not_after'],
        'TAIL_AUTHORIZATION_EXPIRED_OR_WRONG_SCOPE')
    core.require(core.read_bound(authorization['statement']['path'], authorization['statement']) ==
        core.canonical(document), 'TAIL_AUTHORIZATION_CHANGED')
    core.read_bound(authorization['signature']['path'], authorization['signature'])


def network(config, route=None, plan=None, evidence=None):
    observations = {}
    for role in ('RU', 'NL1', 'NL2') if route is not None else ('RU',):
        elapsed = None
        if route is None:
            result = subprocess.run(['/usr/bin/python3', '-I', '-c', approval.DISPOSABLE_READBACK],
                capture_output=True, check=True, timeout=15, env={'PATH':'/usr/bin:/bin', 'LANG':'C'})
            observed = json.loads(result.stdout)
        else:
            started = time.monotonic_ns()
            observed = route.remote_json(plan, role, approval.DISPOSABLE_READBACK, {},
                                         timeout=20, evidence_dir=evidence)
            elapsed = time.monotonic_ns()-started
        approval.verify_disposable_network(observed, config['targets'][role], config['authority_sha256'], int(time.time()),
                                          authenticated_elapsed_ns=elapsed)
        observations[role] = dict(observed, authenticated_elapsed_ns=elapsed)
    return observations


def measured(root, name, action, spans):
    started = time.monotonic_ns()
    save(root/(name+'.intent.json'), dict(scope=SCOPE, started_monotonic_ns=started,
        at=time.time(), outcome='UNKNOWN', replay=False, full_r2_stage=False))
    try:
        value = action()
    except Exception as error:
        finished = time.monotonic_ns()
        save(root/(name+'.failure.json'), dict(scope=SCOPE, started_monotonic_ns=started,
            finished_monotonic_ns=finished, elapsed_ns=finished-started, outcome='UNKNOWN', replay=False,
            full_r2_stage=False, reason=backend.safe_reason(error)))
        raise
    finished = time.monotonic_ns()
    save(root/(name+'.readback.json'), value)
    span = dict(name=name, started_monotonic_ns=started, finished_monotonic_ns=finished,
        elapsed_ns=finished-started, readback_sha256=core.binding(root/(name+'.readback.json'))['sha256'])
    save(root/(name+'.component-receipt.json'), dict(span, scope=SCOPE,
        result='COMPONENT_ACTION_RETURNED', full_r2_stage=False))
    spans.append(span)
    return value


def grant_prerequisites(route, plan, root):
    source = ('import sys; sys.dont_write_bytecode=True; sys.path.insert(0,"/opt/fc-source"); '
        'from scripts.owner_week_issuance_images import native_tail_prerequisites; '
        'print(json.dumps(native_tail_prerequisites(P["role"], live=True)))')
    observations = {}
    for role in ('RU', 'NL1', 'NL2'):
        observations[role] = route.remote_json(plan, role, source, dict(role=role),
            timeout=30, evidence_dir=root/'evidence')
    save(root/'grant-prerequisites.readback.json', observations)
    return observations


def setup_grants(route, plan, root, effect):
    grant_prerequisites(route, plan, root)
    for node in ('NL1', 'NL2'):
        effect('grant-'+node, lambda node=node: route._once(plan, 'grants-'+node,
            lambda: route.remote_json(plan, node, route.APPLY_GRANTS,
                dict(plan=plan, node=node, cleanup_source=route.GRANT_CLEANUP),
                timeout=90, evidence_dir=root/'evidence')),
            lambda node=node: route.remote_json(plan, node, route.VERIFY_GRANTS,
                dict(plan=plan), timeout=30, evidence_dir=root/'evidence'))


def resolve_prepared_route(route, plan, candidate, root):
    acceptance = primitives.command_acceptance
    core.require(plan['r1']['candidate_sha256'] == candidate.sha256 and
        plan['operation'] == candidate.value['operation'], 'TAIL_PREPARE_CANDIDATE')
    reader = acceptance.NativeCommandAcceptance(candidate, plan, route.GRANT_CLEANUP,
        route_cleanup_source=route.ROUTE_CLEANUP)
    command = primitives.Command('STAGE_NEW_ROUTE', 'prepare', 'RU', 'PINNED_SCOPED_STDIN_PROGRAM', (), (),
        True, core.digest((route.REMOTE_COMMON+route.PREPARE_ROUTE).encode()), plan['_sha256'])
    receipt_path = Path(plan['local']['root'])/'receipts/prepare.json'
    receipt_binding = core.binding(receipt_path)
    receipt = json.loads(core.read_bound(receipt_path, receipt_binding))
    core.require(receipt['operation'] == plan['operation'] and receipt['plan_sha256'] == plan['_sha256'] and
        receipt['phase'] == 'prepare', 'TAIL_PREPARE_RECEIPT_SCOPE')
    observations = []
    intervals = []
    facts = []
    for index in range(2):
        started = time.monotonic_ns()
        started_at = int(time.time())
        observed = route.remote_json(plan, 'RU', acceptance.ROUTE_PREPARE_READBACK,
            dict(plan=plan, files=acceptance.route_prepare_files(candidate, plan)),
            timeout=30, evidence_dir=Path(plan['local']['root'])/'evidence')
        finished = time.monotonic_ns()
        now = int(time.time())
        core.require(observed['operation'] == plan['operation'] and observed['plan_sha256'] == plan['_sha256'] and
            observed['read_only'] is True and observed['boot_id'] ==
            Path('/proc/sys/kernel/random/boot_id').read_text().strip() and
            started <= observed['monotonic_ns'] <= finished and
            plan['created_at'] <= receipt['at'] <= started_at <= observed['observed_at'] <= now and
            now < plan['forward_expires_at'] and finished-started < 120000000000,
            'TAIL_PREPARE_READBACK_SCOPE_OR_FRESHNESS')
        facts.append(reader.route_prepare(command, observed))
        observations.append(observed)
        intervals.append(dict(started_monotonic_ns=started, finished_monotonic_ns=finished))
    stable = lambda value: {key: item for key, item in value.items() if key not in ('observed_at', 'monotonic_ns')}
    core.require(stable(observations[0]) == stable(observations[1]), 'TAIL_PREPARE_CHANGED_DURING_READBACK')
    resolved = facts[-1]['native_receipt']
    stable_receipt = lambda value: {key: item for key, item in value.items() if key not in ('expiry_timer', 'plan_sha256')}
    core.require(stable_receipt(receipt['result']) == stable_receipt(resolved) and all(
        receipt['result']['expiry_timer'][key] == resolved['expiry_timer'][key]
        for key in ('Id', 'LoadState', 'ActiveState', 'SubState')), 'TAIL_PREPARE_PRODUCER_CONTRADICTION')
    core.read_bound(receipt_path, receipt_binding)
    save(root/('prepare-independent-'+str(time.monotonic_ns())+'.json'), dict(scope=SCOPE,
        full_r2_stage=False, receipt_binding=receipt_binding, observations=observations,
        intervals=intervals, facts=facts, result='INDEPENDENT_PREPARE_READBACK'))
    return resolved


def setup(value, root):
    config = value['configuration']
    previous_root = Path(value['predecessor_root'])
    previous = contract.load_disposable_predecessor(previous_root, value['tools'],
        issuance.read(previous_root/'bootstrap-manifest.json'), value['predecessor_manifest_sha256'], int(time.time()))
    core.require(previous.origin == 'DISPOSABLE_BASELINE' and
        previous.descriptor.value['simulation_only'] is True, 'TAIL_FRESH_DISPOSABLE_BASELINE_ONLY')
    created = int(time.time())
    generation = core.prepare_generation(previous.descriptor.value, created, config['operation'], value['ports'])
    evidence = root/'preflight'
    evidence.mkdir(mode=0o700)
    live = preflight.collect_authenticated(previous.descriptor.value, generation, value['tools'], previous_root,
                                          value['login_source'], evidence)
    candidate = contract.issue_candidate(previous, created, config['operation'], value['ports'],
                                         live.value['RU']['units'], value['tools'], previous_root)
    observations = native.collect_inputs(previous, candidate, value['tools'], previous_root, evidence)
    sources = backend.source_manifest()
    directory = root/'native-plan'
    plan = native.issue(previous, candidate, issuance.read(previous_root/'plan.json'), observations, directory, sources)
    directory.mkdir(mode=0o700)
    for name in ('journal', 'receipts', 'evidence'):
        (directory/name).mkdir(mode=0o700)
    save(directory/'plan.json', plan)
    sandbox.put(directory/'plan.sha256', core.digest(core.canonical(plan))+'\n', 0o600)
    def resolve(route, plan, phase, *, fresh):
        core.require(phase == 'prepare' and fresh is True and previous.origin == 'DISPOSABLE_BASELINE',
                     'TAIL_RESOLVER_SCOPE')
        authorization_current(authorization, int(time.time()))
        return resolve_prepared_route(route, plan, candidate, root)

    composition = native.composition(directory, previous, candidate, value['tools'], sources,
                                     receipt_resolver=resolve)
    from scripts import owner_week_timer_coordination as timers
    timers.bind_component(composition, previous)
    route, recovery, plan = composition['route'], composition['recovery'], composition['plan']
    environments = network(config, route, plan, directory/'evidence')
    authorization = signed_authorization(root, 'setup', dict(operation=plan['operation'],
        native_plan_sha256=plan['_sha256'], candidate_sha256=candidate.sha256, sources=sources,
        not_before=int(time.time()), not_after=int(time.time())+600,
        environment_sha256=contract.sha(environments), purpose='REAL_PREREQUISITES_AND_OWN_TIMER_RECOVERY_NOT_R2_STAGES'),
        Path(value['test_signing_key']))
    spans = []

    def effect(name, action, readback):
        authorization_current(authorization, int(time.time()))
        network(config, route, plan, directory/'evidence')
        return measured(root, 'setup-'+name, lambda: dict(producer=action(), independent=readback()), spans)

    setup_effects(route, recovery, plan, directory, effect)
    save(root/'setup-complete.json', dict(scope=SCOPE, full_r2_stages_completed=False,
        native_plan_sha256=plan['_sha256'], authorization=authorization, spans=spans))
    return previous, candidate, composition, authorization


def setup_effects(route, recovery, plan, directory, effect):
    setup_grants(route, plan, directory, effect)
    effect('route', lambda: route._once(plan, 'prepare', lambda: route.remote_json(plan, 'RU', route.PREPARE_ROUTE,
        dict(plan=plan, cleanup_source=route.ROUTE_CLEANUP), timeout=120, evidence_dir=directory/'evidence')),
        lambda: route.observe_status(directory))
    effect('owner', lambda: route._once(plan, 'forward', lambda: route.start_owner(plan)), lambda: route.verify_route(plan))
    effect('carriers', recovery.stage, recovery.status)
    effect('qualification', recovery.qualify, lambda: recovery.remote(
        primitives.command_acceptance.CONSUMERS_READBACK + primitives.command_acceptance.QUALIFICATION_READBACK +
        '\nprint(json.dumps(observation))', recovery.payload(installed=False), timeout=60))


WORKER_READBACK = r'''
audit=cr_audit();records={}
for name in ('rebind-launch-intent','rebind-worker-entered','actual-switch-intent','load-rebound',
 'http-stop-intent','http-old-stopped','actual-http-switch-intent','http-rebound','consumers-rebound'):
 path=audit/(name+'.json');before=binding(path);value=cr_json(path);after=binding(path)
 require(before==after and value['operation']==P['plan']['operation'] and
  value['plan_sha256']==P['plan']['_sha256'],'TAIL_WORKER_RECORD_SCOPE')
 records[name]=dict(record=value,binding=after,mtime_ns=path.stat().st_mtime_ns)
for unit in CR_UNITS:
 record=cr_json(audit/('override-applied-'+unit+'.json'))
 require(record['completed_monotonic_ns']<record['guard']['expires_monotonic_ns'],'TAIL_SWITCH_EXPIRED')
 require(record['guard']['admission_sha256']==hashlib.sha256(canonical(P['switch_admission'])).hexdigest(),'TAIL_SWITCH_ADMISSION_CHANGED')
 records['override-'+unit]=record
print(json.dumps(cr_stamp(records=records,read_only=True,remote_mutations=False)))
'''


def worker_metrics(records):
    stamp = lambda name: records[name]['mtime_ns']
    worker = stamp('consumers-rebound')-stamp('rebind-launch-intent')
    drain = stamp('http-old-stopped')-stamp('http-stop-intent')
    actual = stamp('consumers-rebound')-stamp('rebind-worker-entered')
    core.require(0 <= drain <= actual <= worker, 'TAIL_WORKER_TIMELINE')
    return dict(worker_receipt_interval_ns=worker, drain_receipt_interval_ns=drain,
        actual_worker_interval_ns=actual, dispatch_before_worker_ns=worker-actual,
        worker_excluding_drain_ns=actual-drain,
        basis='Same-host durable receipt mtimes; includes dispatch/readback/fsync, not pure CPU time.')


def post_setup_collection(value, root, previous, candidate, composition, setup_auth):
    authorization_current(setup_auth, int(time.time()))
    route, recovery, plan = (composition[key] for key in ('route', 'recovery', 'plan'))
    core.require(previous.origin == 'DISPOSABLE_BASELINE' and
        setup_auth['document']['operation'] == plan['operation'] and
        setup_auth['document']['native_plan_sha256'] == plan['_sha256'] and
        setup_auth['document']['candidate_sha256'] == candidate.sha256, 'TAIL_POST_SETUP_SCOPE')
    contract.verify_sources()
    started = time.monotonic_ns()
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    observation = preflight.collect_observation(previous.descriptor.value, candidate.value['generation'], value['tools'],
        value['predecessor_root'], value['login_source'], root/'preflight', _started_monotonic_ns=started)
    preflight.validate_inventory_identity(observation, previous.descriptor.value,
        candidate.value['generation'], int(time.time()))
    verified_route = route.verify_route(plan)
    acceptance = primitives.command_acceptance
    reader = acceptance.NativeCommandAcceptance(candidate, plan, route.GRANT_CLEANUP,
        route_cleanup_source=route.ROUTE_CLEANUP, consumer_manifest=recovery.manifest,
        consumer_provenance=recovery.provenance)
    consumers = recovery.remote(acceptance.CONSUMERS_READBACK+acceptance.QUALIFICATION_READBACK+
        '\nprint(json.dumps(observation))', recovery.payload(installed=False), timeout=60)
    source_started, source_wall = time.monotonic_ns(), int(time.time())
    consumers['gateway_sources'] = recovery._source_proofs()
    consumers['gateway_source_read'] = dict(qualification_sha256=contract.sha(consumers['qualification']),
        response_sha256=contract.sha(consumers['gateway_sources']), boot_id=boot, started_at=source_wall,
        finished_at=int(time.time()), started_monotonic_ns=source_started, elapsed_ns=time.monotonic_ns()-source_started)
    command = primitives.Command('QUALIFY_CONSUMERS', 'qualify_consumers', 'RU', 'PINNED_SCOPED_STDIN_PROGRAM',
        (), (), False, core.digest(recovery.qualify_source.encode()), plan['_sha256'])
    qualification = reader.qualify(command, consumers, consumers['qualification']['intent']['at'], int(time.time()))
    grants = {}
    for node in ('NL1', 'NL2'):
        observed = route.remote_json(plan, node, acceptance.GRANTS_READBACK, dict(plan=plan, node=node),
            timeout=30, evidence_dir=root/'native-plan/evidence')
        command = primitives.Command('PREPARE_NEW_GENERATION', 'grants-'+node, node,
            'PINNED_SCOPED_STDIN_PROGRAM', (), (), False, core.digest(route.APPLY_GRANTS.encode()), plan['_sha256'])
        core.require(observed['operation'] == plan['operation'] and observed['plan_sha256'] == plan['_sha256'] and
            observed['read_only'] is True, 'TAIL_POST_SETUP_GRANT_SCOPE')
        grants[node] = dict(observation=observed, facts=reader.grants(command, observed),
            resources=reader.grant_resources(command, observed))
    catalog = primitives.transition.resource_catalog(candidate.value['generation'])
    for category, names in observation['occupied'].items():
        expected = [item['name'] for item in catalog.values() if item['category'] == category and
            item['stage'] in ('STAGE_NEW_ROUTE', 'PREPARE_NEW_GENERATION', 'STAGE_CONSUMERS')]
        core.require(Counter(names) == Counter(expected), 'TAIL_POST_SETUP_RESOURCE_SCOPE')
    record = dict(scope=SCOPE, full_r2_admission=False, production_authorization=False,
        candidate_sha256=candidate.sha256, predecessor_sha256=previous.descriptor.sha256,
        collection=observation, route=verified_route, consumers=consumers,
        qualification=qualification, grants=grants, started_monotonic_ns=started,
        finished_monotonic_ns=time.monotonic_ns(), boot_id=boot)
    save(root/'post-setup-collection.json', record)
    admission = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], boot_id=boot,
        collected_monotonic_ns=started, expires_monotonic_ns=started+120000000000,
        inventory_sha256=contract.sha(record), collector_source_sha256=core.binding(__file__)['sha256'],
        scope=SCOPE, full_r2_admission=False)
    component_admission_current(admission, plan)
    return admission


def component_admission_current(admission, plan):
    core.require(admission['scope'] == SCOPE and admission['full_r2_admission'] is False and
        admission['operation'] == plan['operation'] and admission['plan_sha256'] == plan['_sha256'] and
        admission['boot_id'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip() and
        admission['expires_monotonic_ns']-admission['collected_monotonic_ns'] == 120000000000 and
        admission['collected_monotonic_ns'] <= time.monotonic_ns() < admission['expires_monotonic_ns'],
        'TAIL_COMPONENT_ADMISSION_SCOPE_OR_EXPIRED')


def run(filename):
    os.umask(0o077)
    filename = Path(filename).absolute()
    binding = core.binding(filename)
    core.require(binding['uid'] == os.geteuid() and binding['mode'] == 0o600 and
        filename.parent == HOME/'native' and filename.resolve() == filename, 'TAIL_INPUT_CUSTODY')
    value = json.loads(core.read_bound(filename, binding))
    marker = Path('/etc/fc-tail-component.json')
    marker_binding = core.binding(marker)
    core.require(marker_binding['uid'] == 0 and marker_binding['mode'] == 0o644, 'TAIL_IMAGE_MARKER_CUSTODY')
    specification = json.loads(core.read_bound(marker, marker_binding))
    input_scope(value, specification, os.geteuid(), Path.home())
    config = value['configuration']
    runtime.verify_capsule('/opt/fc-source', config['source_capsule'])
    core.require(specification['source_capsule_sha256'] == contract.sha(config['source_capsule']), 'TAIL_IMAGE_SOURCE_BINDING')
    network(config)
    root = Path(value['ledger_root'])
    core.require(not root.exists() and root.parent.resolve() == root.parent, 'TAIL_NO_REPLAY')
    root.mkdir(mode=0o700)
    save(root/'component-entry.intent.json', dict(scope=SCOPE, input_sha256=binding['sha256'],
        setup_is_not_r2=True, full_admission_issued=False, at=time.time(), outcome='UNKNOWN'))
    setup_started = time.monotonic_ns()
    previous, candidate, composition, setup_auth = setup(value, root)
    setup_finished = time.monotonic_ns()
    return component_tail(value, root, previous, candidate, composition, setup_auth, setup_started, setup_finished)


def component_tail(value, root, previous, candidate, composition, setup_auth, setup_started, setup_finished):
    config = value['configuration']
    route, recovery, plan = composition['route'], composition['recovery'], composition['plan']
    network(config, route, plan, root/'native-plan/evidence')
    switch_admission = post_setup_collection(value, root, previous, candidate, composition, setup_auth)
    authorization = signed_authorization(root, 'component', dict(operation=plan['operation'],
        native_plan_sha256=plan['_sha256'], setup_sha256=core.binding(root/'setup-complete.json')['sha256'],
        switch_admission=switch_admission, not_before=int(time.time()), not_after=int(time.time())+120,
        purpose='EXACT_TAIL_ONLY_NOT_FULL_EXECUTION', workload=WORKLOAD), Path(value['test_signing_key']))
    payload = recovery.payload
    recovery.payload = lambda **fields: payload(switch_admission=switch_admission, **fields)
    spans = []
    component_started = time.monotonic_ns()

    from scripts import owner_week_login_binding as login_binding
    authorization_current(authorization, int(time.time()))
    login_context = login_binding.DisposableLoginContext(value, root, previous, candidate, composition,
                                                        authorization, switch_admission)
    measured(root, 'login-install', lambda: login_binding.execute(login_context, spans), spans)
    authorization_current(authorization, int(time.time()))
    component_admission_current(switch_admission, plan)
    measured(root, 'switch-dispatch', recovery.rebind, spans)

    def await_switch():
        deadline = time.monotonic()+120
        while True:
            observed = recovery.status()
            save(root/('switch-observation-'+str(time.monotonic_ns())+'.json'), observed)
            core.require('rebind-refused' not in observed.get('records', {}), 'TAIL_WORKER_REFUSED_NO_REPLAY')
            if 'rebound' in observed:
                return observed
            core.require(time.monotonic()<deadline, 'TAIL_SWITCH_UNKNOWN_NO_REPLAY')
            time.sleep(.25)

    terminal = measured(root, 'switch-independent-terminal', await_switch, spans)
    worker = measured(root, 'worker-independent', lambda: recovery.remote(WORKER_READBACK, timeout=30), spans)
    bindings = measured(root, 'post-bindings', lambda: recovery.remote(primitives.BINDING_READBACK, timeout=60), spans)
    rebound = terminal['rebound']
    core.require(rebound['result'] == 'CONSUMERS_REBOUND' and
        bindings['operation'] == rebound['operation'] == plan['operation'] and
        bindings['plan_sha256'] == rebound['plan_sha256'] == plan['_sha256'] and
        bindings['remote_mutations'] is False and bindings['manifest_sha256'] == recovery.manifest_sha256 and
        set(bindings['units']) == set(primitives.adapter.UNITS.values()) and
        set(bindings['live']) == {primitives.adapter.UNITS[name] for name in ('load', 'http')},
        'TAIL_BINDINGS_INCOMPLETE')
    for unit, observed in bindings['live'].items():
        core.require(rebound['live'][unit]['verified'] is True and all(
            observed['state'][field] == rebound['live'][unit]['state'][field]
            for field in ('InvocationID', 'MainPID')), 'TAIL_LIVE_BINDINGS_CHANGED')
    before = measured(root, 'timers-before', lambda: recovery.remote(primitives.TIMER_READBACK, timeout=60), spans)
    primitives.verify_native_timer_holds(before, plan['operation'], plan['_sha256'], restored=False)
    authorization_current(setup_auth, int(time.time()))
    network(config, route, plan, root/'native-plan/evidence')
    measured(root, 'timer-restoration', recovery.finish_current, spans)
    after = measured(root, 'timers-independent', lambda: recovery.remote(primitives.TIMER_READBACK, timeout=60), spans)
    primitives.verify_native_timer_holds(after, plan['operation'], plan['_sha256'], restored=True)
    from scripts import owner_week_timer_coordination as timers
    measured(root, 'ordered-timers-independent', lambda: recovery.remote(timers.READBACK,
        recovery.payload(timers_restored=True), timeout=30), spans)
    core.require(before['definitions'] == after['definitions'] and
        before['record_bindings']['timers-hold-intent'] == after['record_bindings']['timers-hold-intent'],
        'TAIL_TIMER_CUSTODY_CHANGED')
    result = dict(scope=SCOPE, status='EXACT_TAIL_COMPONENT_OBSERVED', full_r2_acceptance=False,
        full_r2_admission_issued=False, production_effects=False, operation=plan['operation'],
        plan_sha256=plan['_sha256'], setup_elapsed_ns=setup_finished-setup_started, spans=spans,
        post_setup_precomponent_checks_ns=component_started-setup_finished,
        component_elapsed_ns=time.monotonic_ns()-component_started,
        worker=worker_metrics(worker['records']), workload=WORKLOAD,
        component_switch_admission=switch_admission, component_authorization=authorization,
        unmeasured=['Full R2 stage boundaries, authorization and command/stage ledgers',
            'Production network/load variability', 'Scheduled issuance, process-death/resume and logout/relogin acceptance'])
    save(root/'component-terminal.json', result)
    return result
