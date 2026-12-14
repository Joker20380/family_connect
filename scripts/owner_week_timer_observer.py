"""Finite sandbox-only unit references on one persistent sd-bus connection."""

import ctypes
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core

TEST = Path('/opt/fc-test')
SOCKET = TEST / 'timer-observer.sock'
UNITS = tuple('family-connect-' + name + suffix for name in
              ('credential-renewal', 'restricted-directory-sync') for suffix in ('.timer', '.service'))


class BusError(ctypes.Structure):
    _fields_ = [('name', ctypes.c_char_p), ('message', ctypes.c_char_p), ('owned', ctypes.c_int)]


class Bus:
    def __init__(self):
        self.library = ctypes.CDLL('libsystemd.so.0')
        self.connection = ctypes.c_void_p()
        self.library.sd_bus_open_system.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        self.library.sd_bus_unref.argtypes = [ctypes.c_void_p]
        self.library.sd_bus_message_unref.argtypes = [ctypes.c_void_p]
        self.library.sd_bus_error_free.argtypes = [ctypes.POINTER(BusError)]
        self.library.sd_bus_get_unique_name.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
        self.library.sd_bus_call_method.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p,
            ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(BusError), ctypes.POINTER(ctypes.c_void_p), ctypes.c_char_p]
        core.require(self.library.sd_bus_open_system(ctypes.byref(self.connection)) >= 0, 'TIMER_DBUS_OPEN_FAILED')
        unique = ctypes.c_char_p()
        core.require(self.library.sd_bus_get_unique_name(self.connection, ctypes.byref(unique)) >= 0, 'TIMER_DBUS_ID_FAILED')
        self.unique = unique.value.decode()

    def call(self, member, unit):
        error, reply = BusError(), ctypes.c_void_p()
        try:
            result = self.library.sd_bus_call_method(self.connection, b'org.freedesktop.systemd1',
                b'/org/freedesktop/systemd1', b'org.freedesktop.systemd1.Manager', member.encode(),
                ctypes.byref(error), ctypes.byref(reply), b's', ctypes.c_char_p(unit.encode()))
            if result < 0:
                category = error.name.decode() if error.name else 'NO_ERROR_NAME'
                raise ValueError('TIMER_DBUS_' + member + ':' + category)
        finally:
            self.library.sd_bus_message_unref(reply)
            self.library.sd_bus_error_free(ctypes.byref(error))

    def close(self):
        self.library.sd_bus_unref(self.connection)


def observation_paths(root):
    if root is None:
        return TEST, SOCKET
    from scripts import owner_week_issuance_execution as execution
    root = Path(root)
    core.require(root == execution.native_observation_root(root.name), 'TIMER_OBSERVER_NATIVE_ROOT')
    execution.native_observation_binding(json.loads((root / 'configuration.json').read_bytes()))
    return root, root / 'timer-observer.sock'


