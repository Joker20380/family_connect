"""Offline native-consumer input preparation, not service qualification or a VM permit."""

import argparse
import base64
import copy
import json
import os
from pathlib import Path
import shlex
import stat
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_adapter as adapter
from scripts import owner_week_successor as core


REQUESTS = {
    'renewal': dict(client='production_transport.SshNode.call', action='inspect',
        response='schema/role/operation_id/action/source_sha256/result/payload',
        qualification='NATIVE_INSPECT_REQUIRED'),
    'directory': dict(client='scheduled_evaluate.read_gateway', action='READ_ONLY_SECURITY_SNAPSHOT',
        response='schema=1/profile/directory; no private_key',
        qualification='NATIVE_SNAPSHOT_REQUIRED'),
    'load': dict(client='monitor.remote', action='load',
        response='country=nl/observed_at/gateway_id and actual sample counters',
        qualification='NATIVE_SAMPLE_AND_SOURCE_REQUIRED'),
    'http': dict(client='friends_http.Handler.admitted_post', action='register',
        response='public_key/address/transport on registration; EOF rejection is negative only',
        qualification='ISOLATED_DISPOSABLE_IDENTITY_REGISTRATION_REQUIRED'),
}
PROPERTIES = ('User', 'Group', 'SupplementaryGroups', 'Environment', 'EnvironmentFiles',
    'ProtectSystem', 'ProtectHome', 'PrivateTmp', 'PrivateDevices', 'PrivateNetwork',
    'PrivateUsers', 'NoNewPrivileges', 'ReadWritePaths', 'ReadOnlyPaths', 'InaccessiblePaths',
    'TemporaryFileSystem', 'WorkingDirectory', 'RootDirectory', 'RootImage',
    'CapabilityBoundingSet', 'AmbientCapabilities', 'RestrictAddressFamilies',
    'SystemCallFilter', 'UMask', 'MemoryMax', 'TasksMax')
BINDING_KEYS = frozenset(('path', 'sha256', 'uid', 'gid', 'mode'))


def dependencies(value):
    result = {}

    def visit(entry):
        if isinstance(entry, dict):
            if BINDING_KEYS <= entry.keys():
                path = entry['path']
                core.require(isinstance(path, str) and path.startswith('/') and
                    '..' not in Path(path).parts, 'NATIVE_DEPENDENCY_PATH')
                binding = {key: entry[key] for key in sorted(BINDING_KEYS)}
                core.require(path not in result or result[path] == binding, 'NATIVE_DEPENDENCY_CONFLICT')
                result[path] = binding
            else:
                for child in entry.values():
                    visit(child)
        elif isinstance(entry, list):
            for child in entry:
                visit(child)

    visit(value)
    return result


def executable_argv(state):
    raw = state['ExecStart']
    core.require(raw.startswith('{ path=') and raw.count('argv[]=') == 1 and
        raw.count(' ; ignore_errors=') == 1, 'NATIVE_EXECSTART_FORM')
    arguments = shlex.split(raw.split('argv[]=', 1)[1].split(' ; ignore_errors=', 1)[0])
    core.require(arguments and arguments[0].startswith('/'), 'NATIVE_EXECSTART_PATH')
    return arguments


def source_bytes(path, expected):
    path = Path(path).absolute()
    core.require(path.resolve() == path, 'NATIVE_SOURCE_SYMLINK')
    metadata = core.binding(path)
    core.require(metadata['sha256'] == expected, 'NATIVE_SOURCE_HASH')
    return core.read_bound(path, metadata)


