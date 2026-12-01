"""Loopback-only forced-command qualification endpoint; never installed in production."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shlex
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.control_ha_mailbox_generation import GenerationControl
from scripts.control_ha_mailbox_control import sha
from scripts.control_ha_mailbox_rollover import active_arguments
from scripts.control_ha_initial import read, save


def call(plan, action, payload=None):
    return GenerationControl(plan).call(dict(action=action, payload=payload, nonce=secrets.token_hex(32)))


def stage(root, payload):
    previous = Path(payload['previous'])
    assert previous.is_relative_to(root)
    old_plan = read(previous)
    manifest = payload['manifest']
    newer = previous.parent/('generation-'+manifest['generation'])
    newer.mkdir(mode=0o700, exist_ok=True)
    manifest_path = newer/'manifest.json'
    if not manifest_path.exists():
        save(manifest_path, manifest)
    assert read(manifest_path) == manifest
    control = newer/'control.json'
    if not control.exists():
        old = call(previous, 'observe')
        running = active_arguments(GenerationControl(previous), old)
        call(previous, 'reclose', dict(action='RECLOSE', ticket=old['observed']['ticket']))
        closure = call(previous, 'observe')
        assert closure['observed']['fence']['opening_invalidated']
        save(newer/'closure.json', closure)
        restart = list(old_plan['restart_argv'])
        restart[restart.index(old_plan['manifest'])] = str(manifest_path)
        fragment = next(Path(name) for name in old_plan['files'] if name.endswith('.service'))
        dropin = Path(str(fragment)+'.d')/('zzzz-'+str(len(old_plan['files'])).zfill(4)+'.conf')
        dropin.parent.mkdir(exist_ok=True)
        dropin.write_text('[Service]\nExecStart=\nExecStart='+shlex.join(restart)+'\n')
        subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True, capture_output=True)
        transition = dict(old_plan, argv=running, restart_argv=restart, files={**old_plan['files'], str(dropin):sha(dropin)})
        save(newer/'transition.json', transition)
        save(control, dict(transition, manifest=str(manifest_path)))
    try:
        observed = call(control, 'observe')
    except ValueError as error:
        assert str(error) == 'MAILBOX_ACTIVE_MANIFEST'
        old = call(newer/'transition.json', 'observe')
        call(newer/'transition.json', 'advance', dict(action='ADVANCE_CLOSED_GENERATION',
            ticket=old['observed']['ticket'], manifest=str(manifest_path), manifest_sha256=sha(manifest_path)))
        observed = call(control, 'observe')
    return dict(observed=observed, reclosure=read(newer/'closure.json'), plan=str(control), entry=__file__)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    root = parser.parse_args().root.resolve(strict=True)
    assert os.environ.get('SSH_CONNECTION', '').split()[0] in ('127.0.0.1', '::1')
    assert os.geteuid() != 0
    os.environ['XDG_RUNTIME_DIR'] = '/run/user/'+str(os.getuid())
    os.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path='+os.environ['XDG_RUNTIME_DIR']+'/bus'
    raw = sys.stdin.buffer.read(65537)
    assert len(raw) <= 65536
    request = json.loads(raw)
    assert set(request) == {'action', 'payload', 'nonce', 'plan'}
    path = Path(request.pop('plan')).resolve(strict=True)
    assert path.is_relative_to(root)
    try:
        result = stage(root, request['payload']) if request['action'] == 'legacy-transition' else GenerationControl(path).call(request)
        result.update(nonce=request['nonce'], controller_uid=os.geteuid())
        if os.environ.get('SSH_ORIGINAL_COMMAND') == 'qualification-drop-'+request['action']:
            os._exit(75)
        print(json.dumps(result))
    except Exception as error:
        print(json.dumps(dict(nonce=request['nonce'], controller_uid=os.geteuid(), error=str(error))))
        raise SystemExit(78) from None


if __name__ == '__main__':
    main()
