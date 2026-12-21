import time

import pytest

from scripts import server_relay_staging_v1 as staging
from scripts import server_relay_staging_step_v1 as step
from scripts import server_relay_lifecycle_v1 as lifecycle


def plan():
    operation = 'server-relay-staging-source-test'
    return dict(schema='fc-server-relay-staging-v1',operation=operation,window=dict(start=100,end=700),
        hosts={role:dict(address=address,hostname='fixture',boot_id='00000000-0000-0000-0000-000000000001',host_pins_sha256='a'*64)
               for role,address in [('RU','192.0.2.1'),('NL1','192.0.2.2'),('NL2','192.0.2.3')]},
        resources=dict(root='/var/lib/fc-server-relay/'+operation,relay_user='fc-relay-stage-src',relay_uid=61020,relay_gid=61020,
            ru_user='fc-relay-stage-ru',ru_uid=61021,ru_gid=61021,ports=dict(NL1=46212,NL2=46196),
            sshd_dropin='/etc/ssh/sshd_config.d/90-'+operation+'.conf',unit='fc-'+operation+'.service',nft_table='fc_relay_staging_test'),
        sources={'/opt/review/'+name:'b'*64 for name in ['server_relay_service.py','server_relay_lifecycle_v1.py',
                   'server_relay_staging_v1.py','server_relay_staging_step_v1.py']},
        preimages={role:dict(protected_files=[]) for role in ('RU','NL1','NL2')},
        consumer_preimages={name:dict(unit='fc-'+name+'.service',definition_sha256='c'*64) for name in ('renewal','directory','load','http')},
        runtime_roles={'RU-renewal':'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575',
            **{role:'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc' for role in ('RU-directory','NL1','NL2')},
            'serializer':'9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'},
        admin_policy={role:'d'*64 for role in ('RU','NL1','NL2')},
        public_key_binding='GENERATE_ON_NL1_THEN_AUTHENTICATED_READBACK_NO_PRIVATE_EXPORT')


def test_staging_plan_is_not_production_authorization_or_consumer_switch():
    result = staging.render(plan())
    assert result['unchanged_consumers'] and not result['production_authorization']
    assert result['commands']['generate_key_on_NL1'][0] == 'ssh-keygen'
    assert 'public' in ' '.join(result['deferred_bindings'])
    assert 'meta skuid 61020' in result['egress_nft']
    assert '192.0.2.1, 192.0.2.2, 192.0.2.3' in result['egress_nft']
    assert 'restart' not in [word for command in result['commands'].values() for word in command]


@pytest.mark.parametrize('path,value', [
    (('schema',),'other'), (('window','end'),3701), (('window','start'),701),
    (('resources','root'),'/var/lib/unrelated'), (('resources','relay_uid'),0),
    (('resources','ru_user'),'root'), (('resources','nft_table'),'table;drop'),
    (('resources','ports','NL2'),46212), (('hosts','NL1','address'),'localhost'),
    (('hosts','RU','host_pins_sha256'),'unknown'), (('runtime_roles','NL2'),'e286fc42'),
    (('public_key_binding',),'COPY_PRIVATE_FROM_LAPTOP')])
def test_reject_foreign_scope_before_rendering_commands(path,value):
    value_plan = plan()
    target = value_plan
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        staging.render(value_plan)


def test_deadline_is_not_extended_by_local_processing(monkeypatch):
    token = step.DEADLINE.set(10)
    monkeypatch.setattr(time,'time',lambda:10)
    try:
        with pytest.raises(ValueError,match='ADMISSION_EXPIRED'):
            step.run(['/bin/true'])
    finally:
        step.DEADLINE.reset(token)


def test_lifecycle_rejects_production_admission_without_effects():
    admission = {name:None for name in ('scope','operation','issued_at','expires_at','unit','expected','config',
                 'grant','public_key','source_address','unit_file','unit_dropins')}
    admission['scope'] = 'PRODUCTION'
    with pytest.raises(ValueError,match='PRODUCTION_NOT_ADMITTED'):
        lifecycle.recover('fc-test.service',admission,'/unused')


def test_alert_cannot_use_plain_http_production_or_unscoped_test_target():
    with pytest.raises(ValueError,match='TLS_REQUIRED'):
        lifecycle.alert('fc-test.service','server-relay-alert-test','http://example.test/alert')
    with pytest.raises(ValueError,match='TEST_ENDPOINT_ONLY'):
        lifecycle.alert('fc-test.service','server-relay-alert-test','http://192.0.2.1/alert',test_loopback=True)
