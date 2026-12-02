"""Source-bound OWNER collector profile; observation never enrolls a new profile."""
import hashlib
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess

from control.friends import pseudonyms
from scripts.control_ha_initial import require


PROFILE = 'owner-production-collectors-20261202-v1'
CONFIGURATION = '/etc/family-connect-support-bindings/recovery-publications-20261202.json'
REGISTRY = '/var/lib/fc-support-bindings/recovery-publications-20261202'
BASELINE = '/opt/family-connect-support/app'
PYTHON = '/opt/family-connect-support/venv/bin/python'
SOURCE = '/opt/family-connect-support/ha02-recovery-production-20261202'
ALIASES = '/etc/family-connect-support/pseudonym-aliases.json'
ENVIRONMENT = '/etc/family-connect-support-bindings/source.env'
HOST = '185.251.89.19'
HMAC = '[Service]\nEnvironment=FC_PSEUDONYM_ALIASES='+ALIASES+'\n'
UNITS = dict(bindings='family-connect-support-bindings', notifications='family-connect-subscription-notifications')
OUTPUTS = dict(bindings='/var/lib/fc-support-bindings/current.json',
               notifications='/var/lib/fc-support-bindings/subscriptions.json')
DEADLINES = dict(bindings=20, notifications=25)
FRAGMENTS = {
    'family-connect-support-bindings.service': 'ad81ae4b7abd5d871e90d46a65fd6567d737e4d18062883f2512579ae7889154',
    'family-connect-support-bindings.timer': '70672dedc6f109c427e2ae70bad4cb9b43b28fead41330bae59ec7f0d090356f',
    'family-connect-subscription-notifications.service': 'be933a37a1ed37e9a2bc21ccfa213b9459a84493e339f3ae029ac109724b7a1b',
    'family-connect-subscription-notifications.timer': 'c6a6a36b170d3186cdfbf2b47a555c7874493707c7a60c036dfdddbdf48e4192',
}
SERVICE = dict(Type='oneshot', User='root', Group='', DynamicUser='no', UMask='0077',
    WorkingDirectory=BASELINE, Environment='PYTHONDONTWRITEBYTECODE=1 FC_PSEUDONYM_ALIASES='+ALIASES,
    EnvironmentFiles=ENVIRONMENT+' (ignore_errors=no)', TimeoutStopUSec='1min 30s',
    TimeoutStartFailureMode='terminate', TimeoutStopFailureMode='terminate', KillMode='control-group',
    StandardInput='null', ReadWritePaths='/var/lib/fc-support-bindings', ReadOnlyPaths='',
    InaccessiblePaths='', BindPaths='', BindReadOnlyPaths='', ProtectSystem='strict', ProtectHome='yes',
    PrivateTmp='yes', PrivateDevices='yes', NoNewPrivileges='yes', ProtectKernelTunables='yes',
    ProtectKernelModules='yes', ProtectControlGroups='yes', RestrictSUIDSGID='yes',
    RestrictAddressFamilies='AF_INET AF_INET6 AF_UNIX', RootDirectory='', RootImage='',
    RuntimeDirectory='', StateDirectory='', ConfigurationDirectory='', SupplementaryGroups='',
    CPUQuotaPerSecUSec='infinity', MemoryMax='infinity', Restart='no', RemainAfterExit='no')
TIMER = dict(AccuracyUSec='1s', RandomizedDelayUSec='0', FixedRandomDelay='no', Persistent='no',
             WakeSystem='no', OnClockChange='no', OnTimezoneChange='no', RemainAfterElapse='yes')
COMMANDS = ('ExecStartPre', 'ExecStartPost', 'ExecCondition', 'ExecStop', 'ExecStopPost', 'TimersCalendar')


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def directory(path, *, mode=None, gid=0):
    info = Path(path).lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
            (mode is None or (info.st_gid == gid and stat.S_IMODE(info.st_mode) == mode)),
            'RECOVERY_PROFILE_PARENT')


def trusted_file(path, *, uid=0, gid=0, mode=0o644):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'RECOVERY_PROFILE_PATH')
    for parent in path.parents:
        directory(parent)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                (before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode)) == (uid, gid, mode) and
                0 < before.st_size <= pseudonyms.MAX_BYTES, 'RECOVERY_PROFILE_FILE')
        raw = stream.read(pseudonyms.MAX_BYTES+1)
        after = os.fstat(stream.fileno())
    identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    require(len(raw) == before.st_size and identity(before) == identity(after) == identity(path.lstat()),
            'RECOVERY_PROFILE_FILE_CHANGED')
    return raw


