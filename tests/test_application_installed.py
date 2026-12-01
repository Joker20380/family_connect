from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from control.application_installed import Driver


@pytest.mark.parametrize('value',[None,{'minimum_position':1,'job_count':1},
                                {'minimum_position':-1,'jobs':1},{'minimum_position':True,'jobs':1},
                                {'minimum_position':1,'jobs':10001}])
def test_notification_acceptance_contract_refuses_before_install(value):
    from control.application_installed import notification_acceptance
    with pytest.raises(ValueError,match='APPLICATION_NOTIFICATION_ACCEPTANCE_CONTRACT'):
        notification_acceptance(value)


def test_notification_acceptance_contract_has_explicit_jobs():
    from control.application_installed import notification_acceptance
    notification_acceptance({'minimum_position':1,'jobs':1})


class Engine:
    def __init__(self, row):
        self.row = row
        self.effects = []

    def call(self, method, route):
        return 200,json.dumps(self.row).encode()

    def get(self, route):
        if route.startswith('/images/'):
            return {'Config':{}}
        if route.startswith('/networks/'):
            return dict(Name='fc-network',Id='a'*64,Scope='local',Driver='bridge',Internal=False,Attachable=False,
                        Ingress=False,EnableIPv6=False,IPAM={'Driver':'default','Config':[{'Subnet':'10.7.0.0/24'}]},
                        Options={},Labels={})
        return self.row

    def json(self, method, route, *args, **kwargs):
        self.effects.append((method,route))


@pytest.fixture
def prepared(monkeypatch):
    monkeypatch.setattr('control.application_installed.boot',lambda:'current-boot')
    labels = {'fc.application.operation':'a'*32,'fc.application.boot':'current-boot','fc.application.role':'postgres'}
    spec = dict(Image='sha256:'+'b'*64,Cmd=['postgres'],HostConfig=dict(NetworkMode='fc-network',
                Binds=['/persistent/pg:/data'],CgroupParent='fccold.slice',RestartPolicy={'Name':'no'}))
    row = dict(Id='c'*64,Name='/postgres',Image=spec['Image'],RestartCount=0,
               HostConfig=deepcopy(spec['HostConfig']),Config=dict(Image=spec['Image'],Cmd=spec['Cmd'],Labels=labels),
               NetworkSettings={'Networks':{'fc-network':{'NetworkID':'a'*64}}},
               State=dict(Running=False,Status='created',StartedAt='0001-01-01T00:00:00Z'))
    row['HostConfig']['RestartPolicy']['MaximumRetryCount'] = 0
    driver = object.__new__(Driver)
    driver.legacy = False
    driver.plan = {'operation':'a'*32}
    driver.api = Engine(row)
    network = driver.api.get('/networks/fc-network')
    del network['Id'],network['Scope']
    driver.contract = dict(containers={'postgres':dict(name='postgres',spec=spec,networks=['fc-network'])},bridges=[network])
    monkeypatch.setattr('control.application_installed.Bridges',lambda networks:SimpleNamespace(inspect=lambda api,name:network|{'Id':'a'*64}))
    return driver,row


@pytest.mark.parametrize('field',['labels','image','command','bind','restart','exited'])
def test_existing_object_is_checked_before_any_start(prepared,field):
    driver,row = prepared
    if field == 'labels':
        row['Config']['Labels']['fc.application.operation'] = 'foreign'
    elif field == 'image':
        row['Image'] = 'foreign'
    elif field == 'command':
        row['Config']['Cmd'] = ['foreign']
    elif field == 'bind':
        row['HostConfig']['Binds'] = ['/foreign:/data']
    elif field == 'restart':
        row['RestartCount'] = 1
    else:
        row['State'].update(Status='exited',StartedAt='2026-11-30T00:00:00Z')
    with pytest.raises((AssertionError,ValueError)):
        driver.container('postgres',apply=True)
    assert driver.api.effects == []


def test_readonly_observation_does_not_start_never_started_container(prepared):
    driver,row = prepared
    assert driver.container('postgres') is None
    assert driver.api.effects == []


@pytest.mark.parametrize('fault',[None,'missing','changed','extra-spec','network'])
def test_create_endpoint_aliases_are_checked_outside_config_before_start(prepared,fault):
    driver,row = prepared
    entry = driver.contract['containers']['postgres']
    endpoint = {'Aliases':['postgres']}
    entry['spec']['NetworkingConfig'] = {'EndpointsConfig':{'fc-network':endpoint}}
    row['NetworkSettings']['Networks']['fc-network']['Aliases'] = ['postgres']
    if fault == 'missing':
        del row['NetworkSettings']['Networks']['fc-network']['Aliases']
    elif fault == 'changed':
        row['NetworkSettings']['Networks']['fc-network']['Aliases'] = ['foreign']
    elif fault == 'extra-spec':
        endpoint['IPAMConfig'] = {'IPv4Address':'10.7.0.22'}
    elif fault == 'network':
        entry['spec']['NetworkingConfig']['EndpointsConfig']['foreign'] = endpoint
    if fault:
        with pytest.raises(ValueError,match='APPLICATION_ENDPOINT_'):
            driver.container('postgres',apply=True)
    else:
        assert driver.container('postgres') is None
    assert driver.api.effects == []


@pytest.mark.parametrize('state',['created','running','exited','wrong-network'])
def test_unassigned_network_identity_only_for_never_started_object(prepared,state):
    driver,row = prepared
    row['NetworkSettings']['Networks']['fc-network']['NetworkID'] = ''
    if state == 'running':
        row['State'].update(Running=True,Status='running',StartedAt='2026-11-30T00:00:00Z')
    elif state == 'exited':
        row['State'].update(Status='exited',StartedAt='2026-11-30T00:00:00Z')
    elif state == 'wrong-network':
        row['NetworkSettings']['Networks']['fc-network']['NetworkID'] = 'foreign'
    if state == 'created':
        assert driver.container('postgres') is None
    else:
        with pytest.raises(ValueError,match='APPLICATION_NETWORK_IDENTITY'):
            driver.container('postgres',apply=True)
    assert driver.api.effects == []
