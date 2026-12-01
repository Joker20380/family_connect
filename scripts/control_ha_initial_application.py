"""Initial-history support adapter with explicit, source-witnessed undelivered feed inputs."""
import argparse
import json
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import tempfile
import time
import re
import sys

from scripts.control_ha_initial import Initial, digest, private, read, require, save, serialized
from scripts.control_ha_initial_projection_source import Source
from scripts.control_ha_initial_system import System
from scripts import control_ha_initial_inputs as inputs
from scripts import control_ha_initial_notifications as notifications
from scripts import control_ha_initial_projections as projections


def collector_unit(configuration, registry, configuration_file, action, *, fixture=False):
    require(action in ('bindings','feed'),'APPLICATION_COLLECTOR_ACTION')
    require(configuration['projection_source']['kind'] == 'restricted-ssh','APPLICATION_COLLECTOR_SOURCE')
    paths = [str(registry),str(configuration_file),configuration['source'],configuration['python'],
             configuration['runtime'],configuration['gate'],configuration['projection_source']['gate']]
    require(all(re.fullmatch('/[A-Za-z0-9_./-]+',path) and '..' not in Path(path).parts for path in paths),
            'APPLICATION_UNIT_PATH')
    arguments = (configuration['python']+' -I -B -c "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));'
                 'runpy.run_module(\'scripts.control_ha_initial_application\',run_name=\'__main__\')" '+
                 configuration['source']+' '+action+' --automatic --registry '+str(registry)+' --configuration '+str(configuration_file))
    writable = [str(registry),configuration['runtime'],configuration['gate'],configuration['projection_source']['gate']]
    return ('[Service]\nType=oneshot\nUMask=0077\n'+('Environment=FC_INITIAL_SYSTEM_FIXTURE=1\n' if fixture else '')+
        'ProtectSystem=strict\nProtectHome=yes\nPrivateTmp=yes\nNoNewPrivileges=yes\n'
        'ReadWritePaths='+' '.join(writable)+'\nWorkingDirectory='+configuration['source']+
        '\nExecStart='+arguments+'\nTimeoutStartSec=25\n')


