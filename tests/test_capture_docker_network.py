import copy

import pytest

from control.capture_docker_network import Bridges
from test_capture_docker import admission, request
from test_capture_docker_domain import policy


def specifications():
    return [dict(Name='fc-lab-' + name, Driver='bridge', Internal=internal, Attachable=False, Ingress=False,
        EnableIPv6=False, IPAM=dict(Driver='default', Options={}, Config=[dict(Subnet=subnet, Gateway=gateway)]),
        Options={}, Labels={'qualification': 'synthetic'}) for name, internal, subnet, gateway in
        [('backend', True, '172.30.0.0/16', '172.30.0.1'), ('frontend', False, '172.31.0.0/16', '172.31.0.1')]]


@pytest.fixture
def bridges(admission):
    values = specifications()
    admission.bridges = Bridges(values)
    engine = admission.scope.engine
    original = engine.get
    def get(route):
        if route == '/networks/fc-lab-frontend':
            return dict(copy.deepcopy(values[1]), Id='a' * 64, Scope='local', Containers={})
        return original(route)
    engine.get = get
    return admission, values


def test_network_mutations_stay_unsupported_without_explicit_pair(admission):
    assert not admission.request(request('/networks/create', dict(Name='arbitrary')))['Allow']


def test_exact_create_is_tracked_until_response_and_refused_during_close(bridges):
    policy, values = bridges
    call = request('/networks/create', values[0])
    assert policy.request(call)['Allow']
    assert policy.control('CLOSE')['pending'] == 1
    assert not policy.request(call)['Allow']
    policy.response(call)
    assert policy.control('CHECK')['pending'] == 0
    policy.control('RELEASE')
    assert policy.request(call)['Allow']


def test_exact_fc_connection_tracked_but_foreign_container_refused(bridges):
    policy, unused = bridges
    body = dict(Container='protected', EndpointConfig={'Aliases': ['console']})
    call = request('/networks/fc-lab-frontend/connect', body)
    assert policy.request(call)['Allow']
    assert policy.control('CLOSE')['pending'] == 1
    policy.response(call)
    assert policy.control('CHECK')['pending'] == 0
    assert not policy.request(call)['Allow']
    policy.control('RELEASE')
    assert not policy.request(request('/networks/fc-lab-frontend/connect',
        dict(body, Container='neighbor')))['Allow']


@pytest.mark.parametrize('route,method', [('/networks/prune', 'POST'), ('/networks/fc-lab-frontend', 'DELETE'),
    ('/networks/fc-lab-frontend/disconnect', 'POST'), ('/networks/foreign/connect', 'POST')])
def test_unneeded_network_mutations_refused(bridges, route, method):
    policy, unused = bridges
    assert not policy.request(request(route, dict(Container='protected', EndpointConfig={}), method))['Allow']


@pytest.mark.parametrize('field,value', [('Name', 'foreign'), ('Driver', 'overlay'), ('Internal', False),
    ('Ingress', True), ('Options', {'com.docker.network.bridge.name': 'host-bridge'})])
def test_unpinned_create_refused(bridges, field, value):
    policy, values = bridges
    body = dict(values[0], **{field: value})
    assert not policy.request(request('/networks/create', body))['Allow']


def test_changed_network_configuration_refused(bridges):
    policy, values = bridges
    values[1]['IPAM']['Config'][0]['Subnet'] = '10.0.0.0/8'
    assert not policy.request(request('/networks/fc-lab-frontend/connect',
        dict(Container='protected', EndpointConfig={})))['Allow']


def test_unknown_endpoint_privilege_refused(bridges):
    policy, unused = bridges
    assert not policy.request(request('/networks/fc-lab-frontend/connect',
        dict(Container='protected', EndpointConfig={'DriverOpts': {'arbitrary': 'value'}})))['Allow']


@pytest.mark.parametrize('changed', [False, True])
def test_connect_also_requires_fc_parent_and_restart_contract(policy, changed):
    values = specifications()
    policy.bridges = Bridges(values)
    original = policy.scope.engine.get
    def get(route):
        if route.startswith('/networks/'):
            return dict(copy.deepcopy(values[1]), Id='a' * 64, Scope='local', Containers={})
        return original(route)
    policy.scope.engine.get = get
    if changed:
        policy.scope.engine.host['RestartPolicy']['Name'] = 'always'
    call = request('/networks/fc-lab-frontend/connect', dict(Container='protected', EndpointConfig={}))
    assert policy.request(call)['Allow'] is not changed