def arguments(configuration, source, kind):
    require(str(configuration) == CONFIGURATION and str(source) == SOURCE and kind in UNITS,
            'RECOVERY_PROFILE_ARGUMENTS')
    return [PYTHON, '-I', '-B', '-c',
        'import sys;sys.path[:0]='+repr([BASELINE, str(source)])+
        ';from scripts.control_ha_support_publications import main;main()',
        '--configuration', CONFIGURATION, kind]


def render(configuration, source, kind, suffix):
    name = UNITS[kind]+suffix
    raw = (Path(__file__).resolve().parents[1]/'deploy/support-chat'/name).read_bytes()
    require(checksum(raw) == FRAGMENTS[name], 'RECOVERY_PROFILE_TEMPLATE')
    text = raw.decode()
    if suffix == '.service':
        lines = text.splitlines(keepends=True)
        require(sum(line.startswith('ExecStart=') for line in lines) == 1, 'RECOVERY_PROFILE_EXEC')
        text = ''.join('ExecStart='+shlex.join(arguments(configuration, source, kind))+'\n'
                       if line.startswith('ExecStart=') else line for line in lines)
    return text


def dropins(name):
    roots = subprocess.check_output(['systemd-analyze', 'unit-paths', '--system'], text=True, timeout=5).splitlines()
    require(roots and len(roots) <= 64 and all(Path(root).is_absolute() for root in roots),
            'RECOVERY_PROFILE_UNIT_PATHS')
    stem, suffix = name.rsplit('.', 1)
    directories = [name+'.d', suffix+'.d']
    directories += [stem[:match.end()]+'.'+suffix+'.d' for match in re.finditer('-', stem)]
    found = set()
    for root in roots:
        for directory in directories:
            path = Path(root)/directory
            require(not path.is_symlink(), 'RECOVERY_PROFILE_DROPIN_PATH')
            if path.exists():
                for entry in path.iterdir():
                    if directory == name+'.d' or entry.name.endswith('.conf'):
                        found.add(str(entry))
    return found


def loaded(name):
    properties = set(SERVICE) | set(TIMER) | set(COMMANDS) | {
        'Id', 'LoadState', 'FragmentPath', 'DropInPaths', 'NeedDaemonReload', 'ExecStart',
        'TimeoutStartUSec', 'StandardOutput', 'StandardError', 'TimersMonotonic', 'Unit'}
    raw = subprocess.check_output(['systemctl', 'show', name, '--property='+','.join(sorted(properties))],
                                  text=True, timeout=5)
    require(len(raw) <= 32768, 'RECOVERY_PROFILE_LOADED_SIZE')
    result, triggers = {}, []
    for line in raw.splitlines():
        require('=' in line, 'RECOVERY_PROFILE_LOADED_FORMAT')
        key, value = line.split('=', 1)
        if key == 'TimersMonotonic':
            triggers.append(value)
        else:
            require(key not in result, 'RECOVERY_PROFILE_LOADED_DUPLICATE')
            result[key] = value
    return result, triggers


def validate_loaded(name, kind, suffix, source):
    fields, triggers = loaded(name)
    expected_dropin = '/etc/systemd/system/'+name+'.d/hmac-generation.conf' if suffix == '.service' else ''
    expected = dict(Id=name, LoadState='loaded', FragmentPath='/etc/systemd/system/'+name,
                    NeedDaemonReload='no', DropInPaths=expected_dropin)
    expected.update(SERVICE if suffix == '.service' else dict(TIMER, Unit=UNITS[kind]+'.service'))
    if suffix == '.service':
        expected.update(TimeoutStartUSec=str(DEADLINES[kind])+'s',
                        StandardOutput='null' if kind == 'bindings' else 'journal',
                        StandardError='null' if kind == 'bindings' else 'inherit')
        prefix = '{ path='+PYTHON+' ; argv[]='
        command = fields.get('ExecStart', '')
        require(command.startswith(prefix) and command.count(' ; ignore_errors=no ; ') == 1,
                'RECOVERY_PROFILE_LOADED_EXEC')
        require(command[len(prefix):].split(' ; ignore_errors=no ; ', 1)[0] ==
                ' '.join(arguments(CONFIGURATION, source, kind)) and command.count('{ path=') == 1,
                'RECOVERY_PROFILE_LOADED_EXEC')
        require(not triggers, 'RECOVERY_PROFILE_LOADED_TIMER')
    else:
        parsed = [re.fullmatch(r'\{ (On\w+USec)=(\d+)s ; next_elapse=[^{};]+ \}', value) for value in triggers]
        require(len(parsed) == 2 and all(parsed), 'RECOVERY_PROFILE_LOADED_TIMER')
        actual = sorted(match.groups() for match in parsed)
        wanted = [('OnBootUSec', '15' if kind == 'bindings' else '25'),
                  ('OnUnitActiveUSec' if kind == 'bindings' else 'OnUnitInactiveUSec', '30')]
        require(actual == sorted(wanted), 'RECOVERY_PROFILE_LOADED_TIMER')
    require(all(fields.get(key) == value for key, value in expected.items()) and
            all(not fields.get(key) for key in COMMANDS), 'RECOVERY_PROFILE_LOADED_BINDING')


