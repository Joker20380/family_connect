"""Pinned mandatory register dispatch; installation does not attest legacy retirement."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from contextlib import ExitStack

from control.capture_receiver import pinned
from scripts.mesh_http_retirement import read, require, sync_directory
from scripts.mesh_whole_state import RECEIVERS


def digest(path):
    return hashlib.sha256(read(path)).hexdigest()


def render(plan):
    return ('''import hashlib, json, os, stat, sys
from pathlib import Path
plan = json.loads(%r)
try:
    assert os.geteuid() == 0
    assert sys.argv[1:] in (['register'], ['run'], ['paid-watch'], ['paid-preflight'])
    roles = ('native', 'paid', 'python')
    if sys.argv[1:] == ['register']:
        roles += ('launcher', 'binding', 'policy')
    for role in roles:
        item = plan[role]
        path = Path(item['path'])
        assert not any(part.is_symlink() for part in (path, *path.parents))
        info = path.stat()
        assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256']
    python = plan['python']['path']
    if sys.argv[1:] == ['register']:
        arguments = [python, '-I', '-B', plan['launcher']['path'], '--binding',
            plan['binding']['path'], '--binding-sha256', plan['binding']['sha256'],
            '--admission-policy', plan['policy']['path'],
            '--admission-policy-sha256', plan['policy']['sha256']]
    else:
        assert not os.environ.get('SSH_CONNECTION')
        arguments = [python, '-I', '-B', plan['native']['path'], *sys.argv[1:]]
    os.execve(python, arguments, dict(os.environ))
except Exception:
    print('MESH_RECEIVER_ENTRYPOINT_REFUSED', file=sys.stderr)
    raise SystemExit(1)
''' % json.dumps(plan, sort_keys=True)).encode()


def install(plan_path, expected):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    require(digest(plan_path) == expected, 'ENTRYPOINT_PLAN_PIN')
    plan = json.loads(read(plan_path))
    require(set(plan) == {'schema', 'operation', 'participant', 'entrypoint', 'native', 'paid',
                         'launcher', 'binding', 'policy', 'python'}, 'ENTRYPOINT_PLAN_FIELDS')
    require(plan['schema'] == 1 and plan['participant'] in RECEIVERS and
            re.fullmatch('[a-zA-Z0-9_-]{1,100}', plan['operation']), 'ENTRYPOINT_PLAN')
    require((plan['native']['sha256'], plan['paid']['sha256']) == RECEIVERS[plan['participant']],
            'INSTALLED_RECEIVER_PINS')
    for role in ('native', 'paid', 'launcher', 'binding', 'policy', 'python'):
        with ExitStack() as stack:
            pinned(stack, plan[role]['path'], plan[role]['sha256'], 32 * 1024 * 1024)
    binding = json.loads(read(plan['binding']['path']))
    policy = json.loads(read(plan['policy']['path']))
    require(binding['kind'] == 'awg-register' and binding['entry_path'] == plan['native']['path'] and
            binding['entry_sha256'] == plan['native']['sha256'] and
            binding['libraries'] == [plan['paid']] and policy['capture_gate'] == binding['capture_gate'],
            'NATIVE_ADMISSION_BINDINGS')
    target = Path(plan['entrypoint'])
    require(str(target) not in [plan[role]['path'] for role in
            ('native', 'paid', 'launcher', 'binding', 'policy', 'python')], 'ENTRYPOINT_OVERLAP')
    rendered = render(plan)
    before = read(target)
    require(before == rendered or hashlib.sha256(before).hexdigest() == plan['native']['sha256'],
            'ENTRYPOINT_PRESTATE')
    if before != rendered:
        temporary = target.with_name(target.name + '.admission-' + plan['operation'])
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
        with os.fdopen(descriptor, 'wb') as output:
            output.write(rendered)
            output.flush()
            os.fsync(output.fileno())
        require(read(target) == before, 'ENTRYPOINT_CHANGED_DURING_INSTALL')
        os.replace(temporary, target)
        sync_directory(target.parent)
    require(read(target) == rendered, 'ENTRYPOINT_READBACK')
    return dict(schema='fc-mesh-receiver-entrypoint-v1', operation=plan['operation'],
                participant=plan['participant'], entrypoint_sha256=hashlib.sha256(rendered).hexdigest(),
                plan_sha256=expected, result='ENTRYPOINT_INSTALLED', activation_permitted=False,
                legacy_workloads='NOT_ATTESTED', ssh_configuration='NOT_ATTESTED',
                alternate_entrypoints='NOT_ATTESTED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(install(args.plan, args.plan_sha256), sort_keys=True))


if __name__ == '__main__':
    main()
