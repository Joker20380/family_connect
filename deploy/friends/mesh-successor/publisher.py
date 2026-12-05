"""Isolated original publisher execution; private command receipts never go to stdout."""
import argparse
from contextlib import redirect_stdout
import io
import importlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts import mesh_normal_target as target


class BoundedOutput(io.StringIO):
    def write(self, text):
        target.require(self.tell() + len(text) <= 2 * 1024 * 1024, 'TARGET_PUBLISHER_OUTPUT_BOUND')
        return super().write(text)


def command_recorder(cycle, budget):
    original = subprocess.run
    receipts = []

    def invoke(arguments, *positional, **options):
        budget.remaining()
        target.require(not positional and isinstance(arguments, (list, tuple)) and
                       arguments and arguments[0] == '/usr/bin/ssh', 'TARGET_PUBLISHER_COMMAND')
        payload = options.get('input')
        target.require(isinstance(payload, bytes) and len(payload) <= 2 * 1024 * 1024,
                       'TARGET_PUBLISHER_REQUEST')
        sequence = len(receipts)
        prefix = cycle / ('command-' + str(sequence))
        target.write_bytes(prefix.with_suffix('.request'), payload)
        intent = dict(argv=list(arguments), request_sha256=target.digest(payload), at=time.time(),
                      pid=os.getpid(), expires_at=budget.expires_at)
        target.save(prefix.with_suffix('.intent.json'), intent)
        options['timeout'] = min(options.get('timeout', 20), budget.remaining())
        completed = original(arguments, **options)
        budget.remaining()
        response = completed.stdout
        if response is None and hasattr(options.get('stdout'), 'read'):
            stream = options['stdout']
            stream.flush()
            position = stream.tell()
            stream.seek(0)
            response = stream.read(2 * 1024 * 1024 + 1)
            stream.seek(position)
        target.require(isinstance(response, bytes) and len(response) <= 2 * 1024 * 1024,
                       'TARGET_PUBLISHER_RESPONSE')
        target.write_bytes(prefix.with_suffix('.response'), response)
        value = dict(intent_sha256=target.digest(target.read(prefix.with_suffix('.intent.json'))),
                     request_sha256=target.digest(payload), response_sha256=target.digest(response),
                     returncode=completed.returncode, at=time.time())
        target.save(prefix.with_suffix('.result.json'), value)
        receipts.append(dict(prefix=str(prefix), **value))
        return completed

    return original, invoke, receipts


def chat_namespace(settings, root):
    legacy, access = Path(settings['legacy_chat_root']), Path(settings['access'])
    target.require(os.path.samestat((legacy / 'app').stat(), (root / 'chat-imports').stat()),
                   'TARGET_CHAT_NAMESPACE_NOT_MAPPED')
    sys.path.insert(0, str(root / 'chat-imports'))
    module = importlib.import_module('control.friends.chat_sync')
    target.require(Path(module.__file__).resolve() == root / 'chat-imports/control/friends/chat_sync.py' and
                   target.digest(target.read(module.__file__)) == settings['chat_sync_sha256'] and
                   settings['chat_root_adapter'] == 'PINNED_CHAT_SYNC_ROOT_BEFORE_ORIGINAL_74234',
                   'TARGET_CHAT_ADAPTER_PROVENANCE')
    module.ROOT = access
    return dict(module=module.__file__, sha256=settings['chat_sync_sha256'], root=str(module.ROOT),
                adapter=settings['chat_root_adapter'])


def chat(settings, root):
    plumbing = chat_namespace(settings, root)
    access = Path(settings['access'])
    for name in settings['chat_bindings']:
        target.require(os.path.samestat((access / name).stat(), (root / 'config/chat' / name).stat()),
                       'TARGET_CHAT_PRIVATE_BINDING')
    target.require(not (access / 'chat-support.json').exists() or
                   {'chat-support.json', 'support-inventory-hmac.key'} <= set(settings['chat_bindings']),
                   'TARGET_CHAT_SUPPORT_MAPPING_REQUIRED')
    namespace = runpy.run_path(str(root / 'application/chat-sync.py'), run_name='__main__')
    snapshot, acknowledgement = namespace['snapshot'], namespace['node']
    target.require(isinstance(snapshot, dict) and isinstance(acknowledgement, dict) and
                   acknowledgement['sequence'] == snapshot['sequence'] and
                   acknowledgement['expires_at'] == snapshot['expires_at'] > time.time(),
                   'TARGET_CHAT_ACKNOWLEDGEMENT')
    return dict(result='CHAT_PUBLISHED', snapshot_sha256=target.digest(target.canonical(snapshot)),
                acknowledgement=acknowledgement, namespace=plumbing)


