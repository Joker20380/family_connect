"""Actual isolated registry capture and restricted delivery between separate kernels."""
from contextlib import closing
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parents[3]
ROOT = Path('/var/lib/fc-physical-closure')
ACCESS = Path('/opt/apps/family_connect/friends-access')
RESTRICTED = ROOT/'source-authority'
NORMAL_API = Path('/opt/fc-native-input/normal-api.pyz')


def source_imports():
    sys.path.insert(0, str(SOURCE))
    normal = NORMAL_API
    if normal.is_file():
        import hashlib
        assert hashlib.sha256(normal.read_bytes()).hexdigest() == '8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe'
        sys.path.insert(0, str(normal))
    return normal


def seed_paid(access, device, now):
    from control.friends import paid_beta, support_ids
    with access.db() as database:
        support = support_ids.registered(database, device.reference)
        assert support is not None, 'EXISTING_SUPPORT_IDENTITY_REQUIRED'
        database.execute('UPDATE device_support SET platform=?,app_version=?,version_code=?,last_seen=? WHERE device=?',
            ('android', paid_beta.PAID_ANDROID_VERSION, paid_beta.PAID_ANDROID_VERSION_CODE, now, device.reference))
    with paid_beta.connection(access.path, write=True) as database:
        paid_beta.migrate(database)
        paid_beta.apply_event(database, support, 'payment', 'physical-fixture-payment',
            'synthetic-isolated-fixture-not-a-real-payment', now=now, period_start=now,
            paid_until=now+3600, apk_sha256=paid_beta.PAID_ANDROID_APK_SHA256)
        status = paid_beta.status(database, support, now)
        assert status['cohort'] and status['paid_allow'] and status['effective_state'] == 'active'
        records = database.execute('SELECT device,wg,tcp FROM devices').fetchall()
        assert len(records) == 1 and records[0]['device'] == device.reference
        return dict(zip(('device', 'public_key', 'tcp_id'), records[0]))


