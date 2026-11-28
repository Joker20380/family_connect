import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

import pytest

from scripts import fc_only_contract as selection
from scripts import owner_runtime_contract as builder
from scripts.verify_runtime_images import verify
from test_owner_runtime_contract import image_export


def write_json(path, value):
    path.write_text(json.dumps(value))
    return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def bundle(root):
    archive, image, unused = image_export(root)
    with tarfile.open(archive) as source:
        files = {member.name: source.extractfile(member).read() for member in source}
    descriptor = json.loads(files['index.json'])['manifests'][0]
    document = json.loads(files['blobs/sha256/' + image[7:]])
    roots = []
    for number in range(4):
        raw = json.dumps({**document, 'annotations': {'synthetic': str(number)}}).encode()
        identity = 'sha256:' + hashlib.sha256(raw).hexdigest()
        files['blobs/sha256/' + identity[7:]] = raw
        roots.append({**descriptor, 'digest': identity, 'size': len(raw)})
    files['index.json'] = json.dumps(dict(schemaVersion=2, manifests=roots)).encode()
    with tarfile.open(archive, 'w') as output:
        for name, raw in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(raw)
            output.addfile(member, io.BytesIO(raw))
    return archive, [root['digest'] for root in roots]


@pytest.fixture
def fc_only(tmp_path, monkeypatch):
    archive, images = bundle(tmp_path)
    aliases = ['FC-console', 'FC-publisher', 'FC-postgres']
    monkeypatch.setattr(builder, 'FC_IMAGES', dict(zip(images[:3], aliases)))
    paths = [tmp_path / ('backing-' + str(number)) for number in range(7)]
    for path in paths:
        path.mkdir()
    mounts = [dict(Type='bind', Source=str(path), Destination='/data/' + path.name, RW=True) for path in paths]
    mounts[0].update(Type='volume', Name='business')
    before = []
    for number in range(207):
        row = dict(Id=f'{number + 1:064x}', Name='/synthetic-' + str(number), Image=images[number] if number < 3 else 'sha256:' + 'e' * 64,
            Path='run', Args=['unchanged'], Config=dict(WorkingDir='/app', Env=['TOKEN=DO_NOT_COPY'],
                Labels={'com.docker.compose.project': 'fc' if number < 3 else 'excluded' if number < 33 else 'other'}),
            HostConfig=dict(RestartPolicy=dict(Name='unless-stopped'), PortBindings={}),
            State=dict(Running=number < 17, Restarting=False, Status='running' if number < 17 else 'exited',
                       ExitCode=0, Health=dict(Status='healthy')),
            Mounts=copy.deepcopy(mounts[:5] if number == 0 else mounts[5:6] if number == 1 else mounts[6:] if number == 2 else []),
            NetworkSettings=dict(Networks={'internal': dict(NetworkID='network1', EndpointID='endpoint')} if number < 3 else {}),
            Storage=dict(RootFS={'opaque': str(number)}))
        if 3 <= number < 33:
            row['Mounts'] = [dict(Type='bind', Source=str(tmp_path / 'inactive-do-not-probe'), Destination='/app/scripts', RW=False)]
        before.append(row)
    before[0]['NetworkSettings']['Networks']['ui'] = dict(NetworkID='network2', EndpointID='ui-endpoint')
    before[0]['HostConfig']['PortBindings'] = {'8000/tcp': [dict(HostIp='127.0.0.1', HostPort='8765')]}
    after = copy.deepcopy(before)
    for row in after[3:17]:
        row['State'].update(Running=False, Status='exited')
    excluded = [row['Id'] for row in before[3:33]]
    stops = [row['Id'] for row in before[3:17]]
    networks = [dict(Id='network1', Driver='bridge', Options={}, Internal=True, IPAM={'Config': [{'Subnet': '172.19.0.0/16'}]},
        Containers={row['Id']: {} for row in after[:3]}), dict(Id='network2', Driver='bridge', Options={}, Internal=False,
        IPAM={'Config': [{'Subnet': '172.20.0.0/16'}]}, Containers={after[0]['Id']: {}})]
    volumes = [dict(Name='business', Mountpoint=str(paths[0]), Driver='local', Options={})]
    backing = {str(path): dict(path=str(path), errno=13) if number < 5 else builder.path_identity(path)
               for number, path in enumerate(paths)}
    backing[str(tmp_path / 'inactive-do-not-probe')] = dict(path=str(tmp_path / 'inactive-do-not-probe'), errno=2)
    before_ref = write_json(tmp_path / 'before.json', before)
    evidence = dict(before=before, after=after,
        decision=dict(before_sha256=before_ref['sha256'], includes_N14=True, project_container_ids=excluded, active_ids=stops),
        networks=networks, volumes=volumes, backing=dict(identities=backing),
        prior_dispositions=dict(rows=[dict(container_id=row['Id'], disposition='RETAIN_PRIOR_DISPOSITION',
            image=row['Image'], data_archive=False) for row in before[17:]]),
        root_pending=dict(completed_root_operations=[], returncode=1, remaining_FC_scope=dict(
            original_inventory='/protected/original', backing=[dict(path=str(path)) for path in paths[:5]],
            staging_privileged_scope=['/protected/cron'])))
    references = {name: write_json(tmp_path / (name + '.json'), value) for name, value in evidence.items()}
    spec = dict(schema='owner-fc-only-v1', checkpoint=selection.CHECKPOINT,
        active=dict(zip(aliases, [row['Id'] for row in before[:3]])), excluded=excluded, authorized_stops=stops,
        references=references)
    contract = write_json(tmp_path / 'contract.json', spec)
    for name, value in dict(containers=after, networks=networks, volumes=volumes,
                            images=[dict(Id=image) for image in images[:3]]).items():
        write_json(tmp_path / (name + '.private.json'), value)
    original_readback = builder.path_identity
    def readback(path):
        assert Path(path).name != 'inactive-do-not-probe', 'inactive storage must not be reprobed'
        return original_readback(path)
    monkeypatch.setattr(builder, 'path_identity', readback)
    return dict(root=tmp_path, archive=archive, pin=contract, spec=spec, after=after, evidence=evidence, paths=paths, images=images)


