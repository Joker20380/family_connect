"""Versioned disposable RU renewal overlay; baseline control/directory stays distinct."""

import copy
import json
from pathlib import Path
import re

from scripts import owner_week_successor as core

SCHEMA = 'fc-disposable-mixed-runtime-v1'
BASELINE = 'e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc'
CANDIDATE = 'e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575'
API = '1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4'
SERIALIZER = '9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353'
PACKAGE = '/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270'
BASE = '/var/lib/fc-profile-control/mesh2-fcb3116414571654'
PYTHON = '/opt/apps/family_connect/friends-access/venv/bin/python'
LAUNCHER = '/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py'
MARKER = Path('/opt/fc-root-runtime/mixed-runtime.json')
MODULES = frozenset(('credential_renewal.py', 'expired_recovery.py', 'gateway_set.py', 'grant_cutover.py',
    'maintenance_policy.py', 'node.py', 'offline_handoff.py', 'production_controller.py', 'production_node.py',
    'production_transport.py', 'renewal_cli.py', 'renewal_health.py', 'runtime_controller.py', 'scheduled_evaluate.py'))


def consumer_roles():
    return dict(RU=dict(
        renewal=dict(runtime=PACKAGE+'/renewal', source=CANDIDATE, node=PACKAGE+'/node-fleet.json',
            controller=PACKAGE+'/controller-fleet.json', serializer=LAUNCHER, serializer_sha256=SERIALIZER,
            argv=renewal_argv(), child_argv=child_argv()),
        directory=dict(runtime=BASE+'/renewal', source=BASELINE, node=BASE+'/node-fleet.json',
            entrypoint=BASE+'/renewal/scheduled_evaluate.py', routes=BASE+'/gateway-routes.json'),
        control=dict(runtime=BASE+'/renewal', source=BASELINE, node=BASE+'/node-fleet.json'),
        http=dict(entrypoint='/opt/apps/family_connect/private-ha02-receiver-0d181404201b8d27/activation/friends-http.pyz',
            source='58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627',
            configuration='EXISTING_SCOPED_HTTP_MANIFEST_AND_CARRIER'),
        load=dict(entrypoint='/opt/apps/family_connect/server-load/monitor.py',
            source='f9ec91fbcc680faf3b3b0e176b4cae38b6c6b09cbd3707dc5155ae4257253299',
            configuration='/opt/apps/family_connect/server-load/config.json')),
        NL1=dict(control=dict(runtime=BASE+'/renewal',source=BASELINE,node=BASE+'/node-fleet.json')),
        NL2=dict(control=dict(runtime=BASE+'/renewal',source=BASELINE,node=BASE+'/node-fleet.json')))


def sha(value):
    return core.digest(core.canonical(value))


def verify_spec(value):
    core.require(set(value) == {'schema', 'simulation_only', 'production_authorization', 'baseline_files',
        'candidate_files', 'api_sha256', 'serializer_sha256', 'production_reference_sha256', 'consumer_roles'} and
        value['schema'] == SCHEMA and value['simulation_only'] is True and
        value['production_authorization'] is False, 'MIXED_RUNTIME_SCOPE')
    for field, expected in (('baseline_files', BASELINE), ('candidate_files', CANDIDATE)):
        core.require(set(value[field]) == MODULES and sha(value[field]) == expected, 'MIXED_RUNTIME_SOURCE')
    core.require(value['api_sha256'] == API and value['serializer_sha256'] == SERIALIZER and
        re.fullmatch('[a-f0-9]{64}', value['production_reference_sha256']) is not None, 'MIXED_RUNTIME_DEPENDENCIES')
    core.require(value['consumer_roles'] == consumer_roles(), 'MIXED_RUNTIME_CONSUMER_MAP')
    return value


def specification(baseline, candidate, api, serializer, production_reference):
    maps = [{name:core.digest((Path(root)/name).read_bytes()) for name in sorted(MODULES)}
            for root in (baseline, candidate)]
    value = dict(schema=SCHEMA, simulation_only=True, production_authorization=False,
        baseline_files=maps[0], candidate_files=maps[1], api_sha256=core.digest(Path(api).read_bytes()),
        serializer_sha256=core.digest(Path(serializer).read_bytes()),
        production_reference_sha256=sha(production_reference), consumer_roles=consumer_roles())
    return verify_spec(value)


def selected(root=Path('/')):
    path = Path(root)/str(MARKER).lstrip('/')
    if not path.exists():
        return None
    core.require(not path.is_symlink() and path.is_file(), 'MIXED_RUNTIME_MARKER')
    return verify_spec(json.loads(path.read_bytes()))


def api_sha(baseline, root=Path('/')):
    return API if selected(root) is not None else baseline


def renewal_argv():
    return [PYTHON, '-I', LAUNCHER, '--runtime', PACKAGE+'/renewal', '--config', PACKAGE+'/controller-fleet.json']


