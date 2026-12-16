"""Exact disposable login composition. Existing sandbox authority only; no production caller."""

import ast
import ctypes
from dataclasses import asdict
import importlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import time

from scripts import owner_week_login_contract as lifetime
from scripts import owner_week_login_contract_adapter as derivative
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


SCHEMA = 'fc-disposable-login-binding-v1'
ROOT_MODULES = ('owner_week_login_binding', 'owner_week_login_contract', 'owner_week_login_contract_adapter',
    'owner_week_login_invariance_review', 'owner_week_login_systemd_probe', 'owner_week_login_lifecycle',
    'owner_week_tail_component')


def import_closure():
    root = Path(__file__).resolve().parents[1]
    pending = ['scripts.' + name for name in ROOT_MODULES]
    records = {}
    while pending:
        name = pending.pop()
        if name in records:
            continue
        path = root/(name.replace('.', '/')+'.py')
        raw = path.read_bytes()
        module = importlib.import_module(name)
        core.require(Path(module.__file__).resolve() == path and not path.is_symlink(), 'LOGIN_IMPORT_ORIGIN')
        records[name] = dict(path=str(path.relative_to(root)), sha256=core.digest(raw), origin=str(path))
        for node in ast.parse(raw).body:
            if isinstance(node, ast.ImportFrom) and node.module == 'scripts':
                pending.extend('scripts.'+alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('scripts.'):
                pending.append(node.module)
            elif isinstance(node, ast.Import):
                pending.extend(alias.name for alias in node.names if alias.name.startswith('scripts.'))
    return records


def manifest(plan, config_sha256, accepted):
    core.require(all(getattr(lifetime, name) is getattr(derivative.review, name)
        for name in ('require', 'digest', 'command_record')) and derivative.require is derivative.review.require,
        'LOGIN_REVIEW_FUNCTION_BINDINGS')
    rendered = derivative.render(accepted, plan, config_sha256)
    script = Path(plan['local']['root'])/'owner-package/scoped-login.py'
    return dict(schema=SCHEMA, contract_schema=lifetime.SCHEMA, production_admission=False,
        full_r2_acceptance=False, operation=plan['operation'], plan_sha256=plan['_sha256'],
        target=plan['paths']['owner_unit'], config_sha256=config_sha256,
        imports=import_closure(), frozen_login_sha256=core.digest(accepted),
        import_contract=dict(roots=list(ROOT_MODULES), top_level_closure=True,
            lazy_login_dependencies=['scripts.owner_week_tail_component', 'scripts.owner_week_issuance_runtime',
                                     'scripts.owner_week_login_binding']),
        review_functions={name:core.digest(inspect.getsource(getattr(derivative.review, name)).encode())
                          for name in ('require', 'digest', 'command_record')},
        frozen_tools=dict(core.TOOL_HASHES), provenance=derivative.provenance(),
        protocol_sha256=core.digest(lifetime.CLIENT.encode()), derived_sha256=core.digest(rendered),
        acceptance_method_sha256=derivative.SourceOfflineAcceptance.login.source_sha256,
        installer_argv=['/usr/bin/python3', '-I', str(script), '--install'],
        reader_argv=['/usr/bin/python3', '-I', '-c', derivative.LOGIN_READBACK],
        reader_payload=dict(script=str(script), source_sha256=core.digest(rendered)))


def prerequisites(plan):
    core.require(os.geteuid() == 993 and Path.home() == Path('/home/fc-login') and
        os.environ.get('XDG_RUNTIME_DIR') == '/run/user/993', 'LOGIN_DISPOSABLE_USER_RUNTIME')
    runtime = Path('/run/user/993')
    metadata = runtime.lstat()
    core.require(metadata.st_uid == 993 and metadata.st_mode & 0o777 == 0o700 and
        (runtime/'systemd/private').is_socket(), 'LOGIN_PRIVATE_USER_MANAGER')
    library = ctypes.CDLL('libsystemd.so.0')
    for symbol in ('sd_bus_new', 'sd_bus_get_property', 'sd_bus_message_enter_container', 'sd_bus_message_read_basic'):
        getattr(library, symbol)
    with_descriptor = lifetime.OwnedPidfd(os.getpid())
    try:
        with_descriptor.verify()
    finally:
        closed = with_descriptor.close()
    core.require(not closed['lost_or_reused'] and not closed['errors'], 'LOGIN_PIDFD_PREREQUISITE')
    state, unused = lifetime.probe.properties(plan['paths']['owner_unit'])
    core.require(set(lifetime.probe.PROPERTIES) <= set(state), 'LOGIN_SYSTEMD_PROPERTIES')
    for name in ('ExecStart', 'ExecStartEx'):
        lifetime.probe.typed(plan['paths']['owner_unit'], name)
    return dict(uid=993, runtime=str(runtime), libsystemd=True, pidfd=True, properties=list(state))


def verify_authorization(root, authorization, admission, plan):
    from scripts import owner_week_tail_component as tail
    tail.authorization_current(authorization, int(time.time()))
    document = authorization['document']
    core.require(document['operation'] == plan['operation'] and document['native_plan_sha256'] == plan['_sha256'] and
        document['switch_admission'] == admission and document['namespace'] == tail.NAMESPACE and
        document['setup_sha256'] == core.binding(root/'setup-complete.json')['sha256'], 'LOGIN_COMPONENT_AUTH_SCOPE')
    anchor = Path('/etc/fc-tail-component.pub')
    anchor_binding = core.binding(anchor)
    core.require(anchor_binding['uid'] == 0 and anchor_binding['mode'] == 0o644 and
        anchor_binding['sha256'] == authorization['public_sha256'] and
        anchor_binding['sha256'] != tail.approval.OPERATOR_PUBLIC_KEY_SHA256, 'LOGIN_TEST_ANCHOR_ONLY')
    words = core.read_bound(anchor, anchor_binding).decode('ascii').strip().split()
    allowed = root/'component.allowed-signers'
    binding = core.binding(allowed)
    core.require(binding['uid'] == os.geteuid() and binding['mode'] == 0o600 and
        core.read_bound(allowed, binding) == (tail.PRINCIPAL+' namespaces="'+tail.NAMESPACE+'" '+
        ' '.join(words[:2])+'\n').encode(), 'LOGIN_EXISTING_SIGNER_BINDING')
    core.require(authorization['statement']['path'] == str(root/'component.authorization.json') and
        authorization['signature']['path'] == str(root/'component.authorization.json.sig'), 'LOGIN_AUTHORITY_PATHS')
    result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', str(allowed), '-I', tail.PRINCIPAL,
        '-n', tail.NAMESPACE, '-s', authorization['signature']['path']], input=core.canonical(document),
        capture_output=True, timeout=10)
    core.require(result.returncode == 0, 'LOGIN_EXISTING_AUTHORIZATION_SIGNATURE')


