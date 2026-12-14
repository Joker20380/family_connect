import base64
import copy
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import pytest

from scripts import owner_week_successor as successor


@pytest.fixture(scope='module')
def retained():
    contract_path = os.environ.get('FC_WEEK_SUCCESSOR_TRUST')
    tools_path = os.environ.get('FC_WEEK_SUCCESSOR_TOOLS')
    if not contract_path or not tools_path:
        pytest.skip('Set private trust and legacy tools paths for retained-package qualification')
    trust = json.loads(Path(contract_path).read_bytes())
    root = Path(trust['root'])
    plan = json.loads((root / 'plan.json').read_bytes())
    now = plan['created_at'] + 100
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('subprocess effect'))
        patch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('network effect'))
        previous = successor.load_predecessor(root, tools_path, trust, now)
    return dict(root=root, tools=tools_path, trust=trust, previous=previous, now=now)


def generation(retained, **changes):
    arguments = dict(previous=retained['previous'], created=retained['now'],
                     operation='preview-owner-week-next-generation', ports=dict(nl1=50212, nl2=50196))
    arguments.update(changes)
    return successor.prepare_generation(**arguments)


def test_port_insertion_order_is_not_gateway_order(retained):
    normal = generation(retained, ports=dict(nl1=50212, nl2=50196))
    reversed_keys = generation(retained, ports=dict(nl2=50196, nl1=50212))
    assert successor.canonical(normal) == successor.canonical(reversed_keys)
    assert reversed_keys['owner']['ports'] == reversed_keys['watchdog']['ports'] == [50212, 50196]


def test_real_legacy_incompatibility_and_two_successors_have_no_effects(retained, monkeypatch):
    original = successor.canonical(retained['previous'])
    before = {name: successor.binding(retained['root'] / name) for name in retained['trust']['files']}
    monkeypatch.setattr(subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('subprocess effect'))
    monkeypatch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('network effect'))
    result = successor.offline_check(retained['root'], retained['tools'], retained['trust'],
                                    retained['now'], dict(nl1=50212, nl2=50196))
    assert result['legacy_refusals'] == ['PREVIOUS_PLAN_IDENTITY', 'DAY_SOURCE_PREIMAGE:http-registration']
    assert result['result'] == 'OFFLINE_PREPARATION_PASS'
    assert set(result['effects'].values()) == {0}
    assert not result['production_readiness']
    first, second = result['generations']
    assert second['parent_operation'] == first['operation']
    assert all(value['expires_at'] - value['created_at'] == 604800 for value in (first, second))
    assert successor.canonical(retained['previous']) == original
    assert before == {name: successor.binding(retained['root'] / name) for name in before}
    for role, parent in retained['previous']['carriers']['roots'].items():
        old_config = retained['previous']['carriers']['configs'][role]
        for value in (first, second):
            config = value['carriers']['configs'][role]
            assert config['routes'] == old_config['routes']
            assert config['ssh'] == old_config['ssh']
            if role == 'http':
                assert config['stop_dispatch_at'] == value['expires_at'] - 30
            for path, entry in retained['previous']['carriers']['files'].items():
                if path.startswith(parent + '/') and path.endswith(('.py', '.pyz')):
                    changed = value['carriers']['roots'][role] + '/' + Path(path).name
                    assert entry['bytes_b64'] == value['carriers']['files'][changed]['bytes_b64']
    assert first['grant_specs'] == second['grant_specs'] == retained['previous']['grant_specs']


@pytest.mark.parametrize('lifetime', [604801, 604799, 86400, True])
def test_only_exact_week(retained, lifetime):
    with pytest.raises(successor.Rejected, match='EXACT_WEEK_WINDOW'):
        generation(retained, lifetime=lifetime)