def child_argv():
    return [PYTHON, '-E', '-s', '-B', PACKAGE+'/renewal/runtime_controller.py',
            '--config', PACKAGE+'/controller-fleet.json', '--mode', 'scheduled']


def derive_audit(audit, spec):
    verify_spec(spec)
    original = [PYTHON, '-I', LAUNCHER, '--runtime', BASE+'/renewal', '--config', BASE+'/controller-fleet.json']
    core.require(audit['source_sha256'] == BASELINE and audit['source_files'] == spec['baseline_files'] and
        audit['launcher_sha256'] == SERIALIZER and audit['exec_argv']['renewal'] == original and
        audit['exec_argv']['directory'][:5] == [PYTHON, '-E', '-s', '-B', BASE+'/renewal/scheduled_evaluate.py'],
        'MIXED_RUNTIME_AUDIT_PREIMAGE')
    result = copy.deepcopy(audit)
    result['exec_argv']['renewal'] = renewal_argv()
    result.update(mixed_runtime=spec, frozen_audit_sha256=sha(audit), derivative_schema=SCHEMA)
    return result


def prepare_inputs(directory):
    from scripts import owner_week_issuance_sandbox as issuance
    issuance.fixture_boundary()
    directory = Path(directory)
    spec = verify_spec(issuance.read(directory/'specification.json'))
    api = (directory/'api.pyz').read_bytes()
    core.require(core.digest(api) == API, 'MIXED_RUNTIME_API_BYTES')
    for name, digest in spec['candidate_files'].items():
        raw = (directory/'renewal'/name).read_bytes()
        core.require(core.digest(raw) == digest, 'MIXED_RUNTIME_CANDIDATE_BYTES')
        issuance.write(PACKAGE+'/renewal/'+name, raw)
    issuance.write('/opt/fc-root-runtime/api.pyz', api, 0o644)
    issuance.write(MARKER, spec, 0o644)
    files(Path('/'), 'RU', spec)
    return spec


def stage_overlay(destination, role, spec):
    from scripts import owner_week_issuance_sandbox as issuance
    issuance.fixture_boundary()
    core.require(selected() == spec, 'MIXED_RUNTIME_PREPARATION_CHANGED')
    destination = Path(destination)
    issuance.write(destination/str(MARKER).lstrip('/'), spec, 0o644)
    if role == 'RU':
        for name in [*('renewal/'+name for name in spec['candidate_files']),
                     'node-fleet.json', 'controller-fleet.json']:
            path = Path(PACKAGE)/name
            issuance.write(destination/str(path).lstrip('/'), path.read_bytes())


def configs(node, controller, spec):
    verify_spec(spec)
    core.require(node.get('role') == 'RU' and node['source_sha256'] == BASELINE and
        node['source_files'] == spec['baseline_files'] and node['api_sha256'] == API,
        'MIXED_RUNTIME_NODE_PREIMAGE')
    core.require(controller['node_config'] == BASE+'/node-fleet.json' and
        controller['nl_source_sha256'] == controller['secondary']['source_sha256'] == BASELINE and
        controller['coordinator_state'] == '/opt/fc-issuance/coordinator', 'MIXED_RUNTIME_CONTROLLER_PREIMAGE')
    return dict(node=dict(node, source_files=spec['candidate_files'], source_sha256=CANDIDATE),
        controller=dict(controller, node_config=PACKAGE+'/node-fleet.json'))


def install_configs():
    spec = selected()
    if spec is None:
        return
    from scripts import owner_week_issuance_sandbox as issuance
    issuance.fixture_boundary()
    value = configs(issuance.read(BASE+'/node-fleet.json'), issuance.read(BASE+'/controller-fleet.json'), spec)
    for name in ('node', 'controller'):
        issuance.write(PACKAGE+'/'+name+'-fleet.json', value[name])


def files(root, role, spec):
    verify_spec(spec)
    expected = {BASE+'/renewal/'+name:digest for name,digest in spec['baseline_files'].items()}
    if role == 'RU':
        expected.update({PACKAGE+'/renewal/'+name:digest for name,digest in spec['candidate_files'].items()})
        expected[LAUNCHER] = SERIALIZER
    else:
        core.require(role in ('NL1', 'NL2') and not (Path(root)/PACKAGE.lstrip('/')).exists(),
            'MIXED_RUNTIME_CANDIDATE_ON_NL')
    expected['/opt/fc-root-runtime/api.pyz'] = API
    for name, digest in expected.items():
        path = Path(root)/name.lstrip('/')
        binding = core.binding(path)
        core.require(binding['uid'] == binding['gid'] == 0 and not binding['mode'] & 0o022 and
            binding['sha256'] == digest, 'MIXED_RUNTIME_PAYLOAD_CHANGED')
        core.read_bound(path, binding, limit=32 << 20)
    return expected


