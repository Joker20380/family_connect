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


def serialized(child, label, *, fail_restore=False, expect_active=True):
    from types import SimpleNamespace
    wrapper = SERIALIZER_WRAPPER
    stdout_path = ROOT / ('evidence/' + label + '.stdout')
    stderr_path = ROOT / ('evidence/' + label + '.stderr')
    command = ['systemd-run', '--unit=fc-' + label + '.service', '--remain-after-exit', '--service-type=exec',
        '--property=StandardOutput=file:' + str(stdout_path), '--property=StandardError=file:' + str(stderr_path)]
    checked = unit(RENEWAL)
    for name in ['User', 'UMask', 'NoNewPrivileges', 'PrivateTmp', 'ProtectSystem', 'ProtectHome',
                 'ReadWritePaths', 'Restart', 'LimitCORE', 'BindReadOnlyPaths']:
        command.append('--property=' + name + '=' + checked[name])
    command += [PYTHON, '-I', '-c', wrapper, str(SERIALIZER), sha(SERIALIZER.read_bytes()), *child]
    put(ROOT / ('evidence/' + label + '-argv.json'), encoded(command))
    before = unit(DIRECTORY.replace('.service', '.timer'))
    if fail_restore:
        put(ROOT / 'evidence/closure-fault.json', encoded(dict(point='receipt')))
    launcher = subprocess.run(command, capture_output=True, timeout=15)
    assert launcher.returncode == 0, launcher.stderr.decode()
    if fail_restore:
        deadline = time.monotonic() + 30
        while not (ROOT / 'evidence/closure-paused').exists():
            assert unit('fc-' + label + '.service')['MainPID'] != '0' and time.monotonic() < deadline
            time.sleep(0.02)
        timer = DIRECTORY.replace('.service', '.timer')
        owned = Path('/etc/systemd/system') / timer
        owned.rename(ROOT / 'evidence/restore-fault-original.timer')
        owned.symlink_to('/dev/null')
        run(['systemctl', 'daemon-reload'])
        put(ROOT / 'evidence/closure-release', b'release')
    deadline = time.monotonic() + 150
    while True:
        actual = unit('fc-' + label + '.service')
        if actual['MainPID'] == '0' and actual['SubState'] in ('exited', 'failed'):
            break
        assert time.monotonic() < deadline, 'WRAPPER_EXIT_UNKNOWN'
        time.sleep(0.03)
    assert actual['InvocationID'] and actual['ExecMainCode'] in ('1', '2', '3')
    status = int(actual['ExecMainStatus']) * (1 if actual['ExecMainCode'] == '1' else -1)
    result = SimpleNamespace(returncode=status, stdout=stdout_path.read_bytes(), stderr=stderr_path.read_bytes())
    after = unit(DIRECTORY.replace('.service', '.timer'))
    put(ROOT / ('evidence/' + label + '-result.json'), encoded(dict(exit=result.returncode, launcher_exit=launcher.returncode,
        stdout=result.stdout.decode(), stderr=result.stderr.decode(), unit=actual,
        directory_before=before, directory_after=after)))
    assert before['ActiveState'] == ('active' if expect_active else 'inactive')
    if fail_restore:
        assert result.returncode != 0 and after['ActiveState'] == 'inactive' and after['UnitFileState'] == 'masked'
    else:
        assert after['ActiveState'] == before['ActiveState'] and before['UnitFileState'] == after['UnitFileState']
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
    hold_path = ROOT / ('evidence/closure-renewal-hold-' + nonce + '.json')
    timer = unit(RENEWAL.replace('.service', '.timer'))
    directory_unit = DIRECTORY.replace('.service', '.timer')
    definition = Path('/etc/systemd/system') / directory_unit
    put(hold_path, encoded(dict(operation=operation, prestate=timer, ownership='fixture-local-renewal',
        effect='NONE_ALREADY_INACTIVE', controller_exit=exited,
        directory=dict(unit=directory_unit, prestate=unit(directory_unit), definition=str(definition),
            definition_sha256=sha(definition.read_bytes())))))
    if (ROOT / 'evidence/own-active-renewal-hold.json').exists():
        hold_path = ROOT / 'evidence/own-active-renewal-hold.json'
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
    delivery = mode.startswith('closure-delivery-')
    if delivery:
        import delivery_fixture
        if mode != 'closure-delivery-install':
            delivery_fixture.setup()
        globals()['participants_for'] = delivery_fixture.participants_for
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
    if mode in ('closure-after-recover', 'closure-delivery-after-recover'):
        result = serialized([PYTHON, '-E', '-s', '-B', str(CANDIDATE / 'renewal/runtime_controller.py'),
            '--config', str(CANDIDATE / 'controller-fleet.json'), '--mode', 'recover',
            '--operation', record['operation_id']], 'old-explicit-recover')
        assert result.returncode == 75 and json.loads(result.stdout)['result'] == 'RECOVERY_REQUIRED'
        record = json.loads(marker.read_bytes())
        assert record['first_cause'] == 'CONTROLLER_INTERRUPTED'
    if mode == 'closure-delivery-release':
        timer = RENEWAL.replace('.service', '.timer')
        definition = Path('/etc/systemd/system') / timer
        put(ROOT / 'evidence/renewal-fixture-original.timer', definition.read_bytes())
        put(definition, '[Timer]\nOnActiveSec=60s\nUnit=' + RENEWAL + '\n[Install]\nWantedBy=timers.target\n', 0o644)
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'start', timer])
        own = dict(operation=record['operation_id'], prestate=unit(timer), ownership='fixture-local-renewal',
            effect='STOP_OWN_ACTIVE_TIMER', renewal_definition=dict(path=str(definition), sha256=sha(definition.read_bytes())),
            directory=dict(unit=DIRECTORY.replace('.service', '.timer'), prestate=unit(DIRECTORY.replace('.service', '.timer')),
                definition='/etc/systemd/system/' + DIRECTORY.replace('.service', '.timer'),
                definition_sha256=sha(Path('/etc/systemd/system', DIRECTORY.replace('.service', '.timer')).read_bytes())))
        put(ROOT / 'evidence/own-active-renewal-hold.json', encoded(own))
        run(['systemctl', 'stop', timer])
        assert own['prestate']['ActiveState'] == 'active' and unit(timer)['ActiveState'] == 'inactive'
    scope = independent_scope(record['operation_id'], marker.read_bytes())
    if delivery:
        scope = delivery_fixture.bind_scope(scope)
    scope_path = ROOT / 'evidence/closure-scope.json'
    put(scope_path, encoded(scope))
    child = [PYTHON, '-E', '-s', '-B', '/lab/runtime14_preowner_recovery.py',
        '--runtime', str(CANDIDATE / 'renewal'), '--config', str(CANDIDATE / 'controller-fleet.json'),
        '--scope', str(scope_path), '--scope-sha256', sha(scope_path.read_bytes())]
    bare = subprocess.run(child, capture_output=True, timeout=20)
    assert bare.returncode != 0 and b'SERIALIZER_PARENT_REQUIRED' in bare.stderr
    assert not list((ROOT / 'state/coordinator').glob('preowner-closure-*'))
    put(ROOT / 'evidence/bare-closure-rejected.json', encoded(dict(exit=bare.returncode, stderr=bare.stderr.decode())))
    restore_case = mode == 'closure-delivery-restore'
    reconcile_action = 'C' if restore_case or mode == 'closure-delivery-release' else mode.rsplit('-', 1)[-1] if mode in ('closure-delivery-A', 'closure-delivery-B', 'closure-delivery-C') else None
    negative_reconcile = mode.startswith('closure-delivery-A-')
    if negative_reconcile:
        reconcile_action = 'A'
    if reconcile_action and not restore_case:
        put(ROOT / 'evidence/closure-fault.json', encoded(dict(point={'A': 'intent', 'B': 'terminal', 'C': 'receipt'}[reconcile_action], action='exit')))
    operator = delivery_fixture.start_operator(scope, 'closure', tamper=mode == 'closure-delivery-stale') if delivery else None
    if mode == 'closure-delivery-timeout':
        operator.terminate()
    result = serialized(child, 'preowner-closure', fail_restore=mode == 'closure-restore-failure' or restore_case)
    if operator:
        if reconcile_action == 'A':
            operator.terminate()
        operator.wait(timeout=35)
        put(ROOT / 'evidence/operator-exit.json', encoded(dict(exit=operator.returncode)))
        if reconcile_action != 'A' and mode != 'closure-delivery-timeout':
            assert operator.returncode == 0, (ROOT / 'evidence/closure-operator.log').read_text()[-1500:]
    if mode in ('closure-delivery-stale', 'closure-delivery-timeout'):
        assert result.returncode != 0 and marker.read_bytes() == original
        assert list((ROOT / 'state/coordinator').glob('preowner-closure-*'))
        assert unit(RENEWAL.replace('.service', '.timer'))['ActiveState'] == 'inactive'
        before = marker.read_bytes()
        assert timer_run('blocked-after-delivery-refusal')['ExecMainStatus'] != '0'
        assert marker.read_bytes() == before
        put(ROOT / 'evidence/delivery-refusal.json', encoded(dict(result='UNKNOWN_NO_REPLAY', mode=mode,
            terminal_written=False, next_issuance='NOT_RUN', renewal_hold_retained=True,
            wrapper_exit=result.returncode, operator_exit=operator.returncode,
            first_cause='DELIVERY_TARGET_OR_CHALLENGE' if mode.endswith('stale') else 'DELIVERY_TIMEOUT_UNKNOWN_HOLDS_REQUIRED')))
        assert (b'DELIVERY_TARGET_OR_CHALLENGE' if mode.endswith('stale') else b'DELIVERY_TIMEOUT_UNKNOWN_HOLDS_REQUIRED') in result.stderr
        return
    if reconcile_action:
        assert result.returncode != 0
        if restore_case:
            assert json.loads(run(child + ['--read-terminal']))['result'].startswith('HISTORICAL_CLOSURE')
            definition = Path('/etc/systemd/system') / DIRECTORY.replace('.service', '.timer')
            backup = ROOT / 'evidence/restore-fault-original.timer'
            hold = json.loads(Path(scope['renewal_hold']['intent_path']).read_bytes())
            assert definition.is_symlink() and str(definition.readlink()) == '/dev/null'
            assert sha(backup.read_bytes()) == hold['directory']['definition_sha256']
            definition.unlink()
            definition.write_bytes(backup.read_bytes())
            definition.chmod(0o644)
            with definition.open('rb') as stream:
                import os
                os.fsync(stream.fileno())
            run(['systemctl', 'daemon-reload'])
            assert unit(DIRECTORY.replace('.service', '.timer'))['ActiveState'] == 'inactive'
            put(ROOT / 'evidence/owned-fault-removal.json', encoded(dict(result='OWN_FIXTURE_MASK_REMOVED_NOT_TIMER_RESTORE',
                definition_sha256=sha(definition.read_bytes()), backup_preserved=True)))
        else:
            assert json.loads((ROOT / 'evidence/closure-process-exit.json').read_bytes())['exit'] == 79
        (ROOT / 'evidence/closure-fault.json').rename(ROOT / 'evidence/interrupted-closure-fault.json')
        original_intent = ROOT / ('state/coordinator/preowner-closure-' + record['operation_id'] + '.json')
        original_intent_bytes = original_intent.read_bytes()
        if negative_reconcile:
            if mode.endswith('owner'):
                from node import construct
                owned_node, source = construct(CANDIDATE / 'node-fleet.json')
                owned_node.acquire(record['operation_id'], owned_node.inspect())
                assert (owned_node.state / 'owner.json').exists()
            elif mode.endswith('partial'):
                from production_transport import SshNode
                config = json.loads((CANDIDATE / 'controller-fleet.json').read_bytes())
                participant = SshNode('NL', config['nl_source_sha256'], forced=config['ssh'])
                participant.call('acquire', record['operation_id'], participant.call('inspect', record['operation_id']))
                participant.call('quiesce', record['operation_id'])
                assert (ROOT / 'state/NL-state/owner.json').exists()
            else:
                previous = serialized([PYTHON, '-E', '-s', '-B', str(CANDIDATE / 'renewal/runtime_controller.py'),
                    '--config', str(CANDIDATE / 'controller-fleet.json'), '--mode', 'recover'], 'interrupted-explicit-recover')
                assert previous.returncode != 0 and json.loads(marker.read_bytes())['state'] == 'RECOVERY_REQUIRED'
        old_terminal = marker.read_bytes()
        next_scope = delivery_fixture.bind_scope(independent_scope(record['operation_id'], old_terminal))
        next_scope['observer']['wrapper_unit'] = 'fc-preowner-reconcile-' + reconcile_action + '.service'
        if reconcile_action == 'C':
            next_scope['observer']['cleanup_unit'] = 'fc-preowner-reconcile-C.service'
        next_path = ROOT / 'evidence/reconciliation-scope.json'
        put(next_path, encoded(next_scope))
        next_child = child[:]
        next_child[next_child.index('--scope') + 1] = str(next_path)
        next_child[next_child.index('--scope-sha256') + 1] = sha(next_path.read_bytes())
        next_child += ['--reconcile', reconcile_action, '--original-intent-sha256', sha(original_intent_bytes)]
        operator = delivery_fixture.start_operator(next_scope, 'reconcile-' + reconcile_action)
        result = serialized(next_child, 'preowner-reconcile-' + reconcile_action, expect_active=not restore_case)
        if negative_reconcile:
            operator.terminate()
            operator.wait(timeout=10)
            assert result.returncode != 0 and marker.read_bytes() == old_terminal
            assert original_intent.read_bytes() == original_intent_bytes
            assert timer_run('blocked-after-reconciliation-refusal')['ExecMainStatus'] != '0'
            assert marker.read_bytes() == old_terminal
            put(ROOT / 'evidence/delivery-refusal.json', encoded(dict(result='UNKNOWN_NO_REPLAY', mode=mode,
                terminal_written=False, next_issuance='NOT_RUN', renewal_hold_retained=True,
                wrapper_exit=result.returncode, operator_exit=operator.returncode,
                first_cause=result.stderr.decode()[-1500:])))
            return
        operator.wait(timeout=35)
        assert operator.returncode == 0 and result.returncode == 0, result.stderr.decode()[-1500:]
        assert original_intent.read_bytes() == original_intent_bytes
        if reconcile_action != 'A':
            assert marker.read_bytes() == old_terminal
        if reconcile_action == 'C':
            cleanup_child = next_child[:]
            position = cleanup_child.index('--reconcile')
            del cleanup_child[position:position + 2]
            cleanup_child.append('--restore-directory')
            put(ROOT / 'evidence/owned-restore-argv.json', encoded(cleanup_child))
            cleanup = json.loads(run(cleanup_child))
            assert cleanup['result'] == 'OWN_DIRECTORY_RESTORED'
            assert cleanup['before']['ActiveState'] == ('inactive' if restore_case else 'active')
            assert marker.read_bytes() == old_terminal
            put(ROOT / 'evidence/owned-restore-result.json', encoded(cleanup))
            if mode == 'closure-delivery-release':
                release_child = cleanup_child[:]
                release_child[release_child.index('/lab/runtime14_preowner_recovery.py')] = '/lab/runtime14_preowner_hold_restore.py'
                release_child.remove('--restore-directory')
                put(ROOT / 'evidence/renewal-release-argv.json', encoded(release_child))
                released = json.loads(run(release_child))
                assert released['result'] == 'OWN_RENEWAL_PRESTATE_RESTORED' and released['after']['ActiveState'] == 'active'
                put(ROOT / 'evidence/renewal-release-result.json', encoded(released))
                replay = subprocess.run(release_child, capture_output=True, timeout=10)
                assert replay.returncode != 0 and b'HOLD_LOST' in replay.stderr
                put(ROOT / 'evidence/renewal-release-replay.json', encoded(dict(exit=replay.returncode, stderr=replay.stderr.decode())))
                run(['systemctl', 'stop', RENEWAL.replace('.service', '.timer')])
                definition = Path('/etc/systemd/system') / RENEWAL.replace('.service', '.timer')
                put(definition, (ROOT / 'evidence/renewal-fixture-original.timer').read_bytes(), 0o644)
                run(['systemctl', 'daemon-reload'])
        put(ROOT / 'evidence/reconciliation-result.json', encoded(dict(action=reconcile_action,
            result=json.loads(result.stdout), original_intent_preserved=True,
            original_terminal_preserved=reconcile_action != 'A', operator_exit=operator.returncode)))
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
    assert json.loads(result.stdout)['result'] == ('RECONCILED_' + reconcile_action if reconcile_action
        else 'MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS')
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
