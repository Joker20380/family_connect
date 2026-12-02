"""Operation-bound witnesses for the pinned b7 automatic support collectors."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time

from control import application_legacy_notifications as notifications
from control.application_timers import timer_unit
from control.publisher_deadline import bounded
from scripts import control_ha_support_replace as replacement
from scripts.control_ha_initial import private, read, require, save, serialized
from scripts.control_ha_initial_admission import admitted, process_deadline
from scripts.control_ha_mailbox_startup import encoded
from scripts import control_ha_support_profile as production


def unit(configuration, python, source, baseline, kind, aliases):
    arguments = [python, '-I', '-B', '-c',
        "import sys;sys.path[:0]="+repr([baseline, source])+";from scripts.control_ha_support_publications import main;main()",
        '--configuration', str(configuration), kind]
    environment = '' if aliases is None else 'Environment=FC_PSEUDONYM_ALIASES='+shlex.quote(aliases)+'\n'
    return ('[Service]\nType=oneshot\nUser=root\nUMask=0077\nEnvironment=PYTHONDONTWRITEBYTECODE=1\n'+
            environment+'TimeoutStartSec=25\nExecStart='+shlex.join(arguments)+'\n')


class Journal:
    def __init__(self, path):
        self.path = private(path)
        self.configuration = read(path)
        self.digest = replacement.digest(path)
        value = self.configuration
        fields = {'schema', 'previous', 'plan_sha256', 'registry', 'source', 'python', 'collectors', 'sources'}
        if value.get('schema') == 'fc-support-publications-production-v1':
            fields |= {'profile', 'environment_sha256', 'generation', 'aliases_digest'}
        require(set(value) == fields and
                value['schema'] in ('fc-support-publications-v1', 'fc-support-publications-production-v1') and
                set(value['collectors']) == {'bindings', 'notifications'},
                'RECOVERY_PUBLICATION_CONFIGURATION')
        self.previous = replacement.Replacement(value['previous'],
            baseline_variant=replacement.admission.MANDATORY_COLLECTOR_BASELINE)
        require(replacement.digest(self.previous.root/'plan.json') == value['plan_sha256'],
                'RECOVERY_PUBLICATION_PREDECESSOR')
        self.root = private(value['registry'], directory=True)
        require(stat.S_IMODE(self.root.stat().st_mode) == 0o700, 'RECOVERY_PUBLICATION_REGISTRY')
        self.validate()

    def validate(self):
        from scripts.control_ha_support_recovery import sources
        value, plan = self.configuration, self.previous.plan
        require(value['sources'] == sources() and Path(value['source']).resolve() == Path(__file__).resolve().parents[1],
                'RECOVERY_PUBLICATION_SOURCE')
        replacement.admission.sources(plan['baseline'], plan['baseline_pins'],
            baseline_variant=replacement.admission.MANDATORY_COLLECTOR_BASELINE)
        require(value['python'] == plan['executable'] or
                Path(value['python']).resolve() == Path(plan['executable']).resolve(), 'RECOVERY_PUBLICATION_PYTHON')
        require(replacement.digest(plan['executable']) == plan['executable_sha256'], 'RECOVERY_PUBLICATION_PYTHON_PIN')
        is_production = value['schema'] == 'fc-support-publications-production-v1'
        for index, kind in enumerate(('bindings', 'notifications')):
            specification = value['collectors'][kind]
            require(set(specification) == {'unit', 'host', 'key', 'known_hosts', 'output', 'aliases',
                    'key_sha256', 'known_hosts_sha256', 'aliases_sha256'} and
                    re.fullmatch('[a-zA-Z0-9_-]{1,90}', specification['unit']) is not None,
                    'RECOVERY_PUBLICATION_COLLECTOR')
            for name in ('key', 'known_hosts', 'aliases'):
                if is_production and name == 'aliases':
                    continue
                require(specification[name+'_sha256'] == (None if specification[name] is None else
                        replacement.digest(private(specification[name]))), 'RECOVERY_PUBLICATION_CREDENTIAL_CHANGED')
            arguments = plan['new_argv']
            option = '--snapshot' if kind == 'bindings' else '--subscription-feed'
            require(arguments.count(option) == 1 and arguments[arguments.index(option)+1] == specification['output'],
                    'RECOVERY_PUBLICATION_MAPPING')
            if is_production:
                continue
            expected = {'.service':unit(self.path, value['python'], value['source'], plan['baseline'], kind, specification['aliases']),
                        '.timer':timer_unit(index)}
            for suffix, content in expected.items():
                name = specification['unit']+suffix
                path = Path('/etc/systemd/system')/name
                info = path.lstat()
                require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and
                        path.read_bytes() == content.encode(), 'RECOVERY_PUBLICATION_UNIT')
                raw = subprocess.check_output(['systemctl', 'show', name,
                    '--property=FragmentPath,NeedDaemonReload,DropInPaths,LoadState'], text=True, timeout=10)
                require(dict(row.split('=', 1) for row in raw.splitlines()) == dict(FragmentPath=str(path),
                    NeedDaemonReload='no', DropInPaths='', LoadState='loaded'), 'RECOVERY_PUBLICATION_LOADED_UNIT')
        if is_production:
            production.validate(self)

    def records(self, *, pending=False):
        result = []
        paths = [path for path in sorted(self.root.glob('publication-*.json')) if not path.name.endswith('.complete.json')]
        for path in paths:
            require(path.name == 'publication-'+str(len(result)).zfill(6)+'.json', 'RECOVERY_PUBLICATION_SEQUENCE')
            record = read(path)
            fields = {'sequence', 'kind', 'document', 'collected_at', 'configuration_sha256', 'invocation', 'boot'}
            if self.configuration.get('schema') == 'fc-support-publications-production-v1':
                fields.add('ingress')
                require(record.get('kind') in ('bindings', 'notifications') and
                        record.get('ingress') == production.ingress(self.configuration, record['kind']),
                        'RECOVERY_PUBLICATION_INGRESS')
            require(set(record) == fields and
                    record['sequence'] == len(result) and record['configuration_sha256'] == self.digest and
                    record['kind'] in self.configuration['collectors'] and
                    re.fullmatch('[0-9a-f]{32}', record['invocation']) is not None and
                    record['boot'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                    'RECOVERY_PUBLICATION_BINDING')
            if not path.with_suffix('.complete.json').exists():
                require(pending and path == paths[-1], 'RECOVERY_PUBLICATION_INCOMPLETE')
            else:
                require(read(path.with_suffix('.complete.json')) == dict(sha256=replacement.digest(path), result='PUBLISHED'),
                        'RECOVERY_PUBLICATION_COMPLETION')
            result.append(record)
        require(len(result) <= 10000, 'RECOVERY_PUBLICATION_LIMIT')
        return result

    def reconcile(self):
        records = self.records(pending=True)
        if records:
            last = records[-1]
            path = self.root/('publication-'+str(last['sequence']).zfill(6)+'.json')
            complete = path.with_suffix('.complete.json')
            if not complete.exists():
                output = Path(self.configuration['collectors'][last['kind']]['output'])
                present = output.is_file() and not output.is_symlink() and json.loads(output.read_bytes()) == last['document']
                if not present:
                    require(time.time() < last['document']['expires_at'], 'RECOVERY_PUBLICATION_EXPIRED_UNKNOWN')
                    publish(output, last['document'])
                save(complete, dict(sha256=replacement.digest(path), result='PUBLISHED'))
        return self.records()

    def latest(self):
        records = self.records()
        selected = []
        for kind in ('bindings', 'notifications'):
            matching = [record for record in records if record['kind'] == kind]
            require(matching, 'RECOVERY_PUBLICATION_CYCLE_REQUIRED')
            record = matching[-1]
            path = Path(self.configuration['collectors'][kind]['output'])
            if self.configuration.get('schema') == 'fc-support-publications-production-v1':
                production.trusted_file(path, gid=979, mode=0o640)
            info = path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1 and
                    stat.S_IMODE(info.st_mode) == 0o640 and
                    json.loads(path.read_bytes()) == record['document'] and time.time() < record['document']['expires_at'],
                    'RECOVERY_PUBLICATION_OUTPUT')
            selected.append(record)
        return records, selected

    def anchor(self, snapshot):
        records, latest = self.latest()
        seeds = []
        for record in latest:
            document = record['document']
            if record['kind'] == 'notifications':
                cursor = snapshot['values'].get('subscription-cursor')
                expected = (-1, None) if cursor is None else (cursor['position'], cursor['position_hash'])
                if (document['cursor'], document['anchor']) != expected:
                    require(cursor is not None and document['position'] == cursor['position'] and
                            document['position_hash'] == cursor['position_hash'], 'RECOVERY_PUBLICATION_ANCHOR_CURSOR')
                    continue
            seeds.append(record)
        return dict(configuration_sha256=self.digest, count=len(records), seeds=seeds,
                    prefix_sha256=hashlib.sha256(encoded(records)).hexdigest())

    def since(self, anchor):
        records = self.records()
        count = anchor['count']
        require(anchor['configuration_sha256'] == self.digest and len(records) >= count and
                hashlib.sha256(encoded(records[:count])).hexdigest() == anchor['prefix_sha256'] and
                all(record in records[:count] for record in anchor['seeds']), 'RECOVERY_PUBLICATION_ANCHOR_CHANGED')
        return [dict(record, sequence=index) for index, record in enumerate(anchor['seeds']+records[count:])]

    @contextmanager
    def interval(self):
        self.validate()
        with serialized(self.root):
            yield
        self.validate()


def publish(output, document):
    require(not output.is_symlink() and all(not parent.is_symlink() for parent in output.parents), 'RECOVERY_PUBLICATION_OUTPUT_PATH')
    parent = output.parent.stat()
    require(parent.st_uid == 0 and not parent.st_mode & 0o022, 'RECOVERY_PUBLICATION_OUTPUT_OWNER')
    descriptor, temporary = tempfile.mkstemp(prefix='.recovery-', dir=output.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            os.fchown(stream.fileno(), 0, parent.st_gid)
            os.fchmod(stream.fileno(), 0o640)
            stream.write(json.dumps(document, separators=(',', ':')).encode())
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output)
        descriptor = os.open(output.parent, os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def collect(path, kind):
    from provisioning import owner_capture, support_bindings, subscription_collector
    configuration = read(path)
    deadline = process_deadline(seconds=production.DEADLINES[kind]
        if configuration.get('schema') == 'fc-support-publications-production-v1' else 25)
    with bounded(deadline, 'RECOVERY_COLLECTOR_DEADLINE'):
        journal = Journal(path)
        specification = journal.configuration['collectors'][kind]
        require(os.environ.get('FC_PSEUDONYM_ALIASES') == specification['aliases'], 'RECOVERY_PUBLICATION_ALIAS')
        for module in (owner_capture, support_bindings, subscription_collector):
            require(Path(module.__file__).resolve().parent.parent == Path(journal.previous.plan['baseline']),
                    'RECOVERY_PUBLICATION_IMPORT')
        invocation = os.environ.get('INVOCATION_ID', '')
        require(re.fullmatch('[0-9a-f]{32}', invocation) is not None, 'RECOVERY_PUBLICATION_INVOCATION')
        with admitted(journal.root, deadline, {}), journal.interval(), owner_capture.operation():
            records = journal.reconcile()
            command = 'support-bindings' if kind == 'bindings' else subscription_collector.command(journal.previous.plan['socket'])
            staging = journal.root/('collect-'+kind+'.json')
            support_bindings.collect(specification['host'], Path(specification['key']), Path(specification['known_hosts']),
                                     staging, command=command)
            document = read(staging)
            record = dict(sequence=len(records), kind=kind, document=document, collected_at=time.time(),
                          configuration_sha256=journal.digest, invocation=invocation,
                          boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
            if journal.configuration['schema'] == 'fc-support-publications-production-v1':
                record['ingress'] = production.ingress(journal.configuration, kind)
            witness = journal.root/('publication-'+str(len(records)).zfill(6)+'.json')
            save(witness, record)
            require(time.time() < document['expires_at'], 'RECOVERY_PUBLICATION_EXPIRED')
            publish(Path(specification['output']), document)
            save(witness.with_suffix('.complete.json'), dict(sha256=replacement.digest(witness), result='PUBLISHED'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuration', type=Path, required=True)
    parser.add_argument('kind', choices=('bindings', 'notifications'))
    args = parser.parse_args()
    require(os.geteuid() == 0, 'RECOVERY_PUBLICATION_ROOT')
    collect(args.configuration, args.kind)


if __name__ == '__main__':
    main()
