"""Explicit pinned one-shot receiver admission; no installation, retry or remote cancellation."""
import argparse
from contextlib import ExitStack, contextmanager
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import sys
import time
import zipfile

from .capture_gate import Busy, Gate, GateError

ENTRIES = {
    'awg-register': ('register', 'script', ('register',), True),
    'mailbox-membership': ('chat-sync', 'script', (), False),
    'profile-snapshot': ('restricted-sync', 'archive', (), False),
    'profile-launcher': ('restricted-sync', 'profile-launcher', (), False),
    'fleet-agent': ('fleet-v1', 'script', (), False),
}
PR_SET_CHILD_SUBREAPER = 36
PR_GET_CHILD_SUBREAPER = 37
BOOTSTRAP = '''import json, os, runpy, sys, types
descriptor, spelling, kind, arguments, libraries, profile_command = json.loads(sys.argv[1])
if kind == 'profile-launcher':
    native_exec = os.execve
    def snapshot_exec(executable, argv, environment):
        expected_environment = {'PATH': '/usr/bin:/bin', 'LANG': 'C',
                                'SSH_ORIGINAL_COMMAND': 'restricted-sync'}
        if (executable != profile_command[0] or argv != profile_command or
                environment != expected_environment or os.getcwd() != '/'):
            raise ValueError('CAPTURE_PROFILE_EXEC')
        os.set_inheritable(libraries[0], True)
        native_exec(executable, [*argv[:-1], '/proc/self/fd/' + str(libraries[0])], environment)
    os.execve = snapshot_exec
elif kind == 'mesh-mailbox':
    for name, import_descriptor in zip(('messenger', 'messenger.membership'), libraries):
        imported = types.ModuleType(name)
        imported.__file__ = '/proc/self/fd/' + str(import_descriptor)
        imported.__package__ = 'messenger'
        if name == 'messenger':
            imported.__path__ = []
        sys.modules[name] = imported
        with open(imported.__file__, 'rb') as source:
            exec(compile(source.read(), imported.__file__, 'exec'), imported.__dict__)
        if name == 'messenger.membership':
            sys.modules['messenger'].membership = imported
else:
    sys.path[:0] = ['/proc/self/fd/' + str(item) for item in libraries]
sys.argv = [spelling, *arguments]
if kind == 'archive':
    runpy.run_path('/proc/self/fd/' + str(descriptor), run_name='__main__')
else:
    module = types.ModuleType('__main__')
    module.__file__ = spelling
    module.__package__ = None
    sys.modules['__main__'] = module
    with os.fdopen(descriptor, 'rb') as source:
        code = compile(source.read(), spelling, 'exec')
    exec(code, module.__dict__)
'''


def require(condition):
    if not condition:
        raise ValueError('CAPTURE_BINDING_REFUSED')


def unique(pairs):
    value = {}
    for name, item in pairs:
        require(name not in value)
        value[name] = item
    return value


def absolute(spelling):
    require(type(spelling) is str and spelling.startswith('/') and
            spelling == os.path.normpath(spelling) and not spelling.startswith('//'))
    path = Path(spelling)
    require(all(not item.is_symlink() for item in (path, *path.parents)))
    return path


def identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_uid, info.st_gid,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def pinned(stack, spelling, digest, limit, *, private=False):
    path = absolute(spelling)
    require(type(digest) is str and re.fullmatch('[0-9a-f]{64}', digest))
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    stack.callback(os.close, descriptor)
    before = os.fstat(descriptor)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
            before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o7022 and
            0 < before.st_size <= limit)
    if private:
        require(before.st_uid == os.geteuid() and stat.S_IMODE(before.st_mode) == 0o600)
    with os.fdopen(os.dup(descriptor), 'rb') as source:
        raw = source.read(limit + 1)
    require(len(raw) <= limit and hashlib.sha256(raw).hexdigest() == digest and
            identity(os.fstat(descriptor)) == identity(before) and
            identity(path.stat(follow_symlinks=False)) == identity(before))
    snapshot = os.memfd_create('fc-capture-source', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    stack.callback(os.close, snapshot)
    with os.fdopen(os.dup(snapshot), 'wb') as output:
        output.write(raw)
    os.lseek(snapshot, 0, os.SEEK_SET)
    fcntl.fcntl(snapshot, fcntl.F_ADD_SEALS,
                fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
    return snapshot, raw


def archive(descriptor):
    with os.fdopen(os.dup(descriptor), 'rb') as source:
        with zipfile.ZipFile(source) as bundle:
            names = bundle.namelist()
            require(names and len(names) == len(set(names)))
            require(all(not name.startswith('/') and '..' not in Path(name).parts for name in names))
    os.lseek(descriptor, 0, os.SEEK_SET)


def load(stack, path, digest):
    _, raw = pinned(stack, str(path), digest, 65536, private=True)
    binding = json.loads(raw, object_pairs_hook=unique)
    require(type(binding) is dict and set(binding) ==
            {'schema', 'kind', 'capture_gate', 'entry_path', 'entry_sha256', 'libraries'} and
            type(binding['schema']) is int and binding['schema'] == 1 and
            type(binding['kind']) is str and binding['kind'] in ENTRIES)
    command, form, arguments, local = ENTRIES[binding['kind']]
    original = os.environ.get('SSH_ORIGINAL_COMMAND')
    require(original == command or (local and original is None and not os.environ.get('SSH_CONNECTION')))
    gate = Gate(absolute(binding['capture_gate']))
    entry, native = pinned(stack, binding['entry_path'], binding['entry_sha256'], 32 * 1024 * 1024)
    if form == 'archive':
        archive(entry)
    else:
        compile(native, binding['entry_path'], 'exec')
    require(type(binding['libraries']) is list and len(binding['libraries']) <= 8)
    paths, libraries = {binding['entry_path']}, []
    for library in binding['libraries']:
        require(type(library) is dict and set(library) == {'path', 'sha256'} and
                type(library['path']) is str and library['path'] not in paths)
        paths.add(library['path'])
        descriptor, _ = pinned(stack, library['path'], library['sha256'], 32 * 1024 * 1024)
        archive(descriptor)
        libraries.append(descriptor)
    profile_command = None
    if form == 'profile-launcher':
        from .capture_profile import command
        profile_command = command(native, binding['libraries'], sys.executable)
    return gate, (entry, binding['entry_path'], form, arguments, libraries, profile_command)


def admission_policy(stack, gate, path, digest):
    require(gate.directory is not None)
    _, raw = pinned(stack, str(path), digest, 65536, private=True)
    value = json.loads(raw, object_pairs_hook=unique)
    require(type(value) is dict and set(value) == {'schema', 'generation', 'capture_gate'} and
            type(value['schema']) is int and value['schema'] == 1 and
            type(value['generation']) is str and re.fullmatch('[a-zA-Z0-9_-]{1,80}', value['generation']) and
            value['capture_gate'] == str(gate.directory))
    return value


def close_admission(gate, policy, policy_sha256, operation, manifest_sha256):
    require(type(operation) is str and re.fullmatch('[a-zA-Z0-9_-]{1,100}', operation) and
            type(manifest_sha256) is str and re.fullmatch('[a-f0-9]{64}', manifest_sha256))
    with ExitStack() as stack:
        value = admission_policy(stack, gate, policy, policy_sha256)
        descriptors = stack.enter_context(gate.opened())
        fcntl.flock(descriptors['admission.lock'], fcntl.LOCK_EX | fcntl.LOCK_NB)
        record = dict(schema=1, generation=value['generation'], operation=operation,
                      manifest_sha256=manifest_sha256, policy_sha256=policy_sha256)
        path = gate.directory / 'receiver-closed.json'
        encoded = json.dumps(record, sort_keys=True).encode() + b'\n'
        if path.exists() or path.is_symlink():
            _, raw = pinned(stack, str(path), hashlib.sha256(encoded).hexdigest(),
                            65536, private=True)
            require(json.loads(raw, object_pairs_hook=unique) == record)
        else:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, 'wb') as output:
                output.write(encoded)
                output.flush()
                os.fsync(output.fileno())
            os.fsync(descriptors['.'])
        return {**record, 'schema': 'fc-mesh-receiver-admission-v1', 'result': 'ADMISSION_CLOSED',
                'observed_at': time.time(), 'activation_permitted': False,
                'legacy_workloads': 'NOT_ATTESTED', 'descendants': 'NOT_ATTESTED'}


@contextmanager
def descendant_wait():
    library = ctypes.CDLL(None, use_errno=True)
    previous = ctypes.c_int()
    require(library.prctl(PR_GET_CHILD_SUBREAPER, ctypes.byref(previous), 0, 0, 0) == 0)
    require(previous.value == 0 and len(list(Path('/proc/self/task').iterdir())) == 1 and
            not Path(f'/proc/self/task/{os.getpid()}/children').read_text().strip())
    require(library.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) == 0)
    try:
        yield
    finally:
        require(library.prctl(PR_SET_CHILD_SUBREAPER, previous.value, 0, 0, 0) == 0)


