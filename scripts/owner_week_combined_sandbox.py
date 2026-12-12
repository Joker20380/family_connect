"""Sandbox-only combined preparation and fresh KVM launcher; never production apply."""

import argparse
import base64
import itertools
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_successor as core

CONSUMERS = ('renewal', 'directory', 'load', 'http')
GENERATIONS = ('old', 'new')
NODES = ('nl1', 'nl2')
CELLS = tuple(itertools.product(CONSUMERS, GENERATIONS, NODES))
CLIENTS = dict(renewal='SshNode.call:inspect', directory='scheduled_evaluate.read_gateway',
               load='monitor.remote', http='pinned-http:register')


def evaluate_matrix(records, operation, *, generations=GENERATIONS):
    core.require(generations in (GENERATIONS, ('old',)), 'COMBINED_MATRIX_SCOPE')
    grouped = {cell: [] for cell in CELLS if cell[1] in generations}
    failures = []
    if not isinstance(operation, str) or not operation:
        failures.append('OPERATION_UNKNOWN')
    if not isinstance(records, list):
        failures.append('INVALID_RECORDS')
        records = []
    for record in records:
        if not isinstance(record, dict):
            failures.append('INVALID_RECORD')
            continue
        cell = tuple(record.get(name) for name in ('consumer', 'generation', 'node'))
        if not all(isinstance(value, str) for value in cell) or cell not in grouped:
            failures.append('FOREIGN_CELL')
            continue
        grouped[cell].append(record)
    results = []
    for cell, entries in grouped.items():
        consumer, generation, node = cell
        reason = None
        status = 'NOT_RUN'
        if len(entries) > 1:
            reason, status = 'DUPLICATE', 'FAIL'
        elif entries:
            record = entries[0]
            status = record.get('status', 'UNKNOWN')
            if record.get('operation') != operation:
                reason, status = 'FOREIGN_OPERATION', 'FAIL'
            elif status == 'PASS':
                proof = record.get('proof', {})
                if not isinstance(proof, dict):
                    reason, status = 'INVALID_PROOF', 'UNKNOWN'
                elif proof.get('client') != CLIENTS[consumer] or proof.get('node') != node or proof.get('generation') != generation:
                    reason, status = 'NATIVE_BINDING', 'FAIL'
                elif not all(proof.get(name) == 'PASS' for name in
                    ('wrapper', 'socket', 'route_chain', 'receiver', 'response', 'causal_readback')):
                    reason, status = 'INCOMPLETE_PROOF', 'UNKNOWN'
                elif proof.get('operation') != operation or type(proof.get('attempt')) is not int or proof['attempt'] <= 0:
                    reason, status = 'ATTEMPT_BINDING', 'FAIL'
            elif status not in ('FAIL', 'UNKNOWN', 'NOT_RUN', 'PARTIAL'):
                status = 'UNKNOWN'
        if status != 'PASS':
            failures.append(':'.join(cell) + ':' + (reason or status))
        results.append(dict(consumer=consumer, generation=generation, node=node, status=status, reason=reason))
    return dict(status='PASS' if not failures else 'NOT_ACCEPTED', cells=results,
                first_failure=failures[0] if failures else None, failures=failures)


def attempt_path(root, generation, consumer, node, attempt, phase):
    core.require(generation in GENERATIONS and consumer in CONSUMERS and node in NODES, 'COMBINED_ATTEMPT_SCOPE')
    core.require(isinstance(attempt, int) and not isinstance(attempt, bool) and attempt > 0, 'COMBINED_ATTEMPT_ID')
    core.require(phase in ('intent', 'dispatched', 'acknowledged', 'readback'), 'COMBINED_ATTEMPT_PHASE')
    return Path(root) / ('-'.join((generation, consumer, node, str(attempt), phase)) + '.json')


