"""Production contract and plan-bound approval verification; no effects execute here."""

import copy
from dataclasses import asdict, dataclass
from enum import Enum
import json
import os
from pathlib import Path
import re
import stat
from typing import Protocol

from scripts import owner_week_adapter as adapter
from scripts import owner_week_preflight as preflight
from scripts import owner_week_successor as core
from scripts import owner_week_transition_evidence as transition


PLAN_SCHEMA = 'fc-owner-production-candidate-v2'
INVENTORY_SCHEMA = 'fc-owner-final-inventory-v1'
ADMISSION_SCHEMA = 'fc-owner-offline-admission-v2'
RECEIPT_SCHEMA = 'fc-owner-accepted-generation-v2'
SCOPE = 'OFFLINE_CONTRACT_ONLY'
CATEGORIES = frozenset(('ports', 'units', 'sockets', 'directories'))
RUNTIME14 = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
SOURCE_HASHES = {
    'owner_week_mixed_runtime.py': 'c6a92e8e716ea1ae2a80ec4903e6484c4e95021db1817a34853db6b99be644ee',
    'owner_week_consumer_batch_reader.py': '53f5985eb4db3740292ec00f97137c428a7b9b0148aa51fac4dee5fadec534a5',
    'owner_week_process_evidence.py': 'd42404a110b334d5987cdf48e0576a8b9f44519a6787d632476cb82812611f99',
    'owner_week_lifecycle_reader.py': 'a476fe92781fea0794a5ceb0ad23088df4ff8d9b55c031290640c22184aed2db',
    'owner_week_command_acceptance.py': '57bd00d2ebb3cd0cadd429f3f34e3d28871010c263f41206dd497ba44a8b677f',
    'owner_week_successor.py': 'd931d1db055f6af85cef49f22edb4a8e8e4cc6e5a839a6e41ccb9d6668e13ae0',
    'owner_week_preflight.py': 'b23228b06f3141c6b6c9684bfddabd2c6db802ede3902791fef97eeddb29eb92',
    'owner_week_adapter.py': 'e88b79fcf5094c71139a2f270abbf52291d18c1271572b2919a9eefabc1c860e',
    'owner_week_generation.py': 'c42ba4ee281d97ec439eb5f0a07f8cd5a5243017b575a5f0e08e7fd1a6f98d2f',
    'owner_week_native_plan.py': '17635956f0b94189fe33c3cf70c12431b49c388745df65a7310b6d71ab08786e',
    'owner_week_operator_approval.py': 'be1b5404c0e7b2b0b2ab4ff75b9ed7331c17248d668b18cfe6454a701f950c16',
    'owner_week_login_adapter.py': 'cdb83fe77e9d90bb6f71fccc68272769613122504850b735f964ce1fb8249135',
    'owner_week_backend_primitives.py': '1d4a6977fb714148f31badeba5d512836a510b14d61b172bbb1a26bb349c58d5',
}
Rejected = core.Rejected
require = core.require


def sha(value):
    return core.digest(core.canonical(value))


def timestamp(value):
    require(type(value) is int and value >= 0, 'TIMESTAMP_TYPE')
    return value


def checksum(value):
    require(type(value) is str and len(value) == 64 and
            all(char in '0123456789abcdef' for char in value), 'SHA256_TYPE')
    return value


def guarded(function):
    def checked(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (KeyError, TypeError, IndexError, AttributeError, ValueError) as error:
            if isinstance(error, Rejected):
                raise
            raise Rejected('INCOMPLETE_OR_MALFORMED_EVIDENCE') from error
    return checked


@dataclass(frozen=True)
class FrozenDocument:
    raw: bytes

    @classmethod
    def freeze(cls, value):
        return cls(core.canonical(value))

    @property
    def value(self):
        return json.loads(self.raw)

    @property
    def sha256(self):
        return core.digest(self.raw)


@dataclass(frozen=True)
class Predecessor:
    descriptor: FrozenDocument
    plan_sha256: str
    evidence_sha256: str
    lineage: tuple[str, ...]
    origin: str


@dataclass(frozen=True)
class OfflineEvidence:
    """Explicit test attestation, never an owner signature or execution permission."""

    document_sha256: str
    source_sha256: str
    scope: str = SCOPE
    executions: tuple[transition.ExecutionObservation, ...] = ()

    def verify(self, document, source):
        require(self.scope == SCOPE and self.document_sha256 == sha(document) and
                self.source_sha256 == source, 'UNATTESTED_OFFLINE_EVIDENCE')


def verify_sources():
    for name, expected in SOURCE_HASHES.items():
        require(core.digest(Path(__file__).with_name(name).read_bytes()) == expected, 'SOURCE_CHANGED')


def read_private_document(path, expected_sha256):
    path = Path(path).absolute()
    require(path.resolve() == path, 'SYMLINK')
    metadata = path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.geteuid() and
            stat.S_IMODE(metadata.st_mode) == 0o600 and metadata.st_nlink == 1, 'PRIVATE_PERMISSIONS')
    parent = path.parent.stat()
    require(parent.st_uid == os.geteuid() and stat.S_IMODE(parent.st_mode) == 0o700, 'PRIVATE_PARENT')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream:
        require(os.fstat(stream.fileno()) == metadata, 'FILE_CHANGED')
        raw = stream.read()
        require(os.fstat(stream.fileno()) == metadata, 'FILE_CHANGED')
    require(core.digest(raw) == checksum(expected_sha256), 'FILE_HASH')
    return json.loads(raw)


def load_legacy_predecessor(root, tools, trust, trusted_sha256, now):
    verify_sources()
    require(sha(trust) == checksum(trusted_sha256), 'TRUST_HASH')
    previous = core.load_predecessor(root, tools, trust, timestamp(now))
    require(previous['simulation_only'] is False and 'simulation_parent' not in previous,
            'SIMULATION_PREDECESSOR')
    return Predecessor(FrozenDocument.freeze(previous), previous['plan_sha256'],
                       previous['accepted_evidence_sha256'], (previous['operation'],), 'LEGACY_ACCEPTED')


