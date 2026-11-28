"""Read a Docker/OCI image export without loading it or trusting mutable tags."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tarfile
import time


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def private_json(path, value):
    path = Path(path)
    require(path.parent.stat().st_mode & 0o077 == 0, 'PRIVATE_OUTPUT_DIRECTORY_REQUIRED')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def verify(path, expected, *, seconds=120, max_expanded=16 * 1024**3, allow_unselected_roots=False):
    path = Path(path)
    require(expected and len(expected) == len(set(expected)) <= 32, 'IMAGE_SELECTION')
    require(all(re.fullmatch(r'sha256:[0-9a-f]{64}', value) for value in expected), 'IMAGE_ID')
    deadline = time.monotonic() + seconds
    expanded = 0
    layers = {}
    def hashed(stream, limit):
        digest, size = hashlib.sha256(), 0
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            require(size <= limit and time.monotonic() < deadline, 'IMAGE_READ_BUDGET')
            digest.update(chunk)
        return 'sha256:' + digest.hexdigest(), size
    with path.open('rb') as source:
        before = os.fstat(source.fileno())
        archive_hash, archive_bytes = hashed(source, 32 * 1024**3)
        source.seek(0)
        with tarfile.open(fileobj=source, mode='r:') as archive:
            members = {}
            for member in archive:
                require(time.monotonic() < deadline and len(members) < 8192, 'IMAGE_ARCHIVE_BUDGET')
                name = PurePosixPath(member.name)
                require(not name.is_absolute() and '..' not in name.parts and
                        member.name not in members and (member.isfile() or member.isdir()), 'IMAGE_ARCHIVE_MEMBER')
                members[member.name] = member
            def document(name):
                member = members.get(name)
                require(member is not None and member.isfile() and member.size <= 4 * 1024**2,
                        'IMAGE_DOCUMENT_MISSING_OR_OVERSIZE')
                with archive.extractfile(member) as stream:
                    return json.load(stream)
            def blob(descriptor):
                identity = descriptor['digest']
                require(re.fullmatch(r'sha256:[0-9a-f]{64}', identity), 'IMAGE_BLOB_DIGEST')
                member = members.get('blobs/sha256/' + identity[7:])
                require(member is not None and member.isfile() and member.size == descriptor['size'],
                        'IMAGE_BLOB_MISSING_OR_SIZE')
                with archive.extractfile(member) as stream:
                    require(hashed(stream, 8 * 1024**3)[0] == identity, 'IMAGE_BLOB_HASH')
                return member
            index = document('index.json')
            roots = {entry['digest']: entry for entry in index['manifests']}
            require(len(roots) == len(index['manifests']) and set(expected) <= set(roots) and
                    (allow_unselected_roots or set(roots) == set(expected)), 'IMAGE_ROOT_SET')
            results = []
            for identity in expected:
                manifest = document(blob(roots[identity]).name)
                selected = identity
                if 'manifests' in manifest:
                    candidates = [entry for entry in manifest['manifests'] if
                        entry.get('platform', {}).get('os') == 'linux' and
                        entry.get('platform', {}).get('architecture') == 'amd64']
                    require(len(candidates) == 1, 'IMAGE_PLATFORM_SELECTION')
                    selected = candidates[0]['digest']
                    manifest = document(blob(candidates[0]).name)
                config = document(blob(manifest['config']).name)
                require(config['os'] == 'linux' and config['architecture'] == 'amd64', 'IMAGE_PLATFORM')
                diff_ids = config['rootfs']['diff_ids']
                require(len(diff_ids) == len(manifest['layers']) <= 256, 'IMAGE_LAYER_COUNT')
                image_layers = []
                for descriptor, diff_id in zip(manifest['layers'], diff_ids):
                    key = descriptor['digest']
                    if key not in layers:
                        member = blob(descriptor)
                        media = descriptor['mediaType']
                        require(media in ('application/vnd.oci.image.layer.v1.tar+gzip',
                            'application/vnd.docker.image.rootfs.diff.tar.gzip',
                            'application/vnd.oci.image.layer.v1.tar'), 'IMAGE_LAYER_ENCODING')
                        with archive.extractfile(member) as stream:
                            if media.endswith(('+gzip', '.gzip')):
                                with gzip.GzipFile(fileobj=stream) as decoded:
                                    actual, size = hashed(decoded, max_expanded - expanded)
                            else:
                                actual, size = hashed(stream, max_expanded - expanded)
                        expanded += size
                        layers[key] = dict(digest=key, diff_id=actual, expanded_bytes=size,
                                           stored_bytes=member.size, media_type=media)
                    layer = layers[key]
                    require(layer['diff_id'] == diff_id and layer['stored_bytes'] == descriptor['size'] and
                            layer['media_type'] == descriptor['mediaType'], 'IMAGE_DIFF_ID_OR_DESCRIPTOR')
                    image_layers.append(key)
                results.append(dict(image=identity, selected_manifest=selected,
                    config=manifest['config']['digest'], platform='linux/amd64', layers=image_layers))
        after = os.fstat(source.fileno())
        stamp = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        require(stamp(before) == stamp(after) == stamp(path.stat()), 'IMAGE_ARCHIVE_CHANGED')
    return dict(schema=1, archive=str(path.resolve()), sha256=archive_hash[7:], bytes=archive_bytes,
        images=results, layers=list(layers.values()), unique_expanded_layer_bytes=expanded,
        unselected_roots_unverified=sorted(set(roots) - set(expected)),
        other_platforms_verified=False, installation_package=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--image', action='append', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    private_json(args.out, verify(args.archive, args.image))
    print('IMAGE_ARCHIVE_VERIFIED_NOT_INSTALLATION_PACKAGE')


if __name__ == '__main__':
    main()
