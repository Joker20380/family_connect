"""Disposable-container systemd accounting probe; no authority or R2 execution."""

import argparse
import ast
import ctypes
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import time


PROPERTIES = ('Id', 'LoadState', 'ActiveState', 'SubState', 'Type', 'Transient',
              'FragmentPath', 'DropInPaths', 'MainPID', 'InvocationID', 'ControlGroup',
              'ExecMainStartTimestampMonotonic', 'ExecStart', 'NeedDaemonReload',
              'Restart', 'RestartUSec', 'RestartPreventExitStatus', 'StartLimitIntervalUSec', 'UMask')


def command(argv):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise RuntimeError(json.dumps(dict(argv=argv, returncode=result.returncode,
                                          stdout=result.stdout, stderr=result.stderr)))
    return result.stdout.strip()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def properties(unit):
    raw = command(['systemctl', '--user', 'show', unit, '-p', ','.join(PROPERTIES)])
    return dict(line.split('=', 1) for line in raw.splitlines()), raw


def typed(unit, name):
    signatures = {'ExecStart': 'a(sasbttttuii)', 'ExecStartEx': 'a(sasasttttuii)'}
    signature = signatures[name]
    library = ctypes.CDLL('libsystemd.so.0')
    pointer = ctypes.c_void_p
    declarations = {
        'sd_bus_new': [ctypes.POINTER(pointer)],
        'sd_bus_set_address': [pointer, ctypes.c_char_p],
        'sd_bus_set_bus_client': [pointer, ctypes.c_int],
        'sd_bus_start': [pointer],
        'sd_bus_get_property': [pointer, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
                               ctypes.c_char_p, pointer, ctypes.POINTER(pointer), ctypes.c_char_p],
        'sd_bus_message_enter_container': [pointer, ctypes.c_char, ctypes.c_char_p],
        'sd_bus_message_exit_container': [pointer],
        'sd_bus_message_read_basic': [pointer, ctypes.c_char, pointer],
        'sd_bus_message_unref': [pointer], 'sd_bus_unref': [pointer]}
    for symbol, arguments in declarations.items():
        getattr(library, symbol).argtypes = arguments
        getattr(library, symbol).restype = pointer if symbol.endswith('_unref') else ctypes.c_int
    def checked(symbol, *arguments):
        result = getattr(library, symbol)(*arguments)
        if result < 0:
            raise RuntimeError(symbol + ':' + os.strerror(-result))
        return result
    connection, message = pointer(), pointer()
    checked('sd_bus_new', ctypes.byref(connection))
    try:
        address = 'unix:path=' + os.environ['XDG_RUNTIME_DIR'] + '/systemd/private'
        checked('sd_bus_set_address', connection, address.encode())
        checked('sd_bus_set_bus_client', connection, 0)
        checked('sd_bus_start', connection)
        escaped = ''.join(chr(value) if chr(value).isascii() and chr(value).isalnum()
                          else '_' + format(value, '02x') for value in unit.encode())
        object_path = '/org/freedesktop/systemd1/unit/' + escaped
        checked('sd_bus_get_property', connection, b'org.freedesktop.systemd1', object_path.encode(),
                b'org.freedesktop.systemd1.Service', name.encode(), None, ctypes.byref(message), signature.encode())
        def basic(kind):
            classes = {'s': ctypes.c_char_p, 'b': ctypes.c_int, 't': ctypes.c_uint64,
                       'u': ctypes.c_uint32, 'i': ctypes.c_int32}
            value = classes[kind]()
            present = checked('sd_bus_message_read_basic', message, kind.encode(), ctypes.byref(value))
            if not present:
                return None
            return value.value.decode() if kind == 's' else bool(value.value) if kind == 'b' else value.value
        def strings():
            checked('sd_bus_message_enter_container', message, b'a', b's')
            values = []
            while (value := basic('s')) is not None:
                values.append(value)
            checked('sd_bus_message_exit_container', message)
            return values
        checked('sd_bus_message_enter_container', message, b'a', signature[1:].encode())
        entries = []
        while checked('sd_bus_message_enter_container', message, b'r', signature[2:-1].encode()):
            entry = [basic('s'), strings(), strings() if name == 'ExecStartEx' else basic('b')]
            entry.extend(basic(kind) for kind in 'ttttuii')
            entries.append(entry)
            checked('sd_bus_message_exit_container', message)
        checked('sd_bus_message_exit_container', message)
        return {'type': signature, 'data': entries}
    finally:
        library.sd_bus_message_unref(message)
        library.sd_bus_unref(connection)