def paid(settings, root):
    archive = root / 'application/paid-reconcile.pyz'
    sys.path.insert(0, str(archive))
    sys.argv = [str(archive), '--registry', str(Path(settings['access']) / 'access.db'),
                '--commands', str(root / 'config/paid-commands.json')]
    output = BoundedOutput()
    with redirect_stdout(output):
        try:
            runpy.run_path(str(archive), run_name='__main__')
        except SystemExit as error:
            target.require(error.code in (None, 0), 'TARGET_PAID_PUBLICATION_FAILED')
    value = json.loads(output.getvalue())
    from control.friends.transport_policy import NODES
    target.require(set(value) == set(NODES) and all(state == 'applied' for state in value.values()),
                   'TARGET_PAID_ACKNOWLEDGEMENT')
    return dict(result='PAID_PUBLISHED', nodes=value)


def directory(settings, root):
    sys.path[:0] = [str(root / 'application'), str(root / 'application/native-api.pyz')]
    route = settings['primary_ssh']
    sys.argv = ['scheduled_evaluate', '--config', str(root / 'config/node.json'), '--directory-only',
                '--ssh-key', route['key'], '--known-hosts', route['known_hosts'],
                '--gateway-routes', str(root / 'config/gateway-routes.json')]
    output = BoundedOutput()
    with redirect_stdout(output):
        try:
            runpy.run_path(str(root / 'application/scheduled_evaluate.py'), run_name='__main__')
        except SystemExit as error:
            target.require(error.code in (None, 0), 'TARGET_DIRECTORY_PUBLICATION_FAILED')
    value = json.loads(output.getvalue())
    if value.get('result') == 'MAINTENANCE_IN_PROGRESS':
        target.require(value.get('mutations') == 0, 'TARGET_DIRECTORY_SKIP_BINDING')
        return dict(result='SKIPPED_MAINTENANCE', native=value)
    target.require(value['result'] == 'DIRECTORIES_SYNCED' and
                   set(value['gateways']) == {'nl-amsterdam-1', 'nl-amsterdam-2'},
                   'TARGET_DIRECTORY_ACKNOWLEDGEMENT')
    node = json.loads(target.read(root / 'config/node.json'))
    paths = {'nl-amsterdam-1': Path(node['live']) / 'directory.json',
             'nl-amsterdam-2': Path(node['live']) / 'gateways/nl-amsterdam-2/directory.json'}
    for slot, path in paths.items():
        target.require(value['gateways'][slot]['directory_sha256'] == target.digest(target.read(path)),
                       'TARGET_DIRECTORY_READBACK')
    return dict(result='DIRECTORY_PUBLISHED', native=value)


def check(settings, root):
    for name in ('chat-node.json', 'chat-sync-key', 'chat-known-hosts'):
        target.read(root / 'config/chat' / name)
    target.require(Path(settings['access']).is_dir(), 'TARGET_CHAT_MAPPED_ROOT')
    if (Path(settings['access']) / 'chat-support.json').exists():
        target.require({'chat-support.json', 'support-inventory-hmac.key'} <= set(settings['chat_bindings']),
                       'TARGET_CHAT_SUPPORT_MAPPING_REQUIRED')
    commands = json.loads(target.read(root / 'config/paid-commands.json'))
    target.require(isinstance(commands, dict) and len(commands) == 3, 'TARGET_PAID_COMPLETE_NODES')
    for command in commands.values():
        target.require(isinstance(command, list) and all(isinstance(item, str) for item in command) and
                       command[0] == '/usr/bin/ssh' and 'StrictHostKeyChecking=yes' in command and
                       'BatchMode=yes' in command and 'IdentitiesOnly=yes' in command,
                       'TARGET_PAID_DIRECT_PINNED_SSH')
    return dict(result='PUBLISHERS_INPUTS_CHECKED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--cycle', type=Path)
    parser.add_argument('role', choices=('chat', 'paid', 'directory', 'check', 'namespace-check'))
    args = parser.parse_args()
    os.umask(0o077)
    root = target.absolute(args.root)
    settings = json.loads(target.read(root / 'config/publishers.json'))
    if args.role == 'namespace-check':
        binding = json.loads(target.read(root / 'config/binding.json'))
        plan, config, mapping, budget = target.load(binding['plan_path'], binding['plan_sha256'],
                                                   history=True, stage_only=True)
        print(json.dumps(dict(identity=target.runtime_identity(config), chat=chat_namespace(settings, root))))
        return
    if args.role == 'check':
        print(json.dumps(check(settings, root), sort_keys=True))
        return
    cycle = target.within(args.cycle, root / 'records/publications')
    intent = json.loads(target.read(cycle / 'intent.json'))
    target.require(intent['role'] == args.role and 0 < intent['expires_at'] - intent['created_at'] <= 60,
                   'TARGET_PUBLICATION_BINDING')
    budget = target.Budget(intent['expires_at'])
    original, wrapped, receipts = command_recorder(cycle, budget)
    subprocess.run = wrapped
    try:
        value = globals()[args.role](settings, root)
        budget.remaining()
        target.require(value['result'] == 'SKIPPED_MAINTENANCE' or receipts, 'TARGET_PUBLICATION_NO_NATIVE_COMMAND')
        target.save(cycle / 'native-result.json', dict(intent_sha256=target.digest(target.read(cycle / 'intent.json')),
                    value=value, commands=receipts, pid=os.getpid(), at=time.time()))
    finally:
        subprocess.run = original


if __name__ == '__main__':
    main()
