"""Stage the accepted normal API and real publishers before physical closure."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

SOURCE = Path('/opt/fc-rpc-source')
ROOT = Path('/var/lib/fc-physical-closure')
INPUT = Path('/opt/fc-native-input')
ACCESS = Path('/opt/apps/family_connect/friends-access')
sys.path.insert(0, str(SOURCE))
from scripts import mesh_normal_target as target
from scripts import mesh_successor_receiver as receiver
from scripts import mesh_static_close as static
from scripts.mesh_http_retirement import save


def store(path, value):
    save(path, value)
    return receiver.pin(path)


def paid_archive(root):
    from authority_inputs import document
    entry = document(INPUT, 'authority-sources')['files'][str(static.BASE/static.LEGACY_PAID)]
    raw = base64.b64decode(entry['source'], validate=True)
    assert 0 < len(raw) <= 32*1024*1024
    assert target.digest(raw) == entry['sha256'] == static.SOURCES[static.LEGACY_PAID], 'NORMAL_PAID_ARCHIVE_PIN'
    destination = root/'paid-reconcile.pyz'
    target.write_bytes(destination, raw)
    return receiver.pin(destination)


def prepare():
    assert os.geteuid() == 0 and Path('/etc/hostname').read_text().strip() == 'fc-physical-nl1'
    assert Path(sys.prefix) == ACCESS/'venv' and (ROOT/'successor-controller/plan.json').is_file()
    root = ROOT/'normal-inputs'
    root.mkdir(mode=0o700)
    common = json.loads((ROOT/'controller-plan.json').read_bytes())
    capture = json.loads((ROOT/'capture-template.json').read_bytes())
    receiver_plan = ROOT/'successor-controller/plan.json'
    distributed = json.loads(receiver_plan.read_bytes())
    business = json.loads((ROOT/'gateway-runtime/prepared.json').read_bytes())['business']
    routes = {role: dict(key=value['route']['key']['path'], known_hosts=value['route']['known_hosts']['path'],
                        target=value['route']['target']) for role, value in distributed['maintenance'].items()}
    modules = SOURCE/'deploy/friends/restricted/maintenance'
    files = {path.name: path for path in sorted(modules.glob('*.py'))}
    hashes = {name: receiver.pin(path)['sha256'] for name, path in files.items()}
    future = Path(capture['projection']['target']['root'])
    prefix = 'fc-mesh-successor-physical'
    node = dict(schema=1, role='RU', live=str(future/'state/restricted'), state=str(future/'state/restricted/renewal-state'),
        database=str(future/'state/access/access.db'), anchor=str(future/'state/restricted/anchor.pub'),
        anchor_sha256=business['anchor_sha256'], api_archive=str(INPUT/'maintenance-api.pyz'),
        api_sha256=receiver.pin(INPUT/'maintenance-api.pyz')['sha256'],
        service_units=[prefix+'-'+name for name in ('api.service', 'chat.timer', 'chat.service', 'directory.timer', 'directory.service')],
        source_files=hashes, source_sha256=target.digest(target.canonical(hashes)), admission_mode='all_activated',
        gateway_ids=business['gateway_ids'], gateway_slot='RU')
    node_binding = store(root/'node.json', node)
    coordinator = dict(schema=2, node_config=node_binding['path'], coordinator_state=str(future/'state/restricted/coordinator-state'),
        nl_source_sha256=distributed['maintenance']['NL1']['source_sha256'], ssh=routes['NL1'],
        secondary=dict(source_sha256=distributed['maintenance']['NL2']['source_sha256'], ssh=routes['NL2']),
        approved_leaf_crl_schedule=True)
    coordinator_binding = store(root/'coordinator.json', coordinator)
    mapping = store(root/'mapping.json', dict(schema='fc-mesh-normal-api-mapping-v1', activation_permitted=False,
        operation=common['operation'], plan_sha256=None, capture_sha256=None,
        projection_sha256=capture['projection_sha256'], **capture['projection']['target']['api'], derived_exports={}))
    paid = store(root/'paid-commands.json', {('gateway-ru' if role == 'RU' else 'nl-amsterdam-1' if role == 'NL1' else 'nl-amsterdam-2'):
        receiver.route_command(distributed['endpoints'][role]['route']) for role in ('RU', 'NL1', 'NL2')})
    chat_route = distributed['endpoints']['chat']['route']
    mailbox = Path('/opt/apps/family_connect/mailbox-pilot')
    settings = json.loads((mailbox/'settings.json').read_bytes())
    chat_node = store(root/'chat-node.json', dict(host=chat_route['host'], port=4242, public_key=settings['public_key']))
    imports = {path.relative_to(ACCESS/'app').as_posix(): receiver.pin(path) for path in (ACCESS/'app').rglob('*.py')}
    directory = store(root/'directory-routes.json', dict(schema=1, gateways={name: dict(gateway=business['gateway_ids'][slot],
        ssh=routes[role]) for name, role, slot in (('nl-amsterdam-1', 'NL1', 'NL'), ('nl-amsterdam-2', 'NL2', 'NL2'))}))
    publishers = dict(chat=dict(script=receiver.pin(ACCESS/'chat-sync.py'), imports=imports,
        bindings={'chat-node.json': chat_node, 'chat-sync-key': chat_route['identity'], 'chat-known-hosts': chat_route['known_hosts']}),
        paid=dict(archive=paid_archive(root), commands=paid),
        directory=dict(routes=directory))
    registration = distributed['endpoints']['NL1']
    tls = root/'tls'
    tls.mkdir(mode=0o700)
    subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2',
        '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost,IP:127.0.0.1,IP:10.87.0.1',
        '-keyout', str(tls/'privkey.pem'), '-out', str(tls/'fullchain.pem')], check=True, capture_output=True, timeout=20)
    for path in tls.iterdir():
        path.chmod(0o600)
    from authority_inputs import document
    installed = document(INPUT, 'authority-runtime')
    operational = {value['path']: value['sha256'] for value in installed['modules'].values()}
    for name in ('RNS', 'cryptography'):
        module = __import__(name)
        operational[module.__file__] = target.operational_digest(module.__file__)
    binding = target.prepare_configuration(root/'config.json', root=ROOT/'normal-runtime', target_root=future,
        mapping_template=Path(mapping['path']), archive=INPUT/'normal-api.pyz', runtime_files=files,
        node_config=Path(node_binding['path']), coordinator_config=Path(coordinator_binding['path']),
        tls=dict(root=str(tls), certificate=str(tls/'fullchain.pem'), private_key=str(tls/'privkey.pem'),
            bind='0.0.0.0', probe_host='127.0.0.1', server_name='localhost', port=8443),
        publishers=publishers, successor_receiver=dict(script=receiver.pin(SOURCE/'scripts/mesh_successor_distributed.py'),
            plan=receiver.pin(receiver_plan)), api_bindings=dict(registration_entry=receiver.pin(registration['entrypoint']),
            registration_key=registration['route']['identity'], registration_hosts=registration['route']['known_hosts']),
        load_publisher=json.loads((ROOT/'load-binding.json').read_bytes()), native_archive=INPUT/'maintenance-api.pyz',
        operational_files=operational, read_checks=[dict(path=str(future/'state/access/access.db'), identity=dict(name='root', uid=0, gid=0))],
        python=sys.executable, unit_prefix=prefix, restricted_dir='state/restricted', cycle_seconds=600)
    child = dict(schema='fc-mesh-transfer-operation-v1', **{name: common[name] for name in
        ('operation', 'manifest_sha256', 'expires_at', 'participants')}, source_sha256=receiver.pin(target.__file__)['sha256'],
        pinnedconfigs=dict(normal_target=binding))
    runtime = store(ROOT/'normal-runtime-plan.json', child)
    staged = target.stage(Path(runtime['path']), runtime['sha256'])
    assert staged['result'] == 'STAGED_INACTIVE'
    store(ROOT/'normal-staged.json', dict(runtime=runtime, configuration=binding, staged=staged))
    return dict(result='ACTUAL_NORMAL_RUNTIME_STAGED_INACTIVE', runtime=runtime, configuration=binding,
        production_changes=False, activation='NOT_RUN')


if __name__ == '__main__':
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).parent))
    assert sys.argv[1:] == ['prepare']
    print(json.dumps(prepare(), sort_keys=True))
