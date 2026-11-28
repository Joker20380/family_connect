import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

import pytest

from scripts import owner_runtime_contract as contract
from scripts.verify_runtime_images import private_json, verify
from test_capture_docker import admission, request


def image_export(tmp_path, *, bad_layer=False, missing=False, duplicate=False, other_platform=False):
    raw_layer = b'synthetic layer bytes'
    compressed = gzip.compress(raw_layer, mtime=0)
    blobs = {}
    def blob(raw, media, **extra):
        digest = 'sha256:' + hashlib.sha256(raw).hexdigest()
        blobs['blobs/sha256/' + digest[7:]] = raw
        return dict(digest=digest, size=len(raw), mediaType=media, **extra)
    layer = blob(compressed, 'application/vnd.oci.image.layer.v1.tar+gzip')
    config = blob(json.dumps(dict(os='linux', architecture='amd64',
        rootfs=dict(type='layers', diff_ids=['sha256:' + hashlib.sha256(raw_layer).hexdigest()]))).encode(),
        'application/vnd.oci.image.config.v1+json')
    manifest = blob(json.dumps(dict(schemaVersion=2, config=config, layers=[layer])).encode(),
        'application/vnd.oci.image.manifest.v1+json', platform=dict(os='linux', architecture='amd64'))
    variants = [manifest]
    if other_platform:
        variants.append(dict(mediaType=manifest['mediaType'], digest='sha256:' + 'f' * 64, size=123,
            platform=dict(os='linux', architecture='arm64')))
    root = blob(json.dumps(dict(schemaVersion=2, manifests=variants)).encode(),
        'application/vnd.oci.image.index.v1+json')
    blobs['index.json'] = json.dumps(dict(schemaVersion=2, manifests=[root])).encode()
    if bad_layer:
        blobs['blobs/sha256/' + layer['digest'][7:]] = b'x' * len(compressed)
    if missing:
        del blobs['blobs/sha256/' + config['digest'][7:]]
    path = tmp_path / 'images.tar'
    with tarfile.open(path, 'w') as archive:
        for name, raw in blobs.items():
            member = tarfile.TarInfo(name)
            member.size = len(raw)
            archive.addfile(member, io.BytesIO(raw))
            if duplicate:
                archive.addfile(member, io.BytesIO(raw))
                duplicate = False
    return path, root['digest'], len(raw_layer)


def test_reader_verifies_exact_index_manifest_config_and_uncompressed_layers(tmp_path):
    path, image, size = image_export(tmp_path, other_platform=True)
    result = verify(path, [image])
    assert result['images'][0]['image'] == image
    assert result['images'][0]['platform'] == 'linux/amd64'
    assert result['unique_expanded_layer_bytes'] == size
    assert not result['other_platforms_verified'] and not result['installation_package']


@pytest.mark.parametrize('option,reason', [('bad_layer', 'IMAGE_BLOB_HASH'),
    ('missing', 'IMAGE_BLOB_MISSING_OR_SIZE'), ('duplicate', 'IMAGE_ARCHIVE_MEMBER')])
def test_reader_rejects_corrupt_incomplete_or_ambiguous_exports(tmp_path, option, reason):
    path, image, unused = image_export(tmp_path, **{option: True})
    with pytest.raises(ValueError, match=reason):
        verify(path, [image])


@pytest.mark.parametrize('kwargs', [dict(seconds=0), dict(max_expanded=1)])
def test_reader_budgets_are_enforced(tmp_path, kwargs):
    path, image, unused = image_export(tmp_path)
    with pytest.raises(ValueError, match='IMAGE_READ_BUDGET'):
        verify(path, [image], **kwargs)


def test_reader_does_not_substitute_tags_or_config_hash_for_index_id(tmp_path):
    path, unused, size = image_export(tmp_path)
    with pytest.raises(ValueError, match='IMAGE_ROOT_SET'):
        verify(path, ['sha256:' + '0' * 64])