def prepare(previous, candidate, inventory, plan, tools, root, sources, installed_contract=None):
    core.require(plan['operation'] == previous['operation'] and
        core.digest(core.canonical(plan)) == previous['plan_sha256'], 'NATIVE_PLAN_BINDING')
    core.require(candidate['simulation_only'] is True and
        candidate['production_apply_allowed'] is False, 'NATIVE_PREVIEW_REQUIRED')
    transition = adapter.prepare_consumer_transition(previous, candidate, inventory, tools, root)
    original = previous['carriers']
    rendered = core.render_components(candidate)
    carriers = {path: copy.deepcopy(rendered[path]) for path in candidate['carriers']['files']}
    core.require(core.helper_hashes(candidate['carriers']) == previous['approved_helpers'],
        'NATIVE_HELPER_CHANGED')
    required = dependencies(original['configs'])
    entrypoints = {argument for unit in adapter.UNITS.values()
        for argument in executable_argv(inventory['RU']['units'][unit])
        if argument.startswith('/') and argument.endswith(('.py', '.pyz'))}
    if installed_contract is not None:
        supplemental = dependencies(installed_contract['files'])
        for path in entrypoints & supplemental.keys():
            core.require(path not in required or required[path] == supplemental[path],
                'NATIVE_INSTALLED_CONTRACT_CONFLICT')
            required[path] = supplemental[path]
    executable_sources = {path: entry for path, entry in required.items()
        if path.endswith(('.py', '.pyz')) and path not in original['files']}
    core.require(set(sources) <= set(executable_sources), 'NATIVE_SOURCE_SCOPE')
    retained = {}
    for path, local in sources.items():
        raw = source_bytes(local, executable_sources[path]['sha256'])
        retained[path] = dict(executable_sources[path], bytes_b64=base64.b64encode(raw).decode(),
            local_source=str(Path(local).absolute()))
    consumers = {}
    for name, unit in adapter.UNITS.items():
        role = 'root' if name in ('renewal', 'directory') else name
        installed = plan['prestate']['RU']['units'][unit]
        observed = inventory['RU']['units'][unit]
        arguments = executable_argv(installed)
        core.require(arguments == executable_argv(observed), 'NATIVE_EXECSTART_DRIFT')
        routes = [copy.deepcopy(route) for route in original['configs'][role]['routes']
            if route['argv'][-1] == ('restricted-sync' if role == 'root' else
                'register' if role == 'http' else 'load')]
        core.require(len(routes) == 2 and {route['argv'][-2].rsplit('@', 1)[1] for route in routes} ==
            {'185.10.158.212', '185.10.158.196'}, 'NATIVE_DESTINATION_SET')
        core.require(installed.get('User') in (('fc-load', str(routes[0]['uid'])) if role == 'load'
            else ('', 'root', '0')) and (role == 'http' or
            len({route['uid'] for route in routes}) == 1), 'NATIVE_UNIT_IDENTITY')
        selected = dependencies([original['configs'][role]['bindings'], routes])
        entrypoints = [argument for argument in arguments if argument.startswith('/') and
            argument.endswith(('.py', '.pyz'))]
        core.require(len(entrypoints) == 1, 'NATIVE_ENTRYPOINT_FORM')
        source_paths = sorted((set(selected) | set(entrypoints)) & set(executable_sources))
        consumers[name] = dict(unit=unit, role=role, exec_argv=arguments,
            entrypoint_bindings={path: copy.deepcopy(required.get(path)) for path in entrypoints},
            unbound_entrypoints=[path for path in entrypoints if path not in required],
            installed_contract=copy.deepcopy(installed),
            installed_properties={key: installed.get(key) for key in PROPERTIES},
            unobserved_properties=[key for key in PROPERTIES if key not in installed],
            identity=dict(uid=0 if role != 'load' else routes[0]['uid'],
                user=installed.get('User'), group=installed.get('Group'),
                supplementary_groups=installed.get('SupplementaryGroups'),
                numeric_gid='NOT_IN_RETAINED_UNIT_SNAPSHOT'),
            routes=routes, readonly_contract=copy.deepcopy(REQUESTS[name]),
            source_paths=source_paths, missing_sources=sorted(set(source_paths) - set(retained)),
            carrier_root=candidate['carriers']['roots'][role],
            transition=copy.deepcopy(transition['units'][unit]),
            result='NOT_RUN', native_ready=False)
    fixture_bindings = {path: dict(original=entry, replacement=None, result='TEST_FIXTURE_REQUIRED')
        for path, entry in required.items() if path not in original['files'] and path not in executable_sources}
    return dict(schema='fc-owner-week-native-input-preparation-v1', operation=candidate['operation'],
        installed_contract_sha256=core.digest(core.canonical(installed_contract))
            if installed_contract is not None else None,
        production_apply_allowed=False, native_ready=False, vm_launch_allowed=False,
        original_helpers=copy.deepcopy(previous['approved_helpers']),
        original_carriers=copy.deepcopy(original['files']), carriers=carriers,
        executable_sources=retained, required_sources=executable_sources,
        fixture_bindings=fixture_bindings, consumers=consumers,
        receiver_grants=copy.deepcopy(previous['grant_specs']),
        remaining=['TEST_ONLY_AUTHORITY_KEYS_TRUST_CONFIG_AND_DATA',
            'INSTALLED_ENTRYPOINT_AND_INTERPRETER_BINDINGS',
            'EXACT_RECEIVER_RUNTIME_AND_DESTINATION_BINDINGS', 'NUMERIC_GID_AND_ENVIRONMENT_FILES',
            'ISOLATED_HTTP_DISPOSABLE_IDENTITY_REGISTRATION', 'LIVE_UNIT_PROCESS_NAMESPACE_READBACK',
            'FOUR_NATIVE_RESULTS_AND_INDEPENDENT_GATEWAY_RECORDS'])


