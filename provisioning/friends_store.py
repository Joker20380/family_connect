"""POSIX Friends configuration owner with durable, serialized sequence acceptance.

Private 0700/0600 files use the existing identity directory. This is not an encrypted
keyring. Neither a cache hit nor a successful write applies a VPN or grants entitlement.
"""
import fcntl
import os
import secrets
import stat
from contextlib import contextmanager

from device_identity.device import _private_directory, _read_key, _create_key, _FRIENDS_MARKER
from device_identity.friends import _exists
from .friends_catalog import GATEWAY_CHOICES, FriendsCatalogFloor, parse, fields, verify, verify_catalog, require
from . import server_list

_NAME = 'friends.configuration.json'
_MARKER = b'FC-FRIENDS-CONFIGURATION-1\n'
_LIMIT = 65536
_FLOOR = 'friends.catalog-floor.json'
_FLOOR_MARKER = b'FC-FRIENDS-CATALOG-FLOOR-1\n'
#: The servers of the signed list keep their replies apart: a schema-4 reply is about 3 KiB per
#: server of its catalogue, and the journal holds at most as many servers as a list may name.
_SERVER_NAME = 'friends.server-configuration.json'
_SERVER_FLOOR = 'friends.server-catalog-floor.json'
_SERVER_LIMIT = 262144


def listed(target):
    """A server of the signed list: an identifier of the form that is not one of the two built-in servers."""
    return type(target) is str and server_list.IDENT.fullmatch(target) is not None and target not in GATEWAY_CHOICES


