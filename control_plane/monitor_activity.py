"""One read-only SSH pass counting live connections; imports only counts and city totals."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))
from control.capture_gate import Busy, Gate
from control.friends import geoip
from control_plane.apps.console.collector import ACTIVE_SOURCES
from control_plane.collect_inventory import ssh_command


def regions(peers, database, sampled_at):
    """Addresses exist only in this frame; the result holds totals per city and provider."""
    totals = Counter()
    for transport in ('AWG', 'TCP'):
        for address in peers[transport] or ():
            place = database.lookup(address, origin='authenticated_awg_peer', sampled_at=sampled_at)
            if place['reason'] in ('known_vpn_exit', 'non_public_address'):
                continue
            totals[transport, place['country'], place['region'], place['city'], place['organization']] += 1
    return [dict(zip(('transport', 'country', 'region', 'city', 'organization'), key), clients=value)
            for key, value in totals.items()]


def refresh_database(root, now=None):
    """Monthly DB-IP Lite release, tried at most once a day; the previous set stays on failure."""
    now = now or datetime.now(timezone.utc)
    marker = root / 'last-attempt'
    version = now.strftime('%Y-%m')
    current = json.loads((root / 'current.json').read_text())['version'] if (root / 'current.json').exists() else ''
    if current >= version or now.day < 3 or marker.exists() and time.time() - marker.stat().st_mtime < 86400:
        return
    marker.touch()
    from scripts.update_geoip import update
    try:
        update(root, version)
    except Exception:
        print('CITY_DATABASE_UPDATE_FAILED', file=sys.stderr)


def cycle(compose, known_hosts, geoip_root, run=subprocess.run):
    program = (BASE / 'apps/console/activity_collector.py').read_text()
    results = {}
    for source in ACTIVE_SOURCES:
        try:
            reply = run(ssh_command(source, known_hosts), capture_output=True, check=True, timeout=45,
                input=(program + f'\nprint(json.dumps(collect_activity({source!r})))\n').encode())
            document = json.loads(reply.stdout)
            if len(reply.stdout) > 1_000_000 or document['source'] != source:
                raise ValueError('Invalid activity document')
            database = geoip.Database(geoip_root)
            try:
                document['regions'] = regions(document.pop('peers'), database, database.now)
            finally:
                database.close()
            run(['docker', 'compose', '-f', str(compose / 'compose.yaml'), '--env-file', str(compose / '.env'),
                 'exec', '-T', 'console', 'python', 'manage.py', 'import_activity'],
                input=json.dumps(document).encode(), capture_output=True, check=True, timeout=30)
            results[source] = 'IMPORTED'
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            results[source] = 'FAILED'
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compose', type=Path, required=True, help='Installed control_plane directory with compose.yaml')
    parser.add_argument('--known-hosts', type=Path, required=True)
    parser.add_argument('--geoip', type=Path, required=True, help='Local DB-IP Lite directory')
    parser.add_argument('--lock', type=Path, required=True)
    args = parser.parse_args()
    descriptor = os.open(args.lock, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # An open recovery capture closes admission; skip this pass instead of racing it.
            with Gate(os.environ.get('FC_CONTROL_CAPTURE_GATE')).operation():
                results = cycle(args.compose, args.known_hosts, args.geoip)
            refresh_database(args.geoip)
        except (BlockingIOError, Busy):
            print('SKIPPED_BUSY')
            return 0
    print(json.dumps(results))
    return int('FAILED' in results.values())


if __name__ == '__main__':
    raise SystemExit(main())
