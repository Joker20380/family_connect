"""One-shot privileged evidence collection; no workload execution or lifecycle calls."""
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time


LIMIT = 32 * 1024**2
WATCH_ROOTS = ('/etc/systemd/system', '/run/systemd/system', '/etc/cron.d',
               '/etc/cron.hourly', '/etc/cron.daily', '/etc/cron.weekly',
               '/etc/cron.monthly', '/var/spool/cron/crontabs', '/var/spool/cron/atjobs')
WATCH_FILES = ('/etc/crontab', '/etc/anacrontab', '/etc/rc.local',
               '/root/.config/systemd/user')


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded(path, limit=LIMIT):
    with Path(path).open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('READ_LIMIT')
    return raw


def bound(reference):
    raw = bounded(reference['path'])
    if sha256(raw) != reference['sha256']:
        raise ValueError('REFERENCE_HASH')
    return json.loads(raw)


def identity(path):
    try:
        resolved = Path(path).resolve(strict=True)
        info = resolved.stat()
        return dict(path=str(path), resolved=str(resolved), device=info.st_dev,
                    inode=info.st_ino, mode=info.st_mode, uid=info.st_uid, gid=info.st_gid,
                    size=info.st_size, mtime_ns=info.st_mtime_ns)
    except OSError as error:
        return dict(path=str(path), errno=error.errno)


def main():
    if os.geteuid() != 0 or len(sys.argv) != 3:
        raise ValueError('ROOT_AND_PINNED_REQUEST_REQUIRED')
    signal.alarm(180)
    request_raw = bounded(sys.argv[1])
    if sha256(request_raw) != sys.argv[2]:
        raise ValueError('REQUEST_HASH')
    request = json.loads(request_raw)
    contract = bound(request['contract'])
    manifest = bound(request['manifest'])
    if manifest['deployment_contract']['contract'] != request['contract']:
        raise ValueError('MANIFEST_CONTRACT_BINDING')
    pending = bound(contract['references']['root_pending'])
    scope = pending['remaining_FC_scope']
    if len(scope['backing']) != 5 or pending['completed_root_operations']:
        raise ValueError('SCOPE')
    output = Path(request['output'])
    if not output.is_absolute() or output.exists():
        raise ValueError('NEW_ABSOLUTE_OUTPUT_REQUIRED')
    output.mkdir(mode=0o700)
    os.chown(output, request['uid'], request['gid'])
    artifacts = []

    def save(name, raw):
        descriptor = os.open(output / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchown(stream.fileno(), request['uid'], request['gid'])
        reference = dict(path=str(output / name), bytes=len(raw), sha256=sha256(raw))
        artifacts.append(reference)
        return reference

    def save_json(name, value):
        return save(name, (json.dumps(value, indent=2, sort_keys=True) + '\n').encode())

    def command(name, arguments):
        try:
            result = subprocess.run(arguments, capture_output=True, timeout=30, check=False,
                                    env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C',
                                         'SYSTEMD_PAGER': 'cat', 'SYSTEMD_COLORS': '0'})
            if len(result.stdout) + len(result.stderr) > LIMIT:
                raise ValueError('COMMAND_OUTPUT_LIMIT')
            save(name + '.stdout.private', result.stdout)
            save(name + '.stderr.private', result.stderr)
            return dict(command=arguments, returncode=result.returncode)
        except (OSError, subprocess.TimeoutExpired, ValueError) as error:
            return dict(command=arguments, error=type(error).__name__, errno=getattr(error, 'errno', None))

    started = time.time()
    original = identity(scope['original_inventory'])
    try:
        original['artifact'] = save('original-inventory.private.json', bounded(scope['original_inventory']))
    except OSError as error:
        original['read_errno'] = error.errno
    backings = []
    for item in scope['backing']:
        row = dict(reference=item['reference'], consumers=item['consumers'], before=identity(item['path']))
        row['findmnt'] = command(item['reference'] + '-findmnt',
            ['/usr/bin/findmnt', '-J', '-T', item['path'], '-o', 'TARGET,SOURCE,FSTYPE,MAJ:MIN,UUID,FSROOT'])
        row['after'] = identity(item['path'])
        backings.append(row)
    commands = []
    for kind, action in (('loaded', 'list-units'), ('installed', 'list-unit-files')):
        commands.append(command('systemd-' + kind,
            ['/usr/bin/systemctl', action, '--all', '--type=service,path,timer', '--output=json', '--no-pager']))
    loaded = json.loads((output / 'systemd-loaded.stdout.private').read_bytes())
    units = [row['unit'] for row in loaded]
    if len(units) > 1024:
        raise ValueError('UNIT_LIMIT')
    properties = 'Id,FragmentPath,DropInPaths,LoadState,ActiveState,UnitFileState,User,ExecStart,ExecStartPre,ExecCondition,WorkingDirectory,RootDirectory,RootImage,Triggers,TriggeredBy,Paths,TimersCalendar,TimersMonotonic'
    commands.append(command('systemd-effective', ['/usr/bin/systemctl', 'show', '--no-pager',
                            '--property=' + properties, *units]))
    watch = []
    total = 0

    def inspect(path, depth=0, ancestors=()):
        nonlocal total
        row = identity(path)
        watch.append(row)
        if 'errno' in row:
            return
        resolved = row['resolved']
        if depth > 6 or len(watch) > 2048 or resolved in ancestors:
            row['coverage'] = 'BOUNDED_OR_CYCLE_UNRESOLVED'
            return
        if stat.S_ISDIR(row['mode']):
            try:
                children = sorted(Path(path).iterdir())
                row['children'] = [child.name for child in children]
                for child in children:
                    inspect(child, depth + 1, (*ancestors, resolved))
            except OSError as error:
                row['read_errno'] = error.errno
        elif stat.S_ISREG(row['mode']):
            try:
                raw = bounded(path, 512 * 1024)
                total += len(raw)
                if total > 16 * 1024**2:
                    raise ValueError('WATCH_TOTAL_LIMIT')
                row['artifact'] = save('watch-' + str(len(watch)).zfill(4) + '.private', raw)
            except OSError as error:
                row['read_errno'] = error.errno
        else:
            row['coverage'] = 'SPECIAL_FILE_NOT_READ'

    for path in (*WATCH_ROOTS, *WATCH_FILES):
        inspect(path)
    receipt = dict(schema='fc-root-readonly-observation-v1', started=started, finished=time.time(),
        euid=os.geteuid(), request_sha256=sha256(request_raw), request=request,
        original_inventory=original, backing=backings, watch=watch, commands=commands,
        artifacts=list(artifacts), input_gate_closed=False,
        limits='Observation only; separate reader and effective custom-launcher review required. '
               'Absent historical identities remain UNKNOWN. No business contents read.')
    save_json('root-observation.private.json', receipt)
    print('FC root read-only evidence saved. Independent review still required.')


if __name__ == '__main__':
    main()
