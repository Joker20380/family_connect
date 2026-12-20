"""Verify an operator's detached SSH signature; never produce approval or effects."""

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid

from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


NAMESPACE = 'family-connect-owner-week-effects-v1'
PRINCIPAL = 'family-connect-owner-operator'
SCHEMA = 'fc-owner-plan-operator-approval-v1'
OPERATOR_PUBLIC_KEY_SHA256 = '3e9934135172c9b4bdc4667a57f253a42550983d11213c4686bf33dced3b3777'
DISPOSABLE_SCOPE = 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY'
DISPOSABLE_NAMESPACE = 'family-connect-owner-native-disposable-v1'
DISPOSABLE_PRINCIPAL = 'family-connect-disposable-authority'
DISPOSABLE_INTERRUPTION_BOUNDARIES = ('AFTER_EFFECT_BEFORE_DURABLE_ACK', 'COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL')

DISPOSABLE_READBACK = r'''
import base64,hashlib,json,os,subprocess,time
from pathlib import Path
def checked(argv):
 result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8,check=True,
  env={'PATH':'/usr/bin:/bin','LANG':'C'})
 return result.stdout
ports=[entry.name for entry in Path('/sys/class/virtio-ports').glob('*')
 if (entry/'name').is_file() and (entry/'name').read_text().strip()=='fc.fixture']
print(json.dumps(dict(role=Path('/etc/fc-fixture-role').read_text().strip(),
 marker=Path('/etc/fc-owner-kvm-test').read_text().strip(),pid1=Path('/proc/1/comm').read_text().strip(),
 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
 virtio=ports,devices=[name for name in ports if Path('/dev',name).exists()],
 links=json.loads(checked(['/usr/sbin/ip','-details','-j','address','show'])),
 routes=json.loads(checked(['/usr/sbin/ip','-4','-j','route','show','table','all'])),
 routes6=json.loads(checked(['/usr/sbin/ip','-6','-j','route','show','table','all'])),
 authority_sha256=hashlib.sha256(Path('/etc/fc-native-authority.pem').read_bytes()).hexdigest(),
 host_public_sha256=hashlib.sha256(Path('/etc/fc-native-host.pub').read_bytes()).hexdigest(),
 observed_at=int(time.time()),read_only=True)))
'''


def statement(candidate, previous, commands, not_before, not_after):
    value = candidate.value
    core.require(type(not_before) is int and type(not_after) is int and
                 value['created_at'] <= not_before < not_after <=
                 previous.descriptor.value['forward_expires_at'] - core.MIN_HEADROOM + 1,
                 'APPROVAL_WINDOW')
    core.require(set(commands) == set(contract.adapter.STAGES), 'APPROVAL_COMMAND_STAGES')
    core.require(all(type(entries) is list for entries in commands.values()), 'APPROVAL_COMMAND_LISTS')
    return dict(schema=SCHEMA, namespace=NAMESPACE, principal=PRINCIPAL,
        candidate_sha256=candidate.sha256, predecessor_sha256=previous.descriptor.sha256,
        operation=value['operation'], predecessor_operation=previous.descriptor.value['operation'],
        expires_at=value['expires_at'], forward_expires_at=value['forward_expires_at'],
        not_before=not_before, not_after=not_after,
        commands_sha256=contract.sha(commands), source_sha256=contract.sha(value['dependency_hashes']),
        own_resources_sha256=contract.sha(value['cleanup']['own']),
        preserved_resources_sha256=contract.sha(value['cleanup']['preserve']),
        authority_policy='UNCHANGED_RU_ONLY', no_replay=True,
        admission='FRESH_INDEPENDENT_INVENTORY_AND_ACTUAL_SWITCH_TTL120_REQUIRED',
        retirement='NOT_AUTHORIZED', rollback='NOT_AUTOMATIC', production_qualification='SEPARATELY_REQUIRED')


@dataclass(frozen=True)
class VerifiedApproval:
    statement_sha256: str
    signature_sha256: str
    operator_key_sha256: str
    candidate_sha256: str
    not_after: int


@dataclass(frozen=True)
class ProductionApprovalRequest:
    statement_path: Path
    signature_path: Path
    candidate: contract.FrozenDocument
    previous: contract.Predecessor
    commands: dict
    scratch: Path


