"""Independent bounded application observation against an explicit target acceptance contract."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from control.application_installed import Driver, load, state
from control.application_installed_api import API
from control.capture_native import require
from control.docker_cold import boot, digest
from control.docker_boot import selected
from control.publisher_cycle import CycleReader
from control.publisher_deadline import APPLICATION_SECONDS, bounded, remaining
from control.publisher_resume import Publisher
from scripts.control_ha_initial import Initial, read
from scripts.control_ha_initial_observer import ProjectionObservation
from scripts import control_ha_initial_notifications as notifications


def pins(manifest):
    for filename, expected in manifest['sources'].items():
        require(digest(filename) == expected,'APPLICATION_READER_SOURCE_CHANGED')
    for mapping in manifest['persistent']:
        info = Path(mapping['source']).stat()
        require([info.st_dev,info.st_ino] == mapping['identity'],'APPLICATION_READER_MAPPING_CHANGED')


def observe(contract_path, manifest_path, operation):
    start = time.monotonic()
    deadline = start+APPLICATION_SECONDS
    observer = ProjectionObservation(deadline)
    error = None
    try:
        result = _observe(contract_path, manifest_path, operation, start, deadline, observer)
    except BaseException as caught:
        error = caught
        raise
    finally:
        try:
            with bounded(deadline, 'READER_APPLICATION_DEADLINE'):
                observer.persist(operation)
        except BaseException:
            if error is None:
                raise
            error.add_note('APPLICATION_READER_OBSERVATION_EXPORT_FAILED '+json.dumps(observer.events))
    remaining(deadline, 1, 'READER_APPLICATION_DEADLINE')
    return result


def _observe(contract_path, manifest_path, operation, start, deadline, observer):
    with bounded(deadline,'READER_APPLICATION_DEADLINE'):
        manifest = read(manifest_path)
        pins(manifest)
        contract = load(contract_path)
        require(Path(operation) == selected(contract['runtime']),'APPLICATION_READER_SELECTED_OPERATION')
        binding = read(Path(operation)/'application-binding.json')
        require(binding == dict(schema=1,boot=boot(),manifest_sha256=digest(manifest_path),capture_lease=None),
                'APPLICATION_READER_COORDINATOR_BINDING')
        driver = Driver(contract,operation,deadline=deadline)
        require(manifest['runtime'] == contract['runtime'] and driver.plan['socket'] == contract['socket'],
                'APPLICATION_READER_RUNTIME')
        require(Path(operation,'application-complete.json').is_file(),'APPLICATION_READER_COORDINATOR_INCOMPLETE')
        containers = {}
        for role in ('postgres','console'):
            containers[role] = driver.container(role)
            require(containers[role] is not None,'APPLICATION_READER_CONTAINER_MISSING')
        ready = CycleReader(driver.api,driver.plan['publisher'],Path(operation),deadline=deadline)
        publisher = Publisher(driver.api,API(driver.plan['plugin_socket'],deadline=deadline),driver.plan['publisher'],ready)
        containers['publisher'] = publisher.observe()
        require(containers['publisher'] is not None,'APPLICATION_READER_PUBLISHER_NOT_READY')
        observed = driver.api.get('/containers/json?all=1')
        require({row['Id'] for row in observed} == {value['id'] for value in containers.values()},
                'APPLICATION_READER_UNEXPECTED_ENROLLMENT')
        driver.postgres(deadline=deadline)
        for proof in contract['acceptance'].get('native_queries',[]):
            require(set(proof) == {'path','query','result_sha256'} and proof['query'].lstrip().upper().startswith('SELECT ') and
                    ';' not in proof['query'] and len(proof['query']) <= 4096,'APPLICATION_READER_QUERY_CONTRACT')
            path = Path(proof['path'])
            require(not path.is_symlink() and path.is_file(),'APPLICATION_READER_DATABASE_PATH')
            with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=remaining(deadline,1)) as connection:
                connection.execute('PRAGMA query_only=ON')
                connection.execute('BEGIN')
                rows = connection.execute(proof['query']).fetchmany(1001)
                require(len(rows) <= 1000,'APPLICATION_READER_QUERY_LIMIT')
                require(hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest() == proof['result_sha256'],
                        'APPLICATION_READER_NATIVE_DATA')
        support = driver.support_observe(observer=observer, stage='application.support-initial')
        require(support is not None,'APPLICATION_READER_SUPPORT_MISSING')
        controller = Initial(driver.backend.registry,driver.backend)
        support_plan = controller.plan(driver.backend.selected_operation(driver.support))
        with driver.backend.source(support_plan).locked(observer=observer, stage='application.feed') as source:
            controller.selected(support_plan)
            require(support_plan['boot'] == boot(), 'APPLICATION_BOOT_CHANGED')
            current = driver.backend.store(driver.support,quiescent=False)
            source.verify(current,source.current_file(),active=True)
            require(source.feed_file() is not None,'APPLICATION_READER_FEED_MISSING')
            expected = source.normal(current,accepted=True)
            require(notifications.canonical(current['notifications'],now=time.time()) == expected,
                    'APPLICATION_READER_FEED_NOT_APPLIED')
            feeds = source.feed_history()
            feed = feeds[-1]['feed'] if feeds else source.notification_context()
            require(feed is not None and time.time() < feed['expires_at'],'APPLICATION_READER_FEED_EXPIRED')
            progress = contract['acceptance']['notification_progress']
            jobs = [value for name,value in current['notifications'].items() if name.startswith(notifications.PREFIX)]
            require(current['notifications'].get(notifications.CURSOR,{}).get('position',-1) >= progress['minimum_position'] and
                    len(jobs) == progress['jobs'],'APPLICATION_READER_NOTIFICATION_PROGRESS')
            archive = source.audit()
        driver.pages(deadline=deadline)
        automatic = read(Path(operation)/'installed-automatic-cycles.json')
        invocations = {}
        for unit in contract['collector_units']:
            timer = state(unit+'.timer')
            require((timer['UnitFileState'],timer['ActiveState'],timer['SubState']) == ('enabled','active','waiting'),
                    'APPLICATION_READER_TIMER')
            service = state(unit+'.service')
            require(service['Result'] == 'success' and service['ExecMainStatus'] == '0' and
                    service['ExecMainStartTimestampMonotonic'] != automatic['previous'][unit] and
                    service['InvocationID'], 'APPLICATION_READER_AUTOMATIC_INVOCATION')
            invocations[unit] = service
        require(driver.support_observe(observer=observer, stage='application.support-final') == support,
                'APPLICATION_READER_SUPPORT_INTERVAL')
        pins(manifest)
        require(Path(operation) == selected(contract['runtime']), 'APPLICATION_READER_SELECTED_OPERATION')
        require(read(Path(operation)/'application-binding.json') == binding and binding['boot'] == boot(),
                'APPLICATION_READER_COORDINATOR_BINDING')
        return dict(result='INSTALLED_APPLICATION_ACCEPTED',boot=boot(),containers=containers,support=support,
                    independent_observer_pid=os.getpid(),source_contract_sha256=digest(contract_path),
                    dynamic_invocations=invocations,archive=archive,capture_lease=None,
                    reader_elapsed_seconds=time.monotonic()-start,reader_limit_seconds=APPLICATION_SECONDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('contract','manifest','operation'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    require(os.geteuid() == 0,'APPLICATION_READER_ROOT_REQUIRED')
    print(json.dumps(observe(args.contract,args.manifest,args.operation),sort_keys=True))


if __name__ == '__main__':
    main()
