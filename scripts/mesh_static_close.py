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
LEGACY_PAID = 'private-paid-transport-v2/paid-reconcile.pyz'
LEGACY_METADATA = dict(uid=1000, gid=1000, mode=0o664)
CLOSED_METADATA = dict(uid=0, gid=0, mode=0o600)
ALTERNATE_SOURCES = {
    'friends-access/http-aki-20261009.pyz':
        '9f39474e9469aa2eed3666276826eae0cf6665c3de91df3c8b69ee8720b33503',
    'friends-access/http-beta62-window.pyz':
        '098889496b9327a18c6ef08bba57ff73e81a9eae170a5d2d5030301cbaa544e1',
    'friends-access/http-clock-skew-20261005.pyz':
        '43b9978317dd39e93f369f9b691627287464cb4f942a1aa759e62262cb4b5dc0',
    'friends-access/http-publisher-research74-20261010.pyz':
        '12ca0c72a89ff20c1b3c70a1182a2d5d98d4d78d25e7a079bb4d75bdf34060ed',
    'friends-access/private-beta-e986f98e70ff7f1abc2678566dd360bb6555583f2e1744ea985c63699bcb3ef7.pyz':
        'e986f98e70ff7f1abc2678566dd360bb6555583f2e1744ea985c63699bcb3ef7',
    'friends-access/support-21d64558e542ff6ad80fb9b13799fbcb333167ffb5a79ec841e7c94dc65d71fa.pyz':
        '21d64558e542ff6ad80fb9b13799fbcb333167ffb5a79ec841e7c94dc65d71fa',
    'friends-access/support-delivery-5e0008c.pyz':
        'ef9f2faf31ab66e119eb44f95f30aab94b9b6d3da11e36958b4689316e996291',
    'private-paid-transport-v2/friends-http.pyz':
        '4e2df679761ba9e7af74128984ef2e19e8e7b228f1cc85b36d50be2b0bc24ce8',
    'private-paid-transport-v2/paid-operator.pyz':
        '19efd0b46fb145dcef06a9a092ee0d8ee4d062d09d99b1b0e0065425be02d90f',
}


def legacy_metadata(name):
    if name in (LEGACY_PAID, 'private-paid-transport-v2/paid-operator.pyz'):
        return LEGACY_METADATA
    if name == 'private-paid-transport-v2/friends-http.pyz':
        return dict(uid=0, gid=0, mode=0o664)
    return None


def metadata(info):
    return dict(uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode))


def secure_metadata(value):
    return (set(value) == {'uid', 'gid', 'mode'} and
            all(type(item) is int for item in value.values()) and value['uid'] == 0 and
            value['gid'] >= 0 and 0 < value['mode'] <= 0o777 and not value['mode'] & 0o022)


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
    version_three = plan.get('schema') == 'fc-mesh-static-close-plan-v3'
    version_two = plan.get('schema') == 'fc-mesh-static-close-plan-v2' or version_three
    sources = SOURCES | ALTERNATE_SOURCES if version_three else SOURCES
    require(set(plan) == {'schema', 'operation', 'participant', 'manifest_sha256', 'source_sha256',
                         'expires_at', 'files', 'http_retirement'} | ({'parents'} if version_two else set()),
            'STATIC_PLAN_FIELDS')
    require(plan['schema'] in ('fc-mesh-static-close-plan-v1', 'fc-mesh-static-close-plan-v2',
                              'fc-mesh-static-close-plan-v3') and plan['participant'] == 'RU' and
            re.fullmatch('[a-z0-9-]{8,100}', plan['operation']) and
            re.fullmatch('[a-f0-9]{64}', plan['manifest_sha256']) and
            plan['source_sha256'] == digest(Path(__file__).read_bytes()), 'STATIC_SCOPE_SOURCE')
    require(type(plan['expires_at']) is int and 0 < plan['expires_at'] - time.time() <= 600,
            'STATIC_ABSOLUTE_DEADLINE')
    require(set(plan['http_retirement']) == {'root', 'plan_sha256', 'source_sha256'} and
            Path(plan['http_retirement']['root']).is_absolute() and
            all(re.fullmatch('[a-f0-9]{64}', plan['http_retirement'][key]) for key in
                ('plan_sha256', 'source_sha256')), 'STATIC_HTTP_DEPENDENCY')
    require(set(plan['files']) == set(sources), 'EXACT_STATIC_COHORT')
    for name, binding in plan['files'].items():
        if version_two:
            require(set(binding) == {'path', 'sha256', 'before', 'after'} and
                    binding['path'] == str(BASE/name) and binding['sha256'] == sources[name],
                    'EXACT_INSTALLED_STATIC_BINDING')
            if legacy_metadata(name) is not None:
                require(binding['before'] == legacy_metadata(name) and binding['after'] == CLOSED_METADATA,
                        'EXACT_LEGACY_METADATA_TRANSITION')
            else:
                require(secure_metadata(binding['before']) and binding['after'] == binding['before'],
                        'STATIC_METADATA_TRANSITION_SCOPE')
            continue
        require(set(binding) == {'path', 'sha256', 'uid', 'gid', 'mode'} and
                binding['path'] == str(BASE / name) and binding['sha256'] == SOURCES[name] and
                binding['uid'] == 0 and type(binding['gid']) is int and binding['gid'] >= 0 and
                type(binding['mode']) is int and 0 < binding['mode'] <= 0o777 and
                not binding['mode'] & 0o022, 'EXACT_INSTALLED_STATIC_BINDING')
    if version_two:
        parents = {str(parent) for name in sources for parent in (BASE/name).parents}
        require(set(plan['parents']) == parents, 'STATIC_PARENT_COHORT')
        for name, binding in plan['parents'].items():
            require(set(binding) == {'before', 'after', 'device', 'inode'} and
                    type(binding['device']) is int and type(binding['inode']) is int and
                    binding['inode'] > 0 and binding['device'] >= 0, 'STATIC_PARENT_FIELDS')
            if name == str(BASE):
                require(binding['before'] == dict(uid=1000, gid=1000, mode=0o775) and
                        binding['after'] == dict(uid=0, gid=1000, mode=0o755), 'STATIC_PARENT_TRANSITION')
            else:
                require(secure_metadata(binding['before']) and binding['before'] == binding['after'],
                        'STATIC_PARENT_UNSAFE')
    return plan


