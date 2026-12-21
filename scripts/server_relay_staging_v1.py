"""Immutable transport-only staging plan renderer. It never executes a deployment."""
import hashlib
import ipaddress
import json
import re
from pathlib import Path

if __package__:
    from .server_relay_service import ru_policy, unit
else:
    from server_relay_service import ru_policy, unit


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def policy_preview(config, source_address, public_key, authorized_keys_path):
    return ru_policy(config, source_address, public_key, authorized_keys_path)


def render(plan):
    require(set(plan) == {'schema', 'operation', 'window', 'hosts', 'resources', 'sources',
        'preimages', 'consumer_preimages', 'runtime_roles', 'admin_policy', 'public_key_binding'}, 'STAGING_SCHEMA')
    require(plan['schema'] == 'fc-server-relay-staging-v1', 'STAGING_VERSION')
    operation = plan['operation']
    require(re.fullmatch(r'server-relay-staging-[a-z0-9-]{8,40}', operation), 'STAGING_OPERATION')
    start, end = plan['window']['start'], plan['window']['end']
    require(type(start) is int and type(end) is int and 0 < end-start <= 3600, 'ABSOLUTE_STAGING_WINDOW')
    require(plan['public_key_binding'] == 'GENERATE_ON_NL1_THEN_AUTHENTICATED_READBACK_NO_PRIVATE_EXPORT', 'KEY_CUSTODY')
    require(set(plan['hosts']) == {'RU', 'NL1', 'NL2'}, 'HOST_SET')
    for role, host in plan['hosts'].items():
        require(set(host) == {'address', 'boot_id', 'hostname', 'host_pins_sha256'}, 'HOST_SCHEMA')
        ipaddress.IPv4Address(host['address'])
        require(re.fullmatch(r'[a-zA-Z0-9.-]+', host['hostname']) and re.fullmatch(r'[a-f0-9-]{36}', host['boot_id']) and
                re.fullmatch(r'[a-f0-9]{64}', host['host_pins_sha256']), 'HOST_BINDING')
    resources = plan['resources']
    require(set(resources) == {'root', 'relay_user', 'relay_uid', 'relay_gid', 'ru_user', 'ru_uid', 'ru_gid',
        'ports', 'sshd_dropin', 'unit', 'nft_table'}, 'RESOURCE_SET')
    require(resources['root'] == '/var/lib/fc-server-relay/'+operation and
            resources['sshd_dropin'] == '/etc/ssh/sshd_config.d/90-'+operation+'.conf' and
            resources['unit'] == 'fc-'+operation+'.service', 'OWNED_PATHS')
    require(all(re.fullmatch(r'fc-relay-[a-z0-9-]{1,24}', resources[name]) for name in ('relay_user','ru_user')), 'OWNED_ACCOUNTS')
    require(all(type(resources[name]) is int and 60000 <= resources[name] < 65000
                for name in ('relay_uid','relay_gid','ru_uid','ru_gid')), 'OWNED_UIDS')
    require(set(resources['ports']) == {'NL1','NL2'} and len(set(resources['ports'].values())) == 2 and
            all(type(port) is int and 1024 < port < 65536 for port in resources['ports'].values()), 'OWNED_PORTS')
    require(re.fullmatch(r'fc_relay_[a-z0-9_]{8,40}', resources['nft_table']), 'NFT_TABLE')
    require(set(plan['runtime_roles']) == {'RU-renewal','RU-directory','NL1','NL2','serializer'} and
        plan['runtime_roles']['RU-renewal'] == 'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575' and
        all(plan['runtime_roles'][role] == 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
            for role in ('RU-directory','NL1','NL2')) and
        plan['runtime_roles']['serializer'] == '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353', 'RUNTIME_MAP')
    require(set(plan['consumer_preimages']) == {'renewal','directory','load','http'}, 'CONSUMER_PREIMAGES')
    require(set(plan['preimages']) == {'RU','NL1','NL2'} and set(plan['admin_policy']) == {'RU','NL1','NL2'}, 'PREIMAGES')
    for role in ('RU','NL1','NL2'):
        require(bool(plan['preimages'][role]) and re.fullmatch(r'[a-f0-9]{64}', plan['admin_policy'][role]), 'READBACK_REQUIRED')
    for source in plan['sources'].values():
        require(re.fullmatch(r'[a-f0-9]{64}', source), 'SOURCE_HASH')
    require(len(plan['sources']) == 4 and {Path(path).name for path in plan['sources']} ==
            {'server_relay_service.py','server_relay_lifecycle_v1.py','server_relay_staging_v1.py',
             'server_relay_staging_step_v1.py'}, 'SOURCE_CLOSURE')
    for role in ('RU','NL1','NL2'):
        require(set(plan['preimages'][role]) == {'protected_files'} and
                isinstance(plan['preimages'][role]['protected_files'],list), 'PROTECTED_PREIMAGES')
    for item in plan['consumer_preimages'].values():
        require(set(item) == {'unit','definition_sha256'} and re.fullmatch(r'[a-zA-Z0-9-]+\.service',item['unit']) and
                re.fullmatch(r'[a-f0-9]{64}',item['definition_sha256']), 'CONSUMER_DEFINITION')
    addresses = ', '.join(plan['hosts'][role]['address'] for role in ('RU','NL1','NL2'))
    firewall = ('table inet '+resources['nft_table']+' {\n chain egress {\n'
        '  type filter hook output priority 10; policy accept;\n'
        '  meta skuid '+str(resources['relay_uid'])+' ip daddr { '+addresses+' } tcp dport 22 counter accept\n'
        '  meta skuid '+str(resources['relay_uid'])+' counter drop\n }\n}\n')
    root = resources['root']
    plan_hash = hashlib.sha256(canonical(plan)).hexdigest()
    review_roots = {str(Path(path).parent) for path in plan['sources']}
    require(len(review_roots) == 1, 'REVIEW_SOURCE_ROOT')
    review_root = review_roots.pop()
    evidence = '/var/lib/fc-server-relay-evidence/'+operation
    commands = {
        'generate_key_on_NL1': ['ssh-keygen','-q','-t','ed25519','-N','','-C',operation,'-f',root+'/NL1/transport-key'],
        'key_public_readback_on_NL1': ['ssh-keygen','-lf',root+'/NL1/transport-key.pub','-E','sha256'],
        'sshd_syntax_RU': ['/usr/sbin/sshd','-t'],
        'sshd_relay_policy_RU': ['/usr/sbin/sshd','-T','-C','user='+resources['ru_user']+',host='+plan['hosts']['NL1']['hostname']+',addr='+plan['hosts']['NL1']['address']],
        'sshd_admin_policy_RU': ['/usr/sbin/sshd','-T','-C','user=root,host='+plan['hosts']['RU']['hostname']+',addr='+plan['hosts']['NL1']['address']],
        'egress_validate_NL1': ['nft','--check','--file',root+'/NL1/egress.nft'],
        'egress_install_NL1': ['nft','--file',root+'/NL1/egress.nft'],
        'daemon_reload_NL1': ['systemctl','daemon-reload'],
        'start_NL1': ['systemctl','start',resources['unit']],
        'service_readback_NL1': ['systemctl','show',resources['unit'],'--property=Id,ActiveState,SubState,MainPID,InvocationID,ExecStart,User,Group,ControlGroup,Result,NRestarts'],
        'listeners_RU': ['ss','-ltnp'],
        'stop_owned_NL1': ['systemctl','stop',resources['unit']],
        'remove_owned_egress_NL1': ['nft','delete','table','inet',resources['nft_table']],
    }
    for role, action in [('NL1','prepare'),('RU','prepare'),('NL1','activate'),('NL1','cleanup'),('RU','cleanup')]:
        command = ['/usr/bin/python3','-I','-S','-B',review_root+'/server_relay_staging_step_v1.py',
            '--plan',evidence+'/plan.json','--sha256',plan_hash,'--admission',evidence+'/'+role+'-'+action+'.admission.json',
            '--role',role,'--action',action,'--evidence',evidence]
        if action == 'prepare':
            command.extend(['--payload',evidence+('/NL1-pins.json' if role == 'NL1' else '/NL1-public.json')])
        commands['step_'+role+'_'+action] = command
    for role in ('RU','NL1'):
        commands['independent_'+role] = ['/usr/bin/python3','-I','-S','-B',review_root+'/server_relay_staging_readback_v1.py',
            '--plan',evidence+'/plan.json','--sha256',plan_hash,'--role',role]
    return dict(schema='fc-server-relay-staging-commands-v1', plan_sha256=hashlib.sha256(canonical(plan)).hexdigest(),
        readiness='REQUIRES_PACKAGE_QUALIFICATION_AND_FRESH_ADMISSION', commands=commands,
        egress_nft=firewall, egress_sha256=hashlib.sha256(firewall.encode()).hexdigest(),
        unchanged_consumers=True, production_authorization=False,
        deferred_bindings=['actual NL1-generated public key and custody receipt',
            'fresh authenticated RU grant/policy receipt', 'sealed final relay config/unit bindings'],
        stop_rules=['preimage or source mismatch', 'scope expired', 'lost ACK or partial installation: no replay',
                    'admin effective sshd policy changed', 'unconfirmed ownership/cleanup'],
        execution_order=['fresh bounded admission; all target absences/UIDs/ports/namespace checked',
            'durable own intent before each modifying step',
            'NL1 own account/root/key generation; independent public-only readback',
            'RU own account/exact grant; source-specific sshd policy; sshd -t and both -T -C checks',
            'narrow sshd reload only after independent admin policy equivalence',
            'NL1 source/pin/config/custody and UID-specific egress install',
            'daemon-reload; one service start; exact service-UID path and RU loopback banners',
            'independent readback; existing consumers never switched',
            'stop owned service; verify live session/listener exit; remove exact grant/dropin',
            'validate sshd/admin preimage; narrow reload; remove only proven own files/accounts/egress',
            'retain all intent/receipt/UNKNOWN records outside removed resources'])
