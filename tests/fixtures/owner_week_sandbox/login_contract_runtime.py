"""Disposable-container integration: real manager, files, children, pidfds and peer credentials."""

import base64
import ctypes
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import signal
import socket
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, '/code')
from scripts import owner_week_login_contract as lifetime
from scripts import owner_week_login_contract_adapter as adapter
from scripts import owner_week_login_systemd_probe as probe
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_login_binding as binding
from scripts import owner_week_tail_component as tail


def child(role, source, fault):
    if fault == 'collector-death' and role == 'reader': time.sleep(0.5)
    actual_run = subprocess.run
    def boundary(argv, **options):
        if argv[:2] == ['loginctl', 'show-user']:
            return subprocess.CompletedProcess(argv, 0, b'no\n', b'')
        if fault == 'partial' and argv[:3] == ['systemctl', '--user', 'enable']:
            return subprocess.CompletedProcess(argv, 1, b'', b'explicit offline failure after install writes\n')
        if fault == 'long' and argv == ['systemctl', '--user', 'daemon-reload']:
            time.sleep(6)
        return actual_run(argv, **options)
    subprocess.run = boundary
    if role == 'installer':
        namespace = dict(__name__='_source_offline_installer', __file__=str(source))
        exec(compile(source.read_bytes(), str(source), 'exec'), namespace)
        namespace['pick_agent'] = lambda plan, config, settings: plan['local']['agent_socket']
        if fault == 'foreign-scope': namespace['PLAN_SHA'] = '0' * 64
        if fault == 'fake-collector':
            forged = json.loads(os.environ['FC_LOGIN_CONTRACT_COLLECTOR'])
            forged['source_sha256'] = '0'*64
            os.environ['FC_LOGIN_CONTRACT_COLLECTOR'] = json.dumps(forged)
        if fault == 'reused': os.environ['FC_LOGIN_CONTRACT_SEQUENCE'] = '1'
        if fault == 'foreign-nonce': os.environ['FC_LOGIN_CONTRACT_NONCE'] = 'foreign'
        if fault == 'lost-ack':
            original = namespace['r3_witness']
            def lost(stage):
                result = original(stage)
                if stage == 'install-finish': raise RuntimeError('INJECTED_ACK_LOSS_NO_REPLAY')
                return result
            namespace['r3_witness'] = lost
        return namespace['main'](['--install'])
    exec(compile(adapter.LOGIN_READBACK, '<independent-v3-reader>', 'exec'), {})
    return 0


