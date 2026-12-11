import hashlib
import json
import os
from pathlib import Path
import pwd
import secrets
import shutil
import subprocess
import sys
import time
import uuid

import pytest
import RNS

from control import application_legacy as legacy
from scripts import control_ha_owner_transition as preparation
from scripts import control_ha_support_resume as resume
from scripts import control_ha_support_replace as replacement
from scripts import control_ha_support_observe as observer
from scripts.control_ha_initial import read, save
from scripts.control_ha_mailbox_control import sha
from scripts.control_ha_support_witness import sha as document_sha
from test_control_ha_support_replace import service
from test_control_ha_legacy_support import installed, wait_for, install_collector_sources
from test_control_ha_support_handoff import run
from test_control_ha_owner_transition import proposed_target

ROOT = Path(__file__).resolve().parents[1]


def wait_clean_unit_exit(manager, accepted_pid, seconds=15):
    deadline = time.monotonic()+seconds
    while True:
        raw = subprocess.check_output([*manager.command, 'show', manager.unit,
            '--property=MainPID,ExecMainPID,ExecMainCode,ExecMainStatus'], text=True, timeout=10)
        state = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
        if state == dict(MainPID='0', ExecMainPID=str(accepted_pid), ExecMainCode='1', ExecMainStatus='0'):
            return state
        assert time.monotonic() < deadline, dict(reason='CLEAN_PREDECESSOR_EXIT_NOT_OBSERVED', state=state)
        time.sleep(.01)


def test_clean_exit_wait_does_not_accept_pid_disappearance_alone(monkeypatch):
    from types import SimpleNamespace
    observations = iter(['MainPID=0\nExecMainPID=42\nExecMainCode=0\nExecMainStatus=0\n',
                         'MainPID=0\nExecMainPID=42\nExecMainCode=1\nExecMainStatus=0\n'])
    calls = []
    def observe(arguments, **options):
        calls.append(arguments)
        return next(observations)
    monkeypatch.setattr(subprocess, 'check_output', observe)
    manager = SimpleNamespace(command=['systemctl', '--user'], unit='owned-fixture.service')
    assert wait_clean_unit_exit(manager, 42)['ExecMainCode'] == '1'
    assert len(calls) == 2


@pytest.mark.parametrize('pid,code,status', [(41, 1, 0), (42, 2, 15), (42, 1, 1)])
def test_clean_exit_wait_preserves_exact_pid_and_success_requirements(monkeypatch, pid, code, status):
    from types import SimpleNamespace
    monkeypatch.setattr(subprocess, 'check_output', lambda *args, **kwargs:
        f'MainPID=0\nExecMainPID={pid}\nExecMainCode={code}\nExecMainStatus={status}\n')
    manager = SimpleNamespace(command=['systemctl', '--user'], unit='owned-fixture.service')
    with pytest.raises(AssertionError, match='CLEAN_PREDECESSOR_EXIT_NOT_OBSERVED'):
        wait_clean_unit_exit(manager, 42, seconds=0)


class Remote:
    lost = None
    crash = None
    actions = []

    def __init__(self, path):
        self.path = Path(path)
        self.plan = read(path)

    def call(self, action, payload=None):
        home = Path(os.environ['FC_TEST_LEGACY_SSH'])
        nonce = secrets.token_hex(32)
        command = ['ssh', '-T', '-p', '43123', '-i', str(home/'client'), '-oIdentitiesOnly=yes', '-oBatchMode=yes',
            '-oStrictHostKeyChecking=yes', '-oUserKnownHostsFile='+str(home/'known_hosts'),
            pwd.getpwuid(os.getuid()).pw_name+'@127.0.0.1']
        request = dict(action=action, payload=payload, nonce=nonce, plan=self.plan['plan'])
        if self.crash == 'before-'+action:
            os._exit(91)
        if self.lost == action:
            Remote.lost = None
            command.append('qualification-drop-'+action)
        result = subprocess.run(command, input=json.dumps(request), capture_output=True, text=True, timeout=20)
        if result.returncode == 75 and not result.stdout:
            raise TimeoutError('QUALIFICATION_SSH_REPLY_LOST_AFTER_EFFECT')
        assert result.returncode in (0, 78), result.stderr[-2048:]
        response = json.loads(result.stdout)
        assert response['nonce'] == nonce and response['controller_uid'] == os.geteuid()
        if result.returncode:
            raise ValueError(response['error'])
        self.actions.append(action)
        if self.crash == 'after-'+action:
            os._exit(91)
        return response


