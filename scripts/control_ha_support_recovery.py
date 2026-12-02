"""Support-only recovery from a verified restart refusal; never a cold-runtime admission."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import sys
import time
from contextlib import nullcontext

from control import application_legacy_notifications as notifications
from scripts import control_ha_owner_transition as preparation
from scripts import control_ha_support_observe as observer
from scripts import control_ha_support_replace as replacement
from scripts import control_ha_support_resume as resume
from scripts import control_ha_support_witness as witness
from scripts import control_ha_support_settlement as settlement
from scripts.control_ha_handoff import SSHMailbox
from scripts.control_ha_initial import digest, private, read, require, save, serialized
from scripts.control_ha_mailbox_startup import encoded


DURABLE = ('generation', 'manifest_sha256', 'support_public_sha256',
           'owner_binding_sha256', 'replacement_plan_sha256')
SCHEMA = 'fc-support-recovery-required-v2'


def sources():
    root = Path(__file__).resolve().parents[1]
    names = set(preparation.SOURCES) | {'scripts/control_ha_support_recovery.py',
        'scripts/control_ha_legacy_mailbox.py', 'scripts/control_ha_mailbox_generation.py',
        'scripts/control_ha_mailbox_rollover.py', 'scripts/control_ha_support_publications.py',
        'scripts/control_ha_support_settlement.py',
        'scripts/control_ha_support_profile.py',
        'scripts/control_ha_initial_admission.py', 'control/publisher_deadline.py',
        'control/friends/pseudonyms.py',
        'deploy/support-chat/family-connect-support-bindings.service',
        'deploy/support-chat/family-connect-support-bindings.timer',
        'deploy/support-chat/family-connect-subscription-notifications.service',
        'deploy/support-chat/family-connect-subscription-notifications.timer',
        'control/application_legacy_notifications.py'}
    return {name: preparation.checksum(root/name) for name in sorted(names)}


class Channel(SSHMailbox):
    def call(self, action, payload=None):
        try:
            return super().call(action, payload)
        except ConnectionError as error:
            raise TimeoutError('RECOVERY_TRANSPORT_UNKNOWN') from error


def broken(previous, mailbox):
    local = observer.local(previous.root, baseline_variant=previous.baseline_variant)
    old = read(previous.root/'resume-request.json')['request']['ticket']
    remote = mailbox.call('observe')
    require(remote.get('unit_verified') is True and remote.get('restart_guard_verified') is True and
            remote.get('controller_uid') == os.geteuid(), 'INDEPENDENT_MAILBOX_REQUIRED')
    observed = remote['observed']
    ticket = observed['ticket']
    witness.validate_ticket(ticket, previous.plan, preparation.checksum(previous.root/'plan.json'))
    require(all(ticket[name] == old[name] for name in DURABLE), 'RECOVERY_DURABLE_BINDING_CHANGED')
    require(ticket['process'] != old['process'] and ticket['challenge'] != old['challenge'],
            'RECOVERY_RESTART_REQUIRED')
    fence = observed['fence']
    require(observed['capture_permitted'] is False and observed['consumed'] is None and
            fence['new_link_admission'] == 'CLOSED' and fence['opening_invalidated'] is False and
            fence['in_process_drained'] is True and fence['accepted_target_work'] == 0 and
            fence['direct_support_writes_closed'] is True and fence['old_links_excluded'] is True,
            'RECOVERY_STATE_UNKNOWN')
    after = observer.local(previous.root, baseline_variant=previous.baseline_variant)
    require(all(after[name] == local[name] for name in local if name != 'cursor_sha256'),
            'RECOVERY_LOCAL_CHANGED')
    return dict(local=local, ticket=ticket, normal_refusal='OBSERVER_REMOTE_BINDING',
                result='RECOVERY_REQUIRED', normal_accepted=False, opening_permitted=False,
                capture_permitted=False)


def prepare(root, previous, channel, endpoint, successor, participant, *, baseline=None, publications=None):
    root, previous, channel, endpoint, successor, participant = map(preparation.absolute,
        map(str, (root, previous, channel, endpoint, successor, participant)))
    require(not any(path.exists() or path.is_symlink() for path in (root, successor, participant)),
            'RECOVERY_NEW_PATHS_REQUIRED')
    require(len({root, previous, successor, participant}) == 4 and
            all(not left.is_relative_to(right) for left in (root, successor, participant)
                for right in (root, previous, successor, participant) if left != right), 'RECOVERY_PATH_OVERLAP')
    current = replacement.Replacement(previous, baseline_variant=baseline)
    publication_binding = None
    if publications is not None:
        from scripts.control_ha_support_publications import Journal
        journal = Journal(publications)
        require(journal.previous.root == previous and current.baseline_variant ==
                replacement.admission.MANDATORY_COLLECTOR_BASELINE, 'RECOVERY_PUBLICATION_PREDECESSOR')
        with journal.interval():
            journal.latest()
        publication_binding = dict(path=str(journal.path), sha256=journal.digest)
    state = broken(current, Channel(channel))
    retained = preparation.history(previous)
    captured = preparation.store(current.plan, quiescent=False)
    marker_bindings = settlement.inventory(current.plan)
    plan = dict(schema=SCHEMA, previous=str(previous), baseline=baseline, channel=str(channel),
        channel_sha256=preparation.checksum(private(channel)), endpoint=str(endpoint),
        endpoint_sha256=preparation.checksum(private(endpoint)), successor=str(successor), participant=str(participant),
        sources=sources(), history=retained, observed=state, store=captured,
        pending={name:pin['sha256'] for name, pin in marker_bindings.items()}, marker_bindings=marker_bindings,
        publications=publication_binding, capture_lease=None)
    require(preparation.history(previous) == retained, 'RECOVERY_HISTORY_CHANGED')
    root.mkdir(mode=0o700)
    save(root/'plan.json', plan)
    return dict(result='RECOVERY_REQUIRED', plan_sha256=preparation.checksum(root/'plan.json'),
                normal_accepted=False, opening_permitted=False, capture_lease=None)


class Recovery:
    def __init__(self, root):
        self.root = private(root, directory=True)
        self.plan = read(self.root/'plan.json')
        self.plan_hash = preparation.checksum(self.root/'plan.json')
        require(self.plan['schema'] == SCHEMA and self.plan['capture_lease'] is None, 'RECOVERY_PLAN')

    def validate(self):
        plan = self.plan
        require(preparation.checksum(self.root/'plan.json') == self.plan_hash and plan['sources'] == sources(),
                'RECOVERY_SOURCE_CHANGED')
        for name in ('channel', 'endpoint'):
            require(preparation.checksum(private(plan[name])) == plan[name+'_sha256'], 'RECOVERY_CHANNEL_CHANGED')
        require(preparation.history(plan['previous']) == plan['history'], 'RECOVERY_HISTORY_CHANGED')
        current = replacement.Replacement(plan['previous'], baseline_variant=plan['baseline'])
        require(preparation.checksum(current.plan['start_authority']) ==
                plan['observed']['local']['authority_sha256'], 'RECOVERY_AUTHORITY_CHANGED')
        pending = settlement.inventory(current.plan)
        missing = [name for name, value in plan['marker_bindings'].items() if pending.get(name) != value]
        if missing:
            require(len(missing) == 1 and missing[0] not in current.plan['pending'] and
                    missing[0] not in pending and (self.root/'settlement-intent.json').is_file(),
                    'RECOVERY_UNCERTAINTY_LOST')
            directory, request = self.settlement(current)
            observed = settlement.terminal(directory, request)
            require(missing == [observed['marker']] and observed['pin'] == plan['marker_bindings'][missing[0]],
                    'RECOVERY_SETTLEMENT_MARKER_CHANGED')
            if (Path(plan['successor'])/'plan.json').exists():
                self.retirement_boundary()
                self.successor(current)
                proof = read(self.root/'stopped.json')
                require(proof['boot'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                        'RECOVERY_SETTLEMENT_BOOT_CHANGED')
                try:
                    live = replacement.admission.binding(proof['old_binding']['pid'])
                except (FileNotFoundError, ProcessLookupError):
                    live = None
                require(live != proof['old_binding'], 'RECOVERY_RETIRED_PROCESS_PRESENT')
            else:
                proof = resume.absence(current)
            require(proof['reason'] == 'CLEAN_UNIT_EXIT' and proof['graceful_exit_proven'] is True and
                    proof['old_binding'] == plan['observed']['local']['binding'], 'RECOVERY_SETTLEMENT_EXIT_UNPROVEN')
        return current

    def retirement_boundary(self):
        value = dict(plan_sha256=self.plan_hash, stopped_sha256=preparation.checksum(self.root/'stopped.json'))
        require(read(self.root/'retirement-boundary.json') == value, 'RECOVERY_RETIREMENT_BOUNDARY_CHANGED')
        return value

    def settlement(self, previous):
        intent = read(self.root/'settlement-intent.json')
        directory = settlement.stage(previous, self.root, self.plan_hash, self.plan['marker_bindings'], create=False)
        require(intent == dict(directory=str(directory), pins={name:preparation.checksum(directory/name)
                for name in ('witness.py', 'admission.py', 'request.json', 'invoke.py')}),
                'RECOVERY_SETTLEMENT_INPUT_CHANGED')
        return directory, json.loads(replacement.admission.read(directory/'request.json'))

    def arm_settlement(self, previous):
        path = self.root/'settlement-intent.json'
        if not path.exists():
            directory = settlement.stage(previous, self.root, self.plan_hash, self.plan['marker_bindings'])
            save(path, dict(directory=str(directory), pins={name:preparation.checksum(directory/name)
                for name in ('witness.py', 'admission.py', 'request.json', 'invoke.py')}))
        directory, request = self.settlement(previous)
        binding = self.plan['observed']['local']['binding']
        require(replacement.admission.binding(binding['pid']) == binding, 'RECOVERY_STOP_PROCESS_CHANGED')
        if not (directory/'ready.json').exists():
            sys.remote_exec(binding['pid'], str(directory/'invoke.py'))
            deadline = time.monotonic()+3
            while not (directory/'ready.json').exists():
                require(time.monotonic() < deadline, 'RECOVERY_SETTLEMENT_PREPARATION_UNKNOWN')
                time.sleep(.02)
        observed = settlement.ready(directory, request)
        require(observed['marker'] not in previous.plan['pending'] and
                settlement.inventory(previous.plan).get(observed['marker']) == observed['pin'],
                'RECOVERY_SETTLEMENT_OWNER_CHANGED')

    def preflight(self):
        previous = self.validate()
        actual = broken(previous, Channel(self.plan['channel']))
        expected = self.plan['observed']
        require(actual['ticket'] == expected['ticket'] and
                all(actual['local'][name] == expected['local'][name] for name in expected['local']
                    if name != 'cursor_sha256'), 'RECOVERY_OBSERVATION_CHANGED')
        captured = preparation.store(previous.plan, quiescent=False)
        preparation.anchors(self.plan['store'], captured)
        preparation.floors(self.plan['store'], captured)
        self.validate()
        journal = self.publications()
        if journal is not None:
            with journal.interval():
                journal.latest()
        return dict(result='RECOVERY_REQUIRED', normal_accepted=False, opening_permitted=False, capture_lease=None)

    def publications(self):
        binding = self.plan.get('publications')
        if binding is None:
            return None
        from scripts.control_ha_support_publications import Journal
        journal = Journal(binding['path'])
        require(journal.digest == binding['sha256'] and str(journal.previous.root) == self.plan['previous'],
                'RECOVERY_PUBLICATION_CONFIGURATION_CHANGED')
        return journal

    def retirement(self):
        previous = self.validate()
        proof = resume.absence(previous)
        require(proof['reason'] == 'CLEAN_UNIT_EXIT' and proof['graceful_exit_proven'] is True and
                proof['old_binding'] == self.plan['observed']['local']['binding'], 'RECOVERY_CLEAN_EXIT_REQUIRED')
        return proof

    def stop(self):
        with serialized(self.root):
            previous = self.validate()
            intent = self.root/'stop-intent.json'
            if not intent.exists():
                self.preflight()
                self.arm_settlement(previous)
                binding = self.plan['observed']['local']['binding']
                descriptor = os.pidfd_open(binding['pid'])
                try:
                    require(replacement.admission.binding(binding['pid']) == binding, 'RECOVERY_PROCESS_CHANGED')
                    save(intent, dict(binding=binding, signal=int(signal.SIGTERM), forced=False,
                                      plan_sha256=self.plan_hash))
                    signal.pidfd_send_signal(descriptor, signal.SIGTERM)
                finally:
                    os.close(descriptor)
                deadline = time.monotonic()+30
                while previous.manager.state()['MainPID'] != '0' and time.monotonic() < deadline:
                    time.sleep(.05)
            proof = self.retirement()
            path = self.root/'stopped.json'
            if path.exists():
                require(read(path) == proof, 'RECOVERY_RETIREMENT_CHANGED')
            else:
                journal = self.publications()
                with journal.interval() if journal is not None else nullcontext():
                    captured = preparation.store(previous.plan, quiescent=True)
                    preparation.anchors(self.plan['store'], captured)
                    preparation.floors(self.plan['store'], captured)
                    anchor = notifications.snapshot(previous.plan, quiescent=True)
                    anchor_path = self.root/'anchor.json'
                    if anchor_path.exists():
                        require(read(anchor_path) == anchor, 'RECOVERY_ANCHOR_CHANGED')
                    else:
                        save(anchor_path, anchor)
                    if journal is not None:
                        publication_anchor = self.root/'publication-anchor.json'
                        expected = journal.anchor(anchor)
                        if publication_anchor.exists():
                            require(read(publication_anchor) == expected, 'RECOVERY_PUBLICATION_ANCHOR_CHANGED')
                        else:
                            save(publication_anchor, expected)
                    save(path, proof)
            boundary = dict(plan_sha256=self.plan_hash, stopped_sha256=preparation.checksum(self.root/'stopped.json'))
            if (self.root/'retirement-boundary.json').exists():
                self.retirement_boundary()
            else:
                save(self.root/'retirement-boundary.json', boundary)
            return dict(result='RECOVERY_SUPPORT_CLEANLY_RETIRED', capture_lease=None)

    def observe(self):
        self.validate()
        successor = Path(self.plan['successor'])
        result = observer.observe(successor, Channel(successor/'mailbox-channel.json'))
        journal = self.publications()
        with journal.interval() if journal is not None else nullcontext():
            publications = [] if journal is None else journal.since(read(self.root/'publication-anchor.json'))
            notifications.verify(read(self.root/'anchor.json'), notifications.snapshot(
                replacement.Replacement(successor).plan, quiescent=False), publications)
        require(observer.observe(successor, Channel(successor/'mailbox-channel.json')) == result,
                'RECOVERY_OBSERVATION_INTERVAL')
        return result

    def successor(self, previous):
        root = Path(self.plan['successor'])
        require((root/'plan.json').is_file(), 'RECOVERY_PREPARATION_UNKNOWN')
        expected = resume.successor_proof(previous, read(self.root/'stopped.json'))
        plan = read(root/'plan.json')
        require(encoded(read(root/'predecessor.json')) == encoded(dict(root=self.plan['previous'], absence=expected)) and
                plan['root'] == str(root) and plan['participant'] == self.plan['participant'] and
                plan.get('baseline_variant') == previous.baseline_variant and
                plan['baseline'] == previous.plan['baseline'] and
                plan['baseline_pins'] == previous.plan['baseline_pins'] and
                encoded(plan['old_binding']) == encoded(expected['old_binding']), 'RECOVERY_SUCCESSOR_CHANGED')
        replacement.Replacement(root).validate()
        return plan

    def apply(self):
        with serialized(self.root):
            previous = self.validate()
            successor = Path(self.plan['successor'])
            if (self.root/'complete.json').exists():
                self.successor(previous)
                require(read(self.root/'complete.json')['history'] == preparation.history(successor),
                        'RECOVERY_SUCCESSOR_HISTORY_CHANGED')
                return self.observe()
            require((self.root/'stopped.json').is_file(), 'RECOVERY_STOP_REQUIRED')
            self.retirement_boundary()
            if not successor.exists():
                require(self.retirement() == read(self.root/'stopped.json'), 'RECOVERY_RETIREMENT_CHANGED')
                resume.prepare(self.plan['previous'], successor, self.plan['participant'],
                               baseline_variant=self.plan['baseline'])
            plan = self.successor(previous)
            channel_path = successor/'mailbox-channel.json'
            if not channel_path.exists():
                require(self.retirement() == read(self.root/'stopped.json'), 'RECOVERY_RETIREMENT_CHANGED')
                prior = read(self.plan['channel'])
                manifest = dict(schema=1, support_public=self.plan['store']['public'],
                    generation=digest(dict(recovery=self.plan_hash, successor=preparation.checksum(successor/'plan.json'))),
                    owner_binding_sha256=digest(plan['old_binding']),
                    replacement_plan_sha256=preparation.checksum(successor/'plan.json'))
                result = Channel(self.plan['endpoint']).call('legacy-transition',
                    dict(previous=prior['plan'], manifest=manifest))
                closure_path = successor/'predecessor-reclosure.json'
                if closure_path.exists():
                    require(read(closure_path) == result['reclosure'], 'RECOVERY_RECLOSURE_CHANGED')
                else:
                    save(closure_path, result['reclosure'])
                resume.Resume(successor, Channel(self.plan['channel'])).predecessor_closure()
                save(channel_path, dict(prior, plan=result['plan'], entry=result['entry']))
            if not (successor/'handoff-open.json').exists():
                resume.Resume(successor, Channel(channel_path)).run()
            result = self.observe()
            save(self.root/'complete.json', dict(history=preparation.history(successor),
                result='SUPPORT_ONLY_RECOVERED', capture_lease=None, application_qualified=False))
            return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'preflight', 'stop', 'apply', 'observe'))
    parser.add_argument('--root', type=Path, required=True)
    for name in ('previous', 'channel', 'endpoint', 'successor', 'participant'):
        parser.add_argument('--'+name, type=Path)
    parser.add_argument('--collector-baseline', choices=replacement.admission.COLLECTOR_VARIANTS)
    parser.add_argument('--collector-publications', type=Path)
    args = parser.parse_args()
    if args.action == 'prepare':
        require(all((args.previous, args.channel, args.endpoint, args.successor, args.participant)), 'RECOVERY_INPUTS')
        result = prepare(args.root, args.previous, args.channel, args.endpoint, args.successor, args.participant,
                         baseline=args.collector_baseline, publications=args.collector_publications)
    else:
        result = getattr(Recovery(args.root), args.action)()
    print(encoded(result).decode())


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        reason = str(error)
        print(encoded(dict(result='RECOVERY_REFUSED', reason=reason if re.fullmatch('[A-Z][A-Z0-9_]{1,80}', reason)
                           else type(error).__name__, opening_permitted=False, capture_lease=None)).decode())
        raise SystemExit(78) from None
