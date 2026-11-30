import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid

import pytest

from scripts.control_ha_initial import Initial, read
from scripts.control_ha_initial_application import ApplicationSystem, collector_unit
from scripts.control_ha_initial_inputs import store as read_store
from scripts.control_ha_initial_notifications import CONTRACT, CURSOR, PREFIX
from tests.test_initial_support_system import target, observation


def test_native_automatic_collector_contends_with_explicit_observer(installed_source, monkeypatch):
    import fcntl
    import socket
    from scripts.control_ha_initial import serialized
    from scripts.control_ha_initial_observer import ProjectionObservation

    controller,backend,config,root,gate = installed_source
    plan = controller.prepare(config,uuid.uuid4().hex)
    accepted = backend.start_admission(plan['operation'])
    process = backend.process(plan)
    for index in range(2):
        backend.refresh_feed(plan['operation'])
        assert backend.ready(plan,process)
    before = backend.store(config,quiescent=False)
    assert before['notifications'][CURSOR]['position'] == 1
    assert len([name for name in before['notifications'] if name.startswith(PREFIX)]) == 1
    complete = Path(plan['root'],'complete.json').read_bytes()
    original_inputs = plan['inputs']
    barrier_path = root/'observer.sock'
    name = 'fc-initial-observer-'+plan['operation']
    barrier = socket.socket(socket.AF_UNIX)
    barrier.settimeout(10)
    barrier.bind(str(barrier_path))
    barrier.listen(1)
    try:
        fixture = json.loads((root/'fixture.json').read_bytes())
        fixture['observer_barrier'] = str(barrier_path)
        (root/'fixture.json').write_text(json.dumps(fixture))
        Path('/run/systemd/system',name+'.service').write_text(
            collector_unit(config,controller.registry,root/'config.json','bindings',fixture=True))
        Path('/run/systemd/system',name+'.timer').write_text(
            '[Timer]\nOnActiveSec=1\nOnUnitActiveSec=20\nAccuracySec=1\n')
        command('systemctl','daemon-reload')
        command('systemctl','start',name+'.timer')
        connection,_ = barrier.accept()
        connection.settimeout(5)
        with connection:
            assert connection.recv(32) == b'collector-locked'
            competing = uuid.uuid4().hex
            with pytest.raises(ValueError,match='^INITIAL_CONTROLLER_BUSY$'):
                controller.prepare(config,competing)
            assert not (controller.registry/competing).exists()
            source = backend.source(plan)
            previous_sequence = source.current_file()['document']['sequence']
            with pytest.raises(ValueError,match='^INITIAL_CONTROLLER_BUSY$'):
                with serialized(source.base):
                    pytest.fail('mutation must remain fail-fast')
            original = fcntl.flock
            released = []

            def synchronize(descriptor, flags):
                try:
                    return original(descriptor,flags)
                except BlockingIOError:
                    if not released:
                        released.append(True)
                        connection.sendall(b'release')
                    raise

            observer = ProjectionObservation(time.monotonic()+15)
            with monkeypatch.context() as patch:
                patch.setattr(fcntl,'flock',synchronize)
                result = backend.observe(plan,read(Path(plan['root'])/'request.json'),
                                         observer=observer,stage='native.support')
            assert released and result['process'] == process
            assert source.current_file()['document']['sequence'] > previous_sequence
        deadline = time.monotonic()+5
        while 'ActiveState=activating' in command('systemctl','show',name+'.service','-p','ActiveState'):
            assert time.monotonic() < deadline
            time.sleep(.02)
        state = command('systemctl','show',name+'.service','-p',
            'Result,ExecMainStatus,InvocationID,ExecMainStartTimestampMonotonic,User,Group,ProtectSystem,NoNewPrivileges')
        assert 'Result=success' in state and 'ExecMainStatus=0' in state
        assert 'ProtectSystem=strict' in state and 'NoNewPrivileges=yes' in state
        assert command('systemctl','is-active',name+'.timer').strip() == 'active'
        assert backend.process(plan) == process and backend.state(plan)['NRestarts'] == '0'
        assert Path(plan['root'],'complete.json').read_bytes() == complete
        assert controller.plan(plan['operation'])['inputs'] == original_inputs
        current = backend.store(config,quiescent=False)
        assert current['notifications'] == before['notifications']
        assert all(current['records'][key] == value for key,value in before['records'].items()
                   if key not in ('support-bindings','support-threads'))
        source = backend.source(plan)
        assert (source.root/'feed-floor.json').exists()
        assert list(source.root.glob('observation-*.json')) and list(source.root.glob('feed-observation-*.json'))
        assert controller.run(plan['operation']) == accepted
        observation(dict(case='automatic-projection-observer-contention',operation=plan['operation'],
            automatic_cycle=state,process=process,events=observer.events,mutation_refused=True,
            durable_jobs=1,complete_preserved=True,full_installation_accepted=False))
    finally:
        barrier.close()
        subprocess.run(['systemctl','stop',name+'.timer',name+'.service'],capture_output=True,timeout=30)
        for extension in ('.timer','.service'):
            Path('/run/systemd/system',name+extension).unlink(missing_ok=True)
        command('systemctl','daemon-reload')


