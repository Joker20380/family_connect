"""Fresh, source-pinned issuance fixture; never a production installation tool."""

import argparse
import base64
from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import re
import sys
import stat
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core
from scripts import owner_week_root_sandbox as native
from scripts import owner_week_mixed_runtime as mixed_runtime

LAUNCHER = '/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py'
LAUNCHER_SHA = '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
FINITE_SHA = 'cb6d6e99dcdd817a1f10ddcab5a66328d03197962c97a269abd878a6523bb2ff'
SNAPSHOT_SOURCE_SHA = 'cd1ca4b118b56051ddd61717c908f2f16c2eb5bc14b070fcfa6046d0dbec9492'
PROFILE_STORE_SHA = 'dfb353eee68434c819c8850da5e4437141e0648a87f20c1f622f75752f8df979'
ROLES = ('RU', 'NL1', 'NL2')
SAFE_FIELDS = frozenset(('stage', 'action', 'role', 'operation', 'sandbox_operation', 'generation',
                         'at', 'returncode', 'request_sha256', 'response_sha256', 'connection', 'reason', 'outcome'))
READ_ACTIONS = frozenset(('inspect', 'public-gateway', 'public-authority', 'public-directory', 'readback', 'stopped'))
WRITE_ACTIONS = frozenset(('acquire', 'quiesce', 'prepare', 'stage', 'promote', 'commit-decision',
                          'resume', 'cleanup', 'publish-directory', 'rollback', 'restore', 'fence'))


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value, mode=0o600):
    from scripts.owner_week_service_sandbox import put
    put(path, core.canonical(value) if isinstance(value, dict) else value, mode)


def audit_sources(package, finite):
    from scripts.owner_week_native_inputs import executable_argv
    package = Path(package)
    core.require(core.digest(Path(finite).read_bytes()) == FINITE_SHA, 'ISSUANCE_FINITE_PIN')
    inventory = read(package / 'inventory.private.json')
    installed = read(finite)
    core.require(inventory.get('installed_contract_file_sha256') == FINITE_SHA, 'ISSUANCE_PACKAGE_ORIGIN')
    entries = inventory['executable_sources']
    core.require(len(entries) == 17 and LAUNCHER in entries, 'ISSUANCE_17_SOURCE_PACKAGE')
    for path, entry in entries.items():
        source = package / 'executable_sources' / path.lstrip('/')
        core.require(source.resolve() == source.absolute(), 'ISSUANCE_SOURCE_SYMLINK')
        raw = source.read_bytes()
        core.require(core.digest(raw) == entry['sha256'], 'ISSUANCE_SOURCE_PIN')
        if path in installed['files']:
            core.require(installed['files'][path]['sha256'] == entry['sha256'], 'ISSUANCE_INSTALLED_SOURCE_PIN')
    modules = {Path(path).name: entry['sha256'] for path, entry in entries.items()
               if Path(path).parent == Path(native.RUNTIME)}
    core.require(len(modules) == 14 and core.digest(core.canonical(modules)) == native.SOURCE_SHA,
                 'ISSUANCE_INSTALLED_MODULE_SET')
    core.require(entries[LAUNCHER]['sha256'] == LAUNCHER_SHA and
                 core.digest((Path(__file__).parent / 'run_serialized_renewal.py').read_bytes()) == LAUNCHER_SHA,
                 'ISSUANCE_SERIALIZED_PIN')
    commands = {}
    for name in ('renewal', 'directory'):
        consumer = inventory['consumers'][name]
        commands[name] = executable_argv(consumer['installed_contract'])
        core.require(commands[name] == consumer['exec_argv'], 'ISSUANCE_EXECSTART_DRIFT')
        observed = installed['units'][consumer['unit']]
        properties = dict(line.split('=', 1) for line in observed['stdout'].splitlines() if '=' in line)
        core.require(observed['code'] == 0 and executable_argv(properties) == commands[name], 'ISSUANCE_FINITE_EXECSTART')
    core.require(commands['renewal'][1:] == ['-I', LAUNCHER, '--runtime', native.RUNTIME,
                 '--config', native.BASE + '/controller-fleet.json'], 'ISSUANCE_SERIALIZED_ENTRYPOINT')
    core.require('--directory-only' in commands['directory'] and '--gateway-routes' in commands['directory'],
                 'ISSUANCE_DIRECTORY_ENTRYPOINT')
    return dict(source_sha256=native.SOURCE_SHA, launcher_sha256=LAUNCHER_SHA, source_files=modules,
                exec_argv=commands, files={path: entry['sha256'] for path, entry in entries.items()},
                production_connections=0, production_mutations=0)


