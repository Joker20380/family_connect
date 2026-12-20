"""Fresh physical pre-owner closure scenarios; never imported by a native runtime."""
import json
import secrets
import subprocess
import time
import os
from pathlib import Path

from lab import (BASE, CANDIDATE, DIRECTORY, PYTHON, RENEWAL, ROOT, SERIALIZER, encoded,
                 independent_current, put, run, sha, terminal_check, timer_run, unit)
from runtime14_preowner_recovery import PURPOSE, SOURCES, SERIALIZER_WRAPPER


def serialized(child, label, *, fail_restore=False):
    wrapper = SERIALIZER_WRAPPER
    command = ['systemd-run', '--unit=fc-' + label + '.service', '--wait', '--pipe', '--service-type=exec']
    checked = unit(RENEWAL)
    for name in ['User', 'UMask', 'NoNewPrivileges', 'PrivateTmp', 'ProtectSystem', 'ProtectHome',
                 'ReadWritePaths', 'Restart', 'LimitCORE', 'BindReadOnlyPaths']:
        command.append('--property=' + name + '=' + checked[name])
    command += [PYTHON, '-I', '-c', wrapper, str(SERIALIZER), sha(SERIALIZER.read_bytes()), *child]
    put(ROOT / ('evidence/' + label + '-argv.json'), encoded(command))
    before = unit(DIRECTORY.replace('.service', '.timer'))
    if fail_restore:
        put(ROOT / 'evidence/closure-fault.json', encoded(dict(point='receipt')))
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        deadline = time.monotonic() + 30
        while not (ROOT / 'evidence/closure-paused').exists():
            assert process.poll() is None and time.monotonic() < deadline
            time.sleep(0.02)
        timer = DIRECTORY.replace('.service', '.timer')
        owned = Path('/etc/systemd/system') / timer
        owned.rename(ROOT / 'evidence/restore-fault-original.timer')
        owned.symlink_to('/dev/null')
        run(['systemctl', 'daemon-reload'])
        put(ROOT / 'evidence/closure-release', b'release')
        stdout, stderr = process.communicate(timeout=180)
        result = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    else:
        result = subprocess.run(command, capture_output=True, timeout=180)
    after = unit(DIRECTORY.replace('.service', '.timer'))
    put(ROOT / ('evidence/' + label + '-result.json'), encoded(dict(exit=result.returncode,
        stdout=result.stdout.decode(), stderr=result.stderr.decode(), unit=unit('fc-' + label + '.service'),
        directory_before=before, directory_after=after)))
    assert before['ActiveState'] == 'active'
    if fail_restore:
        assert result.returncode != 0 and after['ActiveState'] == 'inactive' and after['UnitFileState'] == 'masked'
    else:
        assert after['ActiveState'] == 'active' and before['UnitFileState'] == after['UnitFileState']
    return result


def participants_for(operation, nonce, config_path, roles=('RU', 'NL', 'NL2')):
    participants = {}
    controller = json.loads(config_path.read_bytes())
    for role in roles:
        config = CANDIDATE / 'node-fleet.json' if role == 'RU' else ROOT / (role + '.json')
        request = dict(operation=operation, nonce=nonce, role=role,
            runtime=str(CANDIDATE / 'renewal' if role == 'RU' else BASE),
            config=str(config), config_sha256=sha(config.read_bytes()))
        if role == 'RU':
            command = [PYTHON, '-E', '-s', '-B', '/lab/runtime14_preowner_observe.py']
            payload = request
        else:
            route = controller['ssh'] if role == 'NL' else controller['secondary']['ssh']
            command = ['/usr/bin/ssh', '-F', '/dev/null', '-i', route['key'], '-o', 'IdentitiesOnly=yes',
                '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'UserKnownHostsFile=' + route['known_hosts'], '-o', 'GlobalKnownHostsFile=/dev/null',
                '-o', 'ConnectTimeout=5', route['target'], 'restricted-sync']
            payload = dict(schema=1, operation='PREOWNER_READ_ONLY_FIXTURE', request=request)
        participants[role] = json.loads(run(command, input=encoded(payload)))
    return participants