def load_scoped_predecessor(root, tools, manifest, trusted_sha256, services_source, now):
    from scripts import owner_week_generation
    verify_sources()
    require(sha(manifest) == checksum(trusted_sha256), 'TRUST_HASH')
    previous = owner_week_generation.load_emergency(root, manifest, tools, services_source, timestamp(now))
    return Predecessor(FrozenDocument.freeze(previous), previous['plan_sha256'],
                       previous['accepted_evidence_sha256'], (previous['operation'],), 'SCOPED_FINITE_EMERGENCY')


def load_disposable_predecessor(root, tools, manifest, trusted_sha256, now):
    from scripts import owner_week_generation
    verify_sources()
    require(sha(manifest) == checksum(trusted_sha256), 'TRUST_HASH')
    previous = owner_week_generation.load_disposable_baseline(root, manifest, tools, timestamp(now))
    require(previous['simulation_only'] is True and previous['disposable_baseline']['accepted_generation'] is False,
            'DISPOSABLE_BASELINE_NOT_A_GENERATION')
    return Predecessor(FrozenDocument.freeze(previous), previous['plan_sha256'], previous['accepted_evidence_sha256'],
                       (previous['operation'],), 'DISPOSABLE_BASELINE')


def consumer_bindings(generation):
    return {name: dict(unit=unit, operation=generation['operation'],
                      carrier=generation['carriers']['roots']['root' if name in ('renewal', 'directory') else name],
                      sockets=generation['paths']['sockets']) for name, unit in adapter.UNITS.items()}


@guarded
def issue_candidate(previous, created_at, operation, ports, consumer_template, tools, legacy_root, *, qualification=None):
    verify_sources()
    descriptor = previous.descriptor.value
    require(previous.origin in ('LEGACY_ACCEPTED', 'OFFLINE_ACCEPTED_GENERATION', 'SCOPED_FINITE_EMERGENCY',
                                'NATIVE_ACCEPTED_GENERATION', 'DISPOSABLE_ACCEPTED_GENERATION', 'DISPOSABLE_BASELINE'),
            'PREDECESSOR_ORIGIN')
    require(previous.lineage[-1] == descriptor['operation'] and operation not in previous.lineage,
            'OPERATION_REUSE')
    require(previous.origin != 'LEGACY_ACCEPTED' or descriptor['simulation_only'] is False,
            'SIMULATION_PREDECESSOR')
    require('simulation_parent' not in descriptor, 'SIMULATION_PREDECESSOR')
    checksum(previous.plan_sha256)
    checksum(previous.evidence_sha256)
    generation = core.prepare_generation(descriptor, timestamp(created_at), operation, ports)
    consumer_transition = adapter.prepare_consumer_transition(descriptor, generation,
        {'RU': {'units': consumer_template}}, tools, legacy_root)
    document = dict(schema=PLAN_SCHEMA, scope=SCOPE, execution_authorization='NONE',
        operation=operation, predecessor=dict(operation=descriptor['operation'],
        descriptor_sha256=previous.descriptor.sha256, plan_sha256=previous.plan_sha256,
        evidence_sha256=previous.evidence_sha256, origin=previous.origin, lineage=list(previous.lineage)),
        created_at=created_at, expires_at=generation['expires_at'],
        forward_expires_at=generation['forward_expires_at'],
        stop_dispatch_at=generation['expires_at'] - 30, generation=generation,
        consumer_transition=consumer_transition, consumer_bindings=consumer_bindings(generation),
        writer='RU', signer='RU', authority_policy='UNCHANGED_RU_ONLY',
        runtime14_sha256=RUNTIME14, dependency_hashes={**SOURCE_HASHES, **core.TOOL_HASHES,
            'login_source': core.LOGIN_SOURCE_SHA256,
            'transition_evidence': core.digest(Path(transition.__file__).read_bytes()),
            'production_contract': core.digest(Path(__file__).read_bytes())},
        resource_catalog=transition.resource_catalog(generation),
        access_constraints=dict(ssh='EXACT_PINNED_ROUTES_ONLY', grants='EXACT_ACCEPTED_RESTRICTIONS',
                                agent='REAL_SIGNATURE_AND_STABLE_OWNED_SOCKET_REQUIRED'),
        cleanup=dict(executable=False, own=generation['cleanup']['resources'],
                     preserve=generation['retained_resources'], unknown='STOP_NO_REPLAY'),
        production_blockers=['OWNER_AUTHORIZATION_PROVIDER', 'PRODUCTION_BACKEND', 'PHYSICAL_ACCEPTANCE'])
    if qualification is not None:
        require(type(qualification) is dict and set(qualification) == {'root', 'files'}, 'QUALIFICATION_REFERENCE')
        root = Path(qualification['root'])
        require(root.is_absolute() and str(root) == qualification['root'] and '..' not in root.parts,
                'QUALIFICATION_REFERENCE_PATH')
        require(set(qualification['files']) == {'native-host-input.json', 'result.json', 'acceptance.json',
                'launch.intent.json', 'source/issuance-sources.json'}, 'QUALIFICATION_REFERENCE_FILES')
        for digest in qualification['files'].values():
            checksum(digest)
        document['physical_qualification'] = qualification
    return FrozenDocument.freeze(document)


@guarded
def validate_candidate(plan, previous, tools, legacy_root):
    value = plan.value
    require(value['schema'] == PLAN_SCHEMA and value['scope'] == SCOPE and
            value['execution_authorization'] == 'NONE', 'CANDIDATE_SCHEMA')
    template = {unit: entry['before'] for unit, entry in value['consumer_transition']['units'].items()}
    expected = issue_candidate(previous, value['created_at'], value['operation'],
                               value['generation']['ports'], template, tools, legacy_root,
                               qualification=value.get('physical_qualification'))
    require(expected.raw == plan.raw, 'PLAN_INTEGRITY')
    return value


def occupied_categories(value):
    require(type(value) is dict and set(value) == CATEGORIES, 'OCCUPIED_INCOMPLETE')
    for category, entries in value.items():
        require(type(entries) is list, 'OCCUPIED_TYPE')
        require(all(type(entry) is (int if category == 'ports' else str) for entry in entries), 'OCCUPIED_TYPE')


