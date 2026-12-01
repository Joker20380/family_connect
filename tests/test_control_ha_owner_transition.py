import json
import os
from pathlib import Path
import stat
import sys
from copy import deepcopy

import pytest

from scripts import control_ha_owner_transition as transition
from scripts import control_ha_support_resume as resume
from scripts.control_ha_initial import save
from test_control_ha_support_resume import prepared, paired, service, installed, chat_runtime
from test_control_ha_legacy_support import wait_for


def proposed_target(directory, data):
    runtime = directory / 'cold'
    runtime.mkdir(mode=0o700)
    mappings = []
    for path in (data / 'store', data / 'key'):
        info = path.stat()
        mappings.append(dict(source=str(path), disposition='business' if path.is_dir() else 'secret-reference',
                             uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode),
                             kind='directory' if path.is_dir() else 'file'))
    documents = dict(package={'schema': 'unqualified-test-package'}, configuration={'schema': 'test-proposal'},
        application={'runtime': str(runtime), 'persistent': [transition.inspect_mapping(row) for row in mappings]},
        blueprint={'mode': 'fresh-root-every-boot', 'armed_boot': transition.docker_cold.boot(),
                   'configuration': {'live-restore': False}})
    files = {}
    for name, value in documents.items():
        path = (runtime if name == 'blueprint' else directory) / (name + '.json')
        save(path, value)
        files[name] = dict(path=str(path), sha256=transition.checksum(path))
    target = directory / 'target.json'
    save(target, dict(schema='fc-owner-transition-target-v1', machine=transition.machine(), runtime=str(runtime),
                      files=files, mappings=mappings, resume_root=str(directory / 'future-resume'),
                      participant=str(data / 'future-participant')))
    return target


@pytest.fixture
def accepted(paired, monkeypatch, tmp_path):
    manager, old_plan, root, data, mailbox = paired
    previous, channel, before, authority, original_history = prepared(paired, monkeypatch, installed_collectors=True)
    assert resume.Resume(previous, channel).run() == 'FORWARD_RESUME_OPEN_CAPTURE_DENIED'
    seed = data / 'seed-history.py'
    receipt = data / 'seed-history.done'
    seed.write_text('import sys,RNS\nfrom pathlib import Path\nfrom messenger.codec import pack,unpack,address\n'
        'from provisioning import support_worker\nframe=sys._getframe()\n'
        'while frame is not None and frame.f_code is not support_worker.main.__code__:frame=frame.f_back\n'
        'assert frame is not None\nowner=frame.f_locals["owner"]\n'
        'with owner.capture_gate.operation():\n'
        ' sender=RNS.Identity()\n recipient=owner.store.chat_identity().get_public_key()\n'
        ' raw=pack(sender,recipient,"isolated transition history")\n'
        ' message=unpack(raw,recipient=recipient,contacts={address(sender.get_public_key()):sender.get_public_key()})\n'
        ' assert owner.store.add(message,raw,outgoing=False)\n'
        f' Path({str(receipt)!r}).touch()\n')
    sys.remote_exec(int(manager.state()['MainPID']), str(seed))
    wait_for(receipt.exists)
    directory = tmp_path / 'transition'
    directory.mkdir(mode=0o700)
    channel_file = directory / 'channel.json'
    save(channel_file, dict(schema='in-process-test-transport-not-ssh'))
    target = proposed_target(directory, data)
    monkeypatch.setattr(transition.handoff, 'SSHMailbox', lambda path: channel)
    plan_root = directory / 'preparation'
    history = {path: path.read_bytes() for path in previous.rglob('*') if path.is_file()}
    authority_path = Path(json.loads((previous / 'plan.json').read_bytes())['start_authority'])
    current_authority = authority_path.read_bytes()
    yield dict(previous=previous, channel=channel_file, target=target, root=plan_root, data=data,
               manager=manager, mailbox=mailbox, directory=directory, live_channel=channel)
    assert all(path.read_bytes() == value for path, value in history.items())
    assert authority_path.read_bytes() == current_authority
    assert {name: (root / name).read_bytes() for name in original_history} == original_history
    assert Path(old_plan['start_authority']).read_bytes() == authority


def prepare(value):
    return transition.prepare(value['root'], value['previous'], value['channel'], value['target'],
                              baseline='owner-collectors-192343eb')


