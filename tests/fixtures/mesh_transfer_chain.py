"""Build and execute an isolated native transfer; never synthesize closure proofs."""
import argparse
import ast
import base64
import copy
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
import zipfile

REPO = Path(__file__).resolve().parents[2]
ROOT = Path('/var/lib/fc-mesh-chain')
NATIVE = Path('/var/lib/fc-mesh-transfer-native')
ACCESS = Path('/opt/apps/family_connect/friends-access')
RESTRICTED = Path('/opt/apps/family_connect/friends-restricted')
API_SHA256 = '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'
PYTHON_SHA256 = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
BUSINESS_PYTHON = ACCESS / 'venv/bin/python'
PAID_TERMINAL_SOURCE = REPO / 'tests/fixtures/mesh_transfer_paid_terminal.py'
CONFIG_RESUME_ABSENT = (
    'late-inputs-intent.json', 'late-inputs-terminal.json', 'retirement/late-inputs.json',
    'retirement/build-intent.json', 'retirement/build.json', 'retirement/chat-sender-unknown.json',
    'manifest.json', 'build-intent.json', 'runtime-plan.json', 'delivery-plan.json', 'delivery',
    'operation-plan.json', 'capture-template.json', 'capture-plan.json', 'captured', 'delivered',
    'runtime', 'target', 'operation', 'runtime-stage-intent.json', 'runtime-staged.json',
    'built.json', 'build-config-resume-intent.json')
TAIL_RESUME_ABSENT = tuple(name for name in CONFIG_RESUME_ABSENT if name != 'build-config-resume-intent.json') + (
    'build-tail-resume-intent.json',)
NONCOHORT_MODULES = {
    'RU': '1800894a8e561b0eb77759931e6813e8c7ad4c9e2ead1b24c7c2b7ba15e8bee3',
    'NL1': '334bf6a133b389d2ada5809aee67fc766d0efa429a32b6c0007cade584ad6e90',
    'NL2': '334bf6a133b389d2ada5809aee67fc766d0efa429a32b6c0007cade584ad6e90'}
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pin(path):
    return dict(path=str(path), sha256=sha(path))


def load(path):
    return json.loads(Path(path).read_bytes())


def write(path, value, mode=0o600):
    path = Path(path)
    raw = value if isinstance(value, bytes) else canonical(value)
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, 'wb') as stream:
        os.fchmod(stream.fileno(), mode)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return pin(path)


def directory(path, mode=0o700):
    path = Path(path)
    path.mkdir(parents=True, mode=mode, exist_ok=True)
    require(not path.is_symlink() and path.stat().st_uid == 0 and
            stat.S_IMODE(path.stat().st_mode) == mode, 'FIXTURE_DIRECTORY_BINDING:' + str(path))
    return path


def command(arguments, timeout=120):
    result = subprocess.run([str(value) for value in arguments], capture_output=True, timeout=timeout, check=False)
    require(result.returncode == 0, 'FIXTURE_COMMAND_FAILED:' + str(arguments[0]) + ':' +
            result.stderr.decode(errors='replace')[-2000:])
    return result.stdout


def guard(root):
    require(os.geteuid() == 0 and root == ROOT and REPO != Path('/source') and
            REPO.stat().st_uid == 0, 'FIXTURE_REQUIRES_ROOT_OWNED_CANDIDATE')
    substrate = load(NATIVE / 'substrate.json')
    require(substrate['closure'] == 'NOT_ATTESTED' and set(substrate['nodes']) == {'RU', 'NL1', 'NL2'},
            'FIXTURE_NATIVE_SUBSTRATE_REQUIRED')
    require({role: value['address'] for role, value in substrate['nodes'].items()} ==
            dict(RU='10.254.93.11', NL1='10.254.93.12', NL2='10.254.93.13'), 'FIXTURE_NETWORK_SCOPE')
    require(sha('/usr/bin/python3.14') == PYTHON_SHA256, 'FIXTURE_INSTALLED_PYTHON')
    return substrate


def verified_copy(source, destination, expected):
    require(sha(source) == expected, 'FIXTURE_INPUT_PIN:' + str(source))
    raw = Path(source).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, 'FIXTURE_INPUT_CHANGED')
    return write(destination, raw)


def business(root):
    require(Path(sys.prefix) == ACCESS / 'venv' and sha(Path(sys.executable).resolve()) == PYTHON_SHA256,
            'FIXTURE_INSTALLED_BUSINESS_VENV_REQUIRED')
    archive = root / 'inputs/friends-http.pyz'
    require(sha(archive) == API_SHA256, 'FIXTURE_ACCEPTED_API')
    sys.path.insert(0, str(archive))
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    from control.friends.access import Access
    from control.friends.chat import ChatAccess
    from control.friends.referrals import Referrals
    from control.friends.restricted import DOMAIN, PROTOCOL, RestrictedReadiness, migrate, utc, iso
    from control.friends.gateway_routing import RoutingTransaction
    from control.friends import diagnostics, technical_metadata, support_ids
    from device_identity.device import DeviceIdentity, load_or_create
    from scripts.service_notices import Notices
    require(str(archive) in sys.modules['control.friends.access'].__file__, 'FIXTURE_MIGRATIONS_FROM_ACCEPTED_API')
    database_path = ACCESS / 'access.db'
    before_inode = database_path.stat().st_ino
    access = Access(database_path)
    ChatAccess(access).initialize()
    referral_key = ACCESS / 'referral.key'
    if not referral_key.exists():
        write(referral_key, os.urandom(32))
    Referrals(access, referral_key.read_bytes()).initialize()
    migrate(access)
    handoff_pin = load(REPO / 'deploy/control-ha/sqlite-handoff-v2.json')
    source = REPO / handoff_pin['source']
    require(sha(source) == handoff_pin['source_sha256'], 'FIXTURE_HANDOFF_MIGRATION_PIN')
    specification = importlib.util.spec_from_file_location('control.friends.fixture_handoff', source)
    handoff = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(handoff)
    with access.enrollment() as enrollment:
        routing = RoutingTransaction(enrollment)
        database = enrollment.database
        support_ids.create(database)
        if not routing.exists('gateway_routing_state'):
            routing.initialize_routing()
            database.execute('INSERT INTO gateway_routing_state VALUES(1,?,1)', ('0' * 64,))
        if not routing.exists('gateway_selection_events'):
            routing.initialize_selection()
        handoff.migrate(database)
        database.execute('CREATE TABLE IF NOT EXISTS restricted_crl_sequence '
                         '(singleton INTEGER PRIMARY KEY CHECK(singleton=1), sequence INTEGER NOT NULL)')
        database.execute('INSERT OR IGNORE INTO restricted_crl_sequence VALUES(1,1)')
    require(before_inode == database_path.stat().st_ino, 'FIXTURE_REGISTRY_REPLACED')
    require(not (RESTRICTED / 'issuer.key').exists(), 'FIXTURE_CRYPTO_INTENT_RETAINED_NO_REPLAY')
    directory(RESTRICTED)
    directory(root / 'crypto')
    now = int(time.time())
    family = 'a' * 32
    signer, anchor = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'isolated-native-transfer')])
    issuer = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(signer.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(utc(now - 12005))
        .not_valid_after(utc(now - 12005 + 90 * 86400)).add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
        .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(signer.public_key()), False).sign(signer, None))
    crl = (x509.CertificateRevocationListBuilder().issuer_name(name).last_update(utc(now - 12001))
        .next_update(utc(now + 2399)).add_extension(x509.CRLNumber(1), False).sign(signer, None))
    authority = issuer.public_bytes(Encoding.PEM).decode()
    private = lambda key: key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    write(RESTRICTED / 'issuer.key', private(signer))
    write(RESTRICTED / 'anchor.pub', base64.b64encode(anchor.public_key().public_bytes_raw()) + b'\n')
    write(RESTRICTED / 'revocations.pem', crl.public_bytes(Encoding.PEM))
    write(RESTRICTED / 'admission.json', dict(version=2, eligibility='all_activated'))
    gateways = {}
    envelopes = {}
    for role, slot in (('NL1', 'nl-amsterdam-1'), ('NL2', 'nl-amsterdam-2')):
        identity = DeviceIdentity.generate()
        gateway_key = Ed25519PrivateKey.from_private_bytes(identity._identity.get_private_key()[32:])
        public = base64.b64decode(identity.public_identity)
        subject = x509.Name([x509.NameAttribute(NameOID.SERIAL_NUMBER, identity.reference)] +
            [x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, claim) for claim in
             ('protocol=' + PROTOCOL, 'family=' + family, 'role=gateway', 'revision=1')])
        leaf = (x509.CertificateBuilder().subject_name(subject).issuer_name(name).public_key(gateway_key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(utc(now - 12005)).not_valid_after(utc(now + 2395))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), False)
            .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(
                'urn:family-connect:identity:' + public.hex())]), False).sign(signer, None))
        trust = dict(version=1, sequence=1, family=family, gateway=identity.reference, authority=authority,
                     minimum_revision=1, issued_at=now - 12005, expires_at=now - 12005 + 90 * 86400)
        payload = canonical(trust)
        envelope = dict(payload=base64.b64encode(payload).decode(),
                        signature=base64.b64encode(anchor.sign(DOMAIN + payload)).decode())
        material = dict(authority=authority, certificate=leaf.public_bytes(Encoding.PEM).decode(),
                        private_key=private(gateway_key).decode(), revocations=crl.public_bytes(Encoding.PEM).decode(),
                        family=family, gateway=identity.reference, minimum_revision=1, minimum_crl=1)
        write(root / 'crypto' / (role + '-gateway.json'), material)
        folder = RESTRICTED if role == 'NL1' else directory(RESTRICTED / 'gateways' / slot)
        write(folder / 'issuer.json', envelope)
        write(folder / 'directory.json', dict(version=1, family=family, issued_at=iso(now - 1),
            expires_at=iso(now + 3599), seeds=[dict(transport='telemost-webrtc',
            join_url='https://telemost.yandex.ru/j/isolated-native-' + role.lower(), gateway=identity.reference)]))
        gateways['NL' if role == 'NL1' else role] = identity.reference
        envelopes[role] = envelope
    command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'validate-business', '--root', root])
    client_root = directory(root / 'client-identity')
    device = load_or_create(client_root)
    client_identity = {name: pin(client_root / name) for name in
                       ('reticulum.key', 'wireguard.key')}
    code = access.invite()
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, 'activate', code)
    access.complete(device.prove_transport_key(challenge['challenge']), 'activate')
    with access.db() as database:
        require(support_ids.registered(database, device.reference) is not None, 'FIXTURE_SUPPORT_ID_REQUIRED')
    service = RestrictedReadiness(access, manifest=envelopes['NL1'], anchor=anchor.public_key().public_bytes_raw(),
        signing_key=signer, seed_source=lambda: (RESTRICTED / 'directory.json').read_bytes(),
        crl_source=lambda: (RESTRICTED / 'revocations.pem').read_bytes(), delivery_lifetime=14400)
    service.all_activated = True
    request = service.challenge(device.public_identity, device.wireguard_public_key)
    response = service.fetch(device.prove_transport_key(request['challenge']))
    floor = handoff.floor(response)
    with access.db() as database:
        handoff.prepare(database, 'fixture-retained-handoff', device.reference, family, gateways['NL'], now + 2401, now)
        handoff.record_floor(database, response, device.reference, family, gateways['NL'],
                             'fixture-retained-handoff', 1, 'fixture-retained-fetch')
        database.execute("UPDATE restricted_owner_handoff_operations SET phase='CLEANED',captured=1 WHERE operation=?",
                         ('fixture-retained-handoff',))
    report = json.dumps(dict(schema=1, report_id='d' * 32, platform='linux', version_code=1,
                             sampled_at_ms=now * 1000, consent=True, metrics={}))
    purpose = 'diagnostics:' + hashlib.sha256(report.encode()).hexdigest()
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, purpose)
    diagnostics.request(access, ACCESS / 'diagnostics.sqlite',
                        dict(proof=device.prove_transport_key(challenge['challenge']), report=report))
    with technical_metadata.store(ACCESS / 'technical-metadata.sqlite'):
        pass
    notices = Notices(ACCESS / 'notices.sqlite')
    notices.db.close()
    expected = load(REPO / 'deploy/friends/restricted/nl-control-state-contract.json')['observed_production_table_names']
    with access.db() as database:
        tables = sorted(row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    require(tables == sorted(expected), 'FIXTURE_ACTUAL_27_TABLE_SCHEMA')
    write(root / 'business.json', dict(result='SYNTHETIC_BUSINESS_ACTUAL_SCHEMAS', gateway_ids=gateways,
        anchor_sha256=hashlib.sha256(anchor.public_key().public_bytes_raw()).hexdigest(), registry_inode=before_inode,
        registry_tables=tables, device=device.reference, client_identity=client_identity,
        original_unknowns='PRESERVED', closure='NOT_ATTESTED'))


def prepare(root, archive, census_path, runtime_root, native_archive):
    substrate = guard(root)
    directory(root)
    require(not (root / 'prepare-intent.json').exists(), 'FIXTURE_PREPARE_UNKNOWN_NO_REPLAY')
    inputs = directory(root / 'inputs')
    preparation_source = verified_copy(Path(__file__), directory(inputs / 'source') / 'preparation-builder.py', sha(__file__))
    write(root / 'prepare-intent.json', dict(source_sha256=sha(__file__), source=preparation_source, at=time.time()))
    api = verified_copy(archive, inputs / 'friends-http.pyz', API_SHA256)
    census = load(census_path)
    source_node = next(value for path, value in census['files'].items() if path.endswith('/node-fleet.json'))
    raw = base64.b64decode(source_node['source'], validate=True)
    require(hashlib.sha256(raw).hexdigest() == source_node['sha256'], 'FIXTURE_CENSUS_NODE_PIN')
    node = json.loads(raw)
    modules = directory(inputs / 'renewal')
    runtime = {}
    for name, checksum in node['source_files'].items():
        require(Path(name).name == name and name.endswith('.py'), 'FIXTURE_SOURCE_NAME')
        runtime[name] = verified_copy(runtime_root / name, modules / name, checksum)
    serializer = next(value for path, value in census['files'].items()
                      if path.endswith('/run_serialized_renewal.py'))
    runtime['run_serialized_renewal.py'] = verified_copy(runtime_root / 'run_serialized_renewal.py',
        modules / 'run_serialized_renewal.py', serializer['sha256'])
    require(hashlib.sha256(canonical(node['source_files'])).hexdigest() == node['source_sha256'],
            'FIXTURE_ACCEPTED_RUNTIME_MANIFEST')
    write(inputs / 'installed-node-template.json', node)
    verified_copy(native_archive, inputs / 'maintenance-api.pyz', node['api_sha256'])
    command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'business', '--root', root])
    exports = directory(root / 'exports')
    write(exports / 'family-connect-events-v1.json', dict(version=1, events=[]))
    history = directory(root / 'old-history')
    write(history / 'unknown-original.json', dict(result='UNKNOWN', replay_permitted=False,
                                                 disposition='PRESERVE_NOT_SETTLE', synthetic=True))
    directory(RESTRICTED / 'renewal-state')
    directory(RESTRICTED / 'coordinator-state')
    write(RESTRICTED / 'renewal-state/unknown-original.json', dict(result='UNKNOWN', replay_permitted=False))
    tls = directory(inputs / 'tls')
    command(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2',
             '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost,IP:127.0.0.1',
             '-keyout', tls / 'privkey.pem', '-out', tls / 'fullchain.pem'])
    for path in tls.iterdir():
        path.chmod(0o600)
    receipt = dict(result='CHAIN_INPUTS_PREPARED_NOT_CLOSED', source_sha256=sha(__file__),
        preparation_source=preparation_source,
        archive=api, runtime=runtime, native=pin(NATIVE / 'substrate.json'),
        business=pin(root / 'business.json'), census_sha256=sha(census_path), participants=substrate['nodes'])
    write(root / 'prepared.json', receipt)
    return dict(result=receipt['result'], prepared=pin(root / 'prepared.json'), closure='NOT_ATTESTED')


def fixture(name):
    path = REPO / 'tests/fixtures' / (name + '.py')
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    specification.loader.exec_module(module)
    return module


def metadata(path):
    info = Path(path).lstat()
    return dict(uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode))


def retained(path, value, mode=0o600):
    raw = value if isinstance(value, bytes) else canonical(value)
    if Path(path).exists():
        require(not Path(path).is_symlink() and Path(path).read_bytes() == raw and
                metadata(path) == dict(uid=0, gid=0, mode=mode), 'FIXTURE_RETAINED_BINDING:' + str(path))
        return pin(path)
    return write(path, raw, mode)


def service_observation(unit):
    raw = command(['/usr/bin/systemctl', 'show', unit, '-p', 'ActiveState', '-p', 'MainPID'])
    return dict(line.split('=', 1) for line in raw.decode().splitlines())


