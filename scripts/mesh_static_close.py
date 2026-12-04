"""Finite canonical RU dispatch closure; does not retire already-loaded Python or remote work."""
import argparse
import fcntl
import io
import json
import os
from pathlib import Path
import re
import stat
import time
import zipfile

from scripts.mesh_http_retirement import Budget, digest, read, require, save, sync_directory

BASE = Path('/opt/apps/family_connect')
SOURCES = {
    'private-ha02-receiver-0d181404201b8d27/activation/friends-http.pyz':
        '58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627',
    'private-paid-transport-v2/paid-reconcile.pyz':
        'ff4601aa3bb0990b4f8566aadde1fd6b12120bffbd912b4b901e2d77a114d6aa',
    'friends-access/sync-clock-skew-20261005.pyz':
        '9faaa1c27f534e71774f5b4f34872e87747f391409c4958562694f07f86d64d1',
    'friends-access/chat-sync.py':
        '74234eb8ef84e6d0a140a1da4f20f968c50f863ac815680b874e3799b65ad294',
    'friends-access/friends-http.pyz':
        'ef9f2faf31ab66e119eb44f95f30aab94b9b6d3da11e36958b4689316e996291',
    'friends-access/access-api.py':
        '16e557b1ceb4099897558ade00b53b265566e34e76ab88d4a673af444ab1795a',
}


def closed_bytes(name, operation, manifest):
    body = ('import sys\nOWNER = ' + repr((operation, manifest)) +
            '\nprint("MESH_OLD_OWNER_CLOSED", file=sys.stderr)\nraise SystemExit(75)\n').encode()
    if name.endswith('.py'):
        return body
    require(name.endswith('.pyz'), 'STATIC_FORMAT')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        member = zipfile.ZipInfo('__main__.py', (1980, 1, 1, 0, 0, 0))
        member.create_system = 3
        member.external_attr = 0o100644 << 16
        archive.writestr(member, body)
    return output.getvalue()


def load_plan(path, expected):
    require(os.geteuid() == 0, 'ROOT_REQUIRED')
    raw = read(path)
    require(digest(raw) == expected, 'STATIC_PLAN_PIN')
    plan = json.loads(raw)
    require(set(plan) == {'schema', 'operation', 'participant', 'manifest_sha256', 'source_sha256',
                         'expires_at', 'files', 'http_retirement'}, 'STATIC_PLAN_FIELDS')
    require(plan['schema'] == 'fc-mesh-static-close-plan-v1' and plan['participant'] == 'RU' and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and
            re.fullmatch('[a-f0-9]{64}', plan['manifest_sha256']) and
            plan['source_sha256'] == digest(Path(__file__).read_bytes()), 'STATIC_SCOPE_SOURCE')
    require(type(plan['expires_at']) is int and 0 < plan['expires_at'] - time.time() <= 600,
            'STATIC_ABSOLUTE_DEADLINE')
    require(set(plan['http_retirement']) == {'root', 'plan_sha256', 'source_sha256'} and
            Path(plan['http_retirement']['root']).is_absolute() and
            all(re.fullmatch('[a-f0-9]{64}', plan['http_retirement'][key]) for key in
                ('plan_sha256', 'source_sha256')), 'STATIC_HTTP_DEPENDENCY')
    require(set(plan['files']) == set(SOURCES), 'EXACT_STATIC_COHORT')
    for name, binding in plan['files'].items():
        require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'} and
                binding['path'] == str(BASE / name) and binding['sha256'] == SOURCES[name] and
                binding['uid'] == 0 and type(binding['gid']) is int and binding['gid'] >= 0 and
                type(binding['mode']) is int and 0 < binding['mode'] <= 0o777 and
                not binding['mode'] & 0o022, 'EXACT_INSTALLED_STATIC_BINDING')
    return plan


def file_read(binding):
    raw = read(binding['path'])
    info = Path(binding['path']).stat(follow_symlinks=False)
    require((info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) ==
            (binding['uid'], binding['gid'], binding['mode']), 'STATIC_METADATA_CHANGED')
    return raw


