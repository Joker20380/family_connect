"""Bounded application phases under one fresh-runtime operation; no inherited capture lease."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import re
import subprocess
import time
import uuid

from control.docker_boot import selected
from control.docker_cold import Transition, boot, digest, publish
from control.capture_native import require


PHASES = ('images', 'postgres', 'support', 'console', 'publisher', 'normal')


def safe_diagnostic(error, errors=b'', status=None):
    errors = errors.encode() if isinstance(errors, str) else errors or b''
    codes = re.findall(rb'\b(?:INITIAL|PUBLISHER|APPLICATION|LAB|LEGACY)_[A-Z][A-Z0-9_]{1,100}\b', errors[:131072])
    result = dict(error_type=type(error).__name__, exit_status=status,
                stderr='\n'.join(code.decode() for code in codes[:16])[:2048],
                stderr_bytes=len(errors), stderr_sha256=hashlib.sha256(errors).hexdigest())
    from control.application_diagnostics import primary
    reason = primary(errors)
    result['categories'] = list(dict.fromkeys(code.decode() for code in codes[:16]))
    if reason is not None:
        result['child_reason'] = reason
    if b'APPLICATION_TIMER_DIAGNOSTIC ' in errors:
        from control.application_timers import diagnostic_note
        try:
            observation = diagnostic_note(errors)
        except Exception:
            observation = None
        if observation is not None:
            result['timer_observation'] = observation
    return result


def invoke(arguments, seconds):
    deadline = time.monotonic()+seconds
    with subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=True,
                          env=dict(os.environ, FC_APPLICATION_CALLBACK_DEADLINE=str(deadline))) as process:
        try:
            output, errors = process.communicate(timeout=max(.000001, deadline-time.monotonic()))
        except BaseException as primary:
            cleanup_errors = []
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except OSError as cleanup:
                cleanup_errors.append(type(cleanup).__name__)
            try:
                process.communicate(timeout=5)
            except Exception as cleanup:
                cleanup_errors.append(type(cleanup).__name__)
            primary.diagnostic = dict(safe_diagnostic(primary, getattr(primary, 'stderr', b''), getattr(process, 'returncode', None)),
                                      cleanup_errors=cleanup_errors)
            raise
        if process.returncode:
            error = ValueError('APPLICATION_CALLBACK_EXIT_' + str(process.returncode))
            error.diagnostic = safe_diagnostic(error, errors, process.returncode)
            raise error
        require(len(output) <= 131072 and len(errors) <= 131072, 'APPLICATION_CALLBACK_SIZE')
        return json.loads(output)


def run(root, manifest, *, call=invoke):
    root, manifest = Path(root), Path(manifest)
    operation = selected(root)
    spec = json.loads(manifest.read_bytes())
    require(set(spec) == {'schema', 'runtime', 'sources', 'driver', 'timeouts', 'persistent'} and
            spec['schema'] == 1 and spec['runtime'] == str(root) and
            set(spec['timeouts']) == set(PHASES), 'APPLICATION_MANIFEST')
    require(all(type(value) is int and 1 <= value <= 180 for value in spec['timeouts'].values()),
            'APPLICATION_DEADLINE')
    for filename, expected in spec['sources'].items():
        require(digest(filename) == expected, 'APPLICATION_SOURCE_CHANGED')
    require(type(spec['driver']) is list and len(spec['driver']) >= 2 and
            spec['driver'][0] in spec['sources'] and spec['driver'][1] in spec['sources'],
            'APPLICATION_DRIVER_PIN')
    for mapping in spec['persistent']:
        persistent = Path(mapping['source']).resolve(strict=True)
        require(not persistent.is_relative_to(root / 'boots') and mapping['disposition'] in (
                'business', 'history', 'projection-original-expiry', 'configuration', 'secret-reference'),
                'APPLICATION_PERSISTENT_SCOPE')
        info = persistent.stat()
        require([info.st_dev, info.st_ino] == mapping['identity'], 'APPLICATION_PERSISTENT_REPLACED')
    identity = dict(schema=1, boot=boot(), manifest_sha256=digest(manifest), capture_lease=None)
    publish(operation / 'application-binding.json', identity)
    def callback(arguments, seconds):
        require(digest(manifest) == identity['manifest_sha256'], 'APPLICATION_MANIFEST_CHANGED')
        require(all(digest(filename) == expected for filename, expected in spec['sources'].items()),
                'APPLICATION_SOURCE_CHANGED')
        try:
            result = call(arguments, seconds)
        except Exception as error:
            diagnostic = dict(operation=operation.name, phase=arguments[-2], action=arguments[-3],
                sources=spec['sources'], manifest_sha256=identity['manifest_sha256'],
                **getattr(error, 'diagnostic', safe_diagnostic(error)))
            try:
                publish(operation / ('callback-diagnostic-' + uuid.uuid4().hex + '.json'), diagnostic)
            except Exception as evidence_error:
                error.add_note('Diagnostic receipt failed: ' + type(evidence_error).__name__)
            raise
        require(digest(manifest) == identity['manifest_sha256'] and
                all(digest(filename) == expected for filename, expected in spec['sources'].items()),
                'APPLICATION_INTERVAL_CHANGED')
        return result
    with Transition(operation) as transition:
        beginning = operation / 'application-start.json'
        if not beginning.exists():
            publish(beginning, dict(boot=boot(), boottime=time.clock_gettime(time.CLOCK_BOOTTIME)))
        for phase in PHASES:
            def observe():
                result = callback([*spec['driver'], 'observe', phase, str(operation)], spec['timeouts'][phase])
                require(result is None or type(result) is dict and result.get('phase') == phase and
                        result.get('boot') == boot() and result.get('capture_lease') is None,
                        'APPLICATION_READBACK_SHAPE')
                if phase == 'normal' and result is not None:
                    require(result.get('whole_application_accepted') is True and
                            result.get('collector_cycles') is True, 'APPLICATION_NORMAL_INCOMPLETE')
                return result

            if phase == 'publisher' and 'publisher' in transition.plan:
                from control.publisher_resume import step
                step(transition, observe, lambda: callback(
                    [*spec['driver'], 'resume', phase, str(operation)], spec['timeouts'][phase]))
            else:
                transition.step('application-' + phase, observe,
                    lambda: callback([*spec['driver'], 'apply', phase, str(operation)], spec['timeouts'][phase]))
        receipt = operation / 'application-complete.json'
        if not receipt.exists():
            started = json.loads(beginning.read_bytes())
            publish(receipt, dict(**identity, operation=transition.plan['operation'],
                boot_to_application_seconds=time.clock_gettime(time.CLOCK_BOOTTIME),
                coordinator_seconds=time.clock_gettime(time.CLOCK_BOOTTIME) - started['boottime'],
                phases=list(PHASES)))
        return json.loads(receipt.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    require(os.geteuid() == 0, 'APPLICATION_ROOT_REQUIRED')
    print(json.dumps(run(args.root, args.manifest)))


if __name__ == '__main__':
    main()