def configure(root, consumers_path, *, resume=False):
    substrate = guard(root)
    prepared = load(root / 'prepared.json')
    consumers = load(consumers_path)
    require(set(consumers) == {'NL1', 'NL2'}, 'FIXTURE_CONSUMER_SET')
    intent = root / 'configure-intent.json'
    if intent.exists():
        require(resume and not (root / 'configured.json').exists() and
                load(intent)['consumers'] == pin(consumers_path), 'FIXTURE_CONFIG_UNKNOWN_NO_REPLAY')
    else:
        require(not resume, 'FIXTURE_CONFIG_RESUME_WITHOUT_INTENT')
        write(intent, dict(consumers=pin(consumers_path), at=time.time()))
    identities = load(root / 'business.json')
    base = load(root / 'inputs/installed-node-template.json')
    ssh_key = root / 'inputs/maintenance.key'
    if ssh_key.exists():
        require(resume and metadata(ssh_key) == dict(uid=0, gid=0, mode=0o600), 'FIXTURE_MAINTENANCE_KEY')
        public = command(['/usr/bin/ssh-keygen', '-y', '-f', ssh_key]).decode().split()[:2]
        require(public == ssh_key.with_suffix('.key.pub').read_text().split()[:2], 'FIXTURE_MAINTENANCE_KEY_PAIR')
    else:
        require(not ssh_key.with_suffix('.key.pub').exists(), 'FIXTURE_MAINTENANCE_PRIVATE_KEY_MISSING')
        command(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', ssh_key])
    known_hosts = root / 'inputs/maintenance-known-hosts'
    retained(known_hosts, (NATIVE / 'known_hosts').read_bytes())
    nodes = {}
    for role, slot in (('NL1', 'NL'), ('NL2', 'NL2')):
        consumer = consumers[role]
        profile = Path(consumer['profile'])
        publication = Path(consumer['directory'])
        require(NATIVE / role in profile.parents and NATIVE / role in publication.parents,
                'FIXTURE_NATIVE_PROFILE_SCOPE')
        group = consumer['reader_gid']
        require(type(group) is int and group > 0, 'FIXTURE_PROFILE_READ_GROUP')
        if not profile.parent.exists():
            profile.parent.mkdir(mode=0o750)
            os.chown(profile.parent, 0, group)
        require(metadata(profile.parent) == dict(uid=0, gid=group, mode=0o750), 'FIXTURE_PROFILE_PARENT')
        material = (root / 'crypto' / (role + '-gateway.json')).read_bytes()
        if not profile.exists():
            write(profile, material, 0o640)
            os.chown(profile, 0, group)
        if resume and profile.read_bytes() == material and metadata(profile) == dict(uid=0, gid=group, mode=0o600):
            require(all(service_observation(name) == dict(ActiveState='inactive', MainPID='0')
                        for name in consumer['service_units']), 'FIXTURE_PROFILE_METADATA_REPAIR_REQUIRES_INACTIVE')
            correction = root / ('profile-mode-' + role.lower() + '-intent.json')
            retained(correction, dict(profile=pin(profile), before=dict(uid=0, gid=group, mode=0o600),
                                     after=dict(uid=0, gid=group, mode=0o640)))
            descriptor = os.open(profile, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                os.fchmod(descriptor, 0o640)
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            retained(root / ('profile-mode-' + role.lower() + '-result.json'),
                     dict(intent_sha256=sha(correction), profile=pin(profile), observed=metadata(profile)))
        require(profile.read_bytes() == material and metadata(profile) == dict(uid=0, gid=group, mode=0o640),
                'FIXTURE_PROFILE_INITIAL_GENERATION')
        contracts = []
        for binding in consumer['publisher_contract']:
            path = Path(binding['path'])
            expected = {key: binding[key] for key in ('uid', 'gid', 'mode')}
            require(sha(path) == binding['sha256'] and metadata(path) == expected, 'FIXTURE_PUBLISHER_PIN')
            contracts.append([str(path), binding['sha256'], expected])
        require(contracts and consumer['service_units'] and all(name.startswith('fc-mesh-transfer-mesh-') and
                name.endswith('.service') for name in consumer['service_units']), 'FIXTURE_NATIVE_CONSUMER_REQUIRED')
        start_intent = root / ('consumer-start-' + role.lower() + '-intent.json')
        if not start_intent.exists():
            write(start_intent, dict(consumers=pin(consumers_path), units=consumer['service_units'], profile=pin(profile)))
            command(['/usr/bin/systemctl', 'start', *consumer['service_units']])
        else:
            require(load(start_intent) == dict(consumers=pin(consumers_path), units=consumer['service_units'], profile=pin(profile)) and
                    all(service_observation(name)['ActiveState'] == 'active' for name in consumer['service_units']),
                    'FIXTURE_CONSUMER_START_UNKNOWN_NO_REPLAY')
        deadline = time.monotonic() + 30
        while not publication.is_file() and time.monotonic() < deadline:
            time.sleep(.1)
        require(publication.is_file() and metadata(publication)['mode'] in (0o600, 0o640),
                'FIXTURE_ACTUAL_DIRECTORY_REQUIRED')
        retained(root / ('consumer-start-' + role.lower() + '-result.json'),
                 dict(intent_sha256=sha(start_intent), result='ACTUAL_DIRECTORY_OBSERVED'))
        control = directory(root / ('control-' + role.lower()))
        state = directory(control / 'state')
        operations = directory(control / 'profile-operations')
        lock = control / 'profile.lock'
        retained(lock, b'')
        parent_info = publication.parent.stat()
        locator = retained(control / 'locator.json', dict(schema=1, lock_version=1, profile=str(profile),
            lock=str(lock), operations=str(operations), reader_gid=group,
            directory=dict(path=str(publication), metadata=metadata(publication),
                publisher_parent=dict(path=str(publication.parent), **metadata(publication.parent),
                                      device=parent_info.st_dev, inode=parent_info.st_ino),
                publisher_contract=contracts)))
        node = {key: base[key] for key in ('schema', 'source_files', 'source_sha256')}
        node.update(role='NL', live=str(publication.parent), state=str(state), database=None,
            anchor=str(RESTRICTED / 'anchor.pub'), anchor_sha256=identities['anchor_sha256'],
            api_archive=prepared['archive']['path'], api_sha256=API_SHA256,
            service_units=consumer['service_units'], admission_mode='all_activated',
            gateway_ids=identities['gateway_ids'], gateway_slot=slot,
            profile_locator=locator['path'], profile_locator_sha256=locator['sha256'])
        configuration = retained(control / 'node.json', node)
        authorized = NATIVE / role / 'authorized_keys'
        original_keys = (control / 'authorized_keys.before').read_bytes() if (control / 'authorized_keys.before').exists() else authorized.read_bytes()
        retained(control / 'authorized_keys.before', original_keys)
        forced = ('/usr/bin/nsenter --mount=/proc/1/ns/mnt -- ' + str(BUSINESS_PYTHON) +
                  ' -I -B ' + str(Path(__file__).resolve()) + ' maintenance --config ' +
                  configuration['path'] + ' --configuration-sha256 ' + configuration['sha256'])
        addition = ('restrict,command="' + forced + '" ' + ssh_key.with_suffix('.key.pub').read_text().strip() + '\n').encode()
        require(addition not in original_keys and authorized.read_bytes() in (original_keys, original_keys + addition),
                'FIXTURE_MAINTENANCE_KEYS_CHANGED')
        if authorized.read_bytes() == original_keys:
            descriptor = os.open(authorized, os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW)
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(addition)
                stream.flush()
                os.fsync(stream.fileno())
        route = dict(key=str(ssh_key), known_hosts=str(known_hosts),
                     target='root@' + substrate['nodes'][role]['address'])
        nodes[slot] = dict(config=configuration, source_sha256=node['source_sha256'], ssh=route)
    result = dict(result='ACTUAL_MAINTENANCE_CONFIGURED_NOT_CLOSED', nodes=nodes,
                  consumers=pin(consumers_path), closure='NOT_ATTESTED')
    write(root / 'configured.json', result)
    return dict(result=result['result'], configured=pin(root / 'configured.json'))


def configured_nodes(root):
    original = load(root / 'configured.json')
    result = load(root / 'native-runtime.json')
    require(result['configured'] == pin(root / 'configured.json') and
            result['archive']['sha256'] == load(root / 'inputs/installed-node-template.json')['api_sha256'],
            'FIXTURE_NATIVE_RUNTIME_BINDING')
    for package in ('archive', 'snapshot_archive'):
        require(sha(result[package]['path']) == result[package]['sha256'], 'FIXTURE_NATIVE_ARCHIVE_CHANGED')
    require(set(result['nodes']) == set(original['nodes']), 'FIXTURE_NATIVE_CORRECTION_PARTICIPANTS')
    for role, binding in result['nodes'].items():
        require(sha(binding['config']['path']) == binding['config']['sha256'], 'FIXTURE_NATIVE_CONFIGURATION_CHANGED')
        comparison = load(binding['config']['path'])
        previous = load(original['nodes'][role]['config']['path'])
        comparison.update(api_archive=previous['api_archive'], api_sha256=previous['api_sha256'])
        require(comparison == previous and {key: value for key, value in binding.items() if key != 'config'} ==
                {key: value for key, value in original['nodes'][role].items() if key != 'config'},
                'FIXTURE_NATIVE_CORRECTION_SCOPE')
    return dict(original, nodes=result['nodes'])


def bind_native(root, archive, snapshot_archive, snapshot_sha256):
    guard(root)
    require(not (root / 'native-bind-intent.json').exists() and not (root / 'build-intent.json').exists() and
            not (root / 'runtime/activation.json').exists(), 'FIXTURE_NATIVE_BIND_CREATE_ONLY')
    original = load(root / 'configured.json')
    installed = load(root / 'inputs/installed-node-template.json')
    require(sha(archive) == installed['api_sha256'] and sha(snapshot_archive) == snapshot_sha256,
            'FIXTURE_INSTALLED_NATIVE_ARCHIVE_PIN')
    import zipfile
    with zipfile.ZipFile(archive) as package:
        require('control/friends/profile_store.py' in package.namelist(), 'FIXTURE_NATIVE_PROFILE_PACKAGE_REQUIRED')
    with zipfile.ZipFile(snapshot_archive) as package:
        require({'control/friends/profile_store.py', 'control/friends/profile_snapshot.py'} <= set(package.namelist()),
                'FIXTURE_NATIVE_SNAPSHOT_PACKAGE_REQUIRED')
    for binding in original['nodes'].values():
        config = load(binding['config']['path'])
        require(sha(binding['config']['path']) == binding['config']['sha256'] and
                not (Path(config['state']) / 'owner.json').exists(), 'FIXTURE_NATIVE_BIND_NOT_UNOWNED')
    intent = write(root / 'native-bind-intent.json', dict(configured=pin(root / 'configured.json'),
        archive_sha256=installed['api_sha256'], snapshot_sha256=snapshot_sha256,
        source_sha256=sha(__file__), scope='NATIVE_ARCHIVE_ONLY'))
    retained_archive = retained(root / 'inputs/maintenance-api.pyz', Path(archive).read_bytes())
    retained_snapshot = verified_copy(snapshot_archive, root / 'inputs/profile-snapshot.pyz', snapshot_sha256)
    nodes = copy.deepcopy(original['nodes'])
    for role, binding in nodes.items():
        control = Path(binding['config']['path']).parent
        previous = binding['config']
        config = load(previous['path'])
        config.update(api_archive=retained_archive['path'], api_sha256=retained_archive['sha256'])
        current = write(control / 'node-native.json', config)
        participant = 'NL1' if role == 'NL' else 'NL2'
        authorized = NATIVE / participant / 'authorized_keys'
        prior_keys = authorized.read_bytes()
        old = (previous['path'] + ' --configuration-sha256 ' + previous['sha256']).encode()
        new = (current['path'] + ' --configuration-sha256 ' + current['sha256']).encode()
        require(prior_keys.count(old) == 1, 'FIXTURE_NATIVE_KEY_EXACT_BINDING')
        next_keys = prior_keys.replace(old, new, 1)
        write(control / 'native-authorized-keys.before', prior_keys)
        pending = control / 'native-authorized-keys.next'
        write(pending, next_keys)
        require(authorized.read_bytes() == prior_keys, 'FIXTURE_NATIVE_KEYS_CHANGED')
        os.replace(pending, authorized)
        descriptor = os.open(authorized.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        write(control / 'native-key-correction.json', dict(before_sha256=hashlib.sha256(prior_keys).hexdigest(),
            after=pin(authorized), old_configuration=previous, configuration=current))
        binding['config'] = current
    result = dict(result='ACTUAL_NATIVE_ARCHIVE_BOUND_NOT_ADMITTED', intent_sha256=intent['sha256'],
        configured=pin(root / 'configured.json'), archive=retained_archive, snapshot_archive=retained_snapshot, nodes=nodes)
    write(root / 'native-runtime.json', result)
    configured_nodes(root)
    return dict(result=result['result'], native_runtime=pin(root / 'native-runtime.json'))


def native_snapshot(root, configuration, expected):
    require(sha(configuration) == expected, 'FIXTURE_NATIVE_SNAPSHOT_CONFIGURATION')
    config = load(configuration)
    binding = load(root / 'native-runtime.json')['snapshot_archive']
    archive = Path(binding['path'])
    require(sha(archive) == binding['sha256'], 'FIXTURE_NATIVE_SNAPSHOT_ARCHIVE')
    sys.path = [str(archive)] + [entry for entry in sys.path if entry != str(REPO)]
    from control.friends.profile_snapshot import snapshot
    from control.friends.profile_store import Locator
    require(str(archive) in sys.modules['control.friends.profile_snapshot'].__file__ and
            str(archive) in sys.modules['control.friends.profile_store'].__file__, 'FIXTURE_NATIVE_IMPORT_PROVENANCE')
    locator = Path(config['profile_locator'])
    require(sha(locator) == config['profile_locator_sha256'], 'FIXTURE_MAINTENANCE_LOCATOR')
    sys.stdout.buffer.write(snapshot(Locator.load(locator), canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'))))


def maintenance(root, configuration, expected):
    from scripts.mesh_http_retirement import Budget, read
    require(root == ROOT and configuration in [root / ('control-' + role) / name
            for role in ('nl1', 'nl2') for name in ('node.json', 'node-native.json')],
            'FIXTURE_MAINTENANCE_SCOPE')
    require(os.environ.get('SSH_ORIGINAL_COMMAND') == 'restricted-sync' and
            hashlib.sha256(read(configuration)).hexdigest() == expected, 'FIXTURE_MAINTENANCE_BINDING')
    native = json.loads(read(configuration))
    raw = sys.stdin.buffer.read(1048577)
    require(len(raw) <= 1048576, 'FIXTURE_MAINTENANCE_LIMIT')
    value = json.loads(raw)
    if value == dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'):
        output = command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'native-snapshot', '--root', root,
                          '--config', configuration, '--configuration-sha256', expected], timeout=120)
        require(len(output) <= 65536, 'FIXTURE_NATIVE_SNAPSHOT_LIMIT')
        sys.stdout.buffer.write(output)
        return
    require(set(value) == {'schema', 'operation', 'request'} and value['schema'] == 1 and
            value['operation'] == 'CREDENTIAL_RENEWAL_RPC' and type(value['request']) is dict,
            'FIXTURE_MAINTENANCE_ENVELOPE')
    request = value['request']
    require(set(request) == {'schema', 'role', 'action', 'operation_id', 'expected_source_sha256', 'payload'} and
            request['schema'] == 1 and request['role'] == 'NL' and
            request['expected_source_sha256'] == native['source_sha256'] and
            re.fullmatch('[a-z0-9-]{16,96}', request['operation_id']), 'FIXTURE_MAINTENANCE_REQUEST')
    budget = Budget(time.time() + 120)
    if request['action'] not in {'inspect', 'public-gateway', 'public-authority', 'public-directory', 'recovery-evidence'}:
        from scripts import mesh_successor_admission as admission
        binding = json.loads(read(root / 'built.json'))['operation_plan']
        plan = admission.load_plan(Path(binding['path']), binding['sha256'], history=True)
        snapshot = admission.retained_snapshot(plan, binding['sha256'], Path(plan['state_root']))
        admission.bound_record(admission.AUTHORITY_ROOT / 'successor.json', plan, binding['sha256'], snapshot)
        active = json.loads(read(root / 'runtime/activation.json'))
        permit_raw = read(Path(plan['state_root']) / 'permit.json')
        permit = json.loads(permit_raw)
        require(active['admission_sha256'] == hashlib.sha256(permit_raw).hexdigest() and
                active['operation'] == permit['operation'] == plan['operation'] and
                active['effect_id'] == permit['effect_id'] and permit['snapshot'] == snapshot and
                permit['operation_plan_sha256'] == binding['sha256'] and permit['activation_permitted'] is True and
                active['plan_sha256'] == permit['plan_sha256'] == plan['admission']['runtime']['plan']['sha256'] and
                active['admitted_at'] < permit['expires_at'] == plan['expires_at'], 'FIXTURE_DURABLE_ADMISSION_REQUIRED')
        cycle = json.loads(read(root / 'runtime/records/cycles' / request['operation_id'] / 'intent.json'))
        config, _ = admission.normal_config(plan)
        require(cycle['operation_id'] == request['operation_id'] and cycle['transfer_operation'] == plan['operation'] and
                cycle['admission_sha256'] == active['admission_sha256'] and cycle['effect_id'] == active['effect_id'] and
                cycle['at'] == cycle['created_at'] <= time.time() and
                cycle['expires_at'] == cycle['created_at'] + config['cycle_seconds'], 'FIXTURE_CYCLE_BINDING')
        budget = Budget(cycle['expires_at'])
    budget.remaining()
    completed = subprocess.run([str(BUSINESS_PYTHON), '-E', '-s', '-B', str(root / 'inputs/renewal/node.py'),
        '--config', str(configuration)], input=canonical(request), capture_output=True,
        timeout=min(120, budget.remaining()), check=False)
    budget.remaining()
    require(len(completed.stdout) <= 1048576, 'FIXTURE_MAINTENANCE_RESPONSE_LIMIT')
    sys.stdout.buffer.write(completed.stdout)
    if completed.returncode:
        raise SystemExit(completed.returncode)


def preflight(root):
    guard(root)
    from scripts.mesh_http_retirement import Budget
    from scripts.mesh_transfer_operation import readonly_window
    budget = Budget(time.time() + 120)
    with readonly_window(budget):
        return preflight_read(root, budget)


def crypto_check(root):
    guard(root)
    configured = configured_nodes(root)
    archive = load(root / 'native-runtime.json')['archive']
    from scripts.mesh_http_retirement import Budget
    from scripts.mesh_transfer_operation import readonly_window
    sys.path = [str(root / 'inputs/renewal'), archive['path']] + [entry for entry in sys.path if entry != str(REPO)]
    from credential_renewal import Validator
    from control.friends.restricted import delegation
    require(archive['path'] in sys.modules['control.friends.restricted'].__file__, 'FIXTURE_NATIVE_CRYPTO_IMPORT')
    budget = Budget(time.time() + 120)
    with readonly_window(budget):
        results = {}
        for role, binding in configured['nodes'].items():
            config = load(binding['config']['path'])
            locator = load(config['profile_locator'])
            profile = load(locator['profile'])
            authority = RESTRICTED / ('issuer.json' if role == 'NL' else 'gateways/nl-amsterdam-2/issuer.json')
            anchor = base64.b64decode(Path(config['anchor']).read_bytes().strip(), validate=True)
            require(hashlib.sha256(anchor).hexdigest() == config['anchor_sha256'], 'FIXTURE_NATIVE_ANCHOR_CHANGED')
            snapshot = canonical(dict(schema=1, authority=load(authority), crl=profile['revocations'],
                                      certificate=profile['certificate'], grants=[]))
            Validator(anchor, delegation, all_activated=True).validate(snapshot, int(time.time()))
            results[role] = dict(result='ACTUAL_NATIVE_VALIDATOR_PASS', snapshot_sha256=hashlib.sha256(snapshot).hexdigest())
            budget.remaining()
        return dict(result='NATIVE_CRYPTO_READONLY_VALIDATED', nodes=results, mutation_authorized=False)


def validate_business(root):
    require(root == ROOT and os.geteuid() == 0, 'FIXTURE_NATIVE_CRYPTO_SCOPE')
    archive = root / 'inputs/maintenance-api.pyz'
    config = load(root / 'inputs/installed-node-template.json')
    require(sha(archive) == config['api_sha256'], 'FIXTURE_NATIVE_CRYPTO_ARCHIVE')
    for name, checksum in config['source_files'].items():
        require(sha(root / 'inputs/renewal' / name) == checksum, 'FIXTURE_NATIVE_CRYPTO_SOURCE')
    sys.path = [str(root / 'inputs/renewal'), str(archive)] + [entry for entry in sys.path if entry != str(REPO)]
    from credential_renewal import Validator
    from control.friends.restricted import delegation
    require(str(archive) in sys.modules['control.friends.restricted'].__file__, 'FIXTURE_NATIVE_CRYPTO_IMPORT')
    anchor = base64.b64decode((RESTRICTED / 'anchor.pub').read_bytes().strip(), validate=True)
    results = {}
    for role, relative in (('NL1', 'issuer.json'), ('NL2', 'gateways/nl-amsterdam-2/issuer.json')):
        profile = load(root / 'crypto' / (role + '-gateway.json'))
        snapshot = canonical(dict(schema=1, authority=load(RESTRICTED / relative),
            crl=profile['revocations'], certificate=profile['certificate'], grants=[]))
        Validator(anchor, delegation, all_activated=True).validate(snapshot, int(time.time()))
        results[role] = dict(result='ACTUAL_INSTALLED_VALIDATOR_PASS', snapshot_sha256=hashlib.sha256(snapshot).hexdigest())
    return dict(result='NATIVE_BUSINESS_CRYPTO_VALIDATED_BEFORE_ISSUANCE', nodes=results)


def preflight_read(root, budget):
    configured = configured_nodes(root)
    sys.path.insert(0, str(root / 'inputs/renewal'))
    from production_transport import SshNode, snapshot_command
    results = {}
    for role, binding in configured['nodes'].items():
        require(sha(binding['config']['path']) == binding['config']['sha256'], 'FIXTURE_NODE_CONFIG_PIN')
        config = load(binding['config']['path'])
        require(not (Path(config['state']) / 'owner.json').exists(), 'FIXTURE_NATIVE_ALREADY_OWNED')
        raw = subprocess.run(snapshot_command(binding['ssh']),
            input=canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')),
            capture_output=True, timeout=min(20, budget.remaining()), check=False)
        require(raw.returncode == 0 and len(raw.stdout) <= 65536,
                'FIXTURE_NATIVE_SNAPSHOT_FAILED:' + role + ':' + raw.stderr.decode(errors='replace')[-1000:])
        snapshot = json.loads(raw.stdout)
        require(snapshot['schema'] == 1 and 'private_key' not in snapshot['profile'], 'FIXTURE_PUBLIC_SNAPSHOT')
        native = SshNode('NL', binding['source_sha256'], forced=binding['ssh'])
        inspected = native.call('inspect', 'fixture-native-readonly-preflight')
        require(not (Path(config['state']) / 'owner.json').exists(), 'FIXTURE_PREFLIGHT_CREATED_OWNER')
        results[role] = dict(result='ACTUAL_NATIVE_READONLY', snapshot_sha256=hashlib.sha256(raw.stdout).hexdigest(),
            inspect_sha256=hashlib.sha256(canonical(inspected)).hexdigest(), profile_locator_sha256=config['profile_locator_sha256'],
            no_owner=True)
        budget.remaining()
    require(not (root / 'runtime/activation.json').exists(), 'FIXTURE_ALREADY_ADMITTED')
    budget.remaining()
    return dict(result='NATIVE_READONLY_PREFLIGHT', nodes=results, mutation_authorized=False)


def preparation_inputs(root):
    prepared = load(root / 'prepared.json')
    intent = load(root / 'prepare-intent.json')
    source = prepared['preparation_source']
    require(source == intent['source'] and source['path'] == str(root / 'inputs/source/preparation-builder.py') and
            source['sha256'] == intent['source_sha256'] == prepared['source_sha256'], 'FIXTURE_PREPARATION_PROVENANCE')
    bindings = [source, prepared['archive'], prepared['business'], prepared['native'], *prepared['runtime'].values()]
    bindings.extend(load(root / 'business.json')['client_identity'].values())
    for binding in bindings:
        require(sha(binding['path']) == binding['sha256'], 'FIXTURE_PREPARED_INPUT_CHANGED:' + binding['path'])
    installed = load(root / 'inputs/installed-node-template.json')
    require(all(prepared['runtime'][name]['sha256'] == checksum for name, checksum in installed['source_files'].items()) and
            hashlib.sha256(canonical(installed['source_files'])).hexdigest() == installed['source_sha256'],
            'FIXTURE_PREPARED_NATIVE_SOURCE_CHANGED')
    bindings.extend(pin(root / name) for name in ('inputs/installed-node-template.json',
                                                 'inputs/tls/fullchain.pem', 'inputs/tls/privkey.pem'))
    native = load(root / 'native-runtime.json')
    bindings.extend([native['archive'], native['snapshot_archive'], pin(root / 'native-runtime.json')])
    return {binding['path']: binding['sha256'] for binding in bindings}


def component_input_pins(root, inputs):
    renewable = {str(root / 'inputs/tls' / name) for name in ('fullchain.pem', 'privkey.pem')}
    require(renewable <= inputs.keys(), 'FIXTURE_INITIAL_TLS_PINS_REQUIRED')
    return {path: checksum for path, checksum in inputs.items() if path not in renewable}


def chat_prepare(root):
    require(not (root / 'chat-prepare-intent.json').exists(), 'FIXTURE_CHAT_PREPARATION_UNKNOWN_NO_REPLAY')
    prepared = load(root / 'prepared.json')
    require(sha(prepared['archive']['path']) == API_SHA256, 'FIXTURE_ACCEPTED_API')
    sys.path.insert(0, prepared['archive']['path'])
    from control.friends.access import Access
    from control.friends.chat import ChatAccess, message
    from device_identity.device import load_or_create
    business_binding = load(root / 'business.json')
    for binding in business_binding['client_identity'].values():
        require(sha(binding['path']) == binding['sha256'], 'FIXTURE_CLIENT_IDENTITY_CHANGED')
    device = load_or_create(root / 'client-identity')
    require(device.reference == business_binding['device'], 'FIXTURE_CLIENT_IDENTITY_CHANGED')
    public = device._identity.get_public_key().hex()
    access = Access(ACCESS / 'access.db')
    chat = ChatAccess(access)
    with access.read_enrollment() as enrollment:
        require(enrollment.chat().binding(device.reference) is None, 'FIXTURE_CHAT_ALREADY_ENROLLED')
    intent = write(root / 'chat-prepare-intent.json', dict(business=pin(root / 'business.json'),
        archive=prepared['archive'], public=public, source_sha256=sha(__file__)))
    challenge = chat.challenge(device.public_identity, device.wireguard_public_key, public)
    response = chat.register(device.prove_transport_key(challenge['challenge']), public,
        device._identity.sign(message(public, device.reference, challenge['challenge'])).hex())
    require(response['device'] == device.reference and public in chat.desired_members(), 'FIXTURE_CHAT_REGISTRATION')
    write(root / 'chat-prepared.json', dict(intent_sha256=intent['sha256'], result=response))
    return dict(result='ACTUAL_SYNTHETIC_CHAT_ENROLLED', receipt=pin(root / 'chat-prepared.json'))


def chat_verify(root):
    prepared = load(root / 'prepared.json')
    require(sha(prepared['archive']['path']) == API_SHA256, 'FIXTURE_ACCEPTED_API')
    sys.path.insert(0, prepared['archive']['path'])
    from control.friends.access import Access
    from control.friends.chat import ChatAccess
    from device_identity.device import load_or_create
    business_binding = load(root / 'business.json')
    for binding in business_binding['client_identity'].values():
        require(sha(binding['path']) == binding['sha256'], 'FIXTURE_CLIENT_IDENTITY_CHANGED')
    device = load_or_create(root / 'client-identity')
    intent, terminal = load(root / 'chat-prepare-intent.json'), load(root / 'chat-prepared.json')
    public = device._identity.get_public_key().hex()
    require(terminal['intent_sha256'] == sha(root / 'chat-prepare-intent.json') and
            intent['business'] == pin(root / 'business.json') and intent['public'] == public and
            terminal['result'] == dict(device=device.reference, chat_public=public, status='pending-node') and
            device.reference == business_binding['device'], 'FIXTURE_CHAT_TERMINAL_BINDING')
    chat = ChatAccess(Access(ACCESS / 'access.db'))
    require(public in chat.desired_members(), 'FIXTURE_ACTUAL_CHAT_BINDING_CHANGED')
    return dict(result='ACTUAL_SYNTHETIC_CHAT_READBACK', receipt=pin(root / 'chat-prepared.json'))


def stage_inputs(root, load_binding, *, resume=False):
    guard(root)
    inputs = preparation_inputs(root)
    configured = configured_nodes(root)
    require(not (root / 'retirement').exists() and (resume or not (root / 'successor-receivers').exists()) and
            not (root / 'staged-inputs.json').exists() and not (root / 'inputs/publishers').exists(),
            'FIXTURE_STAGE_INPUTS_PARTIAL_RECEIVER_OR_PACKAGE_NO_REPLAY')
    intent_path = root / 'stage-inputs-intent.json'
    if intent_path.exists():
        require(resume, 'FIXTURE_STAGE_INPUTS_EXPLICIT_RESUME_REQUIRED')
        intent = load(intent_path)
        source = intent['source']
        require(intent['inputs'] == inputs and intent['configured'] == pin(root / 'configured.json') and
                sha(source['path']) == source['sha256'], 'FIXTURE_STAGE_INPUTS_RESUME_BINDING')
        command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'chat-verify', '--root', root])
        resume_name = 'staging-resume-' + sha(__file__) + '.py'
        resume_source = retained(root / 'inputs/source' / resume_name, Path(__file__).read_bytes())
        retained(root / (resume_name + '.intent.json'), dict(original_intent_sha256=sha(intent_path),
            chat=pin(root / 'chat-prepared.json'), source=resume_source, scope='VERIFIED_RECEIVER_PREPARATION_ONLY'))
    else:
        require(not resume, 'FIXTURE_STAGE_INPUTS_NO_ORIGINAL_INTENT')
        preflight(root)
        source = verified_copy(Path(__file__), root / 'inputs/source/staging-builder.py', sha(__file__))
        write(intent_path, dict(inputs=inputs, source=source, configured=pin(root / 'configured.json')))
        command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'chat-prepare', '--root', root])
    retirement = fixture('mesh_transfer_retirement')
    if (root / 'successor-receivers').exists():
        require(resume, 'FIXTURE_PARTIAL_RECEIVER_EXPLICIT_RESUME_REQUIRED')
        receivers = retirement.resume_successor(root / 'successor-receivers', root / 'retirement',
            stage_source=pin(root / 'inputs/source/retirement-builder.partial.py'))
    else:
        receivers = retirement.stage_successor(root / 'successor-receivers', root / 'retirement')
    from scripts import mesh_normal_target as target
    destination = directory(root / 'inputs/publishers')
    script = verified_copy(ACCESS / 'chat-sync.py', destination / 'chat-sync.py', target.CHAT_SHA256)
    archive = verified_copy(Path('/opt/apps/family_connect/private-paid-transport-v2/paid-reconcile.pyz'),
                            destination / 'paid-reconcile.pyz', target.PAID_SHA256)
    imports = {}
    contract = load(NATIVE / 'sender-runtime-contract.json')['imports']
    require(type(contract) is dict and len(contract) == 256, 'FIXTURE_ACTUAL_CHAT_IMPORT_CONTRACT')
    for binding in contract.values():
        path = Path(binding['path'])
        if not path.is_relative_to(ACCESS / 'app'):
            continue
        relative = path.relative_to(ACCESS / 'app')
        require(relative.suffix == '.py' and '..' not in relative.parts, 'FIXTURE_CHAT_IMPORT_NAME')
        output = destination / 'chat-imports' / relative
        directory(output.parent)
        imports[str(relative)] = verified_copy(path, output, binding['sha256'])
    require({'control/friends/__init__.py', 'control/friends/chat_sync.py',
             'control/friends/chat.py', 'control/friends/access.py'} <= set(imports), 'FIXTURE_CHAT_IMPORTS_INCOMPLETE')
    identities = load(root / 'business.json')['gateway_ids']
    routes = write(destination / 'directory-routes.json', dict(schema=1, gateways={
        name: dict(gateway=identities[role], ssh=configured['nodes'][role]['ssh'])
        for name, role in (('nl-amsterdam-1', 'NL'), ('nl-amsterdam-2', 'NL2'))}))
    publishers = dict(chat=dict(script=script, imports=imports, bindings=receivers['chat_bindings']),
        paid=dict(archive=archive, commands=receivers['paid_commands']), directory=dict(routes=routes))
    load_config = load(load_binding)
    for name in ('script', 'config'):
        require(sha(load_config[name]['path']) == load_config[name]['sha256'], 'FIXTURE_LOAD_PIN')
    result = dict(result='ACTUAL_ENDPOINTS_AND_PUBLISHERS_STAGED_INACTIVE', prepared_inputs=inputs,
        source=source, receivers=receivers, publishers=publishers, load_publisher=load_config,
        chat=pin(root / 'chat-prepared.json'), source_contract=pin(NATIVE / 'sender-runtime-contract.json'))
    if resume:
        result['resume_source'] = resume_source
    write(root / 'staged-inputs.json', result)
    return dict(result=result['result'], staged=pin(root / 'staged-inputs.json'), closure='NOT_ATTESTED')


