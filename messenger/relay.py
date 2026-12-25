"""Closed pilot relay: authenticated RNS request ingress, bounded ciphertext DB.

GET is compatible with the LXMF 1.1.1 mailbox request shape. Native anonymous
LXMF packet/resource uploads and peering are not registered. This is an optional
Family Connect ingress extension, not a replacement for the RNS wire protocol.

Format 2 of GET is one more request shape on the same path, for clients that
keep their link open: ``[skip, haves, budget, flags]`` deletes what the client
confirmed and answers ``[2, messages, remaining, watching]`` with the oldest
mail that the client did not name in ``skip``, in one round trip. With flag 1
the node also sends a one-byte hint over that link whenever new mail for its
owner is stored. A node without format 2 answers such a request with the
access error, which a client reads as "use the first format"; the first format
is unchanged. A 32-byte PUT asks whether this sender's ciphertext with that id
is still held, and a ciphertext may be as short as a compact envelope.
"""
import fcntl
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time

import RNS
from LXMF.LXMPeer import LXMPeer
from .codec import address, identity, MAX_PACKED, PUT_PATH

MAX_BLOB=MAX_PACKED+256
MIN_BLOB=47 # recipient(16) and the shortest compact envelope; the first core never sends under 112.
SYNC_FORMAT=2
SYNC_WATCH=1
SYNC_MESSAGES=16
HINT=b'\x01'


class SpoolFull(Exception):
    pass