def fixture_boundary():
    marker = Path('/opt/fc-test/issuance-mode.json')
    core.require(os.geteuid() == 0 and marker.is_file() and read(marker).get('scope') == 'FRESH_TEST_ONLY',
                 'ISSUANCE_SANDBOX_ONLY')
    core.require(not any(line.split()[1] == '00000000' for line in
                 Path('/proc/net/route').read_text().splitlines()[1:]), 'ISSUANCE_NO_DEFAULT_ROUTE')


def materials(root, source_files, *, now=None):
    fixture_boundary()
    native.imports()
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
    from device_identity.device import DeviceIdentity
    from control.friends.access import Access
    from control.friends.restricted import DOMAIN, PROTOCOL, iso, utc, migrate
    root = Path(root)
    core.require(not root.exists(), 'ISSUANCE_FIXTURE_CREATE_ONLY')
    root.mkdir(mode=0o700, parents=True)
    root.chmod(0o755)
    now = int(time.time()) if now is None else now
    anchor, signer = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    family = os.urandom(16).hex()
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'fresh-owner-issuance-test')])
    issuer = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(signer.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(utc(now - 12005))
        .not_valid_after(utc(now - 12005 + 90 * 86400)).add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
        .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(signer.public_key()), False).sign(signer, None))
    crl = (x509.CertificateRevocationListBuilder().issuer_name(subject).last_update(utc(now - 12001))
        .next_update(utc(now + 2399)).add_extension(x509.CRLNumber(1), False).sign(signer, None))
    authority = issuer.public_bytes(Encoding.PEM).decode()
    private = lambda key: key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    anchor_raw = anchor.public_key().public_bytes_raw()
    identities, profiles, envelopes, directories = {}, {}, {}, {}
    for role, slot in (('NL1', 'NL'), ('NL2', 'NL2')):
        identity = DeviceIdentity.generate()
        identities[slot] = identity.reference
        public = base64.b64decode(identity.public_identity)
        key = Ed25519PrivateKey.from_private_bytes(identity._identity.get_private_key()[32:])
        claims = x509.Name([x509.NameAttribute(NameOID.SERIAL_NUMBER, identity.reference)] +
            [x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, claim) for claim in
             ('protocol=' + PROTOCOL, 'family=' + family, 'role=gateway', 'revision=1')])
        leaf = (x509.CertificateBuilder().subject_name(claims).issuer_name(subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(utc(now - 12005)).not_valid_after(utc(now + 2395))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), False)
            .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(
                'urn:family-connect:identity:' + public.hex())]), False).sign(signer, None))
        trust = dict(version=1, sequence=1, family=family, gateway=identity.reference, authority=authority,
                     minimum_revision=1, issued_at=now - 12005, expires_at=now - 12005 + 90 * 86400)
        payload = core.canonical(trust)
        envelopes[role] = dict(payload=base64.b64encode(payload).decode(),
                              signature=base64.b64encode(anchor.sign(DOMAIN + payload)).decode())
        profiles[role] = dict(authority=authority, certificate=leaf.public_bytes(Encoding.PEM).decode(),
            private_key=private(key).decode(), revocations=crl.public_bytes(Encoding.PEM).decode(),
            family=family, gateway=identity.reference, minimum_revision=1, minimum_crl=1)
        directories[role] = dict(version=1, family=family, issued_at=iso(now - 1), expires_at=iso(now + 3599),
            seeds=[dict(transport='telemost-webrtc', join_url='https://telemost.yandex.ru/j/issuance-' + role.lower(),
                        gateway=identity.reference)])
    routes = {node: dict(key=native.KEY, known_hosts=native.HOSTS if node == 'nl1' else native.HOSTS_SECONDARY,
                        target='family-restricted@' + address) for node, address in native.GATEWAYS.items()}
    configs = {}
    for role in ROLES:
        folder = root / role
        for name in ('live', 'state'):
            (folder / name).mkdir(mode=0o700, parents=True)
        folder.chmod(0o700)
        write(folder / 'anchor.pub', base64.b64encode(anchor_raw))
        database = None
        if role == 'RU':
            write(folder / 'live/issuer.key', private(signer))
            write(folder / 'live/issuer.json', envelopes['NL1'])
            write(folder / 'live/revocations.pem', crl.public_bytes(Encoding.PEM))
            write(folder / 'live/directory.json', directories['NL1'])
            (folder / 'live/gateways/nl-amsterdam-2').mkdir(mode=0o700, parents=True)
            (folder / 'live/gateways').chmod(0o700)
            write(folder / 'live/gateways/nl-amsterdam-2/issuer.json', envelopes['NL2'])
            write(folder / 'live/gateways/nl-amsterdam-2/directory.json', directories['NL2'])
            write(folder / 'live/admission.json', dict(version=2, eligibility='all_activated'))
            database = str(folder / 'access.db')
            access = Access(database)
            access.initialize()
            migrate(access)
            with access.db() as connection:
                connection.execute('CREATE TABLE IF NOT EXISTS restricted_crl_sequence '
                    '(singleton INTEGER PRIMARY KEY CHECK(singleton=1), sequence INTEGER NOT NULL)')
                connection.execute('INSERT INTO restricted_crl_sequence VALUES (1,1)')
            Path(database).chmod(0o600)
            services = ['fc-test-api.service', 'fc-test-chat.timer', 'fc-test-chat.service',
                        'family-connect-restricted-directory-sync.timer', 'family-connect-restricted-directory-sync.service']
        else:
            write(folder / 'live/gateway.json', profiles[role])
            write(folder / 'live/directory.json', directories[role])
            services = ['fc-test-gateway.service']
        config = dict(schema=1, role='RU' if role == 'RU' else 'NL', live=str(folder / 'live'),
            state=str(folder / 'state'), database=database, anchor=str(folder / 'anchor.pub'),
            anchor_sha256=core.digest(anchor_raw), api_archive=native.PUBLIC + '/api.pyz', api_sha256=mixed_runtime.api_sha(native.API_SHA),
            service_units=services, source_files=source_files, source_sha256=native.SOURCE_SHA,
            admission_mode='all_activated', gateway_ids=identities, gateway_slot='RU' if role == 'RU' else
            'NL' if role == 'NL1' else 'NL2')
        if role == 'RU':
            config['snapshot_target'] = routes['nl1']['target']
        else:
            folder.chmod(0o750)
            os.chown(folder, 0, 991)
            (folder / 'private').mkdir(mode=0o700)
            (folder / 'anchor.pub').rename(folder / 'private/anchor.pub')
            config['anchor'] = str(folder / 'private/anchor.pub')
            (folder / 'live').chmod(0o770)
            os.chown(folder / 'live', 0, 991)
            os.chown(folder / 'live/directory.json', 991, 991)
            config.update(native.canonical_locator(folder))
            (folder / 'locator.json').chmod(0o640)
            os.chown(folder / 'locator.json', 0, 991)
            (folder / 'live/gateway.json').unlink()
        config_path = folder / ('node.json' if role == 'RU' else 'private/node.json')
        write(config_path, config)
        configs[role] = str(config_path)
    controller = dict(schema=2, node_config=configs['RU'], coordinator_state=str(root / 'coordinator'),
        nl_source_sha256=native.SOURCE_SHA, ssh=routes['nl1'], approved_leaf_crl_schedule=True,
        secondary=dict(source_sha256=native.SOURCE_SHA, ssh=routes['nl2']))
    (root / 'coordinator').mkdir(mode=0o700)
    (root / 'private').mkdir(mode=0o700)
    write(root / 'private/controller.json', controller)
    write(root / 'private/gateway-routes.json', dict(schema=1, gateways={name: dict(gateway=identities[slot], ssh=routes[node])
        for name, slot, node in (('nl-amsterdam-1', 'NL', 'nl1'), ('nl-amsterdam-2', 'NL2', 'nl2'))}))
    write(root / 'fixture.json', dict(schema=1, created_at=now, configs=configs, gateway_ids=identities,
        anchor_sha256=core.digest(anchor_raw), signer_role='RU', source_sha256=native.SOURCE_SHA))
    return validate_initial(root, now)