def build(fixture):
    return builder.build(fixture['root'], fixture['archive'], deployment_contract=fixture['pin']['path'],
                         contract_sha256=fixture['pin']['sha256'])


def repin(fixture):
    fixture['pin'] = write_json(Path(fixture['pin']['path']), fixture['spec'])


def test_exact_fc_only_cohort_preserves_all_dispositions_without_neighbor_inputs(fc_only):
    result = build(fc_only)
    assert [row['alias'] for row in result['matrix']] == ['FC-console', 'FC-publisher', 'FC-postgres']
    assert result['counts']['total'] == 207 and result['counts']['selected'] == 3 and result['counts']['stopped'] == 204
    assert len([row for row in result['stopped'] if row['excluded_by_owner']]) == 30
    assert len([row for row in result['stopped'] if row['excluded_by_owner'] and row['prior_disposition']]) == 16
    assert len([row for row in result['stopped'] if row['prior_disposition']]) == 190
    assert len([row for row in result['stopped'] if not row['excluded_by_owner']]) == 174
    assert all(not row['automatic_enrollment'] and not row['reactivation_supported'] for row in result['stopped'])
    assert all(row['disposition'] == 'RETAIN_PRIOR_DISPOSITION' for row in result['stopped'] if row['prior_disposition'])
    assert not any(row['image_present'] for row in result['stopped'])
    assert result['deployment_contract']['structural_contract'] == 'PASS'
    assert not result['deployment_contract']['input_gate_closed']
    assert all('AUTHENTICATED_ROOT_INPUT_RECONCILIATION_PENDING' in row['blockers'] for row in result['matrix'])
    assert result['image_receipt']['unselected_roots_unverified'] == [fc_only['images'][3]]
    assert 'DO_NOT_COPY' not in json.dumps(result)
    assert not result['installation_package'] and not result['retention']['enabled']


@pytest.mark.parametrize('change,reason', [
    ('active', 'FC_ONLY_UNEXPECTED_ACTIVE_PARTICIPANT'), ('restarting', 'FC_ONLY_UNEXPECTED_ACTIVE_PARTICIPANT'),
    ('id', 'FC_ONLY_OBJECT_SET_CHANGED'), ('name', 'FC_ONLY_OBJECT_IDENTITY_CHANGED'),
    ('image', 'FC_ONLY_OBJECT_IDENTITY_CHANGED'), ('command', 'FC_ONLY_COMMAND_CHANGED'),
    ('config', 'FC_ONLY_CONFIGURATION_CHANGED'), ('binding', 'FC_ONLY_BACKING_MAPPING_CHANGED'),
    ('network', 'FC_ONLY_NETWORK_ATTACHMENT_CHANGED'), ('storage', 'FC_ONLY_STORAGE_DESCRIPTOR_CHANGED'),
    ('inactive_config', 'FC_ONLY_CONFIGURATION_CHANGED')])
def test_unexpected_current_state_is_rejected(fc_only, change, reason):
    rows = copy.deepcopy(fc_only['after'])
    if change == 'active': rows[20]['State']['Running'] = True
    elif change == 'restarting': rows[20]['State']['Restarting'] = True
    elif change == 'id': rows[0]['Id'] = 'f' * 64
    elif change == 'name': rows[0]['Name'] = '/replacement'
    elif change == 'image': rows[0]['Image'] = fc_only['images'][3]
    elif change == 'command': rows[0]['Args'] = ['different']
    elif change == 'config': rows[0]['HostConfig']['RestartPolicy']['Name'] = 'always'
    elif change == 'binding': rows[0]['Mounts'][0]['Source'] += '-replacement'
    elif change == 'network': rows[0]['NetworkSettings']['Networks']['ui']['NetworkID'] = 'replacement'
    elif change == 'storage': rows[0]['Storage'] = {'RootFS': 'replacement'}
    elif change == 'inactive_config': rows[40]['Config']['Env'] = []
    write_json(fc_only['root'] / 'containers.private.json', rows)
    with pytest.raises(ValueError, match=reason): build(fc_only)


