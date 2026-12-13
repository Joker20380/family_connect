"""Read-only per-role evidence and public-only distributed material validation."""

import base64
import os
from pathlib import Path
import re
import time

from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_service_sandbox as sandbox


def snapshot_role(role, *, operation=None, physical=True):
    issuance.fixture_boundary()
    sandbox.require(role in issuance.ROLES, 'ISSUANCE_SNAPSHOT_ROLE')
    if physical:
        sandbox.require(sandbox.guest_boundary() == role, 'ISSUANCE_SNAPSHOT_ROLE')
    runtime.native.imports()
    from node import construct
    folder = runtime.ROOT / role
    config = folder / ('node.json' if role == 'RU' else 'private/node.json')
    participant, source = construct(config)
    try:
        result = dict(role=role, scope='PHYSICAL' if physical else 'OFFLINE_ONLY', observed_at=time.time(),
            observed_monotonic_ns=time.monotonic_ns(),
            source_sha256=source, anchor=base64.b64encode(participant.validator.anchor).decode(),
            gateway_ids=participant.gateway_ids, inspect=participant.inspect(),
            owner_present=(folder / 'state/owner.json').exists() or (folder / 'state/owner.json').is_symlink(),
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
        if physical:
            result['pid1'] = Path('/proc/1/comm').read_text().strip()
        if role == 'RU':
            result['authority'] = participant.public_authority()
            result['directories'] = {name: base64.b64encode((folder / path).read_bytes()).decode() for name, path in
                (('NL1', 'live/directory.json'), ('NL2', 'live/gateways/nl-amsterdam-2/directory.json'))}
            transaction = runtime.ROOT / 'coordinator/transaction.json'
            if transaction.exists():
                value = issuance.read(transaction)
                result['transaction'] = {name: value[name] for name in ('operation_id', 'state', 'commit_decided', 'first_cause')}
                result['transaction_sha256'] = issuance.core.digest(transaction.read_bytes())
        else:
            result['profile'] = participant.public_gateway()
            raw, unused_metadata = participant.read_directory()
            result['directory'] = base64.b64encode(raw).decode()
            metadata = (folder / 'canonical/profile.json').stat()
            result['canonical'] = dict(mode=format(metadata.st_mode & 0o7777, '04o'), uid=metadata.st_uid, gid=metadata.st_gid,
                profile_sha256=issuance.core.digest((folder / 'canonical/profile.json').read_bytes()))
            if physical:
                result['publisher'] = sandbox.unit_state('fc-test-gateway.service')
        if operation is not None:
            sandbox.require(re.fullmatch(r'scheduled-[0-9]+-[a-f0-9]{16}', operation), 'ISSUANCE_SNAPSHOT_OPERATION')
            result['terminal'] = issuance.terminal_archive(folder / 'state', operation)
        return result
    finally:
        os.close(participant.pinned_archive_descriptor)


def public_materials(reports, *, now=None, require_due=False, minimum_remaining=0):
    runtime.native.imports()
    from credential_renewal import Validator, evaluate
    from control.friends.restricted import delegation, directory
    from cryptography import x509
    import gateway_set
    require = issuance.core.require
    require(set(reports) == set(issuance.ROLES), 'ISSUANCE_MATERIAL_ROLES')
    now = int(time.time()) if now is None else now
    ru = reports['RU']
    anchor = base64.b64decode(ru['anchor'], validate=True)
    validator = Validator(anchor, delegation, all_activated=True)
    authority = ru['authority']
    nodes, validated = {}, {}
    for role, slot in (('NL1', 'NL'), ('NL2', 'NL2')):
        current = reports[role]
        require(current['anchor'] == ru['anchor'] and current['gateway_ids'] == ru['gateway_ids'] and
            current['source_sha256'] == ru['source_sha256'] == runtime.native.SOURCE_SHA, 'ISSUANCE_MATERIAL_SOURCE_ANCHOR')
        profile = current['profile']
        require('private_key' not in profile, 'ISSUANCE_PRIVATE_EVIDENCE_FORBIDDEN')
        envelope = dict(schema=1, authority=authority['authority' if role == 'NL1' else 'secondary_authority'],
                        crl=authority['crl'], certificate=profile['certificate'], grants=authority['grants'])
        value = validator.validate(issuance.core.canonical(envelope), now)
        gateway_set.bound_profile(value, profile, ru['gateway_ids'][slot])
        decision = evaluate(value, now, all_activated=True)
        if require_due:
            require(decision['result'] == 'RENEWAL_REQUIRED' and set(decision['due']) == {'leaf', 'crl'}, 'ISSUANCE_NATURAL_DUE')
        unused_snapshot, unused_trust, unused_issuer, crl, leaf = value
        require((leaf.not_valid_after_utc - leaf.not_valid_before_utc).total_seconds() == 14400 and
                (crl.next_update_utc - crl.last_update_utc).total_seconds() == 14400, 'ISSUANCE_NORMAL_TTL')
        require(min(leaf.not_valid_after_utc.timestamp(), crl.next_update_utc.timestamp()) - now > minimum_remaining,
                'ISSUANCE_MATERIAL_TOO_CLOSE_TO_EXPIRY')
        raw = base64.b64decode(current['directory'], validate=True)
        directory(raw, profile['family'], profile['gateway'], now_ns=now * 1000000000)
        require(current['canonical'] == dict(mode='0640', uid=0, gid=991, profile_sha256=profile['profile_sha256']),
                'ISSUANCE_CANONICAL_PROFILE')
        require(base64.b64decode(ru['directories'][role], validate=True) == raw, 'ISSUANCE_DIRECTORY_MISMATCH')
        nodes[role] = dict(gateway=profile['gateway'], crl_sha256=issuance.core.digest(authority['crl'].encode()),
            leaf_sha256=issuance.core.digest(profile['certificate'].encode()),
            crl_sequence=crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number,
            leaf_expires_at=int(leaf.not_valid_after_utc.timestamp()), crl_expires_at=int(crl.next_update_utc.timestamp()),
            minimum_crl=profile['minimum_crl'], minimum_revision=profile['minimum_revision'],
            anchor_sha256=issuance.core.digest(anchor), normal_ttl=14400, due=decision['due'],
            directory_sha256=issuance.core.digest(raw))
        validated[slot] = value
    gateway_set.shared(validated['NL'], validated['NL2'], ru['gateway_ids'])
    return dict(nodes=nodes, observed_at=now)


def distributed_materials(before, after, operation):
    require = issuance.core.require
    require(re.fullmatch(r'scheduled-[0-9]+-[a-f0-9]{16}', operation), 'ISSUANCE_SCHEDULED_OPERATION')
    require(set(before) == set(after) == set(issuance.ROLES), 'ISSUANCE_MATERIAL_ROLES')
    for reports in (before, after):
        require(all(reports[role]['scope'] == 'PHYSICAL' and reports[role]['role'] == role and
            reports[role]['pid1'] == 'systemd' and not reports[role]['owner_present'] for role in issuance.ROLES),
            'ISSUANCE_PHYSICAL_SNAPSHOTS')
        require(len({reports[role]['boot_id'] for role in issuance.ROLES}) == 3, 'ISSUANCE_DISTINCT_GUESTS')
    require(all(before[role]['boot_id'] == after[role]['boot_id'] for role in issuance.ROLES), 'ISSUANCE_REBOOT_DURING_OPERATION')
    initial = public_materials(before, now=int(min(value['observed_at'] for value in before.values())),
                               require_due=True, minimum_remaining=300)
    final = public_materials(after, now=int(max(value['observed_at'] for value in after.values())))
    issuance.verify_material_change(initial, final)
    require(after['RU']['transaction'] == dict(operation_id=operation, state='COMMITTED', commit_decided=True,
        first_cause=None) and 'transaction' not in before['RU'], 'ISSUANCE_NOT_FRESH_COMMIT')
    for role in issuance.ROLES:
        terminal = after[role]['terminal']
        require(terminal['result'] == 'CLEANED' and terminal['operation_id'] == operation and terminal['member_count'] > 0 and
            re.fullmatch('[a-f0-9]{64}', terminal['manifest_sha256']), 'ISSUANCE_TERMINAL_INCOMPLETE')
    for role in ('NL1', 'NL2'):
        require(initial['nodes'][role]['directory_sha256'] != final['nodes'][role]['directory_sha256'] and
            after[role]['publisher']['ActiveState'] == 'active' and
            before[role]['publisher']['InvocationID'] != after[role]['publisher']['InvocationID'], 'ISSUANCE_PUBLISHER_NOT_RENEWED')
    return dict(scope='DISTRIBUTED_MATERIALS_AND_TERMINALS_ONLY', initial=initial, final=final,
                operation=operation, timer_route_flush_cleanup='NOT_VALIDATED')


def validate_substantive(report):
    from scripts import owner_week_issuance_observer as observer
    from scripts import owner_week_issuance_acceptance as acceptance
    require = issuance.core.require
    distributed_materials(report['initial_snapshots'], report['final_snapshots'], report['operation'])
    observer.correlate(report['route_observation'], report['receiver_records'], report['operation'])
    for role in ('NL1', 'NL2'):
        node = role.lower()
        predecessor = report['predecessor_readback'][node]
        window = report['route_observation']['receiver_windows'][role]
        baseline = {name: report['receiver_records'][role][name] for name in window['initial_records']}
        snapshots = [value for name, value in baseline.items() if name.startswith('snapshot-')]
        require(predecessor['returncode'] == 0 and predecessor['dispatch']['status'] == 'PASS' and
            len(snapshots) == 1 and snapshots[0]['outcome'] == 'PASS' and
            snapshots[0]['response_sha256'] == predecessor['response_sha256'] and
            any(flow['connection'] == snapshots[0]['connection'] for flow in predecessor['dispatch']['flows']) and
            all(predecessor['dispatch'][side][name] == report['route_observation']['predecessor'][node][name]
                for side in ('before', 'after') for name in observer.CHAIN_FIELDS),
            'ISSUANCE_PREDECESSOR_NATIVE_READBACK_UNBOUND')
    renewal = 'family-connect-credential-renewal.service'
    directory = 'family-connect-restricted-directory-sync.service'
    renewal_timer = renewal.replace('.service', '.timer')
    directory_timer = directory.replace('.service', '.timer')
    samples = report['timer_observation']['samples']
    observation = report['timer_observation']
    require(observation['status'] == 'PASS', 'ISSUANCE_TIMER_OBSERVATION_FAILED')
    ru_boot = report['initial_snapshots']['RU']['boot_id']
    require(all(sample['boot_id'] == ru_boot for sample in samples) and
        observation['identity']['boot'] == report['route_observation']['identity']['boot'] == ru_boot,
        'ISSUANCE_CAUSAL_BOOT_MISMATCH')
    require(len(samples) >= 4 and all(first['monotonic_ns'] < second['monotonic_ns']
        for first, second in zip(samples, samples[1:])), 'ISSUANCE_TIMER_OBSERVATION_ORDER')
    units = {renewal, directory, renewal_timer, directory_timer}
    for sample in samples:
        require(set(sample['units']) == units and all(value['LoadState'] == 'loaded'
            for value in sample['units'].values()), 'ISSUANCE_TIMER_REFERENCE_GAP')
    require(all(samples[0]['units'][name]['ActiveState'] == 'inactive' for name in units), 'ISSUANCE_TIMERS_ALREADY_RUNNING')
    final = samples[-1]['units']
    activations = report['activations']
    require(len(activations) == 2 and all(value['boot_id'] == ru_boot for value in activations), 'ISSUANCE_ACTIVATION_BOOT')
    route = report['route_observation']
    require(route['first_sample']['flows'] == [] and route['ready_monotonic_ns'] == route['first_sample']['monotonic_ns'] and
        route['ready_monotonic_ns'] <= activations[0]['ready_monotonic_ns'] < activations[0]['before_monotonic_ns'] <
        activations[0]['after_monotonic_ns'] < activations[1]['before_monotonic_ns'], 'ISSUANCE_DISPATCH_BEFORE_READY')
    require(samples[0]['monotonic_ns'] <= activations[0]['ready_monotonic_ns'] and
        activations[1]['after_monotonic_ns'] < int(final[renewal_timer]['LastTriggerUSecMonotonic']) * 1000 <
        int(final[renewal]['ExecMainStartTimestampMonotonic']) * 1000 <=
        int(final[renewal]['ExecMainExitTimestampMonotonic']) * 1000 <= samples[-1]['monotonic_ns'],
        'ISSUANCE_TRIGGER_OUTSIDE_CURRENT_WINDOW')
    require(all(int(samples[0]['units'][name].get('LastTriggerUSecMonotonic', '0')) == 0
        for name in (renewal_timer, directory_timer)), 'ISSUANCE_OLD_TIMER_TRIGGER')
    require(final[renewal]['Result'] == 'success' and final[renewal]['ExecMainStatus'] == '0' and
        final[renewal]['MainPID'] == '0' and final[renewal]['TriggeredBy'] == renewal_timer and
        0 < int(final[renewal_timer]['LastTriggerUSecMonotonic']) <= int(final[renewal]['ExecMainStartTimestampMonotonic']),
        'ISSUANCE_REAL_TIMER_TRIGGER')
    require(final[directory_timer]['ActiveState'] == 'active' and final[directory]['Result'] == 'success' and
        final[directory]['ExecMainStatus'] == '0' and final[directory]['MainPID'] == '0' and
        int(final[directory]['ExecMainStartTimestampMonotonic']) > int(final[renewal]['ExecMainExitTimestampMonotonic']),
        'ISSUANCE_DIRECTORY_NOT_AUTOMATICALLY_RESTORED')
    require(int(final[renewal]['ExecMainExitTimestampMonotonic']) < int(final[directory_timer]['LastTriggerUSecMonotonic']) <=
        int(final[directory]['ExecMainStartTimestampMonotonic']), 'ISSUANCE_DIRECTORY_TRIGGER_OUTSIDE_RESTORE')
    launches = report['runtime_processes']
    launcher = [entry for entry in launches if entry['argv'] == [
        '/opt/apps/family_connect/friends-access/venv/bin/python', '-I', issuance.LAUNCHER,
        '--runtime', runtime.native.RUNTIME, '--config', runtime.native.BASE + '/controller-fleet.json']]
    require(len(launcher) == 1, 'ISSUANCE_SERIALIZED_LAUNCHER_NOT_OBSERVED')
    parent = launcher[0]
    active = [sample['units'][renewal] for sample in samples if sample['units'][renewal]['MainPID'] == str(parent['pid'])]
    require(active and parent['invocation_id'] == final[renewal]['InvocationID'] and parent['invocation_id'] and
        parent['boot_id'] == ru_boot and all(value['InvocationID'] == parent['invocation_id'] and
        value['ControlGroup'].endswith('/' + renewal) and parent['cgroup'].endswith(value['ControlGroup'])
        for value in active), 'ISSUANCE_FOREIGN_INVOCATION')
    controllers = [entry for entry in launches if entry['ppid'] == parent['pid'] and
        entry['cgroup'] == parent['cgroup'] and entry['argv'] == [
        '/opt/apps/family_connect/friends-access/venv/bin/python', '-E', '-s', '-B',
        runtime.native.RUNTIME + '/runtime_controller.py', '--config',
        runtime.native.BASE + '/controller-fleet.json', '--mode', 'scheduled']]
    require(len(controllers) == 1 and parent['starttime'] and controllers[0]['starttime'], 'ISSUANCE_SCHEDULED_CONTROLLER_NOT_OBSERVED')
    child = controllers[0]
    require(child['invocation_id'] == parent['invocation_id'] and child['boot_id'] == ru_boot and
        int(final[renewal]['ExecMainStartTimestampMonotonic']) * 1000 <= parent['observed_monotonic_ns'] <=
        child['observed_monotonic_ns'] <= int(final[renewal]['ExecMainExitTimestampMonotonic']) * 1000,
        'ISSUANCE_PROCESS_OUTSIDE_INVOCATION')
    for process in (parent, child):
        born = int(process['starttime']) * 1000000000 // process['clock_ticks_per_second']
        require(int(final[renewal]['ExecMainStartTimestampMonotonic']) * 1000 - 20000000 <= born <=
            process['observed_monotonic_ns'], 'ISSUANCE_PROCESS_STARTTIME_MISMATCH')
    transactions = observation['transactions']
    require(transactions and all(value['operation_id'] == report['operation'] and value['boot_id'] == ru_boot
        and child['observed_monotonic_ns'] <= value['monotonic_ns'] <= report['final_snapshots']['RU']['observed_monotonic_ns']
        for value in transactions) and transactions[-1]['state'] == 'COMMITTED', 'ISSUANCE_OPERATION_CAUSAL_BINDING')
    require(report['sandbox_operation'] == route['identity']['operation'] == observation['identity']['operation'],
        'ISSUANCE_SANDBOX_OPERATION_BINDING')
    admission = activations[1]['freshness']
    require(admission['boot_id'] == ru_boot and activations[0]['after_monotonic_ns'] < admission['monotonic_ns'] <=
        activations[1]['before_monotonic_ns'], 'ISSUANCE_FRESHNESS_NOT_IMMEDIATE')
    public_materials(report['initial_snapshots'], now=int(admission['observed_at']), require_due=True, minimum_remaining=360)
    require(any(sample['units'][renewal]['MainPID'] == str(parent['pid']) and
        sample['units'][directory_timer]['ActiveState'] == 'inactive' and
        sample['units'][directory]['MainPID'] == '0' for sample in samples), 'ISSUANCE_SERIALIZER_DRAIN_NOT_OBSERVED')
    observation = report['timer_observation']
    require(observation['references']['identity'] == observation['release']['identity'] and
        set(observation['references']['referenced']) == units and set(observation['release']['released']) == units and
        observation['release']['referenced'] == [] and observation['observer_exited'] is True,
        'ISSUANCE_OBSERVER_NOT_CONTINUOUS_OR_RELEASED')
    require(report['activation_commands'] == [['systemctl', 'start', directory_timer], ['systemctl', 'start', renewal_timer]],
        'ISSUANCE_MANUAL_SERVICE_OR_TIMER_INTERVENTION')
    require([value['command'] for value in activations] == report['activation_commands'], 'ISSUANCE_ACTIVATION_RECEIPTS')
    preservation = report['preservation']
    require(preservation['pins'] == 42 and preservation['historical_images'] == 19 and
        preservation.get('retained_failure_images') == 3 and preservation['unchanged'] is True and
        preservation['before_sha256'] == preservation['after_sha256'], 'ISSUANCE_PREDECESSOR_NOT_PRESERVED')
    require(report['unconfirmed_effects'] == [] and report['unknown_dispatches'] == [], 'ISSUANCE_UNCONFIRMED_EFFECTS')
    return dict.fromkeys(acceptance.GATES[:-2], 'PASS')


def validate_physical(report):
    from scripts import owner_week_issuance_acceptance as acceptance
    require = issuance.core.require
    validate_substantive(report)
    require(set(report['flush']) == set(issuance.ROLES) and all(value == dict(result='PASS', acknowledged=True)
        for value in report['flush'].values()), 'ISSUANCE_FLUSH_UNCONFIRMED')
    require(report['process_cleanup'] is True and report['cleanup'] == dict(runtime_removed=True, authority_removed=True,
        container_absent=True, sockets_removed=True, disks_removed=True, unknown_images_retained=False),
        'ISSUANCE_RUNTIME_AUTHORITY_CLEANUP')
    return dict.fromkeys(acceptance.GATES, 'PASS')