def participants(root):
    native.imports()
    from node import construct
    fixture = read(Path(root) / 'fixture.json')
    for name in read(fixture['configs']['RU'])['source_files']:
        imported = sys.modules.get(name[:-3])
        if imported is not None:
            core.require(getattr(imported, '__file__', None) == native.RUNTIME + '/' + name, 'ISSUANCE_IMPORT_ORIGIN')
    result = {}
    try:
        for role in ROLES:
            participant, source = construct(Path(fixture['configs'][role]))
            result[role] = participant
            core.require(source == native.SOURCE_SHA and participant.role == ('RU' if role == 'RU' else 'NL'),
                         'ISSUANCE_NODE_ROLE')
    except BaseException:
        for participant in result.values():
            os.close(participant.pinned_archive_descriptor)
        raise
    return result


def validate_initial(root, now=None, *, require_due=True):
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    native.imports()
    from credential_renewal import evaluate
    import gateway_set
    now = int(time.time()) if now is None else now
    fixture = read(Path(root) / 'fixture.json')
    nodes = participants(root)
    try:
        authority = nodes['RU'].public_authority()
        signer_path = Path(root) / 'RU/live/issuer.key'
        signer = load_pem_private_key(signer_path.read_bytes(), None)
        core.require(all(not (Path(root) / role / 'live/issuer.key').exists() for role in ('NL1', 'NL2')),
                     'ISSUANCE_SIGNER_CUSTODY')
        result, validated = {}, {}
        for role, slot in (('NL1', 'NL'), ('NL2', 'NL2')):
            core.require(nodes[role].validator.anchor == nodes['RU'].validator.anchor and
                         core.digest(nodes[role].validator.anchor) == fixture['anchor_sha256'], 'ISSUANCE_COMMON_ANCHOR')
            profile = nodes[role].public_gateway()
            manifest = authority['authority'] if slot == 'NL' else authority['secondary_authority']
            snapshot = dict(schema=1, authority=manifest, crl=authority['crl'],
                            certificate=profile['certificate'], grants=authority['grants'])
            value = nodes['RU'].validator.validate(core.canonical(snapshot), now)
            gateway_set.bound_profile(value, profile, fixture['gateway_ids'][slot])
            decision = evaluate(value, now, all_activated=True)
            if require_due:
                core.require(decision['result'] == 'RENEWAL_REQUIRED' and set(decision['due']) == {'leaf', 'crl'},
                             'ISSUANCE_NATURAL_DUE')
            _, trust, issuer, crl, leaf = value
            core.require(signer.public_key().public_bytes_raw() == issuer.public_key().public_bytes_raw(),
                         'ISSUANCE_SIGNER_BINDING')
            core.require((leaf.not_valid_after_utc - leaf.not_valid_before_utc).total_seconds() == 14400 and
                         (crl.next_update_utc - crl.last_update_utc).total_seconds() == 14400, 'ISSUANCE_NORMAL_TTL')
            result[role] = dict(gateway=profile['gateway'], crl_sha256=core.digest(authority['crl'].encode()),
                leaf_sha256=core.digest(profile['certificate'].encode()),
                crl_sequence=crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number,
                leaf_expires_at=int(leaf.not_valid_after_utc.timestamp()), crl_expires_at=int(crl.next_update_utc.timestamp()),
                minimum_crl=profile['minimum_crl'], minimum_revision=profile['minimum_revision'],
                anchor_sha256=fixture['anchor_sha256'], due=decision['due'], normal_ttl=14400)
            validated[slot] = value
        gateway_set.shared(validated['NL'], validated['NL2'], fixture['gateway_ids'])
        core.require(not any((Path(root) / role / 'state/owner.json').exists() for role in ROLES), 'ISSUANCE_OWNER_PRESENT')
        return dict(status='PASS', scope='INITIAL_CRYPTO_AND_DUE_ONLY', observed_at=now, nodes=result,
                    source_sha256=native.SOURCE_SHA, actual_scheduled_issuance='NOT_RUN')
    finally:
        for node in nodes.values():
            os.close(node.pinned_archive_descriptor)


