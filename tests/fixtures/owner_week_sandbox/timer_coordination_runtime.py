"""Isolated real-systemd timer composition; no issuance, SSH or production authority."""

import ast
import hashlib
import importlib.util
import contextlib
import io
import json
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import threading
import time
import types

sys.path.insert(0, '/code')
from scripts import owner_week_native_plan as native
from scripts import owner_week_timer_coordination as coordination
from scripts import owner_week_issuance_runtime as runtime

ROOT = Path('/evidence')
SERIALIZER = Path('/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py')
UNITS = Path('/root/.config/systemd/user')
RENEWAL = 'family-connect-credential-renewal'
DIRECTORY = 'family-connect-restricted-directory-sync'


def control(*arguments):
    return subprocess.check_output(['/usr/bin/systemctl', '--user', *arguments], text=True, timeout=20)


def frozen_constant(filename, name):
    for node in ast.parse(Path(filename).read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError(name)


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)


def barrier(label, kind):
    client = socket.socket(socket.AF_UNIX)
    client.connect('/run/user/0/' + label + '.sock')
    client.sendall(kind.encode())
    assert client.recv(1) == b'G'
    client.close()
    return 0


def child(label, kind):
    if kind == 'directory':
        return barrier(label, kind)
    assert hashlib.sha256(SERIALIZER.read_bytes()).hexdigest() == coordination.SERIALIZER_SHA256
    spec = importlib.util.spec_from_file_location('frozen_serializer', SERIALIZER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_serialized(lambda: barrier(label, kind), control=control)


class Case:
    def __init__(self, label, seconds=120, native_schedule=False):
        self.label = label
        self.root = ROOT / label
        self.root.mkdir(mode=0o700)
        self.audit = self.root / 'consumers'
        self.audit.mkdir(mode=0o700)
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind('/run/user/0/' + label + '.sock')
        self.server.listen()
        self.server.settimeout(15)
        self.connection = None
        self.stop_entered = threading.Event()
        self.stop_release = threading.Event()
        self.writer_observed = threading.Event()
        self.pause_stop = False
        self.stop_ack = False
        self.lose_ack = False
        for prefix, kind in ((RENEWAL, 'renewal'), (DIRECTORY, 'directory')):
            (UNITS / (prefix + '.service')).write_text('[Service]\nType=oneshot\nRestart=no\nExecStart=/usr/bin/python3.14 -I -B /runner.py --child ' + label + ' ' + kind + '\n')
            (UNITS / (prefix + '.timer')).write_text('[Timer]\nOnActiveSec=1h\nUnit=' + prefix + '.service\n[Install]\nWantedBy=timers.target\n')
        if native_schedule:
            units = runtime.renewal_units(dict(exec_argv={kind: ['/usr/bin/true'] for kind in ('renewal', 'directory')}),
                                          {kind: {} for kind in ('renewal', 'directory')}, native_mode=True)
            for prefix in (RENEWAL, DIRECTORY):
                (UNITS / (prefix + '.timer')).write_text(units[prefix + '.timer'])
        for unit in ('family-connect-server-load.service', 'family-connect-friends-http-candidate.service'):
            (UNITS / unit).write_text('[Service]\nExecStart=/usr/bin/sleep infinity\n')
        control('daemon-reload')
        control('start', RENEWAL + '.timer', DIRECTORY + '.timer', 'family-connect-server-load.service',
                'family-connect-friends-http-candidate.service')
        common = frozen_constant('/frozen/fc_route_recovery.py', 'REMOTE_COMMON')
        consumer = frozen_constant('/frozen/fc_consumer_recovery.py', 'REMOTE')
        self.frozen_hold = frozen_constant('/tools/fc_week_services.py', 'HOLD_TIMERS')
        self.namespace = {}
        exec(common + consumer + native.SWITCH_GUARD + coordination.REMOTE, self.namespace)
        namespace = self.namespace
        original_run = namespace['run']

        def run(arguments, timeout=25):
            if arguments[:2] == ['systemctl', 'stop']:
                if self.pause_stop:
                    self.stop_entered.set()
                    assert self.stop_release.wait(15)
                result = original_run([arguments[0], '--user', *arguments[1:]], timeout)
                self.stop_ack = True
                if self.lose_ack:
                    raise RuntimeError('TEST_LOST_ACK_AFTER_SYSTEMD_STOP')
                return result
            result = original_run([arguments[0], '--user', *arguments[1:]], timeout) if arguments[0] == 'systemctl' else original_run(arguments, timeout)
            if self.stop_ack and arguments[:3] == ['systemctl', 'show', RENEWAL + '.service'] and 'ActiveState=activating' in result:
                self.writer_observed.set()
            return result

        namespace['run'] = run
        namespace['cr_fresh_route'] = lambda: None
        namespace['quiet_guard'] = lambda *args: dict(operation_id='INERT_CONTROLLER_NOT_ISSUANCE', transaction_sha256='0' * 64)
        now = time.monotonic_ns()
        plan = dict(operation='offline-' + label, _sha256=hashlib.sha256(label.encode()).hexdigest(),
            paths=dict(audit=str(self.root)), predecessor=dict(forward_expires_at=time.time()+7200))
        namespace['P'] = dict(plan=plan, switch_admission=dict(operation=plan['operation'], plan_sha256=plan['_sha256'],
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), collected_monotonic_ns=now,
            expires_monotonic_ns=now+int(seconds*1e9)))
        config = self.root / 'inert-config'
        config.write_text('inert controller and HTTP boundary, no credentials')
        config.chmod(0o600)
        stage = dict(pre=namespace['cr_snapshot'](), timers={unit: namespace['cr_state'](unit) for unit in namespace['CR_TIMERS']},
            load_view_files=[], controller_binding=namespace['binding'](config), application_binding=namespace['binding'](config))
        stage['mounts'] = {unit: {key: stage['pre'][unit]['state'][key] for key in ('BindPaths','BindReadOnlyPaths')}
                           for unit in namespace['CR_UNITS']}
        stage['dropins'] = {unit: str(UNITS/(unit+'.d')/'zz-offline.conf') for unit in namespace['CR_UNITS']}
        stage['dropin_bindings'] = {unit: dict(path=path, sha256=hashlib.sha256(b'[Service]\n').hexdigest(),
            uid=0, gid=0, mode=0o644) for unit,path in stage['dropins'].items()}
        manifest = dict(schema='fc-consumer-recovery-v1', operation=plan['operation'], plan_sha256=plan['_sha256'], files={})
        namespace['P']['manifest_sha256'] = namespace['cr_hash'](namespace['canonical'](manifest))
        namespace['durable_json'](self.audit/'manifest.json', manifest)
        namespace['durable_json'](self.audit/'staged.json', stage)
        namespace['durable_json'](self.audit/'qualification.json', namespace['cr_stamp'](manifest_sha256=namespace['P']['manifest_sha256']))
        namespace['tc_stage']()
        self.outcome = None

    def linked_rebind(self):
        spec = importlib.util.spec_from_file_location('isolated_week_services_'+self.label, '/tools/fc_week_services.py')
        services = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(services)
        recovery = object.__new__(services.Recovery)
        recovery.directory = self.root/'local'
        for directory in ('journal', 'receipts', 'evidence'):
            (recovery.directory/directory).mkdir(parents=True, mode=0o700)
        recovery.plan = self.namespace['P']['plan']
        recovery.source_sha256 = hashlib.sha256(Path('/tools/fc_week_services.py').read_bytes()).hexdigest()
        recovery.provenance = dict(test_scope='SOURCE_OFFLINE_REAL_TIMER_COMPOSITION')
        recovery.route = types.SimpleNamespace(REMOTE_COMMON='', durable_json=self.namespace['durable_json'])
        recovery.successor = types.SimpleNamespace(load_plan=lambda directory: recovery.plan)
        recovery.remote_source = ''
        recovery.rebind_worker_source = "raise RuntimeError('WORKER_BOUNDARY_NOT_EXECUTED_IN_TIMER_TEST')"
        recovery.rebind_start_source = "tc_readback();r1_switch_guard();durable_json(cr_audit()/'test-next-dispatch.json',tc_mark(boundary='INERT_WORKER_NOT_SWITCH'))"
        recovery.fresh = lambda quiet=True, wait_seconds=650: dict(route=dict(test_boundary=True))
        recovery.payload = lambda **fields: dict(self.namespace['P'], **fields)
        services.HOLD_TIMERS = coordination.render_hold(services.HOLD_TIMERS)
        previous = self.root/'previous'
        previous.mkdir(mode=0o700)
        old = dict(operation='offline-predecessor', plan_sha256='1'*64, load_view='/INERT', roots={}, files={})
        for name in ('manifest', 'staged', 'rebound'):
            self.namespace['durable_json'](previous/(name+'.json'), old)
        predecessor = recovery.plan['predecessor']
        predecessor.update(operation=old['operation'], plan_sha256=old['plan_sha256'], load_view=old['load_view'])
        for key, name in (('consumer_manifest_binding','manifest'),('consumer_staged_binding','staged'),('consumers_rebound_binding','rebound')):
            predecessor[key] = self.namespace['binding'](previous/(name+'.json'))
        recovery.plan['carriers'] = dict(roots={}, files={})
        def remote(program, payload=None, timeout=90):
            self.namespace['P'] = payload
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                exec(program, self.namespace)
            if output.getvalue():
                return json.loads(output.getvalue().splitlines()[-1])
            if (self.audit/'test-next-dispatch.json').exists():
                return self.namespace['cr_json'](self.audit/'test-next-dispatch.json')
            return self.namespace['cr_json'](self.audit/'timers-held.json')
        recovery.remote = remote
        recovery._ordered_services = services
        recovery.rebind = types.MethodType(coordination.ordered_rebind, recovery)
        return recovery.rebind

    def start_writer(self, kind='renewal'):
        control('start', '--no-block', (RENEWAL if kind == 'renewal' else DIRECTORY) + '.service')
        self.connection, unused = self.server.accept()
        assert self.connection.recv(100).decode() == kind

    def release(self):
        self.connection.sendall(b'G')
        self.connection.close()
        self.connection = None

    def execute(self, frozen=False):
        try:
            program = self.frozen_hold if frozen else coordination.render_hold(self.frozen_hold)
            exec(program, self.namespace)
            self.outcome = dict(returned=True)
        except Exception as error:
            self.outcome = dict(returned=False, error=str(error))
            save(self.root/('failure-inventory-'+str(time.monotonic_ns())+'.json'),
                 self.namespace['tc_inventory']())

    def launch(self, frozen=False):
        self.thread = threading.Thread(target=self.execute, args=(frozen,))
        self.thread.start()

    def join(self):
        self.thread.join(20)
        assert not self.thread.is_alive(), 'own coordination worker still running'

    def read(self, restored=False):
        return self.namespace['tc_readback'](restored)

    def restore(self):
        namespace = self.namespace
        namespace['durable_json'](self.audit/'timers-restore-intent.json', namespace['tc_mark'](timers=namespace['CR_TIMERS']))
        namespace['tc_restore'](namespace['CR_TIMERS'])
        namespace['durable_json'](self.audit/'timers-restored.json', namespace['tc_mark'](result='OWN_TIMERS_RESTORED'))
        return self.read(True)

    def close(self):
        if self.connection:
            self.release()
            deadline = time.monotonic()+15
            while any(self.namespace['tc_state'](unit)['MainPID'] != '0' for unit in self.namespace['TC_WRITERS']):
                assert time.monotonic() < deadline, 'own inert controller did not finish'
                threading.Event().wait(.025)
        control('stop', RENEWAL+'.timer', DIRECTORY+'.timer', RENEWAL+'.service', DIRECTORY+'.service',
                'family-connect-server-load.service', 'family-connect-friends-http-candidate.service')
        control('disable', RENEWAL+'.timer', DIRECTORY+'.timer')
        for path in UNITS.glob('*.service.d/zz-offline.conf'):
            path.unlink()
            path.parent.rmdir()
        self.server.close()
        save(self.root/'result.json', dict(outcome=self.outcome, units={unit: self.namespace['tc_state'](unit)
            for unit in [*self.namespace['CR_TIMERS'], *self.namespace['TC_WRITERS']]}))


