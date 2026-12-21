"""Independent read-only staging observer. Reports facts, never authorizes or installs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import subprocess
import time


def command(argv):
    result = subprocess.run(argv,capture_output=True,timeout=8,
        env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/nonexistent','LC_ALL':'C'})
    return dict(exit=result.returncode,stdout=result.stdout[:32768].decode(errors='replace'),
        stderr=result.stderr[:2048].decode(errors='replace'),stdout_length=len(result.stdout),
        stdout_sha256=hashlib.sha256(result.stdout).hexdigest(),truncated=len(result.stdout)>32768)


def file(path):
    try:
        descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError:
        return dict(path=str(path),absent=True)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError('READBACK_NOT_REGULAR')
        digest = hashlib.sha256()
        length = 0
        while raw := os.read(descriptor,65536):
            digest.update(raw)
            length += len(raw)
        after = os.fstat(descriptor)
        fields = ('st_dev','st_ino','st_size','st_uid','st_gid','st_mode','st_nlink','st_mtime_ns','st_ctime_ns')
        if any(getattr(before,key)!=getattr(after,key) or getattr(after,key)!=getattr(Path(path).lstat(),key) for key in fields):
            raise ValueError('READBACK_CHANGED')
        return dict(path=str(path),sha256=digest.hexdigest(),length=length,uid=after.st_uid,gid=after.st_gid,
                    mode=stat.S_IMODE(after.st_mode),links=after.st_nlink)
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan',required=True)
    parser.add_argument('--sha256',required=True)
    parser.add_argument('--role',choices=('RU','NL1'),required=True)
    args = parser.parse_args()
    raw = Path(args.plan).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=args.sha256:
        raise ValueError('READBACK_PLAN_HASH')
    plan = json.loads(raw)
    if plan['schema']!='fc-server-relay-staging-v1':
        raise ValueError('READBACK_SCHEMA')
    resources = plan['resources']
    root = Path(resources['root'])/args.role
    if (str(root)!= '/var/lib/fc-server-relay/'+plan['operation']+'/'+args.role or '..' in root.parts or
            not re.fullmatch(r'server-relay-staging-[a-z0-9-]{8,40}',plan['operation']) or
            resources['unit']!='fc-'+plan['operation']+'.service' or
            resources['sshd_dropin']!='/etc/ssh/sshd_config.d/90-'+plan['operation']+'.conf'):
        raise ValueError('READBACK_SCOPE')
    began = time.time_ns()
    paths = sorted(root.iterdir()) if root.exists() else []
    paths += [Path('/etc/systemd/system')/resources['unit']] if args.role=='NL1' else [Path(resources['sshd_dropin'])]
    value = dict(schema='fc-server-relay-staging-observation-v1',plan_sha256=args.sha256,role=args.role,
        hostname=socket.gethostname(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        started_at_ns=began,files=[file(path) for path in paths],
        accounts=[dict(name=entry.pw_name,uid=entry.pw_uid,gid=entry.pw_gid) for entry in pwd.getpwall()
                  if entry.pw_uid in (resources['ru_uid'],resources['relay_uid'])],
        listeners=command(['ss','-ltnp']),
        processes=command(['ps','-u',str(resources['relay_uid'] if args.role=='NL1' else resources['ru_uid']),'-o','uid,pid,ppid,stat,args']),
        consumers={name:command(['systemctl','cat',item['unit']]) for name,item in plan['consumer_preimages'].items()} if args.role=='RU' else {})
    if args.role=='NL1':
        value['unit']=command(['systemctl','show',resources['unit'],'--property=Id,ActiveState,SubState,MainPID,InvocationID,ExecStart,User,Group,ControlGroup,Result,DropInPaths'])
        value['egress']=command(['nft','-j','list','table','inet',resources['nft_table']])
    else:
        value['syntax']=command(['/usr/sbin/sshd','-t'])
        value['policy']={user:command(['/usr/sbin/sshd','-T','-C','user='+user+',host='+plan['hosts']['NL1']['hostname']+
                                      ',addr='+plan['hosts']['NL1']['address']]) for user in ('root','nobody',resources['ru_user'])}
    value['completed_at_ns']=time.time_ns()
    value['verdict']='FACTS_ONLY_NOT_AUTHORIZATION'
    print(json.dumps(value,sort_keys=True))


if __name__=='__main__':
    main()