def command(*arguments):
    return subprocess.check_output(arguments,stderr=subprocess.STDOUT,timeout=15,text=True)


@pytest.fixture
def installed_source(target):
    from control.capture_gate import initialize
    from control.friends.pseudonyms import DOMAINS, prepare, save
    from tests.test_initial_support_projections import peer
    controller,old_backend,config = target
    root = controller.registry.parent/'collectors'
    root.mkdir(mode=0o700)
    gate = initialize(root/'gate')
    save(root/'aliases.json',prepare({domain:[] for domain in DOMAINS},b'a'*32,legacy_key=b'b'*32))
    command('ssh-keygen','-q','-t','ed25519','-N','','-f',str(root/'reader'))
    host = Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().split()
    (root/'known_hosts').write_text('127.0.0.1 '+' '.join(host[:2])+'\n')
    (root/'known_hosts').chmod(0o600)
    (root/'fixture.json').write_text(json.dumps(dict(public=config['public'],peer=peer(1),
        aliases=str(root/'aliases.json'),created=int(time.time()))))
    exporter = root/'export.py'
    shutil.copyfile(Path(__file__).parent/'fixtures/initial_application_export.py',exporter)
    config['projection_source'] = dict(kind='restricted-ssh',host='127.0.0.1',key=str(root/'reader'),
        known_hosts=str(root/'known_hosts'),aliases=str(root/'aliases.json'),gate=str(gate.directory))
    config['application'] = dict(schema=CONTRACT,subscription_feed=str(Path(config['runtime'])/'subscription-feed.json'))
    (root/'config.json').write_text(json.dumps(config))
    (root/'config.json').chmod(0o600)
    authorization = Path('/root/.ssh/authorized_keys')
    authorization.parent.mkdir(mode=0o700,exist_ok=True)
    assert not authorization.is_symlink() and not authorization.parent.is_symlink()
    existed = authorization.exists()
    previous = authorization.read_bytes() if existed else b''
    if existed:
        assert authorization.stat().st_uid == 0 and not authorization.stat().st_mode & 0o077
    line = ('\nrestrict,command="'+config['python']+' -I -B '+str(exporter)+' '+config['source']+' '+
            str(root/'fixture.json')+'" '+(root/'reader.pub').read_text()).encode()
    with authorization.open('ab') as stream:
        stream.write(line)
        stream.flush()
        os.fsync(stream.fileno())
    if not existed:
        authorization.chmod(0o600)
    backend = ApplicationSystem(controller.registry)
    selected = Initial(controller.registry,backend)
    try:
        yield selected,backend,config,root,gate
    finally:
        diagnostic = subprocess.run(['ssh','-T','-i',str(root/'reader'),'-o','IdentitiesOnly=yes',
            '-o','BatchMode=yes','-o','ConnectTimeout=5','-o','StrictHostKeyChecking=yes',
            '-o','UserKnownHostsFile='+str(root/'known_hosts'),'root@127.0.0.1','support-bindings'],
            capture_output=True,timeout=10,text=True)
        print('INITIAL_SYNTHETIC_SSH_DIAGNOSTIC '+json.dumps(dict(status=diagnostic.returncode,
                                                               stderr=diagnostic.stderr[-4096:])))
        assert authorization.read_bytes() == previous+line
        if existed:
            authorization.write_bytes(previous)
        else:
            authorization.unlink()


