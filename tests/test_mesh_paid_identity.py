import base64
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from test_mesh_closure_schedule import fixture_functions
from test_paid_beta import registry

SOURCE = Path(__file__).resolve().parents[1]
FIXTURES = SOURCE/'tests/fixtures/mesh_host_rpc'


def test_seed_paid_uses_existing_identity_and_business_event(registry):
    access, device, support = registry
    original = (device.public_identity, device.wireguard_public_key, device.reference)
    fixture = fixture_functions(FIXTURES/'capture_inputs.py', ('seed_paid',), {})
    bindings = fixture.seed_paid(access, device, 1800000000)
    assert bindings['device'] == device.reference and bindings['public_key'] == device.wireguard_public_key
    with access.db() as database:
        assert database.execute('SELECT count(*) FROM devices').fetchone()[0] == 1
        assert database.execute('SELECT count(*) FROM paid_beta_events').fetchone()[0] == 1
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, 'status')
    access.complete(device.prove_transport_key(challenge['challenge']), 'status')
    assert original == (device.public_identity, device.wireguard_public_key, device.reference)


def test_paid_enrollment_preserves_client_key_files_and_api_proof(tmp_path):
    from control.friends.access import Access
    from device_identity.device import load_or_create
    access = Access(tmp_path/'access.db', clock=lambda: 1800000000)
    access.initialize()
    client = tmp_path/'existing-client'
    device = load_or_create(client)
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, 'activate', access.invite())
    access.complete(device.prove_transport_key(challenge['challenge']), 'activate')
    before = {name: hashlib.sha256((client/name).read_bytes()).hexdigest()
              for name in ('reticulum.key', 'wireguard.key')}
    fixture = fixture_functions(FIXTURES/'capture_inputs.py', ('seed_paid',), {})
    fixture.seed_paid(access, device, 1800000000)
    restored = load_or_create(client)
    assert restored.reference == device.reference and restored.wireguard_public_key == device.wireguard_public_key
    challenge = access.challenge(restored.public_identity, restored.wireguard_public_key, 'status')
    access.complete(restored.prove_transport_key(challenge['challenge']), 'status')
    assert before == {name: hashlib.sha256((client/name).read_bytes()).hexdigest() for name in before}


@pytest.mark.parametrize('rebooted,wall,mono,evidence,error', [
    (False, 100, 10, True, None), (True, 100, 10, True, None),
    (True, 121, 10, True, 'REBOOT_LEASE_EXPIRED_INCONCLUSIVE'),
    (False, 100, 121, True, 'PREBOOT_LEASE_EXPIRED'),
    (True, 100, 10, False, 'PREBOOT_LIVE_LEASE_EVIDENCE_REQUIRED')])
def test_physical_reboot_requires_positive_unexpired_identity_evidence(rebooted, wall, mono, evidence, error):
    identity = dict(device='a'*32, public_key='fixture-public', tcp_id='fixture-tcp')
    cached = dict(decision=dict(identity, cohort=True, allowed=True, identity_allowed=True, valid_until=120),
                  boot='original', deadline=120, prepared=None)
    fixture = fixture_functions(FIXTURES/'closure_agent.py', ('check_lease',),
        dict(time=SimpleNamespace(time=lambda: wall, monotonic=lambda: mono)))
    arguments = ({identity['device']: cached}, identity, 'original', rebooted, cached if evidence else None)
    if error:
        with pytest.raises(AssertionError, match=error):
            fixture.check_lease(*arguments)
    else:
        assert fixture.check_lease(*arguments) == cached
    with pytest.raises(AssertionError, match='IDENTITY_MISMATCH'):
        fixture.check_lease({identity['device']: cached}, dict(identity, tcp_id='foreign'), 'original', False)


def test_reboot_evidence_ignores_only_mutable_application_observation():
    identity = dict(device='a'*32, public_key='fixture-public', tcp_id='fixture-tcp')
    cached = dict(decision=dict(identity, cohort=True, allowed=True, identity_allowed=True, valid_until=120),
        boot='original', deadline=120, prepared=None, applied=dict(reason='lease-valid'))
    fixture = fixture_functions(FIXTURES/'closure_agent.py', ('check_lease',),
        dict(time=SimpleNamespace(time=lambda: 100, monotonic=lambda: 10)))
    records = {identity['device']: cached}
    evidence = fixture.check_lease(records, identity, 'original', False)
    cached['applied'] = dict(reason='lease-expired')
    assert fixture.check_lease(records, identity, 'original', True, evidence) == evidence


def test_expected_transports_are_derived_only_from_canonical_public_fixture(registry):
    access, device, _ = registry
    fixture = fixture_functions(FIXTURES/'capture_inputs.py', ('seed_paid',), {})
    identity = fixture.seed_paid(access, device, 1800000000)
    proof = fixture_functions(FIXTURES/'closure_agent.py', ('expected_transports',), {})
    expected = proof.expected_transports(identity)
    assert expected['awg'] == {device.wireguard_public_key: '10.254.90.2/32'}
    assert expected['xray'][device.reference+'@family.test']['account']['id'] == identity['tcp_id']


def test_legacy_fixture_bindings_still_supported():
    fixture = fixture_functions(FIXTURES/'closure_agent.py', ('identity_bindings',),
        dict(Path=lambda path: SimpleNamespace(is_file=lambda: False), base64=base64))
    assert fixture.identity_bindings() == dict(device='1'*32,
        public_key=base64.b64encode(bytes(range(1, 33))).decode(), tcp_id='11111111-1111-4111-8111-111111111111')


def test_pinned_three_node_identity_continuity(tmp_path):
    inputs = os.environ.get('FC_PAID_CONTINUITY_INPUTS')
    normal = os.environ.get('FC_NORMAL_API_ARCHIVE')
    if not inputs or not normal:
        pytest.skip('explicit retained pinned inputs required; no downloads or VM')
    inputs, normal = Path(inputs), Path(normal)
    from scripts.mesh_whole_state import RECEIVERS
    pins = {inputs/'paid-reconcile.pyz': 'ff4601aa3bb0990b4f8566aadde1fd6b12120bffbd912b4b901e2d77a114d6aa',
            normal: '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'}
    for role in ('RU', 'NL1', 'NL2'):
        pins[inputs/role/'gateway.py'], pins[inputs/role/'paid-transport.pyz'] = RECEIVERS[role]
    for path, checksum in pins.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum
    retained = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in
        [*pins, inputs/'access.db', *(inputs/role/'released-payload.json' for role in ('RU', 'NL1', 'NL2'))]}
    def run(action, *extra):
        result = subprocess.run([sys.executable, '-I', '-B', str(FIXTURES/'paid_identity_case.py'),
            action, str(inputs), str(tmp_path), *map(str, extra)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()
    assert run('prepare', SOURCE, normal) == 'PINNED_ENROLLMENT_ONE_DEVICE_IDENTITY_PRESERVED'
    delivered = hashlib.sha256((tmp_path/'delivered.db').read_bytes()).hexdigest()
    assert run('snapshots', SOURCE) == 'PINNED_READ_ONLY_SNAPSHOTS'
    assert hashlib.sha256((tmp_path/'delivered.db').read_bytes()).hexdigest() == delivered
    for role in ('RU', 'NL1', 'NL2'):
        assert run(role) == role+' ORIGINAL_FAIL_1_TO_2 FIXED_PASS_1_TO_1 PEERS_1_TO_1 IDENTITY_RENEWAL_EXPIRY_BOOT_PASS'
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == checksum for path, checksum in retained.items())
