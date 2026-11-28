"""Pinned fresh-data-root boot dispatcher; never an application or capture acceptance."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import sys

from control.capture_native import require
from control.docker_cold import Transition, boot, digest, publish


def directory(path):
    path.mkdir(mode=0o700, exist_ok=True)
    observed = path.lstat()
    require(not path.is_symlink() and path.is_dir() and observed.st_uid == os.geteuid()
            and observed.st_mode & 0o777 == 0o700, 'BOOT_DIRECTORY_IDENTITY')


def prepare(root):
    root = Path(root).resolve(strict=True)
    directory(root)
    descriptor = os.open(root / 'controller.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raw = (root / 'blueprint.json').read_bytes()
        blueprint = json.loads(raw)
        require(blueprint['schema'] == 1 and blueprint['mode'] == 'fresh-root-every-boot', 'BOOT_BLUEPRINT')
        current = boot()
        require(re.fullmatch('[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}', current), 'BOOT_KERNEL_ID')
        require(current != blueprint['armed_boot'], 'BOOT_ARMED_KERNEL_REFUSED')
        for name, expected in blueprint['sources'].items():
            require(digest(name) == expected, 'BOOT_SOURCE_CHANGED')
        require(digest(blueprint['engine']) == blueprint['engine_sha256'], 'BOOT_ENGINE_CHANGED')
        for forbidden in blueprint['forbidden_runtime_sockets']:
            require(not Path(forbidden).exists(), 'BOOT_LEGACY_RUNTIME_OPEN')
        home = root / 'boots'
        directory(home)
        selected = home / current
        directory(selected)
        intent = selected / 'intent.json'
        if intent.exists():
            identity = json.loads(intent.read_bytes())
            require(identity['boot'] == current and identity['blueprint_sha256'] == digest(root / 'blueprint.json')
                    and re.fullmatch('[a-f0-9]{32}', identity['operation']), 'BOOT_INTENT_CHANGED')
        else:
            identity = dict(schema=1, boot=current, operation=secrets.token_hex(16),
                            blueprint_sha256=digest(root / 'blueprint.json'), capture_lease=None)
            publish(intent, identity)
        configuration = selected / 'daemon.json'
        plugin = 'fc-boot-' + identity['operation']
        data = selected / 'data'
        config = dict(blueprint['configuration'], **{'data-root': str(data), 'authorization-plugins': [plugin]})
        require(config['live-restore'] is False and config['exec-opts'] == ['native.cgroupdriver=systemd'],
                'BOOT_RUNTIME_CONFIGURATION')
        plan = dict(schema=1, operation=identity['operation'], old_boot=blueprint['armed_boot'],
                    old_root=blueprint['legacy_root'], new_root=str(data), engine=blueprint['engine'],
                    engine_sha256=blueprint['engine_sha256'], configuration=str(configuration),
                    plugin=plugin, parent=blueprint['parent'], socket=blueprint['socket'],
                    plugin_socket='/run/docker/plugins/' + plugin + '.sock', pidfile=blueprint['pidfile'],
                    protected=blueprint['protected'], sources={**blueprint['sources'],
                    str(root / 'blueprint.json'): digest(root / 'blueprint.json')})
        if 'bridges' in blueprint:
            from control.capture_docker_network import Bridges
            Bridges(blueprint['bridges'])
            plan['bridges'] = blueprint['bridges']
        if 'publisher' in blueprint:
            from control.publisher_lifecycle import contract
            require('bridges' in blueprint, 'BOOT_PUBLISHER_BRIDGES_REQUIRED')
            plan['publisher'] = contract(blueprint['publisher'], identity['operation'], current, str(data))
        if not (selected / 'plan.json').exists():
            require(not data.exists(), 'BOOT_UNPLANNED_RUNTIME_DATA')
        publish(configuration, config)
        plan['configuration_sha256'] = digest(configuration)
        publish(selected / 'plan.json', plan)
        transition = Transition(selected)
        transition.guard()
        publish(selected / 'prepared.json', dict(**identity, plan_sha256=digest(selected / 'plan.json'),
                data_root=str(data), prior_runtime_opened=False, application_recovery=False))
        return selected
    finally:
        os.close(descriptor)


def selected(root):
    root = Path(root).resolve(strict=True)
    directory(root)
    current = boot()
    require(re.fullmatch('[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}', current), 'BOOT_KERNEL_ID')
    path = root / 'boots' / current
    directory(path)
    receipt = json.loads((path / 'prepared.json').read_bytes())
    require(receipt['boot'] == current and receipt['blueprint_sha256'] == digest(root / 'blueprint.json')
            and receipt['plan_sha256'] == digest(path / 'plan.json'), 'BOOT_PREPARED_BINDING')
    transition = Transition(path)
    require(transition.plan['operation'] == receipt['operation'] and receipt['capture_lease'] is None,
            'BOOT_OPERATION_BINDING')
    transition.guard()
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--mode', choices=['prepare', 'runtime', 'policy'], default='prepare')
    args = parser.parse_args()
    require(os.geteuid() == 0, 'BOOT_ROOT_REQUIRED')
    path = prepare(args.root) if args.mode == 'prepare' else selected(args.root)
    if args.mode == 'prepare':
        print(json.dumps(dict(root=str(path), capture_lease=None, application_recovery=False)))
        return
    module = 'control.docker_cold_plugin' if args.mode == 'policy' else 'control.docker_cold'
    arguments = [sys.executable, '-I', '-B', '-c',
                 'import runpy,sys;sys.path.insert(0,sys.argv.pop(1));runpy.run_module(sys.argv.pop(1),run_name="__main__")',
                 str(Path(__file__).resolve().parents[1]), module, '--root', str(path)]
    if args.mode == 'runtime':
        arguments.append('--exec-engine')
    os.execv(sys.executable, arguments)


if __name__ == '__main__':
    main()