@pytest.mark.parametrize('service', [True], indirect=True)
def test_real_accepted_nonempty_history_readonly_prepare_repeat_and_controller_replacement(accepted):
    result = prepare(accepted)
    assert result['result'] == 'OWNER_TRANSITION_PREPARED_NOT_AUTHORIZED'
    assert result['application_qualified'] is False and result['capture_lease'] is None
    plan = transition.read(accepted['root'] / 'plan.json')
    assert 'subscription-cursor' in plan['store']['records']
    assert 'subscription-job:handoff-synthetic' in plan['store']['records']
    assert sum(name.startswith('message:') for name in plan['store']['records']) == 1
    before = {path: path.read_bytes() for path in accepted['root'].rglob('*') if path.is_file()}
    for attempt in range(2):
        observed = transition.Adapter(accepted['root']).preflight()
        assert observed['result'] == 'OWNER_TRANSITION_PREFLIGHT_NOT_AUTHORIZED'
    assert {path: path.read_bytes() for path in accepted['root'].rglob('*') if path.is_file()} == before
    assert not (accepted['directory'] / 'future-resume').exists()
    assert not (accepted['data'] / 'future-participant').exists()
    assert not hasattr(transition.Adapter, 'admit')
    assert not hasattr(transition.Adapter, 'stage')


@pytest.mark.parametrize('service', [True], indirect=True)
@pytest.mark.parametrize('changed,reason', [
    ('target', 'OWNER_TRANSITION_TARGET_CHANGED'),
    ('channel', 'OWNER_TRANSITION_CHANNEL_CHANGED'),
    ('package', 'OWNER_TRANSITION_FILE_CHANGED'),
    ('configuration', 'OWNER_TRANSITION_FILE_CHANGED'),
    ('application', 'OWNER_TRANSITION_FILE_CHANGED'),
    ('blueprint', 'OWNER_TRANSITION_FILE_CHANGED'),
    ('mapping', 'INSTALLED_MAPPING_OWNERSHIP'),
    ('inode', 'OWNER_TRANSITION_APPLICATION_MAPPINGS'),
    ('source', 'OWNER_TRANSITION_SOURCE_CHANGED'),
    ('host', 'OWNER_TRANSITION_TARGET'),
    ('identity', 'OWNER_TRANSITION_IDENTITY_OR_MAPPING_CHANGED'),
    ('business_history', 'OWNER_TRANSITION_RETAINED_DATA_CHANGED'),
    ('generation', 'OWNER_TRANSITION_PREDECESSOR_CHANGED'),
    ('history', 'OWNER_TRANSITION_HISTORY_CHANGED'),
    ('remote', 'OBSERVER_REMOTE_BINDING'),
    ('markers', 'OWNER_TRANSITION_UNCERTAINTY_LOST'),
])
def test_prepare_binds_source_target_identity_history_and_remote_without_mutating(accepted, monkeypatch, changed, reason):
    prepare(accepted)
    plan = transition.read(accepted['root'] / 'plan.json')
    target = transition.read(accepted['target'])
    if changed in ('target', 'channel'):
        with accepted[changed].open('ab') as stream:
            stream.write(b'\n')
    elif changed in target['files']:
        with Path(target['files'][changed]['path']).open('ab') as stream:
            stream.write(b'\n')
    elif changed == 'mapping':
        (accepted['data'] / 'key').chmod(0o640)
    elif changed == 'inode':
        path = accepted['data'] / 'key'
        original = path.read_bytes()
        path.rename(path.with_suffix('.retained'))
        path.write_bytes(original)
        path.chmod(0o600)
    elif changed == 'source':
        monkeypatch.setattr(transition, 'source_pins', lambda: {})
    elif changed == 'markers':
        monkeypatch.setattr(transition, 'markers', lambda plan: {})
    elif changed == 'host':
        monkeypatch.setattr(transition, 'machine', lambda: '0' * 64)
    elif changed in ('identity', 'business_history'):
        original = transition.store
        def different_store(*args, **kwargs):
            observed = original(*args, **kwargs)
            if changed == 'identity':
                observed['public'] = '0' * 128
            else:
                record = next(name for name in observed['records'] if name.startswith('message:'))
                observed['records'][record] = '0' * 64
            return observed
        monkeypatch.setattr(transition, 'store', different_store)
    elif changed == 'history':
        original = transition.history
        monkeypatch.setattr(transition, 'history', lambda path: dict(original(path), changed=True))
    elif changed == 'generation':
        original = transition.observer.observe
        monkeypatch.setattr(transition.observer, 'observe',
                            lambda *args, **kwargs: dict(original(*args, **kwargs), generation='0' * 64))
    elif changed == 'remote':
        original = accepted['live_channel'].call
        def different_remote(action, payload=None):
            observed = original(action, payload)
            if action == 'observe':
                observed['observed']['capture_permitted'] = True
            return observed
        monkeypatch.setattr(accepted['live_channel'], 'call', different_remote)
    with pytest.raises(ValueError, match=reason):
        transition.Adapter(accepted['root']).preflight()
    assert transition.read(accepted['root'] / 'plan.json') == plan