def engine_state(native, role):
    units = {name: native.process(unit) for name, unit in native.names(role).items()}
    require(all(units[name]['ActiveState'] == 'active' and int(units[name]['MainPID']) > 0
                for name in ('network', 'awg', 'tcp')), 'FIXTURE_ENGINE_INACTIVE:' + role)
    raw = command(['/usr/bin/nsenter', '-t', units['awg']['MainPID'], '-m', '-n',
        native.CANONICAL / 'awg', 'show', 'fcopen31', 'allowed-ips'], timeout=10).decode()
    peers = {}
    for line in raw.splitlines():
        fields = line.split()
        require(len(fields) == 2 and fields[0] not in peers, 'FIXTURE_AWG_READBACK')
        peers[fields[0]] = fields[1]
    users = json.loads(command(['/usr/bin/nsenter', '-t', units['network']['MainPID'], '-n',
        NATIVE / role / 'tcp/xray', 'api', 'inbounduser', '--server=127.0.0.1:18085', '-tag=friends'], timeout=10))
    require(type(users) is dict and type(users.get('users', [])) is list, 'FIXTURE_XRAY_READBACK')
    normalized = {user['email']: user for user in users.get('users', [])}
    require(len(normalized) == len(users.get('users', [])), 'FIXTURE_XRAY_DUPLICATE')
    return dict(awg=peers, xray=normalized), units


def allocator_state(role):
    path = NATIVE / role / 'awg/peers.db'
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as database:
        rows = [list(row) for row in database.execute('SELECT id,public FROM peers ORDER BY id')]
        sequence = database.execute("SELECT seq FROM sqlite_sequence WHERE name='peers'").fetchone()
    return dict(rows=rows, sequence=sequence[0] if sequence else 0,
                settings=pin(NATIVE / role / 'awg/settings.json'),
                allocator=pin(NATIVE / role / 'awg/awg-gateway.py'))


def preparation_quiet():
    started = time.monotonic()
    deadline = started + 30
    attempts = 0
    while True:
        remaining = deadline - time.monotonic()
        require(remaining > 0, 'FIXTURE_PREPARATION_LOGIN_SESSIONS_NOT_QUIET')
        raw = command(['/usr/bin/loginctl', 'list-sessions', '--json=short'], timeout=remaining)
        attempts += 1
        sessions = json.loads(raw)
        require(type(sessions) is list, 'FIXTURE_PREPARATION_LOGIN_CENSUS_UNKNOWN')
        require(time.monotonic() < deadline, 'FIXTURE_PREPARATION_LOGIN_SESSIONS_NOT_QUIET')
        if not sessions:
            return dict(result='PREPARATION_READONLY_EMPTY_LOGIN_CENSUS', sessions=sessions,
                        attempts=attempts, elapsed_seconds=time.monotonic() - started,
                        maximum_seconds=30, observed_at=time.time(), authority_effect=False)
        time.sleep(min(.1, deadline - time.monotonic()))


def mailbox_baseline(root):
    from control import capture_mailbox
    from scripts.mesh_http_retirement import read
    retirement = fixture('mesh_transfer_retirement')
    mailbox = capture_mailbox.ROOT
    lock = mailbox / '.members.lock'
    paths = [mailbox / name for name in ('members.json', 'settings.json', 'bootstrap.json')]

    def observation():
        return {path.name: dict(pin(path), metadata=metadata(path)) if path.exists() else None for path in paths}

    def sequence():
        with sqlite3.connect('file:' + str(ACCESS / 'access.db') + '?mode=ro', uri=True) as database:
            return database.execute('SELECT value FROM chat_sequence WHERE id=1').fetchone()[0]

    intent, terminal = root / 'mailbox-baseline-probe-intent.json', root / 'mailbox-baseline-probe-terminal.json'
    if intent.exists():
        require(terminal.exists(), 'FIXTURE_MAILBOX_PROBE_UNKNOWN_NO_REPLAY')
        saved = load(terminal)
        require(saved['intent_sha256'] == sha(intent) and saved['after'] == observation() and
                saved['chat_sequence'] == sequence(),
                'FIXTURE_MAILBOX_PROBE_READBACK_CHANGED')
    elif not lock.exists():
        require(not paths[0].exists(), 'FIXTURE_MAILBOX_UNEXPECTED_MEMBERS_WITHOUT_LOCK')
        require(sha(mailbox / 'accept_membership.py') == capture_mailbox.NATIVE and
                all(sha(mailbox / 'app' / name) == checksum for name, checksum in capture_mailbox.IMPORTS),
                'FIXTURE_OLD_MAILBOX_SOURCE_PIN')
        before = observation()
        prior_sequence = sequence()
        arguments = retirement.ssh_argv('chat')
        invocation = write(intent, dict(before=before, arguments=arguments, input_sha256=hashlib.sha256(b'{}').hexdigest(),
            native=pin(mailbox / 'accept_membership.py'), key=pin(NATIVE / 'chat-client'),
            hosts=pin(NATIVE / 'known_hosts'), chat_sequence=prior_sequence,
            source_sha256=sha(__file__), started_at=time.time()))
        completed = subprocess.run(arguments, input=b'{}', capture_output=True, timeout=15, check=False)
        after = observation()
        require(completed.returncode == 1 and completed.stdout == b'' and before == after and
                sequence() == prior_sequence,
                'FIXTURE_OLD_MAILBOX_REJECTION_OR_STATE_CHANGED')
        require(lock.exists() and metadata(lock) == dict(uid=0, gid=0, mode=0o600) and
                lock.stat().st_size == 0, 'FIXTURE_ACTUAL_MAILBOX_LOCK_REQUIRED')
        write(terminal, dict(intent_sha256=invocation['sha256'], after=after, chat_sequence=prior_sequence,
            returncode=completed.returncode,
            stdout_sha256=hashlib.sha256(completed.stdout).hexdigest(),
            stderr_sha256=hashlib.sha256(completed.stderr).hexdigest(), finished_at=time.time(),
            result='ACTUAL_OLD_RECEIVER_REJECTED_WITHOUT_MEMBERSHIP_CHANGE'))
    quiet = preparation_quiet()
    descriptor = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = observation()
        value = {path.name: json.loads(read(path)) if path.exists() else None for path in paths}
        require(value['settings.json'] is not None and value['bootstrap.json'] is not None and
                value['bootstrap.json']['public_key'] == value['settings.json']['public_key'] and
                observation() == before, 'FIXTURE_MAILBOX_BASELINE_CHANGED')
        return value, quiet
    finally:
        os.close(descriptor)


def late_baseline(root, engine_reference):
    guard(root)
    native = fixture('mesh_transfer_native')
    reference = load(engine_reference)
    require(reference['result'] == 'ENGINE_READBACK_ONLY_NOT_CLOSURE' and
            set(reference['nodes']) == set(native.NODES), 'FIXTURE_ACTUAL_ENGINE_REFERENCE_REQUIRED')
    nodes = {}
    for role in native.NODES:
        observed, units = engine_state(native, role)
        users = reference['nodes'][role]['tcp']['users']
        require(len(users) == 1 and users[0]['email'] == 'b' * 32 + '@family.test' and
                users[0]['account']['id'] == '00000000-0000-0000-0000-000000000001',
                'FIXTURE_ACTUAL_XRAY_REFERENCE')
        old_key = base64.b64encode(b'c' * 32).decode()
        require(observed == dict(awg={old_key: '10.254.90.2/32'}, xray={users[0]['email']: users[0]}),
                'FIXTURE_UNEXPECTED_BASELINE_ENGINE')
        allocator = allocator_state(role)
        require(allocator['rows'] == [[1, old_key]] and allocator['sequence'] == 1,
                'FIXTURE_INITIAL_ALLOCATOR_PRESTATE')
        index = max([allocator['sequence'], *[row[0] for row in allocator['rows']]]) + 1
        script = "import runpy,sys;module=runpy.run_path(sys.argv[1]);print(module['address'](int(sys.argv[2])))"
        address = command(['/usr/bin/nsenter', '-t', units['awg']['MainPID'], '-m', BUSINESS_PYTHON,
            '-I', '-B', '-c', script, native.CANONICAL / 'awg-gateway.py', str(index)], timeout=10).decode().strip()
        nodes[role] = dict(allocator=allocator, next_index=index, next_address=address,
                           actual_reference_user=users[0], observed=observed)
    mailbox, quiet = mailbox_baseline(root)
    result = dict(result='LATE_EFFECT_BASELINE_ONLY_NOT_CLOSURE', nodes=nodes, mailbox=mailbox,
                  reference=pin(engine_reference), business=pin(root / 'business.json'), observed_at=time.time(),
                  preparation_quiet=quiet)
    write(root / 'late-baseline.json', result)
    return dict(result=result['result'], receipt=pin(root / 'late-baseline.json'))


def noncohort_record(cached, identity, registered):
    decision = cached['decision']
    require(all(decision[name] == value for name, value in identity.items()) and
            decision['allowed'] is True and decision['identity_allowed'] is True and decision['cohort'] is False and
            decision['state'] == 'noncohort' and type(decision['revision']) is int and decision['revision'] >= 0 and
            (not registered or decision['revision'] == 0) and
            decision['paid_until'] is None and decision['grace_until'] is None and cached['prepared'] is None,
            'FIXTURE_NONCOHORT_DECISION')
    applied = {key: value for key, value in cached['applied'].items() if key != 'observed_at'}
    require(applied == dict(allowed=registered, applied_revision=decision['revision'], expected_revision=decision['revision'], reason='noncohort',
                            registered=registered, result='applied'), 'FIXTURE_NONCOHORT_ENFORCEMENT')
    return dict(decision=decision, prepared=None, applied=applied)


def noncohort_semantics(state, node):
    device = 'b' * 32
    require(state['schema'] == 1 and state['node'] == node and set(state['records']) == {device},
            'FIXTURE_NONCOHORT_RECORD_SET')
    return noncohort_record(state['records'][device], dict(device=device,
        public_key=base64.b64encode(b'c' * 32).decode(), tcp_id='00000000-0000-0000-0000-000000000001'), True)


