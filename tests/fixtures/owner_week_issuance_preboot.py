"""Networkless, root-container preboot; no VM, no production or timer claims."""

import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

os.umask(0o077)
sys.path.insert(0, '/source')
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_root_sandbox as native
from scripts.owner_week_service_sandbox import put


def prepare():
    assert Path('/.dockerenv').exists() and os.geteuid() == 0
    spec = json.loads(Path('/work/source-audit.json').read_bytes())
    for path in spec['files']:
        put(path, (Path('/inputs/sources') / path.lstrip('/')).read_bytes())
    dependencies = json.loads(Path('/inputs/dependencies.private.json').read_bytes())
    for relative, expected in dependencies.items():
        source = Path('/inputs/dependencies') / relative
        assert issuance.core.digest(source.read_bytes()) == expected
    shutil.copytree('/inputs/dependencies', native.PUBLIC)
    Path(native.PUBLIC).chmod(0o755)
    for path in Path(native.PUBLIC).rglob('*'):
        path.chmod(0o755 if path.is_dir() else 0o644)
    put('/opt/fc-test/issuance-mode.json', b'{"scope":"FRESH_TEST_ONLY"}')
    result = issuance.materials('/opt/fc-issuance', spec['source_files'])
    staging = {role: issuance.stage_role('/opt/fc-issuance', '/role-staging/' + role, role)
               for role in issuance.ROLES}
    root = Path('/opt/fc-issuance')
    for role in ('NL1', 'NL2'):
        (root / role).rename('/original-' + role)
        (Path('/role-staging') / role / role).rename(root / role)
        staging[role]['filesystem_rebind'] = issuance.rebind_profile_after_copy(root, role)
    issuance.validate_initial(root)
    Path('/work/role-staging.json').write_text(json.dumps(staging, sort_keys=True))
    Path('/work/preboot-initial.json').write_text(json.dumps(result, sort_keys=True))
    print(json.dumps(result, sort_keys=True))
    return result


