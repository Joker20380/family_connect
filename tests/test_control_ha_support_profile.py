from copy import deepcopy
import json
import os
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest

from control.friends import pseudonyms
from scripts import control_ha_support_profile as profile
from scripts import control_ha_initial_admission as admission


def vector(kind, suffix):
    name = profile.UNITS[kind]+suffix
    result = dict(Id=name, LoadState='loaded', FragmentPath='/etc/systemd/system/'+name,
                  NeedDaemonReload='no', DropInPaths='')
    if suffix == '.service':
        result.update(profile.SERVICE, TimeoutStartUSec=str(profile.DEADLINES[kind])+'s',
            StandardOutput='null' if kind == 'bindings' else 'journal',
            StandardError='null' if kind == 'bindings' else 'inherit',
            DropInPaths='/etc/systemd/system/'+name+'.d/hmac-generation.conf',
            ExecStart='{ path='+profile.PYTHON+' ; argv[]='+
                ' '.join(profile.arguments(profile.CONFIGURATION, profile.SOURCE, kind))+
                ' ; ignore_errors=no ; start_time=[Wed 2026-12-02 15:00:00 UTC] ; stop_time=[n/a] ; pid=123 ; code=(null) ; status=0 }')
        return result, []
    result.update(profile.TIMER, Unit=profile.UNITS[kind]+'.service')
    return result, ['{ OnBootUSec='+('15' if kind == 'bindings' else '25')+'s ; next_elapse=25s }',
        '{ '+('OnUnitActiveUSec' if kind == 'bindings' else 'OnUnitInactiveUSec')+'=30s ; next_elapse=1h 2s }']


@pytest.mark.parametrize('kind', profile.UNITS)
def test_only_executor_changes_in_byte_pinned_production_fragments(kind):
    for suffix in ('.service', '.timer'):
        expected = (Path(__file__).parents[1]/'deploy/support-chat'/(profile.UNITS[kind]+suffix)).read_text()
        candidate = profile.render(profile.CONFIGURATION, profile.SOURCE, kind, suffix)
        assert profile.checksum(expected.encode()) == profile.FRAGMENTS[profile.UNITS[kind]+suffix]
        if suffix == '.service':
            assert [line for line in candidate.splitlines() if not line.startswith('ExecStart=')] == [
                line for line in expected.splitlines() if not line.startswith('ExecStart=')]
            command = next(line.split('=', 1)[1] for line in candidate.splitlines() if line.startswith('ExecStart='))
            assert shlex.split(command) == profile.arguments(profile.CONFIGURATION, profile.SOURCE, kind)
        else:
            assert candidate == expected
    assert profile.HMAC == '[Service]\nEnvironment=FC_PSEUDONYM_ALIASES=/etc/family-connect-support/pseudonym-aliases.json\n'


@pytest.mark.parametrize('kind', profile.UNITS)
@pytest.mark.parametrize('suffix', ['.service', '.timer'])
def test_exact_loaded_profile(kind, suffix, monkeypatch):
    monkeypatch.setattr(profile, 'loaded', lambda name: vector(kind, suffix))
    profile.validate_loaded(profile.UNITS[kind]+suffix, kind, suffix, profile.SOURCE)


@pytest.mark.parametrize('field', list(profile.SERVICE)+[
    'FragmentPath', 'DropInPaths', 'NeedDaemonReload', 'LoadState', 'ExecStart', 'TimeoutStartUSec',
    'StandardOutput', 'StandardError', *profile.COMMANDS])
def test_foreign_loaded_service_binding_refuses(field, monkeypatch):
    fields, triggers = vector('bindings', '.service')
    fields[field] = 'foreign'
    monkeypatch.setattr(profile, 'loaded', lambda name: (fields, triggers))
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_LOADED_'):
        profile.validate_loaded(profile.UNITS['bindings']+'.service', 'bindings', '.service', profile.SOURCE)


@pytest.mark.parametrize('fault', ['cadence', 'semantics', 'extra', 'missing', 'reload', 'dropin', 'calendar'])
def test_different_timer_semantics_are_not_interchangeable(fault, monkeypatch):
    fields, triggers = vector('notifications', '.timer')
    if fault == 'cadence':
        triggers[1] = triggers[1].replace('30s', '20s')
    elif fault == 'semantics':
        triggers[1] = triggers[1].replace('OnUnitInactive', 'OnUnitActive')
    elif fault == 'extra':
        triggers.append(triggers[0])
    elif fault == 'missing':
        triggers.pop()
    else:
        fields[dict(reload='NeedDaemonReload', dropin='DropInPaths', calendar='TimersCalendar')[fault]] = 'foreign'
    monkeypatch.setattr(profile, 'loaded', lambda name: (fields, triggers))
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_LOADED_'):
        profile.validate_loaded(profile.UNITS['notifications']+'.timer', 'notifications', '.timer', profile.SOURCE)