def verify_material_change(before, after):
    core.require(set(before['nodes']) == set(after['nodes']) == {'NL1', 'NL2'}, 'ISSUANCE_FLEET_INCOMPLETE')
    for role in ('NL1', 'NL2'):
        previous, current = before['nodes'][role], after['nodes'][role]
        core.require(all(previous[name] == current[name] for name in ('gateway', 'anchor_sha256', 'normal_ttl')),
                     'ISSUANCE_TRUST_CHANGED')
        core.require(current['crl_sequence'] > previous['crl_sequence'] and
                     current['minimum_crl'] == current['crl_sequence'] > previous['minimum_crl'] and
                     current['minimum_revision'] >= previous['minimum_revision'], 'ISSUANCE_FLOORS_NOT_ADVANCED')
        core.require(current['crl_sha256'] != previous['crl_sha256'] and
                     current['leaf_sha256'] != previous['leaf_sha256'] and
                     current['leaf_expires_at'] > previous['leaf_expires_at'] and
                     current['crl_expires_at'] > previous['crl_expires_at'], 'ISSUANCE_MATERIAL_NOT_ADVANCED')
    core.require(after['nodes']['NL1']['crl_sha256'] == after['nodes']['NL2']['crl_sha256'] and
                 after['nodes']['NL1']['crl_sequence'] == after['nodes']['NL2']['crl_sequence'], 'ISSUANCE_COMMON_CRL')