@dataclass(frozen=True)
class DisposableApprovalRequest:
    statement_path: Path
    signature_path: Path
    test_public_key: dict
    candidate: contract.FrozenDocument
    previous: contract.Predecessor
    commands: dict
    capsule: dict
    runner_sha256: str
    configuration: contract.FrozenDocument
    scratch: Path


def disposable_statement(request, not_before, not_after):
    core.require(type(request) is DisposableApprovalRequest, 'DISPOSABLE_REQUEST_TYPE')
    core.require(type(not_before) is int and type(not_after) is int and
                 request.candidate.value['created_at'] <= not_before < not_after <=
                 request.previous.descriptor.value['forward_expires_at'] - core.MIN_HEADROOM + 1,
                 'DISPOSABLE_APPROVAL_WINDOW')
    core.require(set(request.commands) == set(contract.adapter.STAGES) and
                 all(type(commands) is list and commands for commands in request.commands.values()),
                 'DISPOSABLE_COMPLETE_NATIVE_COMMANDS_REQUIRED')
    config = request.configuration.value
    interruptions = config.get('interruptions', [])
    core.require(type(interruptions) is list and len(interruptions) <= 4 and
        len({contract.sha(point) for point in interruptions}) == len(interruptions), 'DISPOSABLE_INTERRUPTION_CATALOG')
    for point in interruptions:
        core.require(set(point) == {'stage', 'index', 'boundary'} and
            point['stage'] in ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE', 'SWITCH_CONSUMERS') and
            type(point['index']) is int and 0 <= point['index'] < len(request.commands[point['stage']]) and
            point['boundary'] in DISPOSABLE_INTERRUPTION_BOUNDARIES, 'DISPOSABLE_INTERRUPTION_SCOPE')
    probe = config.get('concurrency_probe')
    core.require(probe is None or probe == dict(stage='PREPARE_NEW_GENERATION', index=0,
        boundary='AFTER_EFFECT_BEFORE_DURABLE_ACK') and probe in interruptions, 'DISPOSABLE_CONCURRENCY_SCOPE')
    core.require(config['scope'] == DISPOSABLE_SCOPE and config['operation'] == request.candidate.value['operation'] and
                 set(config['targets']) == {'RU', 'NL1', 'NL2'} and config['production_credentials'] == [] and
                 config['network_mode'] == 'QEMU_DIRECT_LINKS_NO_DEFAULT_ROUTE', 'DISPOSABLE_CONFIG_SCOPE')
    core.require(len({value['boot_id'] for value in config['targets'].values()}) == 3 and
                 all(value['role'] == role for role, value in config['targets'].items()), 'DISPOSABLE_DISTINCT_TARGETS')
    profile = request.previous.descriptor.value.get('disposable_runtime')
    if profile is not None:
        core.require(config.get('runtime_bindings') == profile, 'DISPOSABLE_RUNTIME_BINDINGS_CHANGED')
        core.require(all(value['source_capsule_sha256'] == contract.sha(config['source_capsule'])
                         for value in profile.values()), 'DISPOSABLE_RUNTIME_CAPSULE_CHANGED')
        core.require(all(value['boot_id'] == config['targets'][role]['boot_id'] for role, value in profile.items()),
                     'DISPOSABLE_RUNTIME_BOOT_CHANGED')
    core.require(re.fullmatch(r'[a-f0-9]{64}', request.runner_sha256) and
                 request.test_public_key['sha256'] != OPERATOR_PUBLIC_KEY_SHA256,
                 'DISPOSABLE_RUNNER_OR_OPERATOR_KEY')
    return dict(schema='fc-owner-native-disposable-admission-v1', scope=DISPOSABLE_SCOPE,
        namespace=DISPOSABLE_NAMESPACE, principal=DISPOSABLE_PRINCIPAL,
        operation=request.candidate.value['operation'], candidate_sha256=request.candidate.sha256,
        predecessor_sha256=request.previous.descriptor.sha256, commands_sha256=contract.sha(request.commands),
        capsule_sha256=contract.sha(request.capsule), runner_sha256=request.runner_sha256,
        configuration_sha256=request.configuration.sha256, test_key_sha256=request.test_public_key['sha256'],
        not_before=not_before, not_after=not_after, production_effects_authorized=False,
        qualification='NOT_YET_PROVEN', deadline_policy='ORIGINAL_COLLECT_TO_SWITCH_120S_NO_EXTENSION')