@pytest.fixture
def native(service, tmp_path, monkeypatch, request):
    if not os.environ.get('FC_TEST_LEGACY_SSH'):
        pytest.skip('explicit loopback OpenSSH/native process qualification required')
    assert tmp_path.is_relative_to(Path(os.environ['FC_TEST_LEGACY_SSH']))
    manager, plan, root, data = service
    selection = getattr(request, 'param', True)
    variant = selection.get('variant') if isinstance(selection, dict) else None
    directory = tmp_path/'remote'
    directory.mkdir(mode=0o700)
    (directory/'control-runtime').mkdir(mode=0o700)
    (directory/'scripts').mkdir(mode=0o700)
    generation_source = directory/'scripts/control_ha_mailbox_generation.py'
    shutil.copyfile(ROOT/'scripts/control_ha_mailbox_generation.py', generation_source)
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])/('fc-legacy-'+uuid.uuid4().hex[:8])
    runtime.mkdir(mode=0o700)
    for name in ('responses', 'ready'):
        (runtime/name).mkdir(mode=0o700)
    public = plan['old_argv'][plan['old_argv'].index('--sender-public')+1]
    save(directory/'allowed.json', [public, RNS.Identity().get_public_key().hex()])
    save(directory/'manifest.json', dict(schema=1, support_public=public, generation=secrets.token_hex(32),
        owner_binding_sha256=document_sha(plan['old_binding']), replacement_plan_sha256=sha(root/'plan.json')))
    interpreter = os.environ['FC_TEST_SUPPORT_PYTHON']
    arguments = [interpreter, '-I', '-B', str(ROOT/'tests/fixtures/legacy_mailbox_process.py'), '--root', str(runtime),
                 '--manifest', str(directory/'manifest.json'), '--allowed', str(directory/'allowed.json'), '--owner', str(os.getuid())]
    unit = 'fc-ha-mailbox-handoff-test-'+uuid.uuid4().hex+'.service'
    fragment = Path(os.environ['XDG_RUNTIME_DIR'])/'systemd/user'/unit
    fragment.write_text('[Service]\nType=simple\nRestart=no\nUMask=0077\n'
        'Environment=FC_TEST_PTRACER_ANY=1 FC_TEST_CONTROL_READY='+str(runtime/'ready')+'\n'
        'ExecStart='+' '.join(arguments)+'\n')
    control = directory/'control.json'
    sources = {str(ROOT/name):sha(ROOT/name) for name in
        ('tests/fixtures/mailbox_startup.py', 'tests/fixtures/legacy_mailbox_process.py', 'scripts/control_ha_mailbox_startup.py',
         'scripts/control_ha_mailbox_generation.py', 'scripts/control_ha_mailbox_control.py')}
    sources[str(generation_source)] = sha(generation_source)
    save(control, dict(schema=1, unit=unit, user=True, manifest=str(directory/'manifest.json'),
        argv=arguments, restart_argv=arguments, files={str(fragment):sha(fragment)}, sources=sources,
        interpreter=str(Path(interpreter).resolve()), interpreter_sha256=sha(Path(interpreter).resolve()),
        runtime=str(directory/'control-runtime'), response_directory=str(runtime/'responses'), wakeup_directory=str(runtime/'ready'),
        uid=os.getuid(), gid=os.getgid()))
    channel = directory/'channel.json'
    save(channel, dict(plan=str(control), entry=str(ROOT/'tests/fixtures/legacy_ssh_endpoint.py')))
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True, capture_output=True)
    subprocess.run(['systemctl', '--user', 'start', unit], check=True, capture_output=True)
    wait_for(lambda: (runtime/'control.sock').exists())
    remote = Remote(channel)
    monkeypatch.setattr(legacy, 'Channel', Remote)
    monkeypatch.setattr(preparation.handoff, 'SSHMailbox', Remote)
    try:
        if isinstance(selection, dict) and selection.get('snapshot'):
            public = plan['new_argv'][plan['new_argv'].index('--sender-public')+1]
            expires = int(time.time())+110
            save(data/'unused-snapshot', dict(schema=1, sequence=1, expires_at=expires, sender_public=public,
                devices=[], node=dict(host='127.0.0.1', port=9, public_key=public, expires_at=expires)))
        assert run(root, remote) == 'HANDOFF_OPEN_CAPTURE_DENIED'
        manager.call('kill', '--signal=SIGTERM', '--kill-whom=main', manager.unit)
        wait_clean_unit_exit(manager, read(root/'accepted.json')['binding']['pid'])
        instrument_resume(monkeypatch)
        predecessor = directory/'predecessor'
        if variant is not None:
            install_collector_sources(Path(plan['baseline']),
                mandatory=variant == replacement.admission.MANDATORY_COLLECTOR_BASELINE)
        previous = resume.prepare(root, predecessor, data/'predecessor', baseline_variant=variant)
        manifest = dict(read(directory/'manifest.json'), generation=secrets.token_hex(32),
            owner_binding_sha256=document_sha(previous['old_binding']), replacement_plan_sha256=sha(predecessor/'plan.json'))
        advanced = remote.call('legacy-transition', dict(previous=str(control), manifest=manifest))
        save(predecessor/'predecessor-reclosure.json', advanced['reclosure'])
        save(predecessor/'channel.json', dict(plan=advanced['plan'], entry=advanced['entry']))
        channel = predecessor/'channel.json'
        remote = Remote(channel)
        assert resume.Resume(predecessor, remote).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
        root = predecessor
        seed = directory/'seed.py'
        receipt = directory/'seed.done'
        seed.write_text('import sys,time,RNS\nfrom pathlib import Path\nfrom messenger.codec import pack,unpack,address\n'
            'from provisioning import support_worker\nframe=sys._getframe()\n'
            'while frame is not None and frame.f_code is not support_worker.main.__code__:frame=frame.f_back\n'
            'assert frame is not None\nowner=frame.f_locals["owner"]\nnow=int(time.time())\n'
            'item=dict(device="1"*32,pseudonym="1"*64,public=None,version=1,state="active",paid_until=now+3600,grace_until=None,last_event_id=None,device_revoked=False,invited=True,support_sender=owner.chat.public.hex())\n'
            'feed=dict(schema=1,cursor=-1,anchor=None,position=0,position_hash="a"*64,highwater=0,baseline_count=0,observed_at=now,expires_at=now+110,subscriptions=[item],events=[])\n'
            'owner.notifications.ingest(feed,now=now)\n'
            'event=dict(result="APPLIED",event_id="isolated-payment",event_type="payment",device="1"*32,version=2,occurred_at=now,position=1,prior=None,period_start=now,paid_until=now+7200,grace_until=None)\n'
            'owner.notifications.ingest(dict(feed,cursor=0,anchor="a"*64,position=1,position_hash="b"*64,highwater=1,events=[event]),now=now)\n'
            'owner.notifications.dispatch(now=now)\n'
            'with owner.capture_gate.operation():\n'
            ' sender=RNS.Identity()\n recipient=owner.store.chat_identity().get_public_key()\n'
            ' raw=pack(sender,recipient,"isolated legacy history")\n'
            ' message=unpack(raw,recipient=recipient,contacts={address(sender.get_public_key()):sender.get_public_key()})\n'
            ' assert owner.store.add(message,raw,outgoing=False)\n'
            f' Path({str(receipt)!r}).touch()\n')
        sys.remote_exec(int(manager.state()['MainPID']), str(seed))
        wait_for(receipt.exists)
        target = proposed_target(directory, data)
        prepared = directory/'prepared'
        registry = directory/'registry'
        registry.mkdir(mode=0o700)
        configuration = directory/'legacy-application.json'
        save(configuration, dict(schema='fc-legacy-application-v1', preparation=str(prepared), registry=str(registry),
            remote=dict(path=str(channel), sha256=sha(channel)),
            sources=legacy.source_pins(),
            collectors={kind:dict(unit='fc-lab-'+kind, python=interpreter, host='127.0.0.1', aliases=None,
                key=str(Path(os.environ['FC_TEST_LEGACY_SSH'])/'client'),
                known_hosts=str(Path(os.environ['FC_TEST_LEGACY_SSH'])/'known_hosts'),
                output=str(data/('unused-snapshot' if kind == 'bindings' else 'feed.json')))
                for kind in ('bindings', 'notifications')}))
        target_value = read(target)
        target_value['files']['configuration'] = dict(path=str(configuration), sha256=sha(configuration))
        save(target, target_value, replace=True)
        if selection and not isinstance(selection, dict):
            preparation.prepare(prepared, root, channel, target, baseline=None)
        operation = directory/'cold-operation'
        operation.mkdir(mode=0o700)
        save(operation/'plan.json', dict(old_boot='modeled-prior-boot'))
        yield dict(configuration=configuration, operation=operation, manager=manager, root=root, data=data,
                   remote=remote, mailbox_unit=unit, directory=directory, channel=channel,
                   variant=variant, selection=selection)
    finally:
        subprocess.run(['systemctl', '--user', 'stop', unit], check=True, capture_output=True, timeout=15)
        fragment.unlink()
        shutil.rmtree(str(fragment)+'.d', ignore_errors=True)
        subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True, capture_output=True)
        shutil.rmtree(runtime)