@pytest.fixture
def configured(monkeypatch):
    aliases = pseudonyms.prepare(dict(device=['a'*32], panel_event=['event']), b'n'*32, legacy_key=b'o'*32)
    raw = json.dumps(aliases.document, sort_keys=True, separators=(',', ':')).encode()
    value = dict(profile=profile.PROFILE, python=profile.PYTHON, source=profile.SOURCE, generation=2,
        environment_sha256=profile.checksum(('SUPPORT_REGISTRY_HOST='+profile.HOST+'\n').encode()),
        aliases_digest=pseudonyms.digest(aliases.document), collectors={}, sources={'scripts/profile.py':profile.checksum(b'source')})
    files = {profile.ALIASES:raw, profile.ENVIRONMENT:('SUPPORT_REGISTRY_HOST='+profile.HOST+'\n').encode()}
    files[profile.SOURCE+'/scripts/profile.py'] = b'source'
    files[str(Path(profile.PYTHON).resolve())] = b'interpreter'
    for kind in profile.UNITS:
        value['collectors'][kind] = dict(unit=profile.UNITS[kind], host=profile.HOST,
            key='/etc/family-connect-support-bindings/readonly.key',
            known_hosts='/etc/family-connect-support-bindings/known_hosts', output=profile.OUTPUTS[kind],
            aliases=profile.ALIASES, aliases_sha256=profile.checksum(raw),
            key_sha256=profile.checksum(b'synthetic-key'), known_hosts_sha256=profile.checksum(b'synthetic-hosts'))
        for suffix in ('.service', '.timer'):
            name = '/etc/systemd/system/'+profile.UNITS[kind]+suffix
            files[name] = profile.render(profile.CONFIGURATION, profile.SOURCE, kind, suffix).encode()
            if suffix == '.service':
                files[name+'.d/hmac-generation.conf'] = profile.HMAC.encode()
    files[value['collectors']['bindings']['key']] = b'synthetic-key'
    files[value['collectors']['bindings']['known_hosts']] = b'synthetic-hosts'
    monkeypatch.setattr(profile, 'trusted_file', lambda path, **kwargs: files[str(path)])
    monkeypatch.setattr(profile, 'directory', lambda *args, **kwargs: None)
    monkeypatch.setattr(profile.pseudonyms, 'load', lambda path: aliases)
    monkeypatch.setattr(profile, 'dropins', lambda name: {key for key in files if key.startswith('/etc/systemd/system/'+name+'.d/')})
    def loaded(name):
        kind = next(kind for kind, stem in profile.UNITS.items() if name.startswith(stem+'.'))
        return vector(kind, '.'+name.rsplit('.', 1)[1])
    monkeypatch.setattr(profile, 'loaded', loaded)
    journal = SimpleNamespace(configuration=value, path=Path(profile.CONFIGURATION), root=Path(profile.REGISTRY),
        previous=SimpleNamespace(plan=dict(baseline=profile.BASELINE, socket='/run/family-connect-support/worker.sock',
                                          executable_sha256=profile.checksum(b'interpreter'))))
    return journal, files


def test_explicit_profile_accepts_only_reviewed_configuration(configured):
    journal, files = configured
    profile.validate(journal)
    assert files[profile.ALIASES]


def test_output_directory_requires_production_reader_group(configured, monkeypatch):
    journal, files = configured
    observed = []
    monkeypatch.setattr(profile, 'directory', lambda path, **kwargs: observed.append((str(path), kwargs)))
    profile.validate(journal)
    assert ('/var/lib/fc-support-bindings', dict(mode=0o750, gid=979)) in observed


@pytest.mark.parametrize('gid,mode', [(0, 0o750), (980, 0o750), (979, 0o755), (979, 0o770)])
def test_reader_directory_rejects_wrong_group_or_access(tmp_path, monkeypatch, gid, mode):
    monkeypatch.setattr(Path, 'lstat', lambda path: SimpleNamespace(st_mode=0o040000|mode, st_uid=0, st_gid=gid))
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_PARENT'):
        profile.directory(tmp_path, mode=0o750, gid=979)


