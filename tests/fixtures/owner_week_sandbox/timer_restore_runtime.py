"""Exact native timer schedules in the existing isolated systemd fixture."""

import json
import contextlib
import copy
import io
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, '/code')
sys.path.insert(0, '/')
from timer_cases import Case, child, control, save, ROOT, UNITS, RENEWAL, DIRECTORY, frozen_constant
from scripts import owner_week_timer_coordination as coordination


def accept(case, kind):
    case.connection, unused = case.server.accept()
    assert case.connection.recv(100).decode() == kind


def inactive(case, unit):
    deadline = time.monotonic() + 15
    while case.namespace['tc_state'](unit)['MainPID'] != '0':
        assert time.monotonic() < deadline
        threading.Event().wait(.01)


def held_case(label):
    case = Case(label, native_schedule=True)
    accept(case, 'directory')
    case.release()
    accept(case, 'renewal')
    assert case.namespace['tc_state'](DIRECTORY+'.timer')['ActiveState'] == 'inactive'
    case.launch()
    assert case.writer_observed.wait(10)
    case.release()
    case.join()
    assert case.outcome['returned'], case.outcome
    save(case.root/'held-independent.json', case.read())
    namespace = case.namespace
    stage = namespace['cr_json'](case.audit/'staged.json')
    namespace['durable_json'](case.audit/'rebind-prestate.private.json', namespace['cr_stamp'](timers=stage['timers']))
    namespace['durable_json'](case.audit/'consumers-rebound.json', namespace['cr_stamp'](result='CONSUMERS_REBOUND',
        boundary='INERT_SWITCH_OUTSIDE_RESTORE_QUALIFICATION'))
    for path in stage['dropins'].values():
        filename=Path(path)
        filename.parent.mkdir()
        filename.write_text('[Service]\n')
        filename.chmod(0o644)
    control('daemon-reload')
    return case


def restore(case):
    source=frozen_constant('/frozen/fc_consumer_recovery.py','RESTORE')
    source=coordination.render_finish(source)
    source=source[source.index('restore=[unit for unit in CR_TIMERS'):]
    namespace=case.namespace
    namespace['original']=namespace['cr_json'](case.audit/'rebind-prestate.private.json')
    namespace['P']['plan']['renewal_operation']='INERT_PKI_BOUNDARY'
    namespace['P']['renewal_receipt_sha256']='0'*64
    namespace['audit']=case.audit
    with contextlib.redirect_stdout(io.StringIO()):
        exec(source,namespace)


def final_read(case):
    output=io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(coordination.restored_readback_source(),case.namespace)
    observed=json.loads(output.getvalue())
    coordination.verify_restored(observed,case.namespace['P']['plan']['operation'],case.namespace['P']['plan']['_sha256'])
    return observed


def main():
    UNITS.mkdir(parents=True, exist_ok=True)
    case = held_case('exact-schedules-confirmation')
    try:
        restore(case)
        save(case.root/'restored-before-start.json', final_read(case))
        accept(case, 'directory')
        case.release()
        accept(case, 'renewal')
        try:
            case.read(True)
        except RuntimeError as error:
            assert str(error) == 'TC_RESTORE_CONFIRMATION_PENDING_WRITER', str(error)
            save(case.root/'pending.json', dict(error=str(error), states={unit:case.namespace['tc_state'](unit)
                for unit in [RENEWAL+'.service', RENEWAL+'.timer', DIRECTORY+'.timer']},
                definitions={unit:(UNITS/unit).read_text() for unit in (RENEWAL+'.timer',DIRECTORY+'.timer')}))
        else:
            raise AssertionError('active renewal must not be a restored-state PASS')
        observed=threading.Event()
        original_idle=case.namespace['tc_idle']
        def watch_idle(unit):
            value=original_idle(unit)
            if unit==RENEWAL+'.service' and not value:observed.set()
            return value
        case.namespace['tc_idle']=watch_idle
        results={}
        def reader():
            try:results['value']=final_read(case)
            except Exception as error:results['error']=str(error)
        worker=threading.Thread(target=reader)
        worker.start()
        assert observed.wait(10)
        assert worker.is_alive()
        case.release()
        worker.join(25)
        assert not worker.is_alive() and 'error' not in results, results
        save(case.root/'restored-after-renewal.json', results['value'])
        rejected=[]
        for defect in ('foreign-operation','foreign-boot','inactive','changed-binding','reversed-order','effects','over-budget'):
            value=copy.deepcopy(results['value'])
            if defect=='foreign-operation':value['ordered_confirmation']['before']['operation']='foreign'
            elif defect=='foreign-boot':value['ordered_confirmation']['after']['boot_id']='foreign'
            elif defect=='inactive':value['timers'][DIRECTORY+'.timer']['ActiveState']='inactive'
            elif defect=='changed-binding':value['ordered_confirmation']['before']['bindings']['timers-held']['sha256']='1'*64
            elif defect=='reversed-order':value['ordered_confirmation']['after']['monotonic_ns']=0
            elif defect=='effects':value['confirmation_interval']['effects']=True
            else:value['confirmation_interval']['end_ns']+=20000000000
            try:coordination.verify_restored(value,case.namespace['P']['plan']['operation'],case.namespace['P']['plan']['_sha256'])
            except Exception as error:rejected.append(dict(defect=defect,error=str(error)))
            else:raise AssertionError('acceptance allowed '+defect)
        save(case.root/'acceptance-negatives.json',rejected)
        control('stop',DIRECTORY+'.timer')
        try:final_read(case)
        except RuntimeError as error:
            assert str(error)=='TC_RESTORED_STATE_UNKNOWN', str(error)
            save(case.root/'unconfirmed-inactive.json',dict(error=str(error)))
        else:raise AssertionError('foreign inactive timer accepted')
    finally:
        case.close()
    for timer,label in ((DIRECTORY,'directory'),(RENEWAL,'renewal')):
        lost=held_case('exact-schedules-lost-'+label+'-ack')
        try:
            original_run=lost.namespace['run']
            def lose_start(arguments,timeout=25):
                result=original_run(arguments,timeout)
                if arguments==['systemctl','start',timer+'.timer']:
                    raise RuntimeError('TEST_LOST_START_ACK')
                return result
            lost.namespace['run']=lose_start
            try:restore(lost)
            except RuntimeError as error:assert str(error)=='TEST_LOST_START_ACK'
            else:raise AssertionError('lost ACK accepted')
            assert not (lost.audit/('timer-'+label+'-start.ack.json')).exists()
            if label=='directory':assert not (lost.audit/'timer-renewal-start.intent.json').exists()
            assert not (lost.audit/'timers-restored.json').exists()
            try:final_read(lost)
            except (RuntimeError,FileNotFoundError) as error:save(lost.root/'refused.json',dict(error=str(error)))
            else:raise AssertionError('incomplete restore accepted')
        finally:
            lost.close()
    save(ROOT/'summary.json', dict(result='PASS', real_automatic_starts=True,
        cases=['before automatic start','pending during real renewal','independent confirmation after finally',
               'unconfirmed inactive refused','lost directory start ACK','lost renewal start ACK',
               'incomplete restore refused; no next effect','seven acceptance negatives'],
        substitutions=['private user manager','inert controller body','offline route/PKI and inert SWITCH receipt',
                       'exact finish suffix; prerequisite PKI already outside this test'],
        production_mutations=0, physical_acceptance=False))


if __name__ == '__main__':
    if len(sys.argv) > 1:
        raise SystemExit(child(sys.argv[2], sys.argv[3]))
    main()