def validate(journal):
    value, plan = journal.configuration, journal.previous.plan
    directory('/var/lib/fc-support-bindings', mode=0o750, gid=979)
    require(value['profile'] == PROFILE and str(journal.path) == CONFIGURATION and
            str(journal.root) == REGISTRY and plan['baseline'] == BASELINE and value['python'] == PYTHON and
            value['source'] == SOURCE and plan['socket'] == '/run/family-connect-support/worker.sock',
            'RECOVERY_PROFILE_BINDING')
    for name, digest in value['sources'].items():
        require(checksum(trusted_file(Path(SOURCE)/name)) == digest, 'RECOVERY_PROFILE_SOURCE')
    require(checksum(trusted_file(Path(PYTHON).resolve(), mode=0o755)) == plan['executable_sha256'],
            'RECOVERY_PROFILE_INTERPRETER')
    require(checksum(trusted_file(ENVIRONMENT, mode=0o600)) == value['environment_sha256'] ==
            checksum(('SUPPORT_REGISTRY_HOST='+HOST+'\n').encode()), 'RECOVERY_PROFILE_ENVIRONMENT')
    raw = trusted_file(ALIASES, uid=997, gid=980, mode=0o600)
    aliases = pseudonyms.load(ALIASES)
    require(type(value['generation']) is int and value['generation'] == aliases.generation == 2 and
            value['aliases_digest'] == pseudonyms.digest(aliases.document) and
            trusted_file(ALIASES, uid=997, gid=980, mode=0o600) == raw, 'RECOVERY_PROFILE_ALIASES')
    for kind in UNITS:
        specification = value['collectors'][kind]
        expected = dict(unit=UNITS[kind], host=HOST, key='/etc/family-connect-support-bindings/readonly.key',
            known_hosts='/etc/family-connect-support-bindings/known_hosts', output=OUTPUTS[kind], aliases=ALIASES)
        require(all(specification.get(key) == item for key, item in expected.items()) and
                specification['aliases_sha256'] == checksum(raw), 'RECOVERY_PROFILE_COLLECTOR')
        for key in ('key', 'known_hosts'):
            require(checksum(trusted_file(specification[key], mode=0o600)) == specification[key+'_sha256'],
                    'RECOVERY_PROFILE_SSH')
        for suffix in ('.service', '.timer'):
            name = UNITS[kind]+suffix
            path = Path('/etc/systemd/system')/name
            expected_raw = render(journal.path, value['source'], kind, suffix).encode()
            require(trusted_file(path) == expected_raw, 'RECOVERY_PROFILE_FRAGMENT')
            expected_dropins = {str(path)+'.d/hmac-generation.conf'} if suffix == '.service' else set()
            require(dropins(name) == expected_dropins, 'RECOVERY_PROFILE_DROPINS')
            for entry in expected_dropins:
                directory(Path(entry).parent, mode=0o700)
                require(trusted_file(entry) == HMAC.encode(), 'RECOVERY_PROFILE_HMAC_DROPIN')
            validate_loaded(name, kind, suffix, value['source'])


def ingress(configuration, kind):
    return dict(profile=PROFILE, generation=configuration['generation'],
                channel='support' if kind == 'bindings' else 'notifications',
                aliases_digest=configuration['aliases_digest'])
