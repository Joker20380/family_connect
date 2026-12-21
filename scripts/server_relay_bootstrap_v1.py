"""Install only an exact five-file review closure; no service, key or grant effects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import time

FILES = {'server_relay_service.py','server_relay_lifecycle_v1.py','server_relay_staging_v1.py',
         'server_relay_staging_step_v1.py','server_relay_staging_readback_v1.py'}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 262144,'BOOTSTRAP_FILE')
        raw = b''
        while chunk := os.read(descriptor,65536):
            raw += chunk
            require(len(raw)<=262144,'BOOTSTRAP_SIZE')
        after = os.fstat(descriptor)
        fields = ('st_dev','st_ino','st_size','st_mode','st_uid','st_gid','st_nlink','st_mtime_ns','st_ctime_ns')
        require(all(getattr(before,key)==getattr(after,key)==getattr(Path(path).lstat(),key) for key in fields),'BOOTSTRAP_CHANGED')
        return raw
    finally:
        os.close(descriptor)


def sync(path):
    descriptor = os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write(path,raw,mode,deadline):
    require(time.time()<deadline,'BOOTSTRAP_EXPIRED_NO_FURTHER_EFFECT')
    descriptor = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(descriptor,'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fchmod(stream.fileno(),mode)
        os.fsync(stream.fileno())
    sync(path.parent)


def main():
    parser = argparse.ArgumentParser()
    for name in ('manifest','sha256','admission','admission-sha256','source-dir'):
        parser.add_argument('--'+name,required=True)
    args = parser.parse_args()
    require(os.geteuid()==0,'BOOTSTRAP_UID')
    os.umask(0o077)
    raw = read(args.manifest)
    require(hashlib.sha256(raw).hexdigest()==args.sha256,'BOOTSTRAP_MANIFEST_HASH')
    manifest = json.loads(raw)
    require(set(manifest)=={'schema','files'} and manifest['schema']=='fc-server-relay-review-closure-v1' and
            set(manifest['files'])==FILES,'BOOTSTRAP_CLOSURE')
    admission_raw = read(args.admission)
    require(hashlib.sha256(admission_raw).hexdigest()==args.admission_sha256,'BOOTSTRAP_ADMISSION_HASH')
    admission = json.loads(admission_raw)
    require(set(admission)=={'operation','role','hostname','boot_id','issued_at','expires_at','manifest_sha256'},'BOOTSTRAP_ADMISSION')
    require(re.fullmatch(r'server-relay-staging-[a-z0-9-]{8,40}',admission['operation']) and admission['role'] in ('RU','NL1'),
            'BOOTSTRAP_SCOPE')
    require(admission['hostname']==socket.gethostname() and admission['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            and admission['manifest_sha256']==args.sha256,'BOOTSTRAP_HOST_SOURCE')
    deadline = admission['expires_at']
    require(0<deadline-admission['issued_at']<=30 and admission['issued_at']<=time.time()<deadline,'BOOTSTRAP_WINDOW')
    sources = {name:read(Path(args.source_dir)/name) for name in sorted(FILES)}
    require({name:hashlib.sha256(raw).hexdigest() for name,raw in sources.items()}==manifest['files'],'BOOTSTRAP_PAYLOAD_HASH')
    version = hashlib.sha256(canonical(manifest['files'])).hexdigest()
    root = Path('/var/lib/fc-server-relay-review')/version
    require(not root.exists() and not root.is_symlink(),'BOOTSTRAP_EXISTING_NO_REPLAY')
    for path in root.parents:
        if path.exists():
            info = path.lstat()
            require(stat.S_ISDIR(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022,'BOOTSTRAP_PARENT_CUSTODY')
    intent = Path('/var/lib')/('fc-relay-bootstrap-'+admission['operation']+'-'+admission['role']+'.intent.json')
    write(intent,canonical(dict(admission=admission,target=str(root),files=manifest['files'],outcome='UNKNOWN',replay='FORBIDDEN')),0o600,deadline)
    require(time.time()<deadline,'BOOTSTRAP_EXPIRED_AFTER_INTENT')
    if not root.parent.exists():
        root.parent.mkdir(mode=0o755)
        root.parent.chmod(0o755)
        sync(root.parent.parent)
    root.mkdir(mode=0o700)
    sync(root.parent)
    for name,raw in sources.items():
        write(root/name,raw,0o644,deadline)
    observed = {path.name:hashlib.sha256(read(path)).hexdigest() for path in root.iterdir()}
    require(observed==manifest['files'],'BOOTSTRAP_READBACK')
    result = dict(result='REVIEW_CLOSURE_INSTALLED_REQUIRES_INDEPENDENT_READBACK',root=str(root),files=observed,
                  intent_sha256=hashlib.sha256(read(intent)).hexdigest(),services_changed=False,keys_generated=False)
    write(intent.with_suffix('.receipt.json'),canonical(result),0o600,deadline)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