def terminal_archive(state, operation):
    native.imports()
    from credential_renewal import parse, read_private
    state = Path(state)
    core.require(not (state / 'owner.json').exists() and not (state / 'owner.json').is_symlink(), 'ISSUANCE_OWNER_PRESENT')
    ledger = parse(read_private(state / 'completed.json'))
    core.require(operation in ledger and ledger[operation]['result'] == 'CLEANED', 'ISSUANCE_NOT_CLEANED')
    archive = state / 'archive' / operation
    manifest = parse(read_private(archive / 'archive-manifest.json'))
    core.require(core.digest(core.canonical(manifest)) == ledger[operation]['manifest_sha256'], 'ISSUANCE_ARCHIVE_MANIFEST')
    for name, expected in manifest.items():
        core.require('/' not in name and name not in ('.', '..') and
                     core.digest(read_private(archive / name)) == expected, 'ISSUANCE_ARCHIVE_HASH')
    core.require(not any(path.name not in ('archive', 'completed.json', 'operation.lock') for path in state.iterdir()),
                 'ISSUANCE_REMAINING_OPERATION')
    return dict(result='CLEANED', operation_id=operation, manifest_sha256=ledger[operation]['manifest_sha256'],
                member_count=len(manifest))


def verify_local_completion(root, before):
    root = Path(root)
    record = read(root / 'coordinator/transaction.json')
    operation = record['operation_id']
    core.require(re.fullmatch(r'scheduled-[0-9]+-[a-f0-9]{16}', operation) and record['state'] == 'COMMITTED' and
                 record['commit_decided'] is True and record['first_cause'] is None, 'ISSUANCE_COMMIT_REQUIRED')
    after = validate_initial(root, require_due=False)
    verify_material_change(before, after)
    terminals = {role: terminal_archive(root / role / 'state', operation) for role in ROLES}
    for role in ('NL1', 'NL2'):
        ru_directory = root / ('RU/live/directory.json' if role == 'NL1' else
                               'RU/live/gateways/nl-amsterdam-2/directory.json')
        core.require(ru_directory.read_bytes() == (root / role / 'live/directory.json').read_bytes(),
                     'ISSUANCE_DIRECTORY_MISMATCH')
    return dict(scope='LOCAL_CRYPTO_AND_TERMINALS_NOT_PHYSICAL_ACCEPTANCE', operation=operation,
                transaction_sha256=core.digest((root / 'coordinator/transaction.json').read_bytes()),
                terminals=terminals, before=before, after=after, actual_scheduled_issuance='NOT_RUN')