def clean_retirement(self, previous, target):
    proof = resume.absence(previous)
    assert proof['reason'] == 'CLEAN_UNIT_EXIT' and proof['service_empty']
    return dict(operation=str(self.operation), plan_sha256=sha(self.operation/'plan.json'), absence=proof,
                qualification='ACTUAL_CLEAN_PROCESS_EXIT_NOT_KERNEL_REBOOT')


def instrument_resume(monkeypatch):
    original = resume.prepare
    def prepare(*args, **kwargs):
        plan = original(*args, **kwargs)
        root = Path(plan['root'])
        interpreter = os.environ['FC_TEST_SUPPORT_PYTHON']
        content = (root/'support.conf').read_bytes().replace(('ExecStart='+interpreter).encode(),
            ('ExecStart='+interpreter+' -I -B '+str(ROOT/'tests/fixtures/support_ptracer.py')+' '+interpreter).encode())
        (root/'support.conf').write_bytes(content)
        plan['dropin_sha256'] = hashlib.sha256(content).hexdigest()
        (root/'plan.json').write_text(json.dumps(plan))
        return plan
    monkeypatch.setattr(resume, 'prepare', prepare)
    monkeypatch.setattr(legacy.Legacy, 'retired', clean_retirement)


@pytest.mark.parametrize('service', [True], indirect=True)
def test_real_ssh_transition_response_loss_and_repeat(native, monkeypatch):
    backend = legacy.Legacy(native['configuration'], native['operation'])
    monkeypatch.setattr(legacy.Legacy, 'retired', clean_retirement)
    with pytest.raises(ValueError):
        backend.boot_application()
    assert not list(backend.registry.glob('operation-*.json'))
    old_history = preparation.history(native['root'])
    native['manager'].call('kill', '--signal=SIGTERM', '--kill-whom=main', native['manager'].unit)
    wait_for(lambda: native['manager'].state()['MainPID'] == '0', seconds=15)
    Remote.lost = 'legacy-transition'
    with pytest.raises(TimeoutError, match='REPLY_LOST'):
        backend.boot_application()
    Remote.lost = 'resume'
    with pytest.raises(TimeoutError, match='REPLY_LOST'):
        legacy.Legacy(native['configuration'], native['operation']).boot_application()
    result = legacy.Legacy(native['configuration'], native['operation']).boot_application()
    assert result['result'] == 'ACCEPTED_SUPPORT_READ_ONLY_NORMAL'
    selected = backend.selected()
    retained = preparation.history(selected[1]['root'])
    generation = result['generation']
    calls = Remote.actions.count('resume')
    assert backend.boot_application() == result
    assert Remote.actions.count('resume') == calls
    assert preparation.history(selected[1]['root']) == retained and preparation.history(native['root']) == old_history
    assert backend.notification_readback()['support']['generation'] == generation
    native['manager'].call('kill', '--signal=SIGTERM', '--kill-whom=main', native['manager'].unit)
    wait_for(lambda: native['manager'].state()['MainPID'] == '0', seconds=15)
    next_operation = native['directory']/'modeled-next-boot'
    next_operation.mkdir(mode=0o700)
    save(next_operation/'plan.json', dict(old_boot=legacy.boot()))
    monkeypatch.setattr(legacy, 'boot', lambda: 'qualification-modeled-next-boot')
    next_backend = legacy.Legacy(native['configuration'], next_operation)
    subsequent = next_backend.boot_application()
    assert next_backend.selected()[1]['previous'] == selected[1]['root']
    assert subsequent['generation'] != generation and subsequent['binding'] != result['binding']
    assert next_backend.boot_application() == subsequent
    assert preparation.history(selected[1]['root']) == retained and preparation.history(native['root']) == old_history


