import hashlib
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import time
import uuid

import pytest

from scripts.control_ha_initial import Initial, SCHEMA, read
from scripts.control_ha_initial_system import System


def observation(value):
    destination=os.environ.get('FC_INITIAL_OBSERVATIONS')
    if destination:
        raw=json.dumps(value,sort_keys=True)+'\n'
        assert len(raw)<=16384
        with Path(destination).open('a') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())


@pytest.fixture
def target(monkeypatch):
    if os.geteuid()!=0 or os.environ.get('FC_INITIAL_SYSTEM_FIXTURE')!='1':
        pytest.skip('explicit isolated root/systemd qualification required')
    account=pwd.getpwnam('fc-initial-test')
    root=Path('/run')/('fc-initial-fixture-'+uuid.uuid4().hex)
    root.mkdir(mode=0o755)
    source=root/'source'
    source.mkdir(mode=0o755)
    repository=Path(__file__).resolve().parents[1]
    for name in ('scripts','messenger','provisioning','control'):
        shutil.copytree(repository/name,source/name,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache'))
    for path in source.rglob('*'):
        if not path.is_symlink():
            os.chown(path,0,0)
            path.chmod(0o755 if path.is_dir() else 0o644)
    archive=root/'candidate.pyz'
    shutil.copyfile(os.environ['FC_TEST_SUPPORT_ARCHIVE'],archive)
    archive.chmod(0o644)
    registry=root/'registry'
    registry.mkdir(mode=0o700)
    control=root/'control'
    control.mkdir(mode=0o755)
    data=root/'data'
    data.mkdir(mode=0o700)
    os.chown(data,account.pw_uid,account.pw_gid)
    interpreter=os.environ['FC_TEST_SUPPORT_PYTHON']
    code=('import sys,os;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
          'from messenger.store import Store;from messenger.relay import Spool;from control.capture_gate import initialize;'
          'import RNS;root=Path(sys.argv[2]);key=os.urandom(32);'
          'store=Store(root/"store",key,create=True);public=store.chat_identity().get_public_key().hex();'
          'store._put("existing-proof",{"preserve":"nonempty-existing-business-data"});store._db.commit();store.close();'
          '(root/"key").write_bytes(key);(root/"key").chmod(0o600);'
          '(root/"mailbox").mkdir(mode=0o700);(root/"mailbox/rns").mkdir(mode=0o700);'
          '(root/"mailbox/rns/config").write_bytes(b"[reticulum]\\nshare_instance = No\\nenable_transport = No\\n[logging]\\nloglevel = -1\\n[interfaces]\\n");'
          '(root/"mailbox/rns/config").chmod(0o600);RNS.Identity().to_file(str(root/"mailbox/relay.identity"));'
          '(root/"mailbox/relay.identity").chmod(0o600);spool=Spool(root/"mailbox/spool");spool.close();'
          'initialize(root/"gate");(root/"runtime").mkdir(mode=0o700);print(public)')
    public=subprocess.check_output([interpreter,'-I','-B','-c',code,str(source),str(data)],
                                   user=account.pw_uid,group=account.pw_gid,text=True).strip()
    configuration=dict(schema=SCHEMA,python=interpreter,source=str(source),archive=str(archive),
                       uid=account.pw_uid,gid=account.pw_gid,store=str(data/'store'),key=str(data/'key'),public=public,
                       mailbox=str(data/'mailbox'),gate=str(data/'gate'),runtime=str(data/'runtime'),
                       snapshot=str(data/'runtime/snapshot.json'),control=str(control),
                       projection_source=dict(kind='isolated-synthetic',identity=uuid.uuid4().hex),
                       custody=dict(scope='isolated-synthetic',public_sha256=hashlib.sha256(bytes.fromhex(public)).hexdigest()))
    backend=System(registry)
    controller=Initial(registry,backend)
    try:
        yield controller,backend,configuration
    finally:
        for path in registry.glob('*/plan.json'):
            plan=read(path)
            for role in ('support','mailbox'):
                unit=backend.unit(plan,role)
                diagnostics=subprocess.run(['journalctl','-u',unit,'--no-pager','-o','cat','-n','20'],
                                           capture_output=True,timeout=5,text=True)
                print('INITIAL_SYNTHETIC_UNIT_DIAGNOSTIC '+json.dumps(dict(operation=plan['operation'],
                      role=role,state=backend.state(plan,role),stderr=diagnostics.stdout[-4096:])))
                subprocess.run(['systemctl','stop','--no-block',unit],capture_output=True,timeout=5)
                deadline=time.monotonic()+8
                while backend.state(plan,role)['MainPID']!='0' and time.monotonic()<deadline:
                    time.sleep(.1)
                if backend.state(plan,role)['MainPID']!='0':
                    subprocess.run(['systemctl','kill','--signal=SIGKILL',unit],capture_output=True,timeout=5)
                (Path('/run/systemd/system')/unit).unlink(missing_ok=True)
        subprocess.run(['systemctl','daemon-reload'],capture_output=True,timeout=5)


@pytest.mark.parametrize('lost_response',[None,'start','authorize','consume'])
def test_native_initial_existing_inputs_and_lost_reply(target,monkeypatch,lost_response):
    controller,backend,configuration=target
    operation=uuid.uuid4().hex
    plan=controller.prepare(configuration,operation)
    assert 'existing-proof' in plan['inputs']['store']['records']
    if lost_response:
        original=getattr(backend,lost_response)

        def interrupted(*args):
            original(*args)
            raise RuntimeError('INITIAL_INJECTED_REPLY_LOSS')

        monkeypatch.setattr(backend,lost_response,interrupted)
        with pytest.raises(RuntimeError,match='INITIAL_INJECTED_REPLY_LOSS'):
            controller.run(operation)
        monkeypatch.setattr(backend,lost_response,original)
    accepted=controller.run(operation)
    pid=backend.process(plan)
    mailbox=backend.mailbox(plan)
    complete=(Path(plan['root'])/'complete.json').read_bytes()
    assert accepted['result']=='INITIAL_SUPPORT_COMPLETE'
    assert mailbox['closed_before_publication'] and mailbox['root_owned_manifest']
    assert mailbox['ticket']['schema']==SCHEMA
    assert not any(name in mailbox for name in ('owner_exit_verified','old_binding'))
    assert controller.run(operation)==accepted
    assert backend.process(plan)==pid
    assert backend.mailbox(plan)['ticket']==mailbox['ticket']
    assert (Path(plan['root'])/'complete.json').read_bytes()==complete
    assert backend.observe(plan,read(Path(plan['root'])/'request.json'))==accepted['observed']
    assert backend.state(plan)['NRestarts']=='0'
    assert backend.state(plan,'mailbox')['NRestarts']=='0'
    assert all(path.name!='failed.json' for path in Path(plan['root']).iterdir())
    observation(dict(case='initial-response-loss',boundary=lost_response,operation=operation,
                     archive_sha256=plan['inputs']['archive_sha256'],process=pid,
                     history=controller.history(plan),mailbox_process=mailbox['ticket']['process'],
                     no_restart=True,stable_complete=True,existing_business_proof_preserved=True))


def test_native_missing_input_has_no_systemd_effect(target):
    controller,backend,configuration=target
    original=Path(configuration['key'])
    before=Path(configuration['store'],'history.sqlite').read_bytes()
    configuration=dict(configuration,key=str(original.with_name('missing-key')))
    with pytest.raises(FileNotFoundError):
        controller.prepare(configuration,uuid.uuid4().hex)
    assert not list(controller.registry.glob('*/plan.json'))
    assert Path(configuration['store'],'history.sqlite').read_bytes()==before


def test_native_guarded_admission_under_private_controller_umask(target):
    controller,backend,configuration=target
    snapshot=seed_projections(target)
    operation=uuid.uuid4().hex
    previous=os.umask(0o077)
    try:
        plan=controller.prepare(configuration,operation)
        snapshot['sequence']=2
        publish(target,plan,snapshot)
        accepted=controller.run(operation)
        process=backend.process(plan)
        complete=(Path(plan['root'])/'complete.json').read_bytes()
        assert controller.run(operation)==accepted
        assert backend.process(plan)==process
        assert (Path(plan['root'])/'complete.json').read_bytes()==complete
    finally:
        os.umask(previous)
    assert backend.control(plan).stat().st_mode & 0o777 == 0o755
    for name in ('authority.json','mailbox.json'):
        assert (backend.control(plan)/name).stat().st_mode & 0o777 == 0o644
    assert (Path(plan['root'])/'complete.json').stat().st_mode & 0o777 == 0o600
    assert backend.state(plan)['NRestarts']=='0'
    assert backend.state(plan,'mailbox')['NRestarts']=='0'
    observation(dict(case='initial-private-controller-umask',operation=operation,process=process,
                     stable_complete=True,no_restart=True,guarded_admission=True))


@pytest.mark.parametrize('restricted', ['control','parent'])
def test_native_inaccessible_control_refuses_before_plan_without_repair(target,restricted):
    controller,backend,configuration=target
    control=Path(configuration['control'])
    blocked=control if restricted=='control' else control.parent
    before=Path(configuration['store'],'history.sqlite').read_bytes()
    blocked.chmod(0o700)
    try:
        with pytest.raises(ValueError,match='INITIAL_CONTROL_UID_READ_REFUSED'):
            controller.prepare(configuration,uuid.uuid4().hex)
        assert not list(controller.registry.glob('*/plan.json'))
        assert blocked.stat().st_mode & 0o777 == 0o700
        assert Path(configuration['store'],'history.sqlite').read_bytes()==before
    finally:
        blocked.chmod(0o755)


@pytest.mark.parametrize('fault',['key','public','spool','owner'])
def test_native_input_refusal_preserves_existing_data(target,fault):
    controller,backend,configuration=target
    database=Path(configuration['store'],'history.sqlite')
    before=database.read_bytes()
    if fault=='key':
        Path(configuration['key']).write_bytes(b'wrong key for native fixture!!!!!'[:32])
    elif fault=='public':
        configuration=dict(configuration,public='ab'*64)
    elif fault=='spool':
        Path(configuration['mailbox'],'spool/spool.sqlite').rename(Path(configuration['mailbox'],'saved-spool.sqlite'))
    else:
        os.chown(database,0,0)
    with pytest.raises((ValueError,FileNotFoundError)):
        controller.prepare(configuration,uuid.uuid4().hex)
    assert not list(controller.registry.glob('*/plan.json'))
    assert database.read_bytes()==before


def test_native_linked_continuation_keeps_typed_initial_history(target):
    controller,backend,configuration=target
    previous=uuid.uuid4().hex
    prior=controller.prepare(configuration,previous)
    controller.run(previous)
    history=controller.history(prior)
    with pytest.raises(ValueError,match='INITIAL_UID_WRITER_CENSUS'):
        controller.prepare(configuration,uuid.uuid4().hex)
    for role in ('support','mailbox'):
        subprocess.run(['systemctl','stop',backend.unit(prior,role)],check=True,timeout=15)
    operation=uuid.uuid4().hex
    plan=controller.prepare(configuration,operation,predecessor=previous)
    result=controller.run(operation)
    assert result['result']=='INITIAL_SUPPORT_COMPLETE'
    assert controller.history(prior)==history
    assert plan['generation']!=prior['generation']
    assert plan['predecessor']['history']==history
    assert backend.process(plan)!=read(Path(prior['root'])/'complete.json')['observed']['process']
    observation(dict(case='linked-same-boot',previous=previous,operation=operation,
                     history=controller.history(plan),prior_history_unchanged=True,
                     old_process=read(Path(prior['root'])/'complete.json')['observed']['process'],
                     new_process=backend.process(plan),ordinary_boot=False))


def test_native_boot_entrypoint_repeat_keeps_process_and_complete(target):
    controller,backend,configuration=target
    result=controller.admit_boot(configuration)
    plan=controller.plan(result['operation'])
    process=backend.process(plan)
    retained=controller.history(plan)
    assert controller.admit_boot(configuration)==result
    assert controller.history(plan)==retained
    assert backend.process(plan)==process
    observation(dict(case='boot-entrypoint-repeat',operation=plan['operation'],process=process,
                     history=controller.history(plan),ordinary_boot=False))


def seed_projections(target):
    controller,backend,configuration=target
    seed=('import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
          'from provisioning.support_worker import SupportStore,SupportOwner;import RNS,time;config=json.loads(sys.argv[2]);'
          'store=SupportStore(config["store"],Path(config["key"]).read_bytes(),create=False);'
          'peer=RNS.Identity.from_file(str(Path(config["mailbox"])/"relay.identity"));'
          'devices=[dict(pseudonym="1"*64,device="2"*32,public=RNS.Identity().get_public_key().hex(),state="verified")];'
          'expiry=int(time.time())+110;'
          'snapshot=dict(schema=1,sequence=1,expires_at=expiry,sender_public=config["public"],devices=devices,node=dict('
          'host="127.0.0.1",port=41990,public_key=peer.get_public_key().hex(),expires_at=expiry));'
          'SupportOwner(store,config["public"]).update(snapshot);store.close();print(json.dumps(snapshot))')
    raw=subprocess.check_output([configuration['python'],'-I','-B','-c',seed,configuration['source'],json.dumps(configuration)],
                                user=configuration['uid'],group=configuration['gid'],timeout=10)
    return json.loads(raw)


def publish(target,plan,snapshot):
    from scripts.control_ha_initial_projection_source import Source
    from scripts.control_ha_initial_inputs import store
    controller,backend,configuration=target
    with Source(controller.registry,plan).locked() as source:
        current=store(configuration['store'],configuration['key'],configuration['public'],configuration['uid'],quiescent=False)
        source.synthetic(snapshot,current)


def test_native_existing_projection_refresh_repeat_and_linked(target):
    import RNS
    from copy import deepcopy
    from scripts.control_ha_initial_inputs import store
    controller,backend,configuration=target
    snapshot=seed_projections(target)
    operation=uuid.uuid4().hex
    plan=controller.prepare(configuration,operation)
    snapshot['sequence']=2
    publish(target,plan,snapshot)
    result=controller.run(operation)
    process=backend.process(plan)
    complete=(Path(plan['root'])/'complete.json').read_bytes()
    current=store(configuration['store'],configuration['key'],configuration['public'],configuration['uid'],quiescent=False)
    before=plan['inputs']['store']['records']
    changed=sorted(name for name,value in before.items() if current['records'].get(name)!=value)
    assert changed==['support-bindings','support-threads']
    assert current['records']['identity']==before['identity']
    assert current['records']['existing-proof']==before['existing-proof']
    original=deepcopy(snapshot['devices'][0])
    added=dict(pseudonym='3'*64,device='4'*32,public=RNS.Identity().get_public_key().hex(),state='verified')
    updates=[[original,added],[original],[dict(original,state='revoked')],[original],
             [dict(original,public=RNS.Identity().get_public_key().hex())],[original],
             [dict(original,state='revoked')],[]]
    for sequence,devices in enumerate(updates,3):
        snapshot.update(sequence=sequence,devices=devices)
        publish(target,plan,snapshot)
        assert controller.run(operation)==result
        assert backend.process(plan)==process
        assert (Path(plan['root'])/'complete.json').read_bytes()==complete
    final=store(configuration['store'],configuration['key'],configuration['public'],configuration['uid'],quiescent=False)
    pins=final['projections']['support-threads']
    assert pins[original['pseudonym']]['blocked']=='revoked'
    assert pins[added['pseudonym']]['public']==added['public']
    history=controller.history(plan)
    for role in ('support','mailbox'):
        subprocess.run(['systemctl','stop',backend.unit(plan,role)],check=True,timeout=15)
    linked=controller.prepare(configuration,uuid.uuid4().hex,predecessor=operation)
    assert linked['inputs']==plan['inputs']
    controller.run(linked['operation'])
    assert controller.history(plan)==history
    observation(dict(case='existing-projection-refresh',result='PASS',operation=operation,linked=linked['operation'],
                     changed_records=changed,nonempty_pins_preserved=True,sticky_blocks_and_reason_changes=True,
                     complete_unchanged=True,history=history,application_installation_accepted=False))


@pytest.mark.parametrize('fault',['business-change','business-delete','pin-delete','pin-change','unblock','unwitnessed','accepted-rollback'])
def test_native_dead_predecessor_drift_not_accepted_as_new_baseline(target,fault):
    controller,backend,configuration=target
    snapshot=seed_projections(target)
    snapshot['sequence']=2
    snapshot['devices'][0]['state']='revoked'
    plan=controller.prepare(configuration,uuid.uuid4().hex)
    publish(target,plan,snapshot)
    controller.run(plan['operation'])
    history=controller.history(plan)
    for role in ('support','mailbox'):
        subprocess.run(['systemctl','stop',backend.unit(plan,role)],check=True,timeout=15)
    code=('import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from messenger.store import Store;'
          'config=json.loads(sys.argv[2]);fault=sys.argv[3];store=Store(config["store"],Path(config["key"]).read_bytes(),create=False);'
          '\nwith store._lock,store._db:\n'
          ' if fault=="business-change":store._put("existing-proof",{"changed":True})\n'
          ' elif fault=="business-delete":store._db.execute("DELETE FROM records WHERE id=?",("existing-proof",))\n'
          ' elif fault=="unwitnessed":\n'
          '  value=store._get("support-bindings");value["sequence"]+=1;store._put("support-bindings",value)\n'
          ' elif fault=="accepted-rollback":\n'
          '  for name,value in json.loads(sys.argv[4]).items():store._put(name,value)\n'
          ' else:\n'
          '  pins=store._get("support-threads");pin=pins["1"*64]\n'
          '  if fault=="pin-delete":del pins["1"*64]\n'
          '  elif fault=="pin-change":pin["device"]="5"*32\n'
          '  else:pin["blocked"]=None\n'
          '  store._put("support-threads",pins)\n'
          'store.close()')
    subprocess.run([configuration['python'],'-I','-B','-c',code,configuration['source'],json.dumps(configuration),fault,
                    json.dumps(plan['inputs']['store']['projections'])],
                   user=configuration['uid'],group=configuration['gid'],check=True,timeout=10)
    successor=uuid.uuid4().hex
    with pytest.raises(ValueError,match='INITIAL_EXISTING_DATA_CHANGED|INITIAL_PROJECTION_UNWITNESSED_CHANGE|INITIAL_ACCEPTED_PROJECTION_ROLLBACK'):
        controller.prepare(configuration,successor,predecessor=plan['operation'])
    assert not (controller.registry/successor/'plan.json').exists()
    assert controller.history(plan)==history


def test_native_final_readback_covers_ipc_refresh(target,monkeypatch):
    controller,backend,configuration=target
    snapshot=seed_projections(target)
    plan=controller.prepare(configuration,uuid.uuid4().hex)
    snapshot['sequence']=2
    publish(target,plan,snapshot)
    controller.run(plan['operation'])
    ready=backend.ready
    def replaced(plan,process):
        result=ready(plan,process)
        snapshot['sequence']=999
        path=Path(configuration['snapshot'])
        path.write_text(json.dumps(snapshot))
        return result
    monkeypatch.setattr(backend,'ready',replaced)
    with pytest.raises(ValueError,match='INITIAL_PROJECTION_SOURCE|INITIAL_PROJECTION_UNWITNESSED_CHANGE'):
        controller.run(plan['operation'])


def test_native_collector_child_obeys_explicit_capture_gate(target):
    from control.capture_gate import initialize
    from control.friends.pseudonyms import DOMAINS, prepare, save
    controller,backend,configuration=target
    source=controller.registry.parent/'collector-inputs'
    source.mkdir(mode=0o700)
    gate=initialize(source/'gate')
    for name in ('key','known_hosts'):
        (source/name).write_text('synthetic unused because gate is closed\n')
        (source/name).chmod(0o600)
    aliases=prepare({domain:[] for domain in DOMAINS},b'a'*32,legacy_key=b'b'*32)
    save(source/'aliases.json',aliases)
    configuration['projection_source']=dict(kind='restricted-ssh',host='127.0.0.1',key=str(source/'key'),
        known_hosts=str(source/'known_hosts'),aliases=str(source/'aliases.json'),gate=str(gate.directory))
    plan=controller.prepare(configuration,uuid.uuid4().hex)
    with gate.drain(1):
        with pytest.raises(ValueError,match='INITIAL_COLLECTOR_REFUSED_75'):
            backend.refresh(plan)
    assert not list(controller.registry.glob('projection-*/publication-*.json'))
    assert not Path(configuration['snapshot']).exists()
    assert backend.process(plan) is None