@guarded
def verify_material(health, now, source=RUNTIME14):
    require(health['result'] == 'COMMITTED_CLEANED_CURRENT' and
            health['remote_mutations'] is False and set(health['nodes']) == {'RU', 'NL1', 'NL2'},
            'CURRENT_MATERIAL_UNVERIFIED')
    checksum(health['transaction_sha256'])
    causal = 'reader_clock' in health or 'authenticated_reads' in health
    if causal:
        clock, readings = health.get('reader_clock'), health.get('authenticated_reads')
        require(type(clock) is dict and set(clock) == {'boot_id', 'started_monotonic_ns', 'finished_elapsed_ns'} and
            type(clock['boot_id']) is str and re.fullmatch(r'[a-f0-9-]{36}', clock['boot_id']) and
            type(clock['started_monotonic_ns']) is int and clock['started_monotonic_ns'] > 0 and
            type(clock['finished_elapsed_ns']) is int and 0 <= clock['finished_elapsed_ns'] < 180000000000 and
            type(readings) is dict and set(readings) == set(health['nodes']), 'MATERIAL_AUTHENTICATED_READ')
    sequences, crls = set(), set()
    for name, node in health['nodes'].items():
        require(node['node'] == name and node['operation_id'] == health['operation_id'] and
                node['owner'] is None and node['source_sha256'] == source and
                node['terminal']['verified'] is True and node['terminal']['result'] == 'CLEANED',
                'CONCURRENT_OR_INCOMPLETE_OPERATION')
        if causal:
            reading = readings[name]
            require(type(reading) is dict and reading.get('node') == name and
                reading.get('response_sha256') == sha(node) and
                all(type(reading.get(field)) is int for field in ('started_at', 'finished_at',
                    'started_elapsed_ns', 'finished_elapsed_ns')) and
                timestamp(health['started_at']) <= reading['started_at'] <= reading['finished_at'] <=
                timestamp(health['observed_at']) <= timestamp(now) and
                0 <= reading['started_elapsed_ns'] <= reading['finished_elapsed_ns'] <= clock['finished_elapsed_ns'],
                'MATERIAL_AUTHENTICATED_READ')
            timestamp(node['observed_at'])
        else:
            require(timestamp(health['started_at']) <= timestamp(node['observed_at']) <=
                timestamp(health['observed_at']) <= timestamp(now), 'MATERIAL_OBSERVATION')
        require(type(node['terminal']['member_count']) is int and node['terminal']['member_count'] > 0,
                'MATERIAL_OBSERVATION')
        checksum(node['verified_inputs_sha256'])
        checksum(node['terminal']['manifest_sha256'])
        material = node['material']
        require(material['trust_anchor_verified'] is True, 'TRUST_ANCHOR')
        for field in ('authority_expires_at', 'crl_expires_at', 'leaf_expires_at'):
            require(timestamp(material[field]) > now, 'MATERIAL_EXPIRED')
        sequences.add(timestamp(material['crl_sequence']))
        crls.add(checksum(material['crl_sha256']))
    require(len(sequences) == len(crls) == 1, 'CRL_FLOORS_DISAGREE')
    root = health['nodes']['RU']
    require(root['transaction']['state'] == 'COMMITTED' and root['transaction']['commit_decided'] is True and
            root['transaction']['operation_id'] == health['operation_id'] and
            root['transaction']['sha256'] == health['transaction_sha256'] == root['transaction_binding']['sha256'],
            'TRANSACTION_UNVERIFIED')
    require(root['transaction_binding']['uid'] == root['transaction_binding']['gid'] == 0 and
            root['transaction_binding']['mode'] == 0o600, 'TRANSACTION_CUSTODY')
    for unit in (adapter.UNITS['renewal'], adapter.UNITS['directory']):
        require(root['writers'][unit]['ActiveState'] == 'inactive' and
                str(root['writers'][unit]['MainPID']) == '0', 'WRITER_ACTIVE')
    for name, directory_name in (('NL1', 'NL'), ('NL2', 'NL2')):
        remote = health['nodes'][name]['directory']
        published = root['directories'][directory_name]
        require(remote['sha256'] == published['sha256'] and
                published['current_validation'] == 'PASS' and remote['current_validation'] == 'PASS' and
                timestamp(published['expires_unix']) > now and timestamp(remote['expires_unix']) > now,
                'DIRECTORY_UNVERIFIED')
    return next(iter(sequences))


def bind_collector_inventory(collector, plan, previous):
    return dict(schema=INVENTORY_SCHEMA, scope=SCOPE, candidate_sha256=plan.sha256,
                predecessor_sha256=previous.descriptor.sha256, collector_sha256=sha(collector),
                collector=copy.deepcopy(collector))