def setup(index, evidence, *, write_login=True):
    root = Path('/tmp') / ('login-contract-' + str(index))
    root.mkdir(mode=0o700)
    for name in ('owner-package', 'journal'):
        (root / name).mkdir(mode=0o700)
    created = int(time.time())
    operation = 'recovery-20261216-180000-' + format(index, '08x')
    config = dict(role='owner', issued_at=created, expires_at=created+core.WEEK-1, ports=[53212, 53196])
    for name in ('ssh', 'key', 'pins'):
        path = root / name
        path.write_bytes(b'INERT_NON_CREDENTIAL_BOUNDARY\n')
        path.chmod(0o400)
        config[name] = dict(path=str(path), **core.binding(path))
    package = root / 'owner-package'
    owner_source = b'import time\ntime.sleep(600)\n'
    for name, raw in [('owner.json', core.canonical(config)), ('continuity_transport.py', owner_source)]:
        (package / name).write_bytes(raw)
        (package / name).chmod(0o400)
    paths = dict(owner_unit='fc-owner-' + operation + '.service', expiry_base='offline-expiry',
        grant_expiry_base='offline-grant', grants_audit='/offline/grants', audit='/offline/route',
        guard_package='/offline/guard', sockets=dict(nl1='/offline/nl1.sock', nl2='/offline/nl2.sock'),
        socket_units=dict(nl1='offline-nl1.socket', nl2='offline-nl2.socket'),
        proxy_units=dict(nl1='offline-nl1.service', nl2='offline-nl2.service'))
    generation = dict(operation=operation, paths=paths, owner=config, components={}, components_sha256='5'*64,
        ports=dict(nl1=53212, nl2=53196), carriers=dict(load_view='/offline/view',
            roots=dict(root='/offline/root', load='/offline/load', http='/offline/http')))
    candidate = contract.FrozenDocument.freeze(dict(operation=operation, generation=generation))
    plan = dict(operation=operation, created_at=created, expires_at=created+core.WEEK,
        forward_expires_at=created+core.WEEK-1, local=dict(root=str(root), agent_socket='/offline/no-agent'),
        paths=paths, r1=dict(ports=generation['ports'], candidate_sha256=candidate.sha256),
        runtime=dict(sha256=core.digest(owner_source), source_b64=base64.b64encode(owner_source).decode()))
    raw_plan = core.canonical(plan)
    (root / 'plan.json').write_bytes(raw_plan)
    (root / 'plan.sha256').write_text(core.digest(raw_plan)+'\n')
    plan['_sha256'] = core.digest(raw_plan)
    raw = adapter.render(Path('/frozen.py').read_bytes(), plan, core.digest(core.canonical(config)))
    source = package / 'scoped-login.py'
    if write_login:
        source.write_bytes(raw)
        source.chmod(0o400)
    namespace = dict(__name__='_source_setup', __file__=str(source))
    exec(compile(raw, str(source), 'exec'), namespace)
    argv = namespace['command'](plan['local']['agent_socket'])
    (root / 'journal/owner-launch-command.json').write_bytes(core.canonical(dict(operation=operation,
        expires_at=plan['forward_expires_at'], command=argv)))
    namespace['accepted_inputs']()
    subprocess.run(argv, check=True, capture_output=True)
    evidence.mkdir(mode=0o700)
    (evidence / 'derived.py').write_bytes(raw)
    (evidence / 'provenance.json').write_text(json.dumps(adapter.provenance(), indent=2))
    return plan, candidate, source, namespace


