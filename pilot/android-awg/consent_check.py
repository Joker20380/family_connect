"""Temporary measurement, removed before merge: the VPN confirmation under an "isn't responding" window, before and after the change."""
from pathlib import Path
import re
import subprocess
import sys
import time

BUILT, PACKAGE = Path(sys.argv[1]), 'com.familyconnect.app.pilot'
wrong = []


def adb(*query, timeout=90):
    try:
        done = subprocess.run(['adb', *query], capture_output=True, text=True, errors='replace', timeout=timeout)
        return (done.stdout+done.stderr).strip()
    except subprocess.TimeoutExpired:
        return 'no answer'


def root(*command):
    return adb('shell', 'su', '0', *command)


def covering():
    return re.findall(r'Application (?:Not Responding|Error): [\w.:]+', adb('shell', 'dumpsys', 'window', 'windows'))


def freeze():
    """Stop the launcher and touch it: Android then says that it isn't responding."""
    adb('shell', 'input', 'keyevent', 'KEYCODE_HOME')
    time.sleep(4)
    home = adb('shell', 'cmd', 'package', 'resolve-activity', '--brief', '-c', 'android.intent.category.HOME', '-a', 'android.intent.action.MAIN').splitlines()[-1].split('/')[0]
    pid = adb('shell', 'pidof', home).split()[0]
    print('launcher', home, pid, root('kill', '-STOP', pid))
    for _ in range(12):
        adb('shell', 'input', 'tap', '500', '900', timeout=15)
        time.sleep(4)
        if covering():
            break
    print('covering', covering()[:3], flush=True)
    return pid


def confirm(name, apk, expected):
    print(adb('install', '-r', '-t', '-g', str(BUILT/apk), timeout=180).splitlines()[-1], end=' ')
    adb('logcat', '-c')
    out = adb('shell', 'am', 'instrument', '-w', '-e', 'fc_consent_check', 'true', '-e', 'class', 'com.familyconnect.app.ConsentCheckTest#confirm',
              PACKAGE+'.test/androidx.test.runner.AndroidJUnitRunner', timeout=180)
    passed = 'OK (1 test)' in out
    if passed != expected:
        wrong.append(name)
    print(f'CHECK {name}: passed={passed} expected={expected} still covering={covering()[:3]}')
    print('\n'.join(line[:420] for line in out.splitlines() if 'AssertionError' in line or 'OK (' in line or 'crash' in line.lower())[:1500])
    print(adb('logcat', '-d', '-s', 'FCConsent:I')[-2500:], flush=True)


print(adb('shell', 'getprop', 'ro.build.fingerprint'), adb('install', '-r', '-t', '-g', str(BUILT/'app.apk'), timeout=180), flush=True)
confirm('nothing covers the confirmation, new test', 'new.apk', True)
for name, apk, expected in (('covered, old test', 'old.apk', False), ('covered, new test', 'new.apk', True), ('covered again, new test', 'new.apk', True)):
    pid = freeze()
    if not covering():
        wrong.append('no window to cover the confirmation')
    confirm(name, apk, expected)
    print(root('kill', '-CONT', pid), adb('shell', 'input', 'keyevent', 'KEYCODE_HOME'))
    time.sleep(8)
    print('after the launcher woke up', covering()[:3], flush=True)
print('EVENTS', *adb('logcat', '-b', 'events', '-d').splitlines()[-1:], *[line[:300] for line in adb('logcat', '-b', 'events', '-d', '-s', 'am_anr:I', 'am_crash:I').splitlines()][-12:], sep='\n')
print('CONSENT CHECK', 'WRONG: '+', '.join(wrong) if wrong else 'as expected', flush=True)
sys.exit(bool(wrong))