class DisposableLoginContext:
    def __init__(self, value, root, previous, candidate, composition, authorization, admission):
        self.value, self.root, self.previous = value, Path(root), previous
        self.candidate, self.composition = candidate, composition
        self.authorization, self.admission = authorization, admission
        self.plan = composition['plan']
        self.closed = False
        self.check(full=True)
        self.collect_ns = admission['collected_monotonic_ns']
        self.sealed = contract.sha(dict(value=value, plan=self.plan, authorization=authorization, admission=admission))

    def check(self, *, full=False):
        from scripts import owner_week_tail_component as tail
        from scripts import owner_week_issuance_runtime as runtime
        core.require(not self.closed, 'LOGIN_CONTEXT_CLOSED')
        marker = Path('/etc/fc-tail-component.json')
        marker_binding = core.binding(marker)
        core.require(marker_binding['uid'] == 0 and marker_binding['mode'] == 0o644, 'LOGIN_SANDBOX_MARKER')
        specification = json.loads(core.read_bound(marker, marker_binding))
        tail.input_scope(self.value, specification, os.geteuid(), Path.home())
        core.require(self.root == Path(self.value['ledger_root']) and self.previous.origin == 'DISPOSABLE_BASELINE' and
            self.plan['local']['root'] == str(self.root/'native-plan') and
            self.plan['operation'] == self.candidate.value['operation'] == self.admission['operation'] and
            self.plan['r1']['candidate_sha256'] == self.candidate.sha256, 'LOGIN_REAL_CONTEXT_SCOPE')
        plan_file = self.root/'native-plan/plan.json'
        raw_plan = core.read_bound(plan_file, core.binding(plan_file))
        core.require(core.digest(raw_plan) == self.plan['_sha256'] and
            dict(json.loads(raw_plan), _sha256=self.plan['_sha256']) == self.plan, 'LOGIN_CONTEXT_PLAN_CHANGED')
        collection = json.loads(core.read_bound(self.root/'post-setup-collection.json',
            core.binding(self.root/'post-setup-collection.json')))
        core.require(contract.sha(collection) == self.admission['inventory_sha256'] and
            collection['candidate_sha256'] == self.candidate.sha256 and
            collection['predecessor_sha256'] == self.previous.descriptor.sha256 and
            collection['started_monotonic_ns'] == self.admission['collected_monotonic_ns'] and
            collection['boot_id'] == self.admission['boot_id'] and
            collection['full_r2_admission'] is False and collection['scope'] == tail.SCOPE and
            self.admission['collector_source_sha256'] == core.binding(tail.__file__)['sha256'],
            'LOGIN_ORIGINAL_COLLECTION_BINDING')
        tail.component_admission_current(self.admission, self.plan)
        if hasattr(self, 'sealed'):
            core.require(self.sealed == contract.sha(dict(value=self.value, plan=self.plan,
                authorization=self.authorization, admission=self.admission)), 'LOGIN_CONTEXT_CHANGED')
        verify_authorization(self.root, self.authorization, self.admission, self.plan)
        if full:
            runtime.verify_capsule('/opt/fc-source', self.value['configuration']['source_capsule'])
            core.require(specification['source_capsule_sha256'] == contract.sha(self.value['configuration']['source_capsule']),
                'LOGIN_SOURCE_CAPSULE_BINDING')
            imports = import_closure()
            core.require(all(record['sha256'] == self.value['configuration']['source_capsule'][record['path']]
                and record['origin'] == '/opt/fc-source/'+record['path'] for record in imports.values()), 'LOGIN_IMPORT_CAPSULE')
            tail.network(self.value['configuration'], self.composition['route'], self.plan, self.root/'native-plan/evidence')
            prerequisites(self.plan)


