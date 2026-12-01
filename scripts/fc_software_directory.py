"""Assemble/verify a relocated software candidate; never initialize target data."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fc_payload_dependencies import inspect as dependencies, read_regular, resolve
from verify_runtime_images import verify as images

SCHEMA = 'fc-offline-software-candidate-v1'
INSTALLATION_SCHEMA = 'fc-offline-existing-input-candidate-v1'
LEGACY_SCHEMA = 'fc-offline-legacy-stage-candidate-v1'
LEGACY_INSTALLER = dict(entry='reader/fc_legacy_stage.py', target_package='/opt/fc-legacy-payload',
    target_source='/opt/fc-legacy-source', activation='separate-guarded-arming-required',
    input_schema='fc-existing-application-inputs-v1', qualification='pending-root-legacy-application-and-boot')
INSTALLER = dict(entry='reader/fc_existing_installer.py',target_package='/opt/fc-installed-payload',
    target_source='/opt/fc-installed-source',activation='next-guarded-boot',
    input_schema='fc-existing-application-inputs-v1',qualification='pending-clean-target-install-and-reboot')
APPLICATION = 'dd50f5377727172b6da5cd1bffef43b808ffceb4'
SUPPORT = '621009b8df9baffb81e0d9069cfa52b3781e7dd7bf4e435dd89740e38cae5739'
IMAGES = (
    'sha256:35158514371e2a321643dbfe4b64b9a87a9b85b32228a5184d2c95e3b8ac19e8',
    'sha256:3af9fbf95b36b33f1c0414ac41b84687f502391e311ff0bc35658cbf50da5cb1',
    'sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73',
)
READERS = ('fc_software_directory.py','fc_payload_dependencies.py','package_system_python.py','verify_runtime_images.py')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()+b'\n'


def file_hash(path, deadline):
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    digest = hashlib.sha256()
    with os.fdopen(descriptor,'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 1024**3,
                'PAYLOAD_FILE_TYPE_SIZE_LINKS')
        size = 0
        while chunk := stream.read(1024**2):
            require(time.monotonic() < deadline,'PAYLOAD_READ_DEADLINE')
            digest.update(chunk)
            size += len(chunk)
        after = os.fstat(stream.fileno())
    identity = lambda info: (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_mode)
    require(size == before.st_size and identity(before) == identity(after) == identity(path.lstat()),
            'PAYLOAD_FILE_CHANGED')
    return dict(type='file',size=size,mode=stat.S_IMODE(before.st_mode),sha256=digest.hexdigest())


def inventory(root):
    root = Path(root).resolve(strict=True)
    result = {}
    deadline = time.monotonic()+120
    for path in sorted(root.rglob('*')):
        require(len(result)<20000 and time.monotonic()<deadline,'PAYLOAD_INVENTORY_BOUND')
        relative = path.relative_to(root).as_posix()
        if relative == 'manifest.json':
            continue
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            target = str(path.readlink())
            require(not target.startswith('/') and relative.startswith('rootfs/'),'PAYLOAD_EXTERNAL_LINK')
            resolved = path.resolve(strict=True)
            require(resolved.is_relative_to(root/'rootfs'),'PAYLOAD_LINK_ESCAPE')
            result[relative] = dict(type='link',target=target)
        elif stat.S_ISDIR(info.st_mode):
            require(not info.st_mode & 0o022,'PAYLOAD_WRITABLE_MEMBER')
            result[relative] = dict(type='directory',mode=stat.S_IMODE(info.st_mode))
        else:
            require(not info.st_mode & 0o022,'PAYLOAD_WRITABLE_MEMBER')
            result[relative] = file_hash(path,deadline)
    require(sum(value.get('size',0) for value in result.values())<=768*1024**2,'PAYLOAD_TOTAL_BOUND')
    return result


def verify(root, expected_manifest=None):
    root = Path(root).resolve(strict=True)
    manifest_raw = read_regular(root/'manifest.json',8*1024**2)
    require(expected_manifest is None or hashlib.sha256(manifest_raw).hexdigest()==expected_manifest,
            'PAYLOAD_MANIFEST_HASH')
    manifest = json.loads(manifest_raw)
    legacy = manifest.get('schema') == LEGACY_SCHEMA
    installed = manifest.get('schema') in (INSTALLATION_SCHEMA, LEGACY_SCHEMA)
    require(set(manifest)=={'schema','application','initial','support','members','installable','limitations'} |
            ({'installer'} if installed else set()),
            'PAYLOAD_MANIFEST_SCHEMA')
    require(manifest['schema'] in (SCHEMA,INSTALLATION_SCHEMA,LEGACY_SCHEMA) and manifest['application']==APPLICATION and
            re.fullmatch('[0-9a-f]{40}',manifest['initial']) and manifest['support']==SUPPORT and
            manifest['installable'] is installed,'PAYLOAD_COMPONENT_BINDING')
    if installed:
        require(manifest['installer'] == (LEGACY_INSTALLER if legacy else INSTALLER),'PAYLOAD_INSTALLER_CONTRACT')
    actual = inventory(root)
    require(actual==manifest['members'],'PAYLOAD_MEMBER_CHANGED')
    require(actual['components/support.pyz']['sha256']==SUPPORT,'PAYLOAD_SUPPORT_BINDING')
    for name in READERS + (('fc_existing_installer.py',) if installed else ()) + (('fc_legacy_stage.py',) if legacy else ()):
        require('reader/'+name in actual,'PAYLOAD_READER_MISSING')
    for name in ('application','initial'):
        require('components/'+name+'.tar' in actual,'PAYLOAD_SOURCE_MISSING')
        with tarfile.open(root/'components'/(name+'.tar'),mode='r:') as source:
            require(source.pax_headers.get('comment')==manifest[name],'PAYLOAD_SOURCE_BINDING')
    runtime = dependencies(root/'rootfs')
    require(runtime['native_closed'],'PAYLOAD_NATIVE_CLOSURE')
    image = images(root/'images.tar',list(IMAGES))
    result = dict(schema=manifest['schema'],result='CONTENTS_VERIFIED',installable=installed,files=sum(
        member['type']=='file' for member in actual.values()),bytes=sum(member.get('size',0) for member in actual.values()),
        manifest_sha256=hashlib.sha256(read_regular(root/'manifest.json',8*1024**2)).hexdigest(),
        initial=manifest['initial'],application=APPLICATION,support=SUPPORT,images=image['images'],
        native_objects=len(runtime['elf']),distributions=runtime['distributions'],limitations=manifest['limitations'])
    if installed:
        result['installation_qualified'] = False
    return result


def copy_regular(source, destination, *, delivery_mode=None):
    expected = file_hash(source,time.monotonic()+60)
    destination.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    with source.open('rb') as stream, destination.open('xb') as target:
        shutil.copyfileobj(stream,target,1024**2)
        os.fchmod(target.fileno(),expected['mode'] if delivery_mode is None else delivery_mode)
        target.flush()
        os.fsync(target.fileno())
    delivered = dict(expected,mode=expected['mode'] if delivery_mode is None else delivery_mode)
    require(file_hash(destination,time.monotonic()+60)==delivered and
            file_hash(source,time.monotonic()+60)==expected,'PAYLOAD_COPY_CHANGED')


def relocate_links(root, links):
    for name,target in links.items():
        require(name.startswith('/') and '..' not in PurePosixPath(name).parts,'PAYLOAD_LINK_PATH')
        destination = root/name[1:]
        destination.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
        destination.symlink_to(target)
    for name in links:
        try:
            resolved, chain = resolve(root,name)
        except ValueError as error:
            require(str(error)=='DEPENDENCY_TYPE','PAYLOAD_LINK_RESOLUTION')
            resolved, chain = resolve(root,name,directory=True)
        destination = root/name[1:]
        destination.unlink()
        destination.symlink_to(os.path.relpath(resolved,destination.parent))


def assemble(root, materials, support, repository, initial, addendum, addendum_receipt, addendum_hash, *, installed=False, legacy=False):
    require(not (installed and legacy), 'PAYLOAD_BACKEND_SELECTION')
    require(re.fullmatch('[0-9a-f]{40}',initial),'PAYLOAD_SOURCE_ID')
    require(not root.exists() and not root.is_symlink(),'PAYLOAD_DESTINATION_EXISTS')
    runtime = dependencies(materials/'runtime')
    require(runtime['native_closed'],'PAYLOAD_NATIVE_CLOSURE')
    raw = read_regular(addendum_receipt,65536)
    require(hashlib.sha256(raw).hexdigest()==addendum_hash,'PAYLOAD_ADDENDUM_RECEIPT')
    addition = json.loads(raw)
    require(addition['read_only'] is True and addition['guest_started'] is False and set(addition['files'])=={
        '/usr/lib/x86_64-linux-gnu/libpython3.14.so.1','/etc/python3.14/sitecustomize.py'},'PAYLOAD_ADDENDUM_SCOPE')
    root.mkdir(mode=0o700)
    for directory in sorted((materials/'runtime').rglob('*')):
        name = '/'+directory.relative_to(materials/'runtime').as_posix()
        if stat.S_ISDIR(directory.lstat().st_mode) and name.startswith(('/usr','/opt')):
            (root/'rootfs'/name[1:]).mkdir(mode=0o755,parents=True,exist_ok=True)
    for name, value in runtime['files'].items():
        if name.startswith(('/usr/','/opt/')):
            copy_regular(materials/'runtime'/name[1:],root/'rootfs'/name[1:])
    links = {name:target for name,target in runtime['links'].items()
             if name.startswith(('/usr/','/opt/')) or name in ('/lib','/lib64')}
    for row in addition['files'].values():
        require(row['resolved'] in ('/usr/lib/x86_64-linux-gnu/libpython3.14.so.1.0',
                                    '/etc/python3.14/sitecustomize.py'),'PAYLOAD_ADDENDUM_FILE')
        source = addendum/row['resolved'][1:]
        value = file_hash(source,time.monotonic()+60)
        require(value['sha256']==row['sha256'] and value['size']==row['bytes'] and value['mode']==row['mode'],
                'PAYLOAD_ADDENDUM_CHANGED')
        copy_regular(source,root/'rootfs'/row['resolved'][1:])
        for link in row['links']:
            require(link['path']=='/usr/lib/x86_64-linux-gnu/libpython3.14.so.1' and
                    link['target']=='libpython3.14.so.1.0','PAYLOAD_ADDENDUM_LINK')
            links[link['path']] = link['target']
    relocate_links(root/'rootfs',links)
    copy_regular(materials/'images.tar',root/'images.tar')
    copy_regular(support,root/'components/support.pyz',delivery_mode=0o644)
    with (root/'components/runtime-addendum.json').open('xb') as stream:
        stream.write(encoded(dict(files=addition['files'],source_disks=[item['sha256'] for item in addition['chain']],
                                  receipt_sha256=addendum_hash)))
        stream.flush()
        os.fsync(stream.fileno())
    for name, revision in (('application',APPLICATION),('initial',initial)):
        target = root/'components'/(name+'.tar')
        with target.open('xb') as stream:
            subprocess.run(['git','-C',str(repository),'archive','--format=tar',revision],stdout=stream,check=True,timeout=30)
            stream.flush()
            os.fsync(stream.fileno())
    for name in READERS + (('fc_existing_installer.py',) if installed or legacy else ()) + (('fc_legacy_stage.py',) if legacy else ()):
        committed = subprocess.check_output(['git','-C',str(repository),'show',initial+':scripts/'+name],timeout=10)
        require(committed==read_regular(repository/'scripts'/name),'PAYLOAD_READER_SOURCE_DRIFT')
        copy_regular(repository/'scripts'/name,root/'reader'/name,delivery_mode=0o644)
    if installed:
        (root/'INSTALL.txt').write_text(
            'FC existing-input installation candidate; clean-target qualification is recorded separately.\n'
            'Supported target: Ubuntu26.04.1 amd64, Python3.14.4, systemd/cgroup2, iptables/ip6tables, SSH.\n'
            'Only isolated-synthetic custody is currently admitted. Production ownership transfer is not implemented.\n'
            'Deliver this complete directory at /opt/fc-installed-payload; no origin checkout or download fallback.\n'
            'Existing PG17, support store/key/public/mailbox/gates, aliases, credentials and source pins are mandatory.\n'
            'The external application/configuration/input JSON contracts are private, root-owned mode0600.\n'
            'Do not copy old process authority, boot IDs, capture leases or source filesystem identities.\n'
            'Keep the manifest SHA256 separately and replace HASH/CONFIG/INPUTS with checked target values.\n'
            'P=/opt/fc-installed-payload\n'
            '/usr/bin/python3.14 -I -B "$P/reader/fc_software_directory.py" verify --root "$P" '
            '--expected-manifest HASH --out /private/new-contents.json\n'
            'Run as root for preflight, then with action apply using the same arguments:\n'
            '"$P/rootfs/opt/basic-python/bin/python" -I -B "$P/reader/fc_existing_installer.py" preflight '
            '--package "$P" --manifest-sha256 HASH --configuration CONFIG --inputs INPUTS\n'
            'Apply stages software and arms the next guarded cold boot; it does not initialize data or reboot.\n'
            'After authorized target cold boot, repeat apply: it independently observes the selected operation.\n'
            'Repetition must preserve data/history and complete effects. Unknown or changed staging refuses.\n'
            'No data rollback, prune, key generation or automatic old-runtime restoration is performed.\n'
            'Recipient delivery, production installation, fleet custody and business-state backup are not qualified.\n')
    manifest = dict(schema=SCHEMA,application=APPLICATION,initial=initial,support=SUPPORT,members=inventory(root),
                    installable=False,limitations=['No existing-input installer or complete installed units yet.',
                    'No subscription-feed integration or clean-target application/boot acceptance.',
                    'Ubuntu 26.04.1 amd64 components; external OS prerequisites and target business inputs required.',
                    'Historical lab units and dpkg status excluded, never installed.'])
    if installed:
        manifest.update(schema=INSTALLATION_SCHEMA,installable=True,installer=INSTALLER,limitations=[
            'Executable existing-input candidate; clean-target installation and reboot not yet qualified.',
            'Ubuntu 26.04.1 amd64 Python3.14.4 only; isolated-synthetic custody required.',
            'External existing business/configuration/key inputs mandatory; no data or key initialization.',
            'Undelivered source-witnessed notifications only; recipient delivery is not qualified.'])
    if legacy:
        manifest.update(schema=LEGACY_SCHEMA, installable=True, installer=LEGACY_INSTALLER, limitations=[
            'Dedicated legacy staging only; root application and boot acceptance recorded separately.',
            'Ubuntu 26.04.1 amd64 Python3.14.4 only; host-profile contract unchanged.',
            'Existing accepted history, authority, mappings and remote generation required; never seed data.',
            'Staging does not arm interlock, enable services, stop writers or transfer authority.'])
    with (root/'manifest.json').open('xb') as stream:
        stream.write(encoded(manifest))
        stream.flush()
        os.fsync(stream.fileno())
    for directory in [*sorted((path for path in root.rglob('*') if path.is_dir() and not path.is_symlink()),reverse=True),root]:
        descriptor = os.open(directory,os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    return verify(root)


def main():
    os.umask(0o022)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('assemble','assemble-legacy','verify'))
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--materials',type=Path)
    parser.add_argument('--support',type=Path)
    parser.add_argument('--repository',type=Path)
    parser.add_argument('--initial')
    parser.add_argument('--installed',action='store_true')
    parser.add_argument('--expected-manifest')
    parser.add_argument('--addendum',type=Path)
    parser.add_argument('--addendum-receipt',type=Path)
    parser.add_argument('--addendum-hash')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    require(args.action!='verify' or args.expected_manifest is not None,'PAYLOAD_EXPECTED_MANIFEST_REQUIRED')
    result=verify(args.root,args.expected_manifest) if args.action=='verify' else assemble(
        args.root,args.materials,args.support,args.repository,args.initial,args.addendum,args.addendum_receipt,args.addendum_hash,
        installed=args.installed,legacy=args.action=='assemble-legacy')
    with args.out.open('xb') as stream:
        stream.write(encoded(result))
        stream.flush()
        os.fsync(stream.fileno())
    print('CONTENTS_VERIFIED_INSTALLATION_NOT_QUALIFIED')


if __name__=='__main__':
    main()
