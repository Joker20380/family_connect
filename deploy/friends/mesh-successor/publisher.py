"""Isolated original publisher execution; private command receipts never go to stdout."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
import io
import importlib
import json
import math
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


def safe_diagnostic(path, value):
    try:
        target.save(path, value)
    except Exception:
        pass


def attempt_diagnostic(prefix, sequence, budget, started, stage, category, timeout, returncode, completion):
    try:
        try:
            remaining = max(0, min(budget.expires_at-time.time(), budget.monotonic_end-time.monotonic()))
        except Exception:
            remaining = None
        value = dict(schema='fc-mesh-command-diagnostic-v1', sequence=sequence,
            utc=datetime.now(timezone.utc).isoformat(), stage=stage, exception_category=category,
            monotonic_elapsed=time.monotonic()-started,
            effective_timeout=timeout if type(timeout) in (int, float) and math.isfinite(timeout) else 'UNKNOWN',
            budget_remaining=remaining if type(remaining) in (int, float) and math.isfinite(remaining) else 'UNKNOWN',
            completion=completion)
        if type(returncode) is int:
            value['returncode'] = returncode
        safe_diagnostic(prefix.with_suffix('.diagnostic.json'), value)
    except Exception:
        pass


def command_recorder(cycle, budget):
    original = subprocess.run
    receipts = []

    def invoke(arguments, *positional, **options):
        sequence = invoke.attempts
        invoke.attempts += 1
        prefix = cycle / ('command-' + str(sequence))
        started, timeout, returncode = time.monotonic(), None, None
        stage = 'budget_exhaustion'
        try:
            budget.remaining()
            stage = 'unknown'
            target.require(not positional and isinstance(arguments, (list, tuple)) and
                       arguments and arguments[0] == '/usr/bin/ssh', 'TARGET_PUBLISHER_COMMAND')
            payload = options.get('input')
            target.require(isinstance(payload, bytes) and len(payload) <= 2 * 1024 * 1024,
                       'TARGET_PUBLISHER_REQUEST')
            stage = 'request_persistence'
            target.write_bytes(prefix.with_suffix('.request'), payload)
            intent = dict(argv=list(arguments), request_sha256=target.digest(payload), at=time.time(),
                      pid=os.getpid(), expires_at=budget.expires_at)
            stage = 'intent_persistence'
            target.save(prefix.with_suffix('.intent.json'), intent)
            stage = 'budget_exhaustion'
            timeout = options['timeout'] = min(options.get('timeout', 20), budget.remaining())
            stage = 'subprocess_invocation'
            completed = original(arguments, **options)
            returncode = completed.returncode
            stage = 'budget_exhaustion'
            budget.remaining()
            stage = 'response_read'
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
            stage = 'response_persistence'
            target.write_bytes(prefix.with_suffix('.response'), response)
            stage = 'result_persistence'
            value = dict(intent_sha256=target.digest(target.read(prefix.with_suffix('.intent.json'))),
                     request_sha256=target.digest(payload), response_sha256=target.digest(response),
                     returncode=completed.returncode, at=time.time())
            target.save(prefix.with_suffix('.result.json'), value)
            receipts.append(dict(prefix=str(prefix), **value))
            if returncode != 0:
                attempt_diagnostic(prefix, sequence, budget, started, 'subprocess_failure',
                    'NONZERO_EXIT', timeout, returncode, 'RECORDED')
            return completed
        except Exception as error:
            category = 'UNKNOWN'
            if stage == 'subprocess_invocation' and isinstance(error, subprocess.TimeoutExpired):
                stage, category = 'subprocess_timeout', 'TIMEOUT_EXPIRED'
            elif stage == 'subprocess_invocation' and isinstance(error, subprocess.CalledProcessError):
                stage, category, returncode = 'subprocess_failure', 'NONZERO_EXIT', error.returncode
            elif stage == 'budget_exhaustion' and isinstance(error, ValueError):
                category = 'BUDGET_EXHAUSTED'
            else:
                for kind, allowed in ((OSError, 'OS_ERROR'), (subprocess.SubprocessError, 'SUBPROCESS_ERROR'),
                                      (ValueError, 'VALUE_ERROR'), (TypeError, 'TYPE_ERROR')):
                    if isinstance(error, kind):
                        category = allowed
                        break
            attempt_diagnostic(prefix, sequence, budget, started, stage, category, timeout, returncode, 'INCOMPLETE')
            raise

    invoke.attempts = 0
    return original, invoke, receipts


def directory_diagnostics(cycle, raw):
    if cycle is None:
        return
    results = {'NOOP', 'DIRECTORY_SYNCED', 'MAINTENANCE_REQUIRED', 'FAIL_CLOSED'}
    causes = {'GATEWAY_READ_UNAVAILABLE', 'GATEWAY_READ_SCHEMA', 'GATEWAY_PROFILE_SCHEMA',
        'GATEWAY_BINDING', 'GATEWAY_AUTHORITY_BINDING', 'GATEWAY_CRL_FLOOR', 'GATEWAY_REVOKED',
        'GATEWAY_CERTIFICATE_BINDING', 'GATEWAY_CERTIFICATE_ROLE', 'GATEWAY_CERTIFICATE_IDENTITY',
        'RU_NL_MISMATCH', 'PRIVATE_MATERIAL_FORBIDDEN', 'DIRECTORY_CONFLICT', 'DIRECTORY_ROLLBACK'}
    roles = {'nl-amsterdam-1': 'NL1', 'nl-amsterdam-2': 'NL2'}
    try:
        value = json.loads(raw)
        gateways = value.get('gateways') if isinstance(value, dict) else None
        if (value.get('result') not in ('GATEWAY_CHECK_REQUIRED', 'DIRECTORIES_SYNCED') or
                not isinstance(gateways, dict) or not set(gateways) <= set(roles)):
            gateways = {}
    except Exception:
        gateways = {}
    for slot, role in roles.items():
        observed = gateways.get(slot)
        result, cause = 'UNKNOWN', 'UNKNOWN'
        if isinstance(observed, dict):
            if isinstance(observed.get('result'), str) and observed['result'] in results:
                result = observed['result']
                if isinstance(observed.get('cause'), str) and observed['cause'] in causes:
                    cause = observed['cause']
        safe_diagnostic(cycle / ('directory-'+role+'.diagnostic.json'),
            dict(schema='fc-mesh-directory-diagnostic-v1', role=role, result=result, cause=cause))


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


def directory(settings, root, *, cycle=None):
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
            if error.code not in (None, 0):
                directory_diagnostics(cycle, output.getvalue())
            target.require(error.code in (None, 0), 'TARGET_DIRECTORY_PUBLICATION_FAILED')
        except Exception:
            directory_diagnostics(cycle, output.getvalue())
            raise
    try:
        value = json.loads(output.getvalue())
    except Exception:
        directory_diagnostics(cycle, output.getvalue())
        raise
    if not isinstance(value, dict):
        directory_diagnostics(cycle, output.getvalue())
        target.require(False, 'TARGET_DIRECTORY_ACKNOWLEDGEMENT')
    if value.get('result') == 'MAINTENANCE_IN_PROGRESS':
        target.require(value.get('mutations') == 0, 'TARGET_DIRECTORY_SKIP_BINDING')
        return dict(result='SKIPPED_MAINTENANCE', native=value)
    acknowledged = (value.get('result') == 'DIRECTORIES_SYNCED' and isinstance(value.get('gateways'), dict) and
                    set(value['gateways']) == {'nl-amsterdam-1', 'nl-amsterdam-2'})
    if not acknowledged:
        directory_diagnostics(cycle, output.getvalue())
    target.require(acknowledged,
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
        value = (directory(settings, root, cycle=cycle) if args.role == 'directory' else
                 globals()[args.role](settings, root))
        budget.remaining()
        target.require(wrapped.attempts == len(receipts), 'TARGET_PUBLICATION_UNKNOWN_NO_REPLAY')
        target.require(value['result'] == 'SKIPPED_MAINTENANCE' or receipts, 'TARGET_PUBLICATION_NO_NATIVE_COMMAND')
        target.save(cycle / 'native-result.json', dict(intent_sha256=target.digest(target.read(cycle / 'intent.json')),
                    value=value, commands=receipts, pid=os.getpid(), at=time.time()))
    finally:
        subprocess.run = original


if __name__ == '__main__':
    main()