class ApplicationSource(Source):
    def __init__(self, registry, plan):
        super().__init__(registry,plan)
        self.base = self.root
        self.checkpoint = None
        self.select_epoch()

    def select_epoch(self):
        checkpoints = sorted(self.base.glob('checkpoint-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].json'))
        self.checkpoint = None
        self.root = self.base
        if not checkpoints:
            return
        path = checkpoints[-1]
        value = read(path)
        require(value['schema'] == 'fc-initial-normal-checkpoint-v1' and value['binding'] == self.binding and
                value['epoch'] == len(checkpoints) and path.name == f'checkpoint-{len(checkpoints):08d}.json',
                'APPLICATION_CHECKPOINT_BINDING')
        previous = read(checkpoints[-2]) if len(checkpoints) > 1 else None
        require(value['previous'] == (digest(previous) if previous else None), 'APPLICATION_CHECKPOINT_CHAIN')
        projections.validate(value['projections'],self.config['public'])
        self.checkpoint = value
        self.root = self.base/f'epoch-{value["epoch"]:08d}'

    @contextmanager
    def locked(self, *, observer=None, stage='support.validate'):
        from scripts.control_ha_initial_admission import collection_event
        if observer is None and not self.base.exists():
            try:
                self.base.mkdir(mode=0o700)
            except FileExistsError:
                pass
        event = collection_event.get() if observer is None else None
        section = {}
        try:
            with (serialized(self.base) if observer is None else observer.locked(self.base, stage)):
                if event is not None:
                    current = private(self.base/'controller.lock').stat()
                    require([current.st_dev,current.st_ino] == event['source_lock_identity'],
                            'INITIAL_AUTOMATIC_LOCK_CHANGED')
                    section['acquired_monotonic'] = time.monotonic()
                    event.setdefault('source_sections',[]).append(section)
                self.select_epoch()
                if observer is None and not self.root.exists():
                    self.root.mkdir(mode=0o700)
                yield self
                if event is not None:
                    current = private(self.base/'controller.lock').stat()
                    require([current.st_dev,current.st_ino] == event['source_lock_identity'],
                            'INITIAL_AUTOMATIC_LOCK_CHANGED')
        finally:
            if section:
                section['released_monotonic'] = time.monotonic()

    def anchor(self):
        return self.checkpoint['projections'] if self.checkpoint else super().anchor()

    def notification_anchor(self):
        return self.checkpoint['notifications'] if self.checkpoint else self.plan['inputs']['store']['notifications']

    def notification_context(self):
        return self.checkpoint['last_feed'] if self.checkpoint else None

    def feed_history(self):
        records = []
        previous = None
        for index, path in enumerate(sorted(self.root.glob('feed-[0-9][0-9][0-9][0-9].json'))):
            require(index < 256 and path.name == f'feed-{index:04d}.json', 'APPLICATION_FEED_HISTORY_LIMIT')
            record = read(path)
            require(set(record) == {'schema','binding','previous','accepted_before','feed','collected_at'} and
                    record['schema'] == notifications.CONTRACT and record['binding'] == self.binding and
                    record['previous'] == previous, 'APPLICATION_FEED_SOURCE_HISTORY')
            notifications.validate_feed(record['feed'], collected_at=record['collected_at'])
            previous = digest(record)
            records.append(record)
        return records

    def normal(self, current, *, accepted=False):
        history = self.feed_history()
        expected = notifications.verify(self.notification_anchor(),
                                        current['notifications'], history, now=time.time(),context=self.notification_context())
        observed = notifications.canonical(current['notifications'],now=time.time())
        floor_path = self.root/'feed-floor.json'
        if floor_path.exists():
            floor = read(floor_path)
            count = floor['count']
            require(floor['binding'] == self.binding and type(count) is int and 0 <= count <= len(history) and
                    floor['history'] == digest(history[:count]), 'APPLICATION_FEED_HISTORY_TRUNCATED')
            prior = notifications.verify(self.notification_anchor(),floor['accepted'],history[:count],
                                         now=time.time(),context=self.notification_context())
            require(prior == floor['accepted'], 'APPLICATION_FEED_FLOOR')
            if prior:
                require(observed.get(notifications.CURSOR,{}).get('position',-1) >= prior[notifications.CURSOR]['position'],
                        'APPLICATION_NOTIFICATION_ROLLBACK')
                require(all(name in observed for name in prior), 'APPLICATION_NOTIFICATION_ROLLBACK')
            require(all(current['notifications'].get(name,{}).get('status') == 'expired' for name in floor['expired']),
                    'APPLICATION_NOTIFICATION_TERMINAL_ROLLBACK')
        if self.checkpoint:
            require(all(current['notifications'].get(name,{}).get('status') == 'expired'
                        for name,value in self.checkpoint['store']['notifications'].items()
                        if name.startswith(notifications.PREFIX) and value['status'] == 'expired'),
                    'APPLICATION_NOTIFICATION_TERMINAL_ROLLBACK')
        if accepted and observed == expected:
            floor = dict(binding=self.binding,count=len(history),history=digest(history),accepted=expected,
                         expired=sorted(name for name,value in current['notifications'].items()
                                        if name.startswith(notifications.PREFIX) and value['status'] == 'expired'))
            save(self.root/('feed-observation-'+digest(floor)+'.json'),floor)
            save(floor_path,floor,replace=True)
        return expected

    def business(self, current):
        self.normal(current)
        anchor = dict(self.plan['inputs']['store'])
        current = dict(current)
        for value in (anchor,current):
            value['records'] = {name: sealed for name,sealed in value['records'].items()
                                if not notifications.member(name)}
        return projections.business(anchor,current)

    def verify(self, current, file, *, active=False):
        if self.checkpoint:
            floor = self.checkpoint['projections'].get('support-bindings')
            require(floor is None or current['projections'].get('support-bindings',{}).get('sequence',0) >= floor['sequence'],
                    'INITIAL_ACCEPTED_PROJECTION_ROLLBACK')
            require(all(current['records'].get(name) == sealed for name,sealed in self.checkpoint['introduced'].items()),
                    'INITIAL_INTRODUCED_RECORD_CHANGED')
        historical_missing = (file is None and not active and self.plan.get('boot') is not None and
                              self.plan['boot'] != System.boot())
        if historical_missing:
            self.floors(current,self.publications())
            result = projections.verify(self.anchor(),current['projections'],self.publications(),self.config['public'])
        elif self.checkpoint and not self.publications():
            self.floors(current,[])
            require(current['projections'] == self.anchor(),'INITIAL_PROJECTION_UNWITNESSED_CHANGE')
            if file is not None:
                require(file['document'] == self.anchor().get('support-bindings'),'INITIAL_PROJECTION_SOURCE')
            if active:
                require(file is not None,'INITIAL_PROJECTION_FILE_MISSING')
                projections.snapshot(file['document'],self.config['public'],now=time.time())
            result = self.anchor()
        else:
            result = super().verify(current,file,active=active)
        self.normal(current,accepted=active)
        return result

    def rollover(self, current):
        publications = self.publications()
        self.floors(current,publications)
        projections.verify(self.anchor(),current['projections'],publications,self.config['public'],require_applied=True)
        file = self.current_file()
        if file is not None:
            require(file['document'] == current['projections'].get('support-bindings'),'INITIAL_PROJECTION_SOURCE')
        require(notifications.canonical(current['notifications'],now=time.time()) == self.normal(current),
                'APPLICATION_PREVIOUS_FEED_NOT_APPLIED')
        files = {path.name:hashlib.sha256(inputs.raw(path)).hexdigest()
                 for path in sorted(self.root.glob('*.json'))
                 if not path.name.startswith('checkpoint-')}
        require(files, 'APPLICATION_EMPTY_CHECKPOINT')
        epoch = self.checkpoint['epoch']+1 if self.checkpoint else 1
        feed_file = self.feed_file()
        feeds = self.feed_history()
        value = dict(schema='fc-initial-normal-checkpoint-v1',binding=self.binding,epoch=epoch,
                     previous=digest(self.checkpoint) if self.checkpoint else None,
                     archived_directory='.' if epoch == 1 else f'epoch-{epoch-1:08d}',files=files,
                     projections=current['projections'],notifications=self.normal(current),
                     introduced=self.business(current),operation=self.plan['operation'],store=current,
                     last_feed=feeds[-1]['feed'] if feeds else self.notification_context(),
                     feed_file_sha256=feed_file['sha256'] if feed_file else None)
        save(self.base/f'checkpoint-{epoch:08d}.json',value)
        self.select_epoch()
        self.root.mkdir(mode=0o700,exist_ok=True)

    def ensure_room(self, current):
        if len(self.publications()) >= 255 or len(self.feed_history()) >= 255 or len(list(self.root.glob('observation-*.json'))) >= 510:
            self.rollover(current)

    def audit(self):
        selected = self.checkpoint
        selected_root = self.root
        previous = None
        try:
            for index, path in enumerate(sorted(self.base.glob('checkpoint-*.json')),1):
                checkpoint = read(path)
                require(checkpoint['binding'] == self.binding and checkpoint['epoch'] == index and
                        checkpoint['previous'] == (digest(previous) if previous else None),
                        'APPLICATION_CHECKPOINT_CHAIN')
                archived = '.' if index == 1 else f'epoch-{index-1:08d}'
                require(checkpoint['archived_directory'] == archived,'APPLICATION_CHECKPOINT_PATH')
                self.root, self.checkpoint = self.base/archived, previous
                actual = {name:hashlib.sha256(inputs.raw(self.root/name)).hexdigest() for name in checkpoint['files']
                          if Path(name).name == name and name.endswith('.json')}
                require(actual == checkpoint['files'],'APPLICATION_CHECKPOINT_ARCHIVE_CHANGED')
                current = checkpoint['store']
                publications = self.publications()
                document = publications[-1]['snapshot'] if publications else self.anchor().get('support-bindings')
                self.verify(current,dict(document=document) if document else None)
                require(current['projections'] == checkpoint['projections'] and
                        self.normal(current) == checkpoint['notifications'] and
                        self.business(current) == checkpoint['introduced'], 'APPLICATION_CHECKPOINT_STATE')
                previous = checkpoint
        finally:
            self.root,self.checkpoint = selected_root,selected
        return dict(epochs=selected['epoch'] if selected else 0,tail=digest(selected) if selected else None)

    def feed_file(self):
        path = Path(self.config['application']['subscription_feed'])
        try:
            pin = inputs.node(path,self.config['uid'])
        except FileNotFoundError:
            return None
        before = path.stat()
        raw = inputs.raw(path,512*1024)
        after = path.stat()
        require((before.st_dev,before.st_ino,before.st_mtime_ns,before.st_ctime_ns) ==
                (after.st_dev,after.st_ino,after.st_mtime_ns,after.st_ctime_ns),'APPLICATION_FEED_FILE_CHANGED')
        history = self.feed_history()
        document = json.loads(raw)
        if history:
            require(document == history[-1]['feed'],'APPLICATION_FEED_SOURCE_CHANGED')
        elif self.checkpoint:
            require(hashlib.sha256(raw).hexdigest() == self.checkpoint.get('feed_file_sha256'),
                    'APPLICATION_FEED_SOURCE_CHANGED')
        else:
            raise ValueError('APPLICATION_UNWITNESSED_FEED_FILE')
        return dict(pin=pin,sha256=hashlib.sha256(raw).hexdigest())

    def pending_feed(self, current):
        expected = self.normal(current,accepted=True)
        if notifications.canonical(current['notifications'],now=time.time()) == expected:
            return None
        history = self.feed_history()
        require(history and self.feed_file() is not None,'APPLICATION_PENDING_FEED_MISSING')
        record = history[-1]
        require(time.time() < record['feed']['expires_at'],'APPLICATION_PENDING_FEED_EXPIRED')
        return dict(result='APPLICATION_FEED_PENDING',witness=digest(record),
                    position=record['feed']['position'])

    def collect(self, current):
        self.ensure_room(current)
        super().collect(current)

    def _publish(self, document, current):
        self.ensure_room(current)
        super()._publish(document,current)

    def publish_feed(self, document, current):
        self.ensure_room(current)
        history = self.feed_history()
        expected = self.normal(current)
        if history and history[-1]['feed'] == document:
            record = history[-1]
        else:
            require(notifications.canonical(current['notifications'],now=time.time()) == expected,
                    'APPLICATION_PREVIOUS_FEED_NOT_APPLIED')
            collected = time.time()
            notifications.advance(expected,document,collected_at=collected)
            require(len(history) < 256, 'APPLICATION_FEED_HISTORY_LIMIT')
            record = dict(schema=notifications.CONTRACT,binding=self.binding,
                          previous=digest(history[-1]) if history else None,accepted_before=expected,
                          feed=document,collected_at=collected)
            save(self.root/f'feed-{len(history):04d}.json',record)
        path = Path(self.config['application']['subscription_feed'])
        descriptor, temporary = tempfile.mkstemp(prefix='.feed-',dir=path.parent)
        try:
            with os.fdopen(descriptor,'wb') as stream:
                os.fchown(stream.fileno(),self.config['uid'],self.config['gid'])
                os.fchmod(stream.fileno(),0o600)
                stream.write(json.dumps(record['feed'],separators=(',',':')).encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary,path)
            descriptor = os.open(path.parent,os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        finally:
            Path(temporary).unlink(missing_ok=True)


class ApplicationSystem(System):
    restoring = False

    def target_scope(self, configuration):
        if self.registry != Path('/var/lib/fc-initial-registry'):
            return super().target_scope(configuration)
        declaration = Path('/etc/fc-installed/admission-target.json')
        pin = inputs.node(declaration,0)
        encoded = inputs.raw(declaration,16384)
        value = json.loads(encoded)
        names = ('uid','gid','store','key','mailbox','gate','runtime','control','public')
        expected = dict(schema='fc-installed-synthetic-target-v1',registry=str(self.registry),
                        scope='isolated-synthetic',bindings={name:configuration[name] for name in names})
        require(value == expected and configuration['custody']['scope'] == 'isolated-synthetic',
                'APPLICATION_TARGET_DECLARATION')
        require(inputs.node(declaration,0) == pin,'APPLICATION_TARGET_DECLARATION_CHANGED')
        return dict(pin=pin,sha256=hashlib.sha256(encoded).hexdigest())

    def preflight(self, configuration, *, quiescent=True):
        require(type(configuration) is dict and 'application' in configuration, 'APPLICATION_INPUT_CONTRACT')
        contract = configuration['application']
        require(type(contract) is dict and set(contract) == {'schema','subscription_feed'} and
                contract['schema'] == notifications.CONTRACT, 'APPLICATION_INPUT_CONTRACT')
        path = Path(contract['subscription_feed'])
        require(path.is_absolute() and path.parent == Path(configuration['runtime']) and
                path.name == 'subscription-feed.json', 'APPLICATION_FEED_PATH')
        base = {name: value for name,value in configuration.items() if name != 'application'}
        result = super().preflight(base,quiescent=quiescent)
        if result['store']['notifications']:
            controller = Initial(self.registry,self)
            selected = {controller.active().get(resource) for resource in result['resources']}
            require(len(selected) == 1 and None not in selected,'APPLICATION_EXISTING_NOTIFICATION_HISTORY_REQUIRED')
            prior = controller.plan(selected.pop())
            require(prior['configuration'] == configuration and prior['resources'] == result['resources'] and
                    prior['inputs']['store']['notifications'] == {}, 'APPLICATION_EXISTING_NOTIFICATION_HISTORY_REQUIRED')
        return result

    def store(self, configuration, *, quiescent):
        return inputs.store(configuration['store'],configuration['key'],configuration['public'],
                            configuration['uid'],quiescent=quiescent,notifications=True)

    def source(self, plan):
        return ApplicationSource(self.registry,plan)

    def live_observation(self, plan, request, observer, stage):
        from scripts.control_ha_initial_live import observe
        return observe(self, plan, request, observer, stage)

    def observe(self, plan, request, *, observer=None, stage='support'):
        if observer is None:
            return super().observe(plan, request)
        with self.live_observation(plan, request, observer, stage) as observed:
            return observed[2]

    def business(self, plan, retained, current):
        self.source(plan).business(current)
        for name in ('records','projections','startup_inbox','notifications'):
            retained.pop(name)
            current.pop(name)

    def arguments(self, plan, role='support'):
        result = super().arguments(plan,role)
        if role == 'support':
            result += ['--subscription-feed',plan['configuration']['application']['subscription_feed']]
        return result

    def validate(self, plan, *, active=False, observer=None, stage='support.validate'):
        with self.source(plan).locked(observer=observer, stage=stage) as source:
            if observer is not None:
                Initial(self.registry,self).selected(plan)
                require(plan['boot'] == self.boot(), 'APPLICATION_BOOT_CHANGED')
            before = source.current_file(),source.feed_file()
            actual = self._validate_inputs(plan)
            after = source.current_file(),source.feed_file()
            require(before == after,'APPLICATION_SOURCE_FILE_CHANGED')
            if (not active and observer is None and after[0] is None and plan.get('predecessor') is not None and
                    plan['boot'] == self.boot() and not (Path(plan['root'])/'stage-intent.json').exists()):
                Initial(self.registry,self).selected(plan)
                self.no_uid_writers(plan['configuration']['uid'])
                require(self.process(plan) is None,'INITIAL_RECONCILE_WRITER_PRESENT')
                source.audit()
                source.floors(actual['store'],source.publications())
                projections.verify(source.anchor(),actual['store']['projections'],source.publications(),source.config['public'])
                source.normal(actual['store'])
            else:
                source.verify(actual['store'],after[0],active=active)

    def mappings(self, plan, actual, expected):
        actual_pins = dict(actual['pins'])
        original = expected['pins']['runtime']
        if self.restoring:
            require(plan['boot'] != self.boot(), 'APPLICATION_VOLATILE_SAME_BOOT_LOSS')
            actual_pins['runtime'] = original
        elif actual_pins['runtime'] != original:
            witness = read(self.registry/('runtime-'+digest(dict(boot=self.boot(),configuration=plan['configuration']))+'.json'))
            require(witness == dict(boot=self.boot(),configuration=digest(plan['configuration']),
                                    original=original,current=actual_pins['runtime']), 'APPLICATION_RUNTIME_BINDING')
            actual_pins['runtime'] = original
        require(actual_pins == expected['pins'] and actual['resources'] == expected['resources'], 'INITIAL_MAPPING_CHANGED')

    def runtime_pin(self, configuration):
        try:
            return super().runtime_pin(configuration)
        except FileNotFoundError:
            if not self.restoring:
                raise
            return None

    def restore_runtime(self, configuration):
        controller = Initial(self.registry,self)
        candidates = {operation for operation in controller.active().values()
                      if controller.plan(operation)['configuration'] == configuration}
        require(len(candidates) <= 1,'APPLICATION_TARGET_CONFLICT')
        if not candidates:
            return
        prior = controller.plan(next(iter(candidates)))
        if prior['boot'] == self.boot():
            return
        runtime = Path(configuration['runtime'])
        require(Path('/run') in runtime.parents, 'APPLICATION_VOLATILE_PATH')
        inputs.node(runtime.parent,0,directory=True,private=False)
        self.no_uid_writers(configuration['uid'])
        with serialized(self.registry),self.source(prior).locked() as source:
            self.restoring = True
            try:
                current = self._validate_inputs(prior)
                source.audit()
                source.verify(current['store'],source.current_file())
            finally:
                self.restoring = False
            if not runtime.exists():
                runtime.mkdir(mode=0o700)
                os.chown(runtime,configuration['uid'],configuration['gid'])
            pin = self.runtime_pin(configuration)
            require(pin['gid'] == configuration['gid'] and pin['mode'] == 0o700, 'APPLICATION_RUNTIME_MODE')
            save(self.registry/('runtime-'+digest(dict(boot=self.boot(),configuration=configuration))+'.json'),
                 dict(boot=self.boot(),configuration=digest(configuration),
                      original=prior['inputs']['pins']['runtime'],current=pin))

    def boot_application(self, configuration):
        self.restore_runtime(configuration)
        return Initial(self.registry,self).admit_boot(configuration,run=self.start_admission)

    def start_admission(self, operation):
        controller = Initial(self.registry,self)
        plan = controller.plan(operation)
        with serialized(self.registry):
            controller.selected(plan)
            with self.source(plan).locked() as source:
                actual = self._validate_inputs(plan)
                if plan['predecessor'] is not None and not (Path(plan['root'])/'stage-intent.json').exists():
                    from scripts.control_ha_initial_reconcile import reconcile
                    actual['store'] = reconcile(self,plan,source,actual['store'])
                if source.current_file() is None or source.current_file()['document']['expires_at'] <= time.time():
                    require(self.process(plan) is None, 'APPLICATION_UNEXPECTED_SUPPORT')
                    source.collect(actual['store'])
        return controller.run(operation)

    def refresh_feed(self, operation):
        controller = Initial(self.registry,self)
        plan = controller.plan(operation)
        with serialized(self.registry):
            controller.selected(plan)
            process = self.process(plan)
            require(process is not None and self.ready(plan,process), 'APPLICATION_SUPPORT_NOT_READY')
            with self.source(plan).locked() as source:
                actual = self._validate_inputs(plan)
                pending = source.pending_feed(actual['store'])
                if pending is not None:
                    return pending
                document = source.collect_document('provisioning.subscription_collector',
                    ('--socket',str(Path(plan['configuration']['runtime'])/'support.sock')))
                require(self.process(plan) == process,'APPLICATION_COLLECTOR_PROCESS_CHANGED')
                actual = self._validate_inputs(plan)
                source.publish_feed(document,actual['store'])
                return dict(result='APPLICATION_FEED_PUBLISHED')

    def selected_operation(self, configuration):
        controller = Initial(self.registry,self)
        operations = {operation for operation in controller.active().values()
                      if controller.plan(operation)['configuration'] == configuration}
        require(len(operations) == 1,'APPLICATION_SELECTED_OPERATION')
        operation = operations.pop()
        plan = controller.plan(operation)
        controller.selected(plan)
        require(plan['boot'] == self.boot(),'APPLICATION_BOOT_CHANGED')
        return operation

    def automatic(self, action, configuration_file, deadline):
        from control.publisher_deadline import bounded
        from scripts.control_ha_initial_admission import admitted, collection_budget, DEADLINE
        from scripts.control_ha_initial_live import bindings
        event = dict(schema='fc-automatic-admission-v1', action=action, pid=os.getpid(),
                     invocation=os.environ.get('INVOCATION_ID'), admission={})
        try:
            with bounded(deadline, DEADLINE), collection_budget(deadline,event):
                require(action in ('bindings','feed'), 'APPLICATION_AUTOMATIC_ACTION')
                require(re.fullmatch('[0-9a-f]{32}',event['invocation'] or ''), 'APPLICATION_AUTOMATIC_INVOCATION')
                configuration = read(configuration_file)
                operation = self.selected_operation(configuration)
                controller = Initial(self.registry,self)
                plan = controller.plan(operation)
                request = read(Path(plan['root'])/'request.json')
                before = bindings(self,plan,request)
                source = self.source(plan)
                lock = private(source.base/'controller.lock').stat()
                event.update(operation=operation, boot=plan['boot'], source=digest(source.binding), deadline=deadline,
                             source_lock_identity=[lock.st_dev,lock.st_ino])
                with admitted(source.base,deadline,event['admission']):
                    lock = private(source.base/'controller.lock').stat()
                    require([lock.st_dev,lock.st_ino] == event['source_lock_identity'], 'INITIAL_AUTOMATIC_LOCK_CHANGED')
                    require(read(configuration_file) == configuration, 'INITIAL_INPUT_CHANGED')
                    require(bindings(self,plan,request) == before, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
                    if action == 'bindings':
                        self.refresh(plan)
                        result = dict(result='APPLICATION_BINDINGS_PUBLISHED')
                    else:
                        result = self.refresh_feed(operation)
                    require(bindings(self,plan,request) == before, 'INITIAL_OBSERVER_INTERVAL_CHANGED')
                return dict(result,operation=operation)
        finally:
            primary = sys.exception()
            try:
                with bounded(deadline,DEADLINE):
                    print('FC_AUTOMATIC_ADMISSION '+json.dumps(event,sort_keys=True),file=sys.stderr,flush=True)
            except BaseException:
                if primary is None:
                    raise
                primary.add_note('INITIAL_AUTOMATIC_DIAGNOSTIC_INCOMPLETE')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('admit','bindings','feed','observe','audit'))
    parser.add_argument('--registry',type=Path,required=True)
    parser.add_argument('--configuration',type=Path,required=True)
    parser.add_argument('--automatic',action='store_true')
    args = parser.parse_args()
    backend = ApplicationSystem(args.registry)
    configuration = read(args.configuration)
    if args.automatic:
        from scripts.control_ha_initial_admission import process_deadline
        result = backend.automatic(args.action,args.configuration,process_deadline())
    elif args.action == 'admit':
        result = backend.boot_application(configuration)
    else:
        operation = backend.selected_operation(configuration)
        controller = Initial(args.registry,backend)
        plan = controller.plan(operation)
        if args.action == 'bindings':
            backend.refresh(plan)
            result = dict(result='APPLICATION_BINDINGS_PUBLISHED',operation=operation)
        elif args.action == 'feed':
            result = dict(backend.refresh_feed(operation),operation=operation)
        elif args.action == 'audit':
            with backend.source(plan).locked() as source:
                result = source.audit()
        else:
            result = backend.observe(plan,read(Path(plan['root'])/'request.json'))
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