def verify_disposable_network(observed, expected, authority_sha256, now, *, authenticated_elapsed_ns=None):
    fresh = type(observed['observed_at']) is int and 0 <= now - observed['observed_at'] < 30
    if authenticated_elapsed_ns is not None:
        fresh = (type(observed['observed_at']) is int and type(authenticated_elapsed_ns) is int and
                 0 <= authenticated_elapsed_ns < 30_000_000_000)
    identity = dict(read_only=observed['read_only'] is True, pid1=observed['pid1'] == 'systemd',
        marker=observed['marker'] == 'NO_PRODUCTION_AUTHORITY', role=observed['role'] == expected['role'],
        boot=observed['boot_id'] == expected['boot_id'] and bool(re.fullmatch(r'[a-f0-9-]{36}', observed['boot_id'])),
        virtio=len(observed['virtio']) == 1, devices=observed['virtio'] == observed['devices'],
        authority=observed['authority_sha256'] == authority_sha256,
        hostkey=observed['host_public_sha256'] == expected['host_public_sha256'],
        freshness=fresh)
    failures = [name for name, valid in identity.items() if not valid]
    core.require(not failures, 'DISPOSABLE_TARGET_IDENTITY:' + expected['role'] + ':' + ','.join(failures) +
        ':observed_at=' + str(observed['observed_at']) + ':verified_at=' + str(now))
    interfaces = observed['links']
    core.require(len({value['ifname'] for value in interfaces}) == len(interfaces), 'DISPOSABLE_DUPLICATE_INTERFACE')
    ethernet = [value for value in interfaces if value['link_type'] == 'ether']
    other = [value for value in interfaces if value['link_type'] != 'ether']
    core.require(len(ethernet) == len(expected['links']) and
                 {value['address'].lower() for value in ethernet} == set(expected['links']), 'DISPOSABLE_NETWORK_MACS')
    for value in other:
        core.require(value['ifname'] == 'lo' and value['link_type'] == 'loopback' or
                     value['ifname'] == 'fcopen31' and expected['role'] in ('NL1', 'NL2') and value['link_type'] == 'none' and
                     value.get('linkinfo', {}).get('info_kind') == 'tun' and
                     value.get('linkinfo', {}).get('info_data', {}).get('type') == 'tun', 'DISPOSABLE_FOREIGN_INTERFACE')
        if value['ifname'] == 'fcopen31':
            core.require(all(item['family'] == 'inet6' and item['scope'] == 'link' and item['prefixlen'] == 64 and
                             ipaddress.IPv6Address(item['local']).is_link_local for item in value['addr_info']),
                         'DISPOSABLE_TUN_ADDRESS')
    allowed_addresses = {'127.0.0.1', '::1'}
    for value in ethernet:
        reference = expected['links'][value['address'].lower()]
        core.require(re.fullmatch(r'52:54:00:87:[a-f0-9]{2}:[a-f0-9]{2}', value['address'].lower()) and
                     'UP' in value['flags'] and 'LOWER_UP' in value['flags'] and
                     [(item['local'], item['prefixlen']) for item in value['addr_info'] if item['family'] == 'inet'] ==
                     [(reference['address'], 32)], 'DISPOSABLE_INTERFACE_ADDRESS')
        allowed_addresses.add(reference['address'])
    peers = {value['peer'] for value in expected['links'].values()}
    main = [value for value in observed['routes'] if value.get('table', 'main') in ('main', 254)]
    core.require({value['dst'].removesuffix('/32') for value in main} == peers and len(main) == len(peers),
                 'DISPOSABLE_NETWORK_ROUTE_SET')
    for value in observed['routes'] + observed['routes6']:
        core.require(value.get('dst') not in ('default', '0.0.0.0/0', '::/0') and not value.get('gateway') and
                     value.get('type', 'unicast') in ('unicast', 'local', 'broadcast', 'multicast', 'unreachable'),
                     'DISPOSABLE_EXTERNAL_ROUTE')
        if value in observed['routes'] and value.get('table', 'main') not in ('main', 254):
            core.require(value.get('table') in ('local', 255) and value.get('type') in ('local', 'broadcast') and
                         value.get('dst', '').split('/')[0] in allowed_addresses | {'127.0.0.0', '127.255.255.255'},
                         'DISPOSABLE_OTHER_ROUTING_TABLE')
        if value in observed['routes6']:
            core.require(value.get('dev') in {item['ifname'] for item in interfaces} and
                         value.get('dst', '').startswith(('fe80:', 'ff00:', '::1')),
                         'DISPOSABLE_IPV6_EXTERNAL_ROUTE')
    for link, reference in expected['links'].items():
        interface = next(value['ifname'] for value in ethernet if value['address'].lower() == link)
        route = next(value for value in main if value['dst'].removesuffix('/32') == reference['peer'])
        core.require(route['dev'] == interface and route.get('prefsrc', route.get('src')) == reference['address'],
                     'DISPOSABLE_NETWORK_SOURCE')
    return dict(role=expected['role'], boot_id=observed['boot_id'], evidence_sha256=contract.sha(observed))