def noncohort_prestate(native, baseline, evidence=None, *, paid_stage=None, identity=None, prior_policies=None):
    from scripts.mesh_http_retirement import read
    require(evidence is None or set(evidence['nodes']) == set(native.NODES), 'FIXTURE_NONCOHORT_EVIDENCE_ROLES')
    observed, policies = {}, {}
    for role, (node, _) in native.NODES.items():
        archive = NATIVE / role / 'awg/paid-transport.pyz'
        archive_raw = read(archive)
        require(hashlib.sha256(archive_raw).hexdigest() == native.RECEIVERS[role][1], 'FIXTURE_NONCOHORT_ARCHIVE')
        with zipfile.ZipFile(archive) as package:
            source = package.read('control/friends/transport_gateway.py')
        require(hashlib.sha256(source).hexdigest() == NONCOHORT_MODULES[role], 'FIXTURE_NONCOHORT_NATIVE_SOURCE')
        state_raw = read(NATIVE / role / 'awg/transport-state.json')
        state = json.loads(state_raw)
        if paid_stage is not None:
            require(identity is not None and prior_policies is not None and
                    set(state['records']) == {'b' * 32, identity['device']} and identity['device'] != 'b' * 32,
                    'FIXTURE_PAID_EXACT_NEW_RECORD')
            retained_state = paid_stage['node_states'][role]
            require(retained_state['schema'] == 1 and retained_state['node'] == node and
                    set(retained_state['records']) == set(state['records']), 'FIXTURE_PAID_NODE_BINDING')
            new = noncohort_record(state['records'][identity['device']], identity, False)
            require(new == noncohort_record(retained_state['records'][identity['device']], identity, False),
                    'FIXTURE_PAID_NEW_RECORD_CHANGED')
            original_state = dict(state, records={'b' * 32: state['records']['b' * 32]})
        else:
            original_state = state
        semantic = noncohort_semantics(original_state, node)
        if prior_policies is not None:
            require(semantic == prior_policies[role]['semantics'] and prior_policies[role]['archive'] == pin(archive) and
                    prior_policies[role]['module_sha256'] == NONCOHORT_MODULES[role], 'FIXTURE_PAID_BASELINE_CHANGED')
        if paid_stage is not None:
            require(semantic == noncohort_semantics(dict(retained_state,
                records={'b' * 32: retained_state['records']['b' * 32]}), node), 'FIXTURE_PAID_BASELINE_RECEIPT')
        if evidence is not None:
            retained = evidence['nodes'][role]
            require(retained['archive_sha256'] == sha(archive) and retained['module_sha256'] == NONCOHORT_MODULES[role],
                    'FIXTURE_NONCOHORT_RETAINED_SOURCE')
            methods = [definition for definition in ast.walk(ast.parse(source))
                       if isinstance(definition, ast.FunctionDef) and definition.name in ('allowed', 'accept')]
            require({definition.name: ast.dump(definition) for definition in methods} ==
                    {ast.parse(text).body[0].name: ast.dump(ast.parse(text).body[0]) for text in retained['methods']},
                    'FIXTURE_NONCOHORT_RETAINED_METHODS')
            require(semantic == noncohort_semantics(retained['state'], node), 'FIXTURE_NONCOHORT_RETAINED_STATE')
        observed[role], units = engine_state(native, role)
        require(units['watch']['ActiveState'] == 'active' and int(units['watch']['MainPID']) > 0 and
                units['watch']['InvocationID'], 'FIXTURE_REAL_PAID_WATCH_REQUIRED')
        require(allocator_state(role) == baseline['nodes'][role]['allocator'], 'FIXTURE_ALLOCATOR_CHANGED')
        require(observed[role] == baseline['nodes'][role]['observed'] and
                observed[role] == dict(awg={semantic['decision']['public_key']: '10.254.90.2/32'},
                    xray={semantic['decision']['device'] + '@family.test': baseline['nodes'][role]['actual_reference_user']}),
                'FIXTURE_NONCOHORT_BASELINE_CHANGED')
        after = json.loads(read(NATIVE / role / 'awg/transport-state.json'))
        require(set(after['records']) == set(state['records']) and
                noncohort_semantics(dict(after, records={'b' * 32: after['records']['b' * 32]}), node) == semantic,
                'FIXTURE_NONCOHORT_OBSERVATION_CHANGED')
        if paid_stage is not None:
            require(noncohort_record(after['records'][identity['device']], identity, False) == new,
                    'FIXTURE_PAID_NEW_RECORD_CHANGED')
        policies[role] = dict(archive=pin(archive), module_sha256=NONCOHORT_MODULES[role], semantics=semantic,
                              state_sha256=hashlib.sha256(state_raw).hexdigest(), watch=units['watch'])
    return observed, policies


def late_union(baseline, decision):
    expected = copy.deepcopy(baseline['observed'])
    user = copy.deepcopy(baseline['actual_reference_user'])
    user['email'], user['account']['id'] = decision['device'] + '@family.test', decision['tcp_id']
    require(decision['public_key'] not in expected['awg'] and user['email'] not in expected['xray'] and
            decision['tcp_id'] not in {value['account']['id'] for value in expected['xray'].values()} and
            baseline['next_address'] not in expected['awg'].values(), 'FIXTURE_LATE_CLIENT_COLLISION')
    expected['awg'][decision['public_key']] = baseline['next_address']
    expected['xray'][user['email']] = user
    return expected


def late_input_contract(root, retirement, prepared):
    business = load(root / 'business.json')
    with sqlite3.connect(ACCESS.joinpath('access.db').resolve().as_uri() + '?mode=ro', uri=True) as database:
        row = database.execute('SELECT device,wg,tcp,revoked FROM devices WHERE device=?', (business['device'],)).fetchone()
    require(row is not None and row[3] == 0, 'FIXTURE_EXISTING_LATE_IDENTITY_REQUIRED')
    return dict(schema='fc-mesh-chain-late-inputs-v1', producer=pin(Path(__file__).resolve()),
        baseline=pin(root / 'late-baseline.json'), business=pin(root / 'business.json'),
        identity=dict(device=row[0], public_key=row[1], tcp_id=row[2]), archive=prepared['archive'],
        policy_baseline=pin(root / 'noncohort-baseline.json'),
        source_chat_attempt=pin(root / 'retirement/chat-sender-staged.json'),
        source_paid=dict(producer=pin(Path(retirement.__file__).resolve()),
                         terminal_verifier=pin(PAID_TERMINAL_SOURCE),
                         receipt_path=str(root / 'retirement/paid-sender-staged.json'),
                         result='SOURCE_PAID_CYCLE_APPLIED_NOT_CLOSURE'),
        outputs=dict(intent=str(root / 'late-inputs-intent.json'), terminal=str(root / 'late-inputs-terminal.json'),
                     payload=str(root / 'retirement/late-inputs.json')),
        policy='PRESERVE_EXACT_NONCOHORT_BASELINE_ADD_EXACT_EXISTING_BUSINESS_IDENTITY')


def paid_late_context(root, retirement, prepared):
    from scripts.mesh_http_retirement import Budget, read
    contract = json.loads(read(root / 'late-inputs-contract.json'))
    require(contract == late_input_contract(root, retirement, prepared), 'FIXTURE_LATE_PRODUCER_CONTRACT_CHANGED')
    common = json.loads(read(root / 'build-intent.json'))
    manifest = json.loads(read(root / 'manifest.json'))
    require(common['manifest_sha256'] == sha(root / 'manifest.json') and
            manifest['late_inputs_contract'] == pin(root / 'late-inputs-contract.json') and
            manifest['paid_terminal_verifier'] == contract['source_paid']['terminal_verifier'] and
            manifest['source_sha256'] == sha(__file__), 'FIXTURE_LATE_COMMON_BINDING')
    budget = Budget(common['expires_at'])
    budget.remaining()
    receipt = pin(contract['source_paid']['receipt_path'])
    paid = json.loads(read(receipt['path']))
    native = fixture('mesh_transfer_native')
    require(paid['result'] == contract['source_paid']['result'] and paid['source_sha256'] == sha(retirement.__file__) and
            paid['terminal_verifier'] == contract['source_paid']['terminal_verifier'] and
            all(paid[name] == common[name] for name in ('operation', 'manifest_sha256', 'expires_at')) and
            paid['acknowledgements'] == {value[0]: 'applied' for value in native.NODES.values()} and
            set(paid['node_states']) == set(native.NODES) and paid['source_invocation'], 'FIXTURE_PAID_STAGE_BINDING')
    require(retirement.staged_paid_read(root / 'retirement', common['operation'], common['manifest_sha256'],
            common['expires_at'], budget=budget) == paid, 'FIXTURE_PAID_STAGE_LIVE_READBACK')
    require(pin(receipt['path']) == receipt, 'FIXTURE_PAID_STAGE_CHANGED')
    return contract, common, paid, receipt, budget


def wait_after_paid(paid_stage, identity, budget):
    latest = max(state['records'][identity['device']]['decision']['observed_at']
                 for state in paid_stage['node_states'].values())
    require(type(latest) is int and latest <= time.time(), 'FIXTURE_SOURCE_PAID_FUTURE_OBSERVATION')
    while int(time.time()) <= latest:
        time.sleep(min(.05, budget.remaining()))
    budget.remaining()
    return latest


def late_inputs(root):
    guard(root)
    require(not (root / 'late-inputs-intent.json').exists() and not (root / 'late-inputs-intent.json').is_symlink(),
            'FIXTURE_LATE_SNAPSHOT_UNKNOWN_NO_REPLAY')
    baseline = load(root / 'late-baseline.json')
    require(baseline['business'] == pin(root / 'business.json'), 'FIXTURE_LATE_BUSINESS_CHANGED')
    chat_receipt = pin(root / 'retirement/chat-sender-staged.json')
    chat_attempt = load(chat_receipt['path'])
    require(chat_attempt['result'] == 'SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS' and
            type(chat_attempt['source_sequence']) is int and chat_attempt['source_sequence'] > 0,
            'FIXTURE_ACTUAL_SOURCE_CHAT_ATTEMPT_REQUIRED')
    prepared = load(root / 'prepared.json')
    retirement = fixture('mesh_transfer_retirement')
    contract, common, paid_stage, paid_receipt, budget = paid_late_context(root, retirement, prepared)
    require(sha(prepared['archive']['path']) == API_SHA256, 'FIXTURE_ACCEPTED_API')
    sys.path.insert(0, prepared['archive']['path'])
    from control.friends.access import Access
    from control.friends.chat import ChatAccess
    from control.friends import transport_policy
    native = fixture('mesh_transfer_native')
    policy_binding = load(root / 'build-tail-resume-intent.json')['policy_evidence'] if (root / 'build-tail-resume-intent.json').exists() else None
    require(policy_binding is None or pin(policy_binding['path']) == policy_binding, 'FIXTURE_NONCOHORT_EVIDENCE_PIN')
    settled, policies = noncohort_prestate(native, baseline, load(policy_binding['path']) if policy_binding else None,
        paid_stage=paid_stage, identity=contract['identity'], prior_policies=load(contract['policy_baseline']['path']))
    latest = wait_after_paid(paid_stage, contract['identity'], budget)
    write(root / 'late-inputs-intent.json', dict(baseline=pin(root / 'late-baseline.json'),
          source_sha256=sha(__file__), settled=settled, source_chat_attempt=chat_receipt,
          noncohort_policies=policies, policy_evidence=policy_binding, source_paid_attempt=paid_receipt,
          contract=pin(root / 'late-inputs-contract.json'), common=common))
    budget.remaining()
    business_binding = load(root / 'business.json')
    requests, expected, successful = {}, {}, {}
    for role, (node, _) in native.NODES.items():
        paid = transport_policy.snapshot(ACCESS / 'access.db', node, device=business_binding['device'])
        require(len(paid['decisions']) == 1, 'FIXTURE_ONE_ACTUAL_PAID_DECISION')
        decision = paid['decisions'][0]
        require(decision['allowed'] and decision['identity_allowed'] and not decision['cohort'] and
                all(decision[name] == value for name, value in contract['identity'].items()) and
                decision['observed_at'] > latest and
                decision['public_key'] not in {row[1] for row in baseline['nodes'][role]['allocator']['rows']},
                'FIXTURE_LATE_EFFECT_MUST_BE_NEW_VALID_CLIENT')
        requests[role] = dict(device=decision['device'], public_key=decision['public_key'],
                              tcp_id=decision['tcp_id'], paid=paid)
        expected[role] = late_union(baseline['nodes'][role], decision)
        successful[role] = [native.names(role)['tcp']]
    requests['chat'] = ChatAccess(Access(ACCESS / 'access.db')).snapshot()
    prior_members = baseline['mailbox']['members.json']
    require(requests['chat']['public_keys'] and
            requests['chat']['sequence'] > chat_attempt['source_sequence'] and
            requests['chat']['sequence'] > (prior_members['sequence'] if prior_members is not None else 0),
            'FIXTURE_NEW_VALID_CHAT_SEQUENCE_REQUIRED')
    require(pin(chat_receipt['path']) == chat_receipt, 'FIXTURE_SOURCE_CHAT_ATTEMPT_CHANGED')
    expected['chat'] = dict(baseline['mailbox'], **{'members.json': requests['chat']})
    require(pin(paid_receipt['path']) == paid_receipt, 'FIXTURE_SOURCE_PAID_ATTEMPT_CHANGED')
    budget.remaining()
    result = dict(requests=requests, expected=expected, required_successful_units=successful)
    output = write(root / 'retirement/late-inputs.json', result)
    write(root / 'late-inputs-terminal.json', dict(intent=pin(root / 'late-inputs-intent.json'), output=output))
    budget.remaining()
    return dict(result='ACTUAL_LATE_REQUESTS_BOUND_NOT_EXECUTED', receipt=output,
                expires_at=requests['chat']['expires_at'])


def late_deadline(root):
    value = load(root / 'retirement/late-inputs.json')['requests']
    return min([value['chat']['expires_at'], *[decision['valid_until']
        for role in ('RU', 'NL1', 'NL2') for decision in value[role]['paid']['decisions']]])


