"""Disposable-only synchronization/crash probe; never included in the candidate closure."""
import json
import os
from pathlib import Path
import sys
import time

SOURCE = '/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270/renewal/'
ROOT = Path('/lab/evidence')
RECOVERY_ERRORS = 0


def sync(value, crash):
    marker = ROOT / 'paused.json'
    with marker.open('x') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    deadline = time.monotonic() + 30
    while not (ROOT / 'release').exists():
        if time.monotonic() >= deadline:
            os._exit(74)
        time.sleep(0.01)
    if crash:
        os._exit(73)


def trace(frame, event, result):
    global RECOVERY_ERRORS
    if not frame.f_code.co_filename.startswith(SOURCE):
        return None
    if 'recover' in sys.argv:
        if event == 'exception':
            RECOVERY_ERRORS += 1
            if RECOVERY_ERRORS <= 64:
                with (ROOT / 'recover-exceptions.jsonl').open('ab') as stream:
                    stream.write(json.dumps(dict(file=Path(frame.f_code.co_filename).name,
                        function=frame.f_code.co_name, line=frame.f_lineno, error=str(result[1])[:160],
                        sequence=RECOVERY_ERRORS, wall_ns=time.time_ns())).encode() + b'\n')
                    stream.flush()
                    os.fsync(stream.fileno())
            elif RECOVERY_ERRORS == 65:
                (ROOT / 'recover-exceptions-incomplete').write_text('Further exception records omitted')
        return trace
    mode_path = ROOT / 'fault.json'
    if not mode_path.exists() or (ROOT / 'paused.json').exists():
        return trace
    mode = json.loads(mode_path.read_bytes())['mode']
    name = frame.f_code.co_name
    filename = Path(frame.f_code.co_filename).name
    hit = (mode == 'registration' and filename == 'production_node.py' and name == 'acquire' and event == 'call')
    hit |= (mode == 'before-effects' and filename == 'production_controller.py' and name == 'read' and event == 'call')
    hit |= (mode == 'intent-death' and filename == 'production_controller.py' and name == 'save' and event == 'return'
            and frame.f_locals['state'] == 'ACQUIRING')
    hit |= (mode == 'owner-ack' and filename == 'production_node.py' and name == 'acquire' and event == 'return' and result is not None)
    hit |= (mode == 'terminal-death' and filename == 'production_controller.py' and name == 'save' and event == 'return'
            and frame.f_locals['state'] == 'COMMITTED')
    if hit:
        sync(dict(mode=mode, pid=os.getpid(), argv=sys.argv, uid=os.geteuid(),
                  file=filename, function=name, event=event, wall_ns=time.time_ns()), mode != 'registration')
    return trace


if sys.argv[0] == SOURCE + 'runtime_controller.py' and '--mode' in sys.argv and any(mode in sys.argv for mode in ['scheduled', 'recover']):
    sys.settrace(trace)


def closure_trace(frame, event, result):
    if frame.f_code.co_filename != '/lab/runtime14_preowner_recovery.py':
        return None
    marker = ROOT / 'closure-fault.json'
    settings = json.loads(marker.read_bytes()) if marker.exists() else {}
    if marker.exists() and event == 'call' and frame.f_code.co_name == '<lambda>' and frame.f_locals.get('event') == settings.get('point'):
        if settings.get('action') == 'exit':
            with (ROOT / 'closure-process-exit.json').open('x') as stream:
                json.dump(dict(point=settings['point'], pid=os.getpid(), exit=79, at=time.time()), stream)
                stream.flush()
                os.fsync(stream.fileno())
            os._exit(79)
        with (ROOT / 'closure-paused').open('x') as stream:
            stream.write(str(os.getpid()))
            stream.flush()
            os.fsync(stream.fileno())
        deadline = time.monotonic() + 30
        while not (ROOT / 'closure-release').exists():
            if time.monotonic() >= deadline:
                os._exit(78)
            time.sleep(0.01)
    return closure_trace


if sys.argv[0] == '/lab/runtime14_preowner_recovery.py' and '--read-terminal' not in sys.argv:
    sys.settrace(closure_trace)