def file_read(binding, final=False):
    if 'before' in binding:
        path = Path(binding['path'])
        require(not any(item.is_symlink() for item in (path, *path.parents)), 'UNSAFE_PATH')
        name = path.relative_to(BASE).as_posix() if BASE in path.parents else None
        before_metadata = legacy_metadata(name)
        if not final and before_metadata is not None and metadata(path.lstat()) == before_metadata:
            sources = SOURCES | ALTERNATE_SOURCES
            require(name in sources and binding['before'] == before_metadata and
                    binding['after'] == CLOSED_METADATA and binding['sha256'] == sources[name],
                    'LEGACY_STATIC_SCOPE')
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            with os.fdopen(descriptor, 'rb') as stream:
                before = os.fstat(stream.fileno())
                require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                        before.st_size <= 2 * 1024 * 1024 and metadata(before) == before_metadata,
                        'LEGACY_STATIC_METADATA')
                raw = stream.read(2 * 1024 * 1024 + 1)
                after = os.fstat(stream.fileno())
                identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
                                          value.st_ctime_ns, value.st_uid, value.st_gid, value.st_mode,
                                          value.st_nlink)
                require(identity(before) == identity(after) == identity(path.lstat()) and
                        digest(raw) == sources[name],
                        'LEGACY_STATIC_CHANGED')
            return raw
        raw = read(path)
        require(metadata(path.lstat()) == binding['after'], 'STATIC_METADATA_CHANGED')
        return raw
    raw = read(binding['path'])
    info = Path(binding['path']).stat(follow_symlinks=False)
    require((info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) ==
            (binding['uid'], binding['gid'], binding['mode']), 'STATIC_METADATA_CHANGED')
    return raw


def check_parents(plan, final=False):
    for name, binding in plan.get('parents', {}).items():
        path = Path(name)
        require(not any(item.is_symlink() for item in (path, *path.parents)), 'UNSAFE_PATH')
        info = path.lstat()
        require(stat.S_ISDIR(info.st_mode) and (info.st_dev, info.st_ino) ==
                (binding['device'], binding['inode']), 'STATIC_PARENT_REPLACED')
        permitted = [binding['after']]
        if not final:
            permitted.append(binding['before'])
            if name == str(BASE):
                permitted.append(dict(binding['after'], mode=binding['before']['mode']))
        require(metadata(info) in permitted, 'STATIC_PARENT_METADATA_CHANGED')


def fence_parents(root, expected, plan, budget):
    if 'parents' not in plan:
        return
    check_parents(plan)
    path = root/'parent-intent.json'
    intent = dict(plan_sha256=expected, parents=plan['parents'])
    if not path.exists():
        save(path, intent)
    require(json.loads(read(path)) == intent, 'STATIC_PARENT_INTENT')
    binding = plan['parents'][str(BASE)]
    descriptor = os.open(BASE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(descriptor)
        require((info.st_dev, info.st_ino) == (binding['device'], binding['inode']), 'STATIC_PARENT_REPLACED')
        if metadata(info) != binding['after']:
            budget.remaining()
            os.fchown(descriptor, binding['after']['uid'], binding['after']['gid'])
            os.fsync(descriptor)
            os.fchmod(descriptor, binding['after']['mode'])
            os.fsync(descriptor)
    finally:
        os.close(descriptor)
    check_parents(plan, final=True)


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
        check_parents(plan)
        originals = {}
        for name, binding in plan['files'].items():
            if 'before' in binding:
                require(metadata(Path(binding['path']).lstat()) == binding['before'], 'STATIC_PRESTATE_METADATA')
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
    check_parents(plan, final=True)
    files = {}
    for name, binding in plan['files'].items():
        require(digest(read(root/'originals'/digest(name.encode()))) == binding['sha256'], 'STATIC_ORIGINAL_CHANGED')
        raw = file_read(binding, final=True)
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
        fence_parents(root, expected, plan, budget)
        for name, binding in plan['files'].items():
            budget.remaining()
            target = Path(binding['path'])
            before, closed = file_read(binding), closed_bytes(name, plan['operation'], plan['manifest_sha256'])
            if before == closed:
                continue
            require(digest(before) == binding['sha256'], 'STATIC_SOURCE_CHANGED')
            if 'before' in binding:
                require(metadata(target.lstat()) == binding['before'], 'STATIC_PRESTATE_METADATA')
            temporary = target.with_name(target.name+'.closed-'+plan['operation'])
            if not temporary.exists():
                store_bytes(temporary, closed)
            require(read(temporary) == closed, 'STATIC_TEMPORARY_CHANGED')
            target_metadata = binding.get('after', binding)
            os.chown(temporary, target_metadata['uid'], target_metadata['gid'])
            os.chmod(temporary, target_metadata['mode'])
            temporary_descriptor = os.open(temporary, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                os.fsync(temporary_descriptor)
            finally:
                os.close(temporary_descriptor)
            check_parents(plan, final=True)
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
