"""Install the one pinned mailbox dispatcher; not a retirement or loaded-session proof."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re

from control import capture_mailbox
from control.capture_receiver import pinned
from scripts.mesh_http_retirement import digest, read, require, sync_directory


def render(plan):
    return ('''import hashlib, json, os, stat, sys
from pathlib import Path
plan = json.loads(%r)
try:
    assert os.geteuid() == 0 and sys.argv[1:] == []
    assert os.environ.get('SSH_ORIGINAL_COMMAND') == 'chat-sync'
    for role in ('python', 'launcher', 'binding', 'policy'):
        item = plan[role]
        path = Path(item['path'])
        assert not any(part.is_symlink() for part in (path, *path.parents))
        info = path.stat()
        assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
        assert not info.st_mode & 0o7022 and 0 < info.st_size <= 32 * 1024 * 1024
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256']
    python = plan['python']['path']
    os.execve(python, [python, '-I', '-B', plan['launcher']['path'], '--binding',
        plan['binding']['path'], '--binding-sha256', plan['binding']['sha256'],
        '--admission-policy', plan['policy']['path'], '--admission-policy-sha256',
        plan['policy']['sha256']], dict(os.environ))
except Exception:
    print('MESH_MAILBOX_ENTRYPOINT_REFUSED', file=sys.stderr)
    raise SystemExit(1)
''' % json.dumps(plan, sort_keys=True)).encode()


def validate(plan):
    require(set(plan) == {'schema', 'operation', 'participant', 'entrypoint', 'native',
                         'launcher', 'binding', 'policy', 'python'}, 'MAILBOX_PLAN_FIELDS')
    require(plan['schema'] == 'fc-mesh-mailbox-entrypoint-v1' and plan['participant'] == 'NL1' and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and
            plan['entrypoint'] == str(capture_mailbox.ROOT / 'accept_membership.py'), 'MAILBOX_SCOPE')
    require(plan['native']['sha256'] == capture_mailbox.NATIVE, 'INSTALLED_MAILBOX_PIN')
    paths = [plan[role]['path'] for role in ('native', 'launcher', 'binding', 'policy', 'python')]
    require(len(paths) == len(set(paths)) and plan['entrypoint'] not in paths, 'MAILBOX_OVERLAP')
    for role in ('native', 'launcher', 'binding', 'policy', 'python'):
        require(set(plan[role]) == {'path', 'sha256'}, 'MAILBOX_ROLE_FIELDS')
        with ExitStack() as stack:
            pinned(stack, plan[role]['path'], plan[role]['sha256'], 32 * 1024 * 1024)
    binding = json.loads(read(plan['binding']['path']))
    require(set(binding) == {'schema', 'capture_gate', 'native', 'imports', 'python'} and
            binding['schema'] == 'fc-mesh-mailbox-binding-v1' and binding['native'] == plan['native'] and
            binding['python'] == plan['python'] and binding['imports'] ==
            [dict(path=str(capture_mailbox.ROOT / 'app' / name), sha256=checksum)
             for name, checksum in capture_mailbox.IMPORTS], 'MAILBOX_IMPORT_CONTRACT')
    for item in binding['imports']:
        with ExitStack() as stack:
            pinned(stack, item['path'], item['sha256'], 65536)
    policy = json.loads(read(plan['policy']['path']))
    require(set(policy) == {'schema', 'generation', 'capture_gate'} and policy['schema'] == 1 and
            re.fullmatch('[a-zA-Z0-9_-]{1,80}', policy['generation']) and
            policy['capture_gate'] == binding['capture_gate'], 'MAILBOX_ADMISSION_POLICY')
    return binding, policy


def install(path, expected):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    raw = read(path)
    require(digest(raw) == expected, 'MAILBOX_PLAN_PIN')
    plan = json.loads(raw)
    validate(plan)
    target = Path(plan['entrypoint'])
    before, rendered = read(target), render(plan)
    require(before == rendered or digest(before) == capture_mailbox.NATIVE, 'MAILBOX_PRESTATE')
    if before != rendered:
        temporary = target.with_name(target.name + '.admission-' + plan['operation'])
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
        with os.fdopen(descriptor, 'wb') as output:
            output.write(rendered)
            output.flush()
            os.fsync(output.fileno())
        require(read(target) == before, 'MAILBOX_INSTALL_RACE')
        os.replace(temporary, target)
        sync_directory(target.parent)
    require(read(target) == rendered, 'MAILBOX_DISPATCH_READBACK')
    return dict(schema='fc-mesh-mailbox-entrypoint-installed-v1', operation=plan['operation'],
                plan_sha256=expected, entrypoint_sha256=digest(rendered), result='ENTRYPOINT_INSTALLED',
                legacy_workloads='NOT_ATTESTED', alternate_entrypoints='NOT_ATTESTED',
                loaded_ssh_commands='NOT_ATTESTED', activation_permitted=False)


def admission_read(plan):
    raw = read(plan['entrypoint_plan']['path'])
    require(digest(raw) == plan['entrypoint_plan']['sha256'], 'MAILBOX_ENTRYPOINT_PLAN_PIN')
    entry = json.loads(raw)
    _, policy = validate(entry)
    require(entry['operation'] == plan['operation'] and plan['participant'] == 'NL1',
            'MAILBOX_OPERATION_BINDING')
    require(read(entry['entrypoint']) == render(entry), 'MAILBOX_CANONICAL_DISPATCH_CHANGED')
    path = Path(policy['capture_gate']) / 'receiver-closed.json'
    closed_raw = read(path)
    require(json.loads(closed_raw) == dict(schema=1, generation=policy['generation'],
            operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
            policy_sha256=entry['policy']['sha256']), 'MAILBOX_DURABLE_CLOSE_BINDING')
    return dict(entrypoint_sha256=digest(read(entry['entrypoint'])), closed_sha256=digest(closed_raw),
                closed_path=str(path), generation=policy['generation'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(install(args.plan, args.plan_sha256), sort_keys=True))


if __name__ == '__main__':
    main()