@pytest.mark.parametrize('service', [True], indirect=True)
def test_unknown_remote_never_creates_plan_or_calls_mutating_controller(accepted, monkeypatch):
    def unknown(*args, **kwargs):
        raise ConnectionError('NL1_RESPONSE_UNKNOWN')
    monkeypatch.setattr(accepted['live_channel'], 'call', unknown)
    with pytest.raises(ConnectionError, match='NL1_RESPONSE_UNKNOWN'):
        prepare(accepted)
    assert not accepted['root'].exists()


@pytest.mark.parametrize('service', [True], indirect=True)
def test_preparation_does_not_replace_existing_plan_after_lost_reply(accepted):
    prepare(accepted)
    original = (accepted['root'] / 'plan.json').read_bytes()
    with pytest.raises(ValueError, match='OWNER_TRANSITION_NEW_PLAN_REQUIRED'):
        prepare(accepted)
    assert (accepted['root'] / 'plan.json').read_bytes() == original
    assert transition.Adapter(accepted['root']).preflight()['capture_lease'] is None


@pytest.mark.parametrize('changed,reason', [
    ('sequence', 'OWNER_TRANSITION_SEQUENCE_ROLLBACK'),
    ('expiry', 'OWNER_TRANSITION_SEQUENCE_CONFLICT'),
    ('thread', 'OWNER_TRANSITION_THREAD_PIN_CHANGED'),
    ('revocation', 'OWNER_TRANSITION_REVOCATION_ROLLBACK'),
    ('cursor', 'OWNER_TRANSITION_CURSOR_ROLLBACK'),
    ('anchor', 'OWNER_TRANSITION_CURSOR_CONFLICT'),
    ('baseline', 'OWNER_TRANSITION_NOTIFICATION_BASELINE_CHANGED'),
    ('job', 'OWNER_TRANSITION_JOB_IDENTITY_CHANGED'),
    ('terminal', 'OWNER_TRANSITION_JOB_TERMINAL_ROLLBACK'),
])
def test_readonly_continuity_floors_reject_regression(changed, reason):
    before = dict(continuity=dict(projection=dict(sequence=5, sha256='snapshot-with-original-expiry'),
        threads={'synthetic':dict(device='device',pseudonym='synthetic',public='public',blocked='revoked')},
        cursor=dict(position=4,highwater=4,position_hash='anchor'),baseline_sha256='baseline',
        jobs={'job':dict(identity='immutable-identity-and-expiry',status='expired')}))
    after = deepcopy(before)
    current = after['continuity']
    if changed == 'sequence':
        current['projection']['sequence'] -= 1
    elif changed == 'expiry':
        current['projection']['sha256'] = 'extended-expiry'
    elif changed == 'thread':
        current['threads']['synthetic']['public'] = 'different'
    elif changed == 'revocation':
        current['threads']['synthetic']['blocked'] = None
    elif changed == 'cursor':
        current['cursor']['position'] -= 1
    elif changed == 'anchor':
        current['cursor']['position_hash'] = 'different'
    elif changed == 'baseline':
        current['baseline_sha256'] = 'different'
    elif changed == 'job':
        current['jobs']['job']['identity'] = 'different'
    elif changed == 'terminal':
        current['jobs']['job']['status'] = 'queued'
    with pytest.raises(ValueError, match=reason):
        transition.floors(before, after)
    transition.floors(before, deepcopy(before))