def request(action='check', *, root=None):
    root, socket_path = observation_paths(root)
    core.require(action in ('check', 'release'), 'TIMER_OBSERVER_ACTION')
    expected = json.loads((root / 'timer-observer.ready.json').read_bytes())
    core.require(expected['boot'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip() and
                 expected['starttime'] == sandbox.process_start(expected['pid']), 'TIMER_OBSERVER_REPLACED')
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(3)
        connection.connect(str(socket_path))
        peer_pid, peer_uid, unused_gid = struct.unpack('3i', connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        core.require(peer_pid == expected['pid'] and peer_uid == os.getuid(), 'TIMER_OBSERVER_PEER')
        connection.sendall(json.dumps(dict(action=action, operation=expected['operation'], boot=expected['boot'])).encode())
        payload = b''
        while chunk := connection.recv(4096):
            payload += chunk
            core.require(len(payload) < 32768, 'TIMER_OBSERVER_RESPONSE_LIMIT')
    result = json.loads(payload)
    core.require(result.get('identity') == expected and result.get('status') == 'PASS', 'TIMER_OBSERVER_LOST')
    return result


def start(operation, *, timeout=120, root=None):
    native = root is not None
    root, unused_socket = observation_paths(root)
    core.require(type(timeout) is int and 30 <= timeout <= 300, 'TIMER_OBSERVER_BOUNDED_TIMEOUT')
    core.require(not (root / 'timer-observer.intent.json').exists(), 'TIMER_OBSERVER_NO_REPLAY')
    sandbox.save(root / 'timer-observer.intent.json', dict(operation=operation, outcome='UNKNOWN', replay=False))
    arguments = ['/usr/bin/python3.14', '-B', '/opt/fc-source/scripts/owner_week_timer_observer.py', operation, str(timeout)]
    if native:
        arguments.append('--native')
    subprocess.Popen(arguments,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + 3
    while not (root / 'timer-observer.ready.json').exists() and time.monotonic() < deadline:
        core.require(not (root / 'timer-observer.failure.json').exists(), 'TIMER_OBSERVER_START_FAILED')
        time.sleep(.025)
    result = request(root=root if native else None)
    sandbox.save(root / 'timer-observer.ack.json', result)
    return result


def release(*, root=None):
    from scripts.owner_week_http_lifecycle_sandbox import exited
    requested_root = root
    root, socket_path = observation_paths(root)
    identity = request(root=requested_root)['identity']
    descriptor = os.pidfd_open(identity['pid'])
    try:
        sandbox.save(root / 'timer-observer-release.intent.json', dict(identity=identity, outcome='UNKNOWN', replay=False))
        receipt = request('release', root=requested_root)
        deadline = time.monotonic() + 3
        while not exited(descriptor) and time.monotonic() < deadline:
            time.sleep(.025)
        core.require(exited(descriptor) and not socket_path.exists(), 'TIMER_OBSERVER_NOT_EXITED')
        try:
            os.waitpid(identity['pid'], os.WNOHANG)
        except ChildProcessError:
            pass
        receipt['exited'] = True
        sandbox.save(root / 'timer-observer-release.ack.json', receipt)
        return receipt
    finally:
        os.close(descriptor)


def serve(operation, timeout=120, *, root=None):
    native = root is not None
    root, socket_path = observation_paths(root)
    core.require(type(timeout) is int and 30 <= timeout <= 300, 'TIMER_OBSERVER_BOUNDED_TIMEOUT')
    core.require(sandbox.guest_boundary() == 'RU' and
                 (operation == root.name if native else operation.startswith('preview-sandbox-')), 'TIMER_OBSERVER_SCOPE')
    identity = dict(operation=operation, boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                    pid=os.getpid(), starttime=sandbox.process_start(os.getpid()), units=list(UNITS))
    bus, held = Bus(), []
    try:
        identity['connection'] = bus.unique
        for index, unit in enumerate(UNITS):
            sandbox.save(root / ('timer-observer-ref-' + str(index) + '.intent.json'),
                         dict(identity=identity, unit=unit, outcome='UNKNOWN', replay=False))
            bus.call('RefUnit', unit)
            held.append(unit)
            sandbox.save(root / ('timer-observer-ref-' + str(index) + '.ack.json'), dict(identity=identity, unit=unit))
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(socket_path))
            os.chmod(socket_path, 0o600)
            server.listen(1)
            server.settimeout(.2)
            sandbox.save(root / 'timer-observer.ready.json', identity)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    connection, unused = server.accept()
                except TimeoutError:
                    continue
                with connection:
                    connection.settimeout(3)
                    command = json.loads(connection.recv(4096))
                    core.require(command['operation'] == operation and command['boot'] == identity['boot'], 'TIMER_OBSERVER_SCOPE')
                    for unit in UNITS:
                        bus.call('GetUnit', unit)
                    result = dict(status='PASS', identity=identity, referenced=list(held))
                    if command['action'] == 'release':
                        for index, unit in enumerate(tuple(held)):
                            sandbox.save(root / ('timer-observer-unref-' + str(index) + '.intent.json'),
                                         dict(identity=identity, unit=unit, outcome='UNKNOWN', replay=False))
                            bus.call('UnrefUnit', unit)
                            held.remove(unit)
                            sandbox.save(root / ('timer-observer-unref-' + str(index) + '.ack.json'), dict(identity=identity, unit=unit))
                        result.update(released=list(UNITS), referenced=[])
                        connection.sendall(json.dumps(result).encode())
                        return
                    core.require(command['action'] == 'check', 'TIMER_OBSERVER_ACTION')
                    connection.sendall(json.dumps(result).encode())
            raise ValueError('TIMER_OBSERVER_EXPIRED')
    except Exception as error:
        category = str(error) if isinstance(error, ValueError) else type(error).__name__
        sandbox.save(root / 'timer-observer.failure.json', dict(identity=identity, category=category, held=held, outcome='UNKNOWN'))
        raise
    finally:
        bus.close()
        socket_path.unlink(missing_ok=True)


if __name__ == '__main__':
    os.umask(0o077)
    native_root = None
    if len(sys.argv) == 4:
        core.require(sys.argv[3] == '--native', 'TIMER_OBSERVER_ARGUMENTS')
        native_root = TEST / 'native-issuance' / sys.argv[1]
    serve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) >= 3 else 120, root=native_root)
