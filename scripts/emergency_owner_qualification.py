"""Networkless qualification of finite emergency carriers, not weekly acceptance."""

import argparse
import ast
import base64
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

from scripts import emergency_owner_recovery as emergency
from scripts import owner_week_combined_sandbox as combined
from scripts import owner_week_http_sandbox as http
from scripts import owner_week_load_sandbox as load
from scripts import owner_week_root_sandbox as root_native
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core


WORK = Path('/mnt/data/family-connect-work')
INPUTS = WORK / 'week-successor-2b1-native-20261212/prepared-reviewed'


def module(path):
    raw = emergency.read(path)
    return emergency.isolated('_emergency_qualification_services', path, raw, {})


def transition(services, recovery, carriers, paths):
    source = services.corrected_remote(recovery.module.REMOTE)
    names = {'cr_mounts', 'cr_transform_mounts', 'cr_override'}
    tree = ast.Module(body=[node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name in names], type_ignores=[])
    import shlex
    scope = dict(shlex=shlex, Path=Path, require=emergency.require, CR_ALIAS='/run/fc-mesh-owner-control-20261202',
        P=dict(plan=dict(carriers=recovery.plan['carriers'], paths=paths,
                        predecessor=recovery.plan['predecessor'])))
    exec(compile(tree, 'accepted-consumer-renderer', 'exec'), scope)
    values = {}
    for name, role in (('family-connect-credential-renewal.service', 'root'),
                       ('family-connect-restricted-directory-sync.service', 'root'),
                       ('family-connect-server-load.service', 'load'),
                       ('family-connect-friends-http-candidate.service', 'http')):
        before = recovery.plan['prestate']['RU']['units'][name]
        mounts = scope['cr_transform_mounts'](before, role, carriers)
        raw = scope['cr_override'](mounts).encode()
        values[name] = dict(before=before, mounts=mounts,
            override_b64=base64.b64encode(raw).decode(), sha256=core.digest(raw))
    return values


def finite_spec(value, overrides, *, weekly=False):
    runtime = base64.b64decode(value['runtime']['source_b64'], validate=True)
    core.require(core.digest(runtime) == value['runtime']['sha256'], 'RUNTIME_HASH')
    lifetime = value['expires_at'] - value['created_at']
    core.require(lifetime == core.WEEK if weekly else 1800 <= lifetime <= 86400, 'EMERGENCY_WINDOW')
    components = core.render_components(value)
    selected = {name: entry for name, entry in components.items() if entry.get('scope') == 'RU'
                and entry['path'].startswith(('/run/systemd/system/', value['paths']['guard_package'] + '/'))}
    return dict(schema='fc-emergency-kvm-spec-v1', operation=value['operation'],
        source_preview_sha256=core.digest(core.canonical(value)), production_apply_allowed=False,
        authority='GENERATE_TEST_KEYS_INSIDE_NETWORKLESS_RUNNER', issued_at=value['created_at'],
        expires_at=value['expires_at'], forward_expires_at=value['forward_expires_at'], paths=value['paths'],
        ports=value['ports'], components=selected, consumer_overrides=overrides,
        native_consumer_acceptance='NOT_RUN', runtime_sha256=value['runtime']['sha256'],
        qualification_lifetime=core.WEEK if weekly else 86400)