def test_private_outputs_refuse_overwrite_or_public_directory(tmp_path):
    tmp_path.chmod(0o755)
    with pytest.raises(ValueError, match='PRIVATE_OUTPUT_DIRECTORY_REQUIRED'):
        private_json(tmp_path / 'out.json', {})
    tmp_path.chmod(0o700)
    path = tmp_path / 'out.json'
    private_json(path, {'ok': True})
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        private_json(path, {})


@pytest.fixture
def inventory(tmp_path, monkeypatch):
    archive, image, unused = image_export(tmp_path)
    monkeypatch.setattr(contract, 'FC_IMAGES', {image: 'FC-synthetic'})
    backing = tmp_path / 'business'
    backing.mkdir()
    rows = [dict(Id='selected', Name='/synthetic', Image=image, Path='python', Args=['scripts/worker.py'],
        Config=dict(WorkingDir='/app', Env=['TOKEN=DO_NOT_COPY_THIS_VALUE'],
            Labels={'com.docker.compose.depends_on': 'db:service_healthy:false'}),
        HostConfig=dict(RestartPolicy=dict(Name='unless-stopped'), PortBindings={}),
        State=dict(Running=True, Restarting=True, Status='restarting', ExitCode=2),
        Mounts=[dict(Type='bind', Source=str(backing), Destination='/app/scripts', RW=False)],
        NetworkSettings=dict(Networks={'synthetic': dict(NetworkID='network', EndpointID='')}))]
    rows.append({**rows[0], 'Id': 'stopped', 'Image': 'sha256:' + 'e' * 64,
        'State': dict(Running=False, Status='exited', ExitCode=0)})
    values = dict(containers=rows, networks=[dict(Id='network', Driver='bridge', Options={}, Containers={})],
        volumes=[], images=[dict(Id=image)])
    for name, value in values.items():
        (tmp_path / (name + '.private.json')).write_text(json.dumps(value))
    return tmp_path, archive


def test_running_flag_is_not_readiness_and_stopped_data_is_never_declared_archived(inventory):
    root, archive = inventory
    result = contract.build(root, archive, expected_counts=(2, 1, 1))
    row = result['matrix'][0]
    assert row['result'] == 'BLOCKED'
    assert 'BASELINE_RESTART_LOOP_EXIT_2' in row['blockers']
    assert 'ENTRYPOINT_BIND_UNREADABLE_ERRNO_2' in row['blockers']
    assert 'NETWORK_ENDPOINT_NOT_ACTIVE' in row['blockers']
    assert result['counts']['image_archived'] == 1 and result['counts']['supported'] == 0
    assert 'DO_NOT_COPY_THIS_VALUE' not in json.dumps(result)
    assert row['secret_refs'][0]['pointer'] == '/0/Config/Env/0'
    assert not result['stopped'][0]['image_present']
    assert result['stopped'][0]['metadata_ref']['pointer'] == '/1'
    assert not result['stopped'][0]['writable_layer_archived']
    assert result['stopped'][0]['writable_layer_ref'] is None
    assert not result['stopped'][0]['writable_layer_identity_verified']
    assert not result['stopped'][0]['reactivation_supported']
    assert not result['retention']['enabled'] and not result['production_impact_packet_ready']


def test_finite_cohort_count_is_not_silently_replaced(inventory):
    root, archive = inventory
    with pytest.raises(ValueError, match='OWNER_COHORT_CHANGED'):
        contract.build(root, archive)


def test_mount_read_permission_failure_is_unknown_not_new_empty_volume(inventory, monkeypatch):
    root, archive = inventory
    original = contract.path_identity
    def denied(path):
        return dict(path=str(path), errno=13) if Path(path).name == 'business' else original(path)
    monkeypatch.setattr(contract, 'path_identity', denied)
    result = contract.build(root, archive, expected_counts=(2, 1, 1))
    assert 'PERSISTENT_BACKING_IDENTITY_UNVERIFIED' in result['matrix'][0]['blockers']
    assert result['matrix'][0]['persistent'][0]['disposition'] == 'PRESERVE_IN_PLACE_NO_EMPTY_REPLACEMENT'