class SourceOfflineContext:
    """Explicit test boundary; never accepted by the disposable entry or its controller mode."""

    def __init__(self, value, root, candidate, composition, admission, child_boundary):
        self.value, self.root, self.candidate, self.composition = value, Path(root), candidate, composition
        self.admission, self.collect_ns = admission, admission['collected_monotonic_ns']
        self.plan, self.closed, self.child_boundary = composition['plan'], False, child_boundary
        self.check()

    def check(self):
        core.require(not self.closed and Path('/.dockerenv').exists() and os.geteuid() == 1000 and
            os.environ.get('FC_LOGIN_SYSTEMD_DISPOSABLE') == 'review-only' and
            os.environ.get('XDG_RUNTIME_DIR') == '/run/user/1000' and not Path('/dev/kvm').exists() and
            not os.environ.get('DBUS_SESSION_BUS_ADDRESS') and not os.environ.get('SSH_AUTH_SOCK'),
            'LOGIN_SOURCE_OFFLINE_CONTAINER_ONLY')
        core.require(self.admission['full_r2_admission'] is False and
            self.collect_ns == self.admission['collected_monotonic_ns'] and
            self.collect_ns <= time.monotonic_ns() < self.collect_ns+lifetime.DEADLINE_NS,
            'LOGIN_OFFLINE_ORIGINAL_CLOCK')


