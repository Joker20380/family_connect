import base64
import copy
import json
import threading

import pytest

from control.capture_docker import request_key, route
from control.capture_docker_network import Bridges
from control.publisher_lifecycle import PublisherAdmission, contract, lifecycle
from control.publisher_resume import Publisher, Unknown
from test_capture_docker_network import specifications
from test_docker_boot import blueprint, SECOND


class Fixture:
    def __init__(self, root):
        self.root, self.row, self.calls, self.ready = root, None, [], True
        self.hold, self.response_loss, self.inspect_error = None, None, None
        networks = specifications()
        self.networks = {value['Name']: dict(copy.deepcopy(value), Id=str(index) * 64, Scope='local')
                         for index, value in enumerate(networks, 1)}
        self.binding = contract(dict(name='publisher', networks=list(self.networks), spec=dict(
            Image='sha256:' + 'a' * 64, Cmd=['sleep', 'infinity'], Env=['SYNTHETIC=1'],
            HostConfig=dict(Binds=[str(root) + ':/data'], CgroupParent='fctest.slice',
                            NetworkMode=networks[0]['Name'], RestartPolicy=dict(Name='no')))),
            'b' * 32, 'boot-synthetic', str(root / 'runtime'))
        journal = root / 'journal'
        journal.mkdir()
        self.policy = PublisherAdmission(self.binding, self, Bridges(networks), journal)

    def get(self, path):
        if path.startswith('/images/'):
            return dict(Config={})
        if path.startswith('/networks/'):
            return copy.deepcopy(self.networks[path.split('/')[2]])
        assert self.row is not None
        return copy.deepcopy(self.row)

    def client(self, crash=lambda point: None, seconds=1):
        return Publisher(self, self, self.binding, lambda row: self.ready, crash=crash, seconds=seconds)

    def finish(self, request):
        path = route(request)
        self.calls.append(path)
        if path == '/containers/create':
            spec = self.binding['spec']
            network = spec['HostConfig']['NetworkMode']
            self.row = dict(Id='c' * 64, Created='created', Name='/publisher', Image=spec['Image'],
                Config={key: copy.deepcopy(value) for key, value in spec.items() if key != 'HostConfig'},
                HostConfig=dict(copy.deepcopy(spec['HostConfig']), RestartPolicy=dict(Name='no', MaximumRetryCount=0)),
                Mounts=[dict(Source=str(self.root), Destination='/data')],
                State=dict(Running=False, Status='created', StartedAt='0001-01-01T00:00:00Z'), RestartCount=0,
                NetworkSettings=dict(Networks={network: dict(NetworkID=self.networks[network]['Id'])}))
            status, value = 201, dict(Id=self.row['Id'])
        elif path.endswith('/connect'):
            network = path.split('/')[2]
            self.row['NetworkSettings']['Networks'][network] = dict(NetworkID=self.networks[network]['Id'])
            status, value = 200, None
        else:
            assert path.endswith('/start')
            self.row['State'] = dict(Running=True, Status='running', StartedAt='started', Pid=123)
            status, value = 204, None
        raw = json.dumps(value).encode() if value is not None else b''
        self.policy.response(dict(request, ResponseStatusCode=status,
                                  ResponseBody=base64.b64encode(raw).decode()), request_key(request))
        return status, raw

    def call(self, method, path, value=None, headers=None):
        if path == '/fc-publisher':
            return 200, json.dumps(self.policy.control(value)).encode()
        if method == 'GET':
            if self.inspect_error:
                return self.inspect_error, b'{}'
            return (200, json.dumps(self.row).encode()) if self.row is not None else (404, b'{}')
        request = dict(RequestMethod=method, RequestURI=path, RequestHeaders=headers or {},
            RequestBody=base64.b64encode(json.dumps(value).encode()).decode() if value is not None else '')
        self.policy.authorize(request, route(request), request_key(request))
        if self.hold == route(request):
            self.held = request
            raise TimeoutError('accepted, executor not completed')
        response = self.finish(request)
        if self.response_loss == route(request):
            self.response_loss = None
            raise TimeoutError('response lost after effect and admission receipt')
        return response


@pytest.fixture
def engine(tmp_path):
    return Fixture(tmp_path)


def test_engine_false_to_null_oom_default_keeps_all_other_checks(engine):
    engine.client().resume(engine.root)
    engine.row['HostConfig']['OomKillDisable'] = False
    engine.policy.created['HostConfig']['OomKillDisable'] = False
    assert engine.client().observe()['lifecycle'] == 'READY'
    engine.row['HostConfig']['OomKillDisable'] = None
    assert engine.client().observe()['lifecycle'] == 'READY'
    engine.row['HostConfig']['OomKillDisable'] = True
    with pytest.raises(ValueError, match='PUBLISHER_IDENTITY_SPEC_CONFLICT'):
        engine.client().observe()