def test_full_cohort_qualification_not_inferred_from_healthy_container(inventory):
    root, archive = inventory
    path = root / 'containers.private.json'
    rows = json.loads(path.read_bytes())
    rows[0]['State'].update(Status='running', Restarting=False, ExitCode=0, Health=dict(Status='healthy'))
    path.write_text(json.dumps(rows))
    result = contract.build(root, archive, expected_counts=(2, 1, 1))
    assert result['counts']['baseline_healthy'] == 1
    assert result['counts']['supported'] == 0
    assert 'FULL_SET_OFFLINE_READBACK_UNQUALIFIED' in result['matrix'][0]['blockers']


def test_missing_active_image_keeps_row_and_exact_failure_instead_of_dropping_it(inventory):
    root, archive = inventory
    path = root / 'containers.private.json'
    rows = json.loads(path.read_bytes())
    rows.append({**rows[0], 'Id': 'neighbor', 'Image': 'sha256:' + 'a' * 64})
    path.write_text(json.dumps(rows))
    result = contract.build(root, archive, expected_counts=(3, 2, 1))
    assert len(result['matrix']) == 2
    neighbor = result['matrix'][1]
    assert neighbor['alias'] == 'N01' and neighbor['image_archive'] is None
    assert 'EXACT_IMAGE_UNAVAILABLE' in neighbor['blockers']


def test_same_volume_name_does_not_accept_different_backing(inventory):
    root, archive = inventory
    path = root / 'containers.private.json'
    rows = json.loads(path.read_bytes())
    rows[0]['Mounts'][0].update(Type='volume', Name='same-name')
    path.write_text(json.dumps(rows))
    (root / 'volumes.private.json').write_text(json.dumps([
        dict(Name='same-name', Mountpoint=str(root / 'different'))]))
    result = contract.build(root, archive, expected_counts=(2, 1, 1))
    assert 'VOLUME_BACKING_MISMATCH' in result['matrix'][0]['blockers']


def test_stopped_inventory_is_complete_without_restarting_any_object(inventory):
    root, archive = inventory
    path = root / 'containers.private.json'
    rows = json.loads(path.read_bytes())
    rows = [rows[0]] + [{**rows[1], 'Id': 'stopped-' + str(index)} for index in range(190)]
    path.write_text(json.dumps(rows))
    result = contract.build(root, archive, expected_counts=(191, 1, 190))
    assert len(result['stopped']) == 190
    assert len({row['container_id'] for row in result['stopped']}) == 190
    assert all(not row['reactivation_supported'] for row in result['stopped'])


@pytest.mark.parametrize('field', ['Storage', 'GraphDriver'])
def test_stopped_storage_reference_resolves_without_claiming_backing_identity(inventory, field):
    directory, archive = inventory
    path = directory / 'containers.private.json'
    rows = json.loads(path.read_text())
    rows[1][field] = {'RootFS': {'synthetic': 'descriptor-not-filesystem-proof'}}
    path.write_text(json.dumps(rows))
    result = contract.build(directory, archive, expected_counts=(2, 1, 1))
    disposition = result['stopped'][0]
    assert disposition['writable_layer_ref']['pointer'] == '/1/' + field
    assert not disposition['writable_layer_identity_verified']


@pytest.mark.parametrize('route,method,body', [
    ('/networks/create', 'POST', dict(Name='synthetic', Driver='bridge', Internal=True)),
    ('/networks/synthetic/connect', 'POST', dict(Container='neighbor')),
    ('/networks/synthetic/disconnect', 'POST', dict(Container='neighbor', Force=False)),
    ('/networks/synthetic', 'DELETE', None),
])
def test_selected_network_operations_are_currently_refused_not_qualified(admission, route, method, body):
    assert admission.phase == 'OPEN'
    result = admission.request(request(route, body, method))
    assert result['Allow'] is False and result['Msg'] == 'FC_RESOURCE_SCOPE_REFUSED'