class Spool:
    def __init__(self, path, *, max_bytes=1048576, max_messages=128,
                 sender_bytes=262144, sender_messages=32, retention=86400, clock=time.time):
        for value in (max_bytes,max_messages,sender_bytes,sender_messages,retention):
            if type(value) is not int or value<=0:raise ValueError('Positive integer limits required')
        if max_bytes>1048576 or max_messages>1000 or retention>30*86400:
            raise ValueError('Pilot limits exceeded')
        self.limits=max_bytes,max_messages,sender_bytes,sender_messages
        self.retention,self.clock=retention,clock
        self.lock=threading.RLock();self.owner=None;self.db=None
        path=Path(path);path.mkdir(mode=0o700,exist_ok=True)
        info=path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o700:
            raise ValueError('Unsafe spool directory')
        try:
            self.owner=self._open(path/'.lock')
            fcntl.flock(self.owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
            fd=self._open(path/'spool.sqlite');os.close(fd)
            self.db=sqlite3.connect(path/'spool.sqlite',check_same_thread=False)
            self.db.execute('PRAGMA journal_mode=DELETE')
            self.db.execute('PRAGMA synchronous=FULL')
            self.db.execute('PRAGMA temp_store=MEMORY')
            self.db.execute('PRAGMA page_size=4096')
            self.page_size=self.db.execute('PRAGMA page_size').fetchone()[0]
            if self.page_size!=4096:raise ValueError('Unexpected database page size')
            # Hard database-file ceiling, including indexes/free pages. Journal,
            # directory and RNS runtime files need a separate filesystem quota.
            self.max_pages=(2*max_bytes+262144+4095)//4096
            actual=self.db.execute(f'PRAGMA max_page_count={self.max_pages}').fetchone()[0]
            if actual!=self.max_pages:raise ValueError('Existing database exceeds ceiling')
            with self.db:
                self.db.execute('CREATE TABLE IF NOT EXISTS messages (id BLOB PRIMARY KEY,sender BLOB NOT NULL,recipient BLOB NOT NULL,received REAL NOT NULL,body BLOB NOT NULL)')
            self.expire()
            if self.stats()['bytes']>max_bytes or self.stats()['count']>max_messages:
                raise ValueError('Existing spool exceeds configured limits')
        except BaseException:self.close();raise

    @staticmethod
    def _open(path):
        fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600:
            os.close(fd);raise ValueError('Unsafe spool file')
        return fd

    def expire(self):
        with self.lock,self.db:
            self.db.execute('DELETE FROM messages WHERE received<=?',(self.clock()-self.retention,))

    def stats(self):
        with self.lock:
            count,size=self.db.execute('SELECT count(*),coalesce(sum(length(body)),0) FROM messages').fetchone()
            return dict(count=count,bytes=size)

    def put(self,sender,blob):
        if type(sender) is not bytes or len(sender)!=16 or type(blob) is not bytes or not MIN_BLOB<=len(blob)<=MAX_BLOB:
            raise ValueError('Invalid ciphertext envelope')
        ident=RNS.Identity.full_hash(blob)
        with self.lock,self.db:
            self.db.execute('DELETE FROM messages WHERE received<=?',(self.clock()-self.retention,))
            duplicate=self.db.execute('SELECT sender FROM messages WHERE id=?',(ident,)).fetchone()
            if duplicate:
                if duplicate[0]!=sender:raise ValueError('Ciphertext owned by another sender')
                return ident
            total=self.stats()
            count,size=self.db.execute('SELECT count(*),coalesce(sum(length(body)),0) FROM messages WHERE sender=?',(sender,)).fetchone()
            mb,mc,sb,sc=self.limits
            if total['count']>=mc or total['bytes']+len(blob)>mb or count>=sc or size+len(blob)>sb:
                raise SpoolFull()
            try:self.db.execute('INSERT INTO messages VALUES (?,?,?,?,?)',(ident,sender,blob[:16],self.clock(),blob))
            except sqlite3.OperationalError as error:
                if getattr(error,'sqlite_errorcode',None)==sqlite3.SQLITE_FULL:raise SpoolFull() from None
                raise
        return ident # SQLite FULL commit completed before successful response.

    def get(self,recipient,data):
        if type(data) is not list or len(data) not in (2,3):raise ValueError('Invalid mailbox request')
        wants,haves=data[:2]
        budget=data[2] if len(data)==3 else 48
        if type(budget) not in (int,float) or not 0<budget<=192:raise ValueError("Invalid transfer budget")
        budget=min(int(budget*1000),192000)
        for values in (wants,haves):
            if values is not None and (type(values) is not list or len(values)>10 or any(type(x) is not bytes or len(x)!=32 for x in values)):
                raise ValueError('Invalid message IDs')
        with self.lock,self.db:
            self.db.execute('DELETE FROM messages WHERE received<=?',(self.clock()-self.retention,))
            if wants is None and haves is None:
                return [row[0] for row in self.db.execute('SELECT id FROM messages WHERE recipient=? ORDER BY received,id',(recipient,))]
            for ident in haves or []:
                self.db.execute('DELETE FROM messages WHERE id=? AND recipient=?',(ident,recipient))
            result=[];size=0
            for ident in dict.fromkeys(wants or []):
                row=self.db.execute('SELECT body FROM messages WHERE id=? AND recipient=?',(ident,recipient)).fetchone()
                if row and size+len(row[0])<=budget:result.append(row[0]);size+=len(row[0])
            return result

    def sync(self,recipient,skip,haves,budget,limit=SYNC_MESSAGES):
        """Format 2: forget confirmed mail, then return the oldest mail that is not in ``skip``.

        Returns (messages, how many more wait). A client names in ``skip`` the
        mail that it examined and left here, such as a message from someone it
        does not trust yet, so that it is neither sent again nor in the way.
        """
        for values in (skip,haves):
            if type(values) is not list or len(values)>64 or any(type(x) is not bytes or len(x)!=32 for x in values):
                raise ValueError('Invalid mailbox request')
        if type(budget) not in (int,float) or not 0<budget<=192 or type(limit) is not int or limit<1:
            raise ValueError('Invalid mailbox request')
        budget=min(int(budget*1000),192000);skipped=set(skip)
        with self.lock,self.db:
            self.db.execute('DELETE FROM messages WHERE received<=?',(self.clock()-self.retention,))
            for ident in haves:
                self.db.execute('DELETE FROM messages WHERE id=? AND recipient=?',(ident,recipient))
            rows=[row for row in self.db.execute(
                'SELECT id,length(body) FROM messages WHERE recipient=? ORDER BY received,id',(recipient,))
                if row[0] not in skipped]
            result=[];size=0
            for ident,length in rows:
                # Strictly oldest first. The first message always goes, so a
                # small budget cannot stall a mailbox behind a large one.
                if len(result)>=limit or (result and size+length>budget):break
                result.append(self.db.execute('SELECT body FROM messages WHERE id=?',(ident,)).fetchone()[0])
                size+=length
            return result,len(rows)-len(result)

    def held(self,sender,ident):
        """True while this sender's ciphertext with that id is still here."""
        with self.lock,self.db:
            self.db.execute('DELETE FROM messages WHERE received<=?',(self.clock()-self.retention,))
            return self.db.execute('SELECT 1 FROM messages WHERE id=? AND sender=?',(ident,sender)).fetchone() is not None

    def close(self):
        with self.lock:
            if self.db is not None:self.db.close();self.db=None
            if self.owner is not None:os.close(self.owner);self.owner=None


def forget_unanswered(destination):
    """Lets RNS answer path requests for a destination of this program again. True if RNS keeps such notes.

    RNS 1.5.1 notes a path request as waiting for an answer when the request arrives, and forgets the note when it
    answers. Two kinds of request are never answered: one that arrives after RNS began to listen and before the program
    registered the destination, and one whose sender hangs up before RNS gets to it. RNS then takes every later request
    for that destination, from anyone, for a repeat of the one that it is still working on: for 45 seconds no client is
    told the way to this node. RNS answers a request for a destination of this program as soon as it gets to it, so a
    note about one has nothing to wait for. With it forgotten, the next request is answered; a client asks again within
    two seconds.
    """
    waiting=getattr(RNS.Transport,'inflight_path_requests',None)
    lock=getattr(RNS.Transport,'inflight_path_requests_lock',None)
    target=getattr(destination,'hash',None)
    if not isinstance(waiting,dict) or lock is None or target is None:return False
    with lock:waiting.pop(target,None)
    return True


class ClosedRelay:
    def __init__(self,relay_identity,spool,*,allowed_public,membership=None,watch_limit=512):
        if not 1<=len(allowed_public)<=100:raise ValueError('Closed pilot requires 1..100 identities')
        if type(watch_limit) is not int or not 0<=watch_limit<=4096:raise ValueError('Invalid watch limit')
        self.spool=spool
        self.allowed={identity(public).hash:address(public) for public in allowed_public}
        self.membership=membership
        self.rate={};self.rate_lock=threading.Lock()
        # Format 2 hints: open links by id, and for a mailbox address the links that asked to be told.
        self.watch_limit=watch_limit
        self.links={};self.watchers={};self.watch_lock=threading.Lock()
        self.derived={}
        self.destination=RNS.Destination(relay_identity,RNS.Destination.IN,RNS.Destination.SINGLE,'lxmf','propagation')
        for path in (PUT_PATH,LXMPeer.MESSAGE_GET_PATH):
            self.destination.register_request_handler(path,self.request,allow=RNS.Destination.ALLOW_ALL,auto_compress=False)
        # No native upload callbacks or peer offer handlers: requests only.
        established=getattr(self.destination,'set_link_established_callback',None)
        if established is not None:established(self.link_established)
        # Now, for a request that came before the destination existed, and then for as long as the node runs.
        if forget_unanswered(self.destination):
            threading.Thread(target=self.keep_answering,name='relay-path-requests',daemon=True).start()

    def keep_answering(self,pause=.25):
        while True:
            time.sleep(pause)
            forget_unanswered(self.destination)

    def members(self):
        """Identity hash -> mailbox address of everyone admitted right now."""
        allowed=self.allowed
        if self.membership is not None:
            dynamic={}
            for public in self.membership.keys():
                # The lease is read on every request; deriving a key's hashes is done once.
                pair=self.derived.get(public)
                if pair is None:
                    if len(self.derived)>=4096:self.derived.clear()
                    pair=self.derived[public]=(identity(public).hash,address(public))
                dynamic[pair[0]]=pair[1]
            allowed={**allowed,**dynamic}
        return allowed

    def link_established(self,link):
        with self.watch_lock:
            if len(self.links)<max(64,4*self.watch_limit):self.links[link.link_id]=link
        link.set_link_closed_callback(self.link_closed)

    def link_closed(self,link):
        with self.watch_lock:
            self.links.pop(link.link_id,None)
            for recipient in [key for key,links in self.watchers.items() if link.link_id in links]:
                del self.watchers[recipient][link.link_id]
                if not self.watchers[recipient]:del self.watchers[recipient]

    def watch(self,recipient,link_id):
        """Two links for one mailbox at most; the older one stops being told."""
        with self.watch_lock:
            link=self.links.get(link_id)
            if link is None:return False
            links=self.watchers.get(recipient,{})
            if link_id not in links:
                if sum(map(len,self.watchers.values()))>=self.watch_limit:return False
                if len(links)>=2:del links[next(iter(links))]
            links[link_id]=dict(link=link,quiet_until=0)
            self.watchers[recipient]=links
            return True

    def hint(self,recipient):
        """After a commit only. A hint carries nothing and repeats at most every two seconds until the owner syncs."""
        with self.watch_lock:
            now=time.monotonic()
            due=[state for state in self.watchers.get(recipient,{}).values() if now>=state['quiet_until']]
            for state in due:state['quiet_until']=now+2
        for state in due:
            try:
                if state['link'].status==RNS.Link.ACTIVE:RNS.Packet(state['link'],HINT).send()
            except Exception:pass  # The owner's next request finds the mail anyway.

    def request(self,path,data,request_id,link_id,remote_identity,requested_at):
        """RNS entry point. Knows the link, which the format 2 mailbox request needs."""
        if path==LXMPeer.MESSAGE_GET_PATH and type(data) is list and len(data)==4:
            allowed=self.members()
            if remote_identity is None or remote_identity.hash not in allowed:
                return LXMPeer.ERROR_NO_ACCESS
            recipient=allowed[remote_identity.hash]
            try:
                skip,haves,budget,flags=data
                if type(flags) is not int or flags not in (0,SYNC_WATCH):
                    raise ValueError('Invalid mailbox request')
                watching=bool(flags&SYNC_WATCH) and self.watch(recipient,link_id)
                if watching:
                    # Before the read: mail stored from now on is either in this answer or hinted.
                    with self.watch_lock:
                        state=self.watchers.get(recipient,{}).get(link_id)
                        if state is not None:state['quiet_until']=0
                messages,remaining=self.spool.sync(recipient,skip if skip is not None else [],
                                                   haves if haves is not None else [],budget)
                return [SYNC_FORMAT,messages,remaining,watching]
            except (ValueError,OSError,sqlite3.Error):return LXMPeer.ERROR_NO_ACCESS
        return self.respond(path,data,request_id,remote_identity,requested_at)

    def respond(self,path,data,request_id,remote_identity,requested_at):
        allowed=self.members()
        if remote_identity is None or remote_identity.hash not in allowed:
            return LXMPeer.ERROR_NO_ACCESS
        if path==PUT_PATH:
            if type(data) is bytes and len(data)==32 and hasattr(self.spool,'held'):
                # Format 2: a sender asks, by id, whether a large ciphertext is still held,
                # before it uploads the same bytes again.
                try:return ['held' if self.spool.held(remote_identity.hash,data) else 'absent',data]
                except (OSError,sqlite3.Error):return ['unavailable']
            if type(data) is not bytes or not MIN_BLOB<=len(data)<=MAX_BLOB or data[:16] not in allowed.values():
                return ['rejected']
            with self.rate_lock:
                self.rate={key:value for key,value in self.rate.items() if key in allowed}
                now=time.monotonic();last,tokens=self.rate.get(remote_identity.hash,(now,4.0))
                tokens=min(4.0,tokens+max(0,now-last))
                if tokens<1:
                    self.rate[remote_identity.hash]=(now,tokens)
                    return ['rate_limited']
                self.rate[remote_identity.hash]=(now,tokens-1)
            try:
                stored=self.spool.put(remote_identity.hash,data)
                self.hint(data[:16])
                return ['stored',stored]
            except SpoolFull:return ['full']
            except ValueError:return ['rejected']
            except (OSError,sqlite3.Error):return ['unavailable']
        if path==LXMPeer.MESSAGE_GET_PATH:
            try:return self.spool.get(allowed[remote_identity.hash],data)
            except (ValueError,OSError,sqlite3.Error):return LXMPeer.ERROR_NO_ACCESS
        return LXMPeer.ERROR_NO_ACCESS