def safe_record(**fields):
    core.require(set(fields) <= SAFE_FIELDS, 'ISSUANCE_EVIDENCE_FIELD')
    for name, value in fields.items():
        core.require(value is None or type(value) in (str, int, float), 'ISSUANCE_EVIDENCE_VALUE')
        if isinstance(value, str):
            core.require(len(value) <= 160 and not any(token in value for token in
                ('PRIVATE KEY', 'BEGIN ', '\n', '\r', 'payload', 'token=', 'password=', 'credential=')),
                'ISSUANCE_SECRET_EVIDENCE')
        if name.endswith('_sha256'):
            core.require(isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value), 'ISSUANCE_EVIDENCE_HASH')
        if name == 'reason':
            core.require(value in (None, 'PASS', 'REFUSED', 'UNKNOWN', 'NO_REPLAY', 'SOURCE_MISMATCH'),
                         'ISSUANCE_EVIDENCE_REASON')
        if name == 'outcome':
            core.require(value in ('PASS', 'REFUSED', 'UNKNOWN'), 'ISSUANCE_EVIDENCE_OUTCOME')
        if name == 'stage':
            core.require(value in ('INTENT', 'ACK', 'UNKNOWN'), 'ISSUANCE_EVIDENCE_STAGE')
        if name == 'action':
            core.require(value in READ_ACTIONS | WRITE_ACTIONS | {'READ_ONLY_SECURITY_SNAPSHOT'}, 'ISSUANCE_EVIDENCE_ACTION')
        if name == 'role':
            core.require(value in ROLES, 'ISSUANCE_EVIDENCE_ROLE')
        if name == 'generation':
            core.require(value in ('old', 'new'), 'ISSUANCE_EVIDENCE_GENERATION')
        if name in ('operation', 'sandbox_operation'):
            core.require(isinstance(value, str) and re.fullmatch('[a-z0-9-]{16,96}', value), 'ISSUANCE_EVIDENCE_OPERATION')
        if name == 'connection':
            core.require(isinstance(value, str) and re.fullmatch(r'[0-9.]+ [0-9]+ [0-9.]+ [0-9]+', value),
                         'ISSUANCE_EVIDENCE_CONNECTION')
        if name == 'at':
            core.require(type(value) in (float, int) and math.isfinite(value) and value > 0, 'ISSUANCE_EVIDENCE_TIME')
        if name == 'returncode':
            core.require(type(value) is int and -255 <= value <= 255, 'ISSUANCE_EVIDENCE_RETURN_CODE')
    return fields


class DispatchJournal:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    @contextmanager
    def locked(self):
        descriptor = os.open(self.directory / '.journal.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            metadata = os.fstat(descriptor)
            core.require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1 and
                         metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o600,
                         'ISSUANCE_JOURNAL_LOCK_METADATA')
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            os.close(descriptor)

    def intent(self, **fields):
        with self.locked():
            return self._intent(**fields)

    def _intent(self, *, operation, action, role, request_sha256, sandbox_operation, generation, connection):
        from scripts.owner_week_service_sandbox import save
        record = safe_record(stage='INTENT', at=time.time(), operation=operation, action=action, role=role,
            request_sha256=request_sha256, sandbox_operation=sandbox_operation, generation=generation, connection=connection)
        core.require(action in WRITE_ACTIONS, 'ISSUANCE_MUTATION_ACTION')
        token = core.digest(core.canonical(dict(operation=operation, action=action, role=role)))
        path = self.directory / (token + '.intent.json')
        core.require(not path.exists(), 'ISSUANCE_UNKNOWN_NO_REPLAY')
        for previous in self.directory.glob('*.intent.json'):
            acknowledgement = previous.with_name(previous.name.replace('.intent.json', '.ack.json'))
            core.require(not previous.is_symlink() and acknowledgement.is_file() and
                         not acknowledgement.is_symlink(), 'ISSUANCE_UNRESOLVED_INTENT')
            prior, ack = read(previous), read(acknowledgement)
            core.require(ack.get('stage') == 'ACK' and ack.get('returncode') == 0 and ack.get('outcome') == 'PASS' and
                         all(ack.get(key) == value for key, value in prior.items() if key not in ('stage', 'at')),
                         'ISSUANCE_UNRESOLVED_INTENT')
        save(path, record)
        return token

    def acknowledge(self, token, *, response_sha256, returncode, outcome):
        with self.locked():
            return self._acknowledge(token, response_sha256=response_sha256, returncode=returncode, outcome=outcome)

    def _acknowledge(self, token, *, response_sha256, returncode, outcome):
        from scripts.owner_week_service_sandbox import save
        core.require(re.fullmatch('[a-f0-9]{64}', token), 'ISSUANCE_INTENT_ID')
        intent = read(self.directory / (token + '.intent.json'))
        record = safe_record(**dict(intent, stage='ACK' if returncode == 0 and outcome == 'PASS' else 'UNKNOWN',
            at=time.time(), response_sha256=response_sha256, returncode=returncode, outcome=outcome))
        save(self.directory / (token + '.ack.json'), record)
        return record


