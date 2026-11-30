"""Typed initial-support admission journal; no replacement-history synthesis."""
from contextlib import contextmanager
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

from scripts.control_ha_mailbox_startup import encoded, unique

SCHEMA = 'fc-support-initial-v1'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def private(path, *, directory=False, limit=1024**2):
    path = Path(path).absolute()
    for parent in (path, *path.parents):
        info = parent.lstat()
        require(not stat.S_ISLNK(info.st_mode), 'INITIAL_SYMLINK')
        require(info.st_uid in (0, os.geteuid()) and
                (not info.st_mode & 0o022 or stat.S_ISDIR(info.st_mode) and info.st_mode & stat.S_ISVTX),
                'INITIAL_PATH_OWNER')
    info = path.lstat()
    require((stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)) and
            info.st_uid == os.geteuid(), 'INITIAL_CONTROL_OWNER')
    if not directory:
        require(info.st_nlink == 1 and info.st_size <= limit, 'INITIAL_CONTROL_FILE')
    return path


def read(path):
    path = private(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        raw = stream.read(1024**2 + 1)
    require(len(raw) <= 1024**2, 'INITIAL_CONTROL_SIZE')
    return json.loads(raw, object_pairs_hook=unique)


def save(path, value, *, replace=False, mode=0o600):
    path = Path(path)
    require(mode in (0o600, 0o644), 'INITIAL_CONTROL_MODE')
    private(path.parent, directory=True)
    raw = encoded(value)
    require(len(raw) <= 1024**2, 'INITIAL_CONTROL_SIZE')
    if not replace and (path.exists() or path.is_symlink()):
        require(read(path) == value, 'INITIAL_RECEIPT_CHANGED')
        require(stat.S_IMODE(path.stat().st_mode) == mode, 'INITIAL_CONTROL_MODE')
        return
    temporary = path.parent / ('.write-' + os.urandom(16).hex())
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            os.fchmod(stream.fileno(), mode)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            library=ctypes.CDLL(None,use_errno=True)
            rename=library.renameat2
            rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
            rename.restype=ctypes.c_int
            if rename(-100,os.fsencode(temporary),-100,os.fsencode(path),1)!=0:
                error=ctypes.get_errno()
                raise OSError(error,os.strerror(error))
    finally:
        temporary.unlink(missing_ok=True)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


@contextmanager
def serialized(registry):
    registry = private(registry, directory=True)
    descriptor = os.open(registry / 'controller.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        private(registry / 'controller.lock')
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('INITIAL_CONTROLLER_BUSY') from None
        yield
    finally:
        os.close(descriptor)


class Initial:
    def __init__(self, registry, backend):
        self.registry = Path(registry).absolute()
        self.backend = backend

    def active(self):
        path = self.registry / 'active.json'
        value = read(path) if path.exists() else {}
        require(type(value) is dict and len(value) <= 32, 'INITIAL_REGISTRY')
        return value

    def plan(self, operation):
        require(type(operation) is str and re.fullmatch('[0-9a-f]{32}', operation), 'INITIAL_OPERATION')
        root = self.registry / operation
        value = read(root / 'plan.json')
        require(value['schema'] == SCHEMA and value['operation'] == operation and value['root'] == str(root),
                'INITIAL_PLAN')
        return value

    def selected(self, plan):
        active = self.active()
        require(all(active.get(resource) == plan['operation'] for resource in plan['resources']),
                'INITIAL_SUPERSEDED')

    def prepare(self, configuration, operation, *, predecessor=None):
        require(type(operation) is str and re.fullmatch('[0-9a-f]{32}', operation), 'INITIAL_OPERATION')
        with serialized(self.registry):
            root = self.registry / operation
            if (root / 'plan.json').exists():
                plan = self.plan(operation)
                require(plan['configuration'] == configuration and plan['predecessor_operation'] == predecessor,
                        'INITIAL_INPUT_CHANGED')
                self.backend.validate(plan)
                self.select(plan)
                return plan
            observed = self.backend.preflight(configuration)
            require(observed['custody']['scope'] == 'isolated-synthetic', 'OWNERSHIP_TRANSFER_PROOF_REQUIRED')
            resources = observed['resources']
            require(type(resources) is list and len(resources) == 2 and len(set(resources)) == 2 and
                    all(re.fullmatch('[0-9a-f]{64}', resource) for resource in resources), 'INITIAL_RESOURCES')
            active = self.active()
            occupied = {active[resource] for resource in resources if resource in active}
            previous = None
            if predecessor is None:
                require(not occupied, 'INITIAL_TARGET_ALREADY_OWNED')
            else:
                require(occupied == {predecessor} and predecessor != operation, 'INITIAL_PREDECESSOR_SELECTION')
                prior = self.plan(predecessor)
                require(prior['resources'] == resources and prior['configuration'] == configuration,
                        'INITIAL_PREDECESSOR_TARGET')
                previous = self.backend.absence(prior)
                require(previous['authority_unusable'] is True and previous['writers_absent'] is True and
                        previous['mailbox_closed_or_absent'] is True, 'INITIAL_PREDECESSOR_NOT_FENCED')
                self.backend.validate(prior)
                observed = prior['inputs']
                previous = dict(previous, history=self.history(prior), plan_sha256=digest(prior))
            require(not root.exists() and not root.is_symlink(), 'INITIAL_PARTIAL_PREPARATION')
            root.mkdir(mode=0o700)
            plan = dict(schema=SCHEMA, operation=operation, root=str(root), configuration=configuration,
                        resources=resources, inputs=observed, boot=self.backend.boot(),
                        generation=os.urandom(32).hex(), predecessor_operation=predecessor,
                        predecessor=previous, capture_permitted=False)
            save(root / 'plan.json', plan)
            self.select(plan)
            return plan

    def select(self, plan):
        active = self.active()
        require(all(active.get(resource) in (None, plan['predecessor_operation'], plan['operation'])
                    for resource in plan['resources']), 'INITIAL_TARGET_ALREADY_OWNED')
        require(plan['boot'] == self.backend.boot(), 'INITIAL_BOOT_CHANGED')
        active.update({resource: plan['operation'] for resource in plan['resources']})
        save(self.registry / 'active.json', active, replace=True)

    def history(self, plan):
        root = Path(plan['root'])
        return {path.name: digest(read(path)) for path in sorted(root.glob('*.json'))}

    def run(self, operation):
        try:
            return self._run(operation)
        except Exception as error:
            if type(operation) is str and re.fullmatch('[0-9a-f]{32}', operation):
                root = self.registry / operation
                if (root / 'plan.json').exists():
                    reason = str(error) if re.fullmatch('[A-Z][A-Z0-9_]{1,100}', str(error)) else type(error).__name__
                    try:
                        save(root / ('unknown-' + digest(dict(reason=reason)) + '.json'),
                             dict(schema=SCHEMA, result='UNKNOWN', operation=operation, reason=reason,
                                  capture_permitted=False))
                    except Exception:
                        pass
            raise

    def _run(self, operation):
        with serialized(self.registry):
            plan = self.plan(operation)
            self.selected(plan)
            require(plan['boot'] == self.backend.boot(), 'INITIAL_BOOT_CHANGED')
            self.backend.validate(plan)
            root = Path(plan['root'])
            if (root / 'complete.json').exists():
                expected = read(root / 'complete.json')
                require(self.backend.observe(plan, read(root / 'request.json')) == expected['observed'],
                        'INITIAL_COMPLETED_EFFECT_CHANGED')
                return expected
            deadline = time.monotonic() + 45
            if not (root / 'stage-intent.json').exists():
                save(root / 'stage-intent.json', dict(plan_sha256=digest(plan)))
            self.backend.stage(plan)
            process = self.backend.process(plan)
            if not (root / 'start-intent.json').exists():
                require(process is None, 'INITIAL_UNEXPECTED_PROCESS')
                save(root / 'start-intent.json', dict(plan_sha256=digest(plan), boot=plan['boot']))
                self.backend.start(plan)
            while process is None:
                require(time.monotonic() < deadline, 'INITIAL_START_UNKNOWN')
                process = self.backend.process(plan)
                if process is None:
                    self.backend.wait(min(.02, max(0, deadline-time.monotonic())))
            authority = dict(schema=1, binding=process, archive_sha256=plan['inputs']['archive_sha256'])
            save(root / 'authority-intent.json', authority)
            self.selected(plan)
            self.backend.authorize(plan, authority)
            while not self.backend.ready(plan, process):
                require(time.monotonic() < deadline, 'INITIAL_READINESS_UNKNOWN')
                self.backend.wait(min(.05, max(0, deadline-time.monotonic())))
            ticket = self.backend.ticket(plan)
            request = dict(action='SUPPORT_INITIAL_ADMISSION', ticket=ticket,
                           witness=dict(schema=SCHEMA, result='INITIAL_SUPPORT_SAMPLED', operation=operation,
                               target_sha256=digest(plan['resources']), plan_sha256=digest(plan),
                               ticket_sha256=digest(ticket), candidate_binding=process,
                               archive_sha256=plan['inputs']['archive_sha256'],
                               input_sha256=digest(plan['inputs']), controller_uid=os.geteuid(),
                               capture_permitted=False, custody_sha256=digest(plan['inputs']['custody'])))
            save(root / 'request.json', request)
            self.backend.consume(plan, request)
            observed = self.backend.observe(plan, request)
            result = dict(schema=SCHEMA, result='INITIAL_SUPPORT_COMPLETE', operation=operation,
                          plan_sha256=digest(plan), request_sha256=digest(request), observed=observed,
                          capture_permitted=False)
            save(root / 'complete.json', result)
            return result

    def admit_boot(self, configuration, *, run=None):
        current_boot=self.backend.boot()
        target=digest(configuration)
        path=self.registry/('boot-'+digest(dict(boot=current_boot,target=target))+'.json')
        with serialized(self.registry):
            if path.exists():
                intent=read(path)
                require(intent['schema']==SCHEMA and intent['boot']==current_boot and
                        intent['configuration_sha256']==target,'INITIAL_BOOT_INTENT_CHANGED')
            else:
                inputs=self.backend.preflight(configuration)
                active=self.active()
                selected={active[resource] for resource in inputs['resources'] if resource in active}
                require(len(selected)<=1,'INITIAL_BOOT_TARGET_CONFLICT')
                predecessor=next(iter(selected)) if selected else None
                if predecessor:
                    prior=self.plan(predecessor)
                    require(prior['boot']!=current_boot,'INITIAL_SAME_BOOT_REQUIRES_EXPLICIT_CONTINUATION')
                    absence=self.backend.absence(prior)
                    require(absence['authority_unusable'] and absence['writers_absent'] and
                            absence['mailbox_closed_or_absent'],'INITIAL_PREDECESSOR_NOT_FENCED')
                    self.backend.validate(prior)
                    inputs=prior['inputs']
                intent=dict(schema=SCHEMA,boot=current_boot,configuration_sha256=target,
                            operation=os.urandom(16).hex(),predecessor_operation=predecessor,inputs=inputs)
                save(path,intent)
        plan=self.prepare(configuration,intent['operation'],predecessor=intent['predecessor_operation'])
        require(plan['inputs']==intent['inputs'],'INITIAL_BOOT_INPUT_CHANGED')
        return (run or self.run)(plan['operation'])