def test_native_installed_first_bindings_ipc_feed_automatic_cycles_and_repeat(installed_source):
    controller,backend,config,root,gate = installed_source
    plan = controller.prepare(config,uuid.uuid4().hex)
    with gate.drain(1):
        with pytest.raises(ValueError,match='INITIAL_COLLECTOR_REFUSED_75'):
            backend.start_admission(plan['operation'])
    assert backend.process(plan) is None
    accepted = backend.start_admission(plan['operation'])
    process = backend.process(plan)
    complete = Path(plan['root'],'complete.json').read_bytes()
    jobs_before = backend.store(config,quiescent=False)['records']
    assert 'existing-proof' in jobs_before
    names = []
    try:
        for action in ('bindings','feed'):
            name = 'fc-initial-fixture-'+action+'-'+plan['operation']
            names.append(name)
            Path('/run/systemd/system',name+'.service').write_text(
                collector_unit(config,controller.registry,root/'config.json',action,fixture=True))
            Path('/run/systemd/system',name+'.timer').write_text('[Timer]\nOnActiveSec='+
                ('1' if action == 'bindings' else '6')+'\nOnUnitActiveSec=20\nAccuracySec=1\n')
        command('systemctl','daemon-reload')
        for name in names:
            command('systemctl','start',name+'.timer')
        deadline = time.monotonic()+155
        while True:
            current = backend.store(config,quiescent=False)
            jobs = [value for name,value in current['notifications'].items() if name.startswith(PREFIX)]
            if current['notifications'].get(CURSOR,{}).get('position') == 1 and len(jobs) == 1:
                break
            assert time.monotonic() < deadline, 'APPLICATION_AUTOMATIC_FEED_DEADLINE'
            time.sleep(.25)
        assert jobs[0]['message_id'] is None
        assert jobs[0]['reason'] == 'identity_missing_at_capture'
        assert current['records']['existing-proof'] == jobs_before['existing-proof']
        assert controller.run(plan['operation']) == accepted
        assert backend.process(plan) == process and Path(plan['root'],'complete.json').read_bytes() == complete
        assert backend.state(plan)['NRestarts'] == '0'
        cycles = {}
        for name in names:
            state = command('systemctl','show',name+'.service','-p','Result,ExecMainStatus,InvocationID,ExecMainStartTimestampMonotonic')
            assert 'Result=success' in state and 'ExecMainStatus=0' in state
            assert command('systemctl','is-active',name+'.timer').strip() == 'active'
            cycles[name] = state
        observation(dict(case='installed-initial-feed',operation=plan['operation'],process=process,
                         stable_complete_sha256=hashlib.sha256(complete).hexdigest(),automatic_cycles=cycles,
                         durable_jobs=1,cursor=1,recipient_delivery_qualified=False,full_installation_accepted=False))
    finally:
        for name in names:
            diagnostic = subprocess.run(['journalctl','-u',name+'.service','--no-pager','-o','cat','-n','30'],
                                        capture_output=True,timeout=10,text=True)
            print('INITIAL_SYNTHETIC_COLLECTOR_DIAGNOSTIC '+json.dumps(dict(unit=name,
                state=command('systemctl','show',name+'.service','-p','Result,ExecMainStatus,InvocationID'),
                stdout=diagnostic.stdout[-8192:])))
            subprocess.run(['systemctl','stop',name+'.timer',name+'.service'],capture_output=True,timeout=30)
            for extension in ('.timer','.service'):
                Path('/run/systemd/system',name+extension).unlink(missing_ok=True)
        command('systemctl','daemon-reload')
    retained_history = controller.history(plan)
    retained_data = backend.store(config,quiescent=False)
    for role in ('support','mailbox'):
        command('systemctl','stop',backend.unit(plan,role))
    linked = controller.prepare(config,uuid.uuid4().hex,predecessor=plan['operation'])
    assert linked['inputs'] == plan['inputs']
    successor = backend.start_admission(linked['operation'])
    assert successor['observed']['process'] != process
    assert controller.history(plan) == retained_history
    resumed = backend.store(config,quiescent=False)
    assert resumed['records']['existing-proof'] == retained_data['records']['existing-proof']
    assert resumed['notifications'][CURSOR] == retained_data['notifications'][CURSOR]
    assert sorted(name for name in resumed['notifications'] if name.startswith(PREFIX)) == [PREFIX+'event:synthetic-payment-01']
    assert controller.run(linked['operation']) == successor
    observation(dict(case='installed-feed-linked-controller',operation=linked['operation'],
        predecessor=plan['operation'],same_boot=True,ordinary_boot=False,durable_jobs=1,
        original_anchors_preserved=True,prior_receipts_unchanged=True,full_installation_accepted=False))