def stage_role(root, destination, role):
    import shutil
    fixture_boundary()
    core.require(role in ROLES, 'ISSUANCE_NODE_ROLE')
    root, destination = Path(root), Path(destination)
    core.require(not (root / 'coordinator/transaction.json').exists() and all(
        not (root / node / 'state' / name).exists() for node in ROLES for name in ('owner.json', 'completed.json')),
        'ISSUANCE_FRESH_ROLE_STAGING_ONLY')
    core.require(not destination.exists(), 'ISSUANCE_ROLE_CREATE_ONLY')
    destination.mkdir(mode=0o700, parents=True)
    destination.chmod(0o755)
    def exact_copy(source, target):
        shutil.copy2(source, target)
        info = os.stat(source)
        os.chown(target, info.st_uid, info.st_gid)
        return target
    shutil.copytree(root / role, destination / role, copy_function=exact_copy)
    for folder, directories, unused in os.walk(root / role):
        relative = Path(folder).relative_to(root)
        info = Path(folder).stat()
        os.chown(destination / relative, info.st_uid, info.st_gid)
    write(destination / 'fixture.json', read(root / 'fixture.json'))
    if role == 'RU':
        (destination / 'private').mkdir(mode=0o700)
        for name in ('controller.json', 'gateway-routes.json'):
            exact_copy(root / 'private' / name, destination / 'private' / name)
        (destination / 'coordinator').mkdir(mode=0o700)
    expected = [str(destination / 'RU/live/issuer.key')] if role == 'RU' else []
    core.require(sorted(str(path) for path in destination.rglob('issuer.key')) == expected, 'ISSUANCE_SIGNER_CUSTODY')
    core.require(not any((destination / other).exists() for other in ROLES if other != role), 'ISSUANCE_FOREIGN_ROLE_MATERIAL')
    return dict(role=role, signer_present=role == 'RU', private_roles=[role],
                install_at=str(root), vm_launch_allowed=False)


def rebind_profile_after_copy(root, role):
    fixture_boundary()
    core.require(role in ('NL1', 'NL2'), 'ISSUANCE_NODE_ROLE')
    root = Path(root)
    folder = root / role
    core.require(not any((folder / 'state' / name).exists() for name in ('owner.json', 'completed.json')),
                 'ISSUANCE_FRESH_ROLE_STAGING_ONLY')
    configuration_path = folder / 'private/node.json'
    config = read(configuration_path)
    locator_path = folder / 'locator.json'
    core.require(config['role'] == 'NL' and config['source_sha256'] == native.SOURCE_SHA and
                 config['profile_locator'] == str(locator_path) and config['profile_locator_sha256'] ==
                 core.digest(locator_path.read_bytes()), 'ISSUANCE_LOCATOR_BINDING')
    native.imports()
    from control.friends.profile_store import Locator, metadata
    locator = read(locator_path)
    publisher = folder / 'live'
    current = publisher.stat()
    previous = locator['directory']['publisher_parent']
    core.require(previous['path'] == str(publisher) and all(previous[name] == value for name, value in
                 metadata(current).items()), 'ISSUANCE_PUBLISHER_METADATA')
    locator['directory']['publisher_parent'] = dict(path=str(publisher), **metadata(current),
                                                  device=current.st_dev, inode=current.st_ino)
    write(locator_path, locator, 0o640)
    config['profile_locator_sha256'] = core.digest(locator_path.read_bytes())
    write(configuration_path, config)
    Locator.load(locator_path).validate()
    return dict(role=role, locator_sha256=config['profile_locator_sha256'], profile_mode='0640',
                issuer_key_present=False, scope='FRESH_FILESYSTEM_BINDING_ONLY')