def file_record(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        metadata = os.fstat(descriptor)
        with os.fdopen(os.dup(descriptor), 'rb') as stream:
            content = stream.read()
        after = os.fstat(descriptor)
        current = Path(path).lstat()
        fields = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        if fields(metadata) != fields(after) or fields(after) != fields(current):
            raise RuntimeError('READ_FILE_CHANGED')
        return dict(path=str(path), sha256=hashlib.sha256(content).hexdigest(), uid=metadata.st_uid,
                    gid=metadata.st_gid, mode=metadata.st_mode & 0o777, inode=metadata.st_ino, device=metadata.st_dev)
    finally:
        os.close(descriptor)


def snapshot(unit, descriptor, source, config):
    started = time.monotonic_ns()
    state, raw = properties(unit)
    pid = int(state['MainPID'])
    process = Path('/proc') / str(pid)
    poller = select.poll()
    poller.register(descriptor, select.POLLIN)
    alive_before = not poller.poll(0)
    typed_start, typed_extended = typed(unit, 'ExecStart'), typed(unit, 'ExecStartEx')
    stat_raw = (process / 'stat').read_text()
    executable = os.readlink(process / 'exe')
    value = dict(started_monotonic_ns=started, observed_at=time.time(), reader_pid=os.getpid(), unit=state, raw=raw,
                 typed_start=typed_start, typed_extended=typed_extended,
                 process=dict(pid=pid, starttime=stat_raw.rsplit(')', 1)[1].split()[19],
                              stat_raw=stat_raw, argv=(process / 'cmdline').read_bytes().decode().rstrip('\0').split('\0'),
                              cgroup=(process / 'cgroup').read_text(), executable=executable,
                              executable_sha256=sha(process / 'exe'), uid=process.stat().st_uid),
                 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                 command_executable=file_record(Path(typed_extended['data'][0][0]).resolve(strict=True)),
                 files={label: file_record(path) for label, path in
                        [('source', source), ('config', config), ('unit', state['FragmentPath'])]},
                 pidfd_alive_before=alive_before, descriptor=descriptor)
    value['typed_confirm'] = typed(unit, 'ExecStartEx')
    value['command_executable_confirm'] = file_record(Path(typed_extended['data'][0][0]).resolve(strict=True))
    value['unit_confirm'], value['raw_confirm'] = properties(unit)
    value['pidfd_alive_after'] = not poller.poll(0)
    value['finished_monotonic_ns'] = time.monotonic_ns()
    return value


def installer_commands(source, launcher):
    if sha(source) != '5ffbcad535d7d576f5d1ffbe87880bf8e21c4c79286bb943a121131f65aad7f2':
        raise RuntimeError('FROZEN_INSTALLER_SOURCE_CHANGED')
    module = ast.parse(Path(source).read_text())
    install = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == 'install')
    loop = next(node for node in ast.walk(install) if isinstance(node, ast.For) and
                isinstance(node.target, ast.Name) and node.target.id == 'argv')
    return eval(compile(ast.Expression(loop.iter), '<frozen-installer-command-tuple>', 'eval'),
                {'__builtins__': {}, 'LAUNCHER_UNIT': launcher})


