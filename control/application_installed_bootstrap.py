"""Restore only boot-volatile support directories against the staged existing-input anchors."""
import argparse
from copy import deepcopy
from pathlib import Path
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from control.application_installed import load
from control.application_installed_readback import pins
from control.capture_native import require
from control.docker_cold import boot, digest, publish
from scripts.control_ha_initial import Initial, read, serialized
from scripts.control_ha_initial_application import ApplicationSystem
from scripts.control_ha_initial_inputs import node


def existing_inputs(expected, actual):
    original, current = deepcopy(expected),deepcopy(actual)
    original['pins'].pop('runtime')
    current['pins'].pop('runtime')
    require(current == original,'INSTALLED_INITIAL_INPUT_CHANGED')


def restore(contract_path):
    contract = load(contract_path)
    staged_path = Path(contract['runtime'])/'application-arming/arming-intent.json'
    staged = read(staged_path)
    if contract.get('support_backend', 'initial') == 'legacy-resume':
        from control.application_legacy_arm import verify_armed
        require(verify_armed(contract_path) == staged, 'LEGACY_BOOTSTRAP_ARMING_CHANGED')
    pins(staged['manifest'])
    require(boot() != staged['armed_boot'],'INSTALLED_BOOTSTRAP_ARMED_BOOT')
    if contract.get('support_backend', 'initial') == 'legacy-resume':
        from control.application_legacy import Legacy
        backend = Legacy(contract['support_configuration'])
        backend.validate()
        return
    support = read(contract['support_configuration'])
    backend = ApplicationSystem(contract['support_registry'])
    controller = Initial(backend.registry,backend)
    if controller.active():
        backend.restore_runtime(support)
        return
    runtime = Path(support['runtime'])
    require(runtime.parent == Path('/run'),'INSTALLED_FIRST_RUNTIME_SCOPE')
    node(runtime.parent,0,directory=True,private=False)
    backend.no_uid_writers(support['uid'])
    with serialized(backend.registry):
        require(not controller.active(),'INSTALLED_FIRST_ADMISSION_RACE')
        backend.restoring = True
        try:
            actual = backend.preflight(support)
        finally:
            backend.restoring = False
        existing_inputs(staged['support_inputs'],actual)
        home = backend.registry/'installation-bootstrap'
        home.mkdir(mode=0o700,exist_ok=True)
        intent = dict(boot=boot(),arming_sha256=digest(staged_path),runtime=str(runtime),
                      uid=support['uid'],gid=support['gid'])
        witness = home/'runtime.json'
        if witness.exists():
            require(read(witness) == dict(intent=intent,pin=backend.runtime_pin(support)),
                    'INSTALLED_FIRST_RUNTIME_CHANGED')
            return
        require(not runtime.exists() and not runtime.is_symlink(),'INSTALLED_FIRST_RUNTIME_UNACCOUNTED')
        publish(home/'intent.json',intent)
        runtime.mkdir(mode=0o700)
        os.chown(runtime,support['uid'],support['gid'])
        publish(witness,dict(intent=intent,pin=backend.runtime_pin(support)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract',type=Path,required=True)
    restore(parser.parse_args().contract)


if __name__ == '__main__':
    main()
