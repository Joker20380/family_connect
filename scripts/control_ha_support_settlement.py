"""Operation-local witness for an already admitted v1 support lifetime; no authority."""
import gc
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import threading
import types
import zipfile


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()


def checksum(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def file_pin(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 1024,
                'SETTLEMENT_MARKER_SHAPE')
        raw = stream.read(1025)
        after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    require(all(getattr(info, name) == getattr(after, name) for name in fields) and (info.st_dev, info.st_ino) ==
            (Path(path).lstat().st_dev, Path(path).lstat().st_ino), 'SETTLEMENT_MARKER_RACE')
    return dict(device=info.st_dev, inode=info.st_ino, uid=info.st_uid, gid=info.st_gid,
                mode=stat.S_IMODE(info.st_mode), size=info.st_size, mtime_ns=info.st_mtime_ns,
                ctime_ns=info.st_ctime_ns, sha256=hashlib.sha256(raw).hexdigest())


def inventory(plan):
    from scripts import control_ha_owner_transition as preparation
    from scripts import control_ha_support_replace as replacement
    gate = Path(plan['gate'])
    require(replacement.pins(gate) == plan['gate_pins'], 'SETTLEMENT_GATE_CHANGED')
    before = preparation.markers(plan)
    result = {name: file_pin(gate/'pending'/name) for name in before}
    require(all(pin['sha256'] == before[name] and pin['uid'] == plan['uid'] and pin['mode'] == 0o600
                for name, pin in result.items()) and preparation.markers(plan) == before and
            replacement.pins(gate) == plan['gate_pins'], 'SETTLEMENT_INVENTORY_CHANGED')
    return result


def write(path, value):
    raw = encoded(value)
    if path.exists():
        require(path.read_bytes() == raw, 'SETTLEMENT_RECORD_CHANGED')
        return
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def loaded(function, admission, request, name, pins):
    filename = function.__code__.co_filename
    expected = str(Path(request['archive'])/name)
    if filename == expected:
        with zipfile.ZipFile(request['archive']) as archive:
            raw = archive.read(name)
    else:
        require(filename == str(Path(request['baseline'])/name) and name in pins,
                'SETTLEMENT_EXECUTION_SOURCE')
        raw = admission['read'](filename)
        require(hashlib.sha256(raw).hexdigest() == pins[name], 'SETTLEMENT_EXECUTION_PIN')
    admission['code_matches'](function, raw, filename)


def execute(directory):
    directory = Path(directory)
    request = json.loads((directory/'request.json').read_bytes())
    require(checksum(directory/'admission.py') == request['admission_sha256'] and
            checksum(directory/'witness.py') == request['witness_sha256'] and
            checksum(request['archive']) == request['archive_sha256'], 'SETTLEMENT_SOURCE_CHANGED')
    admission = runpy.run_path(str(directory/'admission.py'))
    admission['sources'](request['baseline'], request['baseline_pins'], baseline_variant=request['baseline_variant'])
    pins = request['baseline_pins'] | ({} if request['baseline_variant'] is None else
        admission['COLLECTOR_VARIANTS'][request['baseline_variant']])
    require(admission['binding'](os.getpid()) == request['binding'] and
            threading.current_thread() is threading.main_thread(), 'SETTLEMENT_PROCESS_CHANGED')
    from control import capture_gate
    from provisioning import support_worker as worker
    from provisioning import support_lifecycle, support_runtime
    from messenger.store import Store
    functions = ((worker.main, 'provisioning/support_worker.py'),
        (worker.SupportStore.close.__wrapped__, 'provisioning/support_worker.py'),
        (worker.DeliveryController.close, 'messenger/delivery.py'),
        (worker.DeliveryController._run, 'messenger/delivery.py'),
        (capture_gate.Gate.operation.__wrapped__, 'control/capture_gate.py'),
        (capture_gate.Gate.opened.__wrapped__, 'control/capture_gate.py'),
        (capture_gate.Operation.uncertain, 'control/capture_gate.py'),
        (capture_gate.external_operation.__wrapped__, 'control/capture_gate.py'),
        (support_runtime.ManagedRuntime._close, 'provisioning/support_runtime.py'),
        (support_runtime.ManagedRuntime.close, 'provisioning/support_runtime.py'),
        (support_runtime.ManagedRuntime.__exit__, 'provisioning/support_runtime.py'),
        (support_lifecycle.close_store, 'provisioning/support_lifecycle.py'),
        (support_lifecycle.drain_delivery, 'provisioning/support_lifecycle.py'),
        (Store.close, 'messenger/store.py'))
    for function, name in functions:
        loaded(function, admission, request, name, pins)
    frame = sys._getframe()
    mains = []
    while frame is not None:
        if frame.f_code is worker.main.__code__ and frame.f_globals is worker.main.__globals__:
            mains.append(frame)
        frame = frame.f_back
    require(len(mains) == 1, 'SETTLEMENT_MAIN_FRAME')
    main = mains[0]
    require(worker.close_store is support_lifecycle.close_store and
            worker.drain_delivery is support_lifecycle.drain_delivery and
            type(main.f_locals['store']) is worker.SupportStore and
            type(main.f_locals['managed']) is support_runtime.ManagedRuntime,
            'SETTLEMENT_CLEANUP_SOURCE')
    operation = capture_gate.CURRENT.get()
    require(type(operation) is capture_gate.Operation and main.f_locals['gate'] is operation.gate and
            not main.f_locals['stopped'].is_set(), 'SETTLEMENT_ADMISSION_CONTEXT')
    frames = [item.gi_frame for item in gc.get_objects() if type(item) is types.GeneratorType and
              item.gi_code is capture_gate.Gate.operation.__wrapped__.__code__ and item.gi_frame is not None and
              item.gi_frame.f_locals.get('operation') is operation and 'marker_identity' in item.gi_frame.f_locals]
    require(len(frames) == 1, 'SETTLEMENT_OWNER_UNPROVEN')
    frame = frames[0]
    name = frame.f_locals['name']
    pin = request['markers'].get(name)
    gate = operation.gate
    require(pin is not None and str(gate.directory) == request['gate'] and
            {key:list(value) for key, value in gate.pins.items()} == request['gate_pins'] and
            tuple(frame.f_locals['marker_identity']) == (pin['device'], pin['inode']) and
            file_pin(gate.directory/'pending'/name) == pin, 'SETTLEMENT_MARKER_CHANGED')
    ready = dict(request_sha256=checksum(directory/'request.json'), binding=request['binding'],
                 marker=name, pin=pin, gate_pins=request['gate_pins'], capture_permitted=False)
    retained = getattr(operation, '_fc_recovery_settlement', None)
    if retained is not None:
        require(retained['ready'] == ready and os.unlink is retained['unlink'], 'SETTLEMENT_ALREADY_BOUND')
        write(directory/'ready.json', ready)
        return
    original = os.unlink
    require(type(original) is types.BuiltinFunctionType and original.__module__ == 'posix' and
            original.__name__ == 'unlink', 'SETTLEMENT_UNLINK_ALREADY_WRAPPED')

    def unlink(path, *, dir_fd=None):
        if sys._getframe(1) is not frame:
            return original(path, dir_fd=dir_fd)
        require(path == name and dir_fd == frame.f_locals['pending'] and
                not operation.unsettled and directory.joinpath('ready.json').read_bytes() == encoded(ready),
                'SETTLEMENT_TERMINAL_CONTEXT')
        require(admission['binding'](os.getpid()) == request['binding'] and
                file_pin(gate.directory/'pending'/name) == pin and
                tuple(capture_gate.identity(os.fstat(dir_fd))) == tuple(request['gate_pins']['pending']),
                'SETTLEMENT_TERMINAL_BINDING')
        with gate.opened():
            pass
        require(len(threading.enumerate()) == 1 and
                {int(item.name) for item in Path('/proc/self/task').iterdir()} == {threading.main_thread().native_id} and
                not Path('/proc/self/task', str(threading.main_thread().native_id), 'children').read_text().strip(),
                'SETTLEMENT_DESCENDANTS_REMAIN')
        managed = main.f_locals['managed']
        require(managed.closed and not managed.failed.is_set() and
                not main.f_locals['cleanup']._exit_callbacks and
                not main.f_locals['delivery']._worker.is_alive(), 'SETTLEMENT_CLEANUP_UNFINISHED')
        require(main.f_locals['store']._db is None and main.f_locals['store']._owner is None,
                'SETTLEMENT_STORE_OPEN')
        terminal = dict(ready=ready, outcome='OWNED_WORK_DRAINED_AND_STORE_CLOSED')
        write(directory/'terminal.json', terminal)
        result = original(path, dir_fd=dir_fd)
        os.fsync(dir_fd)
        write(directory/'unlinked.json', dict(terminal_sha256=checksum(directory/'terminal.json'), ready=ready))
        os.unlink = original
        return result

    operation._fc_recovery_settlement = dict(ready=ready, unlink=unlink)
    os.unlink = unlink
    write(directory/'ready.json', ready)


def stage(previous, recovery_root, plan_hash, markers, *, create=True):
    from scripts import control_ha_support_replace as replacement
    from scripts.control_ha_initial import read, save
    directory = previous.participant/('settlement-'+plan_hash)
    plan = previous.plan
    request = dict(recovery_root=str(recovery_root), recovery_sha256=plan_hash,
        binding=read(recovery_root/'plan.json')['observed']['local']['binding'],
        archive=plan['artifact'], archive_sha256=replacement.CANDIDATE,
        baseline=plan['baseline'], baseline_pins=plan['baseline_pins'], baseline_variant=previous.baseline_variant,
        gate=plan['gate'], gate_pins=plan['gate_pins'], markers=markers,
        admission_sha256=checksum(replacement.admission.__file__), witness_sha256=checksum(__file__))
    if not directory.exists():
        require(create, 'SETTLEMENT_INPUT_MISSING')
        directory.mkdir(mode=0o700)
        for name, source in (('witness.py', Path(__file__)), ('admission.py', Path(replacement.admission.__file__))):
            with (directory/name).open('xb') as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(source.read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
        save(directory/'request.json', request)
        pins = {name:checksum(directory/name) for name in ('witness.py', 'admission.py', 'request.json')}
        launcher = ('import hashlib,pathlib,runpy\n'+f'root=pathlib.Path({str(directory)!r})\n'+
            f'assert all(hashlib.sha256((root/name).read_bytes()).hexdigest()==value for name,value in {pins!r}.items())\n'+
            'runpy.run_path(str(root/"witness.py"))["execute"](root)\n')
        (directory/'invoke.py').write_text(launcher)
        (directory/'invoke.py').chmod(0o600)
        descriptor = os.open(directory/'invoke.py', os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        replacement.own(directory, plan['uid'], plan['gid'])
        descriptor = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    require(checksum(directory/'witness.py') == checksum(__file__) and
            checksum(directory/'admission.py') == checksum(replacement.admission.__file__), 'SETTLEMENT_STAGED_SOURCE')
    require(encoded(json.loads(replacement.admission.read(directory/'request.json'))) == encoded(request),
            'SETTLEMENT_STAGED_REQUEST')
    pins = {name:checksum(directory/name) for name in ('witness.py', 'admission.py', 'request.json')}
    expected_launcher = ('import hashlib,pathlib,runpy\n'+f'root=pathlib.Path({str(directory)!r})\n'+
        f'assert all(hashlib.sha256((root/name).read_bytes()).hexdigest()==value for name,value in {pins!r}.items())\n'+
        'runpy.run_path(str(root/"witness.py"))["execute"](root)\n')
    require((directory/'invoke.py').read_bytes() == expected_launcher.encode(), 'SETTLEMENT_LAUNCHER_CHANGED')
    require(not directory.is_symlink() and all(not path.is_symlink() for path in directory.parents),
            'SETTLEMENT_STAGED_PATH')
    require(directory.stat().st_uid == plan['uid'] and stat.S_IMODE(directory.stat().st_mode) == 0o700,
            'SETTLEMENT_STAGED_OWNER')
    for name in ('witness.py', 'admission.py', 'request.json', 'invoke.py'):
        info = (directory/name).lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == plan['uid'] and info.st_gid == plan['gid'] and
                stat.S_IMODE(info.st_mode) == 0o600, 'SETTLEMENT_STAGED_MODE')
    return directory


def receipt(path, uid):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == uid and
                stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= 256*1024, 'SETTLEMENT_RECEIPT_SHAPE')
        raw = stream.read(256*1024+1)
    result = json.loads(raw)
    require(raw == encoded(result), 'SETTLEMENT_RECEIPT_ENCODING')
    return result


def ready(directory, request):
    require(bool(request['markers']), 'SETTLEMENT_MARKERS_REQUIRED')
    uid = next(iter(request['markers'].values()))['uid']
    result = receipt(directory/'ready.json', uid)
    name = result.get('marker')
    require(name in request['markers'] and encoded(result) == encoded(dict(request_sha256=checksum(directory/'request.json'),
        binding=request['binding'], marker=name, pin=request['markers'][name], gate_pins=request['gate_pins'],
        capture_permitted=False)), 'SETTLEMENT_READY_CHANGED')
    return result


def terminal(directory, request):
    observed = ready(directory, request)
    uid = observed['pin']['uid']
    require(encoded(receipt(directory/'terminal.json', uid)) ==
            encoded(dict(ready=observed, outcome='OWNED_WORK_DRAINED_AND_STORE_CLOSED')) and
            encoded(receipt(directory/'unlinked.json', uid)) == encoded(dict(ready=observed,
                terminal_sha256=checksum(directory/'terminal.json'))), 'SETTLEMENT_TERMINAL_CHANGED')
    return observed