@guarded
def validate_final_inventory(final_inventory, plan, previous, evidence, now):
    timestamp(now)
    require(final_inventory['schema'] == INVENTORY_SCHEMA and final_inventory['scope'] == SCOPE and
            final_inventory['candidate_sha256'] == plan.sha256 and
            final_inventory['predecessor_sha256'] == previous.descriptor.sha256, 'INVENTORY_SCOPE')
    inventory = final_inventory['collector']
    require(final_inventory['collector_sha256'] == sha(inventory), 'COLLECTOR_HASH')
    evidence.verify(inventory, SOURCE_HASHES['owner_week_preflight.py'])
    require(inventory['schema'] == preflight.SCHEMA and inventory['read_only'] is True and
            inventory['reservation'] is False and inventory['result'] == 'READ_ONLY_PREFLIGHT_PASS',
            'FINAL_INVENTORY_REQUIRED')
    started, finished, expires = (timestamp(inventory[key]) for key in ('started_at', 'finished_at', 'expires_at'))
    require(plan.value['created_at'] <= started <= finished <= now < expires <= started + preflight.MAX_AGE,
            'INVENTORY_WINDOW')
    require(inventory['candidate_sha256'] == sha(plan.value['generation']) and
            inventory['predecessor_sha256'] == previous.descriptor.sha256, 'INVENTORY_SCOPE')
    descriptor = previous.descriptor.value
    core.validate_parent_window(descriptor, now)
    require(set(inventory['NL_inventory']) == {'NL1', 'NL2'}, 'GATEWAY_MISSING')
    for observation in (inventory, inventory['RU'], *inventory['NL_inventory'].values()):
        occupied_categories(observation['occupied'])
        require(not any(observation['occupied'].values()), 'RESOURCE_CONFLICT')
    require(set(inventory['RU']['files']) == set(descriptor['carriers']['files']), 'CARRIER_SET')
    for path, entry in descriptor['carriers']['files'].items():
        actual = inventory['RU']['files'][path]
        require(all(actual[key] == entry[key] for key in ('sha256', 'mode', 'uid', 'gid')), 'CARRIER_CHANGED')
    preflight.validate_bindings(descriptor, inventory['RU']['units'])
    required_units = set(adapter.UNITS.values()) | set(descriptor['paths']['proxy_units'].values())
    required_timers = {adapter.UNITS[name].replace('.service', '.timer') for name in ('renewal', 'directory')}
    require(required_units | required_timers <= set(inventory['RU']['units']), 'REQUIRED_UNITS_MISSING')
    for unit, transition in plan.value['consumer_transition']['units'].items():
        require(preflight.same_consumer_definition(inventory['RU']['units'][unit], transition['before']),
                'CONSUMER_TEMPLATE_DRIFT')
    for consumer in ('load', 'http'):
        unit = adapter.UNITS[consumer]
        actual, live = inventory['RU']['units'][unit], inventory['RU']['live_consumers'][unit]
        require(actual['ActiveState'] == 'active' and int(actual['MainPID']) > 0 and
                actual['MainPID'] == live['pid'] and actual['InvocationID'] == live['invocation'] and
                live['wrapper_sha256'] == descriptor['carriers']['files'][descriptor['carriers']['roots'][consumer] + '/ssh']['sha256'],
                'LIVE_CONSUMER_CHANGED')
    owner = inventory['owner']
    require(owner['runtime_sha256'] == descriptor['runtime']['sha256'] and
            owner['config_sha256'] == sha(descriptor['owner']) and
            owner['owner']['ActiveState'] == 'active' and int(owner['owner']['MainPID']) > 0 and
            bool(owner['owner']['InvocationID']), 'OWNER_CHANGED')
    require(owner['agent']['uid'] == os.geteuid() and owner['agent']['public_key_sha256'] ==
            descriptor['owner']['key']['sha256'] and owner['agent']['inode'] > 0 and
            owner['agent']['path'].startswith('/'), 'AGENT_EVIDENCE')
    for field in ('uid', 'gid', 'inode', 'device', 'mode'):
        timestamp(owner['agent'][field])
    if previous.origin in ('SCOPED_FINITE_EMERGENCY', 'DISPOSABLE_BASELINE'):
        expected_scope = ('FINITE_EMERGENCY_CHANNEL' if previous.origin == 'SCOPED_FINITE_EMERGENCY' else
                          'DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION')
        require(descriptor.get('acceptance_scope') == expected_scope and
                owner['launcher'] == dict(acceptance='NOT_CLAIMED_BY_FINITE_PREDECESSOR', installed=False),
                'FINITE_PREDECESSOR_LOGIN_SCOPE')
    else:
        require(owner['launcher']['operation'] == descriptor['operation'] and
                owner['launcher']['expires_at'] == descriptor['expires_at'] and
                owner['launcher']['result'] == 'OWNER_LOGIN_AUTOSTART_INSTALLED', 'LAUNCHER_EVIDENCE')
        for field in ('MainPID', 'InvocationID', 'ExecStart', 'Id'):
            require(owner['launcher']['owner'][field] == owner['owner'][field], 'OWNER_OBSERVATION_CONFLICT')
    require(owner['owner']['Id'] == descriptor['paths']['owner_unit'], 'OWNER_UNIT_MISMATCH')
    require(set(inventory['grants']) == {'NL1', 'NL2'}, 'GRANTS_MISSING')
    for node, grant in inventory['grants'].items():
        require(grant['verified'] is True and grant['operation'] == descriptor['operation'] and
                grant['expires_at'] == descriptor['expires_at'], 'GRANT_MISMATCH')
        unit = descriptor['paths']['grant_expiry_base'] + '.timer'
        require(inventory['NL_inventory'][node]['units'][unit]['ActiveState'] == 'active', 'GRANT_EXPIRY_TIMER')
    route = inventory['route']
    require(route['operation'] == descriptor['operation'] and route['expires_at'] == descriptor['expires_at'] and
            set(route['sockets']) == {'nl1', 'nl2'}, 'ROUTE_MISMATCH')
    for node, socket in route['sockets'].items():
        require(socket['path'] == descriptor['paths']['sockets'][node] and socket['inode'] > 0, 'SOCKET_MISMATCH')
    measured = inventory.get('authenticated_reads', [])
    require(type(measured) is list, 'AUTHENTICATED_READS')
    if measured:
        elapsed = timestamp(inventory['collection_elapsed_ns'])
        require(0 < elapsed < preflight.MAX_AGE * 1_000_000_000, 'AUTHENTICATED_COLLECTION_EXPIRED')
        for reading in measured:
            checksum(reading['response_sha256'])
            require(reading['node'] in ('RU', 'NL1', 'NL2') and
                started <= timestamp(reading['started_at']) <= timestamp(reading['finished_at']) <= finished and
                0 <= timestamp(reading['started_elapsed_ns']) <= timestamp(reading['finished_elapsed_ns']) <= elapsed,
                'AUTHENTICATED_READ_WINDOW')
    observations = [('RU', inventory['RU']), ('RU', route)]
    observations += list(inventory['NL_inventory'].items()) + list(inventory['grants'].items())
    observations += [(None, inventory[name]) for name in ('health', 'observation', 'scheduled')]
    for node, observation in observations:
        observed_at = timestamp(observation['observed_at'])
        causal_read = any(reading['node'] == node and reading['response_sha256'] == sha(observation)
                          for reading in measured)
        require(started <= observed_at <= finished or causal_read, 'OBSERVATION_TIME')
    observation = inventory['observation']
    require(observation['schema'] == 'fc-week-observation-v1' and observation['remote_mutations'] is False and
            observation['all_current_archives_verified'] is True and observation['coherent_terminal_observation'] is True and
            observation['coordinator_unchanged_across_hosts'] is True and
            observation['current_operation_id'] == inventory['health']['operation_id'] and
            observation['retained_operation'] == descriptor['operation'] and
            observation['retained_plan_sha256'] == previous.plan_sha256 and
            observation['retained_route_expires_at'] == descriptor['expires_at'] and
            set(observation['nodes']) == {'RU', 'NL1', 'NL2'}, 'OBSERVATION_CONFLICT')
    for name, node in observation['nodes'].items():
        causal_read = any(reading['node'] == name and reading['response_sha256'] == sha(node)
                          for reading in measured)
        require(node['node'] == name and node['owner'] is None and node['owner_after'] is None and
                node['read_only'] is True and node['readback_unchanged'] is True and
                timestamp(node['observed_at']) <= timestamp(node['finished_at']) and
                (started <= node['observed_at'] <= node['finished_at'] <= finished or causal_read),
                'OBSERVATION_CONFLICT')
    scheduled = inventory['scheduled']
    require(scheduled['operation'] == descriptor['operation'] and scheduled['plan_sha256'] == previous.plan_sha256 and
            scheduled['remote_mutations'] is False and inventory['health']['retained_plan_sha256'] == previous.plan_sha256,
            'SCHEDULED_SCOPE')
    require(required_timers <= set(scheduled['units']), 'SCHEDULED_TIMERS_MISSING')
    for timer in required_timers:
        require(scheduled['units'][timer]['ActiveState'] == 'active' and
                scheduled['units'][timer]['Id'] == timer, 'SCHEDULED_TIMER_INACTIVE')
    verify_material(inventory['health'], now)
    return FrozenDocument.freeze(final_inventory)