def scenario(index, fault, output):
    started = time.monotonic_ns()
    evidence = output / fault
    plan, candidate, source, namespace = setup(index, evidence)
    collector_dir = evidence / 'collector'
    collector_dir.mkdir(mode=0o700)
    binding = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], target=plan['paths']['owner_unit'],
                   config_sha256=namespace['CONFIG_SHA'], expires_at=plan['forward_expires_at'])
    controller = None
    result = dict(fault=fault, scope='SOURCE_OFFLINE_ONLY', production_admission=False, full_r2_acceptance=False)
    try:
        controller = lifetime.LifetimeController(collector_dir, binding, source.parent/'continuity_transport.py',
            source.parent/'owner.json', collect_ns=started, mode='SOURCE_OFFLINE')
        if fault == 'descriptor-loss': os.close(controller.descriptor)
        if fault in ('restart-change', 'umask-change'):
            property_value = 'Restart=always' if fault == 'restart-change' else 'UMask=0000'
            dropins = Path.home()/'.config/systemd/user'/(plan['paths']['owner_unit']+'.d')
            dropins.mkdir(parents=True, mode=0o700)
            (dropins/'changed.conf').write_text('[Service]\n'+property_value+'\n')
            subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True, capture_output=True)
        if fault == 'owner-death': subprocess.run(['systemctl', '--user', 'stop', plan['paths']['owner_unit']], check=True)
        install = controller.run_child('installer', [sys.executable, '-I', '-B', '/runner.py',
            '--child', 'installer', str(source), fault])
        result['installer_result'] = install
        if fault == 'collector-death':
            environment = dict(os.environ, FC_LOGIN_CONTRACT_ROLE='reader', FC_LOGIN_CONTRACT_SEQUENCE='5',
                FC_LOGIN_CONTRACT_SOCKET=controller.address, FC_LOGIN_CONTRACT_NONCE='untrusted-after-death',
                FC_LOGIN_CONTRACT_COLLECTOR=json.dumps(controller.collector))
            with (evidence/'orphan.stdout').open('wb') as stdout, (evidence/'orphan.stderr').open('wb') as stderr:
                orphan = subprocess.Popen([sys.executable, '-I', '-B', '/runner.py', '--child', 'reader', str(source), fault],
                    stdin=subprocess.PIPE, stdout=stdout, stderr=stderr, env=environment)
                orphan.stdin.write(core.canonical(adapter.readback_request(source)))
                orphan.stdin.close()
                lifetime.write_new(evidence/'orphan.json', dict(pid=orphan.pid, collector=controller.collector,
                    owner_unit=plan['paths']['owner_unit'], launcher_unit=namespace['LAUNCHER_UNIT']))
                os.kill(os.getpid(), signal.SIGKILL)
        if fault == 'foreign-peer':
            code = "import socket; channel=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET);channel.connect(" + repr(controller.address) + ");channel.send(b'{}');print(channel.recv(65536).decode())"
            foreign = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, timeout=5)
            result['foreign_peer'] = dict(returncode=foreign.returncode, stdout=foreign.stdout.decode())
            assert controller.failure is not None and 'FOREIGN_COLLECTOR_CLIENT' in controller.failure
        if fault == 'collector-loss':
            environment = dict(os.environ, FC_LOGIN_CONTRACT_ROLE='reader', FC_LOGIN_CONTRACT_SEQUENCE='5',
                FC_LOGIN_CONTRACT_SOCKET=controller.address, FC_LOGIN_CONTRACT_NONCE='untrusted-after-loss',
                FC_LOGIN_CONTRACT_COLLECTOR=json.dumps(controller.collector))
            controller.close()
            controller = None
            lost = subprocess.run([sys.executable, '-I', '-B', '/runner.py', '--child', 'reader', str(source), fault],
                input=core.canonical(adapter.readback_request(source)),
                env=environment, capture_output=True, timeout=10)
            result['lost_collector_reader'] = dict(returncode=lost.returncode, stderr=lost.stderr.decode())
            assert lost.returncode != 0 and b'ConnectionRefusedError' in lost.stderr
            raise RuntimeError('COLLECTOR_STOPPED_INDEPENDENT_CHANNEL_REFUSED_NO_ACCEPTANCE')
        observed = controller.run_child('reader', [sys.executable, '-I', '-B', '/runner.py', '--child',
            'reader', str(source), fault], input=core.canonical(adapter.readback_request(source)))
        root = namespace['locations']()[0]
        command = primitives.Command('PREPARE_LOGIN_LAUNCHER', 'login-install', 'OWNER',
            'SOURCE_OFFLINE_DERIVED_LOGIN', (), (str(source), str(root)), True, core.digest(source.read_bytes()), plan['_sha256'])
        intent = dict(operation=plan['operation'], recorded_at=plan['created_at'], admission_sha256='3'*64,
                      stage_intent_sha256='4'*64, command=asdict(command))
        checker = adapter.SourceOfflineAcceptance(candidate, plan, 'offline-unused-cleanup',
            login_source=source.read_bytes(), login_contract=controller)
        if fault == 'forged-proof': observed['process']['owner_contract']['nonce'] = 'forged'
        if fault == 'raw-contradiction': observed['status']['owner']['ExecStart'] = 'foreign'
        envelope = checker.envelope(command, intent, observed)
        accepted = checker.verify(command, intent, envelope, int(time.time()))
        result.update(result='SOURCE_OFFLINE_COMPOSITION_CONFIRMED', acceptance=accepted,
                      stages=controller.sequence, observed=observed)
        try:
            checker.verify(command, intent, envelope, int(time.time()))
            raise AssertionError('REPLAY_ACCEPTED')
        except RuntimeError as error:
            result['reuse_refused'] = str(error)
    except Exception as error:
        if controller is not None: controller.refuse(error)
        result.update(result='UNKNOWN_NO_REPLAY', reason=type(error).__name__ + ':' + str(error),
                      stages=[] if controller is None else controller.sequence)
    finally:
        if controller is not None:
            try: result['cleanup'] = controller.close()
            except OSError as error: result['descriptor_close'] = str(error)
        result['files'] = {name: dict(present=path.exists(), sha256=hashlib.sha256(path.read_bytes()).hexdigest()
            if path.is_file() else None) for name, path in namespace['r2_paths']().items()}
        result['resources_terminal_present'] = (namespace['locations']()[0]/'resources.json').exists()
        result['elapsed_ns_not_r2_timing'] = time.monotonic_ns()-started
        lifetime.write_new(evidence/'result.json', result)
        for unit in (plan['paths']['owner_unit'], namespace['LAUNCHER_UNIT']):
            subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True)
    return dict(case=fault, result=result['result'], reason=result.get('reason'), stages=result.get('stages'))


