"""Legacy OWNER support bridge; preparation is not authority or application acceptance."""
import argparse
import hashlib
import os
from pathlib import Path
import re

from control import docker_cold
from control.application_installed_arm import inspect_mapping
from scripts import control_ha_handoff as handoff
from scripts import control_ha_support_observe as observer
from scripts import control_ha_support_replace as replacement
from scripts import control_ha_initial_inputs as inputs
from scripts.control_ha_initial import digest, private, read, require, save
from scripts.control_ha_mailbox_startup import encoded


SCHEMA = 'fc-owner-support-transition-v1'
HISTORY = ('plan.json', 'accepted.json', 'handoff-open.json', 'handoff-ticket.json',
           'resume-request.json', 'handoff-reserved.json', 'predecessor.json',
           'predecessor-reclosure.json')
SOURCES = ('scripts/control_ha_owner_transition.py', 'scripts/control_ha_support_resume.py',
           'scripts/control_ha_support_observe.py', 'scripts/control_ha_initial_inputs.py',
           'scripts/control_ha_initial.py', 'control/docker_boot.py', 'control/docker_cold.py',
           'control/application_installed_arm.py', *replacement.SOURCES)


def checksum(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_pins():
    source = Path(__file__).resolve().parents[1]
    return {name: checksum(source / name) for name in SOURCES}


def machine():
    return checksum('/etc/machine-id')


def absolute(value):
    require(type(value) is str and Path(value).is_absolute() and '..' not in Path(value).parts,
            'OWNER_TRANSITION_PATH')
    return Path(value)


def target(path):
    value = read(path)
    require(set(value) == {'schema', 'machine', 'runtime', 'files', 'mappings', 'resume_root', 'participant'} and
            value['schema'] == 'fc-owner-transition-target-v1' and value['machine'] == machine(),
            'OWNER_TRANSITION_TARGET')
    require(type(value['files']) is dict and set(value['files']) == {
        'package', 'configuration', 'application', 'blueprint'}, 'OWNER_TRANSITION_TARGET_FILES')
    require(type(value['mappings']) is list and 1 <= len(value['mappings']) <= 32,
            'OWNER_TRANSITION_MAPPING_LIMIT')
    mapped = [inspect_mapping(member) for member in value['mappings']]
    require(len({member['source'] for member in mapped}) == len(mapped), 'OWNER_TRANSITION_DUPLICATE_MAPPING')
    for member in value['files'].values():
        require(set(member) == {'path', 'sha256'} and type(member['sha256']) is str and
                re.fullmatch('[a-f0-9]{64}', member['sha256']), 'OWNER_TRANSITION_FILE_PIN')
        private(absolute(member['path']))
        require(checksum(member['path']) == member['sha256'], 'OWNER_TRANSITION_FILE_CHANGED')
    runtime = absolute(value['runtime'])
    require(absolute(value['files']['blueprint']['path']) == runtime / 'blueprint.json',
            'OWNER_TRANSITION_BLUEPRINT_PATH')
    blueprint = read(runtime / 'blueprint.json')
    require(blueprint['mode'] == 'fresh-root-every-boot' and
            blueprint['configuration']['live-restore'] is False, 'OWNER_TRANSITION_COLD_CONTRACT')
    manifest = read(value['files']['application']['path'])
    require(manifest['runtime'] == str(runtime) and manifest['persistent'] == mapped,
            'OWNER_TRANSITION_APPLICATION_MAPPINGS')
    for name in ('resume_root', 'participant'):
        destination = absolute(value[name])
        require(not destination.is_relative_to(runtime), 'OWNER_TRANSITION_PERSISTENT_SCOPE')
    return dict(configuration=value, mappings=mapped, blueprint=blueprint)


def store(plan, *, quiescent):
    arguments = plan['new_argv']
    def option(name):
        require(arguments.count(name) == 1, 'OWNER_TRANSITION_SUPPORT_ARGUMENT')
        return arguments[arguments.index(name) + 1]
    snapshot = inputs.store(option('--store'), option('--key'), option('--sender-public'), plan['uid'],
                            quiescent=quiescent, notifications=True)
    return dict(pins=snapshot['pins'], public=snapshot['public'], key_sha256=snapshot['key_sha256'],
                records=snapshot['records'], projections_sha256=digest(snapshot['projections']),
                notifications_sha256=digest(snapshot['notifications']),
                continuity=continuity(snapshot['projections'], snapshot['notifications']))


def continuity(projections, notifications):
    bindings = projections.get('support-bindings')
    jobs = {}
    for name, value in notifications.items():
        if name.startswith('subscription-job:'):
            immutable = {key: value.get(key) for key in ('key', 'request_id', 'device', 'pseudonym', 'public',
                         'source', 'events', 'created_at', 'expires_at', 'text')}
            jobs[name] = dict(identity=digest(immutable), status=value['status'])
    return dict(projection=None if bindings is None else dict(sequence=bindings['sequence'], sha256=digest(bindings)),
                threads=projections.get('support-threads', {}), cursor=notifications.get('subscription-cursor'),
                baseline_sha256=digest(notifications.get('subscription-baseline')), jobs=jobs)


def floors(before, after):
    prior, current = before['continuity'], after['continuity']
    if prior['projection'] is not None:
        require(current['projection'] is not None and
                current['projection']['sequence'] >= prior['projection']['sequence'], 'OWNER_TRANSITION_SEQUENCE_ROLLBACK')
        if current['projection']['sequence'] == prior['projection']['sequence']:
            require(current['projection'] == prior['projection'], 'OWNER_TRANSITION_SEQUENCE_CONFLICT')
    for name, pin in prior['threads'].items():
        actual = current['threads'].get(name)
        require(actual is not None and all(actual[key] == pin[key] for key in ('device', 'pseudonym', 'public')),
                'OWNER_TRANSITION_THREAD_PIN_CHANGED')
        require(pin.get('blocked') is None or actual.get('blocked') is not None,
                'OWNER_TRANSITION_REVOCATION_ROLLBACK')
    if prior['cursor'] is not None:
        cursor = current['cursor']
        require(cursor is not None and cursor['position'] >= prior['cursor']['position'] and
                cursor['highwater'] >= prior['cursor']['highwater'], 'OWNER_TRANSITION_CURSOR_ROLLBACK')
        if cursor['position'] == prior['cursor']['position']:
            require(cursor['position_hash'] == prior['cursor']['position_hash'], 'OWNER_TRANSITION_CURSOR_CONFLICT')
    require(prior['baseline_sha256'] == current['baseline_sha256'], 'OWNER_TRANSITION_NOTIFICATION_BASELINE_CHANGED')
    for name, job in prior['jobs'].items():
        actual = current['jobs'].get(name)
        require(actual is not None and actual['identity'] == job['identity'], 'OWNER_TRANSITION_JOB_IDENTITY_CHANGED')
        if job['status'] in ('baseline_excluded', 'recipient_stored', 'expired', 'superseded'):
            require(actual['status'] == job['status'], 'OWNER_TRANSITION_JOB_TERMINAL_ROLLBACK')


def history(root):
    return {name: checksum(private(Path(root) / name)) for name in HISTORY}


def markers(plan):
    pending = Path(plan['gate']) / 'pending'
    paths = list(pending.iterdir())
    require(len(paths) <= 10000, 'OWNER_TRANSITION_MARKER_LIMIT')
    result = {}
    for path in paths:
        value = replacement.admission.read(path, 1024)
        require(value == b'family-connect/capture-operation/v1\n', 'OWNER_TRANSITION_MARKER_FORMAT')
        result[path.name] = hashlib.sha256(value).hexdigest()
    return result


def anchors(before, after):
    require(all(before[name] == after[name] for name in ('pins', 'public', 'key_sha256')) and
            all(before['records'][name] == after['records'].get(name) for name in ('meta', 'identity')),
            'OWNER_TRANSITION_IDENTITY_OR_MAPPING_CHANGED')
    evolving = {'inbox', 'support-bindings', 'support-threads', 'subscription-baseline', 'subscription-cursor'}
    retained = {name: value for name, value in before['records'].items()
                if name not in evolving and not name.startswith('subscription-job:')}
    require(all(after['records'].get(name) == value for name, value in retained.items()),
            'OWNER_TRANSITION_RETAINED_DATA_CHANGED')


def prepare(root, previous, channel, target_path, *, baseline):
    root, previous, channel, target_path = map(lambda value: Path(value).absolute(),
                                              (root, previous, channel, target_path))
    require(not root.exists() and not root.is_symlink(), 'OWNER_TRANSITION_NEW_PLAN_REQUIRED')
    selected = target(target_path)
    current = replacement.Replacement(previous, baseline_variant=baseline)
    observed = observer.observe(previous, handoff.SSHMailbox(channel), baseline_variant=baseline)
    retained = history(previous)
    captured = store(current.plan, quiescent=False)
    pending = markers(current.plan)
    require(selected['blueprint']['armed_boot'] == observed['binding']['boot'] == docker_cold.boot(),
            'OWNER_TRANSITION_ARMED_BOOT')
    require(all(any(Path(pin['path']) == Path(member['source']) or
                    Path(pin['path']).is_relative_to(member['source']) for member in selected['mappings'])
                for pin in captured['pins'].values()), 'OWNER_TRANSITION_SUPPORT_MAPPING_MISSING')
    require(history(previous) == retained, 'OWNER_TRANSITION_HISTORY_CHANGED')
    for name in ('resume_root', 'participant'):
        destination = Path(selected['configuration'][name])
        require(not destination.exists() and not destination.is_symlink(), 'OWNER_TRANSITION_NEW_RESUME_REQUIRED')
    plan = dict(schema=SCHEMA, previous=str(previous), baseline=baseline, channel=str(channel),
                channel_sha256=checksum(private(channel)), target=str(target_path),
                target_sha256=checksum(target_path), target_observation=selected, sources=source_pins(),
                observed=observed, history=retained, store=captured, pending=pending, capture_lease=None,
                application_qualified=False)
    root.mkdir(mode=0o700)
    save(root / 'plan.json', plan)
    return dict(result='OWNER_TRANSITION_PREPARED_NOT_AUTHORIZED', plan_sha256=checksum(root / 'plan.json'),
                capture_lease=None, application_qualified=False)


class Adapter:
    def __init__(self, root):
        self.root = private(root, directory=True)
        self.plan_sha256 = checksum(self.root / 'plan.json')
        self.plan = read(self.root / 'plan.json')
        require(self.plan['schema'] == SCHEMA and self.plan['capture_lease'] is None and
                self.plan['application_qualified'] is False, 'OWNER_TRANSITION_PLAN')

    def validate(self):
        plan = self.plan
        require(checksum(self.root / 'plan.json') == self.plan_sha256, 'OWNER_TRANSITION_PLAN_CHANGED')
        require(plan['sources'] == source_pins(), 'OWNER_TRANSITION_SOURCE_CHANGED')
        require(checksum(private(plan['channel'])) == plan['channel_sha256'], 'OWNER_TRANSITION_CHANNEL_CHANGED')
        require(checksum(private(plan['target'])) == plan['target_sha256'], 'OWNER_TRANSITION_TARGET_CHANGED')
        selected = target(plan['target'])
        require(selected == plan['target_observation'], 'OWNER_TRANSITION_MAPPING_CHANGED')
        require(history(plan['previous']) == plan['history'], 'OWNER_TRANSITION_HISTORY_CHANGED')
        previous = replacement.Replacement(plan['previous'], baseline_variant=plan['baseline'])
        require(checksum(previous.plan['start_authority']) == plan['observed']['authority_sha256'],
                'OWNER_TRANSITION_AUTHORITY_CHANGED')
        pending = markers(previous.plan)
        require(all(pending.get(name) == value for name, value in plan['pending'].items()),
                'OWNER_TRANSITION_UNCERTAINTY_LOST')
        return previous, selected['configuration']

    def preflight(self):
        previous, selected = self.validate()
        observed = observer.observe(self.plan['previous'], handoff.SSHMailbox(self.plan['channel']),
                                    baseline_variant=self.plan['baseline'])
        for name in ('binding', 'archive_sha256', 'authority_sha256', 'history', 'baseline_variant',
                     'source_pins', 'generation'):
            require(observed[name] == self.plan['observed'][name], 'OWNER_TRANSITION_PREDECESSOR_CHANGED')
        snapshot = store(previous.plan, quiescent=False)
        anchors(self.plan['store'], snapshot)
        floors(self.plan['store'], snapshot)
        self.validate()
        return dict(result='OWNER_TRANSITION_PREFLIGHT_NOT_AUTHORIZED', capture_lease=None,
                    application_qualified=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('action', choices=('prepare', 'preflight'))
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--channel', type=Path)
    parser.add_argument('--target', type=Path)
    parser.add_argument('--collector-baseline', choices=replacement.admission.COLLECTOR_VARIANTS)
    args = parser.parse_args()
    if args.action == 'prepare':
        require(all((args.previous, args.channel, args.target, args.collector_baseline)), 'OWNER_TRANSITION_INPUTS')
        result = prepare(args.root, args.previous, args.channel, args.target, baseline=args.collector_baseline)
    else:
        result = Adapter(args.root).preflight()
    print(encoded(result).decode())


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        reason = str(error)
        print(encoded(dict(result='OWNER_TRANSITION_REFUSED', capture_lease=None,
              reason=reason if re.fullmatch('[A-Z][A-Z0-9_]{1,100}', reason) else type(error).__name__)).decode())
        raise SystemExit(78) from None