def receive_rpc(raw, invoke, context, journal):
    core.require(type(raw) is bytes and 0 < len(raw) <= 1048576, 'ISSUANCE_RPC_SIZE')
    try:
        envelope = json.loads(raw)
    except (ValueError, UnicodeError):
        raise core.Rejected('ISSUANCE_RPC_SCHEMA') from None
    core.require(type(envelope) is dict and set(envelope) == {'schema', 'operation', 'request'} and
                 type(envelope['schema']) is int and envelope['schema'] == 1 and
                 envelope['operation'] == 'CREDENTIAL_RENEWAL_RPC' and core.canonical(envelope) == raw,
                 'ISSUANCE_RPC_SCHEMA')
    request = envelope['request']
    core.require(type(request) is dict and set(request) == {'schema', 'role', 'action', 'operation_id',
                 'expected_source_sha256', 'payload'} and type(request['schema']) is int and
                 request['schema'] == 1 and request['role'] == 'NL' and
                 request['expected_source_sha256'] == native.SOURCE_SHA, 'ISSUANCE_RPC_SOURCE')
    fields = safe_record(action=request['action'], operation=request['operation_id'], role=context['role'],
        sandbox_operation=context['sandbox_operation'], generation=context['generation'], connection=context['connection'],
        request_sha256=core.digest(raw))
    core.require(fields['role'] in ('NL1', 'NL2') and fields['generation'] == 'new', 'ISSUANCE_NEW_BINDINGS_REQUIRED')
    token = journal.intent(**fields) if request['action'] in WRITE_ACTIONS else None
    try:
        answer = invoke(raw)
        core.require(type(answer.stdout) is bytes and len(answer.stdout) <= 1048576, 'ISSUANCE_RPC_RESPONSE_SIZE')
        response = json.loads(answer.stdout)
        core.require(len(answer.stdout) <= 1048576 and type(response) is dict and set(response) ==
            {'schema', 'role', 'operation_id', 'action', 'source_sha256', 'result', 'payload'}, 'ISSUANCE_RPC_RESPONSE')
        core.require(type(response['schema']) is int and response['schema'] == 1 and response['role'] == 'NL' and
            response['operation_id'] == request['operation_id'] and response['action'] == request['action'] and
            response['source_sha256'] == native.SOURCE_SHA and response['result'] in ('PASS', 'REJECTED'),
            'ISSUANCE_RPC_RESPONSE_BINDING')
    except BaseException:
        raise core.Rejected('ISSUANCE_OUTCOME_UNKNOWN_NO_REPLAY') from None
    outcome = 'PASS' if answer.returncode == 0 and response['result'] == 'PASS' else 'REFUSED'
    if token is not None:
        receipt = journal.acknowledge(token, response_sha256=core.digest(answer.stdout),
                                      returncode=answer.returncode, outcome=outcome)
    else:
        receipt = safe_record(**fields, stage='ACK' if outcome == 'PASS' else 'UNKNOWN', at=time.time(),
                              response_sha256=core.digest(answer.stdout), returncode=answer.returncode, outcome=outcome)
    core.require(outcome == 'PASS', 'ISSUANCE_RPC_REFUSED_NO_REPLAY')
    return answer.stdout, receipt


def canonical_snapshot(root, role, request):
    import importlib.util
    import zipfile
    core.require(role in ('NL1', 'NL2'), 'ISSUANCE_NODE_ROLE')
    native.imports()
    source = Path(__file__).resolve().parents[1] / 'control/friends/profile_snapshot.py'
    core.require(core.digest(source.read_bytes()) == SNAPSHOT_SOURCE_SHA, 'ISSUANCE_CANONICAL_SNAPSHOT_PIN')
    archive_path = Path(native.PUBLIC) / 'api.pyz'
    core.require(core.digest(archive_path.read_bytes()) == mixed_runtime.api_sha(native.API_SHA), 'ISSUANCE_API_PIN')
    with zipfile.ZipFile(archive_path) as archive:
        core.require(core.digest(archive.read('control/friends/profile_store.py')) == PROFILE_STORE_SHA,
                     'ISSUANCE_PROFILE_STORE_PIN')
    specification = importlib.util.spec_from_file_location('control.friends.profile_snapshot', source)
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    core.require(module.store.__file__ == native.PUBLIC + '/api.pyz/control/friends/profile_store.py',
                 'ISSUANCE_PROFILE_STORE_ORIGIN')
    locator = module.store.Locator.load(Path(root) / role / 'locator.json')
    return module.snapshot(locator, request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-package', type=Path)
    parser.add_argument('--finite', type=Path)
    parser.add_argument('--materials', type=Path)
    parser.add_argument('--source-manifest', type=Path)
    arguments = parser.parse_args()
    if arguments.audit_package:
        result = audit_sources(arguments.audit_package, arguments.finite)
    else:
        core.require(arguments.materials is not None and arguments.source_manifest is not None, 'ISSUANCE_ARGUMENTS')
        result = materials(arguments.materials, read(arguments.source_manifest)['source_files'])
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