def offline_cycle(before):
    native.imports()
    import production_node
    import runtime_controller
    import node as installed_node
    from control.friends.restricted import iso

    class Barrier:
        def __init__(self, role, state, **unused):
            self.role, self.state, self.active = role, Path(state), True

        def stopped(self):
            return not self.active

        def quiesce(self):
            self.active = False

        def resume(self, *, commit_decided, equality_verified):
            assert commit_decided and equality_verified
            self.active = True
            if self.role == 'NL':
                path = self.state.parent / 'live/directory.json'
                directory = json.loads(path.read_bytes())
                directory.update(issued_at=iso(time.time()), expires_at=iso(time.time() + 3599))
                issuance.write(path, directory)

    records = []
    with patch.object(production_node, 'SystemdBarrier', Barrier):
        nodes = issuance.participants('/opt/fc-issuance')

        class Rpc:
            def __init__(self, role, expected, *, forced):
                assert role == 'NL' and expected == native.SOURCE_SHA
                routes = issuance.read('/opt/fc-issuance/private/gateway-routes.json')['gateways']
                matches = [role for role, entry in zip(('NL1', 'NL2'), routes.values()) if forced == entry['ssh']]
                assert len(matches) == 1, 'OFFLINE_ROUTE_NOT_ALLOWED'
                self.node_role = matches[0]
                self.participant = nodes[self.node_role]

            def call(self, action, operation_id, payload=None):
                response = installed_node.dispatch(self.participant, dict(schema=1, role='NL', action=action,
                    operation_id=operation_id, expected_source_sha256=native.SOURCE_SHA, payload=payload))
                records.append(issuance.safe_record(stage='ACK', action=action, operation=operation_id,
                    role=self.node_role, at=time.time(), response_sha256=issuance.core.digest(issuance.core.canonical(response))))
                return response

        argv = ['runtime_controller.py', '--config', '/opt/fc-issuance/private/controller.json', '--mode', 'scheduled']
        failures = []
        def trace(frame, event, argument):
            if event == 'exception' and frame.f_code.co_filename.startswith(native.RUNTIME):
                failures.append(dict(file=Path(frame.f_code.co_filename).name, line=frame.f_lineno,
                                     category=argument[0].__name__))
            return trace
        sys.settrace(trace)
        serial_spec = importlib.util.spec_from_file_location('pinned_serialized', issuance.LAUNCHER)
        serialized = importlib.util.module_from_spec(serial_spec)
        serial_spec.loader.exec_module(serialized)
        states = dict(timer='active', writer='active', now=0, events=[])
        def control(action, unit, *unused):
            states['events'].append([action, unit])
            if action == 'show':
                active = states['timer' if unit == serialized.TIMER else 'writer']
                return 'LoadState=loaded\nActiveState=' + active + '\nMainPID=' + (
                    '0' if unit == serialized.TIMER or active == 'inactive' else '42')
            assert unit == serialized.TIMER and action in ('stop', 'start')
            states['timer'] = 'inactive' if action == 'stop' else 'active'
            return ''
        def finish_writer(seconds):
            assert states['timer'] == 'inactive'
            states['now'] += seconds
            states['writer'] = 'inactive'
        try:
            with patch.object(runtime_controller, 'SshNode', Rpc), patch.object(sys, 'argv', argv):
                serialized.run_serialized(runtime_controller.main, control=control,
                    clock=lambda: states['now'], sleep=finish_writer)
        except SystemExit:
            print(json.dumps(dict(failure_frames=failures[-10:])))
            raise
        finally:
            sys.settrace(None)
        for participant in nodes.values():
            os.close(participant.pinned_archive_descriptor)
    result = issuance.verify_local_completion('/opt/fc-issuance', before)
    assert states['timer'] == 'active' and states['now'] == 1
    result['serialized_offline'] = states
    result['negative_checks'] = negative_checks(before)
    result['receiver_readback'] = receiver_readback()
    result['role_staging'] = json.loads(Path('/work/role-staging.json').read_bytes())
    result.update(substitutions=['in-process RPC instead of SSH', 'offline barrier instead of systemd',
                                 'explicit runtime invocation; no automatic timer'], records=records)
    Path('/work/offline-cycle.json').write_text(json.dumps(result, sort_keys=True))
    print(json.dumps(dict(offline_cycle='PASS', operation=result['operation'], native_rpc_count=len(records),
                         negative_checks=result['negative_checks'], actual_scheduled_issuance='NOT_RUN')))


def receiver_readback():
    result = {}
    for role in ('NL1', 'NL2'):
        root = Path('/opt/fc-issuance') / role
        def demote():
            os.setgroups([])
            os.setgid(991)
            os.setuid(991)
        answer = subprocess.run(['/usr/bin/python3.14', native.PUBLIC + '/receiver.pyz', 'gateway',
            '--profile', str(root / 'canonical/profile.json'), '--directory', str(root / 'live/directory.json')],
            input=issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')),
            capture_output=True, timeout=20, preexec_fn=demote,
            env=dict(PATH='/usr/bin:/bin', LANG='C', PYTHONPATH=native.PUBLIC + '/python'))
        assert answer.returncode != 0, 'LEGACY_RECEIVER_REQUIRES_0600_CANONICAL_IS_0640'
        command = ('import sys; sys.path.insert(0,"/source"); '
            'from scripts.owner_week_issuance_sandbox import canonical_snapshot; '
            'sys.stdout.buffer.write(canonical_snapshot("/opt/fc-issuance",sys.argv[1],sys.stdin.buffer.read(20001)))')
        answer = subprocess.run(['/usr/bin/python3.14', '-I', '-c', command, role],
            input=issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')),
            capture_output=True, timeout=20, preexec_fn=demote, env=dict(PATH='/usr/bin:/bin', LANG='C'))
        assert answer.returncode == 0, 'PREBOOT_CANONICAL_SNAPSHOT_READBACK'
        actual = json.loads(answer.stdout)
        profile = issuance.read(root / 'canonical/profile.json')
        expected = {name: value for name, value in profile.items() if name != 'private_key'}
        assert actual['profile'] == expected and 'private_key' not in actual['profile']
        import base64
        assert base64.b64decode(actual['directory']) == (root / 'live/directory.json').read_bytes()
        assert not (root / 'live/gateway.json').exists()
        result[role] = dict(uid=991, gid=991, legacy_receiver='INCOMPATIBLE_PROFILE_MODE_0600',
            canonical_snapshot_source_sha256=issuance.SNAPSHOT_SOURCE_SHA,
            profile_sha256=issuance.core.digest((root / 'canonical/profile.json').read_bytes()),
            response_sha256=issuance.core.digest(answer.stdout), current_material='MATCHED_CANONICAL')
    return result