@pytest.mark.parametrize('kind', ['expired', 'future', 'headroom', 'float', 'forward'])
def test_window_gates(retained, kind):
    previous = copy.deepcopy(retained['previous'])
    now = retained['now']
    if kind == 'expired':
        now = previous['forward_expires_at']
    elif kind == 'future':
        now = previous['created_at'] - 1
    elif kind == 'headroom':
        now = previous['forward_expires_at'] - 1799
    elif kind == 'float':
        now = float(now)
    else:
        previous['forward_expires_at'] += 1
    with pytest.raises(successor.Rejected):
        generation(retained, previous=previous, created=now)


@pytest.mark.parametrize('change', ['old_sha', 'foreign_sha', 'operation', 'expiry', 'uid', 'gid', 'mode',
                                   'receipt', 'runtime', 'missing_receipt', 'unknown', 'conflict'])
def test_actual_retained_trust_refusals(retained, change):
    trust = copy.deepcopy(retained['trust'])
    if change == 'old_sha':
        trust['plan_sha256'] = 'bd039451f08384558f7e11950f6ee1a30e87b8516063ac7c335aa64e331c6eaa'
    elif change == 'foreign_sha':
        trust['plan_sha256'] = 'a' * 64
    elif change == 'operation':
        trust['operation'] = 'foreign-generation-operation'
    elif change == 'expiry':
        trust['expires_at'] += 1
    elif change in ('uid', 'gid'):
        trust[change] += 1
    elif change == 'mode':
        trust['files']['plan.json']['mode'] = 0o666
    elif change in ('receipt', 'runtime'):
        name = 'receipts/forward.json' if change == 'receipt' else 'owner-package/continuity_transport.py'
        trust['files'][name]['sha256'] = 'a' * 64
    elif change == 'missing_receipt':
        del trust['files']['receipts/grants-NL1.json']
    elif change == 'unknown':
        del trust['files']['journal/forward.intent.json']
    elif change == 'conflict':
        trust['conflicting_operations'] = ['unsettled-operation']
    with pytest.raises(successor.Rejected):
        successor.load_predecessor(retained['root'], retained['tools'], trust, retained['now'])


@pytest.mark.parametrize('category', ['ports', 'units', 'sockets', 'directories'])
def test_occupied_resources_refused(retained, category):
    proposed = generation(retained)
    occupied = {category: list(successor.resources(proposed)[category])}
    with pytest.raises(successor.Rejected, match='RESOURCE_CONFLICT_' + category.upper()):
        generation(retained, occupied=occupied)


def test_predecessor_and_grandparent_resources_preserved(retained):
    with pytest.raises(successor.Rejected, match='RESOURCE_CONFLICT_PORTS'):
        generation(retained, ports=retained['previous']['ports'])
    with pytest.raises(successor.Rejected, match='RESOURCE_CONFLICT'):
        generation(retained, operation=retained['previous']['operation'])
    first = generation(retained)
    with pytest.raises(successor.Rejected, match='RESOURCE_CONFLICT_PORTS'):
        generation(retained, previous=first, ports=retained['previous']['ports'],
                   operation='preview-owner-week-third-generation', created=retained['now'] + 1)


@pytest.mark.parametrize('outcome', ['UNKNOWN', 'IN_PROGRESS', 'FAILED', ''])
def test_cleanup_never_replays_unknown(retained, outcome):
    proposed = generation(retained)
    with pytest.raises(successor.Rejected, match='UNKNOWN_NO_REPLAY'):
        successor.cleanup_scope(proposed, proposed['operation'], outcome)


def test_cleanup_is_generation_owned_and_not_executable(retained):
    proposed = generation(retained)
    assert not proposed['cleanup']['executable']
    selected = successor.cleanup_scope(proposed, proposed['operation'], 'VERIFIED_TERMINAL')
    for category, values in selected.items():
        assert not set(values) & successor.resources(retained['previous'])[category]
    with pytest.raises(successor.Rejected, match='CLEANUP_SCOPE'):
        successor.cleanup_scope(proposed, retained['previous']['operation'], 'VERIFIED_TERMINAL')
    proposed['cleanup']['resources']['sockets'].append(next(iter(successor.resources(retained['previous'])['sockets'])))
    with pytest.raises(successor.Rejected, match='CLEANUP_BINDING'):
        successor.cleanup_scope(proposed, proposed['operation'], 'VERIFIED_TERMINAL')