def independent_scope(operation, transaction):
    started = time.time()
    nonce = secrets.token_hex(16)
    config_path = CANDIDATE / 'controller-fleet.json'
    participants = participants_for(operation, nonce, config_path)
    exited = unit(RENEWAL)
    hold_path = ROOT / 'evidence/closure-renewal-hold.json'
    timer = unit(RENEWAL.replace('.service', '.timer'))
    put(hold_path, encoded(dict(operation=operation, prestate=timer, ownership='fixture-local-renewal',
        effect='NONE_ALREADY_INACTIVE', controller_exit=exited)))
    assert timer['ActiveState'] == 'inactive' and exited['MainPID'] == '0'
    return dict(schema=1, purpose=PURPOSE, operation=operation, transaction_sha256=sha(transaction),
        created_at=started, expires_at=started + 30, nonce=nonce, sources=SOURCES,
        coordinator=str(ROOT / 'state/coordinator'), node_state=str(ROOT / 'state/RU-state'),
        controller_config_sha256=sha(config_path.read_bytes()), participants=participants,
        controller_exit=dict(unit=RENEWAL, invocation=exited['InvocationID'], pid=0,
            active=exited['ActiveState'], observed_at=time.time()),
        observer=dict(program='/lab/closure-observer.py', sha256=sha((ROOT / 'closure-observer.py').read_bytes()), python=PYTHON),
        renewal_hold=dict(unit=RENEWAL.replace('.service', '.timer'), intent_path=str(hold_path), intent_sha256=sha(hold_path.read_bytes()),
            active='inactive', observed_at=time.time()))


