"""Bounded, controller-owned publication/acceptance history for initial support."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import signal
import subprocess

from scripts.control_ha_initial import digest, private, read, require, save, serialized
from scripts import control_ha_initial_inputs as inputs
from scripts import control_ha_initial_projections as semantic
from scripts.control_ha_mailbox_startup import unique


class Source:
    def __init__(self, registry, plan):
        self.plan = plan
        self.config = plan['configuration']
        self.root = Path(registry)/('projection-'+digest(plan['resources']))
        self.binding = dict(target=digest(plan['resources']), source=plan['inputs']['projection_source'],
                            software=digest(plan['inputs']['software']), anchor=digest(plan['inputs']['store']))

    @contextmanager
    def locked(self, *, observer=None, stage='support.validate'):
        if observer is None and not self.root.exists():
            try:
                self.root.mkdir(mode=0o700)
            except FileExistsError:
                pass
        with (serialized(self.root) if observer is None else observer.locked(self.root, stage)):
            yield self

    def publications(self):
        paths = sorted(self.root.glob('publication-*.json'))
        require(len(paths) <= 256, 'INITIAL_PROJECTION_HISTORY_LIMIT')
        previous = None
        result = []
        for index, path in enumerate(paths):
            record = read(path)
            require(path.name == f'publication-{index:04d}.json' and set(record) ==
                    {'schema', 'binding', 'previous', 'accepted_before', 'snapshot', 'collected_at'} and
                    record['schema'] == 'fc-initial-projection-v1' and record['binding'] == self.binding and
                    record['previous'] == previous, 'INITIAL_PROJECTION_SOURCE_HISTORY')
            require(type(record['collected_at']) in (int, float), 'INITIAL_PROJECTION_SOURCE_TIME')
            semantic.snapshot(record['snapshot'], self.config['public'], now=record['collected_at'])
            previous = digest(record)
            result.append(record)
        return result

    def anchor(self):
        return self.plan['inputs']['store']['projections']

    def current_file(self):
        path = Path(self.config['snapshot'])
        try:
            pin = inputs.node(path, self.config['uid'], private=False)
        except FileNotFoundError:
            return None
        require(pin['mode'] & 0o027 == 0, 'INITIAL_PROJECTION_FILE_MODE')
        before = path.stat()
        raw = inputs.raw(path, 512*1024)
        after = path.stat()
        identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        require(identity(before) == identity(after), 'INITIAL_PROJECTION_FILE_CHANGED')
        return dict(document=json.loads(raw, object_pairs_hook=unique), identity=identity(after),
                    sha256=hashlib.sha256(raw).hexdigest())

    def floors(self, current, publications):
        introduced = self.business(current)
        observations = sorted(self.root.glob('observation-*.json'))
        require(len(observations) <= 512, 'INITIAL_PROJECTION_OBSERVATION_LIMIT')
        historical = sorted(self.root.glob('reconciliation-floor-*.json'))
        require(len(historical) <= 256, 'INITIAL_PROJECTION_HISTORY_LIMIT')
        for path in historical:
            record = read(path)
            require(set(record) == {'schema','binding','operation','boot','plan','intent','publications_sha256',
                                    'publication_count','accepted','introduced_records','live_authority',
                                    'dispatch','capture_permitted'} and
                    record['schema'] == 'fc-initial-historical-projection-floor-v1' and
                    record['binding'] == self.binding and
                    all(semantic.hexadecimal(record[name],64) for name in ('plan','intent')) and
                    type(record['operation']) is str and type(record['boot']) is str and
                    record['live_authority'] is False and record['dispatch'] is False and
                    record['capture_permitted'] is False and
                    path.name == 'reconciliation-floor-'+record['intent']+'.json',
                    'INITIAL_RECONCILE_FLOOR_BINDING')
            count = record['publication_count']
            require(type(count) is int and 0 < count <= len(publications) and
                    digest(publications[:count]) == record['publications_sha256'],
                    'INITIAL_PROJECTION_HISTORY_TRUNCATED')
            semantic.verify(self.anchor(),record['accepted'],publications[:count],
                            self.config['public'],require_applied=True)
            floor = record['accepted']['support-bindings']['sequence']
            require(current['projections'].get('support-bindings',{}).get('sequence',0) >= floor,
                    'INITIAL_ACCEPTED_PROJECTION_ROLLBACK')
            require(all(current['records'].get(name) == value for name,value in record['introduced_records'].items()),
                    'INITIAL_INTRODUCED_RECORD_CHANGED')
        for path in observations:
            observation = read(path)
            require(set(observation) == {'schema','binding','operation','publications_sha256','publication_count',
                                        'accepted','introduced_records'} and
                    observation['schema'] == 'fc-initial-projection-observation-v1' and
                    path.name == 'observation-'+digest(observation)+'.json' and
                    observation['binding'] == self.binding, 'INITIAL_PROJECTION_OBSERVATION_BINDING')
            count = observation['publication_count']
            require(type(count) is int and 0 <= count <= len(publications) and
                    digest(publications[:count]) == observation['publications_sha256'],
                    'INITIAL_PROJECTION_HISTORY_TRUNCATED')
            semantic.verify(self.anchor(),observation['accepted'],
                            publications[:count],self.config['public'],require_applied=True)
            floor = observation['accepted'].get('support-bindings')
            if floor is not None:
                actual = current['projections'].get('support-bindings')
                require(actual is not None and actual['sequence'] >= floor['sequence'],
                        'INITIAL_ACCEPTED_PROJECTION_ROLLBACK')
            require(all(current['records'].get(name) == value for name,value in observation['introduced_records'].items()),
                    'INITIAL_INTRODUCED_RECORD_CHANGED')
        return introduced

    def historical_floor(self, current, intent, *, completed=False):
        if intent['publication'] is None:
            return
        publications = self.publications()
        introduced = self.floors(current,publications)
        semantic.verify(self.anchor(),intent['after']['projections'],publications,
                        self.config['public'],require_applied=True)
        record = dict(schema='fc-initial-historical-projection-floor-v1',binding=self.binding,
                      operation=intent['operation'],boot=intent['boot'],plan=intent['plan'],intent=digest(intent),
                      publications_sha256=digest(publications),publication_count=len(publications),
                      accepted=intent['after']['projections'],introduced_records=introduced,
                      live_authority=False,dispatch=False,capture_permitted=False)
        path = self.root/('reconciliation-floor-'+digest(intent)+'.json')
        if completed:
            require(path.exists(),'INITIAL_RECONCILE_FLOOR_MISSING')
            require(read(path) == record,'INITIAL_RECONCILE_FLOOR_BINDING')
        else:
            require(current['projections'] == intent['after']['projections'],'INITIAL_RECONCILE_TRANSITION')
            save(path,record)

    def business(self, current):
        return semantic.business(self.plan['inputs']['store'],current)

    def verify(self, current, file, *, active=False):
        publications = self.publications()
        anchor = self.anchor()
        introduced = self.floors(current,publications)
        require(file is not None or not publications, 'INITIAL_PROJECTION_FILE_MISSING')
        require(not active or file is not None or not current['projections'], 'INITIAL_PROJECTION_FILE_MISSING')
        document = file['document'] if file is not None else None
        expected = semantic.verify(anchor, current['projections'], publications, self.config['public'],
                                   active=document, now=time.time() if active else None, require_applied=active)
        if active:
            observation = dict(schema='fc-initial-projection-observation-v1', binding=self.binding,
                               operation=self.plan['operation'], publications_sha256=digest(publications),
                               publication_count=len(publications), accepted=current['projections'],
                               introduced_records=introduced)
            save(self.root/('observation-'+digest(observation)+'.json'),observation)
        return expected

    def _publish(self, document, current):
        semantic.snapshot(document, self.config['public'], now=time.time())
        publications = self.publications()
        self.floors(current,publications)
        retry = bool(publications and publications[-1]['snapshot'] == document)
        expected = semantic.verify(self.anchor(), current['projections'], publications,
                                   self.config['public'], require_applied=not retry)
        if retry:
            record = publications[-1]
        else:
            require(len(publications) < 256, 'INITIAL_PROJECTION_HISTORY_LIMIT')
            semantic.advance(expected, document, self.config['public'])
            record = dict(schema='fc-initial-projection-v1', binding=self.binding,
                          previous=digest(publications[-1]) if publications else None,
                          accepted_before=current['projections'], snapshot=document, collected_at=time.time())
            save(self.root/f'publication-{len(publications):04d}.json', record)
        self.restore_document(record['snapshot'])

    def restore_document(self, document):
        semantic.snapshot(document,self.config['public'],now=time.time())
        publications = self.publications()
        require(publications and publications[-1]['snapshot'] == document, 'INITIAL_PROJECTION_SOURCE')
        descriptor, temporary = tempfile.mkstemp(prefix='.projection-', dir=Path(self.config['snapshot']).parent)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                os.fchown(stream.fileno(), self.config['uid'], self.config['gid'])
                os.fchmod(stream.fileno(), 0o600)
                stream.write(json.dumps(document, separators=(',', ':')).encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.config['snapshot'])
            directory = os.open(Path(self.config['snapshot']).parent, os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def synthetic(self, document, current):
        require(os.environ.get('FC_INITIAL_SYSTEM_FIXTURE') == '1' and
                self.config['projection_source']['kind'] == 'isolated-synthetic' and
                self.config['custody']['scope'] == 'isolated-synthetic', 'INITIAL_SYNTHETIC_SOURCE_ONLY')
        self._publish(document, current)

    def collect(self, current):
        self._publish(self.collect_document('provisioning.support_bindings'), current)

    def collect_document(self, module, extra=()):
        from control.publisher_deadline import remaining
        from scripts.control_ha_initial_admission import collection_deadline, DEADLINE
        deadline = collection_deadline.get()
        require(module in ('provisioning.support_bindings','provisioning.subscription_collector'),
                'INITIAL_COLLECTOR_MODULE')
        source = self.config['projection_source']
        require(source['kind'] == 'restricted-ssh', 'INITIAL_COLLECTOR_SOURCE_REQUIRED')
        with tempfile.TemporaryDirectory(prefix='collect-', dir=self.root) as temporary:
            output = Path(temporary)/'snapshot.json'
            arguments = [self.config['python'],'-I','-B','-c',
                'import runpy,sys;sys.path.insert(0,sys.argv.pop(1));runpy.run_module(sys.argv.pop(1),run_name="__main__")',
                self.config['source'],module,'--host',source['host'],'--key',source['key'],
                '--known-hosts',source['known_hosts'],'--output',str(output),*extra]
            environment = dict(PATH='/usr/sbin:/usr/bin:/sbin:/bin',LANG='C',
                               FC_OWNER_CAPTURE_GATE=source['gate'],FC_PSEUDONYM_ALIASES=source['aliases'])
            seconds = 15 if deadline is None else remaining(deadline-1,15,DEADLINE)
            process = subprocess.Popen(arguments,env=environment,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL,start_new_session=True)
            try:
                try:
                    status = process.wait(timeout=seconds)
                except subprocess.TimeoutExpired:
                    raise ValueError('INITIAL_COLLECTOR_TIMEOUT') from None
            except BaseException as error:
                try:
                    try:
                        os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=5 if deadline is None else remaining(deadline,1,DEADLINE))
                except BaseException:
                    error.add_note('INITIAL_COLLECTOR_CLEANUP_INCOMPLETE')
                raise
            require(status == 0, 'INITIAL_COLLECTOR_REFUSED_'+str(status))
            for name in ('key','known_hosts','aliases'):
                require(dict(pin=inputs.node(source[name],0),sha256=hashlib.sha256(inputs.raw(
                    source[name],32*1024**2 if name=='aliases' else 65536)).hexdigest()) ==
                        self.binding['source']['files'][name], 'INITIAL_PROJECTION_SOURCE_CHANGED')
            private(output)
            return read(output)