def seed():
    assert os.geteuid() == 0 and ROOT.is_dir() and SOURCE.stat().st_uid == 0
    assert Path('/etc/fc-fixture-role').read_text().strip() == 'RU'
    assert Path('/etc/hostname').read_text().strip() == 'fc-physical-ru'
    routes = json.loads(subprocess.check_output(['ip', '-j', 'route'], timeout=5))
    assert not any(route.get('dst') == 'default' for route in routes)
    normal = source_imports()
    from control.friends.access import Access
    from control.friends.chat import ChatAccess, message
    import RNS
    from control.friends.referrals import Referrals
    from control.friends.restricted import migrate
    from control.friends.gateway_routing import RoutingTransaction
    from control.friends import diagnostics, technical_metadata, support_ids
    from device_identity.device import load_or_create
    from scripts.service_notices import Notices
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
    from scripts import mesh_whole_state as whole
    from scripts.mesh_http_retirement import save
    assert str(normal if normal.is_file() else SOURCE) in sys.modules['control.friends.access'].__file__
    access = Access(ACCESS/'access.db')
    original_inode = (ACCESS/'access.db').stat().st_ino
    ChatAccess(access).initialize()
    (ACCESS/'referral.key').write_bytes(os.urandom(32))
    Referrals(access, (ACCESS/'referral.key').read_bytes()).initialize()
    migrate(access)
    contract = json.loads((SOURCE/'deploy/control-ha/sqlite-handoff-v2.json').read_bytes())
    path = SOURCE/contract['source']
    assert whole.digest(path.read_bytes()) == contract['source_sha256']
    specification = importlib.util.spec_from_file_location('control.friends.physical_handoff', path)
    handoff = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(handoff)
    with access.enrollment() as enrollment:
        routing = RoutingTransaction(enrollment)
        database = enrollment.database
        support_ids.create(database)
        if not routing.exists('gateway_routing_state'):
            routing.initialize_routing()
            database.execute('INSERT INTO gateway_routing_state VALUES(1,?,1)', ('0'*64,))
        if not routing.exists('gateway_selection_events'):
            routing.initialize_selection()
        handoff.migrate(database)
        database.execute('CREATE TABLE IF NOT EXISTS restricted_crl_sequence '
                         '(singleton INTEGER PRIMARY KEY CHECK(singleton=1), sequence INTEGER NOT NULL)')
        database.execute('INSERT OR IGNORE INTO restricted_crl_sequence VALUES(1,1)')
    identity_root = ROOT/'existing-client'
    identity_root.mkdir(mode=0o700)
    device = load_or_create(identity_root)
    code = access.invite()
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, 'activate', code)
    access.complete(device.prove_transport_key(challenge['challenge']), 'activate')
    chat_identity = RNS.Identity()
    chat_public = chat_identity.get_public_key().hex()
    chat = ChatAccess(access)
    challenge = chat.challenge(device.public_identity, device.wireguard_public_key, chat_public)
    chat.register(device.prove_transport_key(challenge['challenge']), chat_public,
                  chat_identity.sign(message(chat_public, device.reference, challenge['challenge'])).hex())
    chat_private = identity_root/'chat.identity'
    chat_private.write_bytes(chat_identity.get_private_key())
    chat_private.chmod(0o600)
    from control.friends import paid_beta
    report = json.dumps(dict(schema=1, report_id='d'*32,
                            platform='android' if normal.is_file() else 'linux',
                            version_code=paid_beta.PAID_ANDROID_VERSION_CODE if normal.is_file() else 1,
                            sampled_at_ms=int(time.time())*1000, consent=True, metrics={}))
    purpose = 'diagnostics:'+whole.digest(report.encode())
    challenge = access.challenge(device.public_identity, device.wireguard_public_key, purpose)
    diagnostics.request(access, ACCESS/'diagnostics.sqlite',
                        dict(proof=device.prove_transport_key(challenge['challenge']), report=report))
    if normal.is_file():
        save(ROOT/'paid-fixture.json', seed_paid(access, device, int(time.time())))
    with technical_metadata.store(ACCESS/'technical-metadata.sqlite'):
        pass
    notices = Notices(ACCESS/'notices.sqlite')
    notices.db.close()
    RESTRICTED.mkdir(mode=0o700)
    if normal.is_file():
        sys.path.insert(0, str(Path(__file__).parent))
        from normal_crypto import seed as seed_crypto
        seed_crypto(ROOT, RESTRICTED, access, device, handoff)
    else:
        key = Ed25519PrivateKey.generate()
        (RESTRICTED/'issuer.key').write_bytes(key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    save(RESTRICTED/'floors.json', dict(crl=1, generation=1))
    exports = ROOT/'source-exports'
    exports.mkdir(mode=0o700)
    save(exports/'notices.json', dict(version=1, events=[]))
    with access.db() as database:
        assert support_ids.registered(database, device.reference) is not None
        tables = sorted(row[0] for row in database.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    assert tables == sorted(json.loads(whole.CONTRACT.read_bytes())['observed_production_table_names'])
    assert (ACCESS/'access.db').stat().st_ino == original_inode
    save(ROOT/'state-seeded.json', dict(result='ACTUAL_REGISTRY_ACTIVATION_SEEDED', tables=tables,
        device=device.reference, client_public=device.public_identity, client_wireguard=device.wireguard_public_key,
        issuer_key_sha256=whole.digest((RESTRICTED/'issuer.key').read_bytes()), issuance='NOT_RUN'))


def chat_snapshot():
    source_imports()
    from control.friends.access import Access
    from control.friends.chat import ChatAccess
    from scripts.mesh_http_retirement import save
    assert (ROOT/'state-seeded.json').is_file(), 'SOURCE_REGISTRY_NOT_SEEDED'
    destination = ROOT/'source-chat-snapshot.json'
    assert not destination.exists(), 'SOURCE_CHAT_PUBLICATION_ALREADY_PREPARED_NO_REPLAY'
    registry = ChatAccess(Access(ACCESS/'access.db'))
    snapshot = registry.snapshot()
    assert len(snapshot['public_keys']) == 1, 'SOURCE_CHAT_EXISTING_IDENTITY_REQUIRED'
    save(destination, snapshot)
    return snapshot


def metadata(path):
    info = path.lstat()
    return dict(kind='directory' if path.is_dir() else 'file', uid=info.st_uid, gid=info.st_gid, mode=info.st_mode & 0o777)


def project(common, recipient):
    from control import mesh_host_rpc as rpc
    from scripts import mesh_capture_delivery as delivery
    from scripts import mesh_state_projection as projection
    from scripts import mesh_whole_state as whole
    from authority_inputs import INPUTS as authority_inputs
    from mailbox_inputs import INPUTS as mailbox_inputs
    runtime_input = rpc.digest(rpc.canonical(dict(authority=authority_inputs,
        libraries=mailbox_inputs['mailbox-runtime'])))
    roots = dict(access=str(ACCESS), restricted=str(RESTRICTED), journals=str(ROOT/'http-gate'),
                 exports=str(ROOT/'source-exports'))
    tables = {'access/access.db': json.loads(whole.CONTRACT.read_bytes())['observed_production_table_names'],
        'access/notices.sqlite': ['admins', 'events', 'device_admins', 'revisions', 'edit_operations'],
        'access/diagnostics.sqlite': ['snapshots'], 'access/technical-metadata.sqlite': ['device_metadata']}
    schemas = {name: whole.database_readback(Path(roots[name.split('/')[0]])/name.split('/')[1], members,
        whole.Budget(common['expires_at']))['schema_sha256'] for name, members in tables.items()}
    mapping = dict(schema=projection.SCHEMA, source_sha256=delivery.pin(projection.__file__)['sha256'],
        physical_target='NL1', logical_authority='RU', roots={}, entries={},
        target=dict(root=str(ROOT/'successor-state'), machine_id=recipient['machine_id'],
            api=dict(root='state/access', notices_export='state/exports/notices.json', physical_gateway='185.10.158.212')))
    baseline = json.loads((SOURCE/'deploy/friends/restricted/ru-state-projection-v1.json').read_bytes())['entries']
    identity = dict(name='root', uid=0, gid=0)
    for label, root in roots.items():
        root = Path(root)
        mapping['roots'][label] = dict(source=str(root), metadata=metadata(root))
        for child in sorted(root.iterdir()):
            name = label+'/'+child.name
            if name in {name+suffix for name in tables for suffix in ('-wal', '-shm')}:
                continue
            entry = dict(role='physical-state-transfer', source=str(child), producer='actual-isolated-runtime',
                barrier='six-actual-physical-closure-proofs', source_identity=identity, target_identity=identity,
                required=True, metadata=metadata(child))
            if label == 'access' and name not in tables and child.name != 'referral.key':
                assert name in baseline and baseline[name]['class'] not in projection.TRANSFERS, name
                classification = baseline[name]['class']
                assert classification in ('runtime', 'fence-evidence', 'retain-source')
                entry.update({'class': classification}, destination=None, disposition='retain-source')
                if classification == 'runtime':
                    entry.update(runtime_input_sha256=runtime_input,
                                 runtime_delivery='SEPARATE_VERIFIED_PACKAGE_REQUIRED')
            elif label == 'journals':
                entry.update({'class': 'history'}, destination='history/'+name, target_metadata=entry['metadata'],
                    content=dict(kind='opaque'), completeness='recursive-final-inventory',
                    descendant_modes=dict(directory=[0o700], file=[0o600]))
            else:
                entry.update({'class': 'authoritative'}, destination='state/'+name, target_metadata=entry['metadata'],
                             content=dict(kind='sqlite' if name in tables else 'opaque'))
                if child.is_dir():
                    entry.update(completeness='recursive-final-inventory', descendant_modes=dict(directory=[0o700], file=[0o600]))
            mapping['entries'][name] = entry
    projection.validate(mapping, roots, tables)
    projection.inventory(mapping, {label: Path(root) for label, root in roots.items()},
                         whole.Budget(common['expires_at']), tables)
    return roots, tables, schemas, mapping


def prepare(hosts, recipient):
    from control import mesh_host_rpc as rpc
    from scripts import mesh_capture_delivery as delivery
    from scripts import mesh_capture_rpc as capture_rpc
    from scripts import mesh_whole_state as whole
    from scripts.mesh_host_rpc import wrapper
    import closure_agent as agent
    import successor_agent as native
    agent.guard()
    assert native.ROLE == 'RU'
    common = hosts['RU']['plan']
    roots, tables, schemas, mapping = project(common, recipient)
    proofs = {}
    for value in hosts.values():
        for role, sealed in value['proofs'].items():
            path = ROOT/'http/proof.json' if role == 'http' else ROOT/'reader-delivered'/(role+'.json')
            proofs[role] = dict(sealed, path=str(path), sha256=None)
    plan = dict(schema='fc-mesh-whole-state-plan-v2', operation=common['operation'], old_owner='RU', new_owner='NL1',
        expires_at=common['expires_at'], manifest_sha256=common['manifest_sha256'], roots=roots, databases=tables,
        database_schemas=schemas, registry_tables=tables['access/access.db'], proofs=proofs,
        source_sha256=delivery.pin(whole.__file__)['sha256'], retirement_sha256=common['retirement_sha256'],
        contract_sha256=delivery.pin(whole.CONTRACT)['sha256'], http_pending_relative='journals/pending',
        projection=mapping, projection_sha256=rpc.digest(rpc.canonical(mapping)))
    binding = agent.document(ROOT/'capture-template.json', plan)
    root = ROOT/'source-capture'
    root.mkdir(mode=0o700)
    config = dict(schema=capture_rpc.SCHEMA, mode='host', root=str(root),
        operation=common['operation'], manifest_sha256=common['manifest_sha256'], expires_at=common['expires_at'],
        source=dict(role='RU', machine_id=rpc.MACHINE.read_text().strip(), boot_id=rpc.BOOT.read_text().strip()),
        target=dict(role='NL1', machine_id=recipient['machine_id']), generation=1,
        source_sha256=delivery.pin(capture_rpc.__file__)['sha256'], dependencies=capture_rpc.dependencies(),
        python=delivery.pin(sys.executable), capture=dict(template=binding, plan_path=str(root/'plan.json'), output=str(root/'captured')))
    config_binding = agent.document(ROOT/'capture-config.json', config)
    journal = ROOT/'capture-journal'
    journal.mkdir(mode=0o700)
    local = native.load('identity.json')
    endpoint = dict(schema=rpc.PURPOSE, root=str(journal), machine_id=local['machine_id'], role='RU', generation=1,
        controller=dict(machine_id=recipient['machine_id'], public=recipient['authority_public']),
        receipt_key=str(native.ROOT/'signing.key'), receipt_public=local['public'],
        **capture_rpc.bindings(Path(config_binding['path']), config_binding['sha256']))
    endpoint_binding = native.store(ROOT/'capture-endpoint.json', endpoint)
    node = rpc.Host(endpoint, endpoint_binding['sha256'])
    node.prepare()
    node.qualify_local()
    native.store(ROOT/'capture-entry.py', wrapper(Path(endpoint_binding['path']), endpoint_binding['sha256']))
    with (ROOT/'rpc-keys').open('a') as keys:
        keys.write('restrict,command="'+str(Path(sys.executable).resolve())+' -I -B '+str(ROOT/'capture-entry.py')+'" '+recipient['capture_ssh']+'\n')
        keys.flush(); os.fsync(keys.fileno())
    return dict(result='PHYSICAL_CAPTURE_RPC_PREPARED', template=plan, config=config,
                config_sha256=endpoint_binding['sha256'], receipt_public=local['public'])


def prepare_client(prepared):
    from scripts import mesh_capture_delivery as delivery
    from scripts import mesh_capture_rpc as capture_rpc
    import closure_agent as agent
    import successor_agent as native
    agent.guard()
    assert native.ROLE == 'NL1'
    root = ROOT/'client-capture'
    root.mkdir(mode=0o700)
    template = prepared['template']
    template_binding = agent.document(ROOT/'capture-template.json', template)
    assert template_binding == prepared['config']['capture']['template']
    peer = agent.read('peer-RU.json')
    journal = ROOT/'capture-outbound'
    journal.mkdir(mode=0o700)
    peer.update(config_sha256=prepared['config_sha256'], receipt_public=prepared['receipt_public'], journal=str(journal),
                ssh=dict(peer['ssh'], key=delivery.pin(ROOT/'capture-ssh')))
    peer_binding = native.store(ROOT/'capture-peer.json', peer)
    config = dict(prepared['config'], mode='client', root=str(root), peer=peer_binding,
        capture=dict(template=template_binding, plan_path=str(root/'plan.json'), output=str(root/'captured')))
    binding = agent.document(ROOT/'capture-client.json', config)
    value = capture_rpc.preflight(Path(binding['path']), binding['sha256'])
    assert value['result'] == 'NOT_STARTED'
    return dict(result='PHYSICAL_CAPTURE_RPC_PREFLIGHT_PASS', config=binding, observed=value)


def execute(proofs):
    from scripts import mesh_capture_delivery as delivery
    from scripts import mesh_capture_rpc as capture_rpc
    import closure_agent as agent
    import successor_agent as native
    agent.guard()
    assert native.ROLE == 'NL1'
    template = agent.read('capture-template.json')
    for role, proof in template['proofs'].items():
        proof['sha256'] = proofs['proofs'][role]['sha256']
    agent.document(ROOT/'client-capture/plan.json', template)
    binding = delivery.pin(ROOT/'capture-client.json')
    value = capture_rpc.remote(Path(binding['path']), binding['sha256'])
    assert value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    assert capture_rpc.remote(Path(binding['path']), binding['sha256'], readonly=True) == value
    return value


def export(recipient):
    from control import mesh_host_rpc as rpc
    from scripts import mesh_capture_delivery as delivery
    from scripts import mesh_capture_rpc as capture_rpc
    from scripts.mesh_host_rpc import wrapper
    import closure_agent as agent
    import successor_agent as native
    agent.guard()
    assert native.ROLE == 'RU'
    policy_path = ROOT/'capture-config.json'
    policy, template, budget = capture_rpc.load(policy_path, delivery.pin(policy_path)['sha256'])
    value = capture_rpc.observe(policy, template)
    assert value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    binding = delivery.pin(policy['capture']['plan_path'])
    assert binding['sha256'] == value['capture_plan_sha256']
    config = dict(schema=delivery.SCHEMA, operation=policy['operation'], manifest_sha256=policy['manifest_sha256'],
        expires_at=policy['expires_at'], source=dict(role='RU', machine_id=rpc.MACHINE.read_text().strip()),
        target=policy['target'], generation=policy['generation'], source_sha256=delivery.pin(delivery.__file__)['sha256'],
        dependencies=delivery.dependencies(), python=delivery.pin(sys.executable), plan=binding,
        capture=dict(path=policy['capture']['output'], sha256=value['capture_sha256']))
    config_binding = agent.document(ROOT/'export-config.json', config)
    journal = ROOT/'export-journal'
    journal.mkdir(mode=0o700)
    local = native.load('identity.json')
    endpoint = dict(schema=rpc.PURPOSE, root=str(journal), machine_id=local['machine_id'], role='RU', generation=1,
        controller=dict(machine_id=recipient['machine_id'], public=recipient['authority_public']),
        receipt_key=str(native.ROOT/'signing.key'), receipt_public=local['public'],
        **delivery.bindings(Path(config_binding['path']), config_binding['sha256']))
    endpoint_binding = native.store(ROOT/'export-endpoint.json', endpoint)
    node = rpc.Host(endpoint, endpoint_binding['sha256'])
    node.prepare()
    node.qualify_local()
    native.store(ROOT/'export-entry.py', wrapper(Path(endpoint_binding['path']), endpoint_binding['sha256']))
    with (ROOT/'rpc-keys').open('a') as keys:
        keys.write('restrict,command="'+str(Path(sys.executable).resolve())+' -I -B '+str(ROOT/'export-entry.py')+'" '+recipient['export_ssh']+'\n')
        keys.flush(); os.fsync(keys.fileno())
    snapshot = delivery.Snapshot(Path(config_binding['path']), config_binding['sha256'])
    return dict(result='ACTUAL_CAPTURE_EXPORTED', identity=snapshot.identity, source_boot=rpc.BOOT.read_text().strip(),
                config_sha256=endpoint_binding['sha256'], receipt_public=local['public'],
                inventory=snapshot.describe(), state=agent.read('state-seeded.json'))


def prepare_delivery(exported):
    from scripts import mesh_capture_delivery as delivery
    import closure_agent as agent
    import successor_agent as native
    agent.guard()
    assert native.ROLE == 'NL1'
    peer = agent.read('peer-RU.json')
    journal = ROOT/'export-outbound'
    journal.mkdir(mode=0o700)
    peer.update(config_sha256=exported['config_sha256'], receipt_public=exported['receipt_public'], journal=str(journal),
                ssh=dict(peer['ssh'], key=delivery.pin(ROOT/'export-ssh')))
    binding = native.store(ROOT/'export-peer.json', peer)
    config = dict(schema=delivery.SCHEMA+'-target', source_sha256=delivery.pin(delivery.__file__)['sha256'],
        dependencies=delivery.dependencies(), python=delivery.pin(sys.executable), identity=exported['identity'],
        source_boot=exported['source_boot'], peer=binding, destination=str(ROOT/'state-delivery'))
    binding = native.store(ROOT/'delivery-config.json', config)
    native.store(ROOT/'exported-state.json', exported['state'])
    return binding


def receive(exported):
    from control import mesh_host_rpc as rpc
    from scripts import mesh_capture_delivery as delivery
    from scripts import mesh_target_apply as apply
    binding = prepare_delivery(exported)
    received = delivery.retrieve(Path(binding['path']), binding['sha256'])
    plan = ROOT/'state-delivery/plan.json'
    result = apply.apply(plan, exported['identity']['plan_sha256'], ROOT/'state-delivery/captured',
                         exported['identity']['capture_sha256'])
    assert result['result'] == 'TARGET_APPLIED_INACTIVE'
    assert rpc.digest((ROOT/'successor-state/state/restricted/issuer.key').read_bytes()) == exported['state']['issuer_key_sha256']
    with closing(sqlite3.connect((ROOT/'successor-state/state/access/access.db').as_uri()+'?mode=ro', uri=True)) as database:
        state = exported['state']
        assert database.execute('SELECT device,public,wg,revoked FROM devices').fetchall() == [
            (state['device'], state['client_public'], state['client_wireguard'], 0)]
        assert database.execute('SELECT revoked FROM invites WHERE device=?', (state['device'],)).fetchall() == [(0,)]
    return dict(result='PHYSICAL_CAPTURE_DELIVERY_APPLY_PASS', received=received, applied=result,
                private_signer_material_delivered_only_to='NL1', existing_activated_identity_preserved=True,
                authority_admission='NOT_RUN', issuance='NOT_RUN')


if __name__ == '__main__':
    assert sys.argv[1:] in (['seed'], ['chat-snapshot'])
    os.umask(0o077)
    if sys.argv[1] == 'seed':
        seed()
    else:
        print(json.dumps(chat_snapshot(), sort_keys=True))
