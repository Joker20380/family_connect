"""Read-only validation of externally provisioned support identity and mailbox state."""
from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import urllib.parse

from scripts.control_ha_initial import require
from scripts.control_ha_mailbox_startup import unique
from scripts import control_ha_initial_projections as projections


def node(path, uid, *, directory=False, private=True):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts and
            not any(parent.is_symlink() for parent in (path,*path.parents)), 'INITIAL_INPUT_PATH')
    info = path.lstat()
    require((stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)) and
            info.st_uid == uid and not info.st_mode & (0o077 if private else 0o022), 'INITIAL_INPUT_OWNERSHIP')
    require(directory or info.st_nlink == 1, 'INITIAL_INPUT_LINKS')
    return dict(path=str(path),dev=info.st_dev,ino=info.st_ino,uid=info.st_uid,gid=info.st_gid,
                mode=stat.S_IMODE(info.st_mode))


def raw(path, limit=1024**2):
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(descriptor,'rb') as stream:
        before=os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size<=limit,'INITIAL_INPUT_SIZE')
        value=stream.read(limit+1)
        after=os.fstat(stream.fileno())
    require(len(value)==before.st_size and (before.st_ino,before.st_mtime_ns,before.st_ctime_ns)==
            (after.st_ino,after.st_mtime_ns,after.st_ctime_ns),'INITIAL_INPUT_CHANGED')
    return value


def store(directory, key_path, public, uid, *, quiescent=True, notifications=False):
    import RNS
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    root=Path(directory)
    pins={name:node(path,uid,directory=(name=='directory')) for name,path in (
        ('directory',root),('database',root/'history.sqlite'),('lock',root/'.lock'),('key',Path(key_path)))}
    key=raw(key_path,32)
    require(len(key)==32,'INITIAL_KEY_SIZE')
    with ExitStack() as cleanup:
        if quiescent:
            descriptor=os.open(root/'.lock',os.O_RDONLY|os.O_NOFOLLOW)
            cleanup.callback(os.close,descriptor)
            try:
                fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('INITIAL_EXISTING_WRITER') from None
        require(not (root/'history.sqlite-wal').exists() and
                (not quiescent or not (root/'history.sqlite-journal').exists()),
                'INITIAL_DATABASE_RECOVERY_REQUIRED')
        database=sqlite3.connect('file:'+urllib.parse.quote(str(root/'history.sqlite'),safe='/')+'?mode=ro',uri=True,timeout=1)
        cleanup.callback(database.close)
        database.execute('PRAGMA query_only=ON')
        database.execute('BEGIN')
        require(database.execute('PRAGMA quick_check').fetchone()==('ok',),'INITIAL_DATABASE_CORRUPT')
        require(database.execute('SELECT count(*) FROM records').fetchone()[0]<=10000,'INITIAL_DATABASE_LIMIT')
        cipher=AESGCM(key)
        selected={}
        evidence={}
        projection={}
        startup_inbox=None
        notification_records={}
        for name,sealed in database.execute('SELECT id,sealed FROM records ORDER BY id'):
            require(type(name) is str and len(name)<=512 and type(sealed) is bytes and len(sealed)<=256*1024,
                    'INITIAL_RECORD_SIZE')
            try:
                value=json.loads(cipher.decrypt(sealed[:12],sealed[12:],b'fc-chat-v1:'+name.encode()),
                                 object_pairs_hook=unique)
            except Exception:
                raise ValueError('INITIAL_STORE_KEY_MISMATCH') from None
            if name in ('meta','identity'):
                selected[name]=value
            if name in projections.NAMES:
                projection[name]=value
            if name == 'inbox':
                startup_inbox=value
            if notifications:
                from scripts.control_ha_initial_notifications import member
                if member(name):
                    notification_records[name]=value
            evidence[name]=hashlib.sha256(sealed).hexdigest()
        require(selected.get('meta')=={'format':1} and type(selected.get('identity')) is str,
                'INITIAL_IDENTITY_MISSING')
        identity=RNS.Identity.from_bytes(bytes.fromhex(selected['identity']))
        require(identity is not None and identity.get_public_key().hex()==public,'INITIAL_PUBLIC_MISMATCH')
        projections.validate(projection,public)
        require(node(root/'history.sqlite',uid)==pins['database'],'INITIAL_DATABASE_REPLACED')
        database.rollback()
    result=dict(pins=pins,records=evidence,projections=projection,startup_inbox=startup_inbox,
                public=public,key_sha256=hashlib.sha256(key).hexdigest())
    if notifications:
        result['notifications']=notification_records
    return result


def mailbox(directory, uid, *, quiescent=True):
    import RNS

    root=Path(directory)
    pins={name:node(path,uid,directory=directory) for name,path,directory in (
        ('directory',root,True),('identity',root/'relay.identity',False),('spool',root/'spool',True),
        ('database',root/'spool/spool.sqlite',False),('lock',root/'spool/.lock',False),
        ('configuration',root/'rns/config',False))}
    identity=RNS.Identity.from_bytes(raw(root/'relay.identity',64))
    require(identity is not None,'INITIAL_MAILBOX_IDENTITY')
    config=raw(root/'rns/config',8192)
    expected=(b'[reticulum]\nshare_instance = No\nenable_transport = No\n'
              b'[logging]\nloglevel = -1\n[interfaces]\n')
    require(config==expected,'INITIAL_MAILBOX_NETWORK_SCOPE')
    with ExitStack() as cleanup:
        descriptor=os.open(root/'spool/.lock',os.O_RDONLY|os.O_NOFOLLOW)
        cleanup.callback(os.close,descriptor)
        if quiescent:
            try:
                fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('INITIAL_MAILBOX_WRITER') from None
        require(not (root/'spool/spool.sqlite-wal').exists() and
                not (root/'spool/spool.sqlite-journal').exists(),'INITIAL_MAILBOX_RECOVERY_REQUIRED')
        database=sqlite3.connect('file:'+urllib.parse.quote(str(root/'spool/spool.sqlite'),safe='/')+'?mode=ro',
                                 uri=True,timeout=1)
        cleanup.callback(database.close)
        database.execute('PRAGMA query_only=ON')
        require(database.execute('PRAGMA quick_check').fetchone()==('ok',),'INITIAL_MAILBOX_CORRUPT')
        require([row[1:3] for row in database.execute('PRAGMA table_info(messages)')]==
                [('id','BLOB'),('sender','BLOB'),('recipient','BLOB'),('received','REAL'),('body','BLOB')],
                'INITIAL_MAILBOX_SCHEMA')
        require(database.execute('SELECT count(*) FROM messages').fetchone()==(0,),
                'INITIAL_SYNTHETIC_QUEUE_NOT_EMPTY')
    return dict(pins=pins,public=identity.get_public_key().hex(),identity_sha256=hashlib.sha256(raw(root/'relay.identity',64)).hexdigest(),
                configuration_sha256=hashlib.sha256(config).hexdigest())
