"""Real isolated authority/readiness materials; private exports stay in the fixture."""
import base64
import hashlib
import json
from pathlib import Path
import time

from scripts.mesh_http_retirement import save


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def seed(root, restricted, access, device, handoff):
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    from control.friends.restricted import DOMAIN, PROTOCOL, RestrictedReadiness, iso, utc
    from device_identity.device import DeviceIdentity
    assert Path('/etc/fc-fixture-role').read_text().strip() == 'RU'
    assert not (restricted/'issuer.key').exists() and not (root/'normal-crypto').exists()
    crypto = root/'normal-crypto'
    crypto.mkdir(mode=0o700)
    now = int(time.time())
    family = 'a'*32
    signer, anchor = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'isolated-physical-successor')])
    issuer = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(signer.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(utc(now-12005))
        .not_valid_after(utc(now-12005+90*86400)).add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
        .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(signer.public_key()), False).sign(signer, None))
    crl = (x509.CertificateRevocationListBuilder().issuer_name(name).last_update(utc(now-12001))
        .next_update(utc(now+2399)).add_extension(x509.CRLNumber(1), False).sign(signer, None))
    authority = issuer.public_bytes(Encoding.PEM).decode()
    def private(key):
        return key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    (restricted/'issuer.key').write_bytes(private(signer))
    (restricted/'anchor.pub').write_bytes(base64.b64encode(anchor.public_key().public_bytes_raw())+b'\n')
    (restricted/'revocations.pem').write_bytes(crl.public_bytes(Encoding.PEM))
    (restricted/'renewal-state').mkdir(mode=0o700)
    (restricted/'coordinator-state').mkdir(mode=0o700)
    save(restricted/'admission.json', dict(version=2, eligibility='all_activated'))
    gateways, envelopes = {}, {}
    for role, slot in (('NL1', 'nl-amsterdam-1'), ('NL2', 'nl-amsterdam-2')):
        identity = DeviceIdentity.generate()
        key = Ed25519PrivateKey.from_private_bytes(identity._identity.get_private_key()[32:])
        subject = x509.Name([x509.NameAttribute(NameOID.SERIAL_NUMBER, identity.reference)]+
            [x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, claim) for claim in
             ('protocol='+PROTOCOL, 'family='+family, 'role=gateway', 'revision=1')])
        leaf = (x509.CertificateBuilder().subject_name(subject).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(utc(now-12005)).not_valid_after(utc(now+2395))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), False)
            .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(
                'urn:family-connect:identity:'+base64.b64decode(identity.public_identity).hex())]), False).sign(signer, None))
        trust = dict(version=1, sequence=1, family=family, gateway=identity.reference, authority=authority,
            minimum_revision=1, issued_at=now-12005, expires_at=now-12005+90*86400)
        payload = canonical(trust)
        envelope = dict(payload=base64.b64encode(payload).decode(),
            signature=base64.b64encode(anchor.sign(DOMAIN+payload)).decode())
        material = dict(authority=authority, certificate=leaf.public_bytes(Encoding.PEM).decode(),
            private_key=private(key).decode(), revocations=crl.public_bytes(Encoding.PEM).decode(),
            family=family, gateway=identity.reference, minimum_revision=1, minimum_crl=1)
        save(crypto/(role+'-gateway.json'), material)
        directory = restricted if role == 'NL1' else restricted/'gateways'/slot
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        save(directory/'issuer.json', envelope)
        save(directory/'directory.json', dict(version=1, family=family, issued_at=iso(now-1),
            expires_at=iso(now+3599), seeds=[dict(transport='telemost-webrtc',
            join_url='https://telemost.yandex.ru/j/isolated-physical-'+role.lower(), gateway=identity.reference)]))
        gateways['NL' if role == 'NL1' else role] = identity.reference
        envelopes[role] = envelope
    service = RestrictedReadiness(access, manifest=envelopes['NL1'], anchor=anchor.public_key().public_bytes_raw(),
        signing_key=signer, seed_source=lambda: (restricted/'directory.json').read_bytes(),
        crl_source=lambda: (restricted/'revocations.pem').read_bytes(), delivery_lifetime=14400)
    service.all_activated = True
    challenge = service.challenge(device.public_identity, device.wireguard_public_key)
    response = service.fetch(device.prove_transport_key(challenge['challenge']))
    with access.db() as database:
        handoff.prepare(database, 'fixture-retained-handoff', device.reference, family, gateways['NL'], now+2401, now)
        handoff.record_floor(database, response, device.reference, family, gateways['NL'],
            'fixture-retained-handoff', 1, 'fixture-retained-fetch')
        database.execute("UPDATE restricted_owner_handoff_operations SET phase='CLEANED',captured=1 WHERE operation=?",
            ('fixture-retained-handoff',))
    save(root/'normal-business.json', dict(gateway_ids=gateways, device=device.reference,
        anchor_sha256=hashlib.sha256(anchor.public_key().public_bytes_raw()).hexdigest(),
        validity_policy='same-four-hour-material-lifetime-as-accepted-isolated1259',
        wall_clock_modified=False, production_materials=False))


def export_gateway(role):
    assert role in ('NL1', 'NL2') and Path('/etc/fc-fixture-role').read_text().strip() == 'RU'
    root = Path('/var/lib/fc-physical-closure')
    return dict(role=role, profile=json.loads((root/'normal-crypto'/(role+'-gateway.json')).read_bytes()),
        anchor=(root/'source-authority/anchor.pub').read_text(),
        business=json.loads((root/'normal-business.json').read_bytes()))