def extend(binding, spec, candidate_configs):
    verify_spec(spec)
    value = copy.deepcopy(binding)
    value['mixed_runtime'] = dict(specification=spec, specification_sha256=sha(spec),
        control_source=BASELINE, directory_source=BASELINE if binding['role']=='RU' else None,
        renewal_source=CANDIDATE if binding['role']=='RU' else None,
        renewal_argv=renewal_argv() if binding['role']=='RU' else None,
        child_argv=child_argv() if binding['role']=='RU' else None,
        import_origins={key:{name:root+'/renewal/'+name for name in MODULES} for key,root in
            ([('control',BASE),('renewal',PACKAGE),('directory',BASE)] if binding['role']=='RU' else [('control',BASE)])},
        candidate_configs=candidate_configs)
    return value


def validate_profile(profile):
    core.require(set(profile) == {'RU', 'NL1', 'NL2'} and
        all('mixed_runtime' in value for value in profile.values()), 'MIXED_RUNTIME_PROFILE_SET')
    stripped = {}
    manifests = set()
    for role, binding in profile.items():
        value = binding['mixed_runtime']
        spec = verify_spec(value['specification'])
        manifests.add(sha(spec))
        clean = {name:item for name,item in binding.items() if name != 'mixed_runtime'}
        expected = extend(clean, spec, value['candidate_configs'])['mixed_runtime']
        core.require(value == expected and binding['source_sha256'] == BASELINE, 'MIXED_RUNTIME_ROLE_BINDING')
        configurations = value['candidate_configs']
        core.require(set(configurations) == ({'node-fleet.json', 'controller-fleet.json'} if role=='RU' else set()),
            'MIXED_RUNTIME_CONFIG_SET')
        for name, entry in configurations.items():
            core.require(entry['path'] == PACKAGE+'/'+name and
                (entry['uid'],entry['gid'],entry['mode']) == (0,0,0o600) and
                re.fullmatch('[a-f0-9]{64}',entry['sha256']) is not None, 'MIXED_RUNTIME_CONFIG_BINDING')
        stripped[role] = clean
    core.require(len(manifests)==1, 'MIXED_RUNTIME_PROFILE_CHANGED')
    return stripped


def reader_prefix(profile):
    validate_profile(profile)
    return r'''
_fc_mixed=_fc_native_binding['mixed_runtime']
_fc_spec=_fc_mixed['specification']
_fc_expected_sources={BASE+'/renewal/'+name:digest for name,digest in _fc_spec['baseline_files'].items()}
if _fc_native_role=='RU':
 _fc_expected_sources.update({PACKAGE+'/renewal/'+name:digest for name,digest in _fc_spec['candidate_files'].items()})
 _fc_expected_sources[LAUNCHER]=SERIALIZER
_fc_expected_sources['/opt/fc-root-runtime/api.pyz']=_fc_spec['api_sha256']
def _fc_mixed_read(path,digest,mode=None):
 if path.resolve()!=path:raise RuntimeError('MIXED_RUNTIME_PAYLOAD_CHANGED')
 descriptor=_fc_os.open(path,_fc_os.O_RDONLY|_fc_os.O_NOFOLLOW|_fc_os.O_NONBLOCK)
 try:
  before=_fc_os.fstat(descriptor)
  if not _fc_stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>32<<20 or (before.st_uid,before.st_gid)!=(0,0) or before.st_mode&0o022:raise RuntimeError('MIXED_RUNTIME_PAYLOAD_METADATA')
  if mode is not None and _fc_stat.S_IMODE(before.st_mode)!=mode:raise RuntimeError('MIXED_RUNTIME_CONFIG_CHANGED')
  with _fc_os.fdopen(_fc_os.dup(descriptor),'rb') as stream:raw=stream.read((32<<20)+1)
  for after in (_fc_os.fstat(descriptor),path.lstat()):
   if any(getattr(before,key)!=getattr(after,key) for key in ('st_dev','st_ino','st_mode','st_uid','st_gid','st_size','st_mtime_ns','st_ctime_ns')):raise RuntimeError('MIXED_RUNTIME_PAYLOAD_RACE')
  if _fc_hashlib.sha256(raw).hexdigest()!=digest:raise RuntimeError('MIXED_RUNTIME_PAYLOAD_CHANGED')
 finally:_fc_os.close(descriptor)
for _fc_name,_fc_digest in _fc_expected_sources.items():
 _fc_mixed_read(Path(_fc_name),_fc_digest)
for _fc_expected in _fc_mixed['candidate_configs'].values():
 _fc_mixed_read(Path(_fc_expected['path']),_fc_expected['sha256'],0o600)
'''.replace('BASE',repr(BASE)).replace('PACKAGE',repr(PACKAGE)).replace('LAUNCHER',repr(LAUNCHER)).replace('SERIALIZER',repr(SERIALIZER))
