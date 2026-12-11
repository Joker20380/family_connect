"""Read-only physical host load routes for the real successor load service."""
import hashlib
import json
import os
from pathlib import Path
import pwd

import successor_agent as native
from normal_gateway import shared_directory

ROOT = Path('/var/lib/fc-physical-load')
CLOSURE = Path('/var/lib/fc-physical-closure')
ACCESS = Path('/opt/apps/family_connect/friends-access')


def binding(path):
    info = path.stat()
    return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        uid=info.st_uid, gid=info.st_gid, mode=info.st_mode & 0o7777)


def authorize_load_interpreter():
    directories = (ACCESS, ACCESS/'venv', ACCESS/'venv/bin')
    configuration = ACCESS/'venv/pyvenv.cfg'
    expected = b'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n'
    for path in directories:
        value = path.stat()
        assert path.resolve() == path and path.is_dir() and value.st_uid == 0
        assert value.st_gid in (0, 980) and value.st_mode & 0o7777 in (0o700, 0o710)
    assert configuration.resolve() == configuration and configuration.read_bytes() == expected
    value = configuration.stat()
    assert value.st_uid == 0 and value.st_gid in (0, 980) and value.st_mode & 0o7777 in (0o600, 0o640)
    assert value.st_nlink == 1
    for path in directories:
        os.chown(path, 0, 980)
        path.chmod(0o710)
    os.chown(configuration, 0, 980)
    configuration.chmod(0o640)


def prepare():
    import closure_agent as agent
    agent.guard()
    assert native.ROLE == 'NL1' and not ROOT.exists()
    try:
        account = pwd.getpwnam('fc-load')
        assert (account.pw_uid, account.pw_gid) == (993, 980)
    except KeyError:
        native.command(['groupadd', '-g', '980', 'fc-load'])
        native.command(['useradd', '--system', '-u', '993', '-g', '980', '--home-dir', '/nonexistent',
                        '--shell', '/usr/sbin/nologin', 'fc-load'])
    authorize_load_interpreter()
    shared_directory(ROOT, 0o755)
    inputs, public = ROOT/'inputs', ROOT/'public'
    shared_directory(inputs, 0o750, gid=980)
    shared_directory(public, 0o755, uid=993, gid=980)
    key = inputs/'read-only.key'
    native.command(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)])
    key.chmod(0o640)
    os.chown(key, 0, 980)
    return dict(public=key.with_suffix('.key.pub').read_text().strip())


def install(public):
    import closure_agent as agent
    agent.guard()
    root = CLOSURE/'load-sampler'
    root.mkdir(mode=0o700)
    monitor = root/'monitor.py'
    native.store(monitor, (Path('/opt/fc-rpc-source/deploy/server-load/monitor.py')).read_bytes())
    interface = sorted(path.name for path in Path('/sys/class/net').iterdir() if path.name != 'lo')[0]
    country = 'ru' if native.ROLE == 'RU' else 'nl'
    identifier = 'ru' if native.ROLE == 'RU' else native.NODES[native.ROLE]
    script = ('import importlib.util,json,os,time\nassert os.environ.get("SSH_ORIGINAL_COMMAND")=="load"\n'
        'spec=importlib.util.spec_from_file_location("monitor",'+repr(str(monitor))+')\n'
        'monitor=importlib.util.module_from_spec(spec);spec.loader.exec_module(monitor)\n'
        'before=monitor.sample('+repr(interface)+');time.sleep(.25);after=monitor.sample('+repr(interface)+')\n'
        'value=monitor.utilization(before,after,'+repr(country)+',None,time.time())\n'
        'value["gateway_id"]='+repr(identifier)+'\nprint(json.dumps(value))\n')
    entry = root/'sample.py'
    native.store(entry, script.encode())
    assert public.startswith('ssh-ed25519 ') and len(public.split()) == 3
    with (CLOSURE/'successor-keys').open('ab') as stream:
        stream.write(('restrict,command="'+native.PYTHON+' -I -B '+str(entry)+'" '+public+'\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    return dict(result='PHYSICAL_READ_ONLY_LOAD_ROUTE_INSTALLED', role=native.ROLE)


def finish():
    import closure_agent as agent
    agent.guard()
    assert native.ROLE == 'NL1'
    nodes = {}
    for role, identifier in (('RU', 'ru'), ('NL1', 'nl-amsterdam-1'), ('NL2', 'nl-amsterdam-2')):
        known = ROOT/'inputs'/('hosts-'+role)
        native.store(known, (CLOSURE/('hosts-'+role)).read_bytes(), 0o640)
        os.chown(known, 0, 980)
        nodes[identifier] = dict(host=native.ADDRESSES[role], key=binding(ROOT/'inputs/read-only.key'),
            known_hosts=binding(known), country='ru' if role == 'RU' else 'nl', gateway_id=identifier)
    script = ROOT/'collector.py'
    native.store(script, Path('/opt/fc-rpc-source/scripts/mesh_successor_load.py').read_bytes(), 0o644)
    config = ROOT/'inputs/config.json'
    native.store(config, dict(schema='fc-mesh-successor-load-plan-v1', identity=dict(uid=993, gid=980),
        output=str(ROOT/'public/snapshot.json'), ssh=binding(Path('/usr/bin/ssh')), nodes=nodes), 0o640)
    os.chown(config, 0, 980)
    result = dict(script={name: binding(script)[name] for name in ('path', 'sha256')},
        config={name: binding(config)[name] for name in ('path', 'sha256')}, identity=dict(name='fc-load', uid=993, gid=980),
        output=str(ROOT/'public/snapshot.json'))
    native.store(CLOSURE/'load-binding.json', result)
    return result