def prepare_bindings(tree, root, consumer):
    from scripts.owner_week_service_sandbox import put, save
    from scripts.owner_week_load_sandbox import file_binding
    core.require(consumer in ('root', 'load'), 'COMBINED_BINDING_SCOPE')
    old = json.loads((root / (consumer + '-old.json')).read_bytes())
    new = json.loads((tree / 'opt/fc-test' / (consumer + '.json')).read_bytes())
    save(root / (consumer + '-old-bindings.intent.json'), dict(operation=old['operation'],
        generation='old', consumer=consumer, outcome='UNKNOWN', replay='FORBIDDEN'))
    expected = {value['path']: value for value in new['checked_bindings']}
    if consumer == 'root':
        old['config']['routes'] = [route for route in old['config']['routes'] if route['argv'][-1] == 'restricted-sync']
        core.require(len(old['config']['routes']) == 2, 'COMBINED_ROOT_ROUTES')
    for path, entry in old['files'].items():
        put(tree / path.lstrip('/'), base64.b64decode(entry['bytes_b64']), entry['mode'])
    checked = []

    def replace(value):
        if isinstance(value, dict):
            if set(value) == {'path', 'sha256', 'uid', 'gid', 'mode'}:
                actual = file_binding(value['path'], tree / value['path'].lstrip('/'))
                core.require(actual == expected.get(value['path'], value), 'COMBINED_SHARED_BINDING:' + value['path'])
                checked.append(actual)
                return actual
            return {key: replace(item) for key, item in value.items()}
        return [replace(item) for item in value] if isinstance(value, list) else value

    config = replace(old['config'])
    carrier = tree / old['carrier_root'].lstrip('/')
    previous = core.digest((carrier / 'route.json').read_bytes())
    wrapper = (carrier / 'ssh').read_text()
    core.require(wrapper.count(previous) == 1, 'COMBINED_WRAPPER_REFERENCE')
    put(carrier / 'route.json', core.canonical(config), 0o644)
    put(carrier / 'ssh', wrapper.replace(previous, core.digest(core.canonical(config))), 0o755)
    old.update(wrapper_sha256=core.digest((carrier / 'ssh').read_bytes()), checked_bindings=checked,
               route_sha256=core.digest(core.canonical(config)))
    if consumer == 'load':
        view = tree / old['load_view'].lstrip('/')
        view.mkdir(parents=True, exist_ok=True)
        shutil.copytree(carrier, view / carrier.name)
    core.require(old['operation'] != new['operation'] and old['carrier_root'] != new['carrier_root'] and
                 old['wrapper_sha256'] != new['wrapper_sha256'], 'COMBINED_GENERATIONS_IDENTICAL')
    for generation, spec in (('old', old), ('new', new)):
        put(tree / 'opt/fc-test' / (consumer + '-' + generation + '.json'), core.canonical(spec))
        save(root / (consumer + '-' + generation + '-bindings.json'), spec)


def permissions(tree):
    from scripts import owner_week_root_sandbox as native_root
    from scripts import owner_week_http_sandbox as native_http
    paths = {native_root.PRIVATE: (0, 0, 0o700), str(native_http.ROOT): (0, 0, 0o700),
             native_root.KEY: (0, 0, 0o600), str(native_http.KEY): (0, 0, 0o600),
             '/opt/fc-test': (0, 0, 0o700)}
    result = {}
    for path, expected in paths.items():
        metadata = (tree / path.lstrip('/')).lstat()
        actual = (metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode))
        core.require(actual == expected, 'COMBINED_PRIVATE_MODE:' + path)
        result[path] = dict(uid=actual[0], gid=actual[1], mode=actual[2])
    for original in ('family-connect-ssh-original', 'family-connect-http-ssh-original'):
        core.require((tree / 'run' / original).read_bytes() == (tree / 'usr/bin/ssh').read_bytes(), 'COMBINED_SSH_ORIGINAL')
    return result


def shared_fingerprint(tree):
    from scripts import owner_week_root_sandbox as native_root
    from scripts import owner_week_http_sandbox as native_http
    from scripts import owner_week_load_sandbox as native_load
    paths = [native_root.PRIVATE, native_root.KEY, native_root.HOSTS, native_root.HOSTS_SECONDARY,
             str(native_http.ROOT), str(native_http.KEY), str(native_http.HOSTS), native_load.KEY, native_load.HOSTS,
             native_root.BASE + '/controller-fleet.json', native_root.BASE + '/node-fleet.json', native_load.CONFIG,
             str(native_http.ARCHIVE.parent / 'gate')]
    result = {}
    for path in paths:
        start = tree / path.lstrip('/')
        for item in [start, *start.rglob('*')] if start.is_dir() else [start]:
            metadata = item.lstat()
            record = dict(uid=metadata.st_uid, gid=metadata.st_gid, mode=stat.S_IMODE(metadata.st_mode))
            if item.is_symlink():
                record['link'] = os.readlink(item)
            elif item.is_file():
                record['sha256'] = core.digest(item.read_bytes())
            result['/' + str(item.relative_to(tree))] = record
    return result