def prepare(root, plan_directory, bundle, *, successor=None):
    core.require(not root.exists(), 'FRESH_QUALIFICATION_ONLY')
    capacity = sandbox.resource_admission(root)
    root.mkdir(mode=0o700)
    services = module(bundle / 'fc_week_services.py')
    recovery = services.Recovery(plan_directory, route_script=bundle / 'fc_week_route.py')
    recovery.successor.assert_fresh(recovery.plan)
    if successor is not None:
        core.require(successor['simulation_only'] is True and successor['production_apply_allowed'] is False
            and successor['parent_operation'] == recovery.plan['operation']
            and successor['expires_at'] - successor['created_at'] == core.WEEK
            and successor['runtime'] == recovery.plan['runtime']
            and core.helper_hashes(successor['carriers']) == core.helper_hashes(recovery.manifest),
            'SCOPED_WEEK_CANDIDATE')
    operation = 'emergency-qualification-' + uuid.uuid4().hex[:16]
    now = int(time.time())
    sandbox.save(root / 'combined.json', dict(operation=operation, mode='combined-runtime',
        physical_dispatch_allowed=True, synthetic_pending=False, production_connections=0, production_mutations=0,
        scope='FINITE_EMERGENCY_CHANNEL_ONLY_NOT_WEEKLY_OR_ISSUANCE_ACCEPTANCE'))
    sandbox.save(root / 'launch.intent.json', dict(operation=operation, replay='FORBIDDEN', at=now))
    sandbox.save(root / 'capacity.json', capacity)
    for generation in ('old', 'new'):
        plan = copy.deepcopy(recovery.plan)
        plan['operation'] = 'recovery-' + time.strftime('%Y%m%d-%H%M%S', time.gmtime(now)) + '-' + uuid.uuid4().hex[:8]
        if generation == 'old':
            plan['created_at'], plan['expires_at'] = now, now + 7200
        weekly = successor is not None and generation == 'new'
        if weekly:
            plan['created_at'], plan['expires_at'] = now, now + core.WEEK
            carriers = core.rebind_carriers(successor['carriers'], plan['operation'], now, now + core.WEEK)
        else:
            carriers = services.build_carriers(plan)
        runtime = plan['runtime']
        paths = core.paths_for(plan['operation'], runtime['sha256'])
        ports = {'nl1': 51212, 'nl2': 51196} if generation == 'old' else (
            successor['ports'] if weekly else emergency.PORTS)
        transitions = transition(services, recovery, carriers, paths)
        watchdog = dict(schema=1, role='watchdog', issued_at=plan['created_at'], expires_at=plan['expires_at'] - 1,
                        ports=list(ports.values()), audit=paths['audit'] + '/sessions')
        value = dict(operation=plan['operation'], created_at=plan['created_at'], expires_at=plan['expires_at'],
            forward_expires_at=plan['expires_at'] - 1, ports=ports, paths=paths, runtime=runtime,
            carriers=carriers, watchdog=watchdog, owner={}, agent_module_b64='',
            agent_module_sha256=core.digest(b''), login_launcher={})
        overrides = {name: {key: entry[key] for key in ('override_b64', 'sha256')}
                     for name, entry in transitions.items()}
        sandbox.save(root / (generation + '.json'), finite_spec(value, overrides, weekly=weekly))
        specs = dict(
            load=load.selected_inputs(INPUTS, value, transitions['family-connect-server-load.service'],
                dict(uid=994, gid=982, groups=[982], environment_files=[])),
            root=root_native.selected_inputs(INPUTS, value, transitions,
                dict(uid=0, gid=0, groups=[0], environment_files=[])),
            http=http.selected_inputs(INPUTS, value, transitions['family-connect-friends-http-candidate.service'],
                json.loads((WORK / 'week-successor-2b1-http-drain-rebind-20261212/http-metadata.private.json').read_bytes())))
        for consumer, spec in specs.items():
            sandbox.save(root / (consumer + ('-old' if generation == 'old' else '') + '.json'), spec)
    for consumer in ('root', 'http'):
        directory = WORK / ('week-successor-2b1-native-' + consumer + '-20261212/dependencies')
        manifest = json.loads((directory.parent / 'dependencies.private.json').read_bytes())
        for relative, expected in manifest.items():
            source = directory / relative
            core.require(source.resolve().is_relative_to(directory.resolve())
                and core.digest(source.read_bytes()) == expected, 'DEPENDENCY_PIN')
            sandbox.put(root / (consumer + '-dependencies') / relative, source.read_bytes())
        sandbox.save(root / (consumer + '-dependencies.json'), manifest)
    hashes = {}
    for name in sandbox.FILES:
        raw = (sandbox.SOURCE / name).read_bytes()
        if name == 'scripts/owner_week_service_sandbox.py':
            source = raw.decode()
            source = emergency.replace(source, "spec['schema'] == 'fc-owner-kvm-test-spec-v1'",
                                       "spec['schema'] == 'fc-emergency-kvm-spec-v1'")
            source = emergency.replace(source, "spec['operation'].startswith('preview-sandbox-')",
                "re.fullmatch(r'recovery-\\d{8}-\\d{6}-[a-f0-9]{8}',spec['operation']) is not None")
            source = emergency.replace(source, "spec['expires_at'] - spec['issued_at'] == core.WEEK",
                                       "((spec['qualification_lifetime']==86400 and "
                                       "1800 <= spec['expires_at'] - spec['issued_at'] <= 86400) or "
                                       "(spec['qualification_lifetime']==core.WEEK and "
                                       "spec['expires_at'] - spec['issued_at']==core.WEEK))")
            source = emergency.replace(source, "'/run/systemd/system/fc-mesh-preview-sandbox-'",
                                       "'/run/systemd/system/fc-mesh-' + spec['operation']")
            source = emergency.replace(source,
                "require(path.startswith('/run/fc-mesh-owner-control-20261202/') and 'preview-sandbox-' in path, 'PROXY_SCOPE')",
                "require(path in {value for generation in ('old','new') for value in "
                "json.loads(Path('/opt/fc-test/'+generation+'.json').read_bytes())['paths']['sockets'].values()}, 'PROXY_SCOPE')")
            source = emergency.replace(source, "category = ('banner_timeout'",
                "save('/opt/fc-test/ssh-result-'+generation+'-'+node+'-'+str(time.monotonic_ns())+'.json', dict(exit=response.returncode, "
                "stderr=response.stderr[:16384].decode(errors='replace')))\n        category = ('banner_timeout'")
            raw = source.encode()
        compile(raw, name, 'exec')
        sandbox.put(root / 'source' / name, raw, 0o644)
        hashes[name] = core.digest(raw)
    sandbox.save(root / 'sources.json', hashes)
    sandbox.save(root / 'scope.json', dict(operation=operation, plan_sha256=recovery.plan['_sha256'],
        bundle=recovery.plan['emergency'], helpers_unchanged=True, production_authority_copied=False,
        production_admission='NOT_GRANTED_BY_THIS_FIXTURE', old_generation='FRESH_SYNTHETIC_TEST_ONLY',
        qualification='REAL_SSH_SYSTEMD_CONSUMER_CONTRACTS_NOT_ISSUANCE',
        weekly_successor_sha256=core.digest(core.canonical(successor)) if successor is not None else None))
    return operation