class FriendsConfigurationStore:
    def __init__(self, path, device, anchor, *, selection=False, server=False):
        require(not (selection and server))
        self.path, self.device, self.anchor = path, device, anchor
        self.kind = 'server' if server else 'gateway' if selection else 'country'
        self.name = _SERVER_NAME if server else 'friends.gateway-configuration.json' if selection else _NAME
        self.floor_name = _SERVER_FLOOR if server else 'friends.gateway-catalog-floor.json' if selection else _FLOOR
        self.schema = 4 if server else 3 if selection else 2
        # The journal of the servers of the list is judged by the form of a name, not by the list of
        # today, so it stays readable when a server is taken out of the list.
        self.targets = None if server else GATEWAY_CHOICES if selection else ('ru', 'nl')
        self.limit = _SERVER_LIMIT if server else _LIMIT
        self.most = server_list.MAX_SERVERS if server else 2

    def accepts(self, target):
        return listed(target) if self.targets is None else target in self.targets

    @contextmanager
    def _locked(self):
        with _private_directory(self.path, create=False) as directory:
            lock = os.open('.lock', os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            try:
                info = os.fstat(lock)
                require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                        and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1)
                fcntl.flock(lock, fcntl.LOCK_EX)
                require(_read_key(directory, 'friends.initialized', len(_FRIENDS_MARKER)) == _FRIENDS_MARKER)
                # Ensure the caller still owns the same persisted identity, before any HTTP.
                require(_read_key(directory, 'reticulum.key', 64) == self.device._identity.get_private_key())
                require(_read_key(directory, 'wireguard.key', 32) == self.device._wireguard_key.private_bytes_raw())
                yield directory
            finally:
                os.close(lock)

    def _read(self, directory):
        exists = _exists(directory, self.name); marked = _exists(directory, self.name+'.initialized')
        require(exists == marked)
        if not exists:
            return {}
        require(_read_key(directory, self.name+'.initialized', len(_MARKER)) == _MARKER)
        info = os.stat(self.name, dir_fd=directory, follow_symlinks=False)
        require(0 < info.st_size <= self.limit)
        data = parse(_read_key(directory, self.name, info.st_size).decode('utf-8'))
        require(type(data) is dict and 1 <= len(data) <= self.most and all(self.accepts(target) for target in data))
        return data

    def _verify(self, reply, country, floor=0, previous_hash=None):
        if self.kind == 'server':
            return server_list.verify_configuration(reply, self.anchor, self.device.reference, country,
                                                    self.device._wireguard_key.private_bytes_raw(), floor=floor, previous_hash=previous_hash)
        return verify(reply, self.anchor, self.device.reference, country,
                      self.device._wireguard_key.private_bytes_raw(), floor=floor, previous_hash=previous_hash)

    def _floor_of(self, envelope):
        """Only the sequence and the hash of a public catalogue of this kind."""
        if self.kind == 'server':
            return FriendsCatalogFloor(*server_list.verify_catalog(envelope, self.anchor))
        return verify_catalog(envelope, self.anchor, schema=self.schema)

    def _catalog_floor(self, directory):
        exists, marked = _exists(directory, self.floor_name), _exists(directory, self.floor_name+'.initialized')
        require(exists or not marked)
        if marked:
            require(_read_key(directory, self.floor_name+'.initialized', len(_FLOOR_MARKER)) == _FLOOR_MARKER)
        if not exists:
            return None
        size = os.stat(self.floor_name, dir_fd=directory, follow_symlinks=False).st_size
        require(0 < size <= 16384)
        record = parse(_read_key(directory, self.floor_name, size).decode('utf-8'))
        fields(record, 'schema device catalog')
        require(type(record['schema']) is int and record['schema'] == 1 and record['device'] == self.device.reference)
        self._floor_of(record['catalog'])
        if not marked:
            _create_key(directory, self.floor_name+'.initialized', _FLOOR_MARKER)
        return record['catalog']

    def _current(self, directory, additional=None):
        cache = self._read(directory)
        entries = [(reply['catalog'], self._verify(reply, country)) for country, reply in cache.items()]
        saved = self._catalog_floor(directory)
        for envelope in (saved, additional):
            if envelope is not None:
                entries.append((envelope, self._floor_of(envelope)))
        floor = max((entry.sequence for _, entry in entries), default=0)
        highest = [(envelope, entry) for envelope, entry in entries if entry.sequence == floor]
        require(len({entry.catalog_hash for _, entry in highest}) <= 1)
        return cache, highest[0] if highest else (None, None), saved

    def signed_floors(self):
        with self._locked() as directory:
            cache, (envelope, _floor), saved = self._current(directory)
            return [envelope] if saved is not None else [reply['catalog'] for reply in cache.values()]

    def merge_catalog_floor(self, envelope):
        """Persist a verified public high-water mark, without changing device profiles."""
        import json
        if envelope is None:
            return
        with self._locked() as directory:
            _cache, (highest, floor), saved = self._current(directory, envelope)
            if highest is None or saved == highest:
                return
            raw = json.dumps(dict(schema=1, device=self.device.reference, catalog=highest),
                             separators=(',', ':'), allow_nan=False).encode()
            require(len(raw) <= 16384)
            temporary = '.friends-floor-'+secrets.token_hex(16)
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                with os.fdopen(descriptor, 'wb') as output:
                    output.write(raw)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, self.floor_name, src_dir_fd=directory, dst_dir_fd=directory)
                os.fsync(directory)
            finally:
                if _exists(directory, temporary):
                    os.unlink(temporary, dir_fd=directory)
            checked = self._catalog_floor(directory)
            readback = self._floor_of(checked)
            require(checked == highest and (readback.sequence, readback.catalog_hash) == (floor.sequence, floor.catalog_hash))

    def accept(self, country, fetch):
        """fetch(floor, hash) -> response; serialize verification, fetch and durable save.

        Never returns a stale profile after HTTP denial or malformed new configuration.
        Caller runs off the GUI thread. A single lock protects both countries' floor.
        """
        require(self.accepts(country))
        with self._locked() as directory:
            cache, (_envelope, accepted_floor), _saved = self._current(directory)
            floor = accepted_floor.sequence if accepted_floor else 0
            previous = accepted_floor.catalog_hash if accepted_floor else None
            response = fetch(floor, previous)
            accepted = self._verify(response, country, floor, previous)
            # The newest reply stands last; when the journal of the list is full, the oldest server leaves.
            cache.pop(country, None)
            cache[country] = response
            while len(cache) > self.most:
                del cache[next(iter(cache))]
            import json
            raw = json.dumps(cache, separators=(',', ':'), allow_nan=False).encode()
            require(len(raw) <= self.limit)
            if not _exists(directory, self.name+'.initialized'):
                _create_key(directory, self.name+'.initialized', _MARKER)
            temporary = '.friends-config-'+secrets.token_hex(16)
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
                os.replace(temporary, self.name, src_dir_fd=directory, dst_dir_fd=directory)
                os.fsync(directory)
            finally:
                if _exists(directory, temporary):os.unlink(temporary, dir_fd=directory)
            return accepted
