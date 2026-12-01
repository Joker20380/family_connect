"""Automatic legacy collection: authenticated source witness precedes publication."""
import argparse
import json
import os
from pathlib import Path
import sys
import stat
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control.application_legacy import Legacy
from control.capture_gate import Gate, external_operation
from control.publisher_deadline import bounded
from provisioning.support_bindings import collect
from provisioning.subscription_collector import command
from provisioning.owner_capture import INSTALLED_GATE, installed_pins
from scripts.control_ha_initial import read, require, save, serialized
from scripts.control_ha_initial_admission import admitted, process_deadline


def automatic(path, kind):
    backend = Legacy(path)
    deadline = process_deadline()
    with bounded(deadline, 'LEGACY_AUTOMATIC_DEADLINE'):
        gate = Gate(INSTALLED_GATE)
        require(gate.pins == installed_pins(), 'LEGACY_MANDATORY_COLLECTOR_GATE')
        with admitted(backend.registry, deadline, {}), serialized(backend.registry), gate.operation(), external_operation():
            require(backend.observe() is not None, 'LEGACY_COLLECTOR_NOT_ADMITTED')
            specification = backend.configuration['collectors'][kind]
            require(set(specification) == {'unit', 'python', 'host', 'key', 'known_hosts', 'output', 'aliases'},
                    'LEGACY_COLLECTOR_CONFIGURATION')
            require(os.environ.get('FC_PSEUDONYM_ALIASES') == specification['aliases'], 'LEGACY_COLLECTOR_ALIAS_REFERENCE')
            selected = backend.selected()[1]
            plan = read(Path(selected['root'])/'plan.json')
            arguments = plan['new_argv']
            option = '--snapshot' if kind == 'bindings' else '--subscription-feed'
            require(arguments.count(option) == 1 and arguments[arguments.index(option)+1] == specification['output'],
                    'LEGACY_COLLECTOR_OUTPUT_BINDING')
            publications = backend.publications()
            if publications:
                prior = backend.registry/('publication-'+str(len(publications)-1).zfill(6)+'.json')
                if not prior.with_suffix('.complete.json').exists():
                    backend.notification_readback()
                    save(prior.with_suffix('.complete.json'), dict(result='ALREADY_APPLIED', boot=selected['boot']))
            request = 'support-bindings' if kind == 'bindings' else command(plan['socket'])
            staging = backend.registry/('collect-'+kind+'.json')
            collect(specification['host'], Path(specification['key']), Path(specification['known_hosts']),
                    staging, command=request)
            document = read(staging)
            sequence = len(publications)
            witness = backend.registry/('publication-'+str(sequence).zfill(6)+'.json')
            record = dict(sequence=sequence, kind=kind, document=document, collected_at=time.time(),
                          configuration_sha256=backend.configuration_hash, operation=selected['root'])
            save(witness, record)
            output = Path(specification['output'])
            require(output.parent.is_dir() and not output.is_symlink() and
                    all(not parent.is_symlink() for parent in output.parents), 'LEGACY_COLLECTOR_OUTPUT')
            parent = output.parent.stat()
            require(parent.st_uid == os.geteuid() and stat.S_ISDIR(parent.st_mode) and not parent.st_mode & 0o022,
                    'LEGACY_COLLECTOR_OUTPUT_OWNER')
            require(time.time() < document['expires_at'], 'LEGACY_PENDING_EXPIRED')
            descriptor, temporary = tempfile.mkstemp(prefix='.legacy-', dir=output.parent)
            try:
                with os.fdopen(descriptor, 'wb') as stream:
                    os.fchown(stream.fileno(), -1, output.parent.stat().st_gid)
                    os.fchmod(stream.fileno(), 0o640)
                    stream.write(json.dumps(document, separators=(',', ':')).encode())
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, output)
                directory = os.open(output.parent, os.O_DIRECTORY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
            save(witness.with_suffix('.complete.json'), dict(result='PUBLISHED_NOT_APPLICATION_ACCEPTANCE', boot=selected['boot']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuration', type=Path, required=True)
    parser.add_argument('kind', choices=('bindings', 'notifications'))
    args = parser.parse_args()
    require(os.geteuid() == 0, 'LEGACY_COLLECTOR_ROOT_REQUIRED')
    automatic(args.configuration, args.kind)


if __name__ == '__main__':
    main()
