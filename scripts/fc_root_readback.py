"""Independent offline reader for bounded root observations, never a pending-receipt editor."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(reference):
    raw = Path(reference['path']).read_bytes()
    require(digest(raw) == reference['sha256'], 'EVIDENCE_HASH')
    require('bytes' not in reference or len(raw) == reference['bytes'], 'EVIDENCE_SIZE')
    return raw


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(raw), dict(path=str(Path(path).resolve()), bytes=len(raw), sha256=digest(raw))


def normalized(value):
    return sorted(value, key=lambda row: json.dumps(row, sort_keys=True))


def mapping(row):
    return normalized([dict(type=mount['Type'], source=mount['Source'], destination=mount['Destination'],
                            rw=mount['RW']) for mount in row['Mounts']])


def configuration(row):
    value = {key: row.get(key) for key in ('Id', 'Name', 'Image', 'Path', 'Args', 'Config', 'HostConfig',
                                         'Storage', 'GraphDriver')}
    value['Mounts'] = normalized(row['Mounts'])
    value['Networks'] = {name: {key: endpoint.get(key) for key in
        ('NetworkID', 'Aliases', 'IPAMConfig', 'Links', 'DriverOpts')}
        for name, endpoint in row['NetworkSettings']['Networks'].items()}
    return value


def reconcile_original(original, before):
    matched = {}
    for row in original:
        require(set(row) == {'id', 'name', 'image', 'running', 'pid', 'parent', 'restart', 'mounts'},
                'ORIGINAL_SCHEMA_REQUIRES_REVIEW')
        require(re.fullmatch('[0-9a-f]{12}|[0-9a-f]{64}', row['id']) is not None, 'ORIGINAL_ID_FORM')
        candidates = [identifier for identifier in before if identifier.startswith(row['id'])]
        require(len(candidates) == 1 and candidates[0] not in matched, 'ORIGINAL_ID_AMBIGUOUS_OR_MISSING')
        identifier = candidates[0]
        current = before[identifier]
        actual = dict(name=current['Name'], image=current['Image'], restart=current['HostConfig']['RestartPolicy'],
                      parent=current['HostConfig']['CgroupParent'], mounts=mapping(current),
                      running=current['State']['Running'])
        for field, value in actual.items():
            recorded = normalized(row[field]) if field == 'mounts' else row[field]
            require(recorded == value, 'ORIGINAL_FIELD_MISMATCH:' + identifier + ':' + field)
        matched[identifier] = dict(original_id=row['id'], recorded_fields='MATCH',
                                  full_historical_id='MATCH' if len(row['id']) == 64 else 'UNKNOWN')
    require(matched.keys() == before.keys(), 'ORIGINAL_OBJECT_SET')
    return matched


def verify(session):
    session = Path(session).resolve()
    request, request_ref = load(session / 'request.private.json')
    receipt, receipt_ref = load(session / 'root-evidence/root-observation.private.json')
    require(receipt['euid'] == 0 and receipt['request'] == request and
            receipt['request_sha256'] == request_ref['sha256'], 'AUTHENTICATED_REQUEST_BINDING')
    read(request['helper'])
    for reference in receipt['artifacts']:
        read(reference)
    contract = json.loads(read(request['contract']))
    manifest = json.loads(read(request['manifest']))
    require(manifest['deployment_contract']['contract'] == request['contract'], 'MANIFEST_BINDING')
    references = {name: json.loads(read(reference)) for name, reference in contract['references'].items()}
    before = {row['Id']: row for row in references['before']}
    after = {row['Id']: row for row in references['after']}
    pre_rows, pre_ref = load(session / 'before-root-containers.private.json')
    post_rows, post_ref = load(session / 'after-root-containers.private.json')
    pre, post = ({row['Id']: row for row in rows} for rows in (pre_rows, post_rows))
    require(len(before) == len(after) == len(pre_rows) == len(post_rows) == len(pre) == len(post) == 207 and
            before.keys() == after.keys() == pre.keys() == post.keys(), 'CURRENT_ID_SET')
    for identifier in before:
        require(configuration(before[identifier]) == configuration(after[identifier]) ==
                configuration(pre[identifier]) == configuration(post[identifier]), 'CURRENT_CONFIGURATION:' + identifier)
        require(pre[identifier]['State']['StartedAt'] == post[identifier]['State']['StartedAt'],
                'APPLICATION_RESTARTED:' + identifier)
    active, excluded, stops = set(contract['active'].values()), set(contract['excluded']), set(contract['authorized_stops'])
    require(len(active) == 3 and len(excluded) == 30 and len(stops) == 14 and stops <= excluded,
            'COHORT')
    for rows in (after, pre, post):
        require({identifier for identifier, row in rows.items() if
                 row['State']['Running'] or row['State']['Restarting']} == active, 'RUNNING_SET')
    require({identifier for identifier, row in before.items() if row['State']['Running']} == active | stops,
            'AUTHORIZED_STOPS')
    original = json.loads(read(receipt['original_inventory']['artifact']))
    matched = reconcile_original(original['containers'], before)
    backings = []
    protected = references['root_pending']['remaining_FC_scope']['backing']
    require(len(receipt['backing']) == len(protected) == 5 and
            {row['reference'] for row in receipt['backing']} == {row['reference'] for row in protected}, 'BACKING_SET')
    for expected in protected:
        row = next(value for value in receipt['backing'] if value['reference'] == expected['reference'])
        info = row['before']
        require(info == row['after'] and info['path'] == expected['path'] and 'errno' not in info and
                row['findmnt']['returncode'] == 0 and (stat.S_ISREG(info['mode']) or stat.S_ISDIR(info['mode'])),
                'BACKING_OBSERVATION:' + row['reference'])
        consumers = sorted(alias for alias, identifier in contract['active'].items()
                           if any(mount['Source'] == info['path'] for mount in post[identifier]['Mounts']))
        require(consumers == sorted(expected['consumers']), 'BACKING_CONSUMERS')
        mountinfo = json.loads((session / 'root-evidence' / (row['reference'] + '-findmnt.stdout.private')).read_bytes())
        require(len(mountinfo['filesystems']) == 1 and mountinfo['filesystems'][0]['maj:min'] ==
                str(os.major(info['device'])) + ':' + str(os.minor(info['device'])), 'BACKING_FILESYSTEM')
        backings.append(dict(reference=row['reference'], consumers=consumers, current=info,
                             historical_identity='UNKNOWN', current_mapping='MATCH'))
    require(all(command.get('returncode') == 0 for command in receipt['commands']), 'LAUNCH_QUERY_FAILED')
    sources, sources_ref = load(session / 'launch-source-readback-verified.private.json')
    stage = Path(request['staging_root'])
    for row in post.values():
        for mount in row['Mounts']:
            source = Path(mount['Source'])
            require(stage != source and source not in stage.parents and stage not in source.parents,
                    'STAGING_MOUNT_OVERLAP')
    for source in sources['files']:
        require('errno' not in source, 'LAUNCH_SOURCE_UNREADABLE')
        raw = read(source['artifact'])
        require(str(stage).encode() not in raw and stage.name.encode() not in raw, 'STAGING_LAUNCH_REFERENCE')
    watch = receipt['watch']
    require(all('read_errno' not in row and 'coverage' not in row for row in watch), 'WATCH_READ_INCOMPLETE')
    missing = {row['path'] for row in watch if row.get('errno')}
    require(missing == {'/var/spool/cron/atjobs', '/etc/rc.local', '/root/.config/systemd/user'} and
            all(row.get('errno') in (None, 2) for row in watch), 'WATCH_SCOPE_UNEXPECTED_ERROR')
    for row in watch:
        if 'artifact' in row:
            raw = read(row['artifact'])
            require(str(stage).encode() not in raw and stage.name.encode() not in raw, 'STAGING_WATCH_REFERENCE')
    effective = (session / 'root-evidence/systemd-effective.stdout.private').read_text()
    path_units = []
    for block in effective.split('\n\n'):
        fields = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
        if fields.get('Id', '').endswith('.path') and fields.get('ActiveState') == 'active':
            paths = re.findall(r'(/[^\n]+?) \([A-Za-z]+\)', fields.get('Paths', ''))
            require(paths, 'PATH_UNIT_UNPARSED')
            for value in paths:
                watched = Path(value)
                require(stage != watched and watched not in stage.parents and stage not in watched.parents,
                        'STAGING_WATCH_ANCESTOR')
            path_units.append(dict(unit=fields['Id'], paths=paths))
    historical_fields = set.intersection(*(set(row) for row in original['containers']))
    unknown = [label for label, fields in (
        ('original.commands', {'Path', 'Args'}),
        ('original.full_configuration', {'Config', 'HostConfig'}),
        ('original.filesystem_identities', {'backing_identities'})) if not fields <= historical_fields]
    if any(row['full_historical_id'] == 'UNKNOWN' for row in matched.values()):
        unknown.append('original.full_container_ids')
    return dict(schema='fc-root-successor-readback-v1', contract=request['contract'], manifest=request['manifest'],
        request=request_ref, root_observation=receipt_ref, before=pre_ref, after=post_ref,
        launch_sources=sources_ref, recorded_original_fields='MATCH', original_correspondence=matched,
        current_full_configuration='MATCH_207', authorized_stops=14, active=3, inactive=204,
        excluded=30, previously_inactive_excluded=16, backing=backings,
        staging=dict(mount_overlap=False, configured_reference_matches=0, active_path_units=path_units,
                     source_files=len(sources['files']), watch_entries=len(watch), absent_optional_paths=sorted(missing),
                     scope='Configured system units/cron and referenced custom launchers; not arbitrary daemon behavior'),
        historical_unknown=unknown, input_gate_closed=not unknown,
        gate_reason='EXACT_HISTORICAL_FIELDS_NOT_RECORDED' if unknown else 'VERIFIED',
        installation_package=False, production_action=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    result = verify(args.session)
    descriptor = os.open(args.out, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({key: result[key] for key in ('active', 'inactive', 'excluded', 'authorized_stops',
                                                'input_gate_closed', 'historical_unknown')}))


if __name__ == '__main__':
    main()