def verify_disposable_signature(request, now):
    from scripts import owner_week_production_backend as backend
    core.require(type(request) is DisposableApprovalRequest, 'DISPOSABLE_REQUEST_TYPE')
    core.require(request.capsule == backend.source_manifest(), 'DISPOSABLE_CAPSULE_CHANGED')
    raw = core.read_bound(request.statement_path, core.binding(request.statement_path), limit=32768)
    statement_value = json.loads(raw)
    expected = disposable_statement(request, statement_value['not_before'], statement_value['not_after'])
    core.require(raw == core.canonical(expected) and expected['not_before'] <= now < expected['not_after'],
                 'DISPOSABLE_STATEMENT_OR_WINDOW')
    key = request.test_public_key
    public = core.read_bound(key['path'], key, limit=16384)
    words = public.decode('ascii').strip().split()
    core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519' and
                 len(base64.b64decode(words[1], validate=True)) == 51, 'DISPOSABLE_PUBLIC_KEY')
    signature = core.read_bound(request.signature_path, core.binding(request.signature_path), limit=32768)
    with tempfile.TemporaryDirectory(prefix='disposable-signature-', dir=contract.adapter.private_root(request.scratch)) as temporary:
        directory = Path(temporary)
        allowed = directory / 'allowed-signers'
        allowed.write_text(DISPOSABLE_PRINCIPAL + ' namespaces="' + DISPOSABLE_NAMESPACE + '" ' + ' '.join(words[:2]) + '\n')
        allowed.chmod(0o600)
        detached = directory / 'signature'
        detached.write_bytes(signature)
        detached.chmod(0o600)
        result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', str(allowed), '-I', DISPOSABLE_PRINCIPAL,
            '-n', DISPOSABLE_NAMESPACE, '-s', str(detached)], input=raw, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=10, env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'HOME': str(directory)})
    core.require(result.returncode == 0 and core.read_bound(key['path'], key) == public and
                 core.read_bound(request.statement_path, core.binding(request.statement_path)) == raw and
                 core.read_bound(request.signature_path, core.binding(request.signature_path)) == signature,
                 'DISPOSABLE_SIGNATURE_NOT_VERIFIED')
    return dict(scope=DISPOSABLE_SCOPE, statement_sha256=core.digest(raw), test_key_sha256=key['sha256'],
        production_effects_authorized=False, qualification='NOT_YET_PROVEN')