def finish_tree(tree, root):
    from scripts.owner_week_service_sandbox import put, save, run
    spec = json.loads((root / 'combined.json').read_bytes())
    put(tree / 'opt/fc-test/combined.json', core.canonical(spec))
    before = shared_fingerprint(tree)
    for consumer in ('root', 'load'):
        prepare_bindings(tree, root, consumer)
    from scripts import owner_week_load_sandbox as native_load
    for generation in GENERATIONS:
        load_spec = json.loads((tree / 'opt/fc-test' / ('load-' + generation + '.json')).read_bytes())
        native_load.public_directories(tree, (tree / native_load.BASE.lstrip('/'), tree / 'opt/fc-source',
            tree / load_spec['carrier_root'].lstrip('/'), tree / load_spec['load_view'].lstrip('/')))
    origins = {}
    for archive, module in (('/opt/fc-root-runtime/api.pyz', 'control.friends.profile_store'),
                             ('/opt/apps/family_connect/friends-awg/paid-transport.pyz', 'control.friends.transport_gateway')):
        code = ('import sys,importlib,json; sys.path.insert(0,' + repr(archive) + '); '
                'module=importlib.import_module(' + repr(module) + '); '
                'assert module.__file__ == ' + repr(archive + '/' + module.replace('.', '/') + '.py') + '; '
                'print(json.dumps(dict(origin=module.__file__)))')
        origins[module] = json.loads(run(['chroot', str(tree), '/usr/bin/python3.14', '-I', '-c', code]).stdout)
    from scripts import owner_week_http_sandbox as native_http
    pending_directory = tree / str(native_http.ARCHIVE.parent / 'gate/pending').lstrip('/')
    core.require(stat.S_ISDIR(pending_directory.lstat().st_mode), 'COMBINED_PENDING_DIRECTORY')
    pending = list(pending_directory.iterdir())
    core.require(not pending, 'COMBINED_INITIAL_PENDING')
    core.require(shared_fingerprint(tree) == before, 'COMBINED_SHARED_FIXTURE_CHANGED')
    save(root / 'combined-tree.json', dict(status='PASS', operation=spec['operation'], permissions=permissions(tree),
        isolated_origins=origins, initial_pending=[], native_execution='NOT_RUN', matrix=evaluate_matrix([], spec['operation']),
        shared_fingerprint=before, transition_barrier='NOT_RUN', timers='NOT_RUN', login_launcher='NOT_RUN'))