def test_snapshot_and_mount_order_are_not_identity_changes(fc_only):
    rows = copy.deepcopy(fc_only['after'])
    rows[0]['Mounts'].reverse()
    rows.reverse()
    write_json(fc_only['root'] / 'containers.private.json', rows)
    assert build(fc_only)['counts']['selected'] == 3


@pytest.mark.parametrize('target,reason', [('volumes', 'FC_ONLY_VOLUME_MAPPING_CHANGED'),
                                         ('networks', 'FC_ONLY_NETWORK_CONFIGURATION_CHANGED')])
def test_volume_backing_and_real_bridge_configuration_are_pinned(fc_only, target, reason):
    values = copy.deepcopy(fc_only['evidence'][target])
    values[0]['Options'] = {'replacement': 'different'}
    write_json(fc_only['root'] / (target + '.private.json'), values)
    with pytest.raises(ValueError, match=reason): build(fc_only)


def test_reusing_path_name_does_not_reuse_backing_identity(fc_only):
    path = fc_only['paths'][6]
    path.rename(path.with_name('retained-original'))
    path.mkdir()
    with pytest.raises(ValueError, match='FC_ONLY_BACKING_IDENTITY_CHANGED_OR_UNREADABLE'): build(fc_only)


@pytest.mark.parametrize('change,reason', [('excluded', 'FC_ONLY_EXCLUSION_SET'),
    ('selection', 'FC_ONLY_EXPLICIT_ACTIVE_SELECTION'), ('prior', 'FC_ONLY_PRIOR_DISPOSITION_LOST'),
    ('root_claim', 'FC_ONLY_ROOT_RECEIPT_REQUIRES_REVIEW'), ('stop', 'FC_ONLY_OWNER_DECISION_BINDING')])
def test_incomplete_exclusion_disposition_or_unreviewed_root_claim_cannot_pass(fc_only, change, reason):
    if change == 'excluded': fc_only['spec']['excluded'] = fc_only['spec']['authorized_stops']
    elif change == 'selection': fc_only['spec']['active']['FC-console'] = fc_only['spec']['active']['FC-postgres']
    elif change == 'stop': fc_only['spec']['authorized_stops'][-1] = fc_only['spec']['excluded'][-1]
    else:
        name = 'prior_dispositions' if change == 'prior' else 'root_pending'
        value = copy.deepcopy(fc_only['evidence'][name])
        if change == 'prior': value['rows'].pop()
        else: value.update(completed_root_operations=['claimed-pass'], returncode=0)
        fc_only['spec']['references'][name] = write_json(fc_only['root'] / (name + '.json'), value)
    repin(fc_only)
    with pytest.raises(ValueError, match=reason): build(fc_only)


def test_evidence_is_read_by_hash_not_mutable_filename(fc_only):
    (fc_only['root'] / 'before.json').write_text('[]')
    with pytest.raises(ValueError, match='FC_ONLY_REFERENCE_HASH'): build(fc_only)


def test_root_pending_even_if_current_stat_succeeds(fc_only):
    result = build(fc_only)
    assert all('errno' not in mount['backing_readback'] for row in result['matrix'] for mount in row['persistent'])
    assert result['deployment_contract']['historical_backing_identity'] == 'UNPROVEN'
    assert not result['deployment_contract']['input_gate_closed']


def test_cli_requires_explicit_contract_and_passes_it(fc_only, monkeypatch, capsys):
    args = ['owner_runtime_contract', '--inventory', str(fc_only['root']), '--archive', str(fc_only['archive']),
            '--out', str(fc_only['root'] / 'output.json')]
    monkeypatch.setattr(sys, 'argv', args)
    with pytest.raises(SystemExit): builder.main()
    monkeypatch.setattr(sys, 'argv', args + ['--deployment-contract', fc_only['pin']['path'],
                                           '--contract-sha256', fc_only['pin']['sha256']])
    builder.main()
    assert json.loads(capsys.readouterr().out)['selected'] == 3


def test_archive_subset_does_not_change_default_exact_root_policy(fc_only):
    with pytest.raises(ValueError, match='IMAGE_ROOT_SET'): verify(fc_only['archive'], fc_only['images'][:3])
    with pytest.raises(ValueError, match='IMAGE_ROOT_SET'):
        verify(fc_only['archive'], ['sha256:' + 'f' * 64], allow_unselected_roots=True)