def agent_proof(proposed):
    return dict(identity=proposed['login_launcher']['public_identity'], key_count=1,
                signature_valid=True, owned_socket_stable=True)


@pytest.mark.parametrize('state', ['active', 'stopped', 'failed', 'inactive', 'not-found'])
def test_login_is_generation_bound_and_preserves_loaded_owner(retained, state):
    proposed = generation(retained)
    decision = successor.login_decision(proposed, retained['now'], state, agent_proof(proposed))
    assert decision == ('PREPARED_START_INTENT_ONLY' if state == 'not-found' else 'PRESERVE_EXISTING_UNIT')
    assert not proposed['login_launcher']['install_allowed']


@pytest.mark.parametrize('change', ['identity', 'signature_valid', 'owned_socket_stable', 'key_count', 'expiry', 'binding'])
def test_login_proof_and_deadline_refusals(retained, change):
    proposed = generation(retained)
    proof = agent_proof(proposed)
    now = retained['now']
    if change == 'expiry':
        now = proposed['forward_expires_at']
    elif change == 'binding':
        proposed['login_launcher']['unit'] = retained['previous']['paths']['owner_unit']
    else:
        proof[change] = None
    with pytest.raises(successor.Rejected):
        successor.login_decision(proposed, now, 'not-found', proof)


def test_runtime_and_nested_carrier_substitution_refused(retained):
    previous = copy.deepcopy(retained['previous'])
    previous['runtime']['source_b64'] = base64.b64encode(b'changed').decode()
    with pytest.raises(successor.Rejected, match='RUNTIME_HASH'):
        generation(retained, previous=previous)
    previous = copy.deepcopy(retained['previous'])
    path = previous['carriers']['roots']['root'] + '/route.json'
    entry = previous['carriers']['files'][path]
    config = json.loads(base64.b64decode(entry['bytes_b64']))
    config['proxy']['sha256'] = 'a' * 64
    raw = successor.canonical(config)
    entry.update(bytes_b64=base64.b64encode(raw).decode(), sha256=successor.digest(raw))
    with pytest.raises(successor.Rejected, match='CARRIER_REFERENCE_HASH'):
        generation(retained, previous=previous)


def test_self_consistent_unapproved_helper_is_not_trusted(retained):
    previous = copy.deepcopy(retained['previous'])
    path = previous['carriers']['roots']['root'] + '/owner_control_ssh.py'
    entry = previous['carriers']['files'][path]
    raw = base64.b64decode(entry['bytes_b64']) + b'\nUNAPPROVED = True\n'
    entry.update(bytes_b64=base64.b64encode(raw).decode(), sha256=successor.digest(raw))
    with pytest.raises(successor.Rejected, match='APPROVED_HELPER_HASHES'):
        generation(retained, previous=previous)


@pytest.mark.parametrize('name', ['owner-package/continuity_transport.py', 'receipts/forward.json'])
def test_changed_real_saved_bytes_are_rejected_without_touching_original(retained, tmp_path, name):
    trust = copy.deepcopy(retained['trust'])
    copy_root = tmp_path / 'predecessor'
    copy_root.mkdir(mode=0o700)
    trust['root'] = str(copy_root)
    for relative, expected in trust['files'].items():
        destination = copy_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((retained['root'] / relative).read_bytes())
        destination.chmod(expected['mode'])
    changed = copy_root / name
    changed.chmod(0o600)
    changed.write_bytes(changed.read_bytes() + b'\nchanged\n')
    changed.chmod(trust['files'][name]['mode'])
    with pytest.raises(successor.Rejected, match='FILE_HASH'):
        successor.load_predecessor(copy_root, retained['tools'], trust, retained['now'])


