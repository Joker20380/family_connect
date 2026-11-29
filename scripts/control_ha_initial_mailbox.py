"""Closed-first mailbox for the explicitly typed initial-admission history."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets

from scripts import control_ha_legacy_support as admission
from scripts.control_ha_initial import SCHEMA, digest, require
from scripts.control_ha_mailbox_startup import Startup, owned, unique

FIELDS = {'schema', 'operation', 'generation', 'target_sha256', 'plan_sha256', 'input_sha256',
          'custody_sha256', 'archive_sha256', 'support_public', 'support_uid'}


class InitialStartup(Startup):
    def __init__(self, manifest, *, owner_uid=0, control_ready=None):
        self.path = Path(manifest).absolute()
        self.owner_uid = owner_uid
        self.control_ready = control_ready
        self.fixture = owner_uid != 0
        raw = owned(self.path, owner_uid)
        self.manifest = json.loads(raw, object_pairs_hook=unique)
        require(type(self.manifest) is dict and set(self.manifest) == FIELDS and
                self.manifest['schema'] == SCHEMA, 'INITIAL_MAILBOX_SCHEMA')
        for name in FIELDS - {'schema', 'support_uid'}:
            size = 32 if name == 'operation' else 128 if name == 'support_public' else 64
            require(type(self.manifest[name]) is str and
                    re.fullmatch('[0-9a-f]{' + str(size) + '}', self.manifest[name]), 'INITIAL_MAILBOX_BINDING')
        require(type(self.manifest['support_uid']) is int and self.manifest['support_uid'] >= 0,
                'INITIAL_MAILBOX_UID')
        self.digest = hashlib.sha256(raw).hexdigest()
        self.process = admission.binding(os.getpid())
        self.challenge = secrets.token_hex(32)
        self.fence = None
        self.published = False
        self.used = False
        self.consumed = None
        self.seal = self.path.with_suffix('.reclosed.json')
        self.adopted = False

    def ticket(self):
        self.unchanged()
        return dict(schema=SCHEMA, generation=self.manifest['generation'], manifest_sha256=self.digest,
                    support_public_sha256=hashlib.sha256(bytes.fromhex(self.manifest['support_public'])).hexdigest(),
                    process=dict(self.process), challenge=self.challenge,
                    **{name:self.manifest[name] for name in ('operation','target_sha256','plan_sha256','custody_sha256')})

    def consume_value(self, value):
        require(self.fence is not None and self.published, 'INITIAL_MAILBOX_NOT_PUBLISHED')
        require(type(value) is dict and set(value) == {'action','ticket','witness'} and
                value['action'] == 'SUPPORT_INITIAL_ADMISSION', 'INITIAL_MAILBOX_REQUEST')
        with self.fence.lock:
            require(value['ticket'] == self.ticket(), 'INITIAL_STALE_TICKET')
            require(not self.seal.exists() and not self.seal.is_symlink() and not self.fence.sealed,
                    'INITIAL_MAILBOX_INVALIDATED')
            if self.consumed is not None:
                require(self.consumed['request_sha256'] == digest(value), 'INITIAL_WITNESS_ALREADY_CONSUMED')
                return self.observe()
            witness = value['witness']
            keys = {'schema','result','operation','target_sha256','plan_sha256','ticket_sha256','candidate_binding',
                    'archive_sha256','input_sha256','controller_uid','capture_permitted','custody_sha256'}
            require(type(witness) is dict and set(witness) == keys and witness['schema'] == SCHEMA and
                    witness['result'] == 'INITIAL_SUPPORT_SAMPLED', 'INITIAL_MAILBOX_WITNESS')
            require(type(witness['controller_uid']) is int and witness['controller_uid'] == self.owner_uid and
                    witness['capture_permitted'] is False, 'INITIAL_MAILBOX_AUTHORITY')
            require(all(witness[name] == self.manifest[name] for name in
                        ('operation','target_sha256','plan_sha256','custody_sha256','archive_sha256','input_sha256')) and
                    witness['ticket_sha256'] == digest(value['ticket']), 'INITIAL_MAILBOX_WITNESS_BINDING')
            binding = witness['candidate_binding']
            require(type(binding) is dict and set(binding) == {'pid','start','boot','command','cgroup'} and
                    binding['boot'] == self.process['boot'] and binding['pid'] != self.process['pid'],
                    'INITIAL_MAILBOX_PROCESS')
            require(admission.binding(binding['pid']) == binding and
                    Path('/proc', str(binding['pid'])).stat().st_uid == self.manifest['support_uid'],
                    'INITIAL_MAILBOX_CANDIDATE_CHANGED')
            self.fence.open_after_local_drain(self.manifest['generation'])
            self.consumed = dict(request_sha256=digest(value), witness_sha256=digest(witness),
                                 ticket_sha256=digest(value['ticket']))
            return self.observe()

    def consume(self, request):
        return self.consume_value(json.loads(owned(request, self.owner_uid), object_pairs_hook=unique))

    def observe(self):
        require(self.published and self.fence is not None, 'INITIAL_MAILBOX_NOT_PUBLISHED')
        ticket = self.ticket()
        return dict(history_type=SCHEMA, ticket=ticket, ticket_sha256=digest(ticket),
                    closed_before_publication=not self.adopted, restart_defaults_closed=not self.adopted,
                    root_owned_manifest=self.owner_uid == 0, fence=self.fence.observe(),
                    capture_permitted=False, consumed=self.consumed)