def write_package(output, report):
    output = Path(output).absolute()
    core.require(not output.exists() and output.parent.resolve() == output.parent and
        stat.S_IMODE(output.parent.stat().st_mode) == 0o700 and
        output.parent.stat().st_uid == os.getuid(), 'NATIVE_PRIVATE_OUTPUT')
    output.mkdir(mode=0o700)
    for section in ('original_carriers', 'carriers', 'executable_sources'):
        for name, entry in report[section].items():
            raw = base64.b64decode(entry['bytes_b64'], validate=True)
            core.require(core.digest(raw) == entry['sha256'], 'NATIVE_OUTPUT_HASH')
            target = output / section / name.lstrip('/')
            core.require('..' not in target.parts, 'NATIVE_OUTPUT_PATH')
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(raw)
            target.chmod(0o600)
    summary = copy.deepcopy(report)
    for section in ('original_carriers', 'carriers', 'executable_sources'):
        for entry in summary[section].values():
            entry.pop('bytes_b64')
    with (output / 'inventory.private.json').open('x') as stream:
        json.dump(summary, stream, sort_keys=True, indent=2)
        stream.write('\n')
    (output / 'inventory.private.json').chmod(0o600)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trust', type=Path, required=True)
    parser.add_argument('--trust-sha256', required=True)
    parser.add_argument('--tools', required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--sources', type=Path, required=True)
    parser.add_argument('--installed-contract', type=Path)
    parser.add_argument('--installed-contract-sha256')
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    os.umask(0o077)
    sys.addaudithook(core.no_external_effects)
    raw = arguments.trust.read_bytes()
    core.require(core.digest(raw) == arguments.trust_sha256, 'NATIVE_TRUST_HASH')
    trust = json.loads(raw)
    now = int(time.time())
    previous = core.load_predecessor(trust['root'], arguments.tools, trust, now)
    plan = json.loads(core.read_bound(Path(trust['root']) / 'plan.json', trust['files']['plan.json']))
    operation = 'preview-sandbox-native-' + uuid.uuid4().hex[:16]
    candidate = core.prepare_generation(previous, now, operation, dict(nl1=52212, nl2=52196))
    core.require(bool(arguments.installed_contract) == bool(arguments.installed_contract_sha256),
        'NATIVE_INSTALLED_CONTRACT_ARGUMENTS')
    installed = json.loads(source_bytes(arguments.installed_contract, arguments.installed_contract_sha256)) \
        if arguments.installed_contract else None
    report = prepare(previous, candidate, json.loads(arguments.inventory.read_bytes()), plan,
        arguments.tools, trust['root'], json.loads(arguments.sources.read_bytes()), installed)
    report['pinned_inputs'] = len(trust['files'])
    report['installed_contract_file_sha256'] = arguments.installed_contract_sha256
    write_package(arguments.output, report)
    print(json.dumps(dict(result='PREPARATION_ONLY', consumers=4, pinned_inputs=len(trust['files']),
        executable_sources=len(report['executable_sources']), vm_launch_allowed=False)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