@pytest.mark.parametrize('event', ['subprocess.Popen', 'socket.connect', 'socket.__new__', 'os.system',
                                  'os.exec', 'os.posix_spawn', 'os.fork', 'os.forkpty'])
def test_offline_audit_hook_rejects_external_effects(event):
    with pytest.raises(successor.Rejected, match='OFFLINE_EXTERNAL_EFFECT'):
        successor.no_external_effects(event, ())


def test_read_bound_rejects_symlink_and_metadata(tmp_path):
    path = tmp_path / 'input'
    path.write_bytes(b'input')
    path.chmod(0o600)
    expected = successor.binding(path)
    link = tmp_path / 'link'
    link.symlink_to(path)
    with pytest.raises(successor.Rejected, match='SYMLINK_PATH'):
        successor.read_bound(link, expected)
    path.chmod(0o644)
    with pytest.raises(successor.Rejected, match='FILE_METADATA'):
        successor.read_bound(path, expected)


def test_cli_cannot_form_production_plan_or_overwrite_output(retained, tmp_path):
    contract = tmp_path / 'trust.json'
    contract.write_bytes(successor.canonical(retained['trust']))
    contract.chmod(0o600)
    output = tmp_path / 'result.json'
    command = [sys.executable, '-B', str(Path(successor.__file__)), '--offline-check',
               '--predecessor', str(retained['root']), '--legacy-tools', retained['tools'],
               '--trust', str(contract), '--trust-sha256', successor.digest(contract.read_bytes()),
               '--output', str(output), '--nl1-port', '50212', '--nl2-port', '50196']
    completed = subprocess.run(command, capture_output=True, timeout=30)
    if time.time() >= retained['previous']['forward_expires_at']:
        assert completed.returncode != 0 and b'PREDECESSOR_EXPIRED_OR_FUTURE' in completed.stderr
        assert not output.exists()
        return
    assert completed.returncode == 0, completed.stderr.decode()
    value = json.loads(output.read_bytes())
    assert value['result'] == 'OFFLINE_PREPARATION_PASS'
    assert all(item['schema'] == successor.SCHEMA and item['simulation_only'] and
               not item['production_apply_allowed'] for item in value['generations'])
    before = output.read_bytes()
    refused = subprocess.run(command, capture_output=True, timeout=30)
    assert refused.returncode != 0 and b'OUTPUT_EXISTS_OR_SYMLINK' in refused.stderr
    assert output.read_bytes() == before


def test_real_component_payloads_and_login_agent_contract(retained):
    proposed = generation(retained)
    assert proposed['components_sha256'] == successor.digest(successor.canonical(proposed['components']))
    assert len(proposed['components']) == 21
    for entry in proposed['components'].values():
        raw = base64.b64decode(entry['bytes_b64'], validate=True)
        assert successor.digest(raw) == entry['sha256']
        if entry['path'].endswith('.py'):
            compile(raw, 'offline-component', 'exec')
    agent = base64.b64decode(proposed['agent_module_b64'])
    assert b"'/usr/bin/ssh-add', '-T'" in agent
    assert b"'/usr/bin/ssh-add', '-L'" in agent
    assert b'metadata.st_uid, metadata.st_dev, metadata.st_ino' in agent
    for node, port in proposed['ports'].items():
        path = 'RU:/run/systemd/system/' + proposed['paths']['proxy_units'][node]
        unit = base64.b64decode(proposed['components'][path]['bytes_b64'])
        assert ('127.0.0.1:' + str(port)).encode() in unit
        assert b'ProtectSystem=strict' in unit and b'NoNewPrivileges=yes' in unit


@pytest.mark.parametrize('remaining', [0, 1799])
def test_real_predecessor_expiry_and_headroom_refused(retained, remaining):
    with pytest.raises(successor.Rejected):
        successor.load_predecessor(retained['root'], retained['tools'], retained['trust'],
                                   retained['previous']['forward_expires_at'] - remaining)
