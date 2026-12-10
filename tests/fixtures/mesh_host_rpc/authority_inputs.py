"""Install retained code only into a guarded disposable authority kernel."""
import base64
import hashlib
import json
import os
from pathlib import Path

from scripts import mesh_static_close as static

INPUTS = {'authority-sources': 'fa5e39825fcb9bb7dd0986e315749919b7fad370795267e4b2066ea18271ef9b',
          'authority-runtime': 'df5f62a5d35b83a3bc2b02f944edacf3b7d66d21354441360de7cfa7f31f542a'}


def document(source, name):
    raw = (source/(name+'.json')).read_bytes()
    assert 0 < len(raw) < 64*1024**2 and hashlib.sha256(raw).hexdigest() == INPUTS[name], 'AUTHORITY_CODE_INPUT_PIN'
    return json.loads(raw)


def install(source, store):
    sources = document(source, 'authority-sources')
    runtime = document(source, 'authority-runtime')
    assert runtime['read_only'] and not runtime['publication_called'] and len(runtime['modules']) == 256
    bindings = dict(sources['files'])
    for entry in runtime['modules'].values():
        if entry['path'] in bindings:
            assert entry['sha256'] == bindings[entry['path']]['sha256']
        bindings[entry['path']] = entry
    for name, checksum in (static.SOURCES | static.ALTERNATE_SOURCES).items():
        assert bindings[str(static.BASE/name)]['sha256'] == checksum
    total = 0
    for spelling, binding in bindings.items():
        location = Path(spelling)
        assert location.is_absolute() and '..' not in location.parts
        assert spelling.startswith(('/opt/apps/family_connect/', '/usr/lib/python3.14/')) or spelling == '/etc/python3.14/sitecustomize.py'
        raw = base64.b64decode(binding['source'], validate=True)
        total += len(raw)
        assert len(raw) <= 64*1024**2 and total <= 96*1024**2
        assert hashlib.sha256(raw).hexdigest() == binding['sha256']
        if location.exists():
            assert hashlib.sha256(location.read_bytes()).hexdigest() == binding['sha256'], 'INSTALLED_RUNTIME_CONFLICT:'+spelling
        else:
            location.parent.mkdir(parents=True, exist_ok=True)
            store(location, raw)
            os.chown(location, binding['uid'], binding['gid'])
            location.chmod(binding['mode'])
    for spelling, binding in sources['parents'].items():
        location = Path(spelling)
        if location == static.BASE or static.BASE in location.parents:
            assert location.is_dir() and not location.is_symlink()
            os.chown(location, binding['uid'], binding['gid'])
            location.chmod(binding['mode'])
    access = static.BASE/'friends-access'
    interpreter = access/'venv/bin/python'
    interpreter.parent.mkdir(parents=True, exist_ok=True)
    assert not interpreter.exists()
    interpreter.symlink_to('/usr/bin/python3.14')
    store(access/'venv/pyvenv.cfg', b'home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.14.4\n')
    assert hashlib.sha256(Path('/usr/bin/python3.14').read_bytes()).hexdigest() == '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
    return interpreter
