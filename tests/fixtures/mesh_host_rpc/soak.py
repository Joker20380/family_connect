"""Accelerated RPC journal-only workload; not native business or production uptime."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[3])]
import test_mesh_host_rpc as fixture
from control import mesh_host_rpc as rpc


def outbound_soak(host, cycles):
    from scripts import mesh_rpc_outbound, mesh_runtime_history
    outbound = fixture.outbound.__wrapped__(host)
    ledger, peer = outbound
    sources = {str(Path(module.__file__).name): rpc.digest(Path(module.__file__).read_bytes())
               for module in (rpc, mesh_rpc_outbound, mesh_runtime_history)}
    started = time.monotonic()
    first = None
    maximum_active = 0
    for sequence in range(cycles):
        assert time.monotonic()-started < 1800, 'OUTBOUND_SOAK_TIME_BUDGET'
        record = fixture.outgoing_record(host, outbound, sequence)
        if first is None:
            first = record[1]['body']['id']
        if sequence % 1000 == 0:
            active = len(list((peer.root/'records/publications/rpc').iterdir()))
            maximum_active = max(maximum_active, active)
            assert active <= mesh_rpc_outbound.ACTIVE_LIMIT
        if sequence and sequence % 10000 == 0:
            print(json.dumps(dict(completed=sequence, elapsed=round(time.monotonic()-started, 2))), flush=True)
    verification = ledger.verify()
    with ledger.database() as connection:
        archived = connection.execute('SELECT count(*) FROM retired').fetchone()[0]
        assert connection.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    try:
        with ledger.session(first):
            raise AssertionError('OUTBOUND_RETIRED_REPLAY')
    except ValueError as error:
        assert str(error) == 'HISTORY_RETIRED_REPLAY'
    active = len(list((peer.root/'records/publications/rpc').iterdir()))
    assert archived+active == cycles and active <= mesh_rpc_outbound.ACTIVE_LIMIT
    result = dict(result='OUTBOUND_JOURNAL_SOAK_PASS', cycles=cycles, archived=archived, active=active,
        maximum_sampled_active=maximum_active, verification=verification, journal_bytes=ledger.path.stat().st_size,
        elapsed_seconds=round(time.monotonic()-started, 3), max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        sources=sources, workload='synthetic results; actual signed requests/receipts, files, archive/checkpoint and cleanup',
        assumed_requests_per_minute=10, equivalent_days=cycles/10/60/24, native_business_soak=False,
        actual_seven_day_production=False, production_writes=0)
    assert sources == {str(Path(module.__file__).name): rpc.digest(Path(module.__file__).read_bytes())
                       for module in (rpc, mesh_rpc_outbound, mesh_runtime_history)}
    rpc.atomic(host[2]/'outbound-result.json', rpc.canonical(result))
    print(json.dumps(result, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--cycles', type=int, default=100801)
    parser.add_argument('--outbound', action='store_true')
    arguments = parser.parse_args()
    assert 10081 <= arguments.cycles <= 200000
    arguments.root.mkdir(mode=0o700)
    host = fixture.host.__wrapped__(arguments.root)
    if arguments.outbound:
        outbound_soak(host, arguments.cycles)
        return
    node, key, root = host
    source_sha256 = rpc.digest(Path(rpc.__file__).read_bytes())
    node.dispatch(fixture.request(host, 'qualify'))
    effects = 0

    def journal_workload(action, payload):
        nonlocal effects
        if action == node.config['authorization']:
            return dict(result='AUTHORIZED', identity=payload['identity'], admission_sha256='b'*64,
                        request_sha256=rpc.digest(rpc.canonical(payload['request'])))
        assert action['mutating']
        effects += 1
        return dict(result='UNIT_EFFECT_APPLIED', operation=payload['operation'])

    node.invoke = journal_workload
    started = time.monotonic()
    first = None
    maximum_active = 0
    for sequence in range(arguments.cycles):
        assert time.monotonic()-started < 1200, 'SOAK_TIME_BUDGET'
        envelope = fixture.request(host, 'register', dict(operation='journal-soak-'+str(sequence)))
        response = node.dispatch(envelope)
        if first is None:
            first = envelope, response
        if sequence % 1000 == 0:
            with node.connection() as connection:
                active = connection.execute("SELECT count(*) FROM requests WHERE state='COMPLETED'").fetchone()[0]
            maximum_active = max(maximum_active, active)
            assert active <= rpc.ACTIVE_LIMIT
        if sequence and sequence % 10000 == 0:
            print(json.dumps(dict(completed=sequence, elapsed=round(time.monotonic()-started, 2))), flush=True)
    readback = node.dispatch(fixture.request(host, 'result', first[0]['body']['id']))
    assert readback['body']['result']['response'] == first[1]
    retired = rpc.signed(dict(first[0]['body'], id='9'*64, issued_at=int(time.time()),
                             deadline=int(time.time())+30), key)
    try:
        node.dispatch(retired)
    except ValueError as error:
        assert str(error) == 'HOST_RPC_SEQUENCE_RETIRED_NO_REPLAY'
    else:
        raise AssertionError('SOAK_RETIRED_SEQUENCE_REEXECUTED')
    checksum = hashlib.sha256()
    with node.connection() as connection:
        active = connection.execute("SELECT count(*) FROM requests WHERE state='COMPLETED'").fetchone()[0]
        total, archived, floor = connection.execute('SELECT requests,archived,high_water FROM checkpoint').fetchone()
        for position, request_id in connection.execute('SELECT position,id FROM archives ORDER BY position'):
            state, response, original = node.recorded(connection, request_id)
            assert state == 'COMPLETED'
            checksum.update(rpc.canonical(response))
        assert total == floor == effects == arguments.cycles
        assert total == archived+active and active <= rpc.ACTIVE_LIMIT
        assert connection.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    result = dict(result='JOURNAL_SOAK_PASS', cycles=effects, archived=archived, active=active,
        maximum_active=max(maximum_active, active), replay_floor=floor, archive_receipts_sha256=checksum.hexdigest(),
        elapsed_seconds=round(time.monotonic()-started, 3), max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        journal_bytes=(node.root/'requests.sqlite3').stat().st_size, source_sha256=source_sha256,
        workload='synthetic journal handlers; actual signed requests, SQLite, compression and receipts',
        assumed_requests_per_minute=10, equivalent_days=effects/10/60/24,
        native_business_soak=False, actual_seven_day_production=False, production_writes=0)
    assert rpc.digest(Path(rpc.__file__).read_bytes()) == source_sha256, 'SOAK_SOURCE_CHANGED'
    rpc.atomic(root/'result.json', rpc.canonical(result))
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