@pytest.mark.parametrize('service', [True], indirect=True)
def test_remote_restart_does_not_authorize_old_ticket_or_new_writer(native, monkeypatch):
    before = native['remote'].call('observe')['observed']
    owner_pid = native['manager'].state()['MainPID']
    subprocess.run(['systemctl', '--user', 'restart', native['mailbox_unit']], check=True, capture_output=True)
    control = read(native['remote'].plan['plan'])
    pid = subprocess.check_output(['systemctl', '--user', 'show', native['mailbox_unit'], '-p', 'MainPID', '--value'], text=True).strip()
    wait_for(lambda: bool(list(Path(control['wakeup_directory']).glob(pid+'-*.json'))))
    after = native['remote'].call('observe')['observed']
    assert after['ticket']['process'] != before['ticket']['process']
    assert after['ticket']['challenge'] != before['ticket']['challenge']
    assert after['consumed'] is None and after['fence']['new_link_admission'] == 'CLOSED'
    assert not after['fence']['opening_invalidated']
    old_request = read(native['root']/'resume-request.json')['request']
    with pytest.raises(ValueError, match='STALE_RESUME_TICKET'):
        native['remote'].call('resume', old_request)
    with pytest.raises((ValueError, TypeError), match='OBSERVER_REMOTE_BINDING|subscriptable'):
        observer.observe(native['root'], native['remote'])
    assert native['manager'].state()['MainPID'] == owner_pid
    backend = legacy.Legacy(native['configuration'], native['operation'])
    monkeypatch.setattr(legacy.Legacy, 'retired', clean_retirement)
    with pytest.raises(ValueError):
        backend.boot_application()
    assert native['remote'].call('observe')['observed']['consumed'] is None
    native['manager'].call('kill', '--signal=SIGTERM', '--kill-whom=main', native['manager'].unit)
    wait_for(lambda: native['manager'].state()['MainPID'] == '0', seconds=15)
    assert backend.boot_application()['result'] == 'ACCEPTED_SUPPORT_READ_ONLY_NORMAL'


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('point', ['before-legacy-transition', 'after-legacy-transition', 'after-resume'])
def test_actual_controller_exit_reconciles_real_remote_effect(native, monkeypatch, point):
    monkeypatch.setattr(legacy.Legacy, 'retired', clean_retirement)
    native['manager'].call('kill', '--signal=SIGTERM', '--kill-whom=main', native['manager'].unit)
    wait_for(lambda: native['manager'].state()['MainPID'] == '0', seconds=15)
    controller = os.fork()
    if controller == 0:
        Remote.crash = point
        try:
            legacy.Legacy(native['configuration'], native['operation']).boot_application()
        finally:
            os._exit(92)
    waited, status = os.waitpid(controller, 0)
    assert waited == controller and os.waitstatus_to_exitcode(status) == 91
    backend = legacy.Legacy(native['configuration'], native['operation'])
    result = backend.boot_application()
    assert result['result'] == 'ACCEPTED_SUPPORT_READ_ONLY_NORMAL'
    assert backend.boot_application() == result
    assert backend.notification_readback()['jobs'] == 1


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('native', [False,
    dict(variant=replacement.admission.MANDATORY_COLLECTOR_BASELINE),
    dict(variant=replacement.admission.MANDATORY_COLLECTOR_BASELINE, explicit=True),
    dict(variant=replacement.admission.COLLECTOR_BASELINE),
    dict(variant=replacement.admission.MANDATORY_COLLECTOR_BASELINE, snapshot=True)], indirect=True)
