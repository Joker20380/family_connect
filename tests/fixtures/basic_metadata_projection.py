"""Read actual Android fixture snapshots through the pinned collector and disposable PG."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--environment', type=Path, required=True)
    parser.add_argument('--vm', type=Path, required=True)
    parser.add_argument('--remote-snapshots', default='/opt')
    args = parser.parse_args()
    assert args.remote_snapshots in ('/opt', '/opt/fc-metadata-traffic', '/opt/fc-metadata-traffic-final')
    os.umask(0o077)
    source = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(source), str(source / 'control_plane')]
    environment = json.loads(args.environment.read_text())
    assert environment['POSTGRES_HOST'] == '127.0.0.1' and environment['POSTGRES_PORT'] == '25432'
    assert environment['CONTROL_PLANE_MODE'] == 'synthetic'
    assert not any(os.environ.get(name) for name in ('FC_OWNER_CAPTURE_GATE', 'FC_PSEUDONYM_ALIASES'))
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o',
           'UserKnownHostsFile=' + str(args.vm / 'known_hosts'), '-i', str(args.vm / 'ssh-key'),
           '-p', '22228', 'root@127.0.0.1']

    def remote(command):
        return subprocess.run(ssh + [command], check=True, capture_output=True, timeout=30).stdout.decode().strip()

    assert remote('cat /etc/fc-disposable-vm') == 'fc-cold-vm-20261128'
    archive_sha = remote('sha256sum /opt/basic-source.zip').split()[0]
    assert len(archive_sha) == 64
    import psycopg
    from psycopg import sql
    with psycopg.connect(host='127.0.0.1', port=25432, user='fc_console', dbname='fc_console',
                          password=environment['POSTGRES_PASSWORD'], autocommit=True) as admin:
        assert admin.execute('SELECT version()').fetchone()[0].startswith('PostgreSQL 17.')
        assert not admin.execute("SELECT 1 FROM pg_database WHERE datname='fc_control_plane'").fetchall()
        if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname='fc_control_plane'").fetchall():
            admin.execute(sql.SQL('CREATE USER fc_control_plane PASSWORD {}').format(sql.Literal(environment['POSTGRES_PASSWORD'])))
        admin.execute('CREATE DATABASE fc_control_plane OWNER fc_control_plane')
    os.environ.update(environment, DJANGO_SETTINGS_MODULE='fc_control_plane.settings')
    import django
    django.setup()
    from django.core.management import call_command
    from django.template.loader import render_to_string
    from django.utils import timezone
    from apps.console.models import TechnicalMetadata, TechnicalMetadataSource
    from apps.console.technical_metadata import ingest, presentation
    from apps.console.inventory import SnapshotError
    from control_plane.collect_technical_metadata import collect
    call_command('migrate', verbosity=0, interactive=False)
    root = args.evidence / 'collector'
    root.mkdir(mode=0o700)
    local = root / '.local'
    local.mkdir(mode=0o700)
    script = root / 'apps/console/technical_metadata_collector.py'
    script.parent.mkdir(parents=True)
    shutil.copyfile(source / 'control_plane/apps/console/technical_metadata_collector.py', script)
    (local / 'inventory-hmac.key').write_bytes(secrets.token_bytes(32))
    config = dict(python='/opt/basic-python/bin/python', archive='/opt/basic-source.zip', archive_sha256=archive_sha)
    (local / 'technical-metadata-source.json').write_text(json.dumps(config))

    def reader(arguments, **kwargs):
        assert arguments[-2] == 'root@185.251.89.19'
        assert arguments[-1] == '/opt/basic-python/bin/python -I -B -'
        return subprocess.run(ssh + [arguments[-1]], **kwargs)

    documents = {}
    for disposition in ('sample', 'revoke'):
        remote('install -m 600 ' + args.remote_snapshots + '/' + disposition + '.sqlite /opt/apps/family_connect/friends-access/technical-metadata.sqlite')
        raw = collect(args.vm / 'known_hosts', base=root, run=reader)
        document = json.loads(raw)
        assert document['status'] == 'ok' and len(document['devices']) == 1
        documents[disposition] = document
        (args.evidence / (disposition + '-collected.json')).write_bytes(raw)
        assert ingest(document) == 1
        row = TechnicalMetadata.objects.get()
        assert row.processing_mode == 'automatic_basic' and row.policy_version == 'basic-2026-11-v1'
        assert row.observations == document['devices'][0]['observations']
        value = presentation(row, timezone.now(), TechnicalMetadataSource.objects.get())
        html = render_to_string('console/technical_metadata.html', dict(device=dict(technical=value)))
        assert 'Не собирается в basic' in html and 'basic-2026-11-v1' in html
        assert 'Город по IP' not in html and 'Радио' not in html
        if disposition == 'sample':
            original = json.loads((args.evidence / 'observations.json').read_text())[0]['rows'][0]
            assert row.observations == original['observations']
            assert row.consent == 'not_requested' and value['status'] == 'available'
            assert set(row.observations['profile']['values']) == {'os', 'os_version', 'app_version'}
            assert 'android_build_package' in html
            assert row.geoip is None or all(row.geoip.get(name) is None for name in ('city', 'region', 'country'))
        else:
            assert row.consent == 'revoked' and value['status'] == 'revoked' and row.observations == {}
            floor = (row.consent_epoch, row.sequence)
        (args.evidence / (disposition + '-panel.html')).write_text(html)
    delayed = dict(documents['sample'], observed_at=documents['revoke']['observed_at'])
    try:
        ingest(delayed)
    except SnapshotError:
        pass
    else:
        raise AssertionError('Delayed sample was not explicitly refused')
    row.refresh_from_db()
    assert row.consent == 'revoked' and row.observations == {} and (row.consent_epoch, row.sequence) == floor
    traffic = (args.evidence / 'traffic.json').exists()
    if traffic:
        rows = json.loads((args.evidence / 'traffic.json').read_bytes())
        assert {row['phase'] for row in rows} == {'sample-accepted', 'unavailable', 'rate', 'error', 'offline-revoke', 'revoke-delivered', 'late-sample-refused'}
        assert all(row['completed'] >= 6 and row['failed'] == 0 for row in rows)
    result = dict(authenticated_android=True, collector_archive_sha256=archive_sha,
                  collector_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                  pg_projection=True, rendered_panel_fragment=True, original_expiry_preserved=True,
                  revoke_floor_preserved=True, delayed_sample_rejected=True, vpn_traffic=traffic,
                  installed=False)
    (args.evidence / 'projection-result.json').write_text(json.dumps(result, sort_keys=True))
    print('AUTHENTICATED_COLLECTOR_PG_PANEL_PASS; VPN_TRAFFIC=' + str(traffic))


if __name__ == '__main__':
    main()