def project(root, gate, *, readonly=False):
    from scripts import mesh_state_projection as projection
    from scripts import mesh_whole_state as transfer
    journals = Path(gate)
    require((journals / 'pending').is_dir(), 'FIXTURE_ACTUAL_HTTP_HISTORY')
    load_root = root / 'load'
    if readonly:
        require(load_root.is_dir() and not load_root.is_symlink() and
                metadata(load_root) == dict(uid=0, gid=0, mode=0o700), 'FIXTURE_EXISTING_LOAD_ROOT')
    else:
        directory(load_root)
    roots = dict(access=str(ACCESS), restricted=str(RESTRICTED), journals=str(journals),
                 exports=str(root / 'exports'), profile=str(root / 'old-history'), load=str(load_root))
    target = root / 'target'
    mapping = dict(schema=projection.SCHEMA, source_sha256=sha(projection.__file__),
        physical_target='NL1', logical_authority='RU', roots={}, entries={},
        target=dict(root=str(target), machine_id=Path('/etc/machine-id').read_text().strip(),
                    api=dict(root='state/access', notices_export='state/exports/family-connect-events-v1.json',
                             physical_gateway='185.10.158.212')))
    baseline = load(REPO / 'deploy/friends/restricted/ru-state-projection-v1.json')['entries']
    chat_lock = ACCESS / 'chat-sync.lock'
    require(not chat_lock.is_symlink() and chat_lock.is_file() and
            dict(kind='file', **metadata(chat_lock)) == baseline['access/chat-sync.lock']['metadata'],
            'FIXTURE_CHAT_LOCK_EXACT_BASELINE_REQUIRED')
    table_contracts = {
        'access.db': load(REPO / 'deploy/friends/restricted/nl-control-state-contract.json')['observed_production_table_names'],
        'notices.sqlite': ['admins', 'events', 'device_admins', 'revisions', 'edit_operations'],
        'diagnostics.sqlite': ['snapshots'], 'technical-metadata.sqlite': ['device_metadata']}
    database_names = list(table_contracts)
    databases, schemas = {}, {}
    for name in database_names:
        path = ACCESS / name
        with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as database:
            tables = sorted(row[0] for row in database.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        key = 'access/' + name
        require(tables == sorted(table_contracts[name]), 'FIXTURE_REQUIRED_SCHEMA_TABLE_SET:' + name)
        databases[key] = table_contracts[name]
        schemas[key] = transfer.database_readback(path, table_contracts[name],
                          transfer.Budget(time.time() + 120))['schema_sha256']
    additions = {'restricted/coordinator-state': 'history', 'profile/unknown-original.json': 'history',
                 'profile/original-configs': 'history',
                 'journals/operations.lock': 'history',
                 'journals/admission.lock': 'history', 'journals/drain.lock': 'history',
                 'journals/pending': 'history', 'journals/closed': 'fence-evidence'}
    identity = dict(name='root', uid=0, gid=0)
    partitions = {'restricted/gateways': {'nl-amsterdam-2': 'partition'},
                  'restricted/gateways/nl-amsterdam-2': {'issuer.json': 'authoritative', 'directory.json': 'authoritative'},
                  'restricted/renewal-state': {'unknown-original.json': 'authoritative'}}

    def add_entry(key, child, classification):
        require(not child.is_symlink() and (child.is_file() or child.is_dir()), 'FIXTURE_PROJECTION_TYPE:' + key)
        attributes = dict(kind='directory' if child.is_dir() else 'file', **metadata(child))
        if key in partitions:
            classification = 'partition'
        entry = dict(role='native-transfer-' + key.split('/')[0], source=str(child), producer='installed-native-runtime',
            barrier='six-actual-retirement-proofs', source_identity=identity, target_identity=identity,
            required=True, metadata=attributes)
        if key == 'load/snapshot.json':
            require(attributes == dict(kind='file', uid=994, gid=982, mode=0o644), 'FIXTURE_HISTORICAL_LOAD_METADATA')
            entry.update({'class': 'retain-source'}, destination=None, disposition='retain-source',
                producer='synthetic-historical-fixture-only', freshness='HISTORICAL_NOT_CURRENT',
                source_identity=dict(name='fc-load', uid=994, gid=982),
                target_identity=dict(name='fc-load', uid=993, gid=980), imported_current_sample=False,
                new_producer=load(root / 'staged-inputs.json')['load_publisher'])
            mapping['entries'][key] = entry
            return
        if classification == 'partition':
            expected = partitions.get(key)
            require(expected is not None and child.is_dir() and {path.name for path in child.iterdir()} == set(expected),
                    'FIXTURE_EXPLICIT_PARTITION_REQUIRED:' + key)
            entry.update({'class': 'partition'}, destination=None, disposition='partition')
            mapping['entries'][key] = entry
            for name, kind in sorted(expected.items()):
                add_entry(key + '/' + name, child / name, kind)
            return
        if classification not in projection.TRANSFERS:
            require(classification in ('runtime', 'fence-evidence', 'retain-source'),
                    'FIXTURE_NONAUTHORITY_CONTRACT_REQUIRED:' + key)
            entry.update({'class': classification}, destination=None, disposition='retain-source')
            if classification == 'runtime':
                entry.update(runtime_input_sha256=hashlib.sha256(canonical(load(root / 'prepared.json')['runtime'])).hexdigest(),
                             runtime_delivery='SEPARATE_VERIFIED_PACKAGE_REQUIRED')
        else:
            require(not child.is_dir() or classification == 'history', 'FIXTURE_DYNAMIC_NONHISTORY_DIRECTORY:' + key)
            destination = ('history/' if classification == 'history' else 'state/') + key
            entry.update({'class': classification}, destination=destination, target_metadata=attributes,
                content=dict(kind='sqlite' if key in databases else 'opaque'))
            if child.is_dir():
                entry.update(completeness='recursive-final-inventory',
                    descendant_modes=dict(directory=[0o700, 0o750, 0o755], file=[0o600, 0o640, 0o644]))
        mapping['entries'][key] = entry

    for label, spelling in roots.items():
        source = Path(spelling)
        mapping['roots'][label] = dict(source=spelling, metadata=dict(kind='directory', **metadata(source)))
        for child in sorted(source.iterdir()):
            key = label + '/' + child.name
            if any(child.name == name + suffix for name in database_names for suffix in ('-wal', '-shm')):
                continue
            require(key in baseline or key in additions, 'FIXTURE_UNCLASSIFIED_SOURCE_CHILD:' + key)
            classification = additions.get(key, baseline.get(key, {}).get('class'))
            add_entry(key, child, classification)
    projection.validate(mapping, roots, databases)
    return roots, mapping, databases, schemas


def step_files(source):
    files = {str(Path('/usr/bin/python3.14')): PYTHON_SHA256, str(source): sha(source),
             str(PAID_TERMINAL_SOURCE): sha(PAID_TERMINAL_SOURCE)}
    for path in sorted((REPO / 'scripts').glob('mesh_*.py')):
        files[str(path)] = sha(path)
    files[str(REPO / 'control/capture_receiver.py')] = sha(REPO / 'control/capture_receiver.py')
    return files


def step(component_plan, source, run, status, success):
    return dict(plan={name: component_plan[name] for name in ('path', 'sha256')}, files=step_files(source),
                source_sha256=sha(source), run=run, status=status, success_result=success)


def closure_pin_audit(files, changed_paths):
    mutable = {str(Path(path).resolve()) for path in changed_paths}
    intersection = sorted(path for path in files if str(Path(path).resolve()) in mutable)
    require(not intersection, 'FIXTURE_POST_CLOSE_PIN_COLLISION:' + ','.join(intersection))
    return dict(result='PINNED_COMPONENT_PATHS_DISJOINT_FROM_CLOSURE_WRITES',
                pinned_paths=sorted(files), changed_paths=sorted(mutable), intersection=intersection)


def tail_resume_inventory(root, operation_id, binding, authority_root):
    from scripts.mesh_http_retirement import read
    require(set(binding) == {'path', 'sha256'} and hashlib.sha256(read(binding['path'])).hexdigest() == binding['sha256'],
            'FIXTURE_TAIL_INVENTORY_PIN')
    tail = json.loads(read(binding['path']))
    require(set(tail) == {'schema', 'root', 'operation', 'original_inventory', 'prior_recovery', 'policy_evidence',
                         'authority', 'no_late_effects'} and
            tail['schema'] == 'fc-mesh-chain-post-config-tail-v1' and tail['root'] == str(root) and
            tail['operation'] == operation_id, 'FIXTURE_TAIL_INVENTORY_SCOPE')
    require(tail['no_late_effects'] == dict.fromkeys(TAIL_RESUME_ABSENT, True) and
            all(not (root / name).exists() and not (root / name).is_symlink() for name in TAIL_RESUME_ABSENT),
            'FIXTURE_TAIL_LATER_EFFECTS')
    require(tail['authority'] == dict(uid=0, gid=0, mode=0o700, children=[]) and
            authority_root.is_dir() and not authority_root.is_symlink() and
            metadata(authority_root) == dict(uid=0, gid=0, mode=0o700) and not list(authority_root.iterdir()) and
            not authority_root.parent.is_symlink() and metadata(authority_root.parent) == dict(uid=0, gid=0, mode=0o700) and
            list(authority_root.parent.iterdir()) == [authority_root], 'FIXTURE_TAIL_AUTHORITY_NOT_EMPTY')
    for name in ('original_inventory', 'prior_recovery', 'policy_evidence'):
        value = tail[name]
        require(set(value) == {'path', 'sha256'} and hashlib.sha256(read(value['path'])).hexdigest() == value['sha256'] and
                metadata(value['path']) == dict(uid=0, gid=0, mode=0o600), 'FIXTURE_TAIL_RETAINED_PIN:' + name)
    require(tail['original_inventory']['path'] == str(root / 'post-config-inventory.json') and
            tail['prior_recovery']['path'] == str(root / 'build-config-resume-intent.json') and
            tail['policy_evidence']['path'] == str(root / 'noncohort-policy.json'), 'FIXTURE_TAIL_RETAINED_PATH')
    prior = json.loads(read(tail['prior_recovery']['path']))
    source = prior['recovery_source']
    require(set(prior) == {'original_intent', 'original_source', 'recovery_source', 'inventory', 'operation',
                          'engine_reference', 'source_chat_attempt', 'normal_config', 'native_preflight', 'scope'} and
            prior['original_intent'] == pin(root / 'build-preparation-intent.json') and
            prior['original_source'] == pin(root / 'inputs/source/final-builder.py') and
            prior['inventory'] == tail['original_inventory'] and prior['operation'] == operation_id and
            prior['source_chat_attempt'] == pin(root / 'retirement/chat-sender-staged.json') and
            prior['normal_config'] == pin(root / 'normal-config.json') and
            prior['scope'] == 'VALIDATED_POST_CONFIG_ONLY_NO_PREPARATION_OR_CHAT_REPLAY' and
            source['path'] == str(root / 'inputs/source' / ('build-config-resume-' + source['sha256'] + '.py')) and
            hashlib.sha256(read(source['path'])).hexdigest() == source['sha256'] and
            metadata(source['path']) == dict(uid=0, gid=0, mode=0o600) and
            prior['native_preflight']['source_sha256'] == source['sha256'] and
            prior['native_preflight']['observation']['result'] == 'NATIVE_READONLY_PREFLIGHT' and
            prior['native_preflight']['observation']['mutation_authorized'] is False,
            'FIXTURE_TAIL_PRIOR_RECOVERY_CHANGED')
    require(set((root / 'inputs/source').glob('build-config-resume-*.py')) == {Path(source['path'])} and
            not list((root / 'inputs/source').glob('build-tail-resume-*.py')), 'FIXTURE_TAIL_UNKNOWN_ATTEMPT')
    return tail


def config_resume_inventory(root, operation_id, engine_reference, binding, authority_root, *, tail_binding=None):
    from scripts.mesh_http_retirement import read
    require(binding is not None and set(binding) == {'path', 'sha256'}, 'FIXTURE_CONFIG_RESUME_INVENTORY_REQUIRED')
    raw = read(binding['path'])
    require(hashlib.sha256(raw).hexdigest() == binding['sha256'], 'FIXTURE_CONFIG_RESUME_INVENTORY_PIN')
    snapshot = json.loads(raw)
    require(set(snapshot) == {'schema', 'root', 'operation', 'engine_reference', 'files', 'authority_parent',
                             'authority_absent', 'no_late_effects'} and
            snapshot['schema'] == 'fc-mesh-chain-post-config-v1' and snapshot['root'] == str(root) and
            snapshot['operation'] == operation_id and snapshot['engine_reference'] == pin(engine_reference),
            'FIXTURE_CONFIG_RESUME_SCOPE')
    require(snapshot['no_late_effects'] == dict.fromkeys(CONFIG_RESUME_ABSENT, True) and snapshot['authority_absent'] is True and
            snapshot['authority_parent'] == dict(uid=0, gid=0, mode=0o700), 'FIXTURE_CONFIG_RESUME_ORIGINAL_BOUNDARY')
    if tail_binding is not None:
        tail = tail_resume_inventory(root, operation_id, tail_binding, authority_root)
        require(tail['original_inventory'] == binding and
                load(tail['prior_recovery']['path'])['engine_reference'] == pin(engine_reference), 'FIXTURE_TAIL_ORIGINAL_BINDING')
    else:
        require(all(not (root / name).exists() and not (root / name).is_symlink() for name in CONFIG_RESUME_ABSENT),
                'FIXTURE_CONFIG_RESUME_LATER_EFFECTS')
        require(not authority_root.exists() and not authority_root.is_symlink() and
                authority_root.parent.is_dir() and not authority_root.parent.is_symlink() and
                metadata(authority_root.parent) == snapshot['authority_parent'] and
                not list(authority_root.parent.iterdir()), 'FIXTURE_CONFIG_RESUME_AUTHORITY_STATE')
    names = {'build-preparation-intent.json', 'inputs/source/final-builder.py', 'prepared.json', 'configured.json',
             'native-runtime.json', 'staged-inputs.json', 'business.json', 'late-baseline.json', 'load/snapshot.json',
             'retirement/readiness.json', 'retirement/chat-sender-intent.json', 'retirement/chat-sender-staged.json',
             'retirement/ssh-clock-anchor.json', 'normal-api-template.json', 'normal-config.json',
             'inputs/target-node.json', 'inputs/target-coordinator.json'}
    prior = json.loads(read(root / 'build-preparation-intent.json'))
    source = prior['source']
    require(source['path'] == str(root / 'inputs/source/final-builder.py') and sha(source['path']) == source['sha256'] and
            prior['prepared'] == pin(root / 'prepared.json') and prior['staged'] == pin(root / 'staged-inputs.json'),
            'FIXTURE_CONFIG_RESUME_ORIGINAL_INTENT')
    prefix = 'build-resume-' + source['sha256']
    prior_resume = root / (prefix + '.intent.json')
    prior_source = root / 'inputs/source' / (prefix + '.py')
    require(set(root.glob('build-resume-*.intent.json')) <= {prior_resume} and
            set((root / 'inputs/source').glob('build-resume-*.py')) <= {prior_source} and
            prior_resume.exists() == prior_source.exists(), 'FIXTURE_CONFIG_RESUME_PRIOR_ATTEMPTS')
    if prior_resume.exists():
        names.update((str(prior_resume.relative_to(root)), str(prior_source.relative_to(root))))
        require(json.loads(read(prior_resume)) == dict(original_intent=pin(root / 'build-preparation-intent.json'),
            source=pin(prior_source), engine_reference=pin(engine_reference), scope='PRE_BASELINE_ONLY_NO_LATER_EFFECTS') and
            sha(prior_source) == source['sha256'], 'FIXTURE_CONFIG_RESUME_PRIOR_SOURCE')
    readiness = json.loads(read(root / 'retirement/readiness.json'))
    original_names = {hashlib.sha256(path.encode()).hexdigest() for path in readiness['extra']['files']
                      if Path(path).name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json')}
    require(len(original_names) == 3 and {path.name for path in (root / 'old-history/original-configs').iterdir()} == original_names,
            'FIXTURE_CONFIG_RESUME_ORIGINAL_CONFIGS')
    names.update('old-history/original-configs/' + name for name in original_names)
    require(set(snapshot['files']) == {str(root / name) for name in names}, 'FIXTURE_CONFIG_RESUME_EXACT_FILES')
    for spelling, expected in snapshot['files'].items():
        path = Path(spelling)
        attributes = dict(uid=994, gid=982, mode=0o644) if path == root / 'load/snapshot.json' else dict(uid=0, gid=0, mode=0o600)
        require(set(expected) == {'sha256', 'uid', 'gid', 'mode'} and
                {key: expected[key] for key in attributes} == metadata(path) == attributes and
                not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1 and
                sha(path) == expected['sha256'], 'FIXTURE_CONFIG_RESUME_FILE_CHANGED:' + spelling)
    baseline = json.loads(read(root / 'late-baseline.json'))
    require(baseline['reference'] == snapshot['engine_reference'] and baseline['business'] == pin(root / 'business.json'),
            'FIXTURE_CONFIG_RESUME_BASELINE_CHANGED')
    return snapshot


def config_resume_chat(root, retirement, budget):
    stage_root = root / 'retirement'
    readiness = load(stage_root / 'readiness.json')
    staged = load(stage_root / 'chat-sender-staged.json')
    require(readiness['source_sha256'] == staged['source_sha256'] == sha(retirement.__file__) and
            readiness['clock_anchor'] == pin(stage_root / 'ssh-clock-anchor.json') and
            staged['result'] == 'SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS' and
            staged['publication'] == 'UNKNOWN_NOT_ACKNOWLEDGED' and
            staged['intent'] == pin(stage_root / 'chat-sender-intent.json'), 'FIXTURE_CONFIG_RESUME_CHAT_BINDING')
    retirement.ssh.clock_anchor_read(readiness['clock_anchor'])
    retirement.manual_chat_lock(stage_root, staged['held_lock'])
    current = retirement.chat_source_state(budget)
    require(current['sequence'] == staged['source_sequence'] == staged['final']['sequence'] and
            current['runtime'] == staged['final']['runtime'] and
            retirement.sender.profile(current['unit']) == retirement.sender.profile(staged['final']['unit']) and
            all(current['unit'][key] == staged['final']['unit'][key]
                for key in ('InvocationID', 'ActiveState', 'SubState', 'MainPID')) and
            current['unit']['InvocationID'] == staged['source_invocation'] and
            not current['group']['populated'] and not current['group']['processes'] and
            current['outcome'] == staged['final']['outcome'], 'FIXTURE_CONFIG_RESUME_CHAT_CHANGED')
    budget.remaining()
    return dict(staged, receipt=pin(stage_root / 'chat-sender-staged.json'))


def build_configuration_file(path, value, *, readonly=False):
    if not readonly:
        return write(path, value)
    from scripts.mesh_http_retirement import read
    require(read(path) == canonical(value) and metadata(path) == dict(uid=0, gid=0, mode=0o600),
            'FIXTURE_CONFIG_RESUME_RECONSTRUCTION:' + str(path))
    return pin(path)


def chat_enrollment_bindings(root, retirement, operation, attempt):
    require(attempt['operation'] == operation, 'FIXTURE_CHAT_ENROLLMENT_OPERATION')
    sessions = attempt['sender_sessions']
    require(isinstance(sessions, list) and len(sessions) == 1 and
            re.fullmatch('[a-zA-Z0-9]{1,24}', sessions[0]['target']['session']),
            'FIXTURE_CHAT_ENROLLMENT_COHORT')
    target = sessions[0]['target']
    identifier = target['session']
    require(isinstance(attempt['enrollments'], dict) and set(attempt['enrollments']) == {identifier},
            'FIXTURE_CHAT_ENROLLMENT_COHORT')
    binding = attempt['enrollments'][identifier]
    expected_root = root / ('chat-session-' + identifier)
    require(set(binding) == {'path', 'sha256'} and binding['path'] == str(expected_root / 'enrolled.json') and
            sessions[0]['enrollment'] == binding, 'FIXTURE_CHAT_ENROLLMENT_PATH')
    source = pin(Path(retirement.ssh.__file__).resolve())
    observed = retirement.ssh.enrollment_read(binding, operation)
    require(observed['operation'] == operation and observed['participant'] == 'NL1' and
            observed['source_sha256'] == source['sha256'] and
            observed['capture_plan']['receiver_schema'] == retirement.ssh.MAILBOX_SCHEMA and
            observed['capture_plan']['target'] == target, 'FIXTURE_CHAT_ENROLLMENT_TARGET')
    intent = observed['intent']
    require(set(intent) == {'path', 'sha256'} and intent['path'] == str(expected_root / 'intent.json') and
            pin(intent['path']) == intent and pin(binding['path']) == binding and
            pin(source['path']) == source, 'FIXTURE_CHAT_ENROLLMENT_CHANGED')
    return {entry['path']: entry['sha256'] for entry in (source, intent, binding)}


def build(root, operation_id, engine_reference, *, resume=False, config_resume=None, tail_resume=None):
    guard(root)
    from scripts import mesh_transfer_operation as composer
    from scripts import mesh_successor_admission as admission
    from scripts import mesh_whole_state as transfer
    from scripts import mesh_normal_target as target
    from scripts import mesh_closure_proof as closure
    require(not (resume and (config_resume is not None or tail_resume is not None)) and
            not (config_resume is not None and tail_resume is not None), 'FIXTURE_BUILD_RESUME_MODE')
    if tail_resume is not None:
        tail_snapshot = tail_resume_inventory(root, operation_id, tail_resume, admission.AUTHORITY_ROOT)
        config_resume = tail_snapshot['original_inventory']
    resume_budget = transfer.Budget(time.time() + 120) if config_resume is not None else None
    prepared = load(root / 'prepared.json')
    configured = configured_nodes(root)
    inputs = preparation_inputs(root)
    staged = load(root / 'staged-inputs.json')
    require(staged['prepared_inputs'] == inputs and sha(staged['source']['path']) == staged['source']['sha256'],
            'FIXTURE_STAGING_PROVENANCE_CHANGED')
    intent_path = root / 'build-preparation-intent.json'
    if config_resume is not None:
        resume_snapshot = config_resume_inventory(root, operation_id, engine_reference, config_resume, admission.AUTHORITY_ROOT,
                                                  tail_binding=tail_resume)
        inputs.update({path: value['sha256'] for path, value in resume_snapshot['files'].items()})
        inputs[config_resume['path']] = config_resume['sha256']
        if tail_resume is not None:
            for binding in (tail_resume, tail_snapshot['prior_recovery'], tail_snapshot['policy_evidence'],
                            load(tail_snapshot['prior_recovery']['path'])['recovery_source']):
                inputs[binding['path']] = binding['sha256']
        resume_budget.remaining()
    elif intent_path.exists():
        require(resume, 'FIXTURE_BUILD_UNKNOWN_NO_REPLAY')
        prior = load(intent_path)
        require(prior['prepared'] == pin(root / 'prepared.json') and prior['staged'] == pin(root / 'staged-inputs.json') and
                prior['source']['path'] == str(root / 'inputs/source/final-builder.py') and
                sha(prior['source']['path']) == prior['source']['sha256'], 'FIXTURE_BUILD_PREFLIGHT_RESUME_BINDING')
        require(not any((root / name).exists() for name in ('late-baseline.json', 'load', 'retirement',
            'build-intent.json', 'manifest.json', 'normal-api-template.json', 'target-node.json', 'target-coordinator.json',
            'normal-config.json', 'runtime-plan.json', 'delivery-plan.json', 'delivery', 'operation-plan.json',
            'capture-template.json', 'capture-plan.json', 'captured', 'delivered', 'runtime', 'target', 'operation',
            'runtime-stage-intent.json', 'runtime-staged.json', 'built.json', 'late-inputs-intent.json',
            'late-inputs-terminal.json', 'old-history/original-configs')), 'FIXTURE_BUILD_BEYOND_READONLY_PREFLIGHT')
    else:
        require(not resume, 'FIXTURE_BUILD_PREFLIGHT_NO_INTENT')
    imports = load(NATIVE / 'sender-runtime-contract.json')['imports']
    crypto = load(NATIVE / 'additional-crypto-bindings.json')['files']
    require(len(imports) == 256 and len(crypto) == 101, 'FIXTURE_INSTALLED_IMPORT_SET')
    runtime_inputs = {binding['path']: binding['sha256'] for binding in imports.values()}
    runtime_inputs.update({path: binding['sha256'] for path, binding in crypto.items()})
    venv_configuration = ACCESS / 'venv/pyvenv.cfg'
    require(venv_configuration.read_text() ==
            'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n' and
            BUSINESS_PYTHON.resolve() == Path('/usr/bin/python3.14'), 'FIXTURE_CANONICAL_VENV_BINDING')
    runtime_inputs.update({str(BUSINESS_PYTHON.resolve()): PYTHON_SHA256,
                          str(venv_configuration): sha(venv_configuration)})
    for path, checksum in runtime_inputs.items():
        require(sha(path) == checksum, 'FIXTURE_OPERATIONAL_IMPORT_CHANGED:' + path)
    retirement = fixture('mesh_transfer_retirement')
    paid_terminal = pin(PAID_TERMINAL_SOURCE)
    inputs[paid_terminal['path']] = paid_terminal['sha256']
    closure_paths = [str(retirement.static.BASE / name) for name in
                     retirement.static.SOURCES | retirement.static.ALTERNATE_SOURCES]
    expected_extra = [str(retirement.SERIALIZER), str(retirement.SERIALIZED_PROBE),
                      *[str(retirement.RENEWAL / name) for name in
                        ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json')]]
    closure_paths.extend(expected_extra)
    component_files = step_files(Path(__file__).resolve()) | runtime_inputs | inputs
    pin_audit = closure_pin_audit(component_files, closure_paths)
    if config_resume is not None:
        native_preflight = json.loads(command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'preflight', '--root', root],
                                            timeout=resume_budget.remaining()))
        require(native_preflight['result'] == 'NATIVE_READONLY_PREFLIGHT' and native_preflight['mutation_authorized'] is False,
                'FIXTURE_CONFIG_RESUME_NATIVE_PREFLIGHT')
        resume_budget.remaining()
        command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'crypto-check', '--root', root],
                timeout=resume_budget.remaining())
        resume_budget.remaining()
    elif resume:
        final_source = retained(root / 'inputs/source' / ('build-resume-' + sha(__file__) + '.py'), Path(__file__).read_bytes())
        retained(root / ('build-resume-' + sha(__file__) + '.intent.json'), dict(original_intent=pin(intent_path),
            source=final_source, engine_reference=pin(engine_reference), scope='PRE_BASELINE_ONLY_NO_LATER_EFFECTS'))
    else:
        final_source = verified_copy(Path(__file__), root / 'inputs/source/final-builder.py', sha(__file__))
        write(intent_path, dict(prepared=pin(root / 'prepared.json'), staged=pin(root / 'staged-inputs.json'), source=final_source))
    retirement_root = root / 'retirement'
    historical = root / 'load/snapshot.json'
    if config_resume is not None:
        readiness = load(retirement_root / 'readiness.json')
        require(set(readiness['extra']['files']) == set(expected_extra), 'FIXTURE_CLOSURE_WRITE_SET_CHANGED')
        for spelling in readiness['extra']['files']:
            if Path(spelling).name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json'):
                require(sha(spelling) == sha(root / 'old-history/original-configs' / hashlib.sha256(spelling.encode()).hexdigest()),
                        'FIXTURE_CONFIG_RESUME_NATIVE_CONFIG_CHANGED')
        chat_attempt = config_resume_chat(root, retirement, resume_budget)
    else:
        command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'crypto-check', '--root', root])
        command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'late-baseline', '--root', root,
                 '--engine-reference', engine_reference])
        directory(historical.parent)
        write(historical, dict(schema=1, synthetic_fixture=True, freshness='HISTORICAL_NOT_CURRENT',
            sampled_at=int(time.time()) - 3600, nodes={role: dict(sampled_at=int(time.time()) - 3600,
            historical_fixture_only=True) for role in ('RU', 'NL1', 'NL2')}), mode=0o644)
        os.chown(historical, 994, 982)
        with historical.open('rb') as stream:
            os.fsync(stream.fileno())
        readiness = retirement.prepare(retirement_root, root / 'inputs/renewal', operation=operation_id)
        require(set(readiness['extra']['files']) == set(expected_extra), 'FIXTURE_CLOSURE_WRITE_SET_CHANGED')
        originals = directory(root / 'old-history/original-configs')
        for spelling in readiness['extra']['files']:
            path = Path(spelling)
            if path.name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json'):
                verified_copy(path, originals / hashlib.sha256(spelling.encode()).hexdigest(), sha(path))
        chat_attempt = retirement.stage_chat_sender(retirement_root, operation_id)
    require(chat_attempt['result'] == 'SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS' and
            chat_attempt['operation'] == operation_id and
            chat_attempt['receipt'] == pin(retirement_root / 'chat-sender-staged.json'),
            'FIXTURE_SOURCE_CHAT_STAGE_RECEIPT')
    inputs.update(chat_enrollment_bindings(retirement_root, retirement, operation_id, chat_attempt))
    roots, mapping, databases, schemas = project(root, NATIVE / 'http-gate', readonly=config_resume is not None)
    projection_pin = hashlib.sha256(canonical(mapping)).hexdigest()
    mapping_template = build_configuration_file(root / 'normal-api-template.json', dict(schema='fc-mesh-normal-api-mapping-v1',
        activation_permitted=False, operation=operation_id, plan_sha256=None, capture_sha256=None,
        projection_sha256=projection_pin, **mapping['target']['api'], derived_exports={}), readonly=config_resume is not None)
    prefix = 'fc-mesh-successor-native'
    barrier = [prefix + '-' + name for name in ('api.service', 'chat.timer', 'chat.service',
                                               'directory.timer', 'directory.service')]
    target_root = Path(mapping['target']['root'])
    runtime_root = root / 'runtime'
    native = load(root / 'inputs/installed-node-template.json')
    native.pop('snapshot_target', None)
    native.update(live=str(target_root / 'state/restricted'), state=str(target_root / 'state/restricted/renewal-state'),
                  database=str(target_root / 'state/access/access.db'), anchor=str(target_root / 'state/restricted/anchor.pub'),
                  anchor_sha256=load(root / 'business.json')['anchor_sha256'], service_units=barrier,
                  gateway_ids=load(root / 'business.json')['gateway_ids'], gateway_slot='RU',
                  api_archive=str(root / 'inputs/maintenance-api.pyz'),
                  api_sha256=load(root / 'native-runtime.json')['archive']['sha256'])
    native_pin = build_configuration_file(root / 'inputs/target-node.json', native, readonly=config_resume is not None)
    nodes = configured['nodes']
    coordinator_pin = build_configuration_file(root / 'inputs/target-coordinator.json', dict(schema=2, node_config=native_pin['path'],
        coordinator_state=str(target_root / 'history/restricted/coordinator-state'),
        nl_source_sha256=nodes['NL']['source_sha256'], ssh=nodes['NL']['ssh'],
        secondary={key: nodes['NL2'][key] for key in ('source_sha256', 'ssh')}, approved_leaf_crl_schedule=True),
        readonly=config_resume is not None)
    runtime_config = target.prepare_configuration(root / 'normal-config.json', root=runtime_root,
        target_root=target_root, mapping_template=Path(mapping_template['path']), archive=Path(prepared['archive']['path']),
        runtime_files={name: Path(binding['path']) for name, binding in prepared['runtime'].items()},
        node_config=Path(native_pin['path']), coordinator_config=Path(coordinator_pin['path']),
        tls=dict(root=str(root / 'inputs/tls'), certificate=str(root / 'inputs/tls/fullchain.pem'),
                 private_key=str(root / 'inputs/tls/privkey.pem'), bind='127.0.0.1', probe_host='127.0.0.1',
                 server_name='localhost', port=8443),
        publishers=staged['publishers'], successor_receiver=staged['receivers']['successor_receiver'],
        api_bindings=staged['receivers']['api_bindings'], load_publisher=staged['load_publisher'],
        native_archive=root / 'inputs/maintenance-api.pyz', operational_files=runtime_inputs,
        read_checks=[dict(path=str(target_root / 'state/access/access.db'), identity=dict(name='root', uid=0, gid=0))],
        python=str(BUSINESS_PYTHON), unit_prefix=prefix, restricted_dir='state/restricted', cycle_seconds=600)
    if config_resume is not None:
        require(config_resume_inventory(root, operation_id, engine_reference, config_resume, admission.AUTHORITY_ROOT,
                                        tail_binding=tail_resume) == resume_snapshot,
                'FIXTURE_CONFIG_RESUME_SNAPSHOT_CHANGED')
        config_resume_chat(root, retirement, resume_budget)
        resume_budget.remaining()
        if tail_resume is not None:
            require(tail_resume_inventory(root, operation_id, tail_resume, admission.AUTHORITY_ROOT) == tail_snapshot,
                    'FIXTURE_TAIL_INVENTORY_CHANGED')
            noncohort_prestate(fixture('mesh_transfer_native'), load(root / 'late-baseline.json'),
                               load(tail_snapshot['policy_evidence']['path']))
        prefix = 'build-tail-resume' if tail_resume is not None else 'build-config-resume'
        final_source = verified_copy(Path(__file__), root / 'inputs/source' / (prefix + '-' + sha(__file__) + '.py'), sha(__file__))
        intent_path = root / (prefix + '-intent.json')
        recovery_record = dict(original_intent=pin(root / 'build-preparation-intent.json'),
            original_source=pin(root / 'inputs/source/final-builder.py'), recovery_source=final_source,
            inventory=config_resume, operation=operation_id, engine_reference=pin(engine_reference),
            source_chat_attempt=chat_attempt['receipt'], normal_config=runtime_config,
            native_preflight=dict(source_sha256=sha(__file__), observation=native_preflight),
            scope='VALIDATED_POST_CONFIG_ONLY_NO_PREPARATION_OR_CHAT_REPLAY')
        if tail_resume is not None:
            recovery_record.update(tail_inventory=tail_resume, prior_recovery=tail_snapshot['prior_recovery'],
                                   policy_evidence=tail_snapshot['policy_evidence'],
                                   scope='VALIDATED_EMPTY_TAIL_ONLY_NO_PREPARATION_OR_CHAT_REPLAY')
        write(intent_path, recovery_record)
        inputs[final_source['path']] = final_source['sha256']
        inputs[str(intent_path)] = sha(intent_path)
        resume_budget.remaining()
    directory(admission.AUTHORITY_ROOT.parent)
    directory(admission.AUTHORITY_ROOT)
    if resume_budget is not None:
        resume_budget.remaining()
    _, policies = noncohort_prestate(fixture('mesh_transfer_native'), load(root / 'late-baseline.json'))
    policy_baseline = write(root / 'noncohort-baseline.json', policies)
    producer_contract = write(root / 'late-inputs-contract.json', late_input_contract(root, retirement, prepared))
    inputs[policy_baseline['path']] = policy_baseline['sha256']
    inputs[producer_contract['path']] = producer_contract['sha256']
    manifest = dict(prepared=pin(root / 'prepared.json'), configured=pin(root / 'configured.json'),
                    native_runtime=pin(root / 'native-runtime.json'), staged=pin(root / 'staged-inputs.json'),
                    normal_config=runtime_config, projection_sha256=projection_pin,
                    paid_terminal_verifier=paid_terminal,
                    late_inputs_contract=producer_contract, engine_reference=pin(engine_reference),
                    historical_load=dict(**pin(historical), metadata=metadata(historical), disposition='RETAIN_SOURCE_NOT_CURRENT'),
                    prepared_inputs=dict(inputs), operational_imports=runtime_inputs, closure_pin_audit=pin_audit,
                    source_chat_attempt=chat_attempt['receipt'],
                    preparation_source=prepared['preparation_source'], build_preparation=pin(intent_path),
                    final_source=final_source, source_sha256=sha(__file__))
    manifest_sha256 = hashlib.sha256(canonical(manifest)).hexdigest()
    write(root / 'manifest.json', manifest)
    expires = int(time.time()) + 600
    write(root / 'build-intent.json', dict(operation=operation_id, manifest_sha256=manifest_sha256, expires_at=expires))
    require(pin(PAID_TERMINAL_SOURCE) == paid_terminal ==
            load(producer_contract['path'])['source_paid']['terminal_verifier'], 'FIXTURE_PAID_TERMINAL_SOURCE_CHANGED')
    paid_attempt = retirement.stage_paid_sender(retirement_root, operation_id, manifest_sha256, expires)
    require(paid_attempt['result'] == 'SOURCE_PAID_CYCLE_APPLIED_NOT_CLOSURE' and
            paid_attempt['terminal_verifier'] == paid_terminal and
            paid_attempt['receipt'] == pin(retirement_root / 'paid-sender-staged.json'), 'FIXTURE_SOURCE_PAID_STAGE_RECEIPT')
    transfer.Budget(expires).remaining()
    command([BUSINESS_PYTHON, '-I', '-B', Path(__file__), 'late-inputs', '--root', root],
            timeout=transfer.Budget(expires).remaining())
    late_bindings = {str(path): sha(path) for path in (root / 'build-intent.json', root / 'late-inputs-intent.json',
        root / 'late-inputs-terminal.json', retirement_root / 'late-inputs.json', retirement_root / 'paid-sender-staged.json',
        retirement_root / 'paid-sender-intent.json', retirement_root / 'paid-witnesses-ready.json')}
    require(set(paid_attempt['witness_ready']) == set(fixture('mesh_transfer_native').NODES), 'FIXTURE_PAID_WITNESS_COHORT')
    for binding in paid_attempt['witness_ready'].values():
        require(binding == pin(binding['path']), 'FIXTURE_PAID_WITNESS_PIN')
        late_bindings[binding['path']] = binding['sha256']
    transfer.Budget(expires).remaining()
    actual = retirement.build(retirement_root, operation_id, manifest_sha256, expires)
    common = dict(schema=composer.SCHEMA, operation=operation_id, manifest_sha256=manifest_sha256,
                  expires_at=expires, participants=actual['participants'])
    capture = dict(schema='fc-mesh-whole-state-plan-v2', operation=operation_id, manifest_sha256=manifest_sha256,
        expires_at=expires, old_owner='RU', new_owner='NL1', source_sha256=sha(transfer.__file__),
        retirement_sha256=sha(REPO / 'scripts/mesh_http_retirement.py'), contract_sha256=sha(transfer.CONTRACT),
        roots=roots, databases=databases, database_schemas=schemas, registry_tables=databases['access/access.db'],
        projection=mapping, projection_sha256=projection_pin, proofs=actual['proof_bindings'],
        http_pending_relative='journals/pending')
    require(all(binding['sha256'] is None for binding in capture['proofs'].values()), 'FIXTURE_PROOF_HASHES_MUST_BE_EMPTY')
    capture_template = write(root / 'capture-template.json', capture)
    final_capture = root / 'capture-plan.json'
    finalizer = retirement.bind_capture(actual, Path(capture_template['path']), final_capture)
    child = dict(common, source_sha256=sha(target.__file__), pinnedconfigs=dict(normal_target=runtime_config))
    runtime_plan = write(root / 'runtime-plan.json', child)
    runtime_argv = ['/usr/bin/python3.14', '-I', '-B', str(Path(target.__file__).resolve()),
                    '--plan', runtime_plan['path'], '--plan-sha256', runtime_plan['sha256']]
    delivery = dict(common, source_sha256=sha(__file__), capture_template=capture_template,
                    capture_plan=str(final_capture), captured=str(root / 'captured'), delivered=str(root / 'delivered'),
                    state_root=str(directory(root / 'delivery')))
    delivery_plan = write(root / 'delivery-plan.json', delivery)
    delivery_argv = ['/usr/bin/python3.14', '-I', '-B', str(Path(__file__).resolve()),
                     '--plan', delivery_plan['path'], '--plan-sha256', delivery_plan['sha256']]
    plan = dict(common, source_sha256=sha(composer.__file__), sources={name: sha(REPO / 'scripts' / name)
        for name in composer.SOURCES}, state_root=str(root / 'operation'),
        capture=dict(template=capture_template, plan_path=str(final_capture), output=str(root / 'captured'),
                     delivered=str(root / 'delivered')),
        steps=dict(closure=step(finalizer, Path(closure.__file__), finalizer['run'], finalizer['status'],
                                'CAPTURE_PLAN_FINALIZED'),
                   delivery=step(delivery_plan, Path(__file__).resolve(), delivery_argv + ['deliver'],
                                 delivery_argv + ['delivery-status'], 'DELIVERED_VERIFIED')),
        admission=dict(source_sha256=sha(admission.__file__), authority_root=str(admission.AUTHORITY_ROOT),
            live_fence_max_age_seconds=30,
            runtime=step(runtime_plan, Path(target.__file__), runtime_argv + ['bind'],
                         runtime_argv + ['readiness'], 'READY_INACTIVE'),
            activate=step(runtime_plan, Path(target.__file__), runtime_argv + ['activate'],
                          runtime_argv + ['status'], 'ACTIVATION_DISPATCHED'),
            live_fences=step(finalizer, Path(closure.__file__), finalizer['status'], finalizer['live_status'],
                             'LIVE_FENCES_OBSERVED')))
    for component in [*plan['steps'].values(), plan['admission']['runtime'], plan['admission']['activate'],
                      plan['admission']['live_fences']]:
        component['files'].update(runtime_inputs)
        component['files'].update(component_input_pins(root, inputs))
        component['files'].update(late_bindings)
        component['files'][str(root / 'manifest.json')] = manifest_sha256
        closure_pin_audit(component['files'], closure_paths)
    operation_pin = write(root / 'operation-plan.json', plan)
    composer.load_plan(Path(operation_pin['path']), operation_pin['sha256'])
    write(root / 'runtime-stage-intent.json', dict(runtime_plan=runtime_plan, operation_plan=operation_pin))
    staged_runtime = target.stage(Path(runtime_plan['path']), runtime_plan['sha256'])
    require(staged_runtime['result'] == 'STAGED_INACTIVE', 'FIXTURE_RUNTIME_NOT_STAGED')
    write(root / 'runtime-staged.json', staged_runtime)
    transfer.Budget(expires).remaining()
    payload_expires = late_deadline(root)
    require(time.time() < payload_expires, 'FIXTURE_PINNED_LATE_PAYLOAD_EXPIRED_NO_REPLAY')
    result = dict(result='CHAIN_PINNED_NOT_EXECUTED', operation_plan=operation_pin, expires_at=expires,
                  source_paid_attempt=paid_attempt['receipt'], actual_late_bindings=late_bindings,
                  late_payload_expires_at=payload_expires, late_payload_remaining_seconds=payload_expires-time.time(),
                  closure='NOT_ATTESTED', native_scope='ISOLATED_PACKET_PROVIDER_NOT_PRODUCTION_TELEMOST')
    write(root / 'built.json', result)
    return result