def launch(root, runner):
    sandbox.require(not (root / 'physical.intent.json').exists(), 'PHYSICAL_NO_REPLAY')
    image = sandbox.command(['docker', 'image', 'inspect', sandbox.BASE_IMAGE, '--format', '{{.Id}}']).decode().strip()
    runner_id = sandbox.command(['docker', 'image', 'inspect', runner, '--format', '{{.Id}}']).decode().strip()
    sandbox.command(['docker', 'run', '--rm', '--network', 'none', '--read-only', '--entrypoint', '/bin/sh', runner_id,
        '-c', '/usr/bin/ssh -V && command -v ssh-keygen && command -v qemu-system-x86_64'], timeout=30)
    sandbox.save(root / 'physical.intent.json', dict(at=time.time(), image=image, runner=runner_id,
        replay='FORBIDDEN', scope='EMERGENCY_CHANNEL_QUALIFICATION'))
    name = 'fc-emergency-isolated-' + uuid.uuid4().hex
    code = None
    try:
        sandbox.command(['docker', 'create', '--name', name + '-export', '--network', 'none', image])
        try:
            sandbox.command(['docker', 'export', '-o', str(root / 'rootfs.tar'), name + '-export'], timeout=90)
        finally:
            sandbox.command(['docker', 'rm', name + '-export'])
        result = subprocess.run(['docker', 'run', '--rm', '--name', name, '--network', 'none',
            '--device', '/dev/kvm', *sandbox.resources.docker_resources(sandbox.resources.resource_profile()),
            '--read-only', '--tmpfs', '/tmp:exec,mode=1777', '--tmpfs', '/run:mode=755',
            '-v', str(root / 'source') + ':/src:ro', '-v', str(root) + ':/work', '--workdir', '/src',
            '--entrypoint', 'python3', runner_id, '/src/scripts/owner_week_service_sandbox.py', '--inside', '/work'],
            timeout=420)
        code = result.returncode
    finally:
        sandbox.run(['docker', 'rm', '-f', name], check=False)
        sandbox.command(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
            '--entrypoint', '/bin/chown', image, '-R', str(os.getuid()) + ':' + str(os.getgid()), '/work'])
        outcome = json.loads((root / 'result.json').read_bytes()) if (root / 'result.json').exists() else None
        accepted = (code == 0 and outcome is not None and sandbox.native_acceptance(outcome) == 'PASS'
                    and outcome.get('transport_run_acceptance') == 'PASS'
                    and outcome.get('process_cleanup') is True
                    and set(outcome.get('flush', {})) == set(sandbox.ROLES)
                    and all(record.get('acknowledged') is True and record.get('result') == 'PASS'
                            for record in outcome['flush'].values()))
        paths = ['rootfs', 'rootfs.tar'] + ([role + '.img' for role in sandbox.ROLES] if accepted else [])
        sandbox.command(['docker', 'run', '--rm', '--network', 'none', '-v', str(root) + ':/work',
            '--entrypoint', '/bin/rm', image, '-rf', *['/work/' + name for name in paths]], timeout=60)
        for path in root.glob('*.sock'):
            path.unlink()
        sandbox.save(root / 'emergency-acceptance.json', dict(accepted=accepted, inside_exit=code,
            native_consumers=(outcome or {}).get('native_consumers'), container_absent=not sandbox.run(
                ['docker', 'ps', '-aq', '--filter', 'name=^/' + name + '$']).stdout.strip(),
            disks_retained=sorted(path.name for path in root.glob('*.img')),
            combined_functional_acceptance=(outcome or {}).get('native_functional_acceptance'),
            production_connections=0, production_mutations=0, issuance='NOT_RUN', weekly_acceptance='NOT_RUN'))
    return 0 if accepted else 1


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--runner')
    parser.add_argument('--successor', type=Path)
    args = parser.parse_args()
    if args.runner:
        return launch(args.root, args.runner)
    print(prepare(args.root, args.plan, args.bundle,
        successor=json.loads(args.successor.read_bytes()) if args.successor else None))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