def issue_offline_admission(plan, inventory, previous, evidence, now, tools, legacy_root):
    validate_candidate(plan, previous, tools, legacy_root)
    final = validate_final_inventory(inventory, plan, previous, evidence, now)
    return FrozenDocument.freeze(dict(schema=ADMISSION_SCHEMA, scope=SCOPE, execution_authorization='NONE',
        plan_sha256=plan.sha256, inventory_sha256=final.sha256, predecessor_sha256=previous.descriptor.sha256,
        operation=plan.value['operation'], admitted_at=now,
        expires_at=min(inventory['collector']['expires_at'], previous.descriptor.value['forward_expires_at'] - core.MIN_HEADROOM + 1)))


@guarded
def validate_admission(admission, plan, inventory, previous, now):
    value = admission.value
    require(value['schema'] == ADMISSION_SCHEMA and value['scope'] == SCOPE and
            value['execution_authorization'] == 'NONE', 'ADMISSION_SCHEMA')
    require(value['plan_sha256'] == plan.sha256 and value['inventory_sha256'] == sha(inventory) and
            value['predecessor_sha256'] == previous.descriptor.sha256 and
            value['operation'] == plan.value['operation'], 'ADMISSION_BINDING')
    collector = inventory['collector']
    require(inventory['schema'] == INVENTORY_SCHEMA and inventory['scope'] == SCOPE and
            inventory['candidate_sha256'] == plan.sha256 and inventory['collector_sha256'] == sha(collector),
            'ADMISSION_INVENTORY_ENVELOPE')
    require(timestamp(collector['finished_at']) <= timestamp(value['admitted_at']) <= timestamp(now) <
            timestamp(value['expires_at']) <= timestamp(collector['expires_at']) <=
            timestamp(collector['started_at']) + preflight.MAX_AGE, 'STALE_ADMISSION')
    require(value['expires_at'] <= previous.descriptor.value['forward_expires_at'] - core.MIN_HEADROOM + 1,
            'ADMISSION_HEADROOM')


def authorize_production(request=None, plan=None):
    from scripts import owner_week_operator_approval
    import time
    if plan is not None:
        require(type(plan) is FrozenDocument and plan.value['predecessor']['origin'] not in
                ('DISPOSABLE_BASELINE', 'DISPOSABLE_ACCEPTED_GENERATION', 'OFFLINE_ACCEPTED_GENERATION'),
                'PRODUCTION_REQUIRES_PRODUCTION_PREDECESSOR')
    result = owner_week_operator_approval.verify_existing_operator(request, int(time.time()))
    if plan is not None:
        require(type(plan) is FrozenDocument and plan.sha256 == result.candidate_sha256,
                'OPERATOR_APPROVAL_PLAN_CHANGED')
    return result


class Phase(str, Enum):
    PRE_SWITCH = 'PRE_SWITCH'
    PARTIAL_SWITCH = 'PARTIAL_SWITCH'
    SWITCHED_NOT_ACCEPTED = 'SWITCHED_NOT_ACCEPTED'
    WAITING_FOR_SCHEDULED_RECEIPT = 'WAITING_FOR_SCHEDULED_RECEIPT'
    ACCEPTED = 'ACCEPTED'
    RECONCILIATION_REQUIRED = 'RECONCILIATION_REQUIRED'


@dataclass(frozen=True)
class StageContract:
    name: str
    modifying: bool
    preconditions: tuple[str, ...]
    effect_scope: str
    durable_intent: bool
    independent_readback: bool = True
    terminal_receipt: bool = True
    unknown: str = 'RECONCILIATION_REQUIRED'
    automatic_replay: bool = False
    recovery: str = 'INSPECT_EXACT_INTENT_WITHOUT_REPLAY'
    rollback: str = 'VERIFIED_OWN_RESOURCES_AND_LIVE_PREDECESSOR_ONLY'