def verify_disposable_environment(request, native, now):
    from scripts import owner_week_backend_primitives as primitives
    core.require(type(native) is primitives.PinnedPrimitives and native.scoped is not None and
                 native.scoped['candidate'].raw == request.candidate.raw and
                 native.scoped['previous'] == request.previous, 'DISPOSABLE_NATIVE_EXECUTOR_REQUIRED')
    signed = verify_disposable_signature(request, now)
    config = request.configuration.value
    core.require(request.previous.descriptor.value['owner']['key']['sha256'] != OPERATOR_PUBLIC_KEY_SHA256 and
                 request.candidate.value['generation']['owner']['key']['sha256'] != OPERATOR_PUBLIC_KEY_SHA256,
                 'DISPOSABLE_PRODUCTION_CREDENTIAL_FORBIDDEN')
    result = subprocess.run(['/usr/bin/python3', '-I', '-c', DISPOSABLE_READBACK], stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=15, env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})
    core.require(result.returncode == 0 and len(result.stdout) < 131072, 'DISPOSABLE_LOCAL_VM_BOUNDARY')
    local = json.loads(result.stdout)
    local_proof = verify_disposable_network(local, config['targets']['RU'], config['authority_sha256'], int(time.time()))
    runner = config['runner']
    core.require(runner['sha256'] == request.runner_sha256 and Path(runner['path']).is_relative_to('/opt/fc-source') and
                 core.digest(core.read_bound(runner['path'], runner)) == request.runner_sha256,
                 'DISPOSABLE_RUNNER_FILE_CHANGED')
    core.require(Path(sys.argv[0]).resolve() == Path(runner['path']).resolve(), 'DISPOSABLE_RUNNER_ENTRYPOINT')
    composition = native.scoped_composition()
    plan = composition['plan']
    allowed = set()
    core.require(config['credential_public_keys'] and type(config['credential_public_keys']) is list,
                 'DISPOSABLE_KEY_CATALOG_REQUIRED')
    for bound in config['credential_public_keys']:
        core.require(bound['sha256'] != OPERATOR_PUBLIC_KEY_SHA256 and
                     any(Path(bound['path']).is_relative_to(root) for root in ('/opt/fc-test', '/home/fc-login')),
                     'DISPOSABLE_KEY_PATH_OR_PRODUCTION_KEY')
        raw = core.read_bound(bound['path'], bound, limit=16384)
        words = raw.decode('ascii').strip().split()
        core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'DISPOSABLE_KEY_ENCODING')
        allowed.add(' '.join(words[:2]))
    agent = subprocess.run(['/usr/bin/ssh-add', '-L'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8,
        env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'SSH_AUTH_SOCK': plan['local']['agent_socket']})
    core.require(agent.returncode == 0 and agent.stdout and len(agent.stdout) < 32768 and
                 {' '.join(line.split()[:2]) for line in agent.stdout.decode('ascii').splitlines()} == allowed,
                 'DISPOSABLE_AGENT_HAS_FOREIGN_OR_MISSING_KEYS')
    image = config['image_preboot']
    core.require(set(image) == {'RU', 'NL1', 'NL2'}, 'DISPOSABLE_IMAGE_CUSTODY_REQUIRED')
    for role, target in config['targets'].items():
        custody = image[role]
        core.require(custody['role'] == role and custody['boot_id'] == target['boot_id'] and
                     custody['source_capsule_sha256'] == contract.sha(request.capsule) and
                     custody['runner_sha256'] == request.runner_sha256 and custody['foreign_credentials'] == [] and
                     custody['private_key_files'] and custody['network']['mode'] == 'none' and
                     custody['network']['host_interfaces'] == ['lo'] and custody['network']['published_ports'] == [] and
                     custody['mounts'] == config['approved_mounts'], 'DISPOSABLE_IMAGE_PREBOOT_UNBOUND')
    diagnostics = request.scratch/('disposable-auth-'+uuid.uuid4().hex)
    diagnostics.mkdir(mode=0o700)
    targets = read_disposable_targets(composition['route'], plan, config, evidence_dir=diagnostics)
    core.require(targets['RU']['boot_id'] == local_proof['boot_id'], 'DISPOSABLE_LOCAL_TARGET_DIVERGENCE')
    return dict(signed, local=local_proof, targets=targets, environment_verified=True,
        execution_scope=DISPOSABLE_SCOPE, first_qualification_allowed=True)


def read_disposable_targets(route, plan, config, *, evidence_dir=None):
    core.require(set(config['targets']) == {'RU', 'NL1', 'NL2'}, 'DISPOSABLE_CONFIG_SCOPE')
    def stderr_prefix(path):
        with path.open('rb') as stream:
            return dict(name=path.name, bytes=path.stat().st_size,
                prefix=stream.read(4096).decode('utf-8', 'replace'))
    def read_target(role):
        target = config['targets'][role]
        started = time.monotonic_ns()
        directory = None
        if evidence_dir is not None:
            directory = evidence_dir/role
            directory.mkdir(mode=0o700)
        try:
            keywords = dict(evidence_dir=directory) if directory is not None else {}
            remote = route.remote_json(plan, role, DISPOSABLE_READBACK, {}, timeout=15, **keywords)
        except Exception as error:
            if directory is not None:
                try:
                    refused = re.fullmatch(r'REMOTE_REFUSED:'+role+r':exit=(-?\d+)', str(error))
                    returncode = int(refused[1]) if refused else None
                    diagnostic = dict(scope='DIAGNOSTIC_NOT_AUTHORITY', target=target, role=role,
                        action='DISPOSABLE_AUTHORIZATION_READ', source_sha256=core.digest(DISPOSABLE_READBACK.encode()),
                        plan_sha256=plan['_sha256'], argv_sha256=contract.sha(route._ssh_argv(plan, role)),
                        started_monotonic_ns=started, finished_monotonic_ns=time.monotonic_ns(),
                        error_type=type(error).__name__, reason=str(error)[:512], returncode=returncode,
                        signal=-returncode if returncode is not None and returncode < 0 else None,
                        stderr=[stderr_prefix(path) for path in directory.glob('*.stderr')])
                    route.write_new(directory/'failure.json', core.canonical(diagnostic))
                except Exception as secondary:
                    error.add_note('AUTHORIZATION_DIAGNOSTIC_UNKNOWN:'+type(secondary).__name__)
            raise
        elapsed = time.monotonic_ns() - started
        return verify_disposable_network(remote, target, config['authority_sha256'], int(time.time()),
            authenticated_elapsed_ns=elapsed)
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = {role: pool.submit(read_target, role) for role in config['targets']}
        targets = {role: future.result() for role, future in pending.items()}
    return targets