def wait_descendants():
    failed = False
    while True:
        try:
            _, status = os.waitpid(-1, 0)
        except ChildProcessError:
            break
        failed = failed or os.waitstatus_to_exitcode(status) != 0
    return failed


def run(gate, invocation, *, policy=None, policy_sha256=None):
    entry, spelling, form, arguments, libraries, profile_command = invocation
    with ExitStack() as stack:
        if policy is not None:
            admission_policy(stack, gate, policy, policy_sha256)
            with gate.opened() as descriptors:
                fcntl.flock(descriptors['admission.lock'], fcntl.LOCK_SH | fcntl.LOCK_NB)
                try:
                    os.stat('receiver-closed.json', dir_fd=descriptors['.'], follow_symlinks=False)
                except FileNotFoundError:
                    stack.enter_context(gate.operation())
                else:
                    raise Busy('CAPTURE_RECEIVER_GENERATION_CLOSED')
        else:
            stack.enter_context(gate.operation())
        with descendant_wait():
            process = subprocess.Popen([sys.executable, '-I', '-B', '-c', BOOTSTRAP,
                                        json.dumps((entry, spelling, form, arguments, libraries, profile_command))],
                                       pass_fds=(entry, *libraries))
            outcome = process.wait()
            descendants_failed = wait_descendants()
            if outcome != 0 or descendants_failed:
                raise GateError('CAPTURE_NATIVE_UNSETTLED')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binding', type=Path, required=True)
    parser.add_argument('--binding-sha256', required=True)
    parser.add_argument('--admission-policy', type=Path)
    parser.add_argument('--admission-policy-sha256')
    parser.add_argument('--close-operation')
    parser.add_argument('--manifest-sha256')
    args = parser.parse_args(argv)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        with ExitStack() as stack:
            require((args.admission_policy is None) == (args.admission_policy_sha256 is None))
            gate, invocation = load(stack, args.binding, args.binding_sha256)
            if args.close_operation is not None:
                require(args.admission_policy is not None)
                print(json.dumps(close_admission(gate, args.admission_policy,
                    args.admission_policy_sha256, args.close_operation, args.manifest_sha256), sort_keys=True))
            else:
                require(args.manifest_sha256 is None)
                run(gate, invocation, policy=args.admission_policy,
                    policy_sha256=args.admission_policy_sha256)
        return 0
    except Busy:
        print('CAPTURE_BUSY', file=sys.stderr)
        return 75
    except (Exception, KeyboardInterrupt):
        print('CAPTURE_RECEIVER_REFUSED', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