def qualify(cluster, mode):
    from activated_identity_fixture import activate
    from test_friends_restricted import proof
    put(ROOT / 'closure-observer.py', 'import json,sys\nfrom preowner import participants_for,CANDIDATE\n'
        'scope=json.load(sys.stdin)\nprint(json.dumps(participants_for(scope["operation"],scope["nonce"],CANDIDATE / "controller-fleet.json",("NL","NL2"))))\n')
    if mode == 'closure-native-reader-refusal':
        put(ROOT / 'closure-observer.py', 'import json,sys\nfrom preowner import CANDIDATE\n'
            'sys.path.insert(0,str(CANDIDATE / "renewal"))\nfrom production_transport import SshNode\n'
            'scope=json.load(sys.stdin)\nconfig=json.loads((CANDIDATE / "controller-fleet.json").read_bytes())\n'
            'node=SshNode("NL",config["nl_source_sha256"],forced=config["ssh"])\n'
            'print(json.dumps(node.call("preowner-observe",scope["operation"],{"nonce":scope["nonce"]})))\n')
    cluster.now = int(time.time())
    cluster.service.fetch(proof(cluster.service, cluster.device))
    with cluster.service.access.db() as database:
        database.execute('UPDATE devices SET revoked=1 WHERE device=?', (cluster.device.reference,))
    previous = terminal_check('closure-baseline')
    baseline = independent_current()
    material_before = baseline['current']
    put(ROOT / 'evidence/fault.json', encoded(dict(mode='intent-death')))
    registration = {}
    def writer():
        cluster.now = int(time.time())
        registration['device'] = activate(cluster.service).reference
        put(ROOT / 'evidence/registration.json', encoded(registration))
    crashed = timer_run('closure-intent-death', on_pause=writer)
    assert crashed['ExecMainStatus'] == '73'
    (ROOT / 'evidence/fault.json').rename(ROOT / 'evidence/closure-fault-consumed.json')
    marker = ROOT / 'state/coordinator/transaction.json'
    original = marker.read_bytes()
    record = json.loads(original)
    assert record['state'] == 'ACQUIRING' and record['acquired'] == record['quiesced'] == []
    assert timer_run('closure-scheduled-blocked')['ExecMainStatus'] != '0'
    assert marker.read_bytes() == original
    if mode == 'closure-after-recover':
        result = serialized([PYTHON, '-E', '-s', '-B', str(CANDIDATE / 'renewal/runtime_controller.py'),
            '--config', str(CANDIDATE / 'controller-fleet.json'), '--mode', 'recover',
            '--operation', record['operation_id']], 'old-explicit-recover')
        assert result.returncode == 75 and json.loads(result.stdout)['result'] == 'RECOVERY_REQUIRED'
        record = json.loads(marker.read_bytes())
        assert record['first_cause'] == 'CONTROLLER_INTERRUPTED'
    scope = independent_scope(record['operation_id'], marker.read_bytes())
    scope_path = ROOT / 'evidence/closure-scope.json'
    put(scope_path, encoded(scope))
    child = [PYTHON, '-E', '-s', '-B', '/lab/runtime14_preowner_recovery.py',
        '--runtime', str(CANDIDATE / 'renewal'), '--config', str(CANDIDATE / 'controller-fleet.json'),
        '--scope', str(scope_path), '--scope-sha256', sha(scope_path.read_bytes())]
    bare = subprocess.run(child, capture_output=True, timeout=20)
    assert bare.returncode != 0 and b'SERIALIZER_PARENT_REQUIRED' in bare.stderr
    assert not list((ROOT / 'state/coordinator').glob('preowner-closure-*'))
    put(ROOT / 'evidence/bare-closure-rejected.json', encoded(dict(exit=bare.returncode, stderr=bare.stderr.decode())))
    result = serialized(child, 'preowner-closure', fail_restore=mode == 'closure-restore-failure')
    if mode == 'closure-native-reader-refusal':
        assert result.returncode != 0 and b'FRESH_OBSERVATION_UNKNOWN' in result.stderr
        diagnostic = json.loads((ROOT / ('state/coordinator/preowner-observation-' + record['operation_id'] + '.json')).read_bytes())
        assert 'RPC_SCHEMA' in diagnostic['stderr'] and diagnostic['exit'] != 0
        assert json.loads(marker.read_bytes())['state'] == 'ACQUIRING'
        assert list((ROOT / 'state/coordinator').glob('preowner-closure-*'))
        before = marker.read_bytes()
        assert timer_run('blocked-after-native-reader-refusal')['ExecMainStatus'] != '0'
        assert marker.read_bytes() == before
        put(ROOT / 'evidence/native-reader-blocker.json', encoded(dict(result='NO_GO',
            cause='BASELINE_RPC_HAS_NO_PREOWNER_ARTIFACT_OBSERVATION',
            first_remote_cause='RPC_SCHEMA', diagnostic=diagnostic,
            closure_result='FRESH_OBSERVATION_UNKNOWN', terminal='NOT_WRITTEN',
            scheduled='OPERATOR_RECOVERY_REQUIRED_NO_REPLAY', directory_timer_restored=True,
            missing='qualified fresh NL evidence delivery into RU serializer scope without new NL RPC or credential transfer')))
        return
    if mode == 'closure-restore-failure':
        assert json.loads(run(child + ['--read-terminal']))['result'].startswith('HISTORICAL_CLOSURE')
        assert unit(RENEWAL.replace('.service', '.timer'))['ActiveState'] == 'inactive'
        put(ROOT / 'evidence/closure-restore-unknown.json', encoded(dict(result='UNKNOWN_RESTORE_NO_NEXT_EFFECT',
            terminal=json.loads(marker.read_bytes()), wrapper_exit=result.returncode,
            next_step='INDEPENDENT_OWN_TIMER_DEFINITION_RESTORE_THEN_FRESH_READBACK', next_issuance='NOT_RUN')))
        return
    assert result.returncode == 0, result.stderr.decode()[-1500:]
    assert json.loads(result.stdout)['result'] == 'MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS'
    historical = json.loads(run(child + ['--read-terminal']))
    assert historical['result'] == 'HISTORICAL_CLOSURE_CONFIRMED_NOT_CURRENT_ADMISSION'
    closed = json.loads(marker.read_bytes())
    assert closed['before'] == record['before'] and closed['before_sha256'] == record['before_sha256']
    assert closed['first_cause'] == record['first_cause'] and closed['state'] == 'ABORTED'
    put(ROOT / 'evidence/closure-terminal.json', encoded(closed))
    current = independent_current()['current']
    for role in ['RU', 'NL', 'NL2']:
        state = ROOT / ('state/' + role + '-state')
        assert set(path.name for path in state.iterdir()) <= {'operation.lock', 'archive', 'completed.json'}
        assert record['operation_id'] not in json.loads((state / 'completed.json').read_bytes())
        assert not (state / 'archive' / record['operation_id']).exists()
        assert current[role]['files'] == material_before[role]['files']
    assert unit(DIRECTORY.replace('.service', '.timer'))['ActiveState'] == 'active'
    assert timer_run('after-preowner-closure')['ExecMainStatus'] == '0'
    final = terminal_check('after-preowner-closure')
    assert final['operation_id'] not in (record['operation_id'], previous['operation_id'])
    with cluster.service.access.db() as database:
        assert database.execute('SELECT 1 FROM devices WHERE device=?', (registration['device'],)).fetchone()
    from cryptography import x509
    current_snapshot = independent_current()['snapshot']
    def crl_number(snapshot):
        return x509.load_pem_x509_crl(snapshot['crl'].encode()).extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
    assert crl_number(current_snapshot) > crl_number(baseline['snapshot'])
    put(ROOT / 'evidence/closure-useful-result.json', encoded(dict(result='PASS', mode=mode,
        historical_terminal=historical, new_issuance=final['operation_id'],
        registration_preserved=True, participant_cleanup_for_closed_operation='NOT_APPLICABLE',
        directory_timer_restore=True, source_candidate_unchanged=True,
        previous_crl=crl_number(baseline['snapshot']), current_crl=crl_number(current_snapshot))))