STAGE_REQUIREMENTS = {
    'VALIDATE_PREDECESSOR': ('ACCEPTED_CHAIN', 'EXACT_APPROVED_HELPERS'),
    'LIVE_PREFLIGHT': ('STRICT_CURRENT_MATERIAL', 'REAL_AGENT_SIGNATURE', 'NO_WRITERS'),
    'PREPARE_NEW_GENERATION': ('GRANT_RESTRICTIONS', 'FRESH_OWN_PATHS', 'AUTHORITY_UNCHANGED'),
    'STAGE_NEW_ROUTE': ('ACCEPTED_GRANTS', 'PARALLEL_OWNER', 'DISTINCT_PORTS_AND_SOCKETS'),
    'VERIFY_NEW_ROUTE': ('TWO_EXACT_NL_ROUTES', 'OWNER_INVOCATION_STABLE'),
    'STAGE_CONSUMERS': ('FOUR_PINNED_PAYLOADS', 'NO_LIVE_BINDING_CHANGE'),
    'QUALIFY_CONSUMERS': ('FOUR_CONSUMERS_TWO_NL', 'NO_MUTATIONS'),
    'PREPARE_LOGIN_LAUNCHER': ('START_ONLY_IF_NOT_FOUND', 'CAPTURED_PREIMAGE'),
    'SWITCH_CONSUMERS': ('OWN_TIMER_HOLDS_DURABLE', 'NO_WRITERS', 'HTTP_GRACEFUL_DRAIN',
                         'FRESH_CLOCK_AT_LINEARIZATION', 'EXACT_FOUR_BINDINGS'),
    'VERIFY_BINDINGS': ('ACTUAL_NAMESPACE_BINDINGS', 'NO_PARTIAL_SWITCH'),
    'RESTORE_OWN_TIMERS': ('EXACT_OWN_HOLD_RECEIPTS', 'FOREIGN_HOLDS_UNCHANGED'),
    'OBSERVE_SCHEDULED_SERVICES': ('NEW_NATURAL_SCHEDULED_OPERATION', 'NO_MANUAL_RENEWAL'),
    'VERIFY_CURRENT_MATERIAL': ('INDEPENDENT_STRICT_VERIFIER', 'COMMITTED_CLEANED_3_OF_3', 'CRL_FLOORS_GROW'),
    'ACCEPT_NEW_GENERATION': ('ALL_TERMINAL_RECEIPTS', 'NO_UNKNOWN', 'ALL_ANCESTORS_PRESERVED'),
}


STAGE_CONTRACTS = tuple(StageContract(name, name in adapter.EFFECTS,
    ('PLAN_HASH', 'OWNER_AUTHORIZATION_EXTERNAL', 'NO_UNRESOLVED_INTENT', 'INDEPENDENT_STATE_READBACK',
     'FRESH_INVENTORY_BEFORE_SWITCH' if index <= adapter.STAGES.index('SWITCH_CONSUMERS') else
     'CONFIRMED_SWITCH_AND_CURRENT_SUCCESSOR') + STAGE_REQUIREMENTS[name],
    'EXACT_PLAN_OWN_RESOURCES;PRESERVE_ALL_ANCESTORS', name in adapter.EFFECTS)
    for index, name in enumerate(adapter.STAGES))


@dataclass(frozen=True)
class Intent:
    operation: str
    plan_sha256: str
    stage: str
    scope_sha256: str
    recorded_at: int


def build_intent(plan, stage, now):
    require(stage in adapter.EFFECTS, 'NOT_A_MODIFYING_STAGE')
    value = plan.value
    require(value['schema'] == PLAN_SCHEMA and value['scope'] == SCOPE, 'INTENT_SCOPE')
    scope = dict(operation=value['operation'], resources=value['cleanup']['own'],
                 consumers=value['consumer_bindings'] if stage == 'SWITCH_CONSUMERS' else {},
                 preserve=value['cleanup']['preserve'])
    return Intent(value['operation'], plan.sha256, stage, sha(scope), timestamp(now))


@guarded
def verify_own_timer_holds(plan, holds):
    expected = {adapter.UNITS[name].replace('.service', '.timer') for name in ('renewal', 'directory')}
    require(set(holds) == expected, 'OWN_HOLDS_SET')
    for timer, hold in holds.items():
        require(hold['timer'] == timer and hold['operation'] == plan.value['operation'] and
                hold['plan_sha256'] == plan.sha256 and hold['owned'] is True and
                hold['prior_state'] == 'active' and hold['current_state'] == 'held', 'FOREIGN_OR_UNPROVEN_HOLD')
        checksum(hold['durable_receipt_sha256'])
    return tuple(sorted(expected))


class ProductionBackend(Protocol):
    def inspect(self, intent: Intent) -> FrozenDocument: ...
    def persist_intent(self, intent: Intent) -> None: ...
    def execute_once(self, intent: Intent, owner_authorization: object) -> None: ...
    def verify_readback(self, intent: Intent, observations: FrozenDocument) -> FrozenDocument: ...
    def persist_terminal(self, intent: Intent, receipt: FrozenDocument) -> None: ...


@guarded
def classify_switch(bindings, old_operation, new_operation, acknowledged, receipt=None, plan=None,
                    admission=None, independent=None):
    if acknowledged is not True:
        return Phase.RECONCILIATION_REQUIRED
    try:
        require(plan is not None and admission is not None and plan.value['operation'] == new_operation,
                'SWITCH_CONTEXT_REQUIRED')
        outcome = transition.verify_switch(acknowledged, receipt, plan, admission, bindings, independent, old_operation)
    except (Rejected, KeyError, TypeError, ValueError, AttributeError):
        return Phase.RECONCILIATION_REQUIRED
    values = set(bindings.values())
    if values == {old_operation} and outcome == 'NOT_APPLIED':
        return Phase.PRE_SWITCH
    if values == {new_operation} and outcome == 'APPLIED':
        return Phase.SWITCHED_NOT_ACCEPTED
    if values == {old_operation, new_operation} and outcome == 'PARTIAL':
        return Phase.PARTIAL_SWITCH
    return Phase.RECONCILIATION_REQUIRED


