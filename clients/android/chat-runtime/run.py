"""Isolated emulator acceptance; never targets a real Tact VPN package."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
PACKAGE = 'com.familyconnect.chatchecks'
SERIAL = None


def adb(*args):
    selector = ['-s', SERIAL] if SERIAL else []
    result = subprocess.run(['adb', *selector, *args], capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError('Chat acceptance adb operation failed')
    return result.stdout


def stopped(output):
    """Where each test that did not pass stopped: its name, the kind of failure and the source lines.

    Never the text of a failure: it can hold fixture data. A refusal of the Python side is named by its
    type and, when that is all there is, by its code.
    """
    report, fields, key = [], {}, None
    for line in output.splitlines():
        if line.startswith('INSTRUMENTATION_STATUS: '):
            key, _, value = line[len('INSTRUMENTATION_STATUS: '):].partition('=')
            fields[key] = value
        elif line.startswith('INSTRUMENTATION_STATUS_CODE: '):
            if line.split()[-1] in ('-1', '-2') and 'stack' in fields:
                stack = fields['stack'].splitlines()
                kind = stack[0].split(':', 1)[0].strip()
                if kind.endswith('PyException'):
                    refusal = (re.match(r'[^:]+: ([A-Za-z_][\w.]*): ([a-z_]+)\s*$', stack[0])
                               or re.match(r'[^:]+: ([A-Za-z_][\w.]*)', stack[0]))
                    if refusal:
                        kind += ' ' + ' '.join(refusal.groups())
                where = [found.group(1) for found in (
                    re.search(r'\(([\w.]+\.(?:java|py):\d+)\)', frame) for frame in stack[1:]
                    if 'com.familyconnect.app.' in frame or '<python>' in frame) if found]
                report.append('%s: %s at %s' % (fields.get('test', '?'), kind, ', '.join(where[:8]) or '?'))
            fields, key = {}, None
        elif key is not None:
            fields[key] += '\n' + line
    return report


def instrument(method, count):
    result = adb('shell', 'am', 'instrument', '-w', '-r', '-e', 'class', method,
                 PACKAGE + '.test/androidx.test.runner.AndroidJUnitRunner')
    if f'OK ({count} test' not in result or 'FAILURES' in result or 'INSTRUMENTATION_FAILED' in result:
        # Test output can include fixture text: keep it out of CI/command logs.
        for line in stopped(result):
            print('STOPPED', line, flush=True)
        raise RuntimeError('Chat runtime acceptance failed: ' + method)
    print('PASS', method, flush=True)


if __name__ == '__main__':
    devices = [line.split()[0] for line in adb('devices').splitlines()
               if line.startswith('emulator-') and line.split()[-1] == 'device']
    if len(devices) != 1:
        raise RuntimeError('Exactly one running Android emulator is required')
    SERIAL = devices[0]
    adb('install', '-r', str(ROOT/'app/build/outputs/apk/debug/app-debug.apk'))
    adb('install', '-r', str(ROOT/'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'))
    instrument('com.familyconnect.app.ChatLocalRuntimeTest', 5)
    instrument('com.familyconnect.app.ChatProcessRuntimeTest#prepare', 1)
    adb('shell', 'am', 'force-stop', PACKAGE)
    instrument('com.familyconnect.app.ChatProcessRuntimeTest#resume', 1)