def test_engine_mount_enumeration_order_preserves_exact_mapping_set(engine):
    engine.client().resume(engine.root)
    second = dict(Source='/synthetic/config', Destination='/config', RW=False)
    engine.row['Mounts'].append(second)
    engine.policy.created['Mounts'] = sorted(copy.deepcopy(engine.row['Mounts']), key=lambda mount: json.dumps(mount, sort_keys=True))
    engine.row['Mounts'].reverse()
    assert engine.client().observe()['lifecycle'] == 'READY'
    engine.row['Mounts'][0]['RW'] = True
    with pytest.raises(ValueError, match='PUBLISHER_IDENTITY_SPEC_CONFLICT'):
        engine.client().observe()


@pytest.mark.parametrize('point', ['observed-ABSENT', 'before-create', 'after-create',
    'after-connect-fc-lab-frontend', 'before-start', 'after-start', 'ready-before-complete'])
def test_deterministic_crash_windows_only_missing_transitions(engine, point):
    def crash(current):
        if current == point:
            raise TimeoutError(point)
    with pytest.raises(TimeoutError):
        engine.client(crash).resume(engine.root)
    before = list(engine.calls)
    result = engine.client().resume(engine.root)
    assert result['lifecycle'] == 'READY'
    assert engine.calls == ['/containers/create', '/networks/fc-lab-frontend/connect', '/containers/' + 'c' * 64 + '/start']
    assert engine.calls[:len(before)] == before
    assert engine.client().observe() == result
    assert engine.client().resume(engine.root) == result
    assert len(engine.calls) == 3


@pytest.mark.parametrize('effect', ['/containers/create', '/containers/' + 'c' * 64 + '/start'])
def test_accepted_response_lost_adopts_exact_result(engine, effect):
    engine.response_loss = effect
    with pytest.raises(TimeoutError):
        engine.client().resume(engine.root)
    result = engine.client().resume(engine.root)
    assert result['id'] == 'c' * 64 and engine.calls.count(effect) == 1


def test_late_old_request_completes_after_replacement_fence(engine):
    engine.hold = '/containers/create'
    with pytest.raises(TimeoutError):
        engine.client().resume(engine.root)
    old_epoch = engine.policy.epoch
    def crash(point):
        if point == 'waiting-old-dispatch':
            assert engine.policy.epoch != old_epoch and engine.calls == []
            engine.finish(engine.held)
    result = engine.client(crash).resume(engine.root)
    assert result['lifecycle'] == 'READY' and len(engine.calls) == 3
    with pytest.raises(ValueError, match='PUBLISHER_FENCED'):
        engine.policy.authorize(engine.held, route(engine.held), request_key(engine.held))


def test_unsettled_dispatch_never_retries_even_if_container_absent(engine):
    engine.hold = '/containers/create'
    with pytest.raises(TimeoutError):
        engine.client().resume(engine.root)
    with pytest.raises(ValueError, match='PUBLISHER_CONTINUATION_DEADLINE'):
        engine.client(seconds=.01).resume(engine.root)
    assert not engine.calls and engine.row is None
    assert engine.policy.effects['create']['state'] == 'PENDING'


def test_exact_engine_response_without_status_or_body_requires_effect_readback(engine):
    original = engine.policy.response
    def native_shape(request, identity):
        request.pop('ResponseStatusCode', None)
        request.pop('ResponseBody', None)
        return original(request, identity)
    engine.policy.response = native_shape
    engine.client().resume(engine.root)
    assert all(effect['state'] == 'DONE' and effect['status'] is None and effect['response_boundary_observed']
               for effect in engine.policy.effects.values())


def test_response_boundary_without_effect_is_unknown(engine):
    engine.hold = '/containers/create'
    with pytest.raises(TimeoutError):
        engine.client().resume(engine.root)
    original = engine.get
    def absent(path):
        if path.startswith('/containers/'):
            raise OSError('inspect unavailable')
        return original(path)
    engine.get = absent
    engine.policy.response(engine.held, request_key(engine.held))
    assert engine.policy.effects['create']['state'] == 'UNKNOWN'
    with pytest.raises(Unknown, match='PUBLISHER_DISPATCH_OUTCOME_UNKNOWN'):
        engine.client().resume(engine.root)
    assert not engine.calls