def store_bytes(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    sync_directory(path.parent)


def prepare(root, path, expected):
    plan = load_plan(path, expected)
    budget = Budget(plan['expires_at'])
    require(root.is_absolute() and root.resolve() == root and
            not any(value.is_symlink() for value in (root, *root.parents)) and
            BASE not in root.parents, 'PRIVATE_STATIC_OPERATION_ROOT')
    if not root.exists():
        originals = {}
        for name, binding in plan['files'].items():
            originals[name] = file_read(binding)
            require(digest(originals[name]) == binding['sha256'], 'STATIC_PRESTATE')
            budget.remaining()
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
        store_bytes(root/'plan.json', read(path))
        (root/'originals').mkdir(mode=0o700)
        for name, raw in originals.items():
            store_bytes(root/'originals'/digest(name.encode()), raw)
        store_bytes(root/'controller.lock', b'lock\n')
        save(root/'prepared.json', dict(plan_sha256=expected, observed_at=time.time()))
    require(digest(read(root/'plan.json')) == expected and (root/'prepared.json').is_file(),
            'STATIC_PREPARE_INCOMPLETE_OR_FOREIGN')
    require(json.loads(read(root/'prepared.json'))['plan_sha256'] == expected, 'STATIC_PREPARE_OWNER')
    for name, binding in plan['files'].items():
        require(digest(read(root/'originals'/digest(name.encode()))) == binding['sha256'], 'STATIC_ORIGINAL_CHANGED')
    budget.remaining()
    return dict(result='STATIC_PREPARED', operation=plan['operation'], activation_permitted=False)


def original_read(root, expected, archive):
    plan = load_plan(root/'plan.json', expected)
    name = 'private-ha02-receiver-0d181404201b8d27/activation/friends-http.pyz'
    require(archive == str(BASE/name) and json.loads(read(root/'close-intent.json')) ==
            dict(plan_sha256=expected), 'STATIC_HTTP_ARCHIVE_SCOPE')
    current = file_read(plan['files'][name])
    original = read(root/'originals'/digest(name.encode()))
    require(digest(original) == SOURCES[name] and
            current in (original, closed_bytes(name, plan['operation'], plan['manifest_sha256'])),
            'STATIC_HTTP_ORIGINAL_OR_CLOSED_REQUIRED')
    return original


def http_readback(root, expected, plan):
    from scripts.mesh_http_proof import attest
    binding = plan['http_retirement']
    return attest(Path(binding['root']), binding['plan_sha256'], plan['operation'],
                  plan['manifest_sha256'], plan['expires_at'], binding['source_sha256'],
                  static_close=(root, expected))


def observe(root, expected):
    plan = load_plan(root/'plan.json', expected)
    budget = Budget(plan['expires_at'])
    require(json.loads(read(root/'close-intent.json')) == dict(plan_sha256=expected), 'STATIC_CLOSE_INTENT')
    files = {}
    for name, binding in plan['files'].items():
        require(digest(read(root/'originals'/digest(name.encode()))) == binding['sha256'], 'STATIC_ORIGINAL_CHANGED')
        raw = file_read(binding)
        require(raw == closed_bytes(name, plan['operation'], plan['manifest_sha256']), 'STATIC_FENCE_LOST')
        files[name] = digest(raw)
        budget.remaining()
    http = http_readback(root, expected, plan)
    budget.remaining()
    return dict(schema='fc-mesh-static-close-v1', result='STATIC_ADMISSION_CLOSED', participant='RU',
                operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
                source_sha256=plan['source_sha256'], plan_sha256=expected, files=files,
                expires_at=plan['expires_at'], observed_at=time.time(), activation_permitted=False,
                loaded_workloads='NOT_ATTESTED', downstream_effects='NOT_ATTESTED',
                units_and_alternate_paths='NOT_ATTESTED', http_terminal_sha256=http['terminal_sha256'])


def close(root, expected):
    plan = load_plan(root/'plan.json', expected)
    budget = Budget(plan['expires_at'])
    prepare(root, root/'plan.json', expected)
    descriptor = os.open(root/'controller.lock', os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        terminal = root/'closed.json'
        if terminal.exists():
            current, original = observe(root, expected), json.loads(read(terminal))
            require({key: value for key, value in current.items() if key != 'observed_at'} ==
                    {key: value for key, value in original.items() if key != 'observed_at'}, 'STATIC_TERMINAL_BINDING')
            budget.remaining()
            return original
        intent = root/'close-intent.json'
        if not intent.exists():
            save(intent, dict(plan_sha256=expected))
        require(json.loads(read(intent)) == dict(plan_sha256=expected), 'STATIC_CLOSE_OWNER')
        http_readback(root, expected, plan)
        budget.remaining()
        for name, binding in plan['files'].items():
            budget.remaining()
            target = Path(binding['path'])
            before, closed = file_read(binding), closed_bytes(name, plan['operation'], plan['manifest_sha256'])
            if before == closed:
                continue
            require(digest(before) == binding['sha256'], 'STATIC_SOURCE_CHANGED')
            temporary = target.with_name(target.name+'.closed-'+plan['operation'])
            if not temporary.exists():
                store_bytes(temporary, closed)
            require(read(temporary) == closed, 'STATIC_TEMPORARY_CHANGED')
            os.chown(temporary, binding['uid'], binding['gid'])
            os.chmod(temporary, binding['mode'])
            require(file_read(binding) == before, 'STATIC_REPLACE_RACE')
            budget.remaining()
            os.replace(temporary, target)
            sync_directory(target.parent)
        result = observe(root, expected)
        budget.remaining()
        save(terminal, result)
        budget.remaining()
        return result
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'close', 'observe'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--plan-sha256', required=True)
    args = parser.parse_args()
    result = prepare(args.root, args.plan, args.plan_sha256) if args.action == 'prepare' else (
        close(args.root, args.plan_sha256) if args.action == 'close' else observe(args.root, args.plan_sha256))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
