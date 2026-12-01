"""Existing-input application phases with typed initial history; no fixture initialization."""
import argparse
from copy import deepcopy
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from control.application_installed_api import API
from control.capture_docker_network import Bridges
from control.capture_native import require
from control.docker_cold import boot, digest, publish
from control.publisher_cycle import CycleReader
from control.publisher_deadline import APPLICATION_SECONDS, bounded, remaining
from control.publisher_lifecycle import created_spec
from control.publisher_resume import Publisher
from control.application_timers import TimerObservation, state, timer_unit
from scripts.control_ha_initial import Initial, read
from scripts.control_ha_initial_application import ApplicationSystem, collector_unit
from scripts.control_ha_initial_observer import ProjectionObservation
from scripts.control_ha_initial_inputs import node, raw


def execute(arguments, *, seconds=10, data=None):
    result = subprocess.run(arguments,input=data,capture_output=True,timeout=seconds)
    require(result.returncode == 0,'APPLICATION_COMMAND_EXIT_'+str(result.returncode))
    require(len(result.stdout) <= 1024**2,'APPLICATION_COMMAND_OUTPUT')
    return result.stdout


def application_spec(row, binding, image):
    selected = deepcopy(binding)
    networking = selected['spec'].pop('NetworkingConfig',None)
    created_spec(row,selected,image)
    if networking is None:
        return
    require(set(networking) == {'EndpointsConfig'} and
            set(networking['EndpointsConfig']) <= set(binding['networks']), 'APPLICATION_ENDPOINT_SPEC')
    for name, expected in networking['EndpointsConfig'].items():
        require(set(expected) == {'Aliases'} and type(expected['Aliases']) is list and
                all(type(alias) is str and alias for alias in expected['Aliases']) and
                len(set(expected['Aliases'])) == len(expected['Aliases']), 'APPLICATION_ENDPOINT_SPEC')
        actual = row['NetworkSettings']['Networks'].get(name)
        require(actual is not None and actual.get('Aliases') == expected['Aliases'], 'APPLICATION_ENDPOINT_ALIASES')


def notification_acceptance(progress):
    require(type(progress) is dict and set(progress) == {'minimum_position','jobs'} and
            type(progress['minimum_position']) is int and progress['minimum_position'] >= 0 and
            type(progress['jobs']) is int and 0 <= progress['jobs'] <= 10000,
            'APPLICATION_NOTIFICATION_ACCEPTANCE_CONTRACT')


def load(path):
    contract = read(path)
    require(set(contract)-{'support_backend'} == {'schema','runtime','socket','docker','images_archive','archive_sha256',
        'images','bridges','containers','support_registry','support_configuration','acceptance','collector_units'} and
        contract['schema'] == 'fc-installed-application-v1','APPLICATION_CONTRACT')
    require(set(contract['containers']) == {'postgres','console','publisher'} and len(contract['images']) == 3,
            'APPLICATION_EXACT_COMPONENT_SET')
    Bridges(contract['bridges'])
    require(contract['containers']['console']['spec']['HostConfig']['PortBindings'] ==
            {'8000/tcp':[{'HostIp':'127.0.0.1','HostPort':'8765'}]},'APPLICATION_LOOPBACK_CONTRACT')
    for name,member in contract['containers'].items():
        host = member['spec']['HostConfig']
        require(member['spec']['Image'] in contract['images'] and
                host['RestartPolicy'] == {'Name':'no'} and host['CgroupParent'] == 'fccold.slice','APPLICATION_PARENT_RESTART')
        require(not host.get('Privileged',False) and not host.get('CapAdd') and not host.get('PidMode') and
                host.get('IpcMode','private') in ('private','') and not host.get('Devices') and
                host['NetworkMode'] in {network['Name'] for network in contract['bridges']},'APPLICATION_HOST_SCOPE')
        require(not any(key.startswith('fc.application.') for key in member['spec'].get('Labels',{})),
                'APPLICATION_RESERVED_LABELS')
    require(len(contract['collector_units']) == 2 and len(set(contract['collector_units'])) == 2,
            'APPLICATION_COLLECTOR_SET')
    require(contract.get('support_backend', 'initial') in ('initial', 'legacy-resume'), 'APPLICATION_SUPPORT_BACKEND')
    if contract.get('support_backend', 'initial') == 'initial':
        notification_acceptance(contract['acceptance'].get('notification_progress'))
    else:
        progress = contract['acceptance'].get('notification_progress')
        require(type(progress) is dict and set(progress) == {'contract', 'minimum_position'} and
                progress['contract'] == 'fc-legacy-source-witnessed-v1' and
                type(progress['minimum_position']) is int and progress['minimum_position'] >= 0,
                'APPLICATION_LEGACY_NOTIFICATION_CONTRACT')
    return contract


