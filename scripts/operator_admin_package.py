"""Build a private review package only; this command never contacts a node."""
import argparse
import base64
import datetime
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import uuid

if __package__:
    from . import operator_admin_renewal as core
    from . import operator_admin_broker as broker
else:
    import operator_admin_renewal as core
    import operator_admin_broker as broker


BASE = Path('/mnt/data/family-connect-work')
PIN_FILE = '/mnt/data/PycharmProjects/family_connect/control_plane/.local/inventory-known_hosts-20261103'
RU_IDENTITY = str(BASE / 'mesh-outage-20261204-1913/owner-package-2/administrative-public-key')
NL_IDENTITY = '/home/joker/.ssh/id_ed25519'


def build(output, baseline, start, *, predecessor, before_crl):
    source_root = Path(__file__).resolve().parents[1]
    core.require(not subprocess.check_output(['git', 'status', '--porcelain'], cwd=source_root).strip(),
                 'SOURCE_CHECKPOINT_REQUIRED')
    core.require(not output.exists(), 'PACKAGE_CREATE_ONLY')
    output.mkdir(mode=0o700)
    observations = {slot: core.read_json(baseline / (('NL1' if slot == 'NL' else slot) + '-runtime.private.json'))
                    for slot in core.SLOTS}
    manifest = core.read_json(baseline / 'runtime14-manifest.private.json')
    core.require(all(value['source_sha256'] == core.SOURCE and value['runtime'] == manifest['files']
                     for value in observations.values()), 'INSTALLED_RUNTIME_BASELINE')
    core.require(observations['RU']['transaction']['operation_id'] == predecessor
                 and observations['RU']['transaction']['state'] == 'COMMITTED', 'PREDECESSOR_BASELINE')
    for name, digest in manifest['files'].items():
        core.require(core.sha((Path(manifest['path']) / name).read_bytes()) == digest, 'RETAINED_RUNTIME_PIN')
    api = BASE / 'owner-home/.local/share/family-connect/control-ha/20261124-external-01/offline-RU/runtime/api.pyz'
    core.require(core.sha(api.read_bytes()) == core.API, 'API_PIN')
    operation = 'operator-admin-' + uuid.uuid4().hex
    remote = '/var/lib/fc-operator-admin/' + operation
    sources = {name: Path(__file__).with_name(name).read_bytes()
               for name in ('operator_admin_renewal.py', 'operator_admin_broker.py')}
    plan = dict(schema=1, purpose='OPERATOR_ADMIN_RENEWAL', scope='PRODUCTION_REVIEW', operation=operation,
        not_before=start, expires=start + 900, predecessor=predecessor, before_crl=before_crl,
        source_sha256=core.SOURCE, runtime_files=manifest['files'], serializer_sha256=core.SERIALIZER,
        serializer=next(iter(observations['RU']['serializer'])), api_sha256=core.API,
        wrapper_sha256=core.sha(sources['operator_admin_renewal.py']), broker_sha256=core.sha(sources['operator_admin_broker.py']),
        remote_wrapper=remote + '/operator_admin_renewal.py', remote_plan=remote + '/plan.json',
        controller_config=observations['RU']['package'] + '/controller-fleet.json',
        controller_sha256=observations['RU']['controller_sha256'], verification_runtime=manifest['path'],
        verification_api=str(api), nodes={}, authorization='SEPARATE_EXPLICIT_OPERATOR_REVIEW_REQUIRED')
    dependencies = BASE / 'week-successor-2b1-native-root-20261212/dependencies'
    dependency_manifest = dependencies.parent / 'dependencies.private.json'
    plan.update(verification_dependencies=str(dependencies), verification_dependency_manifest=str(dependency_manifest),
                verification_dependency_manifest_sha256=core.sha(dependency_manifest.read_bytes()))
    for slot, observation in observations.items():
        identity = RU_IDENTITY if slot == 'RU' else NL_IDENTITY
        public = Path(identity if slot == 'RU' else identity + '.pub')
        plan['nodes'][slot] = dict(runtime=observation['package'] + '/renewal', config=observation['package'] + '/node-fleet.json',
            config_sha256=observation['node_config_sha256'], journal=remote + '/' + slot,
            python='/opt/apps/family_connect/' + ('friends-restricted-runtime' if slot == 'NL2' else 'friends-access') + '/venv/bin/python',
            admin=dict(target='root@' + broker.ENDPOINTS[slot], port=22, identity=identity, known_hosts=PIN_FILE,
                       known_hosts_sha256=core.sha(Path(PIN_FILE).read_bytes()), identity_public_sha256=core.sha(public.read_bytes())))
    core.validate_layout(plan)
    raw_plan = core.canonical(plan)
    plan_hash = core.sha(raw_plan)
    (output / 'plan.json').write_bytes(raw_plan)
    for name, raw in sources.items():
        (output / name).write_bytes(raw)
    payload = dict(operation=operation, plan_sha256=plan_hash, files={
        'plan.json': base64.b64encode(raw_plan).decode(),
        'operator_admin_renewal.py': base64.b64encode(sources['operator_admin_renewal.py']).decode()})
    (output / 'install.payload.json').write_bytes(core.canonical(payload))
    installer = """import base64,hashlib,json,os,pathlib,sys
os.umask(0o077)
assert os.geteuid()==0
value=json.loads(sys.stdin.buffer.read(1048577))
assert value['operation']==sys.argv[1] and value['plan_sha256']==sys.argv[2]
assert set(value['files'])=={'plan.json','operator_admin_renewal.py'}
raw={name:base64.b64decode(data,validate=True) for name,data in value['files'].items()}
assert hashlib.sha256(raw['plan.json']).hexdigest()==sys.argv[2]
plan=json.loads(raw['plan.json'])
assert hashlib.sha256(raw['operator_admin_renewal.py']).hexdigest()==plan['wrapper_sha256']
parent=pathlib.Path('/var/lib/fc-operator-admin')
parent.mkdir(mode=0o700,exist_ok=True)
assert not parent.is_symlink() and parent.stat().st_uid==0 and parent.stat().st_mode&0o777==0o700
root=parent/sys.argv[1]
root.mkdir(mode=0o700)
for name,data in raw.items():
 descriptor=os.open(root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(descriptor,'wb') as stream:
  stream.write(data);stream.flush();os.fsync(stream.fileno())
descriptor=os.open(root,os.O_DIRECTORY|os.O_RDONLY);os.fsync(descriptor);os.close(descriptor)
print(json.dumps({'installed':sys.argv[1],'plan_sha256':sys.argv[2]}))
"""
    lines = ['#!/bin/sh', 'set -eu', 'export SSH_AUTH_SOCK=/run/user/1000/gcr/ssh']
    for slot in core.SLOTS:
        argv = broker.command(plan, slot, plan_hash, 'readback')[:-1]
        command = shlex.join(['/usr/bin/python3', '-I', '-B', '-c', installer, operation, plan_hash])
        lines.append(shlex.join([*argv, command]) + ' < ' + shlex.quote(str(output / 'install.payload.json')))
    (output / 'INSTALL.review.sh').write_text('\n'.join(lines) + '\n')
    evidence = output.parent / (operation + '-execution')
    common = [sys.executable, '-B', str(output / 'operator_admin_broker.py'), '--plan', str(output / 'plan.json'),
              '--plan-sha256', plan_hash, '--evidence', str(evidence)]
    (output / 'RUN.review.sh').write_text('#!/bin/sh\nset -eu\nSSH_AUTH_SOCK=/run/user/1000/gcr/ssh ' + shlex.join([*common, '--mode', 'execute-reviewed']) + '\n')
    (output / 'READBACK.review.sh').write_text('#!/bin/sh\nset -eu\nexport SSH_AUTH_SOCK=/run/user/1000/gcr/ssh\n' + shlex.join([*common[:-1], str(evidence) + '-readback', '--mode', 'readback']) + '\n')
    cleanup = ['#!/bin/sh', 'set -eu', 'export SSH_AUTH_SOCK=/run/user/1000/gcr/ssh']
    for slot in core.SLOTS:
        cleanup.append(shlex.join(broker.command(plan, slot, plan_hash, 'cleanup-check')))
    for slot in ('NL', 'NL2', 'RU'):
        cleanup.append(shlex.join(broker.command(plan, slot, plan_hash, 'cleanup')))
    (output / 'CLEANUP.review.sh').write_text('\n'.join(cleanup) + '\n')
    review = dict(operation=operation, plan_sha256=plan_hash, source_sha=subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=source_root, text=True).strip(),
        builder_sha256=core.sha(Path(__file__).read_bytes()),
        baseline_utc={slot: value['utc'] for slot, value in observations.items()},
        source_hashes={name: core.sha(raw) for name, raw in sources.items()}, production_mutations=0,
        authorization='NOT_GRANTED_BY_THIS_PACKAGE', physical_qualification='MUST_BE_ATTACHED_AND_REVIEWED',
        gates=['fresh terminal ledger and completed3/3', 'no owners/intents/writers or older operator latch',
               'runtime14/config/API/serializer hashes unchanged', 'independent admin3/3 and natural policy due',
               'explicit approval of outage, timer holds, native renewal and directory writes'],
        stop='Any exception or missing ACK: UNKNOWN; no retry/recovery/rollback; retain own holds, state and access.',
        cleanup='Only after independent PASS and verified timer restoration: review own operation files for removal; '
                'never delete native archives, issuer/authority or UNKNOWN state. Fixed operator latch requires explicit cleanup.',
        limitations=['one operator cycle, not timer-triggered', 'no automatic backend authorization',
                     'registration/load/login/week transition not restored', 'existing automatic transports remain unchanged'])
    (output / 'REVIEW.private.json').write_bytes(core.canonical(review))
    hashes = {path.name: core.sha(path.read_bytes()) for path in output.iterdir()}
    (output / 'MANIFEST.json').write_bytes(core.canonical(hashes))
    for path in output.iterdir():
        path.chmod(0o400)
    output.chmod(0o500)
    return dict(operation=operation, plan_sha256=plan_hash, package=str(output), files=len(hashes) + 1,
                production_effects_executed=0)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--not-before', required=True)
    parser.add_argument('--predecessor', required=True)
    parser.add_argument('--before-crl', type=int, required=True)
    args = parser.parse_args()
    moment = datetime.datetime.fromisoformat(args.not_before.replace('Z', '+00:00'))
    core.require(moment.utcoffset() is not None, 'UTC_REQUIRED')
    print(json.dumps(build(args.output.absolute(), args.baseline, int(moment.timestamp()),
                           predecessor=args.predecessor, before_crl=args.before_crl), sort_keys=True))


if __name__ == '__main__':
    main()