def main():
    UNITS.mkdir(parents=True, exist_ok=True)
    results = {}
    first = Case('frozen-already-renewing')
    try:
        first.start_writer()
        first.execute(True)
        assert first.outcome['error'] == 'TIMER_STATE_CHANGED'
        assert not (first.audit/'timers-hold-intent.json').exists()
        results[first.label] = first.outcome
    finally:
        first.close()
    inverse = Case('frozen-restore-over-hold')
    try:
        inverse.pause_stop = True
        inverse.launch(True)
        assert inverse.stop_entered.wait(15)
        inverse.start_writer()
        inverse.stop_release.set()
        assert inverse.writer_observed.wait(15)
        inverse.release()
        inverse.join()
        assert inverse.outcome['returned'] and inverse.namespace['tc_state'](DIRECTORY+'.timer')['ActiveState'] == 'active'
        results[inverse.label] = dict(unsafe_held_receipt=True, directory_active=True)
    finally:
        inverse.close()
    for label in ('quiet', 'renewal-running', 'renewal-at-acquire', 'directory-running', 'admission-expired', 'lost-ack'):
        case = Case(label, seconds=2 if label == 'admission-expired' else 120)
        try:
            if label in ('renewal-running', 'admission-expired'):
                case.start_writer()
            if label == 'directory-running':
                case.start_writer('directory')
            if label == 'renewal-at-acquire':
                case.pause_stop = True
            case.lose_ack = label == 'lost-ack'
            case.launch()
            if label == 'renewal-at-acquire':
                assert case.stop_entered.wait(15)
                case.start_writer()
                case.stop_release.set()
            if label in ('renewal-running', 'renewal-at-acquire'):
                assert case.writer_observed.wait(15)
                case.release()
            if label == 'directory-running':
                assert case.stop_ack or case.thread.is_alive()
                case.release()
            case.join()
            if label in ('admission-expired', 'lost-ack'):
                assert not case.outcome['returned'] and not (case.audit/'timers-held.json').exists()
                assert not (case.audit/'timer-directory-stop.intent.json').exists()
                results[label] = case.outcome
            else:
                assert case.outcome['returned'], case.outcome
                save(case.root/'independent-held.json', case.read())
                save(case.root/'independent-restored.json', case.restore())
                case.execute()
                assert not case.outcome['returned']
                results[label] = dict(held=True, restored=True, replay_refused=case.outcome)
        finally:
            case.close()
    for label in ('foreign-inactive', 'definition-change', 'enablement-change', 'foreign-receipt',
                  'lost-receipt', 'restore-replay', 'intent-expiry', 'process-death'):
        case = Case(label, seconds=2 if label == 'intent-expiry' else 120)
        try:
            if label == 'foreign-inactive':
                control('stop', DIRECTORY+'.timer')
            elif label == 'definition-change':
                with (UNITS/(DIRECTORY+'.timer')).open('a') as stream:
                    stream.write('\n[Timer]\nAccuracySec=7s\n')
                control('daemon-reload')
            elif label == 'enablement-change':
                control('enable', DIRECTORY+'.timer')
            elif label == 'intent-expiry':
                original_write = case.namespace['durable_json']
                def expired_write(path, record):
                    original_write(path, record)
                    if str(path).endswith('timer-renewal-stop.intent.json'):
                        deadline = case.namespace['P']['switch_admission']['expires_monotonic_ns']
                        threading.Event().wait(max(0, (deadline-time.monotonic_ns())/1e9)+.01)
                case.namespace['durable_json'] = expired_write
            elif label == 'process-death':
                ready_read, ready_write = os.pipe()
                wait_read, wait_write = os.pipe()
                original_run = case.namespace['run']
                def stopped_run(arguments, timeout=25):
                    result = original_run(arguments, timeout)
                    if arguments[:2] == ['systemctl','stop']:
                        os.write(ready_write, b'S')
                        os.read(wait_read, 1)
                    return result
                case.namespace['run'] = stopped_run
                pid = os.fork()
                if pid == 0:
                    case.execute()
                    os._exit(99)
                assert select.select([ready_read], [], [], 15)[0]
                assert os.read(ready_read, 1) == b'S'
                os.kill(pid, signal.SIGKILL)
                waited, status = os.waitpid(pid, 0)
                assert waited == pid and os.WTERMSIG(status) == signal.SIGKILL
                for descriptor in (ready_read, ready_write, wait_read, wait_write):
                    os.close(descriptor)
                case.outcome = dict(returned=False, signal=9, reaped=True)
                assert not (case.audit/'timer-renewal-stop.ack.json').exists()
            if label != 'process-death':
                case.execute()
            if label in ('foreign-receipt', 'lost-receipt', 'restore-replay'):
                assert case.outcome['returned'], case.outcome
                if label == 'foreign-receipt':
                    path = case.audit/'timer-directory-stop.ack.json'
                    record = json.loads(path.read_text());record['operation'] = 'FOREIGN'
                    path.write_text(json.dumps(record))
                elif label == 'lost-receipt':
                    (case.audit/'timer-directory-stop.ack.json').unlink()
                else:
                    case.restore()
                try:
                    case.namespace['tc_restore'](case.namespace['CR_TIMERS'])
                    raise AssertionError('unproven/repeated restore accepted')
                except (RuntimeError, FileNotFoundError) as error:
                    results[label] = dict(refused=str(error), next_effect=False)
            else:
                assert not case.outcome['returned'], case.outcome
                assert not (case.audit/'timers-held.json').exists()
                assert not (case.audit/'timer-directory-stop.intent.json').exists()
                if label != 'process-death':
                    assert not case.stop_ack
                results[label] = dict(outcome=case.outcome, next_effect=False)
        finally:
            case.close()
    for label in ('linked-rebind', 'linked-lost-ack', 'linked-readback-lost', 'linked-expired-after-held'):
        case = Case(label, seconds=3 if label == 'linked-expired-after-held' else 120)
        try:
            rebind = case.linked_rebind()
            case.lose_ack = label == 'linked-lost-ack'
            if label == 'linked-readback-lost':
                original_remote = rebind.__self__.remote
                def lost_readback(program, payload=None, timeout=90):
                    result = original_remote(program, payload, timeout)
                    if program == coordination.READBACK:
                        raise RuntimeError('TEST_LOST_INDEPENDENT_ACK')
                    return result
                rebind.__self__.remote = lost_readback
            if label == 'linked-expired-after-held':
                def fresh(quiet=True, wait_seconds=650):
                    if quiet:
                        threading.Event().wait(wait_seconds+.01)
                    return dict(route=dict(test_boundary=True))
                rebind.__self__.fresh = fresh
            try:
                answer = rebind()
                assert label == 'linked-rebind'
                assert answer['boundary'] == 'INERT_WORKER_NOT_SWITCH'
                save(case.root/'linked-independent.json', case.read())
            except (RuntimeError, coordination.core.Rejected) as error:
                assert label != 'linked-rebind' and any(reason in str(error) for reason in
                    ('TEST_LOST_ACK', 'TEST_LOST_INDEPENDENT_ACK', 'SWITCH_ADMISSION_EXPIRED'))
                assert not (case.audit/'test-next-dispatch.json').exists()
            assert (case.root/'local/journal/successor-services-rebind.intent.json').exists()
            try:
                rebind()
                raise AssertionError('local consumed phase replayed')
            except RuntimeError as error:
                assert 'PHASE_ALREADY_ATTEMPTED_USE_STATUS' in str(error)
            results[label] = dict(real_recovery_rebind=True, local_intent=True, replay_refused=True,
                next_dispatch=(case.audit/'test-next-dispatch.json').exists())
        finally:
            case.close()
    installed = Case('planned-writer-dropins')
    try:
        installed.execute()
        assert installed.outcome['returned']
        namespace = installed.namespace
        stage = namespace['cr_json'](installed.audit/'staged.json')
        for unit in namespace['TC_WRITERS']:
            path = Path(stage['dropins'][unit]);path.parent.mkdir()
            path.write_bytes(b'[Service]\n');path.chmod(0o644)
        control('daemon-reload')
        namespace['durable_json'](installed.audit/'consumers-rebound.json', namespace['cr_stamp'](
            result='CONSUMERS_REBOUND', scope='SOURCE_OFFLINE_INERT_SWITCH_BOUNDARY_NOT_ACCEPTANCE'))
        save(installed.root/'independent-installed.json', installed.read())
        save(installed.root/'independent-restored.json', installed.restore())
        results[installed.label] = dict(planned_definitions=True, independent_restore=True,
            switch='INERT_EXTERNAL_BOUNDARY_NOT_EXECUTED')
    finally:
        installed.close()
    executables = {}
    for filename in ('/usr/lib/systemd/systemd','/usr/bin/systemctl','/usr/bin/python3.14'):
        path=Path(filename);metadata=path.stat()
        executables[filename]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), uid=metadata.st_uid,
            gid=metadata.st_gid, mode=metadata.st_mode, inode=metadata.st_ino)
    save(ROOT/'summary.json', dict(schema=coordination.SCHEMA, results=results, systemd=control('--version'),
        executables=executables, boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        substitutions=['systemctl --user private manager transport', 'inert controller body explicit socket barrier',
            'route freshness and PKI transaction external boundaries', 'offline plan and 1h isolated timer intervals'],
        physical_r2_acceptance=False, production_connections=0, production_mutations=0))


if __name__ == '__main__':
    if len(sys.argv) > 1:
        raise SystemExit(child(sys.argv[2], sys.argv[3]))
    main()
