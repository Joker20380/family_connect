"""Two controlled full cadences and one stalled cycle in a synthetic Engine fixture."""
import json
import multiprocessing
import os
from pathlib import Path
import time

from application_readback import independent_cycle
from control.publisher_cycle import CycleReader
from control.publisher_resume import Publisher
from docker_authz_checks import API


def observe(name, socket, binding, case, row, responses, event, output):
    assert event.wait(60), 'CADENCE_PHASE_SIGNAL_TIMEOUT'
    started = time.monotonic()
    existing = set(case.glob('publisher-cycle-*.json'))
    error = None
    try:
        if name == 'adapter':
            CycleReader(API(socket), binding, case, deadline=started+55)(row)
        else:
            independent_cycle(socket, binding, case, row, responses, deadline=started+55)
    except ValueError as caught:
        error = str(caught)
    results = [json.loads(path.read_bytes()) for path in set(case.glob('publisher-cycle-*.json'))-existing]
    own = [result for result in results if result['observer_pid'] == os.getpid()]
    assert len(own) == 1, 'CADENCE_OBSERVATION_RECEIPT'
    output.send(dict(reader=name, started=started, elapsed=time.monotonic()-started,
                     error=error, observations=own))
    output.close()


def qualify(engine, socket, binding, case, row, responses):
    data = case / 'data'
    context = multiprocessing.get_context('fork')
    baseline = Publisher(None, None, binding, None).result(row)
    results = []
    try:
        for work, stalled in ((6, False), (9, False), (9, True)):
            prior = (data / 'cadence-ready').read_bytes() if (data / 'cadence-ready').exists() else None
            (data / 'cadence').write_text(str(work))
            event = context.Event()
            workers = []
            channels = []
            for name in ('adapter', 'independent'):
                receive, send = context.Pipe(duplex=False)
                process = context.Process(target=observe, args=(name, socket, binding, case, row, responses, event, send))
                process.start()
                send.close()
                workers.append(process)
                channels.append(receive)
            try:
                phase_deadline = time.monotonic()+35
                while True:
                    marker = data / 'cadence-ready'
                    raw = marker.read_bytes() if marker.exists() else None
                    if raw and raw != prior:
                        trigger = int(raw)
                        phase_mtime = marker.stat().st_mtime_ns / 1e9
                        signalled = time.monotonic()
                        assert 0 <= time.time()-phase_mtime < .5, 'CADENCE_PHASE_NOT_ADVERSE'
                        if stalled:
                            (data / 'stall').touch()
                        event.set()
                        break
                    assert time.monotonic() < phase_deadline, 'CADENCE_PHASE_NOT_REACHED'
                    time.sleep(.01)
                observations = []
                result_deadline = signalled+50
                for process, channel in zip(workers, channels):
                    assert channel.poll(max(0, result_deadline-time.monotonic())), 'CADENCE_READER_OVERRUN'
                    result = channel.recv()
                    observations.append(result)
                    process.join(max(0, result_deadline-time.monotonic()))
                    assert process.exitcode == 0
                    assert 0 <= result['started']-signalled < .5, 'CADENCE_READER_LATE_START'
                    for observation in result['observations']:
                        assert observation['samples'][0]['marker']['value'] == trigger, 'CADENCE_FIRST_SAMPLE_PHASE'
                        assert observation['contract']['observation_window_seconds'] == 45
                        assert observation['contract']['sample_max_age_seconds'] == 15
                        if stalled:
                            assert result['error'] == 'PUBLISHER_CYCLE_NOT_ADVANCING_DEADLINE'
                            assert not observation['accepted'] and 45 <= result['elapsed'] < 47
                        else:
                            assert result['error'] is None and observation['accepted']
                            gap = observation['samples'][1]['marker']['value']-trigger
                            assert work+10 <= gap < 45 and work+9 <= result['elapsed'] < 45
                current = engine.json('GET', '/containers/' + row['Id'] + '/json')
                assert Publisher(None, None, binding, None).result(current) == baseline
                assert current['RestartCount'] == 0 and current['State']['StartedAt'] == row['State']['StartedAt']
                results.append(dict(work_seconds=work, sleep_seconds=10, stalled=stalled,
                    phase_marker=trigger, phase_mtime=phase_mtime, signalled_monotonic=signalled,
                    readers=observations, stable_result=True, unchanged_start=True))
                (case / 'cadence-results.json').write_text(json.dumps(results, indent=2))
            finally:
                for process in workers:
                    if process.is_alive():
                        process.terminate()
                        process.join(5)
                for channel in channels:
                    channel.close()
    finally:
        (data / 'stall').unlink(missing_ok=True)
        (data / 'cadence').unlink(missing_ok=True)
    return results