@pytest.mark.parametrize('changed', ['foreign', 'config', 'bind', 'network', 'stopped', 'missing', 'inspect'])
def test_conflicts_and_failed_observations_never_start_or_recreate(engine, changed):
    def crash(point):
        if point == 'after-create':
            raise TimeoutError('created only')
    with pytest.raises(TimeoutError):
        engine.client(crash).resume(engine.root)
    if changed == 'foreign':
        engine.row['Id'] = 'd' * 64
    elif changed == 'config':
        engine.row['Config']['Cmd'] = ['other']
    elif changed == 'bind':
        engine.row['HostConfig']['Binds'] = ['/other:/data']
    elif changed == 'network':
        engine.row['NetworkSettings']['Networks']['fc-lab-backend']['NetworkID'] = 'd' * 64
    elif changed == 'stopped':
        engine.row['State'].update(Status='exited', StartedAt='previously-started')
    elif changed == 'missing':
        engine.row = None
    else:
        engine.inspect_error = 503
    with pytest.raises(ValueError, match='PUBLISHER_'):
        engine.client().resume(engine.root)
    assert engine.calls == ['/containers/create']


def test_foreign_same_name_without_creation_receipt(engine):
    engine.client().resume(engine.root)
    engine.policy.created = None
    before = list(engine.calls)
    with pytest.raises(ValueError, match='PUBLISHER_IDENTITY_SPEC_CONFLICT'):
        engine.client().resume(engine.root)
    assert engine.calls == before


def test_running_not_ready_does_not_restart(engine):
    engine.client().resume(engine.root)
    engine.ready = False
    with pytest.raises(ValueError, match='PUBLISHER_CONTINUATION_DEADLINE'):
        engine.client(seconds=.01).resume(engine.root)
    assert len(engine.calls) == 3


def test_competing_continuation_cannot_dispatch(engine):
    errors = []
    def competitor():
        try:
            engine.client().resume(engine.root)
        except BlockingIOError as error:
            errors.append(type(error).__name__)
    def crash(point):
        if point == 'before-create':
            worker = threading.Thread(target=competitor)
            worker.start()
            worker.join(2)
            assert not worker.is_alive()
    engine.client(crash).resume(engine.root)
    assert errors == ['BlockingIOError'] and len(engine.calls) == 3


def test_known_never_started_is_distinct_from_stopped_after_start(engine):
    def crash(point):
        if point == 'after-connect-fc-lab-frontend':
            raise TimeoutError()
    with pytest.raises(TimeoutError):
        engine.client(crash).resume(engine.root)
    assert lifecycle(engine.row, engine.binding, engine.policy.created, engine.policy.network_ids) == 'CREATED_NEVER_STARTED'
    engine.row['State'].update(StartedAt='previously-started', Status='exited')
    assert lifecycle(engine.row, engine.binding, engine.policy.created, engine.policy.network_ids) == 'STOPPED_AFTER_START'


def test_application_publisher_only_resume_keeps_four_receipts(blueprint, tmp_path, monkeypatch, engine):
    import sys
    from control import application_boot, docker_boot, docker_cold, publisher_resume
    value = json.loads((blueprint / 'blueprint.json').read_bytes())
    value['bridges'] = specifications()
    value['publisher'] = {key: copy.deepcopy(engine.binding[key]) for key in ('name', 'spec', 'networks')}
    value['publisher']['spec'].pop('Labels')
    (blueprint / 'blueprint.json').write_text(json.dumps(value))
    operation = docker_boot.prepare(blueprint)
    binding = json.loads((operation / 'plan.json').read_text())['publisher']
    monkeypatch.setattr(application_boot, 'boot', lambda: SECOND)
    monkeypatch.setattr(publisher_resume, 'boot', lambda: SECOND)
    driver = tmp_path / 'driver'
    driver.write_text('pinned')
    manifest = tmp_path / 'application.json'
    manifest.write_text(json.dumps(dict(schema=1, runtime=str(blueprint), persistent=[],
        driver=[sys.executable, str(driver)], timeouts={phase: 1 for phase in application_boot.PHASES},
        sources={sys.executable: docker_cold.digest(sys.executable), str(driver): docker_cold.digest(driver)})))
    effects, states = [], {}
    interrupted = False
    def callback(arguments, seconds):
        nonlocal interrupted
        action, phase = arguments[-3:-1]
        if phase == 'publisher' and action == 'resume' and not interrupted:
            interrupted = True
            raise TimeoutError('durable intent, no first dispatch')
        if action in ('apply', 'resume'):
            assert (action == 'resume') == (phase == 'publisher')
            effects.append(phase)
            states[phase] = dict(phase=phase, boot=SECOND, capture_lease=None, lifecycle='READY',
                publisher_binding=binding['binding'], collector_cycles=True, whole_application_accepted=True)
        return states.get(phase)
    with pytest.raises(TimeoutError):
        application_boot.run(blueprint, manifest, call=callback)
    prior = {path.name: path.read_bytes() for path in operation.glob('application-*-complete.json')}
    assert len(prior) == 4
    result = application_boot.run(blueprint, manifest, call=callback)
    assert effects == list(application_boot.PHASES)
    assert all((operation / name).read_bytes() == raw for name, raw in prior.items())
    assert application_boot.run(blueprint, manifest, call=callback) == result
    assert effects == list(application_boot.PHASES)