def prepare_bundle(root, arguments, *, runtime=False):
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_service_sandbox as sandbox
    from scripts import owner_week_load_sandbox as native_load
    from scripts import owner_week_root_sandbox as native_root
    from scripts import owner_week_http_sandbox as native_http
    core.require(not root.exists() and root.parent.resolve() == root.parent and
                 root.is_relative_to(Path('/mnt/data/family-connect-work')), 'COMBINED_NEW_PRIVATE_ROOT')
    root.mkdir(mode=0o700)
    operation = 'preview-sandbox-' + uuid.uuid4().hex[:16]
    sandbox.save(root / 'combined.json', dict(operation=operation, mode='combined-runtime' if runtime else 'combined-offline',
        physical_dispatch_allowed=runtime, synthetic_pending=False, production_connections=0, production_mutations=0))
    trust = json.loads(Path(arguments.trust).read_bytes())
    now = int(time.time())
    previous = core.load_predecessor(trust['root'], arguments.tools, trust, now)
    before = core.digest(core.canonical(previous))
    inventory = json.loads(Path(arguments.inventory).read_bytes())
    old = core.prepare_generation(previous, now, operation + '-old', dict(nl1=51212, nl2=51196))
    new = core.prepare_generation(old, now + 1, operation + '-new', dict(nl1=52212, nl2=52196))
    for generation, value in (('old', old), ('new', new)):
        transition = adapter.prepare_consumer_transition(previous, value, inventory, arguments.tools, trust['root'])
        overrides = {name: {key: entry[key] for key in ('override_b64', 'sha256')} for name, entry in transition['units'].items()}
        sandbox.save(root / (generation + '.json'), sandbox.fixture_spec(value, overrides))
        specs = dict(
            load=native_load.selected_inputs(arguments.native_inputs, value, transition['units'][adapter.UNITS['load']],
                json.loads(Path(arguments.load_identity).read_bytes())),
            root=native_root.selected_inputs(arguments.native_inputs, value, transition['units'],
                json.loads(Path(arguments.root_identity).read_bytes())),
            http=native_http.selected_inputs(arguments.native_inputs, value, transition['units'][adapter.UNITS['http']],
                json.loads(Path(arguments.http_metadata).read_bytes())))
        for consumer, spec in specs.items():
            sandbox.save(root / (consumer + ('-old' if generation == 'old' else '') + '.json'), spec)
    for consumer, location in (('root', arguments.root_dependencies), ('http', arguments.http_dependencies)):
        directory = Path(location)
        manifest = json.loads((directory.parent / 'dependencies.private.json').read_bytes())
        for relative, expected in manifest.items():
            source = directory / relative
            core.require(source.resolve().is_relative_to(directory.resolve()) and core.digest(source.read_bytes()) == expected,
                         'COMBINED_DEPENDENCY_PIN')
            sandbox.put(root / (consumer + '-dependencies') / relative, source.read_bytes())
        sandbox.save(root / (consumer + '-dependencies.json'), manifest)
    for name in sandbox.FILES:
        sandbox.put(root / 'source' / name, (sandbox.SOURCE / name).read_bytes(), 0o644)
    sandbox.save(root / 'sources.json', {name: core.digest((sandbox.SOURCE / name).read_bytes()) for name in sandbox.FILES})
    sandbox.save(root / ('preservation-before.json' if runtime else 'preservation.json'), dict(pinned_inputs_unchanged=before == core.digest(core.canonical(
        core.load_predecessor(trust['root'], arguments.tools, trust, now))), pinned_count=len(trust['files']),
        production_connections=0, production_mutations=0))
    return operation


def launch(root, arguments):
    from scripts import owner_week_service_sandbox as sandbox
    core.require(not root.exists(), 'COMBINED_NEW_PRIVATE_ROOT')
    capacity = sandbox.resource_admission(root)
    image = sandbox.command(['docker', 'image', 'inspect', sandbox.BASE_IMAGE, '--format', '{{.Id}}']).decode().strip()
    runner = sandbox.command(['docker', 'image', 'inspect', sandbox.RUNNER_IMAGE, '--format', '{{.Id}}']).decode().strip()
    preflight = sandbox.image_preflight(image, runner)
    operation = prepare_bundle(root, arguments, runtime=True)
    sandbox.save(root / 'launch.intent.json', dict(operation=operation, capacity=capacity, replay='FORBIDDEN'))
    sandbox.save(root / 'preflight.json', preflight)
    trust = json.loads(Path(arguments.trust).read_bytes())
    now = int(time.time())
    before = core.digest(core.canonical(core.load_predecessor(trust['root'], arguments.tools, trust, now)))
    return sandbox.execute_launch(root, trust, arguments.tools, now, before, image, runner)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--prepare', type=Path)
    modes.add_argument('--tree', type=Path)
    modes.add_argument('--run', type=Path)
    for name in ('trust', 'tools', 'inventory', 'native-inputs', 'load-identity', 'root-identity',
                 'http-metadata', 'root-dependencies', 'http-dependencies'):
        parser.add_argument('--' + name)
    arguments = parser.parse_args()
    if arguments.tree:
        from scripts.owner_week_service_sandbox import prepare_images
        prepare_images(arguments.tree, build_disks=False)
    else:
        core.require(all(getattr(arguments, name.replace('-', '_')) for name in
            ('trust', 'tools', 'inventory', 'native-inputs', 'load-identity', 'root-identity',
             'http-metadata', 'root-dependencies', 'http-dependencies')), 'COMBINED_INDEPENDENT_INPUTS_REQUIRED')
        if arguments.run:
            raise SystemExit(launch(arguments.run, arguments))
        print(prepare_bundle(arguments.prepare, arguments))


if __name__ == '__main__':
    main()