def verify_existing_operator(request, now):
    core.require(type(request) is ProductionApprovalRequest, 'PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED')
    core.require(request.previous.descriptor.value['owner']['key']['sha256'] == OPERATOR_PUBLIC_KEY_SHA256,
                 'OPERATOR_KEY_NOT_PINNED')
    core.require(request.previous.origin not in ('DISPOSABLE_BASELINE', 'DISPOSABLE_ACCEPTED_GENERATION',
                 'OFFLINE_ACCEPTED_GENERATION'), 'PRODUCTION_REQUIRES_PRODUCTION_PREDECESSOR')
    contract.verify_sources()
    dependencies = request.candidate.value['dependency_hashes']
    core.require(all(dependencies.get(name) == digest for name, digest in contract.SOURCE_HASHES.items()),
                 'OPERATOR_APPROVAL_SOURCE_CHANGED')
    return verify(request.statement_path, request.signature_path, request.candidate, request.previous,
                  request.commands, now, request.scratch)


def verify(statement_path, signature_path, candidate, previous, commands, now, scratch):
    core.require(type(now) is int, 'APPROVAL_TIME')
    approval_raw = core.read_bound(statement_path, core.binding(statement_path), limit=32768)
    signature = core.read_bound(signature_path, core.binding(signature_path), limit=32768)
    approval = json.loads(approval_raw)
    expected = statement(candidate, previous, commands, approval['not_before'], approval['not_after'])
    core.require(approval_raw == core.canonical(expected), 'APPROVAL_EXACT_PLAN_SCOPE')
    core.require(approval['not_before'] <= now < approval['not_after'], 'APPROVAL_EXPIRED_OR_FUTURE')
    key = previous.descriptor.value['owner']['key']
    raw_key = core.read_bound(key['path'], key, limit=16384)
    words = raw_key.decode('ascii').strip().split()
    core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'APPROVAL_EXISTING_OPERATOR_KEY')
    decoded = base64.b64decode(words[1], validate=True)
    core.require(len(decoded) == 51 and decoded[:19] == b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00 ',
                 'APPROVAL_KEY_ENCODING')
    scratch = contract.adapter.private_root(scratch)
    with tempfile.TemporaryDirectory(prefix='operator-approval-', dir=scratch) as temporary:
        directory = Path(temporary)
        signer_path = directory / 'allowed-signers'
        signer_path.write_text(PRINCIPAL + ' namespaces="' + NAMESPACE + '" ' + ' '.join(words[:2]) + '\n')
        signer_path.chmod(0o600)
        signature_copy = directory / 'signature'
        signature_copy.write_bytes(signature)
        signature_copy.chmod(0o600)
        result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', str(signer_path),
            '-I', PRINCIPAL, '-n', NAMESPACE, '-s', str(signature_copy)], input=approval_raw,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
            env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'HOME': str(directory)})
    core.require(result.returncode == 0, 'OPERATOR_SIGNATURE_NOT_VERIFIED')
    core.require(core.read_bound(statement_path, core.binding(statement_path)) == approval_raw and
                 core.read_bound(signature_path, core.binding(signature_path)) == signature and
                 core.read_bound(key['path'], key) == raw_key, 'APPROVAL_CHANGED_DURING_VERIFY')
    return VerifiedApproval(core.digest(approval_raw), core.digest(signature), key['sha256'],
                            candidate.sha256, approval['not_after'])