def recovery_policy(phase, previous, now, rollback_readback=None):
    require(isinstance(phase, Phase), 'RECOVERY_PHASE')
    intact = rollback_readback == dict(operation=previous.descriptor.value['operation'],
        predecessor_sha256=previous.descriptor.sha256, route_verified=True, materials_current=True,
        own_resources_verified=True, own_holds_verified=True, no_unresolved_intents=True)
    return dict(phase=phase.value, automatic_replay=False, destructive_cleanup=False,
        rollback_possible=phase == Phase.PRE_SWITCH and intact and
        timestamp(now) < previous.descriptor.value['expires_at'] - 30,
        action='INDEPENDENT_RECONCILIATION' if phase in (Phase.PARTIAL_SWITCH, Phase.RECONCILIATION_REQUIRED)
        else 'CONTINUE_NEW_READBACK_ONLY' if phase != Phase.PRE_SWITCH else 'VERIFY_OWN_ABORT_SCOPE')


@guarded
def check_stage_boundary(stage, admission, plan, inventory, previous, now, current, switch_receipt=None,
                         *, command_resources=None):
    require(stage in adapter.STAGES, 'UNKNOWN_STAGE')
    collector = inventory['collector']
    if adapter.STAGES.index(stage) <= adapter.STAGES.index('SWITCH_CONSUMERS'):
        validate_admission(admission, plan, inventory, previous, now)
        require(current['predecessor'] == transition.stable_predecessor(collector) and
                current['predecessor_sha256'] == previous.descriptor.sha256,
                'STATE_DRIFT_REQUIRES_NEW_INDEPENDENT_INVENTORY')
        transition.verify_resources(plan, admission, stage, current, current['journal'], now, command_resources)
    else:
        validate_admission(admission, plan, inventory, previous, admission.value['admitted_at'])
        validate_confirmed_switch(switch_receipt, plan, admission, previous, now)
        require(timestamp(now) < plan.value['forward_expires_at'], 'SUCCESSOR_EXPIRED')
        require(current['operation'] == plan.value['operation'] and current['plan_sha256'] == plan.sha256 and
                current['bindings'] == plan.value['consumer_bindings'] and
                current['authority'] == 'UNCHANGED_RU_ONLY' and current['unresolved_intents'] == [] and
                current['owner_invocation'] and timestamp(current['observed_at']) == now,
                'FRESH_SWITCHED_READBACK_REQUIRED')
        transition.verify_resources(plan, admission, stage, current, current['journal'], now)
        if stage == 'RESTORE_OWN_TIMERS':
            require(current['own_holds'] == switch_receipt['terminal']['timer_holds'] and
                    len(current['own_holds']) == 2 and
                    all(hold['operation'] == plan.value['operation'] and hold['admission_sha256'] == admission.sha256 and
                        hold['independent_readback'] is True for hold in current['own_holds'].values()),
                    'FOREIGN_OR_UNPROVEN_HOLD')
    return SCOPE


@guarded
def validate_confirmed_switch(receipt, plan, admission, previous, now):
    require(receipt is not None and classify_switch(receipt['bindings'], previous.descriptor.value['operation'],
        plan.value['operation'], receipt['acknowledged'], receipt, plan, admission,
        receipt['independent']) == Phase.SWITCHED_NOT_ACCEPTED, 'CONFIRMED_SWITCH_REQUIRED')
    switched = timestamp(receipt['terminal']['effect_at'])
    require(admission.value['admitted_at'] <= switched < admission.value['expires_at'] and
            switched <= timestamp(receipt['terminal']['read_at']) <= now,
            'SWITCH_OUTSIDE_ADMISSION')
    core.validate_parent_window(previous.descriptor.value, switched)
    return switched


def waiting_state(plan, previous, now):
    require(timestamp(now) < plan.value['forward_expires_at'], 'SUCCESSOR_EXPIRED')
    return dict(phase=Phase.WAITING_FOR_SCHEDULED_RECEIPT.value,
                predecessor_expired=now >= previous.descriptor.value['forward_expires_at'],
                automatic_replay=False, rollback_allowed=False, requires_confirmed_switch=True)