@pytest.mark.parametrize('field', ['host', 'key', 'known_hosts', 'output', 'aliases', 'unit', 'aliases_sha256', 'key_sha256', 'known_hosts_sha256'])
def test_collector_mapping_and_pins_are_not_enrolled_by_discovery(configured, field):
    journal, files = configured
    journal.configuration['collectors']['notifications'][field] = 'foreign'
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_'):
        profile.validate(journal)


@pytest.mark.parametrize('name', ['source', 'interpreter'])
def test_source_and_interpreter_bytes_are_not_just_path_bindings(configured, name):
    journal, files = configured
    target = profile.SOURCE+'/scripts/profile.py' if name == 'source' else str(Path(profile.PYTHON).resolve())
    files[target] += b'changed'
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_SOURCE|RECOVERY_PROFILE_INTERPRETER'):
        profile.validate(journal)


@pytest.mark.parametrize('fault', ['fragment', 'dropin_bytes', 'extra_dropin', 'missing_dropin', 'aliases',
                                 'generation', 'aliases_digest', 'environment_sha256', 'source', 'python', 'profile'])
def test_changed_disk_or_contract_never_becomes_a_trusted_profile(configured, fault):
    journal, files = configured
    unit = '/etc/systemd/system/'+profile.UNITS['bindings']+'.service'
    if fault == 'fragment':
        files[unit] += b'NoNewPrivileges=no\n'
    elif fault == 'dropin_bytes':
        files[unit+'.d/hmac-generation.conf'] += b'Environment=FOREIGN=1\n'
    elif fault == 'extra_dropin':
        files[unit+'.d/foreign.conf'] = b'[Service]\n'
    elif fault == 'missing_dropin':
        del files[unit+'.d/hmac-generation.conf']
    elif fault == 'aliases':
        files[profile.ALIASES] += b' '
    else:
        journal.configuration[fault] = 3 if fault == 'generation' else 'foreign'
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_'):
        profile.validate(journal)


@pytest.mark.parametrize('directory', ['service.d', 'family-.service.d', 'family-connect-.service.d',
                                    'family-connect-support-.service.d', 'family-connect-support-bindings.service.d'])
def test_dropin_scan_includes_unloaded_and_global_fragments(tmp_path, monkeypatch, directory):
    root = tmp_path/'units'
    (root/directory).mkdir(parents=True)
    foreign = root/directory/'foreign.conf'
    foreign.write_text('[Service]\n')
    monkeypatch.setattr(profile.subprocess, 'check_output', lambda *args, **kwargs: str(root)+'\n')
    assert profile.dropins(profile.UNITS['bindings']+'.service') == {str(foreign)}


def test_trusted_file_checks_bytes_modes_links_and_ownership(tmp_path, monkeypatch):
    monkeypatch.setattr(profile, 'directory', lambda *args, **kwargs: None)
    path = tmp_path/'unit'
    path.write_bytes(b'unit')
    path.chmod(0o644)
    assert profile.trusted_file(path, uid=os.getuid(), gid=os.getgid()) == b'unit'
    for mode in (0o600, 0o666, 0o755):
        path.chmod(mode)
        with pytest.raises(ValueError, match='RECOVERY_PROFILE_FILE'):
            profile.trusted_file(path, uid=os.getuid(), gid=os.getgid())
    path.chmod(0o644)
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_FILE'):
        profile.trusted_file(path, uid=os.getuid()+1, gid=os.getgid())
    os.link(path, tmp_path/'hardlink')
    with pytest.raises(ValueError, match='RECOVERY_PROFILE_FILE'):
        profile.trusted_file(path, uid=os.getuid(), gid=os.getgid())
    link = tmp_path/'symlink'
    link.symlink_to(path)
    with pytest.raises(OSError):
        profile.trusted_file(link, uid=os.getuid(), gid=os.getgid())


def test_per_service_deadline_uses_original_process_start_not_validation_end(monkeypatch):
    monkeypatch.setattr(admission.time, 'monotonic', lambda: 100)
    monkeypatch.setattr(admission.time, 'clock_gettime', lambda clock: 10)
    monkeypatch.setattr(admission.os, 'sysconf', lambda name: 100)
    original = Path.read_text
    monkeypatch.setattr(Path, 'read_text', lambda path, *args, **kwargs:
        '1 (python) '+' '.join(['0']*19+['700']) if str(path) == '/proc/self/stat' else original(path, *args, **kwargs))
    assert admission.process_deadline(seconds=20) == 117
    assert admission.process_deadline(seconds=25) == admission.process_deadline() == 122
    for invalid in (True, 0, 26, 20.0):
        with pytest.raises(ValueError, match='PROCESS_BUDGET'):
            admission.process_deadline(seconds=invalid)
