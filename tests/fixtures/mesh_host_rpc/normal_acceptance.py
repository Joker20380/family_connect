"""Bounded observations of actual isolated scheduled work and cross-host HTTPS."""
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import time

SOURCE = Path('/opt/fc-rpc-source')
ROOT = Path('/var/lib/fc-physical-closure')
RUNTIME = ROOT/'normal-runtime'
sys.path.insert(0, str(SOURCE))
from scripts.mesh_http_retirement import read, require, save


def document(path):
    return json.loads(read(path))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def completed(state, operation):
    require(re.fullmatch('scheduled-[0-9]+-[a-f0-9]{16}', operation) is not None, 'CHECK_SCHEDULED_ID')
    record = document(state/'completed.json')[operation]
    require(record['result'] == 'CLEANED' and not (state/'owner.json').exists(), 'CHECK_CLEANUP')
    archive = state/'archive'/operation
    manifest = document(archive/'archive-manifest.json')
    canonical = json.dumps(manifest, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    require(digest(canonical) == record['manifest_sha256'], 'CHECK_ARCHIVE_MANIFEST')
    for name, checksum in manifest.items():
        require(re.fullmatch('[A-Za-z0-9_.-]+', name) is not None and name not in ('.', '..'), 'CHECK_ARCHIVE_PATH')
        require(digest(read(archive/name)) == checksum, 'CHECK_ARCHIVE_MEMBER')
    return dict(result='CLEANED', operation_id=operation, manifest_sha256=record['manifest_sha256'], owner_present=False)


def timer_invocation(intent):
    unit = 'fc-mesh-successor-physical-coordinator.service'
    timer = 'fc-mesh-successor-physical-coordinator.timer'
    fields = ('InvocationID', 'TriggeredBy', 'Result', 'ExecMainStatus', 'ActiveState',
              'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')
    observed = subprocess.check_output(['/usr/bin/systemctl', 'show', unit,
        *['--property='+name for name in fields]], timeout=5).decode()
    properties = dict(line.split('=', 1) for line in observed.splitlines())
    require(properties['InvocationID'] == intent['process']['invocation_id'] and
            properties['TriggeredBy'] == timer, 'CHECK_TIMER_INVOCATION')
    if properties['ActiveState'] in ('active', 'activating', 'deactivating'):
        return None
    require(properties['ActiveState'] == 'inactive' and properties['Result'] == 'success' and
            properties['ExecMainStatus'] == '0', 'CHECK_TIMER_COMPLETED')
    observed = subprocess.check_output(['/usr/bin/systemctl', 'show', timer,
        '--property=Triggers', '--property=LastTriggerUSecMonotonic'], timeout=5).decode()
    schedule = dict(line.split('=', 1) for line in observed.splitlines())
    escaped = ''.join(chr(value) if chr(value).isascii() and chr(value).isalnum() else '_'+format(value, '02x')
                      for value in timer.encode())
    clock = subprocess.check_output(['/usr/bin/busctl', '--system', 'get-property', 'org.freedesktop.systemd1',
        '/org/freedesktop/systemd1/unit/'+escaped, 'org.freedesktop.systemd1.Timer',
        'LastTriggerUSecMonotonic'], timeout=5).decode().split()
    require(len(clock) == 2 and clock[0] == 't' and clock[1].isdigit(), 'CHECK_TIMER_CLOCK')
    trigger = int(clock[1])
    started = int(properties['ExecMainStartTimestampMonotonic'])
    exited = int(properties['ExecMainExitTimestampMonotonic'])
    require(schedule['Triggers'] == unit and 0 < trigger <= started <= trigger+10_000_000 and
            exited >= started, 'CHECK_ACTUAL_TIMER_TRIGGER')
    return dict(timer=timer, invocation_id=properties['InvocationID'], trigger_monotonic_us=trigger,
                started_monotonic_us=started, exited_monotonic_us=exited)


def scheduled():
    require(Path('/etc/fc-fixture-role').read_text().strip() == 'NL1', 'CHECK_AUTHORITY_HOST')
    active = document(RUNTIME/'activation.json')
    master = document(ROOT/'canonical/plan.json')
    deadline = min(time.time()+120, master['expires_at'])
    folder = RUNTIME/'records/cycles'
    while time.time() < deadline:
        entries = [] if not folder.exists() else sorted(folder.iterdir())
        require(len(entries) <= 10, 'CHECK_BOUNDED_ISOLATED_CYCLES')
        for entry in entries:
            intent_raw = read(entry/'intent.json')
            intent = json.loads(intent_raw)
            require(intent['operation_id'] == entry.name and intent['transfer_operation'] == master['operation'] and
                    intent['admission_sha256'] == active['admission_sha256'] and intent['process']['invocation_id'],
                    'CHECK_SCHEDULED_BINDING')
            if not (entry/'result.json').exists():
                continue
            terminal = document(entry/'result.json')
            require(terminal['intent_sha256'] == digest(intent_raw), 'CHECK_CYCLE_RESULT')
            value = terminal['value']
            require(value['result'] in ('NOOP', 'COMMITTED'), 'CHECK_CYCLE_UNSETTLED')
            if value['result'] != 'COMMITTED':
                continue
            require(value['operation_id'] == entry.name, 'CHECK_COMMIT_OPERATION')
            settlement = value['history_settlement']
            require(settlement['operation_id'] == entry.name and set(settlement['cleaned']) == {'RU', 'NL', 'NL2'},
                    'CHECK_ALL_CLEANUP_RECEIPTS')
            require(all(receipt['result'] == 'CLEANED' and receipt['operation_id'] == entry.name
                        for receipt in settlement['cleaned'].values()), 'CHECK_CLEANUP_RECEIPT')
            settings = document(RUNTIME/'config/coordinator.json')
            raw = read(Path(settings['coordinator_state'])/'transaction.json')
            transaction = json.loads(raw)
            require(digest(raw) == value['transaction_sha256'] and transaction['operation_id'] == entry.name and
                    transaction['state'] == 'COMMITTED' and transaction['commit_decided'] is True, 'CHECK_COMMIT_READBACK')
            node = document(RUNTIME/'config/node.json')
            triggered = timer_invocation(intent)
            if triggered is None:
                continue
            outcome = dict(result='ACTUAL_PHYSICAL_SCHEDULED_COMMITTED', operation_id=entry.name,
                invocation_id=intent['process']['invocation_id'], local=completed(Path(node['state']), entry.name),
                transaction_sha256=digest(raw), timer=triggered['timer'], trigger_evidence=triggered,
                owner_used=False, manual_renewal=False)
            save(ROOT/'natural-renewal-acceptance.json', outcome)
            return outcome
        time.sleep(2)
    raise ValueError('CHECK_NATURAL_SCHEDULED_RENEWAL_NOT_OBSERVED')


def gateway(operation):
    require(Path('/etc/fc-fixture-role').read_text().strip() in ('NL1', 'NL2'), 'CHECK_GATEWAY_HOST')
    node = document(ROOT/'gateway-runtime/control/node.json')
    result = completed(Path(node['state']), operation)
    locator = document(Path(node['profile_locator']))
    profile = json.loads(Path(locator['profile']).read_bytes())
    from cryptography import x509
    leaf = x509.load_pem_x509_certificate(profile['certificate'].encode())
    crl = x509.load_pem_x509_crl(profile['revocations'].encode())
    authority = x509.load_pem_x509_certificate(profile['authority'].encode())
    leaf.verify_directly_issued_by(authority)
    require(crl.is_signature_valid(authority.public_key()), 'CHECK_GATEWAY_CRL_SIGNATURE')
    now = time.time()
    require(leaf.not_valid_before_utc.timestamp() <= now < leaf.not_valid_after_utc.timestamp() and
            crl.last_update_utc.timestamp() <= now < crl.next_update_utc.timestamp(), 'CHECK_GATEWAY_VALIDITY')
    result.update(crl_sha256=digest(profile['revocations'].encode()), floor=profile['minimum_crl'],
        leaf_expires_at=leaf.not_valid_after_utc.timestamp(), crl_expires_at=crl.next_update_utc.timestamp())
    return result


def api_material():
    require(Path('/etc/fc-fixture-role').read_text().strip() == 'NL1', 'CHECK_AUTHORITY_HOST')
    return dict(certificate=(ROOT/'normal-inputs/tls/fullchain.pem').read_text(), origin='10.87.0.1', port=8443)


def existing_identity(material):
    require(Path('/etc/fc-fixture-role').read_text().strip() == 'RU' and material['origin'] == '10.87.0.1' and
            material['port'] == 8443, 'CHECK_CLIENT_HOST')
    archive = Path('/opt/fc-native-input/normal-api.pyz')
    sys.path.insert(0, str(archive))
    from device_identity.device import load_or_create
    require(str(archive) in sys.modules['device_identity.device'].__file__, 'CHECK_NO_REPO_IDENTITY_FALLBACK')
    identity_root = ROOT/'existing-client'
    before = {path.name: digest(path.read_bytes()) for path in identity_root.iterdir() if path.is_file()}
    require({'reticulum.key', 'wireguard.key'} <= set(before), 'CHECK_EXISTING_KEYS_REQUIRED')
    device = load_or_create(identity_root)
    business = document(ROOT/'normal-business.json')
    require(device.reference == business['device'], 'CHECK_IDENTITY_CHANGED')
    context = ssl.create_default_context(cadata=material['certificate'])
    def request(route, payload):
        connection = http.client.HTTPSConnection(material['origin'], material['port'], context=context, timeout=10)
        try:
            connection.request('POST', route, body=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
            response = connection.getresponse()
            raw = response.read(1024*1024+1)
            require(response.status == 200 and len(raw) <= 1024*1024, 'CHECK_HTTPS_RESPONSE:'+str(response.status))
            return json.loads(raw)
        finally:
            connection.close()
    challenge = request('/friends/restricted-readiness/challenge',
        dict(public_identity=device.public_identity, wireguard_public_key=device.wireguard_public_key))
    value = request('/friends/restricted-readiness', device.prove_transport_key(challenge['challenge']))
    from control.friends.restricted import delegation, directory
    from cryptography import x509
    anchor = base64.b64decode((ROOT/'source-authority/anchor.pub').read_bytes().strip(), validate=True)
    trust, authority = delegation(value['issuer'], anchor, int(time.time()))
    leaf = x509.load_pem_x509_certificate(value['certificate'].encode())
    leaf.verify_directly_issued_by(authority)
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from cryptography.x509.oid import NameOID
    require(leaf.subject.get_attributes_for_oid(NameOID.SERIAL_NUMBER)[0].value == device.reference and
            leaf.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw) == base64.b64decode(device.public_identity)[32:] and
            leaf.not_valid_before_utc.timestamp() <= time.time() < leaf.not_valid_after_utc.timestamp(), 'CHECK_LEAF_IDENTITY')
    crl = x509.load_pem_x509_crl(value['revocations'].encode())
    require(value['device'] == device.reference and crl.is_signature_valid(authority.public_key()) and
            crl.get_revoked_certificate_by_serial_number(leaf.serial_number) is None, 'CHECK_FRESH_IDENTITY_CREDENTIALS')
    directory(json.dumps(value['directory']).encode(), trust['family'], trust['gateway'], int(time.time()))
    after = {path.name: digest(path.read_bytes()) for path in identity_root.iterdir() if path.is_file()}
    require(before == after, 'CHECK_EXISTING_KEYS_CHANGED')
    return dict(result='EXISTING_IDENTITY_CROSS_HOST_HTTPS_PASS', tls_verification=True, identity_preserved=True,
        device=device.reference, revision=value['revision'], crl_sha256=digest(value['revocations'].encode()))


if __name__ == '__main__':
    os.umask(0o077)
    require(os.geteuid() == 0 and Path('/etc/hostname').read_text().startswith('fc-physical-'), 'CHECK_ISOLATED_HOST')
    action = sys.argv[1]
    value = scheduled() if action == 'scheduled' else gateway(sys.argv[2]) if action == 'gateway' else (
        api_material() if action == 'api-material' else existing_identity(json.load(sys.stdin)))
    print(json.dumps(value, sort_keys=True))