def collector_death(output):
    assert ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0
    process = os.fork()
    if process == 0:
        scenario(99, 'collector-death', output)
        os._exit(90)
    unused, status = os.waitpid(process, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    evidence = output/'collector-death'
    orphan = json.loads((evidence/'orphan.json').read_text())
    unused, child_status = os.waitpid(orphan['pid'], 0)
    error = (evidence/'orphan.stderr').read_text()
    assert os.waitstatus_to_exitcode(child_status) != 0 and 'COLLECTOR_PARENT_IDENTITY' in error
    assert not (evidence/'result.json').exists()
    result = dict(case='collector-death', result='UNKNOWN_NO_REPLAY',
        reason='Actual collector SIGKILL; independent child rejects changed parent, no acceptance terminal',
        collector_status=status, reader_status=child_status)
    lifetime.write_new(evidence/'reconciliation.json', result)
    for unit in (orphan['owner_unit'], orphan['launcher_unit']):
        subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True)
    return result


def bound_composition(index, fault, output):
    evidence = output/('binding-'+fault)
    plan, candidate, source, namespace = setup(index, evidence, write_login=False)
    started = time.monotonic_ns()
    admission = dict(full_r2_admission=False, collected_monotonic_ns=started, expires_monotonic_ns=started+120000000000)
    calls = []
    def boundary(controller, role, argv, payload):
        calls.append(dict(role=role, intended_argv=argv, payload_sha256=core.digest(payload or b'')))
        value = controller.run_child(role, [sys.executable, '-I', '-B', '/runner.py', '--child', role, str(source), fault],
                                     input=payload)
        if fault == 'late-peer' and role == 'reader':
            original = controller.close
            def close_after_foreign_request():
                with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
                    peer.settimeout(3)
                    peer.connect(controller.address)
                    peer.sendall(b'{}')
                    assert b'UNKNOWN_NO_REPLAY' in peer.recv(65536)
                return original()
            controller.close = close_after_foreign_request
        return value
    context = binding.SourceOfflineContext(dict(login_source='/frozen.py'), evidence, candidate,
        dict(plan=plan, route=SimpleNamespace(write_new=namespace['write_new'], GRANT_CLEANUP='offline-unused-cleanup')),
        admission, boundary)
    result = dict(scope='SOURCE_OFFLINE_ONLY', calls=calls)
    try:
        result['accepted'] = tail.measured(evidence, 'login-install', lambda: binding.execute(context, []), [])
        result['outcome'] = 'SOURCE_OFFLINE_COMPOSITION_CONFIRMED'
        assert result['accepted']['qualification'] == 'SOURCE_OFFLINE_ONLY'
    except Exception as error:
        result.update(outcome='UNKNOWN_NO_REPLAY', reason=type(error).__name__+':'+str(error))
    finally:
        for unit in (plan['paths']['owner_unit'], namespace['LAUNCHER_UNIT']):
            subprocess.run(['systemctl', '--user', 'stop', unit], capture_output=True)
    result['resolution'] = (evidence/'login-v3/native-command.resolution.json').exists()
    result['terminal'] = (evidence/'login-install.component-receipt.json').exists()
    assert result['outcome'] == ('SOURCE_OFFLINE_COMPOSITION_CONFIRMED' if fault == 'positive' else 'UNKNOWN_NO_REPLAY'), result
    assert result['terminal'] == result['resolution'] == (fault == 'positive')
    assert [value['role'] for value in calls] == (['installer'] if fault == 'lost-ack' else ['installer', 'reader'])
    lifetime.write_new(evidence/'result.json', result)
    return dict(case='binding-'+fault, outcome=result['outcome'], resolution=result['resolution'])