def deliver(path, expected, readonly=False):
    from scripts import mesh_transfer_operation as composer
    from scripts import mesh_whole_state as transfer
    require(sha(path) == expected, 'FIXTURE_DELIVERY_PLAN_PIN')
    plan = load(path)
    require(plan['source_sha256'] == sha(__file__), 'FIXTURE_DELIVERY_SOURCE_PIN')
    budget = transfer.Budget(time.time() + 120 if readonly else plan['expires_at'])
    template = composer.bound_json(plan['capture_template'])
    material = load(plan['capture_plan'])
    compare = copy.deepcopy(material)
    for binding in compare['proofs'].values():
        binding['sha256'] = None
    require(compare == template, 'FIXTURE_DELIVERY_TEMPLATE_CHANGED')
    capture_plan_pin = sha(plan['capture_plan'])
    source, destination = Path(plan['captured']), Path(plan['delivered'])
    state = Path(plan['state_root'])
    intent, terminal = state / 'intent.json', state / 'terminal.json'
    common = {name: plan[name] for name in ('operation', 'manifest_sha256', 'expires_at', 'source_sha256')}
    if not intent.exists():
        if readonly:
            return dict(common, result='NOT_STARTED')
        capture_pin = sha(source / 'capture.json')
        transfer.verify(Path(plan['capture_plan']), capture_plan_pin, source, capture_pin)
        write(intent, dict(plan_sha256=expected, capture_plan_sha256=capture_plan_pin, capture_sha256=capture_pin))
        shutil.copytree(source, destination)
    retained = load(intent)
    require(retained['plan_sha256'] == expected and retained['capture_plan_sha256'] == capture_plan_pin,
            'FIXTURE_DELIVERY_INTENT_BINDING')
    if not (destination / 'capture.json').exists():
        return dict(common, result='UNKNOWN_NO_REPLAY')
    transfer.verify(Path(plan['capture_plan']), capture_plan_pin, destination, retained['capture_sha256'], history=readonly)
    result = dict(common, result='DELIVERED_VERIFIED', capture_sha256=retained['capture_sha256'],
                  capture_plan_sha256=capture_plan_pin, activation_permitted=False)
    budget.remaining()
    if not terminal.exists() and not readonly:
        write(terminal, result)
    elif terminal.exists():
        require(load(terminal) == result, 'FIXTURE_DELIVERY_TERMINAL_CHANGED')
    budget.remaining()
    return result


