"""Selected legacy history to a cold runtime using Resume, never Initial authority."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control import docker_boot
from control.docker_cold import boot
from control import application_legacy_notifications as notifications
from scripts import control_ha_owner_transition as preparation
from scripts import control_ha_support_resume as resume
from scripts import control_ha_support_observe as observer
from scripts import control_ha_support_replace as replacement
from scripts.control_ha_handoff import SSHMailbox
from scripts.control_ha_initial import digest, private, read, require, save, serialized


def source_pins():
    root = Path(__file__).resolve().parents[1]
    names = set(preparation.SOURCES) | {
        'control/application_legacy.py', 'control/application_legacy_collect.py',
        'control/application_legacy_notifications.py', 'control/application_installed.py',
        'control/application_installed_readback.py', 'control/application_installed_bootstrap.py',
        'control/application_installed_arm.py', 'control/application_legacy_arm.py',
        'scripts/fc_legacy_stage.py',
        'control/application_timers.py', 'scripts/control_ha_initial_admission.py',
        'scripts/control_ha_initial_projections.py', 'scripts/control_ha_legacy_mailbox.py',
        'scripts/control_ha_mailbox_control.py', 'scripts/control_ha_mailbox_generation.py',
        'scripts/control_ha_mailbox_rollover.py', 'scripts/control_ha_mailbox_startup.py',
        'provisioning/subscription_notifications.py', 'provisioning/support_worker.py',
        'provisioning/support_bindings.py', 'provisioning/subscription_collector.py',
        'provisioning/owner_capture.py', 'provisioning/support_capture.py'}
    return {str(root/name): preparation.checksum(root/name) for name in sorted(names)}


class Channel(SSHMailbox):
    def call(self, action, payload=None):
        try:
            return super().call(action, payload)
        except ConnectionError as error:
            raise TimeoutError('LEGACY_REMOTE_RESPONSE_UNKNOWN') from error


class Legacy:
    def __init__(self, path, operation=None):
        self.path = private(path)
        self.configuration_hash = preparation.checksum(self.path)
        self.configuration = read(path)
        value = self.configuration
        require(set(value) == {'schema', 'preparation', 'registry', 'remote', 'sources', 'collectors'} and
                value['schema'] == 'fc-legacy-application-v1', 'LEGACY_APPLICATION_CONTRACT')
        self.adapter = preparation.Adapter(value['preparation'])
        self.registry = private(value['registry'], directory=True)
        self.operation = Path(operation) if operation is not None else None
        require(set(value['remote']) == {'path', 'sha256'} and value['sources'] and
                set(value['collectors']) == {'bindings', 'notifications'}, 'LEGACY_APPLICATION_INPUTS')
        require(len({collector['python'] for collector in value['collectors'].values()}) == 1,
                'LEGACY_COLLECTOR_INTERPRETER')
        for collector in value['collectors'].values():
            require(set(collector) == {'unit', 'python', 'host', 'key', 'known_hosts', 'output', 'aliases'} and
                    re.fullmatch('fc-[a-z0-9-]{1,80}', collector['unit']), 'LEGACY_COLLECTOR_CONFIGURATION')
            for name in ('python', 'key', 'known_hosts', 'output'):
                preparation.absolute(collector[name])
            if collector['aliases'] is not None:
                preparation.absolute(collector['aliases'])

    def validate(self):
        require(preparation.checksum(self.path) == self.configuration_hash and
                preparation.checksum(private(self.configuration['remote']['path'])) ==
                    self.configuration['remote']['sha256'] and
                self.configuration['sources'] == source_pins(),
                'LEGACY_APPLICATION_SOURCE_CHANGED')
        previous, target = self.adapter.validate()
        configuration = target['files']['configuration']
        require(configuration['path'] == str(self.path) and configuration['sha256'] == self.configuration_hash,
                'LEGACY_APPLICATION_TARGET_CONFIGURATION')
        return previous, target

    def records(self):
        records = []
        previous = self.adapter.plan['previous']
        channel = self.adapter.plan['channel']
        for path in sorted(self.registry.glob('operation-*.json')):
            if path.name.endswith('.complete.json'):
                continue
            require(not records or records[-1][2], 'LEGACY_PREVIOUS_OPERATION_UNKNOWN')
            require(path.name == 'operation-'+str(len(records)).zfill(4)+'.json', 'LEGACY_OPERATION_SEQUENCE')
            value = read(path)
            require(value['configuration_sha256'] == self.configuration_hash and value['previous'] == previous and
                    value['previous_channel'] == channel and value['sequence'] == len(records), 'LEGACY_OPERATION_CHAIN')
            completion = path.with_suffix('.complete.json')
            if completion.exists():
                accepted = read(completion)
                require(accepted['operation_sha256'] == preparation.checksum(path) and
                        preparation.history(value['root']) == accepted['history'] and
                        preparation.checksum(value['channel']) == accepted['channel_sha256'],
                        'LEGACY_ACCEPTED_HISTORY_CHANGED')
                previous, channel = value['root'], value['channel']
            else:
                require(value['boot'] == boot(), 'LEGACY_PREVIOUS_OPERATION_UNKNOWN')
            records.append((path, value, completion.exists()))
        return records

    def selected(self):
        records = self.records()
        if not records or records[-1][1]['boot'] != boot():
            return None
        return records[-1]

    def retired(self, previous, target):
        selected = docker_boot.selected(target['runtime'])
        require(self.operation == selected, 'LEGACY_COLD_OPERATION_REQUIRED')
        cold = read(selected/'plan.json')
        require(cold['old_boot'] != boot(), 'LEGACY_COLD_RETIREMENT_REQUIRED')
        proof = resume.absence(previous)
        require(proof['reason'] == 'BOOT_CHANGED' and proof['boot'] == boot() and
                proof['service_empty'] and proof['uid_census_empty'], 'LEGACY_PREDECESSOR_NOT_RETIRED')
        return dict(operation=str(selected), plan_sha256=preparation.checksum(selected/'plan.json'), absence=proof)

    def bootstrap(self):
        previous, target = self.validate()
        records = self.records()
        if records and records[-1][1]['boot'] == boot():
            return self.observe()
        if records:
            require(records[-1][2], 'LEGACY_PREVIOUS_OPERATION_UNKNOWN')
            previous = replacement.Replacement(records[-1][1]['root'], baseline_variant=self.adapter.plan['baseline'])
        return self.retired(previous, target)

    def boot_application(self, unused=None):
        with serialized(self.registry):
            previous, target = self.validate()
            records = self.records()
            selected = self.selected()
            if selected is None:
                previous_channel = self.adapter.plan['channel']
                if records:
                    require(records[-1][2], 'LEGACY_PREVIOUS_OPERATION_UNKNOWN')
                    previous = replacement.Replacement(records[-1][1]['root'], baseline_variant=self.adapter.plan['baseline'])
                    previous_channel = records[-1][1]['channel']
                retirement = self.retired(previous, target)
                snapshot = preparation.store(previous.plan, quiescent=True)
                anchor = notifications.snapshot(previous.plan, quiescent=True)
                if records:
                    notifications.verify(records[0][1]['anchor'], anchor, self.publications())
                else:
                    preparation.anchors(self.adapter.plan['store'], snapshot)
                    preparation.floors(self.adapter.plan['store'], snapshot)
                sequence = len(records)
                root = Path(target['resume_root']+'-'+str(sequence))
                participant = Path(target['participant']+'-'+str(sequence))
                path = self.registry/('operation-'+str(sequence).zfill(4)+'.json')
                require(not root.exists() and not participant.exists(), 'LEGACY_NEW_OPERATION_REQUIRED')
                value = dict(sequence=sequence, boot=boot(), previous=str(previous.root),
                    previous_channel=previous_channel, configuration_sha256=self.configuration_hash,
                    root=str(root), participant=str(participant), channel=str(root/'mailbox-channel.json'),
                    retirement=retirement, store=snapshot, anchor=anchor)
                save(path, value)
                selected = (path, value, False)
            path, value, completed = selected
            require(value['retirement']['operation'] == str(self.operation), 'LEGACY_OPERATION_TARGET_CHANGED')
            if completed:
                return self.observe()
            root = Path(value['root'])
            if not root.exists():
                prior = replacement.Replacement(value['previous'], baseline_variant=self.adapter.plan['baseline'])
                require(self.retired(prior, target) == value['retirement'], 'LEGACY_RETIREMENT_CHANGED')
                resume.prepare(prior.root, root, value['participant'], baseline_variant=self.adapter.plan['baseline'])
            require((root/'plan.json').is_file(), 'LEGACY_RESUME_PREPARATION_UNKNOWN')
            plan = read(root/'plan.json')
            require(read(root/'predecessor.json')['root'] == value['previous'] and
                    plan['participant'] == value['participant'], 'LEGACY_RESUME_BINDING')
            if not (root/'mailbox-channel.json').exists():
                prior_channel = read(value['previous_channel'])
                manifest = dict(schema=1, support_public=value['store']['public'],
                    generation=digest(dict(operation=preparation.checksum(path), plan=preparation.checksum(root/'plan.json'))),
                    owner_binding_sha256=digest(plan['old_binding']),
                    replacement_plan_sha256=preparation.checksum(root/'plan.json'))
                result = Channel(self.configuration['remote']['path']).call('legacy-transition',
                    dict(previous=prior_channel['plan'], manifest=manifest))
                response = result['observed']
                require(response['unit_verified'] and response['restart_guard_verified'] and
                        response['controller_uid'] == os.geteuid() and
                        response['observed']['ticket']['generation'] == manifest['generation'], 'LEGACY_REMOTE_BINDING')
                channel = dict(prior_channel, entry=result['entry'], plan=result['plan'])
                closure = root/'predecessor-reclosure.json'
                if closure.exists():
                    require(read(closure) == result['reclosure'], 'LEGACY_RECLOSURE_CHANGED')
                else:
                    save(closure, result['reclosure'])
                save(root/'mailbox-channel.json', channel)
            channel = Channel(root/'mailbox-channel.json')
            if not (root/'handoff-open.json').exists():
                resume.Resume(root, channel).run()
            observed = observer.observe(root, channel, baseline_variant=self.adapter.plan['baseline'])
            current = notifications.snapshot(plan)
            notifications.verify(value['anchor'], current, [])
            save(path.with_suffix('.complete.json'), dict(operation_sha256=preparation.checksum(path),
                history=preparation.history(root), channel_sha256=preparation.checksum(root/'mailbox-channel.json'),
                observed=observed, capture_lease=None))
            return observed

    def observe(self):
        self.validate()
        selected = self.selected()
        if selected is None or not selected[2]:
            return None
        path, value, _ = selected
        require(self.operation is None or str(self.operation) == value['retirement']['operation'],
                'LEGACY_OPERATION_TARGET_CHANGED')
        return observer.observe(value['root'], Channel(value['channel']), baseline_variant=self.adapter.plan['baseline'])

    def publications(self):
        result = []
        for path in sorted(self.registry.glob('publication-*.json')):
            if path.name.endswith('.complete.json'):
                continue
            require(path.name == 'publication-'+str(len(result)).zfill(6)+'.json', 'LEGACY_PUBLICATION_SEQUENCE')
            record = read(private(path))
            require(record['configuration_sha256'] == self.configuration_hash, 'LEGACY_PUBLICATION_CONFIGURATION')
            result.append(record)
        require(len(result) <= 10000, 'LEGACY_PUBLICATION_LIMIT')
        return result

    def notification_readback(self, *, automatic=False):
        records = self.records()
        selected = self.selected()
        require(records and selected is not None and selected[2], 'LEGACY_APPLICATION_NOT_ADMITTED')
        before = self.observe()
        current = notifications.snapshot(read(Path(selected[1]['root'])/'plan.json'))
        publications = self.publications()
        if automatic:
            for kind in ('bindings', 'notifications'):
                matching = [record for record in publications if record['kind'] == kind and
                            record['operation'] == selected[1]['root']]
                require(matching and matching[-1]['document']['expires_at'] > time.time(),
                        'LEGACY_CURRENT_AUTOMATIC_SOURCE_REQUIRED')
        result = notifications.verify(records[0][1]['anchor'], current, publications)
        after = self.observe()
        require(before == after, 'LEGACY_APPLICATION_OBSERVATION_INTERVAL')
        return dict(**result, support=after)

    def collector_sources(self, units):
        from control.application_timers import timer_unit
        result = {}
        for index, kind in enumerate(('bindings', 'notifications')):
            configuration = self.configuration['collectors'][kind]
            require(configuration['unit'] == units[index] and
                    re.fullmatch('fc-[a-z0-9-]{1,80}', configuration['unit']), 'LEGACY_COLLECTOR_UNIT')
            service = collector_unit(self.path, configuration['python'], kind, aliases=configuration['aliases'])
            for suffix, text in (('.service', service), ('.timer', timer_unit(index))):
                result['/etc/systemd/system/'+configuration['unit']+suffix] = hashlib.sha256(text.encode()).hexdigest()
        return result


def collector_unit(configuration, interpreter, kind, *, aliases=None):
    import shlex
    require(kind in ('bindings', 'notifications'), 'LEGACY_COLLECTOR_KIND')
    arguments = [str(interpreter), '-I', '-B', str(Path(__file__).with_name('application_legacy_collect.py')),
                 '--configuration', str(configuration), kind]
    require(all(re.fullmatch('[A-Za-z0-9_./:-]+', item) for item in arguments), 'LEGACY_COLLECTOR_COMMAND')
    environment = ''
    if aliases is not None:
        require(re.fullmatch('/[A-Za-z0-9_./-]+', aliases) and '..' not in Path(aliases).parts,
                'LEGACY_COLLECTOR_ALIAS_PATH')
        environment = 'Environment=FC_PSEUDONYM_ALIASES='+aliases+'\n'
    return ('[Service]\nType=oneshot\nUser=root\n'+environment+
            'UMask=0077\nTimeoutStartSec=25\nExecStart='+shlex.join(arguments)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuration', type=Path, required=True)
    parser.add_argument('--operation', type=Path)
    parser.add_argument('action', choices=('preflight', 'retirement', 'apply', 'observe'))
    args = parser.parse_args()
    require(os.geteuid() == 0, 'LEGACY_APPLICATION_ROOT_REQUIRED')
    backend = Legacy(args.configuration, args.operation)
    backend.validate()
    result = (backend.adapter.preflight() if args.action == 'preflight' else backend.bootstrap()
              if args.action == 'retirement' else backend.boot_application() if args.action == 'apply' else backend.observe())
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
