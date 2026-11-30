"""Offline existing-input software staging; activation uses the unchanged cold-boot coordinator."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from fc_software_directory import verify

SOURCE = Path('/opt/fc-installed-source')
PACKAGE = Path('/opt/fc-installed-payload')


def require(value, reason):
    if not value:
        raise ValueError(reason)


def source_tree(capsule, destination, revision):
    with tarfile.open(capsule,mode='r:') as archive:
        require(archive.pax_headers.get('comment') == revision,'INSTALLER_SOURCE_CAPSULE')
        selected = []
        for member in archive:
            name = PurePosixPath(member.name)
            require(not name.is_absolute() and '..' not in name.parts,'INSTALLER_CAPSULE_PATH')
            if not name.parts or name.parts[0] not in ('control','scripts','provisioning','messenger'):
                continue
            require(member.isdir() or member.isfile(),'INSTALLER_CAPSULE_TYPE')
            require(not member.mode & 0o002 and not member.mode & 0o7000,'INSTALLER_CAPSULE_MODE')
            member.mode &= ~0o022
            selected.append(member)
        require(selected and sum(member.size for member in selected) <= 64*1024**2,'INSTALLER_SOURCE_BOUND')
        archive.extractall(destination,members=selected,filter='data')


def prerequisites():
    import platform
    entries = dict(line.split('=',1) for line in Path('/usr/lib/os-release').read_text().splitlines() if '=' in line)
    require(entries.get('ID','').strip('"') == 'ubuntu' and entries.get('VERSION_ID','').strip('"') == '26.04',
            'INSTALLER_OS_CONTRACT')
    require(entries.get('VERSION','').strip('"').startswith('26.04.1'),'INSTALLER_OS_RELEASE')
    require(platform.machine() == 'x86_64' and sys.version_info[:3] == (3,14,4),'INSTALLER_PYTHON_ABI')
    require(Path('/run/systemd/system').is_dir() and Path('/sys/fs/cgroup/cgroup.controllers').is_file(),
            'INSTALLER_SYSTEMD_CGROUP2')
    for binary in ('/usr/bin/systemctl','/usr/bin/busctl','/usr/bin/ssh','/usr/bin/mkdir',
                   '/usr/sbin/iptables','/usr/sbin/ip6tables','/usr/sbin/ip'):
        require(Path(binary).is_file() and os.access(binary,os.X_OK),'INSTALLER_BASE_EXECUTABLE')


def file_conflicts(rootfs):
    for member in sorted(rootfs.rglob('*')):
        relative = member.relative_to(rootfs)
        require(relative.parts[0] in ('usr','opt','lib','lib64','etc'),'INSTALLER_ROOTFS_SCOPE')
        target = Path('/')/relative
        if not target.exists() and not target.is_symlink():
            continue
        if member.is_symlink():
            require(target.resolve(strict=True) == Path('/')/member.resolve(strict=True).relative_to(rootfs),
                    'INSTALLER_OS_LINK_CONFLICT')
        elif member.is_dir():
            require(target.is_dir(),'INSTALLER_OS_DIRECTORY_CONFLICT')
        else:
            require(target.is_file() and not target.is_symlink() and checksum(target) == checksum(member),
                    'INSTALLER_OS_FILE_CONFLICT')


def checksum(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def delivery_directory(path, mode=0o755):
    if path.exists():
        require(path.is_dir(),'INSTALLER_DELIVERY_DIRECTORY')
        return
    delivery_directory(path.parent)
    path.mkdir(mode=mode)
    os.chmod(path,mode,follow_symlinks=False)


def copy_member(member, target):
    mode = stat.S_IMODE(member.stat().st_mode)
    if target.exists() or target.is_symlink():
        require(not target.is_symlink() and target.is_file() and checksum(target) == checksum(member) and
                stat.S_IMODE(target.stat().st_mode) == mode,'INSTALLER_STAGED_MEMBER_CHANGED')
        return
    descriptor, name = tempfile.mkstemp(prefix='.fc-install-',dir=target.parent)
    temporary = Path(name)
    try:
        with member.open('rb') as incoming, os.fdopen(descriptor,'wb') as outgoing:
            shutil.copyfileobj(incoming,outgoing,1024**2)
            os.fchmod(outgoing.fileno(),mode)
            outgoing.flush()
            os.fsync(outgoing.fileno())
        require(checksum(temporary) == checksum(member),'INSTALLER_COPY_CHANGED')
        os.link(temporary,target)
    finally:
        temporary.unlink(missing_ok=True)


def stage_source(prepared, destination):
    delivery_directory(destination)
    require(not destination.is_symlink() and destination.stat().st_uid == os.geteuid() and
            stat.S_IMODE(destination.stat().st_mode) == 0o755,'INSTALLER_SOURCE_OWNER')
    expected = {str(path.relative_to(prepared)) for path in prepared.rglob('*')}
    require(all(str(path.relative_to(destination)) in expected for path in destination.rglob('*')),
            'INSTALLER_UNEXPECTED_SOURCE')
    for member in sorted(prepared.rglob('*'),key=lambda path:len(path.parts)):
        target = destination/member.relative_to(prepared)
        if member.is_dir():
            delivery_directory(target)
            require(not target.is_symlink() and target.is_dir() and
                    stat.S_IMODE(target.stat().st_mode) == 0o755,'INSTALLER_SOURCE_DIRECTORY')
        else:
            copy_member(member,target)
    for directory in [*sorted((path for path in destination.rglob('*') if path.is_dir()),reverse=True),destination]:
        descriptor = os.open(directory,os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def rootfs_stage(rootfs):
    file_conflicts(rootfs)
    for member in sorted(rootfs.rglob('*'),key=lambda path:len(path.parts)):
        target = Path('/')/member.relative_to(rootfs)
        if target.exists() or target.is_symlink():
            continue
        delivery_directory(target.parent)
        if member.is_symlink():
            target.symlink_to(member.readlink())
        elif member.is_dir():
            delivery_directory(target,stat.S_IMODE(member.stat().st_mode))
        else:
            copy_member(member,target)


def service_read_probe(support):
    program = ('import hashlib,pathlib,sys;import RNS,cryptography;'
               'assert sys.version_info[:3]==(3,14,4);'
               'assert hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[3];'
               'assert pathlib.Path(sys.argv[2],"scripts/control_ha_support_entry.py").read_bytes();'
               'print("INSTALLED_SERVICE_INPUTS_READABLE")')
    try:
        result = subprocess.run([support['python'],'-I','-B','-c',program,support['archive'],support['source'],
                                 checksum(support['archive'])],user=support['uid'],group=support['gid'],extra_groups=(),
                                env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/nonexistent','LANG':'C'},
                                capture_output=True,timeout=10)
    except PermissionError as error:
        raise ValueError('INSTALLER_SERVICE_UID_EXEC_READ_REFUSED') from error
    except subprocess.TimeoutExpired as error:
        raise ValueError('INSTALLER_SERVICE_UID_PROBE_DEADLINE') from error
    require(result.returncode == 0 and result.stdout == b'INSTALLED_SERVICE_INPUTS_READABLE\n',
            'INSTALLER_SERVICE_UID_EXEC_READ_REFUSED')


def install(package, expected, configuration, inputs, *, apply=False):
    require(os.geteuid() == 0,'INSTALLER_ROOT_REQUIRED')
    receipt = verify(package,expected)
    prerequisites()
    package = Path(package).resolve(strict=True)
    require(package == PACKAGE,'INSTALLER_PACKAGE_TARGET_PATH')
    require(all(path.lstat().st_uid == 0 for path in (package,*package.rglob('*'))),
            'INSTALLER_DELIVERY_OWNER')
    file_conflicts(package/'rootfs')
    with tempfile.TemporaryDirectory(prefix='fc-input-preflight-') as temporary:
        source_tree(package/'components/initial.tar',temporary,receipt['initial'])
        sys.path.insert(0,temporary)
        from control.application_installed import load, execute
        from control.application_installed_arm import inspect_mapping, preflight, stage, units as application_units
        from control.application_installed_runtime import blueprint, render, PREFIX
        from scripts.control_ha_initial import read, save, serialized
        from scripts.control_ha_initial_application import ApplicationSystem
        from control.docker_cold import digest
        contract = load(configuration)
        roles = ('publisher','console','postgres')
        for role,image in zip(roles,receipt['images']):
            require(contract['containers'][role]['spec']['Image'] in (image['image'],image['config']),
                    'INSTALLER_IMAGE_CLOSURE_BINDING')
        external = read(inputs)
        require(external['schema'] == 'fc-existing-application-inputs-v1','INSTALLER_INPUT_SCHEMA')
        mappings = [inspect_mapping(row) for row in external['persistent']]
        require(all(Path(row['source']).parts[:3] in (('/','var','lib'),('/','etc','fc-installed'))
                    for row in mappings),'INSTALLER_PERSISTENT_SCOPE')
        support = read(contract['support_configuration'])
        require(support['source'] == str(SOURCE) and support['python'] == '/opt/basic-python/bin/python' and
                support['archive'] == str(PACKAGE/'components/support.pyz') and
                contract['images_archive'] == str(PACKAGE/'images.tar'),'INSTALLER_DELIVERY_BINDINGS')
        root = Path(contract['runtime'])
        intent_path = root/'installation-intent.json'
        staged = root/'installation-staged.json'
        if staged.exists():
            from control.application_installed_readback import observe, pins
            from control.docker_boot import selected
            from control.docker_cold import boot
            prior = read(intent_path)
            require(prior['package'] == expected and prior['configuration'] == digest(configuration) and
                    prior['inputs'] == digest(inputs),'INSTALLER_REPEAT_BINDING_CHANGED')
            manifest = Path(configuration).with_name('application-manifest.json')
            require(read(staged)['manifest'] == digest(manifest),'INSTALLER_REPEAT_MANIFEST_CHANGED')
            pins(read(manifest))
            if read(root/'blueprint.json')['armed_boot'] == boot():
                return dict(result='INSTALLER_ALREADY_STAGED',activation='next-guarded-boot',application_accepted=False)
            return observe(configuration,manifest,selected(root))
        planned = render(SOURCE,support['python'],contract['runtime'])
        manifest = Path(configuration).with_name('application-manifest.json')
        planned.update(application_units(contract,support,configuration,manifest,PREFIX+'.service'))
        for name,content in planned.items():
            path = Path('/etc/systemd/system')/name
            if path.exists() or path.is_symlink():
                require(intent_path.exists() and not path.is_symlink() and path.read_bytes() == content.encode(),
                        'INSTALLER_RUNTIME_UNIT_CONFLICT')
        require(not SOURCE.exists() or intent_path.exists(),'INSTALLER_SOURCE_WITHOUT_INTENT')
        for member in contract['containers'].values():
            for bind in member['spec']['HostConfig'].get('Binds',[]):
                origin = Path(bind.split(':',1)[0])
                require(origin == Path(support['runtime']) or any(origin == Path(row['source']) or
                    origin.is_relative_to(row['source']) for row in mappings),'INSTALLER_BIND_UNDECLARED')
                require(origin.exists(),'INSTALLER_BIND_MISSING')
        backend = ApplicationSystem(contract['support_registry'])
        backend.no_uid_writers(support['uid'])
        preview = dict(support,source=temporary,python=str(package/'rootfs/opt/basic-python/bin/python'))
        observed = backend.preflight(preview)
        postgres = external['postgres']
        require(postgres['major'] == 17 and Path(postgres['data'],'PG_VERSION').read_text().strip() == '17' and
                not Path(postgres['data'],'postmaster.pid').exists(),'INSTALLER_EXISTING_PG_INPUT')
        require(any(row['source'] == postgres['data'] for row in mappings),'INSTALLER_PG_MAPPING')
        for name in ('PG_VERSION','global/pg_control'):
            info = Path(postgres['data'],name).lstat()
            require(stat.S_ISREG(info.st_mode) and (info.st_uid,info.st_gid) == (postgres['uid'],postgres['gid']),
                    'INSTALLER_EXISTING_PG_OWNERSHIP')
        for socket in ('/run/docker.sock','/run/containerd/containerd.sock',contract['socket']):
            require(not Path(socket).exists(),'INSTALLER_EXISTING_RUNTIME')
        for unit in ('docker.service','docker.socket','containerd.service'):
            value = execute(['systemctl','show',unit,'-p','ActiveState','--value']).decode().strip()
            require(value in ('inactive','failed'),'INSTALLER_EXISTING_RUNTIME_UNIT')
        if not apply:
            return dict(result='INSTALLER_SOFTWARE_INPUT_PREFLIGHT',manifest=expected,application_accepted=False)
        root.mkdir(mode=0o700,exist_ok=True)
        with serialized(root):
            save(root/'installation-intent.json',dict(package=expected,configuration=digest(configuration),
                inputs=digest(inputs),mappings=mappings,store=observed['store'],mailbox=observed['mailbox']))
            rootfs_stage(package/'rootfs')
            stage_source(Path(temporary),SOURCE)
            service_read_probe(support)
            target = ApplicationSystem(contract['support_registry']).preflight(support)
            require(target['store'] == observed['store'] and target['mailbox'] == observed['mailbox'],
                    'INSTALLER_DATA_INTERVAL_CHANGED')
            value,units = blueprint(contract,support)
            for name,content in units.items():
                path = Path('/etc/systemd/system')/name
                if path.exists() or path.is_symlink():
                    require(not path.is_symlink() and path.read_bytes() == content.encode(),'INSTALLER_RUNTIME_UNIT_CONFLICT')
                    continue
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as stream:
                    stream.write(content.encode())
                    os.fchmod(stream.fileno(),0o644)
                    stream.flush()
                    os.fsync(stream.fileno())
            save(root/'blueprint.json',value)
            armed = preflight(configuration,inputs,manifest,PREFIX+'.service')
            stage(armed,manifest,root/'application-arming')
            execute(['systemctl','daemon-reload'])
            execute(['systemctl','enable','fc-installed-application.service'])
            save(root/'installation-staged.json',dict(package=expected,manifest=digest(manifest),
                activation='next-guarded-boot',capture_lease=None,application_accepted=False))
        return dict(result='INSTALLER_STAGED_NOT_APPLICATION_ACCEPTED',activation='next-guarded-boot')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('preflight','apply'))
    for name in ('package','configuration','inputs'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--manifest-sha256',required=True)
    args = parser.parse_args()
    print(json.dumps(install(args.package,args.manifest_sha256,args.configuration,args.inputs,apply=args.action == 'apply')))


if __name__ == '__main__':
    main()
