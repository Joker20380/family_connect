"""Arm an already staged, existing-input application for the guarded next boot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from control.application_installed import execute, load
from control.application_timers import timer_unit
from control.capture_native import require
from control.docker_cold import boot, digest, publish
from scripts.control_ha_initial import read, serialized
from scripts.control_ha_initial_application import ApplicationSystem, collector_unit

PHASE_LIMITS = dict(images=120,postgres=60,support=170,console=60,publisher=60,normal=170)


def path_name(value):
    require(type(value) is str and re.fullmatch('/[A-Za-z0-9_./-]+',value) and
            '..' not in Path(value).parts,'INSTALLED_PATH')
    return Path(value)


def inspect_mapping(row):
    require(set(row) == {'source','disposition','uid','gid','mode','kind'} and
            row['disposition'] in ('business','history','projection-original-expiry','configuration','secret-reference'),
            'INSTALLED_MAPPING_SCHEMA')
    path = path_name(row['source'])
    require(path.resolve(strict=True) == path,'INSTALLED_MAPPING_LINK')
    info = path.lstat()
    require((info.st_uid,info.st_gid,stat.S_IMODE(info.st_mode)) == (row['uid'],row['gid'],row['mode']),
            'INSTALLED_MAPPING_OWNERSHIP')
    require(row['kind'] in ('file','directory') and
            (stat.S_ISREG(info.st_mode) if row['kind'] == 'file' else stat.S_ISDIR(info.st_mode)),
            'INSTALLED_MAPPING_TYPE')
    return dict(source=str(path),identity=[info.st_dev,info.st_ino],disposition=row['disposition'])


def units(contract, support, contract_path, manifest_path, runtime_unit):
    require(re.fullmatch('fc-[a-z0-9-]+\\.service',runtime_unit),'INSTALLED_RUNTIME_UNIT')
    for name in contract['collector_units']:
        require(re.fullmatch('fc-[a-z0-9-]+',name),'INSTALLED_COLLECTOR_UNIT')
    legacy = contract.get('support_backend', 'initial') == 'legacy-resume'
    if legacy:
        interpreters = {value['python'] for value in support['collectors'].values()}
        require(len(interpreters) == 1, 'LEGACY_COLLECTOR_INTERPRETER')
        source = path_name(str(Path(__file__).resolve().parents[1]))
        interpreter = path_name(next(iter(interpreters)))
    else:
        source = path_name(support['source'])
        interpreter = path_name(support['python'])
    arguments = (str(interpreter)+' -I -B -c "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));'
                 'runpy.run_module(\'control.application_boot\',run_name=\'__main__\')" '+str(source)+
                 ' --root '+str(path_name(contract['runtime']))+' --manifest '+str(path_name(str(manifest_path))))
    result = {'fc-installed-normal.target':'[Unit]\nDescription=Installed application timer enablement only\n',
        'fc-installed-application.service':
        '[Unit]\nRequires='+runtime_unit+'\nAfter='+runtime_unit+' ssh.service\n'
        '[Service]\nType=oneshot\nRemainAfterExit=yes\nRestart=no\nKillMode=control-group\n'
        'UMask=0077\nEnvironment=PYTHONDONTWRITEBYTECODE=1\nTimeoutStartSec='+str(2*sum(PHASE_LIMITS.values())+20)+
        '\nWorkingDirectory='+str(source)+'\nExecStart='+arguments+'\n[Install]\nWantedBy=multi-user.target\n'}
    for index,action in enumerate(('bindings','feed')):
        name = contract['collector_units'][index]
        if legacy:
            from control.application_legacy import collector_unit as legacy_unit
            kind = 'bindings' if index == 0 else 'notifications'
            aliases = support['collectors'][kind]['aliases']
            result[name+'.service'] = legacy_unit(contract['support_configuration'], str(interpreter),
                                                  kind, aliases=aliases)
        else:
            result[name+'.service'] = collector_unit(support,contract['support_registry'],contract['support_configuration'],action)
        result[name+'.timer'] = timer_unit(index)
    return result


def preflight(contract_path, inputs_path, manifest_path, runtime_unit):
    contract_path = path_name(str(contract_path))
    contract = load(contract_path)
    require(contract.get('support_backend', 'initial') == 'initial', 'INSTALLED_LEGACY_DEDICATED_STAGE_REQUIRED')
    external = read(inputs_path)
    require(set(external) == {'schema','persistent','postgres'} and external['schema'] == 'fc-existing-application-inputs-v1',
            'INSTALLED_EXTERNAL_INPUTS')
    require(type(external['persistent']) is list and 1 <= len(external['persistent']) <= 32,'INSTALLED_MAPPING_LIMIT')
    persistent = [inspect_mapping(row) for row in external['persistent']]
    require(len({row['source'] for row in persistent}) == len(persistent),'INSTALLED_DUPLICATE_MAPPING')
    postgres = external['postgres']
    require(set(postgres) == {'data','major','uid','gid'} and type(postgres['major']) is int,'INSTALLED_PG_CONTRACT')
    pg_data = path_name(postgres['data'])
    require(any(Path(row['source']) == pg_data and row['disposition'] == 'business' for row in persistent),
            'INSTALLED_PG_MAPPING_MISSING')
    for name in ('PG_VERSION','global/pg_control'):
        item = pg_data/name
        info = item.lstat()
        require(stat.S_ISREG(info.st_mode) and (info.st_uid,info.st_gid) == (postgres['uid'],postgres['gid']),
                'INSTALLED_PG_INPUT_OWNERSHIP')
    require((pg_data/'PG_VERSION').read_text().strip() == str(postgres['major']),'INSTALLED_PG_VERSION')
    require(not (pg_data/'postmaster.pid').exists(),'INSTALLED_PG_WRITER_PRESENT')
    mapped = [Path(row['source']) for row in persistent]
    support = read(contract['support_configuration'])
    for member in contract['containers'].values():
        for binding in member['spec']['HostConfig'].get('Binds',[]):
            origin = path_name(binding.split(':',1)[0])
            require(origin == Path(support['runtime']) or any(origin == path or origin.is_relative_to(path) for path in mapped),
                    'INSTALLED_BIND_UNDECLARED')
            require(origin.exists(),'INSTALLED_BIND_MISSING')
    backend = ApplicationSystem(contract['support_registry'])
    backend.no_uid_writers(support['uid'])
    observed = backend.preflight(support)
    for name in ('store','key','mailbox','gate','control'):
        require(any(Path(support[name]) == path or Path(support[name]).is_relative_to(path) for path in mapped),
                'INSTALLED_SUPPORT_INPUT_UNDECLARED')
    blueprint = read(Path(contract['runtime'])/'blueprint.json')
    require(blueprint['armed_boot'] == boot() and blueprint['socket'] == contract['socket'] and
            blueprint['bridges'] == contract['bridges'] and blueprint['publisher'] == contract['containers']['publisher'],
            'INSTALLED_RUNTIME_BLUEPRINT')
    require(digest(blueprint['engine']) == blueprint['engine_sha256'],'INSTALLED_ENGINE_CHANGED')
    require(str(Path('/etc/systemd/system')/runtime_unit) in blueprint['sources'],'INSTALLED_RUNTIME_UNIT_UNPINNED')
    for filename, expected in blueprint['sources'].items():
        require(digest(filename) == expected,'INSTALLED_RUNTIME_SOURCE_CHANGED')
    require(all(not Path(path).exists() for path in blueprint['forbidden_runtime_sockets']) and
            not Path(contract['socket']).exists(),'INSTALLED_RUNTIME_ALREADY_OPEN')
    rendered = units(contract,support,contract_path,manifest_path,runtime_unit)
    source = path_name(support['source'])
    files = [contract_path,Path(contract['support_configuration']),Path(support['python']),
             Path(support['python']).resolve(strict=True),Path(support['python']).parent.parent/'pyvenv.cfg',
             Path(support['archive']),Path(contract['images_archive'])]
    if 'target_scope' in observed:
        files.append(Path(observed['target_scope']['pin']['path']))
    files.extend(sorted(source.rglob('*.py')))
    require(digest(contract['images_archive']) == contract['archive_sha256'],'INSTALLED_IMAGES_CHANGED')
    sources = {str(path):digest(path) for path in files}
    sources.update({str(Path('/etc/systemd/system')/name):hashlib.sha256(value.encode()).hexdigest()
                    for name,value in rendered.items()})
    manifest = dict(schema=1,runtime=contract['runtime'],sources=sources,
        driver=[support['python'],str(source/'control/application_installed.py'),
                '--contract',str(contract_path)],timeouts=PHASE_LIMITS,persistent=persistent)
    return dict(manifest=manifest,units=rendered,support_inputs=observed,
                input_contract_sha256=digest(inputs_path),armed_boot=boot(),capture_lease=None)


def stage(plan, manifest_path, evidence_root, *, unit_root=Path('/etc/systemd/system')):
    manifest_path, evidence_root, unit_root = Path(manifest_path),Path(evidence_root),Path(unit_root)
    require(manifest_path.parent.is_dir() and unit_root.is_dir(),'INSTALLED_STAGE_PARENT')
    evidence_root.mkdir(mode=0o700,exist_ok=True)
    with serialized(evidence_root):
        for row in plan['manifest']['persistent']:
            info = Path(row['source']).stat()
            require([info.st_dev,info.st_ino] == row['identity'],'INSTALLED_STAGE_MAPPING_CHANGED')
        for filename, expected in plan['manifest']['sources'].items():
            if Path(filename).name not in plan['units']:
                require(digest(filename) == expected,'INSTALLED_STAGE_SOURCE_CHANGED')
        for name, content in plan['units'].items():
            require(Path(name).name == name,'INSTALLED_UNIT_PATH')
            target = unit_root/name
            if target.exists() or target.is_symlink():
                require(not target.is_symlink() and target.read_bytes() == content.encode() and
                        stat.S_IMODE(target.stat().st_mode) == 0o644,'INSTALLED_UNIT_CONFLICT')
        if manifest_path.exists() or manifest_path.is_symlink():
            require(not manifest_path.is_symlink() and read(manifest_path) == plan['manifest'],'INSTALLED_MANIFEST_CONFLICT')
        publish(evidence_root/'arming-intent.json',plan)
        for name, content in plan['units'].items():
            require(Path(name).name == name,'INSTALLED_UNIT_PATH')
            target = unit_root/name
            if target.exists() or target.is_symlink():
                require(not target.is_symlink() and target.read_bytes() == content.encode(),'INSTALLED_UNIT_CONFLICT')
                continue
            descriptor = os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
            with os.fdopen(descriptor,'wb') as stream:
                os.fchmod(stream.fileno(),0o644)
                stream.write(content.encode())
                stream.flush()
                os.fsync(stream.fileno())
        descriptor = os.open(unit_root,os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        publish(manifest_path,plan['manifest'])
        publish(evidence_root/'arming-staged.json',dict(manifest_sha256=digest(manifest_path),
            units={name:hashlib.sha256(value.encode()).hexdigest() for name,value in plan['units'].items()},
            armed_boot=plan['armed_boot'],capture_lease=None))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('preflight','arm'))
    for name in ('contract','inputs','manifest','evidence'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--runtime-unit',required=True)
    args = parser.parse_args()
    require(os.geteuid() == 0,'INSTALLED_ROOT_REQUIRED')
    plan = preflight(args.contract,args.inputs,args.manifest,args.runtime_unit)
    if args.action == 'arm':
        stage(plan,args.manifest,args.evidence)
        execute(['systemctl','daemon-reload'])
        execute(['systemctl','enable','fc-installed-application.service'])
    print(json.dumps(dict(result='INSTALLED_APPLICATION_'+args.action.upper(),
                         manifest=args.manifest.as_posix(),activation='next-guarded-boot',capture_lease=None)))


if __name__ == '__main__':
    main()