def run(output, frozen, review=None):
    if not (Path('/.dockerenv').exists() and os.environ.get('FC_LOGIN_SYSTEMD_DISPOSABLE') == 'review-only'
            and os.environ.get('XDG_RUNTIME_DIR') == '/run/user/' + str(os.geteuid())
            and not os.environ.get('SSH_AUTH_SOCK') and not os.environ.get('DBUS_SESSION_BUS_ADDRESS')
            and not Path('/dev/kvm').exists()):
        raise RuntimeError('DISPOSABLE_CONTAINER_REQUIRED')
    output.mkdir(mode=0o700, exist_ok=True)
    root = Path('/tmp/fc-invariance')
    root.mkdir(mode=0o700)
    source, config = root / 'owner.py', root / 'owner.json'
    source.write_text('import time\ntime.sleep(600)\n')
    config.write_text('{"scope":"inert-process-no-authority"}\n')
    units = Path.home() / '.config/systemd/user'
    units.mkdir(parents=True, mode=0o700, exist_ok=True)
    report = dict(scope='CONTAINER_ACCOUNTING_NOT_R2', manager_version=command(['/usr/lib/systemd/systemd', '--version']),
                  systemctl_version=command(['systemctl', '--version']),
                  manager_sha256=sha('/usr/lib/systemd/systemd'), systemctl_sha256=sha('/usr/bin/systemctl'),
                  frozen_sha256=sha(frozen), cgroup=Path('/proc/self/cgroup').read_text(),
                  mountinfo=Path('/proc/self/mountinfo').read_text(),
                  namespaces={name: os.readlink('/proc/self/ns/' + name) for name in ('pid', 'mnt', 'cgroup', 'net')},
                  cases=[], substitutions=['inert OWNER process/config', 'oneshot inert launcher',
                       'container root user rather than PAM login', 'no SSH agent/credentials/network',
                       'exact systemd command sequence only, not full installer authorization/files protocol'])
    for mode in ('transient-split', 'persistent-split', 'transient-enable', 'transient-exact',
                 'transient-intended-exact'):
        unit = 'fc-invariance-' + mode + '.service'
        launcher = 'fc-invariance-launcher-' + mode + '.service'
        argv = ['/usr/bin/python3.14', '-I', str(source), '--config', str(config)]
        if mode.startswith('persistent'):
            (units / unit).write_text('[Service]\nType=exec\nExecStart=' + ' '.join(argv) + '\n')
            command(['systemctl', '--user', 'daemon-reload'])
            command(['systemctl', '--user', 'start', unit])
        else:
            creation = ['systemd-run', '--user', '--unit=' + unit, '--property=Type=exec']
            if mode == 'transient-intended-exact':
                creation += ['-p', 'Restart=on-failure', '-p', 'RestartSec=5',
                             '-p', 'RestartPreventExitStatus=78', '-p', 'StartLimitIntervalSec=0', '-p', 'UMask=0077']
            command([*creation, *argv])
        state, unused_raw = properties(unit)
        descriptor = os.pidfd_open(int(state['MainPID']))
        case = dict(mode=mode, unit=unit, commands=[], observations=[])
        report['cases'].append(case)
        try:
            case['observations'].append(snapshot(unit, descriptor, source, config))
            (units / launcher).write_text('[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/usr/bin/true\n'
                                          '[Install]\nWantedBy=default.target\n')
            if mode.endswith('exact'):
                sequence = [['systemd-analyze', '--user', 'verify', str(units / launcher)],
                            *installer_commands(frozen, launcher)]
            elif mode.endswith('enable'):
                sequence = [['systemctl', '--user', 'enable', launcher], ['systemctl', '--user', 'start', launcher]]
            else:
                sequence = [['systemctl', '--user', 'daemon-reload'],
                            ['systemctl', '--user', 'enable', launcher], ['systemctl', '--user', 'start', launcher]]
            for arguments in sequence:
                case['commands'].append(dict(argv=arguments, stdout=command(arguments)))
                case['observations'].append(snapshot(unit, descriptor, source, config))
            case['raw_invariant'] = all(value['unit']['ExecStart'] == case['observations'][0]['unit']['ExecStart']
                                        for value in case['observations'])
            first, last = case['observations'][0], case['observations'][-1]
            poller = select.poll()
            poller.register(descriptor, select.POLLIN)
            case['pidfd_witness'] = dict(pidfd_held_continuously=True, readable=bool(poller.poll(0)),
                pid=first['process']['pid'], reader_pid=os.getpid(), boot_id=first['boot_id'],
                start_ns=first['started_monotonic_ns'], end_ns=time.monotonic_ns())
            if review is not None:
                namespace = {'__name__': '_isolated_invariance_review'}
                exec(compile(review.read_bytes(), str(review), 'exec'), namespace)
                binding = dict(operation='review-' + mode, plan_sha256=sha(source), target=unit,
                               config_sha256=sha(config), expires_at=int(time.time()) + 60)
                expected = dict(scope='SOURCE_REVIEW_ONLY', binding=binding, unit=first['unit'],
                                process=first['process'], files=first['files'],
                                command=namespace['command_record'](first)[0])
                before, after = [dict(binding=binding, observation=value) for value in (first, last)]
                case['review_input'] = dict(expected=expected, before=before, after=after,
                    observed_digests=[namespace['digest'](value) for value in (before, after)],
                    lifetime=case['pidfd_witness'], now=time.time())
                case['review_verdict'] = namespace['review_invariance'](**case['review_input'])
        finally:
            (output / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
            command(['systemctl', '--user', 'stop', unit])
            os.close(descriptor)
    print(json.dumps({entry['mode']: entry['raw_invariant'] for entry in report['cases']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--review', type=Path)
    arguments = parser.parse_args()
    run(arguments.output, arguments.frozen, arguments.review)