def config_resume_test_state(tmp_path, monkeypatch):
    from scripts import mesh_http_retirement as retirement_http
    root = tmp_path / 'chain'
    root.mkdir(mode=0o700)
    authority = tmp_path / 'successor/authority'
    authority.parent.mkdir(mode=0o700)
    engine = root / 'engine.json'
    write(engine, dict(result='REFERENCE'))
    names = ('build-preparation-intent.json', 'inputs/source/final-builder.py', 'prepared.json', 'configured.json',
             'native-runtime.json', 'staged-inputs.json', 'business.json', 'late-baseline.json', 'load/snapshot.json',
             'retirement/readiness.json', 'retirement/chat-sender-intent.json', 'retirement/chat-sender-staged.json',
             'retirement/ssh-clock-anchor.json', 'normal-api-template.json', 'normal-config.json',
             'inputs/target-node.json', 'inputs/target-coordinator.json')
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        if name not in ('build-preparation-intent.json', 'retirement/readiness.json', 'late-baseline.json'):
            write(path, b'original builder' if name.endswith('.py') else {})
    write(root / 'build-preparation-intent.json', dict(prepared=pin(root / 'prepared.json'),
        staged=pin(root / 'staged-inputs.json'), source=pin(root / 'inputs/source/final-builder.py')))
    write(root / 'late-baseline.json', dict(reference=pin(engine), business=pin(root / 'business.json')))
    original_paths = ['/native/' + name for name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json')]
    write(root / 'retirement/readiness.json', dict(extra=dict(files=original_paths)))
    originals = root / 'old-history/original-configs'
    originals.mkdir(parents=True, mode=0o700)
    for spelling in original_paths:
        write(originals / hashlib.sha256(spelling.encode()).hexdigest(), {})
    source = pin(root / 'inputs/source/final-builder.py')
    prefix = 'build-resume-' + source['sha256']
    previous_source = write(root / 'inputs/source' / (prefix + '.py'), b'original builder')
    write(root / (prefix + '.intent.json'), dict(original_intent=pin(root / 'build-preparation-intent.json'),
        source=previous_source, engine_reference=pin(engine), scope='PRE_BASELINE_ONLY_NO_LATER_EFFECTS'))
    os.chmod(root / 'load/snapshot.json', 0o644)
    actual_metadata = metadata

    def test_metadata(path):
        attributes = actual_metadata(path)
        attributes.update(uid=994 if Path(path) == root / 'load/snapshot.json' else 0,
                          gid=982 if Path(path) == root / 'load/snapshot.json' else 0)
        return attributes

    monkeypatch.setitem(globals(), 'metadata', test_metadata)
    monkeypatch.setattr(retirement_http, 'read', lambda path: Path(path).read_bytes())
    files = [root / name for name in names] + list(originals.iterdir()) + [root / (prefix + '.intent.json'), Path(previous_source['path'])]
    snapshot = dict(schema='fc-mesh-chain-post-config-v1', root=str(root), operation='isolated-resume-test',
        engine_reference=pin(engine), files={str(path): dict(test_metadata(path), sha256=sha(path)) for path in files},
        authority_parent=test_metadata(authority.parent), authority_absent=True,
        no_late_effects=dict.fromkeys(CONFIG_RESUME_ABSENT, True))
    binding = write(root / 'inventory.json', snapshot)
    return root, engine, authority, binding


def test_renewable_tls_initial_pins_remain_manifest_only(tmp_path):
    import pytest
    original = {str(tmp_path / name): str(index) * 64 for index, name in enumerate((
        'inputs/tls/fullchain.pem', 'inputs/tls/privkey.pem', 'inputs/target-node.json',
        'inputs/runtime.py', 'inputs/tls/renew.py', 'inputs/signing-key.pem',
        'inputs/chat/enrollment.json', 'inputs/chat/retirement.py'))}
    before = dict(original)
    retained = component_input_pins(tmp_path, original)
    assert original == before
    assert set(original) - set(retained) == {
        str(tmp_path / 'inputs/tls/fullchain.pem'), str(tmp_path / 'inputs/tls/privkey.pem')}
    assert all(original[path] == checksum for path, checksum in retained.items())
    with pytest.raises(ValueError, match='FIXTURE_INITIAL_TLS_PINS_REQUIRED'):
        component_input_pins(tmp_path, retained)


def test_config_resume_exact_inventory_readonly(tmp_path, monkeypatch):
    root, engine, authority, binding = config_resume_test_state(tmp_path, monkeypatch)
    before = {str(path): (path.stat().st_ino, sha(path)) for path in root.rglob('*') if path.is_file()}
    value = config_resume_inventory(root, 'isolated-resume-test', engine, binding, authority)
    assert len(value['files']) == 22
    assert before == {str(path): (path.stat().st_ino, sha(path)) for path in root.rglob('*') if path.is_file()}
    assert not authority.exists()


def test_config_resume_refuses_every_later_phase(tmp_path, monkeypatch):
    import pytest
    root, engine, authority, binding = config_resume_test_state(tmp_path, monkeypatch)
    for name in CONFIG_RESUME_ABSENT:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(tmp_path / 'absent-target')
        with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_LATER_EFFECTS'):
            config_resume_inventory(root, 'isolated-resume-test', engine, binding, authority)
        path.unlink()
    authority.mkdir(mode=0o700)
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_AUTHORITY_STATE'):
        config_resume_inventory(root, 'isolated-resume-test', engine, binding, authority)


def test_config_resume_changed_bytes_pin_scope_and_metadata_refuse(tmp_path, monkeypatch):
    import pytest
    root, engine, authority, binding = config_resume_test_state(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_INVENTORY_PIN'):
        config_resume_inventory(root, 'isolated-resume-test', engine, dict(binding, sha256='0' * 64), authority)
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_SCOPE'):
        config_resume_inventory(root, 'different-operation', engine, binding, authority)
    path = root / 'normal-config.json'
    os.chmod(path, 0o640)
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_FILE_CHANGED'):
        config_resume_inventory(root, 'isolated-resume-test', engine, binding, authority)
    os.chmod(path, 0o600)
    path.write_bytes(b'{"changed":true}')
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_FILE_CHANGED'):
        config_resume_inventory(root, 'isolated-resume-test', engine, binding, authority)
    assert not (root / 'build-config-resume-intent.json').exists()


def test_config_resume_reconstruction_never_creates_or_overwrites(tmp_path, monkeypatch):
    import pytest
    from scripts import mesh_http_retirement as retirement_http
    monkeypatch.setattr(retirement_http, 'read', lambda path: Path(path).read_bytes())
    monkeypatch.setitem(globals(), 'metadata', lambda path: dict(uid=0, gid=0, mode=stat.S_IMODE(Path(path).stat().st_mode)))
    path = tmp_path / 'config.json'
    expected = write(path, dict(original=True))
    inode = path.stat().st_ino
    assert build_configuration_file(path, dict(original=True), readonly=True) == expected
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_RECONSTRUCTION'):
        build_configuration_file(path, dict(original=False), readonly=True)
    with pytest.raises(FileNotFoundError):
        build_configuration_file(tmp_path / 'missing.json', {}, readonly=True)
    assert path.stat().st_ino == inode and pin(path) == expected
    assert not (tmp_path / 'missing.json').exists()


def test_authority_parent_private_mode_does_not_change_existing_metadata(tmp_path, monkeypatch):
    from types import SimpleNamespace
    parent = tmp_path / 'authority-parent'
    parent.mkdir(mode=0o700)
    before = parent.stat()
    actual_stat = Path.stat

    def root_stat(path, *args, **kwargs):
        value = actual_stat(path, *args, **kwargs)
        return SimpleNamespace(st_uid=0, st_mode=value.st_mode) if path == parent else value

    with monkeypatch.context() as context:
        context.setattr(Path, 'stat', root_stat)
        assert directory(parent) == parent
    after = parent.stat()
    assert (after.st_ino, after.st_uid, after.st_gid, after.st_mode) == (before.st_ino, before.st_uid, before.st_gid, before.st_mode)


def test_config_resume_chat_keeps_unknown_and_rejects_changed_generation(tmp_path):
    import pytest
    from types import SimpleNamespace
    from scripts.mesh_http_retirement import Budget
    stage_root = tmp_path / 'retirement'
    stage_root.mkdir(mode=0o700)
    module = write(tmp_path / 'retirement.py', b'exact fixture generation')
    anchor = write(stage_root / 'ssh-clock-anchor.json', {})
    intent = write(stage_root / 'chat-sender-intent.json', {})
    current = dict(sequence=1, runtime={'sha256': 'runtime'}, outcome={'result': 'failed'},
        unit=dict(InvocationID='once-only', ActiveState='failed', SubState='failed', MainPID='0', profile='exact'),
        group=dict(populated=False, processes=[]))
    write(stage_root / 'readiness.json', dict(source_sha256=module['sha256'], clock_anchor=anchor))
    write(stage_root / 'chat-sender-staged.json', dict(source_sha256=module['sha256'], intent=intent,
        result='SOURCE_CHAT_SNAPSHOT_OBSERVED_NOT_PUBLICATION_SUCCESS', publication='UNKNOWN_NOT_ACKNOWLEDGED',
        source_sequence=1, source_invocation='once-only', held_lock={'inode': 42}, final=current))
    observed = []
    retirement = SimpleNamespace(__file__=module['path'],
        ssh=SimpleNamespace(clock_anchor_read=lambda binding: observed.append(('anchor', binding))),
        manual_chat_lock=lambda path, lock: observed.append(('lock', path, lock)),
        chat_source_state=lambda budget: current,
        sender=SimpleNamespace(profile=lambda unit: unit['profile']))
    result = config_resume_chat(tmp_path, retirement, Budget(time.time() + 10))
    assert result['publication'] == 'UNKNOWN_NOT_ACKNOWLEDGED'
    assert result['receipt'] == pin(stage_root / 'chat-sender-staged.json')
    assert [item[0] for item in observed] == ['anchor', 'lock']
    current['sequence'] = 2
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_CHAT_CHANGED'):
        config_resume_chat(tmp_path, retirement, Budget(time.time() + 10))
    current['sequence'] = 1
    current['unit']['InvocationID'] = 'another-run'
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_CHAT_CHANGED'):
        config_resume_chat(tmp_path, retirement, Budget(time.time() + 10))
    current['unit']['InvocationID'] = 'once-only'
    current['group']['populated'] = True
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_CHAT_CHANGED'):
        config_resume_chat(tmp_path, retirement, Budget(time.time() + 10))


def test_config_resume_branch_has_no_preparation_replay():
    import ast
    source = ast.parse(Path(__file__).read_bytes())
    function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'build')
    phase = next(node for node in function.body if isinstance(node, ast.If) and
                 'retirement.stage_chat_sender' in ast.unparse(node))
    assert ast.unparse(phase.test) == 'config_resume is not None'
    assert 'retirement.prepare(' not in ast.unparse(phase.body)
    assert 'retirement.stage_chat_sender(' not in ast.unparse(phase.body)
    assert "'late-baseline'" not in ast.unparse(phase.body)
    assert 'config_resume_chat(' in ast.unparse(phase.body)
    assert 'retirement.prepare(' in ast.unparse(phase.orelse)
    preparation = next(node for node in ast.walk(phase) if isinstance(node, ast.Call) and
                       ast.unparse(node.func) == 'retirement.prepare')
    assert {keyword.arg: ast.unparse(keyword.value) for keyword in preparation.keywords} == {'operation': 'operation_id'}
    assert 'retirement.stage_chat_sender(' in ast.unparse(phase.orelse)
    assert 'mode=0o755' not in ast.unparse(function)
    assert ast.unparse(function).count('config_resume_inventory(') == 2
    assert "'preflight'" in ast.unparse(function) and 'native_preflight=' in ast.unparse(function)


def tail_resume_test_state(tmp_path, monkeypatch):
    root, engine, authority, original = config_resume_test_state(tmp_path, monkeypatch)
    original = write(root / 'post-config-inventory.json', Path(original['path']).read_bytes())
    checksum = hashlib.sha256(b'prior recovery builder').hexdigest()
    source = write(root / 'inputs/source' / ('build-config-resume-' + checksum + '.py'), b'prior recovery builder')
    previous = write(root / 'build-config-resume-intent.json', dict(
        original_intent=pin(root / 'build-preparation-intent.json'), original_source=pin(root / 'inputs/source/final-builder.py'),
        recovery_source=source, inventory=original, operation='isolated-resume-test', engine_reference=pin(engine),
        source_chat_attempt=pin(root / 'retirement/chat-sender-staged.json'), normal_config=pin(root / 'normal-config.json'),
        native_preflight=dict(source_sha256=source['sha256'], observation=dict(result='NATIVE_READONLY_PREFLIGHT', mutation_authorized=False)),
        scope='VALIDATED_POST_CONFIG_ONLY_NO_PREPARATION_OR_CHAT_REPLAY'))
    policy = write(root / 'noncohort-policy.json', {})
    authority.mkdir(mode=0o700)
    tail = write(root / 'tail-inventory.json', dict(schema='fc-mesh-chain-post-config-tail-v1', root=str(root),
        operation='isolated-resume-test', original_inventory=original, prior_recovery=previous, policy_evidence=policy,
        authority=dict(uid=0, gid=0, mode=0o700, children=[]), no_late_effects=dict.fromkeys(TAIL_RESUME_ABSENT, True)))
    return root, engine, authority, original, tail


def test_tail_resume_exact_readonly_and_original_mode_still_refuses(tmp_path, monkeypatch):
    import pytest
    root, engine, authority, original, tail = tail_resume_test_state(tmp_path, monkeypatch)
    before = {str(path): (path.stat().st_ino, sha(path)) for path in root.rglob('*') if path.is_file()}
    assert len(config_resume_inventory(root, 'isolated-resume-test', engine, original, authority, tail_binding=tail)['files']) == 22
    assert before == {str(path): (path.stat().st_ino, sha(path)) for path in root.rglob('*') if path.is_file()}
    with pytest.raises(ValueError, match='FIXTURE_CONFIG_RESUME_LATER_EFFECTS'):
        config_resume_inventory(root, 'isolated-resume-test', engine, original, authority)


def test_tail_resume_refuses_late_unknown_claim_and_changed_source(tmp_path, monkeypatch):
    import pytest
    root, engine, authority, original, tail = tail_resume_test_state(tmp_path, monkeypatch)
    for name in TAIL_RESUME_ABSENT:
        path = root / name
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        path.symlink_to(root / 'missing-target')
        with pytest.raises(ValueError, match='FIXTURE_TAIL_LATER_EFFECTS'):
            config_resume_inventory(root, 'isolated-resume-test', engine, original, authority, tail_binding=tail)
        path.unlink()
    write(authority / 'claim.json', dict(operation='different-successor'))
    with pytest.raises(ValueError, match='FIXTURE_TAIL_AUTHORITY_NOT_EMPTY'):
        tail_resume_inventory(root, 'isolated-resume-test', tail, authority)
    (authority / 'claim.json').unlink()
    source = Path(load(root / 'build-config-resume-intent.json')['recovery_source']['path'])
    source.write_bytes(b'changed recovery source')
    with pytest.raises(ValueError, match='FIXTURE_TAIL_PRIOR_RECOVERY_CHANGED'):
        tail_resume_inventory(root, 'isolated-resume-test', tail, authority)
    assert not (root / 'build-tail-resume-intent.json').exists()


def test_tail_resume_refuses_changed_original_and_policy(tmp_path, monkeypatch):
    import pytest
    root, engine, authority, original, tail = tail_resume_test_state(tmp_path, monkeypatch)
    path = root / 'normal-config.json'
    raw = path.read_bytes()
    path.write_bytes(b'{"changed":true}')
    with pytest.raises(ValueError, match='FIXTURE_TAIL_PRIOR_RECOVERY_CHANGED'):
        config_resume_inventory(root, 'isolated-resume-test', engine, original, authority, tail_binding=tail)
    path.write_bytes(raw)
    (root / 'noncohort-policy.json').write_bytes(b'{"changed":true}')
    with pytest.raises(ValueError, match='FIXTURE_TAIL_RETAINED_PIN:policy_evidence'):
        tail_resume_inventory(root, 'isolated-resume-test', tail, authority)


def noncohort_test_state():
    device = 'b' * 32
    decision = dict(device=device, public_key=base64.b64encode(b'c' * 32).decode(),
        tcp_id='00000000-0000-0000-0000-000000000001', allowed=True, identity_allowed=True, cohort=False,
        state='noncohort', revision=0, paid_until=None, grace_until=None, observed_at=1, valid_until=121)
    cached = dict(decision=decision, prepared=None, boot='native-boot', deadline=121,
        applied=dict(allowed=True, applied_revision=0, expected_revision=0, observed_at=999999,
                     reason='noncohort', registered=True, result='applied'))
    return dict(schema=1, node='gateway-ru', observed_at=999999, records={device: cached})


def test_noncohort_expired_timestamp_does_not_remove_registered_peer():
    import pytest
    state = noncohort_test_state()
    original = noncohort_semantics(state, 'gateway-ru')
    state['observed_at'] += 10
    state['records']['b' * 32]['applied']['observed_at'] += 10
    assert noncohort_semantics(state, 'gateway-ru') == original
    for field, value in (('cohort', True), ('allowed', False), ('identity_allowed', False), ('revision', 1)):
        changed = copy.deepcopy(state)
        changed['records']['b' * 32]['decision'][field] = value
        with pytest.raises(ValueError, match='FIXTURE_NONCOHORT_DECISION'):
            noncohort_semantics(changed, 'gateway-ru')
    state['records']['b' * 32]['prepared'] = {'operation': 'pending'}
    with pytest.raises(ValueError, match='FIXTURE_NONCOHORT_DECISION'):
        noncohort_semantics(state, 'gateway-ru')


def test_late_union_preserves_exact_baseline_and_requires_new_identity():
    import pytest
    decision = noncohort_test_state()['records']['b' * 32]['decision']
    user = dict(email='b' * 32 + '@family.test', account=dict(id=decision['tcp_id'], flow='xtls-rprx-vision',
                _TypedMessage_='xray.proxy.vless.Account'))
    baseline = dict(observed=dict(awg={decision['public_key']: '10.254.90.2/32'}, xray={user['email']: user}),
                    next_address='10.254.90.3/32', actual_reference_user=user)
    before = copy.deepcopy(baseline)
    new = dict(device='a' * 32, public_key=base64.b64encode(b'a' * 32).decode(),
               tcp_id='00000000-0000-0000-0000-000000000002')
    union = late_union(baseline, new)
    assert baseline == before
    assert len(union['awg']) == len(union['xray']) == 2
    assert union['awg'][decision['public_key']] == '10.254.90.2/32'
    assert union['xray'][user['email']] == user
    assert union['awg'][new['public_key']] == '10.254.90.3/32'
    for field in ('device', 'public_key', 'tcp_id'):
        with pytest.raises(ValueError, match='FIXTURE_LATE_CLIENT_COLLISION'):
            late_union(baseline, dict(new, **{field: decision[field]}))


def test_noncohort_prestate_exact_archive_state_engine_and_watch(tmp_path, monkeypatch):
    import pytest
    from types import SimpleNamespace
    from scripts import mesh_http_retirement as retirement_http
    native_root = tmp_path / 'native'
    directory_path = native_root / 'RU/awg'
    directory_path.mkdir(parents=True, mode=0o700)
    source = b'class Gateway:\n    def allowed(self, cached):\n        return not cached.get("prepared")\n    def accept(self, envelope):\n        return envelope\n'
    archive = directory_path / 'paid-transport.pyz'
    with zipfile.ZipFile(archive, 'w') as package:
        package.writestr('control/friends/transport_gateway.py', source)
    state = noncohort_test_state()
    state_path = directory_path / 'transport-state.json'
    write(state_path, state)
    decision = state['records']['b' * 32]['decision']
    user = dict(email='b' * 32 + '@family.test', account=dict(id=decision['tcp_id']))
    maps = dict(awg={decision['public_key']: '10.254.90.2/32'}, xray={user['email']: user})
    baseline = dict(nodes=dict(RU=dict(observed=copy.deepcopy(maps), allocator={'rows': [[1, decision['public_key']]]},
                                       actual_reference_user=user)))
    watch = dict(ActiveState='active', MainPID='42', InvocationID='actual-invocation')
    checksum = hashlib.sha256(source).hexdigest()
    native = SimpleNamespace(NODES={'RU': ('gateway-ru', 11)}, RECEIVERS={'RU': ('unused', sha(archive))})
    monkeypatch.setitem(globals(), 'NATIVE', native_root)
    monkeypatch.setitem(globals(), 'NONCOHORT_MODULES', {'RU': checksum})
    monkeypatch.setitem(globals(), 'engine_state', lambda module, role: (maps, {'watch': watch}))
    monkeypatch.setitem(globals(), 'allocator_state', lambda role: baseline['nodes'][role]['allocator'])
    monkeypatch.setattr(retirement_http, 'read', lambda path: Path(path).read_bytes())
    methods = [ast.get_source_segment(source.decode(), node) for node in ast.walk(ast.parse(source))
               if isinstance(node, ast.FunctionDef)]
    evidence = dict(nodes=dict(RU=dict(state=copy.deepcopy(state), archive_sha256=sha(archive), module_sha256=checksum, methods=methods)))
    observed, policies = noncohort_prestate(native, baseline, evidence)
    assert observed == {'RU': maps} and policies['RU']['semantics']['decision']['valid_until'] == 121
    identity = dict(device='a' * 32, public_key=base64.b64encode(b'a' * 32).decode(),
                    tcp_id='00000000-0000-0000-0000-000000000002')
    new = copy.deepcopy(state['records']['b' * 32])
    new['decision'].update(identity, observed_at=100, valid_until=220)
    new['applied'].update(registered=False, allowed=False)
    state['records'][identity['device']] = new
    state_path.write_bytes(canonical(state))
    paid = dict(node_states={'RU': copy.deepcopy(state)})
    actual, _ = noncohort_prestate(native, baseline, evidence, paid_stage=paid, identity=identity, prior_policies=policies)
    assert actual == {'RU': maps}
    state['records'][identity['device']]['decision']['observed_at'] += 1
    state_path.write_bytes(canonical(state))
    with pytest.raises(ValueError, match='FIXTURE_PAID_NEW_RECORD_CHANGED'):
        noncohort_prestate(native, baseline, evidence, paid_stage=paid, identity=identity, prior_policies=policies)
    state['records'][identity['device']]['decision']['observed_at'] -= 1
    state['records']['unknown'] = copy.deepcopy(new)
    state_path.write_bytes(canonical(state))
    with pytest.raises(ValueError, match='FIXTURE_PAID_EXACT_NEW_RECORD'):
        noncohort_prestate(native, baseline, evidence, paid_stage=paid, identity=identity, prior_policies=policies)
    del state['records']['unknown'], state['records'][identity['device']]
    state_path.write_bytes(canonical(state))
    maps['awg']['unexpected'] = '10.254.90.9/32'
    with pytest.raises(ValueError, match='FIXTURE_NONCOHORT_BASELINE_CHANGED'):
        noncohort_prestate(native, baseline, evidence)
    del maps['awg']['unexpected']
    watch['ActiveState'] = 'failed'
    with pytest.raises(ValueError, match='FIXTURE_REAL_PAID_WATCH_REQUIRED'):
        noncohort_prestate(native, baseline, evidence)
    watch['ActiveState'] = 'active'
    state['records']['b' * 32]['applied']['allowed'] = False
    state_path.write_bytes(canonical(state))
    with pytest.raises(ValueError, match='FIXTURE_NONCOHORT_ENFORCEMENT'):
        noncohort_prestate(native, baseline, evidence)


def test_manifest_precedes_paid_witnesses_and_actual_payload_is_pinned():
    function = next(node for node in ast.parse(Path(__file__).read_bytes()).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'build')
    statements = [ast.unparse(node) for node in function.body]
    manifest = next(index for index, text in enumerate(statements) if text.startswith("write(root / 'manifest.json'"))
    deadline = next(index for index, text in enumerate(statements) if text.startswith('expires ='))
    common = next(index for index, text in enumerate(statements) if text.startswith("write(root / 'build-intent.json'"))
    paid = next(index for index, text in enumerate(statements) if text.startswith('paid_attempt = retirement.stage_paid_sender'))
    manual = next(index for index, text in enumerate(statements) if text.startswith('command(') and "'late-inputs'" in text)
    closure = next(index for index, text in enumerate(statements) if text.startswith('actual = retirement.build'))
    assert manifest < deadline < common < paid < manual < closure
    definition = next(text for text in statements if text.startswith('manifest ='))
    assert 'late_inputs_contract=producer_contract' in definition and 'late_inputs=pin(' not in definition
    assert 'paid_terminal_verifier=paid_terminal' in definition
    verifier = next(index for index, text in enumerate(statements) if text.startswith('paid_terminal ='))
    audit = next(index for index, text in enumerate(statements) if text.startswith('pin_audit ='))
    assert verifier < audit < manifest
    assert "inputs[paid_terminal['path']] = paid_terminal['sha256']" in ast.unparse(function)
    bindings = next(text for text in statements if text.startswith('late_bindings ='))
    assert all(name in bindings for name in ('build-intent.json', 'late-inputs-intent.json', 'late-inputs-terminal.json',
                                           'late-inputs.json', 'paid-sender-staged.json'))
    assert "component['files'].update(late_bindings)" in ast.unparse(function)


def test_wait_after_paid_uses_natural_clock_and_original_budget(monkeypatch):
    import pytest
    from types import SimpleNamespace
    now = [100.8]
    calls = []
    paid = dict(node_states={role: dict(records={'device': dict(decision=dict(observed_at=when))})
                            for role, when in (('RU', 99), ('NL1', 100), ('NL2', 100))})
    before = copy.deepcopy(paid)
    monkeypatch.setattr(time, 'time', lambda: now[0])
    monkeypatch.setattr(time, 'sleep', lambda delay: (calls.append(delay), now.__setitem__(0, now[0] + delay)))
    budget = SimpleNamespace(remaining=lambda: 10)
    assert wait_after_paid(paid, {'device': 'device'}, budget) == 100
    assert int(now[0]) > 100 and calls and max(calls) <= .05 and paid == before
    now[0] = 100.8

    def expired():
        raise ValueError('EXPIRED_ORIGINAL_BUDGET')

    with pytest.raises(ValueError, match='EXPIRED_ORIGINAL_BUDGET'):
        wait_after_paid(paid, {'device': 'device'}, SimpleNamespace(remaining=expired))
    assert paid == before


def test_late_unknown_refuses_before_read_or_snapshot(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setitem(globals(), 'guard', lambda root: None)
    write(tmp_path / 'late-inputs-intent.json', dict(result='UNKNOWN'))
    before = set(tmp_path.iterdir())
    with pytest.raises(ValueError, match='FIXTURE_LATE_SNAPSHOT_UNKNOWN_NO_REPLAY'):
        late_inputs(tmp_path)
    assert set(tmp_path.iterdir()) == before


def test_paid_late_contract_binds_exact_identity_sources_and_deadline(tmp_path, monkeypatch):
    import pytest
    from types import SimpleNamespace
    from scripts import mesh_http_retirement as retirement_http
    access = tmp_path / 'access'
    access.mkdir()
    with sqlite3.connect(access / 'access.db') as database:
        database.execute('CREATE TABLE devices (device TEXT, wg TEXT, tcp TEXT, revoked INTEGER)')
        database.execute('INSERT INTO devices VALUES (?,?,?,?)', ('device', 'wireguard', 'tcp', 0))
    monkeypatch.setitem(globals(), 'ACCESS', access)
    (tmp_path / 'retirement').mkdir()
    for name in ('business.json', 'late-baseline.json', 'noncohort-baseline.json', 'retirement/chat-sender-staged.json'):
        write(tmp_path / name, {'device': 'device'} if name == 'business.json' else {})
    producer = write(tmp_path / 'retirement.py', b'paid producer generation')
    terminal_source = tmp_path / 'paid-terminal.py'
    terminal_binding = write(terminal_source, b'exact terminal verifier generation')
    monkeypatch.setitem(globals(), 'PAID_TERMINAL_SOURCE', terminal_source)
    archive = write(tmp_path / 'archive.pyz', b'accepted test archive')
    retirement = SimpleNamespace(__file__=producer['path'])
    prepared = dict(archive=archive)
    contract = late_input_contract(tmp_path, retirement, prepared)
    assert contract['source_paid']['terminal_verifier'] == terminal_binding
    binding = write(tmp_path / 'late-inputs-contract.json', contract)
    manifest = write(tmp_path / 'manifest.json', dict(late_inputs_contract=binding, source_sha256=sha(__file__),
                                                    paid_terminal_verifier=terminal_binding))
    common = dict(operation='same-operation', manifest_sha256=manifest['sha256'], expires_at=int(time.time()) + 60)
    write(tmp_path / 'build-intent.json', common)
    paid = dict(common, result='SOURCE_PAID_CYCLE_APPLIED_NOT_CLOSURE', source_sha256=producer['sha256'],
                terminal_verifier=terminal_binding,
                acknowledgements={'gateway-ru': 'applied'}, node_states={'RU': {}}, source_invocation='once-only')
    retirement.staged_paid_read = lambda *args, **kwargs: copy.deepcopy(paid)
    receipt = write(tmp_path / 'retirement/paid-sender-staged.json', paid)
    monkeypatch.setitem(globals(), 'fixture', lambda name: SimpleNamespace(NODES={'RU': ('gateway-ru', 11)}))
    monkeypatch.setattr(retirement_http, 'read', lambda path: Path(path).read_bytes())
    observed_contract, observed_common, _, observed_receipt, budget = paid_late_context(tmp_path, retirement, prepared)
    assert observed_contract == contract and observed_common == common and observed_receipt == receipt
    assert budget.expires_at == common['expires_at']
    terminal_source.write_bytes(b'different verifier generation')
    with pytest.raises(ValueError, match='FIXTURE_LATE_PRODUCER_CONTRACT_CHANGED'):
        paid_late_context(tmp_path, retirement, prepared)
    terminal_source.write_bytes(b'exact terminal verifier generation')
    paid['terminal_verifier'] = dict(terminal_binding, sha256='f' * 64)
    Path(receipt['path']).write_bytes(canonical(paid))
    with pytest.raises(ValueError, match='FIXTURE_PAID_STAGE_BINDING'):
        paid_late_context(tmp_path, retirement, prepared)
    paid['terminal_verifier'] = terminal_binding
    paid['expires_at'] += 1
    Path(receipt['path']).write_bytes(canonical(paid))
    with pytest.raises(ValueError, match='FIXTURE_PAID_STAGE_BINDING'):
        paid_late_context(tmp_path, retirement, prepared)
    Path(receipt['path']).write_bytes(canonical(dict(paid, expires_at=common['expires_at'])))
    with sqlite3.connect(access / 'access.db') as database:
        database.execute('UPDATE devices SET wg=?', ('changed',))
    with pytest.raises(ValueError, match='FIXTURE_LATE_PRODUCER_CONTRACT_CHANGED'):
        paid_late_context(tmp_path, retirement, prepared)


def test_paid_terminal_dependency_has_explicit_component_pin(tmp_path, monkeypatch):
    import pytest
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'control').mkdir()
    write(tmp_path / 'control/capture_receiver.py', b'exact receiver')
    source = tmp_path / 'component.py'
    write(source, b'exact component')
    terminal = tmp_path / 'paid-terminal.py'
    binding = write(terminal, b'exact terminal verifier')
    unrelated = tmp_path / 'other-terminal.py'
    write(unrelated, b'not a declared dependency')
    monkeypatch.setitem(globals(), 'REPO', tmp_path)
    monkeypatch.setitem(globals(), 'PAID_TERMINAL_SOURCE', terminal)
    component = step(dict(path='immutable-plan', sha256='a' * 64), source, ['run'], ['status'], 'READY')
    assert component['files'][binding['path']] == binding['sha256']
    assert str(unrelated) not in component['files']
    terminal.unlink()
    with pytest.raises(FileNotFoundError):
        step_files(source)


def test_chat_enrollment_pins_exact_core_receipt_and_intent_readonly(tmp_path, monkeypatch):
    import pytest
    from types import SimpleNamespace
    from scripts import mesh_ssh_retirement as ssh
    monkeypatch.setattr(ssh, 'read', lambda path: Path(path).read_bytes())
    monkeypatch.setattr(ssh, 'clock_anchor_read', lambda binding: None)
    operation = 'future-chat-operation'
    identifier = 'c21'
    root = tmp_path / ('chat-session-' + identifier)
    root.mkdir()
    process = dict(pid=1930, start='1234', boot='same-boot', uid=['0'] * 4, gid=['0'] * 4,
                   argv_sha256='a' * 64, executable='/usr/bin/python3.14', cgroup='session-c21.scope',
                   session=identifier, ppid=1929)
    target = dict(session=identifier, receiver=process)
    source = pin(Path(ssh.__file__).resolve())
    intent_value = dict(operation=operation, participant='NL1', source_sha256=source['sha256'],
                        receiver_schema=ssh.MAILBOX_SCHEMA, target=target, clock_anchor={}, expires_at=100)
    intent = write(root / 'intent.json', intent_value)
    record = dict(schema=ssh.ENROLLMENT_SCHEMA, operation=operation, participant='NL1',
        source_sha256=source['sha256'], result='LIVE_SESSION_ENROLLED_NOT_RETIRED', intent=intent,
        observed_at=99, boot=process['boot'], bound=dict(session=dict(Id=identifier), receiver=process),
        activation_permitted=False, historical_outcomes='UNKNOWN', signals_sent=False)
    binding = write(root / 'enrolled.json', record)
    attempt = dict(operation=operation, enrollments={identifier: binding},
                   sender_sessions=[dict(target=target, enrollment=binding)])
    retirement = SimpleNamespace(ssh=ssh)
    before = {str(path): (path.stat().st_ino, sha(path)) for path in root.iterdir()}
    assert chat_enrollment_bindings(tmp_path, retirement, operation, attempt) == {
        entry['path']: entry['sha256'] for entry in (source, intent, binding)}
    assert before == {str(path): (path.stat().st_ino, sha(path)) for path in root.iterdir()}
    with pytest.raises(ValueError, match='FIXTURE_CHAT_ENROLLMENT_OPERATION'):
        chat_enrollment_bindings(tmp_path, retirement, 'other-operation', attempt)
    alternate = copy.deepcopy(attempt)
    alternate['enrollments']['foreign'] = binding
    with pytest.raises(ValueError, match='FIXTURE_CHAT_ENROLLMENT_COHORT'):
        chat_enrollment_bindings(tmp_path, retirement, operation, alternate)
    alternate = copy.deepcopy(attempt)
    alternate['sender_sessions'][0]['enrollment']['sha256'] = 'f' * 64
    with pytest.raises(ValueError, match='ENROLLMENT_RECEIPT_PIN'):
        chat_enrollment_bindings(tmp_path, retirement, operation, alternate)
    alternate = copy.deepcopy(attempt)
    alternate['sender_sessions'][0]['target']['receiver']['pid'] += 1
    with pytest.raises(ValueError, match='FIXTURE_CHAT_ENROLLMENT_TARGET'):
        chat_enrollment_bindings(tmp_path, retirement, operation, alternate)
    alternate = copy.deepcopy(attempt)
    alternate['enrollments'][identifier] = dict(binding, path=str(tmp_path / 'elsewhere/enrolled.json'))
    alternate['sender_sessions'][0]['enrollment'] = alternate['enrollments'][identifier]
    with pytest.raises(ValueError, match='FIXTURE_CHAT_ENROLLMENT_PATH'):
        chat_enrollment_bindings(tmp_path, retirement, operation, alternate)
    Path(intent['path']).write_bytes(canonical(dict(intent_value, operation='another-operation')))
    with pytest.raises(ValueError, match='ENROLLMENT_INTENT_PIN'):
        chat_enrollment_bindings(tmp_path, retirement, operation, attempt)
    Path(intent['path']).write_bytes(canonical(intent_value))
    write(root / 'unknown.json', dict(result='UNKNOWN'))
    with pytest.raises(ValueError, match='ENROLLMENT_UNKNOWN_OR_INTENT'):
        chat_enrollment_bindings(tmp_path, retirement, operation, attempt)


def test_chat_enrollment_inputs_precede_common_manifest_and_guard_every_component():
    function = next(node for node in ast.parse(Path(__file__).read_bytes()).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'build')
    calls = [node for node in ast.walk(function) if isinstance(node, ast.Call) and
             ast.unparse(node.func) == 'retirement.stage_chat_sender']
    assert len(calls) == 1 and [ast.unparse(value) for value in calls[0].args] == ['retirement_root', 'operation_id']
    statements = [ast.unparse(node) for node in function.body]
    enrollment = next(index for index, text in enumerate(statements)
                      if text == 'inputs.update(chat_enrollment_bindings(retirement_root, retirement, operation_id, chat_attempt))')
    projection = next(index for index, text in enumerate(statements) if text.startswith('roots, mapping,'))
    manifest = next(index for index, text in enumerate(statements) if text.startswith('manifest ='))
    assert enrollment < projection < manifest
    assert 'prepared_inputs=dict(inputs)' in statements[manifest]
    assert "component['files'].update(component_input_pins(root, inputs))" in ast.unparse(function)


def test_preparation_quiet_waits_past_user_manager_teardown_readonly(monkeypatch):
    elapsed = [0.0]
    calls = []
    monkeypatch.setattr(time, 'monotonic', lambda: elapsed[0])
    monkeypatch.setattr(time, 'sleep', lambda delay: elapsed.__setitem__(0, elapsed[0] + delay))

    def census(arguments, timeout):
        calls.append((arguments, timeout))
        elapsed[0] += 1
        return canonical([] if elapsed[0] > 11 else [{'session': 'closing-but-still-present'}])

    monkeypatch.setitem(globals(), 'command', census)
    result = preparation_quiet()
    assert 11 < result['elapsed_seconds'] < 30 and result['sessions'] == []
    assert result['authority_effect'] is False
    assert all(arguments == ['/usr/bin/loginctl', 'list-sessions', '--json=short'] for arguments, _ in calls)
    assert all(0 < timeout <= 30 for _, timeout in calls)


def test_preparation_quiet_refuses_unknown_and_late_empty(monkeypatch):
    import pytest
    elapsed = [0.0]
    monkeypatch.setattr(time, 'monotonic', lambda: elapsed[0])
    monkeypatch.setitem(globals(), 'command', lambda *args, **kwargs: b'{}')
    with pytest.raises(ValueError, match='FIXTURE_PREPARATION_LOGIN_CENSUS_UNKNOWN'):
        preparation_quiet()

    def late_empty(*args, **kwargs):
        elapsed[0] = 31
        return b'[]'

    monkeypatch.setitem(globals(), 'command', late_empty)
    with pytest.raises(ValueError, match='FIXTURE_PREPARATION_LOGIN_SESSIONS_NOT_QUIET'):
        preparation_quiet()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'business', 'validate-business', 'configure', 'configure-resume', 'bind-native', 'native-snapshot', 'maintenance', 'preflight', 'crypto-check', 'chat-prepare', 'chat-verify', 'stage-inputs', 'stage-inputs-resume', 'late-baseline', 'late-inputs', 'build', 'build-preflight-resume', 'build-config-resume', 'build-tail-resume', 'continue', 'admit',
                                           'status', 'first-effect', 'deliver', 'delivery-status'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--archive', type=Path, default=Path('/evidence/friends-http-placement.pyz'))
    parser.add_argument('--census', type=Path, default=Path('/evidence/RU-finite-runtime.private.json'))
    parser.add_argument('--runtime-source', type=Path, default=Path('/evidence/RU-runtime'))
    parser.add_argument('--consumers', type=Path, default=NATIVE / 'mesh-core-consumers.json')
    parser.add_argument('--native-archive', type=Path, default=Path('/evidence/installed-maintenance-api.pyz'))
    parser.add_argument('--snapshot-archive', type=Path)
    parser.add_argument('--snapshot-sha256')
    parser.add_argument('--load-binding', type=Path, default=NATIVE / 'load/target-binding.json')
    parser.add_argument('--engine-reference', type=Path)
    parser.add_argument('--resume-inventory', type=Path)
    parser.add_argument('--resume-inventory-sha256')
    parser.add_argument('--operation', default='isolated-native-transfer-' + str(int(time.time())))
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--plan-sha256')
    parser.add_argument('--config', type=Path)
    parser.add_argument('--configuration-sha256')
    parser.add_argument('--history', action='store_true')
    args = parser.parse_args()
    if args.action == 'prepare':
        result = prepare(args.root, args.archive, args.census, args.runtime_source, args.native_archive)
    elif args.action == 'business':
        business(args.root)
        result = dict(result='SYNTHETIC_BUSINESS_ACTUAL_SCHEMAS')
    elif args.action in ('configure', 'configure-resume'):
        result = configure(args.root, args.consumers, resume=args.action == 'configure-resume')
    elif args.action == 'bind-native':
        require(args.snapshot_archive is not None and args.snapshot_sha256 is not None, 'FIXTURE_ACTUAL_SNAPSHOT_REQUIRED')
        result = bind_native(args.root, args.native_archive, args.snapshot_archive, args.snapshot_sha256)
    elif args.action == 'native-snapshot':
        native_snapshot(args.root, args.config, args.configuration_sha256)
        return
    elif args.action == 'maintenance':
        maintenance(args.root, args.config, args.configuration_sha256)
        return
    elif args.action == 'preflight':
        result = preflight(args.root)
    elif args.action == 'crypto-check':
        result = crypto_check(args.root)
    elif args.action == 'validate-business':
        result = validate_business(args.root)
    elif args.action == 'chat-prepare':
        result = chat_prepare(args.root)
    elif args.action == 'chat-verify':
        result = chat_verify(args.root)
    elif args.action in ('stage-inputs', 'stage-inputs-resume'):
        result = stage_inputs(args.root, args.load_binding, resume=args.action == 'stage-inputs-resume')
    elif args.action == 'late-baseline':
        require(args.engine_reference is not None, 'FIXTURE_ACTUAL_ENGINE_REFERENCE_REQUIRED')
        result = late_baseline(args.root, args.engine_reference)
    elif args.action == 'late-inputs':
        result = late_inputs(args.root)
    elif args.action in ('build', 'build-preflight-resume', 'build-config-resume', 'build-tail-resume'):
        require(args.engine_reference is not None, 'FIXTURE_ACTUAL_ENGINE_REFERENCE_REQUIRED')
        recovery = None
        if args.action in ('build-config-resume', 'build-tail-resume'):
            require(args.resume_inventory is not None and args.resume_inventory_sha256 is not None,
                    'FIXTURE_CONFIG_RESUME_INVENTORY_REQUIRED')
            recovery = dict(path=str(args.resume_inventory), sha256=args.resume_inventory_sha256)
        else:
            require(args.resume_inventory is None and args.resume_inventory_sha256 is None, 'FIXTURE_BUILD_RESUME_MODE')
        result = build(args.root, args.operation, args.engine_reference, resume=args.action == 'build-preflight-resume',
                       config_resume=recovery if args.action == 'build-config-resume' else None,
                       tail_resume=recovery if args.action == 'build-tail-resume' else None)
    elif args.action in ('deliver', 'delivery-status'):
        result = deliver(args.plan, args.plan_sha256, readonly=args.action == 'delivery-status')
    else:
        from scripts import mesh_transfer_operation as composer
        from scripts import mesh_successor_admission as admission
        binding = load(args.root / 'built.json')['operation_plan']
        if args.action == 'continue':
            if not (args.root / 'operation/closure-intent.json').exists():
                expires = late_deadline(args.root)
                require(time.time() < expires, 'FIXTURE_PINNED_LATE_PAYLOAD_EXPIRED_NO_REPLAY')
                write(args.root / 'continue-preflight.json', dict(operation_plan=binding,
                      observed_at=time.time(), late_payload_expires_at=expires,
                      late_payload_remaining_seconds=expires-time.time()))
            result = composer.run(Path(binding['path']), binding['sha256'], 'continue')
        else:
            result = admission.run(Path(binding['path']), binding['sha256'], args.action, history=args.history)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