@pytest.mark.parametrize('interruption', ['replies', 'stop-reply', 'after-legacy-transition', 'after-resume'])
def test_broken_before_first_preparation_support_only_recovery(native, monkeypatch, interruption):
    from copy import deepcopy
    from scripts import control_ha_support_recovery as recovery
    monkeypatch.setattr(recovery, 'Channel', Remote)
    baseline = None
    if native['variant'] == replacement.admission.COLLECTOR_BASELINE:
        install_collector_sources(Path(read(native['root']/'plan.json')['baseline']), mandatory=True)
        baseline = replacement.admission.MANDATORY_COLLECTOR_BASELINE
    elif isinstance(native['selection'], dict) and native['selection'].get('explicit'):
        baseline = native['variant']
    assert not Path(read(native['configuration'])['preparation']).exists()
    old_history = preparation.history(native['root'])
    owner_pid = native['manager'].state()['MainPID']
    subprocess.run(['systemctl', '--user', 'restart', native['mailbox_unit']], check=True, capture_output=True)
    control = read(native['remote'].plan['plan'])
    pid = subprocess.check_output(['systemctl', '--user', 'show', native['mailbox_unit'], '-p', 'MainPID', '--value'], text=True).strip()
    wait_for(lambda: bool(list(Path(control['wakeup_directory']).glob(pid+'-*.json'))))
    with pytest.raises(ValueError, match='OBSERVER_REMOTE_BINDING'):
        observer.observe(native['root'], native['remote'], baseline_variant=baseline)
    current = replacement.Replacement(native['root'], baseline_variant=baseline)
    observed = native['remote'].call('observe')
    class Changed:
        def __init__(self, value):
            self.value = value
        def call(self, action):
            assert action == 'observe'
            return self.value
    for field in recovery.DURABLE:
        changed = deepcopy(observed)
        changed['observed']['ticket'][field] = 'f'*64
        with pytest.raises(ValueError, match='BINDING'):
            recovery.broken(current, Changed(changed))
    for field, value in (('opening_invalidated', True), ('in_process_drained', False),
                         ('accepted_target_work', 1), ('new_link_admission', 'UNKNOWN')):
        changed = deepcopy(observed)
        changed['observed']['fence'][field] = value
        with pytest.raises(ValueError, match='RECOVERY_STATE_UNKNOWN'):
            recovery.broken(current, Changed(changed))
    root = native['directory']/'support-only-recovery'
    successor = native['directory']/'support-only-successor'
    participant = native['data']/'support-only-participant'
    prepared = recovery.prepare(root, native['root'], native['channel'], native['channel'], successor, participant,
                                baseline=baseline)
    assert prepared['result'] == 'RECOVERY_REQUIRED' and not prepared['opening_permitted']
    assert recovery.Recovery(root).preflight()['result'] == 'RECOVERY_REQUIRED'
    with pytest.raises(ValueError, match='RECOVERY_STOP_REQUIRED'):
        recovery.Recovery(root).apply()
    assert native['manager'].state()['MainPID'] == owner_pid
    assert native['remote'].call('observe')['observed']['consumed'] is None
    if interruption == 'stop-reply':
        original_signal = recovery.signal.pidfd_send_signal
        def lost_signal_response(*args):
            original_signal(*args)
            raise TimeoutError('QUALIFICATION_SIGNAL_RESPONSE_LOST')
        with monkeypatch.context() as patch:
            patch.setattr(recovery.signal, 'pidfd_send_signal', lost_signal_response)
            with pytest.raises(TimeoutError, match='SIGNAL_RESPONSE_LOST'):
                recovery.Recovery(root).stop()
        wait_for(lambda: native['manager'].state()['MainPID'] == '0', seconds=15)
    assert recovery.Recovery(root).stop()['result'] == 'RECOVERY_SUPPORT_CLEANLY_RETIRED'
    assert recovery.Recovery(root).stop()['result'] == 'RECOVERY_SUPPORT_CLEANLY_RETIRED'
    if isinstance(native['selection'], dict) and native['selection'].get('snapshot'):
        directory = Path(read(root/'settlement-intent.json')['directory'])
        assert (directory/'unlinked.json').is_file()
    original_prepare = resume.prepare
    def lost_preparation_response(*args, **kwargs):
        original_prepare(*args, **kwargs)
        raise TimeoutError('QUALIFICATION_PREPARATION_RESPONSE_LOST')
    calls = list(Remote.actions)
    stopped = (root/'stopped.json').read_bytes()
    boundary = read(root/'retirement-boundary.json')
    for changed in ({}, dict(boundary, unknown=True), dict(boundary, stopped_sha256='0'*64),
                    dict(boundary, plan_sha256='0'*64)):
        save(root/'retirement-boundary.json', changed, replace=True)
        with pytest.raises(ValueError, match='RECOVERY_RETIREMENT_BOUNDARY_CHANGED'):
            recovery.Recovery(root).apply()
    save(root/'retirement-boundary.json', boundary, replace=True)
    assert Remote.actions == calls
    with monkeypatch.context() as patch:
        patch.setattr(resume, 'prepare', lost_preparation_response)
        with pytest.raises(TimeoutError, match='PREPARATION_RESPONSE_LOST'):
            recovery.Recovery(root).apply()
    predecessor = read(successor/'predecessor.json')
    successor_plan = read(successor/'plan.json')
    changes = [('root', 'foreign')]
    changes += [('absence.'+name, 'changed') for name in read(root/'stopped.json')]
    changes += [('absence.'+name, int(value)) for name,value in read(root/'stopped.json').items()
                if type(value) is bool]
    changes.append(('absence.schema', True))
    for name in ('history', 'old_binding'):
        changes += [('absence.'+name, dict(predecessor['absence'][name], **{key:'changed'}))
                    for key in predecessor['absence'][name]]
    changes += [('absence.unknown', True), ('unknown', True)]
    if native['variant'] is not None:
        annotation = predecessor['absence']['baseline_transition']
        changes += [('absence.baseline_transition', None),
                    ('absence.baseline_transition.variant', replacement.admission.COLLECTOR_BASELINE),
                    ('absence.baseline_transition.unknown', True),
                    ('absence.baseline_transition.source_pins', {}),
                    ('absence.baseline_transition.source_pins', dict(annotation['source_pins'], extra='f'*64))]
        for name in annotation['source_pins']:
            changes.append(('absence.baseline_transition.source_pins', dict(annotation['source_pins'], **{name:'f'*64})))
            changes.append(('absence.baseline_transition.source_pins',
                            {key:value for key,value in annotation['source_pins'].items() if key != name}))
    else:
        changes.append(('absence.baseline_transition', dict(variant='unknown', source_pins={})))
    for path, value in changes:
        changed = deepcopy(predecessor)
        target = changed
        components = path.split('.')
        for component in components[:-1]:
            target = target[component]
        target[components[-1]] = value
        save(successor/'predecessor.json', changed, replace=True)
        with pytest.raises(ValueError, match='RECOVERY_SUCCESSOR_CHANGED'):
            recovery.Recovery(root).apply()
    save(successor/'predecessor.json', predecessor, replace=True)
    for name in ('root', 'participant', 'baseline_variant', 'baseline', 'baseline_pins', 'old_binding'):
        save(successor/'plan.json', dict(successor_plan, **{name:'foreign'}), replace=True)
        with pytest.raises(ValueError, match='RECOVERY_SUCCESSOR_CHANGED'):
            recovery.Recovery(root).apply()
    save(successor/'plan.json', successor_plan, replace=True)
    if native['variant'] is not None:
        for variant in (None, replacement.admission.COLLECTOR_BASELINE):
            save(successor/'plan.json', dict(successor_plan, baseline_variant=variant), replace=True)
            with pytest.raises(ValueError, match='RECOVERY_SUCCESSOR_CHANGED'):
                recovery.Recovery(root).apply()
        save(successor/'plan.json', successor_plan, replace=True)
        source = Path(successor_plan['baseline'])/'provisioning/owner_capture.py'
        content = source.read_bytes()
        source.write_bytes(content+b'\n')
        with pytest.raises(ValueError, match='SOURCE_PIN'):
            recovery.Recovery(root).apply()
        source.write_bytes(content)
    assert Remote.actions == calls
    assert (root/'stopped.json').read_bytes() == stopped
    assert not Path(successor_plan['start_authority']).exists()
    if interruption == 'replies':
        Remote.lost = 'legacy-transition'
        with pytest.raises(TimeoutError, match='REPLY_LOST'):
            recovery.Recovery(root).apply()
        Remote.lost = 'resume'
        with pytest.raises(TimeoutError, match='REPLY_LOST'):
            recovery.Recovery(root).apply()
    elif interruption.startswith('after-'):
        controller = os.fork()
        if controller == 0:
            Remote.crash = interruption
            try:
                recovery.Recovery(root).apply()
            finally:
                os._exit(92)
        waited, status = os.waitpid(controller, 0)
        assert waited == controller and os.waitstatus_to_exitcode(status) == 91
    result = recovery.Recovery(root).apply()
    assert result['result'] == 'ACCEPTED_SUPPORT_READ_ONLY_NORMAL'
    calls = Remote.actions.count('resume')
    retained = preparation.history(successor)
    assert recovery.Recovery(root).apply() == result
    assert Remote.actions.count('resume') == calls
    assert preparation.history(successor) == retained and preparation.history(native['root']) == old_history
    assert read(root/'complete.json')['application_qualified'] is False