@guarded
def load_accepted_generation(receipt, plan, previous, inventory, admission, collector_evidence,
                             evidence, now, tools, legacy_root):
    validate_candidate(plan, previous, tools, legacy_root)
    validate_final_inventory(inventory, plan, previous, collector_evidence, admission.value['admitted_at'])
    validate_admission(admission, plan, inventory, previous, admission.value['admitted_at'])
    require(receipt['admission_sha256'] == admission.sha256 and receipt['inventory_sha256'] == sha(inventory),
            'ACCEPTANCE_ADMISSION_CHAIN')
    baseline = inventory['collector']['health']
    evidence.verify(receipt, sha(SOURCE_HASHES))
    require(receipt['schema'] == RECEIPT_SCHEMA and receipt['scope'] == SCOPE and
            receipt['execution_authorization'] == 'NONE', 'GENERATION_SCHEMA')
    require(receipt['operation'] == plan.value['operation'] and receipt['plan_sha256'] == plan.sha256 and
            receipt['predecessor_sha256'] == previous.descriptor.sha256 and
            receipt['lineage'] == list(previous.lineage) + [plan.value['operation']], 'GENERATION_LINEAGE')
    require(receipt['unresolved_intents'] == [] and receipt['unknown'] == [] and
            set(receipt['stages']) == set(adapter.STAGES), 'INCOMPLETE_STAGES')
    journal = transition.verify_journal(receipt['journal'], plan, admission, now, complete=True)
    required = adapter.STAGES
    require(set(receipt['stage_readbacks']) == set(required), 'STAGE_READBACKS_REQUIRED')
    for stage in required:
        check_stage_boundary(stage, admission, plan, inventory, previous, transition.terminal_event(journal[stage])[1],
                             receipt['stage_readbacks'][stage], receipt['switch'])
    require(journal == receipt['stages'] and receipt['switch']['terminal'] == journal['SWITCH_CONSUMERS'],
            'ACCEPTANCE_JOURNAL_CHAIN')
    switched = validate_confirmed_switch(receipt['switch'], plan, admission, previous, now)
    require(receipt['switched_at'] == switched, 'STAGE_ORDER_OR_SWITCH_TIME')
    require(receipt['bindings'] == plan.value['consumer_bindings'], 'BINDINGS_UNVERIFIED')
    for name in ('owner', 'launcher'):
        proof = receipt[name]
        require(proof['operation'] == plan.value['operation'] and proof['actual'] is True and
                proof['verified'] is True and proof['invocation_id'], 'OWNER_LAUNCHER_UNVERIFIED')
        checksum(proof['evidence_sha256'])
    generation = plan.value['generation']
    require(receipt['owner']['runtime_sha256'] == generation['runtime']['sha256'] and
            receipt['owner']['config_sha256'] == sha(generation['owner']) and
            receipt['owner']['expires_at'] == generation['forward_expires_at'] and
            receipt['owner']['agent_public_key_sha256'] == generation['owner']['key']['sha256'] and
            receipt['owner']['agent_signature_verified'] is True, 'OWNER_ACTUAL_BINDING')
    require(receipt['launcher']['config_sha256'] == sha(generation['login_launcher']) and
            receipt['launcher']['unit'] == generation['login_launcher']['unit'] and
            receipt['launcher']['expires_at'] == generation['forward_expires_at'], 'LAUNCHER_ACTUAL_BINDING')
    require(set(receipt['routes']) == {'nl1', 'nl2'}, 'ROUTE_PROOFS_MISSING')
    for node, proof in receipt['routes'].items():
        require(proof['node'] == node and proof['operation'] == plan.value['operation'] and
                proof['destination'] == plan.value['generation']['destinations'][node] and
                proof['port'] == plan.value['generation']['ports'][node] and proof['verified'] is True,
                'ROUTE_PROOF_MISMATCH')
        checksum(proof['evidence_sha256'])
    timers = receipt['timers']
    transition.verify_timers(timers, plan, admission, journal)
    require(timers['operation'] == plan.value['operation'] and timers['restored'] is True and
            set(timers['own_holds']) == {adapter.UNITS['renewal'].replace('.service', '.timer'),
                                       adapter.UNITS['directory'].replace('.service', '.timer')} and
            timers['remaining_own_holds'] == [] and timers['foreign_holds_unchanged'] is True,
            'TIMERS_NOT_RESTORED')
    checksum(timers['evidence_sha256'])
    require(receipt['authority'] == dict(writer='RU', signer='RU', unchanged=True,
                                       predecessor_sha256=previous.descriptor.sha256), 'AUTHORITY_NOT_PRESERVED')
    require(receipt['preserved_resources'] == plan.value['cleanup']['preserve'], 'PREDECESSORS_NOT_PRESERVED')
    require(receipt['preservation']['verified'] is True and
            receipt['preservation']['resources_sha256'] == sha(plan.value['cleanup']['preserve']) and
            receipt['preservation']['authority_unchanged'] is True, 'PRESERVATION_READBACK_REQUIRED')
    checksum(receipt['preservation']['evidence_sha256'])
    scheduled = receipt['scheduled']
    execution = receipt['scheduled_execution']
    require(execution['trigger'] == 'NATURAL_TIMER' and execution['manual'] is False and
            execution['operation'] == scheduled['operation_id'] and execution['binding_operation'] == plan.value['operation'] and
            execution['bindings'] == receipt['bindings'] and execution['admission_sha256'] == admission.sha256 and
            journal['RESTORE_OWN_TIMERS']['terminal_sequence'] < execution['dispatch_sequence'] <
            journal['OBSERVE_SCHEDULED_SERVICES']['intent']['sequence'] and
            journal['RESTORE_OWN_TIMERS']['effect_at'] <= execution['operation_started_at'] <= execution['operation_finished_at'],
            'NATURAL_SCHEDULED_EXECUTION_REQUIRED')
    for role, entrypoint in (('launcher', 'run_serialized_renewal.main'), ('child', 'credential_controller.main')):
        record = execution[role]
        require(record['operation'] == scheduled['operation_id'] and record['entrypoint'] == entrypoint and
                record['started_at'] >= execution['operation_started_at'] and record['finished_at'] <= execution['operation_finished_at'],
                'SCHEDULED_PROCESS_CORRELATION')
        transition.verify_execution(evidence.executions, role, record, admission, scheduled['transaction_sha256'], RUNTIME14)
    require(execution['child']['parent_pid'] == execution['launcher']['pid'] and
            execution['child']['boot_id'] == execution['launcher']['boot_id'] and
            execution['child']['invocation_id'] == execution['launcher']['invocation_id'], 'SERIALIZER_CHILD_BINDING')
    strict = receipt['strict_execution']
    require(strict['operation'] == scheduled['operation_id'] and strict['entrypoint'] == 'fc_week_verify.strict_verify_current' and
            strict['started_at'] == scheduled['started_at'] and strict['finished_at'] == scheduled['observed_at'] and
            strict['started_at'] >= execution['operation_finished_at'], 'STRICT_VERIFIER_TIME_SEMANTICS')
    transition.verify_execution(evidence.executions, 'strict', strict, admission, sha(scheduled), core.TOOL_HASHES['fc_week_verify.py'])
    require(scheduled['operation_id'].startswith('scheduled-') and
            scheduled['operation_id'] != baseline['operation_id'] and
            scheduled['binding_operation'] == plan.value['operation'] and
            timestamp(receipt['switched_at']) <= timestamp(execution['operation_started_at']) <= timestamp(scheduled['started_at']) <=
            timestamp(scheduled['observed_at']) <= timestamp(now), 'NEW_SCHEDULED_RECEIPT_REQUIRED')
    require(verify_material(scheduled, now) > baseline['nodes']['RU']['material']['crl_sequence'] and
            scheduled['transaction_sha256'] != baseline['transaction_sha256'], 'NOOP_RENEWAL')
    require(timestamp(now) < plan.value['forward_expires_at'], 'SUCCESSOR_EXPIRED')
    descriptor = plan.value['generation']
    descriptor['accepted_evidence_sha256'] = sha(receipt)
    return Predecessor(FrozenDocument.freeze(descriptor), plan.sha256, sha(receipt),
                       tuple(receipt['lineage']), 'OFFLINE_ACCEPTED_GENERATION')
