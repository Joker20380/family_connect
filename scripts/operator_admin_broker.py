"""Fixed stdio admin carrier; never forwards credentials or exposes shell RPC."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
import base64
from types import SimpleNamespace

if __package__:
    from . import operator_admin_renewal as core
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import operator_admin_renewal as core


ENDPOINTS = {'RU': '185.251.89.19', 'NL': '185.10.158.212', 'NL2': '185.10.158.196'}


def command(plan, slot, plan_hash, mode):
    entry = plan['nodes'][slot]
    ssh = entry['admin']
    core.require(set(ssh) == {'target', 'identity', 'known_hosts', 'known_hosts_sha256', 'identity_public_sha256', 'port'},
                 'ADMIN_ROUTE_SCHEMA')
    if plan['scope'] == 'FRESH_TEST_ONLY':
        core.require(Path('/.dockerenv').exists() and ssh['target'] == 'root@127.0.0.1'
                     and ssh['port'] == {'RU': 23001, 'NL': 23002, 'NL2': 23003}[slot]
                     and ssh['identity'] == '/work/admin/id_ed25519'
                     and ssh['known_hosts'] == '/work/admin/known_hosts', 'TEST_ADMIN_BOUNDARY')
    else:
        core.require(ssh['target'] == 'root@' + ENDPOINTS[slot] and ssh['port'] == 22, 'ADMIN_ENDPOINT')
        core.require(ssh['identity'] == ('/mnt/data/family-connect-work/mesh-outage-20261204-1913/owner-package-2/administrative-public-key'
                     if slot == 'RU' else '/home/joker/.ssh/id_ed25519')
                     and ssh['known_hosts'] == '/mnt/data/PycharmProjects/family_connect/control_plane/.local/inventory-known_hosts-20261103',
                     'ACCEPTED_ADMIN_CREDENTIAL_SCOPE')
    core.require(core.sha(Path(ssh['known_hosts']).read_bytes()) == ssh['known_hosts_sha256'], 'HOST_PINS_CHANGED')
    public = Path(ssh['identity'])
    if not public.name.endswith('public-key'):
        public = Path(str(public) + '.pub')
    core.require(core.sha(public.read_bytes()) == ssh['identity_public_sha256'], 'ADMIN_IDENTITY_CHANGED')
    remote = [entry['python'], '-E', '-s', '-B', plan['remote_wrapper'], '--plan', plan['remote_plan'],
              '--plan-sha256', plan_hash, '--mode', mode, '--slot', slot]
    core.require(all(isinstance(part, str) and '\n' not in part for part in remote), 'REMOTE_ARGUMENT')
    return ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-p', str(ssh['port']), '-i', ssh['identity'], '-oBatchMode=yes',
            '-oStrictHostKeyChecking=yes', '-oForwardAgent=no', '-oIdentitiesOnly=yes',
            '-oUserKnownHostsFile=' + ssh['known_hosts'], '-oConnectTimeout=10', '-oConnectionAttempts=1',
            '-oServerAliveInterval=10', '-oServerAliveCountMax=2', ssh['target'], shlex.join(remote)]


def environment():
    value = dict(PATH='/usr/bin:/bin', LANG='C.UTF-8')
    if 'SSH_AUTH_SOCK' in os.environ:
        value['SSH_AUTH_SOCK'] = os.environ['SSH_AUTH_SOCK']
    return value


def run_remote(argv, raw, *, timeout=120):
    import resource
    def bounded():
        resource.setrlimit(resource.RLIMIT_FSIZE, (core.LIMIT, core.LIMIT))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryFile() as output:
        result = subprocess.run(argv, input=raw, stdout=output, stderr=subprocess.DEVNULL,
                                env=environment(), timeout=timeout, preexec_fn=bounded, check=False)
        output.seek(0)
        body = output.read(core.LIMIT + 1)
    core.require(result.returncode == 0 and len(body) <= core.LIMIT, 'ADMIN_OUTCOME_UNKNOWN')
    return json.loads(body)


class Broker:
    def __init__(self, plan, plan_hash, journal, *, runner=run_remote, commands=command):
        self.plan, self.plan_hash, self.journal = plan, plan_hash, journal
        self.runner, self.commands = runner, commands
        self.sequence = 0

    def handle(self, frame):
        core.require(set(frame) == {'type', 'sequence', 'body'} and frame['type'] == 'request'
                     and type(frame['sequence']) is int and frame['sequence'] == self.sequence + 1,
                     'BROKER_SEQUENCE')
        self.sequence = frame['sequence']
        request = frame['body']
        slot = request.get('target')
        core.require(slot in ('NL', 'NL2'), 'BROKER_TARGET')
        action = core.validate_request(self.plan, request, slot)
        argv = self.commands(self.plan, slot, self.plan_hash, 'node')
        def dispatch():
            return self.runner(argv, core.canonical(request))
        if action in core.WRITES:
            result = self.journal.effect(slot + '.' + action, request, dispatch)
        else:
            result = dispatch()
        return dict(sequence=self.sequence, request_sha256=core.sha(core.canonical(request)), ok=True, body=result)


def verify_exports(plan, exports, expected):
    from credential_renewal import Validator
    from control.friends.restricted import delegation
    from cryptography import x509
    from scheduled_evaluate import inspect_gateway
    core.require(set(exports) == set(core.SLOTS), 'INDEPENDENT_NODE_SET')
    core.require(expected['operation'] == plan['operation'] and expected['before_crl'] == plan['before_crl'], 'INDEPENDENT_PRESTATE')
    for slot, entry in exports.items():
        core.require(entry['slot'] == slot and entry['source'] == core.SOURCE
                     and entry['operation'] == plan['operation'] and abs(time.time() - entry['utc']) < 120,
                     'INDEPENDENT_EXPORT_BINDING')
        core.verify_terminal(entry['state'], plan['operation'])
    ru = exports['RU']
    core.require(ru['transaction']['state'] == 'COMMITTED' and ru['transaction']['commit_decided'] is True
                 and ru['transaction']['operation_id'] == plan['operation'], 'INDEPENDENT_TRANSACTION')
    node = SimpleNamespace(validator=Validator(base64.b64decode(ru['anchor'], validate=True), delegation, all_activated=True))
    authority = ru['authority']
    snapshot = dict(schema=1, authority=authority['authority'], crl=authority['crl'],
                    certificate=exports['NL']['snapshot']['profile']['certificate'], grants=authority['grants'])
    core.require(core.sha(core.canonical(snapshot)) == expected['after_sha256'], 'INDEPENDENT_RU_SNAPSHOT')
    results = {}
    for slot in ('NL', 'NL2'):
        remote = exports[slot]['snapshot']
        manifest = authority['authority' if slot == 'NL' else 'secondary_authority']
        result, raw, trust = inspect_gateway(node, remote, authority, manifest, ru['gateway_ids'][slot], int(time.time()))
        crl = x509.load_pem_x509_crl(remote['profile']['revocations'].encode())
        sequence = crl.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
        core.require(sequence == expected['before_crl'] + 1 and remote['profile']['minimum_crl'] == sequence
                     and result['result'] == 'NOOP', 'INDEPENDENT_NEW_MATERIALS')
        core.require(raw == base64.b64decode(ru['directories'][slot], validate=True), 'INDEPENDENT_DIRECTORY')
        results[slot] = dict(crl=sequence, directory_sha256=core.sha(raw), headroom=result['headroom'])
    core.require(core.sha(exports['NL']['snapshot']['profile']['certificate'].encode()) != expected['previous_leaf_sha256'],
                 'INDEPENDENT_LEAF_UNCHANGED')
    return dict(verified=True, operation=plan['operation'], nodes=results,
                exports_sha256=core.sha(core.canonical(exports)), utc=int(time.time()))


def verifier_imports(plan):
    runtime = Path(plan['verification_runtime'])
    for name, expected in plan['runtime_files'].items():
        core.require(core.sha((runtime / name).read_bytes()) == expected, 'VERIFIER_RUNTIME_PIN')
    archive = Path(plan['verification_api'])
    core.require(core.sha(archive.read_bytes()) == plan['api_sha256'], 'VERIFIER_API_PIN')
    dependencies = Path(plan['verification_dependencies'])
    manifest_path = Path(plan['verification_dependency_manifest'])
    core.require(core.sha(manifest_path.read_bytes()) == plan['verification_dependency_manifest_sha256'], 'VERIFIER_DEPENDENCIES')
    for relative, expected in json.loads(manifest_path.read_bytes()).items():
        core.require(core.sha((dependencies / relative).read_bytes()) == expected, 'VERIFIER_DEPENDENCY_CHANGED')
    sys.path[:0] = [str(archive), str(runtime), str(dependencies / 'python')]
    import credential_renewal
    import control.friends.restricted
    core.require(Path(credential_renewal.__file__).resolve().parent == runtime.resolve()
                 and control.friends.restricted.__file__.startswith(str(archive) + '/'), 'VERIFIER_IMPORT_ORIGIN')


def independent_readback(plan, plan_hash, journal, expected):
    exports = {slot: run_remote(command(plan, slot, plan_hash, 'readback'), b'') for slot in ('NL', 'NL2', 'RU')}
    core.durable(journal.path / 'independent-exports.json', exports)
    verifier_imports(plan)
    result = verify_exports(plan, exports, expected)
    core.durable(journal.path / 'independent-acceptance.json', result)
    return result


def run(plan, plan_hash, root):
    journal = core.Journal(root, plan['operation'], plan_hash)
    journal.clear()
    core.require(not (journal.path / 'ru-launch-intent.json').exists(), 'OPERATOR_OPERATION_CONSUMED')
    broker = Broker(plan, plan_hash, journal)
    argv = command(plan, 'RU', plan_hash, 'ru')
    core.durable(journal.path / 'ru-launch-intent.json', dict(operation=plan['operation'],
        plan_sha256=plan_hash, argv_sha256=core.sha(core.canonical(argv))))
    with (journal.path / 'ru-stderr.private.log').open('xb') as errors:
        os.chmod(errors.name, 0o600)
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=errors, env=environment(), bufsize=0)
        terminal = None
        try:
            while True:
                frame = core.frame_read(process.stdout, 120)
                if frame.get('type') == 'terminal':
                    terminal = frame['body']
                    break
                if frame.get('type') == 'checkpoint':
                    body = frame['body']
                    core.require(set(frame) == {'type', 'sequence', 'body'} and frame['sequence'] == broker.sequence + 1
                                 and set(body) == {'operation', 'key', 'payload_sha256'}
                                 and body['operation'] == plan['operation'], 'CHECKPOINT_BINDING')
                    journal.clear()
                    broker.sequence = frame['sequence']
                    core.durable(journal.path / ('checkpoint-' + str(broker.sequence) + '.json'), body)
                    reply = dict(ok=True, sequence=broker.sequence, request_sha256=core.sha(core.canonical(body)))
                elif frame.get('type') == 'verify':
                    core.require(set(frame) == {'type', 'sequence', 'body'} and frame['sequence'] == broker.sequence + 1,
                                 'VERIFICATION_SEQUENCE')
                    broker.sequence = frame['sequence']
                    core.durable(journal.path / 'verification-request.json', frame['body'])
                    result = independent_readback(plan, plan_hash, journal, frame['body'])
                    reply = dict(result, ok=True, sequence=frame['sequence'], request_sha256=core.sha(core.canonical(frame['body'])))
                else:
                    reply = broker.handle(frame)
                process.stdin.write(core.canonical(reply) + b'\n')
                process.stdin.flush()
            process.stdin.close()
            code = process.wait(timeout=20)
            core.require(code == 0 and terminal.get('result') == 'COMMITTED', 'RU_TERMINAL_UNKNOWN')
            core.durable(journal.path / 'ru-launch.terminal.json', dict(outcome='APPLIED', body=terminal,
                         independent_acceptance='REQUIRED'))
            return terminal
        except BaseException:
            journal.unknown('BROKER_OR_RU_OUTCOME_UNKNOWN')
            process.stdin.close()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
            raise


def main():
    os.umask(0o077)
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--mode', choices=('commands', 'execute-reviewed', 'readback'), required=True)
    args = parser.parse_args()
    plan = core.load_plan(args.plan, args.plan_sha256, read_only=args.mode == 'readback')
    core.require(core.sha(Path(__file__).with_name('operator_admin_renewal.py').read_bytes()) == plan['wrapper_sha256'],
                 'WRAPPER_SOURCE_CHANGED')
    core.require(core.sha(Path(__file__).read_bytes()) == plan['broker_sha256'], 'BROKER_SOURCE_CHANGED')
    if args.mode == 'commands':
        print(json.dumps({slot: command(plan, slot, args.plan_sha256, 'readback') for slot in core.SLOTS}, sort_keys=True))
    elif args.mode == 'readback':
        root = core.folder(args.evidence)
        result = {slot: run_remote(command(plan, slot, args.plan_sha256, 'readback'), b'') for slot in core.SLOTS}
        core.durable(root / 'independent-states.json', result)
        print(json.dumps(dict(result='READBACK_SAVED', acceptance='NOT_INFERRED')))
    else:
        print(json.dumps(run(plan, args.plan_sha256, args.evidence), sort_keys=True))


if __name__ == '__main__':
    main()