class Driver:
    def __init__(self, contract, operation, *, deadline=None):
        self.deadline = deadline
        self.contract = contract
        self.operation = Path(operation)
        self.plan = read(self.operation/'plan.json')
        require(self.plan['socket'] == contract['socket'] and self.plan['publisher']['spec']['Image'] in contract['images'],
                'APPLICATION_RUNTIME_BINDING')
        self.api = API(contract['socket'],deadline=deadline)
        self.host = [contract['docker'],'--host=unix://'+contract['socket']]
        self.legacy = contract.get('support_backend', 'initial') == 'legacy-resume'
        if self.legacy:
            from control.application_legacy import Legacy
            self.backend = Legacy(contract['support_configuration'], operation)
            require(str(self.backend.registry) == contract['support_registry'], 'APPLICATION_LEGACY_REGISTRY')
        else:
            self.backend = ApplicationSystem(contract['support_registry'])
        self.support = read(contract['support_configuration'])

    def container(self, role, *, apply=False):
        entry = deepcopy(self.contract['containers'][role])
        entry['spec'].setdefault('Labels',{}).update({'fc.application.operation':self.plan['operation'],
                                                     'fc.application.boot':boot(),'fc.application.role':role})
        status,value = self.api.call('GET','/containers/'+entry['name']+'/json')
        if status == 404:
            if not apply:
                return None
            identifier = self.api.json('POST','/containers/create?name='+entry['name'],entry['spec'],201)['Id']
            row = self.api.get('/containers/'+identifier+'/json')
        else:
            require(status == 200,'APPLICATION_CONTAINER_INSPECT')
            row = json.loads(value)
        application_spec(row,entry,self.api.get('/images/'+entry['spec']['Image']+'/json'))
        require(row['RestartCount'] == 0,'APPLICATION_CONTAINER_RESTARTED')
        actual = row['NetworkSettings']['Networks']
        require(set(actual) <= set(entry['networks']),'APPLICATION_CONTAINER_NETWORKS')
        self.network_identity(row)
        if not row['State']['Running']:
            require(row['State']['Status'] == 'created' and row['State']['StartedAt'] == '0001-01-01T00:00:00Z',
                    'APPLICATION_CONTAINER_STOPPED_AFTER_START')
            if not apply:
                return None
            for network in set(entry['networks'])-set(actual):
                Bridges(self.contract['bridges']).inspect(self.api,network)
                self.api.json('POST','/networks/'+network+'/connect',{'Container':row['Id'],'EndpointConfig':{}},200)
            row = self.api.get('/containers/'+row['Id']+'/json')
            application_spec(row,entry,self.api.get('/images/'+entry['spec']['Image']+'/json'))
            require(set(row['NetworkSettings']['Networks']) == set(entry['networks']), 'APPLICATION_CONTAINER_NETWORKS')
            self.network_identity(row)
            self.api.json('POST','/containers/'+row['Id']+'/start',expected=204)
            row = self.api.get('/containers/'+row['Id']+'/json')
            application_spec(row,entry,self.api.get('/images/'+entry['spec']['Image']+'/json'))
        require(row['State']['Running'] and not row['State'].get('Restarting') and not row['State'].get('Paused'),
                'APPLICATION_CONTAINER_NOT_RUNNING')
        require(set(row['NetworkSettings']['Networks']) == set(entry['networks']), 'APPLICATION_CONTAINER_NETWORKS')
        self.network_identity(row)
        require(Path('/proc',str(row['State']['Pid']),'cgroup').read_text().strip() ==
                '0::/fccold.slice/docker-'+row['Id']+'.scope','APPLICATION_CONTAINER_CGROUP')
        return dict(id=row['Id'],image=row['Image'],specification=hashlib.sha256(json.dumps(entry['spec'],sort_keys=True).encode()).hexdigest())

    def network_identity(self, row):
        state = row['State']
        created = (not state['Running'] and state['Status'] == 'created' and
                   state['StartedAt'] == '0001-01-01T00:00:00Z' and row['RestartCount'] == 0)
        for name, endpoint in row['NetworkSettings']['Networks'].items():
            identity = Bridges(self.contract['bridges']).inspect(self.api,name)['Id']
            require(endpoint['NetworkID'] == identity or created and endpoint['NetworkID'] == '',
                    'APPLICATION_NETWORK_IDENTITY')

    def postgres(self, *, deadline=None):
        proof = self.contract['acceptance']['postgres']
        require(set(proof) == {'database','user','port','query','result_sha256'} and
                proof['query'].lstrip().upper().startswith('SELECT ') and ';' not in proof['query'] and
                len(proof['query']) <= 4096,'APPLICATION_PG_READBACK_CONTRACT')
        result = execute([*self.host,'exec','-i',self.contract['containers']['postgres']['name'],
                          'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U',proof['user'],'-d',proof['database'],
                          '-p',str(proof['port'])],data=('BEGIN READ ONLY;\n'+proof['query']+';\nROLLBACK;\n').encode(),
                         seconds=remaining(deadline,10) if deadline else 10)
        require(hashlib.sha256(result).hexdigest() == proof['result_sha256'],'APPLICATION_PG_EXISTING_DATA')

    def support_observe(self, *, observer=None, stage='support'):
        if self.legacy:
            return self.backend.observe()
        controller = Initial(self.backend.registry,self.backend)
        try:
            operation = self.backend.selected_operation(self.support)
        except ValueError as error:
            if str(error) == 'APPLICATION_SELECTED_OPERATION' and not controller.active():
                return None
            if str(error) == 'APPLICATION_BOOT_CHANGED':
                return None
            raise
        plan = controller.plan(operation)
        if not (Path(plan['root'])/'complete.json').exists():
            return None
        options = dict(observer=observer, stage=stage) if observer is not None else {}
        request = read(Path(plan['root'])/'request.json')
        result = self.backend.observe(plan,request, **options)
        if observer is not None:
            require(controller.plan(operation) == plan and read(Path(plan['root'])/'request.json') == request,
                    'INITIAL_OBSERVER_HISTORY_CHANGED')
            require(self.backend.selected_operation(self.support) == operation, 'APPLICATION_SELECTED_OPERATION')
            observer.remaining()
        return result

    def pages(self, *, deadline=None):
        contract = self.contract['acceptance']['console']
        require(set(contract) == {'username','password_reference','pages'} and
                contract['pages'] == ['/','/subscriptions/','/inventory/','/observability/'], 'APPLICATION_PAGE_CONTRACT')
        node(contract['password_reference'],0)
        password = raw(contract['password_reference'],4096).decode().rstrip('\n')
        cookies = http.cookiejar.CookieJar()
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(cookies))
        origin = 'http://127.0.0.1:8765'
        timeout = lambda: remaining(deadline,5) if deadline else 5
        with client.open(origin+'/admin/login/?next=/',timeout=timeout()) as response:
            require(response.status == 200,'APPLICATION_LOGIN_PAGE')
        token = next(cookie.value for cookie in cookies if cookie.name == 'csrftoken')
        form = urllib.parse.urlencode(dict(username=contract['username'],password=password,csrfmiddlewaretoken=token,next='/')).encode()
        with client.open(urllib.request.Request(origin+'/admin/login/?next=/',data=form,
                         headers={'Referer':origin+'/admin/login/'}),timeout=timeout()) as response:
            require(response.status == 200 and '/login' not in response.url,'APPLICATION_AUTHENTICATION')
        for page in contract['pages']:
            with client.open(origin+page,timeout=timeout()) as response:
                require(response.status == 200 and '/login' not in response.url and response.read(200000),
                        'APPLICATION_EXISTING_PAGE')

    def phase(self, action, name):
        common = dict(phase=name,boot=boot(),capture_lease=None)
        if name == 'publisher':
            publisher = Publisher(self.api,API(self.plan['plugin_socket']),self.plan['publisher'],
                                  CycleReader(self.api,self.plan['publisher'],self.operation))
            if action == 'resume':
                return publisher.resume(self.operation)
            require(action == 'observe','APPLICATION_PUBLISHER_UNGUARDED_APPLY')
            return publisher.observe()
        if name == 'images':
            require(digest(self.contract['images_archive']) == self.contract['archive_sha256'],'APPLICATION_IMAGE_ARCHIVE')
            if action == 'apply':
                execute([*self.host,'load','-i',self.contract['images_archive']],seconds=120)
            for image in self.contract['images']:
                status,raw_image = self.api.call('GET','/images/'+image+'/json')
                if status == 404:
                    return None
                require(status == 200 and json.loads(raw_image)['Id'] == image,'APPLICATION_IMPORTED_IMAGE')
            networks = {}
            for network in self.contract['bridges']:
                status,_ = self.api.call('GET','/networks/'+network['Name'])
                if status == 404:
                    if action == 'observe':
                        return None
                    self.api.json('POST','/networks/create',network,201)
                networks[network['Name']] = Bridges(self.contract['bridges']).inspect(self.api,network['Name'])['Id']
            return dict(**common,images=self.contract['images'],networks=networks)
        if name in ('postgres','console'):
            observed = self.container(name,apply=action == 'apply')
            if observed is None:
                return None
            until = min(time.monotonic()+45, self.deadline or float('inf'))
            while True:
                if name == 'postgres':
                    proof = self.contract['acceptance']['postgres']
                    ready = subprocess.run([*self.host,'exec',self.contract['containers'][name]['name'],
                        'pg_isready','-q','-U',proof['user'],'-p',str(proof['port'])],
                        capture_output=True,timeout=remaining(until,5)).returncode == 0
                else:
                    try:
                        with urllib.request.urlopen('http://127.0.0.1:8765/health/',timeout=remaining(until,2)) as response:
                            ready = response.status == 200
                    except OSError:
                        ready = False
                if ready:
                    break
                require(time.monotonic() < until,'APPLICATION_CONTAINER_READINESS')
                time.sleep(.2)
            self.postgres(deadline=self.deadline) if name == 'postgres' else self.pages(deadline=self.deadline)
            return dict(**common,**observed)
        if name == 'support':
            if action == 'apply':
                self.backend.boot_application(self.support)
            observed = self.support_observe()
            return dict(**common,readback=observed) if observed is not None else None
        if name == 'normal':
            return self.normal(action,common)
        raise ValueError('APPLICATION_UNKNOWN_PHASE')

    def timer_observer(self, deadline):
        if self.legacy:
            return TimerObservation(deadline, self.backend.collector_sources(self.contract['collector_units']),
                                    expected_boot=boot())
        sources = {}
        for index, action in enumerate(('bindings', 'feed')):
            name = self.contract['collector_units'][index]
            service = collector_unit(self.support, self.contract['support_registry'],
                                     self.contract['support_configuration'], action)
            for suffix, text in (('.service', service), ('.timer', timer_unit(index))):
                sources['/etc/systemd/system/'+name+suffix] = hashlib.sha256(text.encode()).hexdigest()
        return TimerObservation(deadline, sources, expected_boot=boot())

    def observe_collectors(self, observer, *, stage):
        proof = read(self.operation/'installed-automatic-cycles.json')
        units = self.contract['collector_units']
        require(proof['boot'] == boot() and set(proof['invocations']) == set(units) and
                set(proof['previous']) == set(units) and set(proof['timers']) == set(units),
                'APPLICATION_AUTOMATIC_PROOF_BINDING')
        for unit in units:
            service, timer = proof['invocations'][unit], proof['timers'][unit]
            require(service['Result'] == 'success' and service['ExecMainCode'] == '1' and
                    service['ExecMainStatus'] == '0' and service['InvocationID'] and
                    service['ActiveState'] == 'inactive' and service['SubState'] == 'dead' and
                    int(service['ExecMainExitTimestampMonotonic']) >= int(service['ExecMainStartTimestampMonotonic']) >
                    int(proof['previous'][unit]) and
                    int(proof['previous'][unit]) < int(timer['LastTriggerUSecMonotonic']) <=
                    int(service['ExecMainStartTimestampMonotonic']) and timer['Unit'] == unit+'.service',
                    'APPLICATION_AUTOMATIC_PROOF')
        return observer.observe(units, proof['previous'], stage=stage)

    def normal(self, action, common):
        deadline = min(time.monotonic()+170, self.deadline or float('inf'))
        self.deadline = deadline
        projection = ProjectionObservation(deadline)
        error = None
        try:
            with bounded(deadline, 'APPLICATION_NORMAL_DEADLINE'):
                with self.timer_observer(deadline).recorded(self.operation) as observer:
                    return self._normal(action, common, deadline, observer, projection)
        except BaseException as caught:
            error = caught
            raise
        finally:
            try:
                with bounded(deadline, 'APPLICATION_NORMAL_DEADLINE'):
                    projection.persist(self.operation)
            except BaseException:
                if error is None:
                    raise
                error.add_note('APPLICATION_NORMAL_PROJECTION_EXPORT_FAILED '+json.dumps(projection.events))

    def _normal(self, action, common, deadline, observer, projection):
        evidence = self.operation/'installed-automatic-cycles.json'
        units = self.contract['collector_units']
        if action == 'apply':
            previous = {unit:state(unit+'.service', deadline=deadline)['ExecMainStartTimestampMonotonic'] for unit in units}
            for unit in units:
                execute(['systemctl','enable','--now',unit+'.timer'], seconds=remaining(deadline,10))
            progress_deadline = min(deadline, time.monotonic()+150)
            def progress_ready():
                if self.legacy:
                    try:
                        result = self.backend.notification_readback(automatic=True)
                    except ValueError as error:
                        if str(error) not in ('LEGACY_NOTIFICATION_SOURCE_NOT_APPLIED', 'LEGACY_NOTIFICATION_JOB_SET',
                                             'LEGACY_STORE_OBSERVATION_RACE', 'LEGACY_CURRENT_AUTOMATIC_SOURCE_REQUIRED'):
                            raise
                        return False
                    return result['cursor']['position'] >= self.contract['acceptance']['notification_progress']['minimum_position']
                current = self.backend.store(self.support,quiescent=False)['notifications']
                progress = self.contract['acceptance']['notification_progress']
                cursor = current.get('subscription-cursor',{})
                jobs = [value for name,value in current.items() if name.startswith('subscription-job:')]
                return cursor.get('position',-1) >= progress['minimum_position'] and len(jobs) == progress['jobs']
            with bounded(progress_deadline,'APPLICATION_AUTOMATIC_PROGRESS_DEADLINE'):
                with self.timer_observer(progress_deadline).recorded(self.operation) as progress_observer:
                    observed = progress_observer.observe(units, previous, stage='normal.progress', progress=progress_ready)
                    publish(evidence,dict(previous=previous,invocations={name:value['service'] for name,value in observed.items()},
                        timers={name:value['timer'] for name,value in observed.items()},boot=boot()))
        if not evidence.exists():
            return None
        self.observe_collectors(observer, stage='normal.timers')
        if self.legacy:
            self.backend.notification_readback(automatic=True)
        for role in ('postgres','console','support'):
            observed = (self.support_observe(observer=projection, stage='normal.support') if role == 'support'
                        else self.phase('observe',role))
            require(observed is not None,'APPLICATION_DEPENDENCY_NOT_READY')
        observer.check()
        return dict(**common,collector_cycles=True,whole_application_accepted=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract',type=Path,required=True)
    parser.add_argument('action',choices=('apply','observe','resume'))
    parser.add_argument('phase')
    parser.add_argument('operation',type=Path)
    args = parser.parse_args()
    require(os.geteuid() == 0,'APPLICATION_ROOT_REQUIRED')
    deadline = None
    if args.phase == 'normal':
        deadline = min(time.monotonic()+170, float(os.environ.get('FC_APPLICATION_CALLBACK_DEADLINE', 'inf')))
    if deadline is None:
        print(json.dumps(Driver(load(args.contract),args.operation).phase(args.action,args.phase)))
    else:
        with bounded(deadline, 'APPLICATION_CALLBACK_DEADLINE'):
            print(json.dumps(Driver(load(args.contract),args.operation,deadline=deadline).phase(args.action,args.phase)))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        from control.application_diagnostics import emit
        emit(error)
        raise