def negative_checks(before):
    import base64
    import copy
    root = Path('/opt/fc-issuance')
    rejected = {}
    def reject(name, action):
        try:
            action()
        except Exception as error:
            rejected[name] = type(error).__name__
        else:
            raise AssertionError('UNREJECTED:' + name)
    def corrupt(name, path, value, action):
        previous = path.read_bytes() if path.exists() else None
        try:
            issuance.write(path, value)
            reject(name, action)
        finally:
            if previous is None:
                path.unlink()
            else:
                issuance.write(path, previous)
    complete = lambda: issuance.verify_local_completion(root, before)
    config = root / 'RU/node.json'
    corrupt('wrong-RU-role', config, dict(issuance.read(config), role='NL'), complete)
    key = root / 'RU/live/issuer.key'
    private = key.read_bytes()
    key.unlink()
    try:
        reject('missing-signer', complete)
    finally:
        issuance.write(key, private)
    corrupt('different-trust-anchor', root / 'NL2/private/anchor.pub', base64.b64encode(os.urandom(32)), complete)
    corrupt('remaining-owner', root / 'NL2/state/owner.json', {}, complete)
    corrupt('wrong-directory', root / 'NL2/live/directory.json', b'{}', complete)
    record_path = root / 'coordinator/transaction.json'
    record = issuance.read(record_path)
    corrupt('stale-operation', record_path, dict(record, operation_id='scheduled-1-' + 'a' * 16), complete)
    corrupt('not-committed', record_path, dict(record, commit_decided=False), complete)
    corrupt('first-cause', record_path, dict(record, first_cause='UNKNOWN'), complete)
    ledger_path = root / 'NL2/state/completed.json'
    corrupt('incomplete-CLEANED', ledger_path, {}, complete)
    archive = root / 'NL2/state/archive' / record['operation_id']
    member = next(path for path in archive.iterdir() if path.name != 'archive-manifest.json')
    corrupt('changed-archive-member', member, b'{}', complete)
    current = issuance.validate_initial(root, require_due=False)
    for role, field, name in [('NL1', 'crl_sha256', 'unchanged-CRL'), ('NL2', 'leaf_sha256', 'old-leaf-NL2'),
                              ('NL2', 'minimum_crl', 'old-floor-NL2')]:
        damaged = copy.deepcopy(current)
        damaged['nodes'][role][field] = before['nodes'][role][field]
        reject(name, lambda damaged=damaged: issuance.verify_material_change(before, damaged))
    reject('expired', lambda: issuance.validate_initial(root, int(time.time()) + 14401))
    reject('not-yet-due', lambda: issuance.validate_initial(root))
    for field in ('payload', 'private_key', 'stderr', 'environment'):
        reject('evidence-' + field, lambda field=field: issuance.safe_record(**{field: 'forbidden'}))
    journal = issuance.DispatchJournal('/offline-dispatch-journal')
    request = dict(operation=record['operation_id'], action='stage', role='NL1', request_sha256='a' * 64,
        sandbox_operation='preview-sandbox-' + '1' * 16, generation='new', connection='10.1.1.1 1234 10.1.1.2 22')
    token = journal.intent(**request)
    reject('lost-ACK-no-replay', lambda: journal.intent(**request))
    journal.acknowledge(token, response_sha256='b' * 64, returncode=0, outcome='PASS')
    reject('completed-dispatch-no-replay', lambda: journal.intent(**request))
    return rejected


if __name__ == '__main__':
    try:
        offline_cycle(prepare())
    finally:
        if 'OUTPUT_UID' in os.environ and 'OUTPUT_GID' in os.environ:
            for path in Path('/work').glob('*.json'):
                os.chown(path, int(os.environ['OUTPUT_UID']), int(os.environ['OUTPUT_GID']))