def main():
    if not (Path('/.dockerenv').exists() and os.environ.get('FC_LOGIN_SYSTEMD_DISPOSABLE') == 'review-only'
            and os.environ.get('XDG_RUNTIME_DIR') == '/run/user/1000' and os.geteuid() == 1000
            and not os.environ.get('SSH_AUTH_SOCK') and not os.environ.get('DBUS_SESSION_BUS_ADDRESS')
            and not Path('/dev/kvm').exists()):
        raise RuntimeError('PRIVATE_CONTAINER_REQUIRED')
    if sys.argv[1:2] == ['--child']:
        return child(sys.argv[2], Path(sys.argv[3]), sys.argv[4])
    output = Path('/evidence')
    cases = ['positive', 'long', 'restart-change', 'umask-change', 'descriptor-loss', 'owner-death',
             'foreign-scope', 'fake-collector', 'reused', 'partial', 'lost-ack', 'collector-loss', 'forged-proof',
             'raw-contradiction', 'foreign-nonce', 'foreign-peer']
    results = [scenario(index, fault, output) for index, fault in enumerate(cases, 1)]
    results.append(collector_death(output))
    binding_results = [bound_composition(101, 'positive', output), bound_composition(102, 'lost-ack', output),
                       bound_composition(103, 'late-peer', output)]
    expected_stages = dict(positive=7, long=7, partial=2, **{'lost-ack':3, 'forged-proof':7,
        'raw-contradiction':7, 'foreign-peer':5})
    for value in results:
        if value['case'] in ('collector-death', 'collector-loss'): continue
        assert len(value['stages']) == expected_stages.get(value['case'], 0), value
    for case in ('partial', 'lost-ack'):
        record = json.loads((output/case/'result.json').read_text())
        assert not record['resources_terminal_present'] and not record['files']['receipt']['present']
    assert 'FORGED_FOREIGN_OR_REUSED_WITNESS' in next(value['reason'] for value in results if value['case']=='forged-proof')
    assert 'OUTER_RAW_OBSERVATION_CONTRADICTION' in next(value['reason'] for value in results if value['case']=='raw-contradiction')
    probe.run(output/'reload-five', Path('/frozen.py'), Path('/code/scripts/owner_week_login_invariance_review.py'))
    lifetime.write_new(output/'summary.json', dict(cases=results, binding_cases=binding_results, provenance=adapter.provenance(),
        manager=probe.command(['/usr/lib/systemd/systemd', '--version']), manager_sha256=probe.sha('/usr/lib/systemd/systemd'),
        systemctl_sha256=probe.sha('/usr/bin/systemctl'), substitutions=['inert OWNER and config, no credentials/authority',
        'agent selection boundary returns inert path; no authentication acceptance', 'logind Linger=no boundary',
        'synthetic original execution context/envelope, not full admission'], production_mutations=0, new_vm_attempts=0))
    print(json.dumps(results), flush=True)
    return 0 if all(value['result'] == ('SOURCE_OFFLINE_COMPOSITION_CONFIRMED' if value['case'] in ('positive','long')
                    else 'UNKNOWN_NO_REPLAY') for value in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
