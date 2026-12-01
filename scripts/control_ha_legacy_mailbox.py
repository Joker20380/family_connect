"""Bounded remote rollover endpoint; staging alone never opens a support link."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import control_ha_mailbox_rollover as rollover
from scripts.control_ha_mailbox_generation import GenerationControl
from scripts.control_ha_mailbox_startup import encoded, owned, unique
from scripts.control_ha_support_replace import controller_lock
from scripts.control_ha_initial import require, save


def read(path):
    return json.loads(owned(path, os.geteuid()), object_pairs_hook=unique)


class Endpoint:
    def __init__(self, path):
        require(os.geteuid() == 0, 'LEGACY_REMOTE_ROOT_REQUIRED')
        self.path = Path(path)
        self.plan = read(path)
        require(set(self.plan) == {'schema', 'initial', 'initial_sha256', 'prefix', 'sources'} and
                self.plan['schema'] == 'fc-legacy-mailbox-v1' and
                re.fullmatch('legacy-[a-f0-9]{32}', self.plan['prefix']), 'LEGACY_REMOTE_CONTRACT')
        required = {str(Path(__file__).resolve()), str(Path(rollover.__file__).resolve())}
        required.update(str(Path(__file__).with_name(name).resolve()) for name in rollover.SOURCES)
        require(required <= self.plan['sources'].keys() and
                rollover.sha(self.plan['initial']) == self.plan['initial_sha256'] and
                all(rollover.sha(name) == value for name, value in
                self.plan['sources'].items()), 'LEGACY_REMOTE_SOURCE_CHANGED')

    def lineage(self, previous):
        current = Path(previous)
        visited = set()
        while str(current) != self.plan['initial']:
            require(len(visited) < 64 and str(current) not in visited and current.name == 'control.json' and
                    current.parent.parent == rollover.STATE_ROOT and
                    current.parent.name.startswith(self.plan['prefix']+'-'), 'LEGACY_REMOTE_LINEAGE')
            visited.add(str(current))
            prior = read(current.parent/'rollover.json')
            require(rollover.sha(prior['previous']) == prior['previous_sha256'] and
                    (current.parent/'advanced.json').is_file(), 'LEGACY_REMOTE_PREVIOUS_UNFINISHED')
            current = Path(prior['previous'])

    def transition(self, payload):
        require(type(payload) is dict and set(payload) == {'previous', 'manifest'}, 'LEGACY_REMOTE_REQUEST')
        self.lineage(payload['previous'])
        manifest = payload['manifest']
        require(set(manifest) == {'schema', 'support_public', 'generation', 'owner_binding_sha256',
                'replacement_plan_sha256'} and manifest['schema'] == 1 and
                all(re.fullmatch('[a-f0-9]{64}', manifest[name]) for name in
                    ('generation', 'owner_binding_sha256', 'replacement_plan_sha256')),
                'LEGACY_REMOTE_MANIFEST')
        root = rollover.STATE_ROOT/(self.plan['prefix']+'-'+manifest['generation'])
        intent = self.path.parent/(root.name+'.intent.json')
        with controller_lock(self.path.parent):
            if intent.exists():
                require(read(intent) == payload, 'LEGACY_REMOTE_INTENT_CHANGED')
            else:
                require(not root.exists(), 'LEGACY_REMOTE_UNACCOUNTED_ROOT')
                save(intent, payload)
            if not root.exists():
                manifest_path = self.path.parent/(root.name+'.manifest.json')
                if manifest_path.exists():
                    require(read(manifest_path) == manifest, 'LEGACY_REMOTE_MANIFEST_CHANGED')
                else:
                    save(manifest_path, manifest)
                rollover.prepare(payload['previous'], root, manifest_path)
            require((root/'rollover.json').is_file(), 'LEGACY_REMOTE_PREPARATION_UNKNOWN')
            operation = read(root/'rollover.json')
            require(operation['previous'] == payload['previous'] and read(root/'manifest.json') == manifest,
                    'LEGACY_REMOTE_OPERATION_CHANGED')
            if not (root/'advanced.json').exists():
                rollover.activate(root)
            observed = rollover.call(GenerationControl(root/'control.json'), 'observe')
            require(observed['observed']['ticket']['manifest_sha256'] == rollover.sha(root/'manifest.json'),
                    'LEGACY_REMOTE_READBACK_BINDING')
            closure = read(root/'predecessor-reclosure.json')
            fence = closure['observed']['fence']
            require(fence['new_link_admission'] == 'CLOSED' and fence['opening_invalidated'] is True and
                    fence['in_process_drained'] is True and fence['accepted_target_work'] == 0,
                    'LEGACY_REMOTE_RECLOSURE_REQUIRED')
            return dict(observed=observed, reclosure=closure, plan=str(root/'control.json'),
                        entry=str(root/'endpoint.py'), capture_permitted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    request = json.loads(sys.stdin.buffer.read(65537), object_pairs_hook=unique)
    require(set(request) == {'action', 'nonce', 'payload'} and
            re.fullmatch('[a-f0-9]{64}', request['nonce']), 'LEGACY_REMOTE_ENVELOPE')
    response = dict(nonce=request['nonce'], controller_uid=os.geteuid())
    try:
        require(request['action'] == 'legacy-transition', 'LEGACY_REMOTE_ACTION')
        response.update(Endpoint(args.plan).transition(request['payload']))
    except Exception as error:
        reason = str(error)
        response.update(result='REFUSED', incomplete=True, retryable=isinstance(error, TimeoutError),
                        reason=reason if re.fullmatch('[A-Z][A-Z0-9_]{1,80}', reason) else type(error).__name__.upper())
        print(encoded(response).decode())
        raise SystemExit(75 if response['retryable'] else 78) from None
    print(encoded(response).decode())


if __name__ == '__main__':
    main()