def execute(context, spans):
    from scripts import owner_week_tail_component as tail
    core.require(type(context) in (DisposableLoginContext, SourceOfflineContext), 'LOGIN_VERIFIED_CONTEXT_REQUIRED')
    physical = type(context) is DisposableLoginContext
    context.check()
    plan, root = context.plan, context.root
    owner_sha = contract.sha(context.candidate.value['generation']['owner'])
    config = Path(plan['local']['root'])/'owner-package/owner.json'
    config_binding = core.binding(config)
    core.require(config_binding['mode'] == 0o400 and config_binding['sha256'] == owner_sha, 'LOGIN_BOUND_CONFIG')
    core.read_bound(config, config_binding)
    accepted_path = Path(context.value['login_source'])
    accepted = core.read_bound(accepted_path, core.binding(accepted_path))
    bound = manifest(plan, owner_sha, accepted)
    source = Path(bound['installer_argv'][2])
    raw = derivative.render(accepted, plan, owner_sha)
    context.composition['route'].write_new(source, raw, 0o400)
    directory = root/'login-v3'
    directory.mkdir(mode=0o700)
    lifetime.write_new(directory/'composition.json', bound)
    with_cleanup, primary, result, resolution = None, None, None, None
    try:
        with_cleanup = lifetime.LifetimeController(directory, dict(operation=plan['operation'],
            plan_sha256=plan['_sha256'], config_sha256=owner_sha, target=plan['paths']['owner_unit'],
            expires_at=plan['forward_expires_at']), source.parent/'continuity_transport.py', config,
            collect_ns=context.collect_ns, mode='DISPOSABLE_COMPONENT' if physical else 'SOURCE_OFFLINE',
            execution_context=context if physical else None)
        stage_intent = json.loads((root/'login-install.intent.json').read_bytes())
        core.require(stage_intent['scope'] == tail.SCOPE and stage_intent['full_r2_stage'] is False and
            stage_intent['started_monotonic_ns'] >= context.collect_ns, 'LOGIN_EXISTING_INTENT_SCOPE')
        command = primitives.Command('PREPARE_LOGIN_LAUNCHER', 'login-install', 'OWNER',
            'DISPOSABLE_DERIVED_LOGIN', tuple(bound['installer_argv']),
            (str(source), str(Path.home()/'.local/lib/family-connect'/('owner-login-'+plan['operation']))),
            True, bound['derived_sha256'], plan['_sha256'])
        intent = dict(operation=plan['operation'], recorded_at=int(stage_intent['at']), command=asdict(command),
            admission_sha256=contract.sha(context.admission), stage_intent_sha256=contract.sha(stage_intent))
        lifetime.write_new(directory/'native-command.intent.json', intent)
        context.check()
        def dispatch(role, argv, payload=None):
            if not physical:
                return context.child_boundary(with_cleanup, role, argv, payload)
            return with_cleanup.run_child(role, argv, input=payload)
        dispatch('installer', bound['installer_argv'])
        context.check()
        observed = tail.measured(root, 'login-independent', lambda: dispatch('reader',
            bound['reader_argv'], core.canonical(bound['reader_payload'])), spans)
        acceptance = derivative.DisposableComponentAcceptance if physical else derivative.SourceOfflineAcceptance
        checker = acceptance(context.candidate, plan,
            context.composition['route'].GRANT_CLEANUP, login_source=raw, login_contract=with_cleanup)
        envelope = checker.envelope(command, intent, observed)
        result = checker.verify(command, intent, envelope, int(time.time()))
        context.check()
        result.update(component_admission_sha256=contract.sha(context.admission))
        resolution = dict(intent_sha256=contract.sha(intent), evidence=envelope, result=result, full_r2_stage=False)
    except BaseException as error:
        primary = error
        if with_cleanup is not None:
            with_cleanup.refuse(type(error).__name__+':'+str(error))
    finally:
        context.closed = True
        if with_cleanup is not None:
            try:
                cleanup = with_cleanup.close()
                lifetime.write_new(directory/'cleanup.json', cleanup)
                core.require(cleanup['worker_stopped'] and not cleanup['descriptor']['loss_observed'] and
                    not cleanup['descriptor']['errors'] and with_cleanup.failure is None, 'LOGIN_CLEANUP_UNCONFIRMED')
            except BaseException as error:
                with_cleanup.refuse(type(error).__name__+':'+str(error))
                primary = primary or error
    if primary is not None:
        raise primary
    lifetime.write_new(directory/'native-command.resolution.json', resolution)
    return result
