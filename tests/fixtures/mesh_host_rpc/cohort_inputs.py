"""Actual local sender/coordinator retirement on a disposable physical RU host."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

from scripts import mesh_closure_proof as closure
from scripts import mesh_cohort_retirement as cohort
from scripts import mesh_receiver_retirement as receiver
from scripts import mesh_sender_retirement as sender
from scripts import mesh_static_close as static
import mesh_transfer_retirement as retained
from authority_inputs import document

ROOT = Path('/var/lib/fc-physical-closure')
RUNTIME = Path('/var/lib/fc-profile-control/physical-retirement')
SERIALIZER = RUNTIME/'run_serialized_renewal.py'
LAUNCHER = RUNTIME/'fc-mesh-launch-serialized-probe.py'
PYTHON = '/usr/bin/python3.14'


def stage(source, store, command):
    assert not RUNTIME.exists()
    RUNTIME.mkdir(mode=0o700, parents=True)
    source_files = {}
    for path in sorted((source/'deploy/friends/restricted/maintenance').glob('*.py')):
        target = RUNTIME/'renewal'/path.name
        store(target, path.read_bytes())
        source_files[path.name] = retained.sha(target)
    assert len(source_files) >= 15
    store(SERIALIZER, (source/'scripts/run_serialized_renewal.py').read_bytes())
    state = RUNTIME/'state'
    state.mkdir(mode=0o700)
    store(state/'operation.lock', b'')
    retained.save(state/'completed.json', {})
    (state/'archive').mkdir(mode=0o700)
    retained.save(RUNTIME/'node-fleet.json', dict(schema=1, role='RU', state=str(state),
        source_files=source_files, source_sha256=cohort.digest(cohort.canonical(source_files))))
    retained.save(RUNTIME/'controller-fleet.json', dict(schema=1, node_config=str(RUNTIME/'node-fleet.json'),
        fixture='NO_RENEWAL_BUSINESS_AUTHORIZATION'))
    retained.save(RUNTIME/'gateway-routes.json', dict(schema=1, routes=[]))
    store(LAUNCHER, ('import sys\nsys.path[:0]='+repr([str(source), str(source/'tests/fixtures'),
        str(source/'tests/fixtures/mesh_host_rpc')])+'\nimport cohort_inputs\nraise SystemExit(cohort_inputs.probe())\n').encode())
    retained.save(ROOT/'cohort-inputs.json', dict(serializer=retained.pin(SERIALIZER),
        helper=retained.pin(__file__), source_files=source_files, hold_until=time.time()+1200))
    for name in sorted(cohort.UNIT_NAMES):
        if name.endswith('.service'):
            arguments = str(LAUNCHER) if 'credential-renewal' in name else (
                str(SERIALIZER)+' --runtime '+str(RUNTIME/'renewal')+' --config '+str(RUNTIME/'controller-fleet.json'))
            value = '[Service]\nType=exec\nExecStart='+PYTHON+' -B '+arguments+'\nRestart=no\n'
            value += 'ProtectControlGroups=yes\nNoNewPrivileges=yes\nSendSIGKILL=no\n'
        else:
            value = '[Timer]\nOnActiveSec=300\nUnit='+name.removesuffix('.timer')+'.service\n'
        store(Path('/etc/systemd/system')/name, value.encode(), 0o644)
    for name, arguments in sender.launch_arguments().items():
        store(Path('/etc/systemd/system')/name, ('[Service]\nType=oneshot\nExecStart='+' '.join(arguments)+
            '\nKillMode=control-group\nRestart=no\nNoNewPrivileges=yes\nProtectControlGroups=yes\n').encode(), 0o644)
    for name, service in zip(sender.TIMERS, sender.SERVICES):
        store(Path('/etc/systemd/system')/name, ('[Timer]\nOnActiveSec=300\nUnit='+service+'\n').encode(), 0o644)
    runtime = document(Path('/opt/fc-native-input'), 'authority-runtime')
    commands = static.BASE/'private-paid-transport-v2/commands.private.json'
    retained.save(commands, {})
    interpreter = static.BASE/'friends-access/venv/bin/python'
    contract = dict(schema='fc-mesh-installed-sender-inputs-v1', participant='RU',
        imports={name: {key: value[key] for key in ('path', 'sha256', 'uid', 'gid', 'mode')}
                 for name, value in runtime['modules'].items()}, commands=retained.file_pin(commands),
        interpreters={str(interpreter): dict(link=PYTHON, binding=retained.file_pin(PYTHON))})
    retained.save(ROOT/'sender-runtime-contract.json', contract)
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'start', 'family-connect-restricted-directory-sync.timer'])
    command(['systemctl', 'start', '--no-block', 'family-connect-credential-renewal.service'])
    retained.wait(lambda: (ROOT/'serializer-ready.json').is_file())


def observed_release():
    release = retained.read(ROOT/'cohort-release.json')
    path = ROOT/'cohort/plan.json'
    plan = retained.read(path)
    assert all(plan[key] == release[key] for key in ('operation', 'manifest_sha256', 'expires_at'))
    current = receiver.process_read(os.getpid())
    expected = [item for item in plan['steps']['cohort']['processes'] if item['pid'] == current['pid']]
    assert len(expected) == 1
    receiver.process_matches(current, expected[0])
    observed = cohort.observe(path.parent, retained.sha(path))
    assert observed['result'] == 'RETIRING' and 'pid:'+str(current['pid']) in observed['outstanding_workloads']
    return observed


def probe():
    import closure_agent
    closure_agent.guard()
    assert closure_agent.ROLE == 'RU'
    binding = retained.read(ROOT/'cohort-inputs.json')
    assert binding['serializer'] == retained.pin(SERIALIZER) and binding['helper'] == retained.pin(__file__)
    spec = importlib.util.spec_from_file_location('physical_serializer', SERIALIZER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.state(module.TIMER)['ActiveState'] == 'active'

    def held_callback():
        retained.save(ROOT/'serializer-ready.json', dict(process=receiver.process_read(os.getpid()),
            business_effects='NONE_SERIALIZER_FINALLY_ONLY'))
        while time.time() < binding['hold_until']:
            if (ROOT/'cohort-release.json').exists():
                observed_release()
                return 0
            time.sleep(.05)
        raise RuntimeError('PHYSICAL_SERIALIZER_HOLD_EXPIRED')

    try:
        module.run_serialized(held_callback)
    except subprocess.CalledProcessError as error:
        assert error.cmd == ['systemctl', 'start', module.TIMER] and error.returncode != 0
        observed = observed_release()
        timer = sender.unit_read(module.TIMER, closure.http.Budget(observed['expires_at']))
        assert timer['ActiveState'] == 'inactive' and timer['RefuseManualStart'] == 'yes'
        retained.save(ROOT/'serializer-result.json', dict(result='SERIALIZER_FINALLY_REFUSED',
            operation=observed['operation'], business_effects='NONE_SERIALIZER_FINALLY_ONLY'))
        return 73
    raise RuntimeError('PHYSICAL_SERIALIZER_REOPENED_TIMER')


def prepare(common):
    budget = closure.http.Budget(common['expires_at'])
    inputs = retained.read(ROOT/'cohort-inputs.json')
    paths = [SERIALIZER, LAUNCHER, *(RUNTIME/name for name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json'))]
    units = {name: cohort.unit_read(name, budget) for name in sorted(cohort.UNIT_NAMES)}
    runtime = [PYTHON, Path(__file__).resolve(), *(RUNTIME/'renewal'/name for name in inputs['source_files']),
               *(Path(value['FragmentPath']) for value in units.values())]
    state = RUNTIME/'state'
    configuration = dict(participant='RU', files=[dict(retained.file_pin(path),
        kind='python' if path.suffix == '.py' else 'config') for path in paths],
        runtime=[retained.file_pin(path) for path in runtime], units=units, processes=[],
        renewal=[dict(config=str(RUNTIME/'node-fleet.json'), config_sha256=retained.sha(RUNTIME/'node-fleet.json'),
            state=str(state), pins={'.': retained.inode(state), 'operation.lock': retained.inode(state/'operation.lock')})])
    configuration['processes'] = cohort.census(configuration, budget)
    accepted = retained.read(ROOT/'serializer-ready.json')['process']
    assert {item['pid'] for item in configuration['processes']} == {accepted['pid']}
    receiver.process_matches(configuration['processes'][0], accepted)
    value = dict(common, schema=cohort.SCHEMA, source_sha256=retained.sha(cohort.__file__),
        steps=dict(cohort=dict(configuration, source_sha256=retained.sha(cohort.__file__))))
    producer = retained.component(ROOT, 'cohort', value)
    old_sender = dict(kind='sender', root=str(ROOT/'sender'), runtime_contract=retained.pin(ROOT/'sender-runtime-contract.json'))
    with closure.component_runtime(old_sender):
        old_sender['plan_sha256'] = sender.prepare(ROOT/'sender', common['operation'], common['manifest_sha256'],
            common['expires_at'])['plan_sha256']
    http = retained.read(ROOT/'http-binding.json')
    old_static = retained.static_plan(ROOT, dict(http={key: http[key] for key in ('root', 'plan_sha256')}),
        common['operation'], common['manifest_sha256'], common['expires_at'])
    return [old_static, old_sender, producer]


def release(common):
    retained.save(ROOT/'cohort-release.json', {key: common[key] for key in ('operation', 'manifest_sha256', 'expires_at')})
    retained.wait(lambda: (ROOT/'serializer-result.json').is_file())
    result = retained.read(ROOT/'serializer-result.json')
    assert result['result'] == 'SERIALIZER_FINALLY_REFUSED' and result['operation'] == common['operation']
    retained.wait(lambda: sender.unit_read('family-connect-credential-renewal.service',
        closure.http.Budget(common['expires_at']))['MainPID'] == '0')
    return result


def unit_fenced(name, value):
    assert name in cohort.UNIT_NAMES | set(sender.UNITS)
    assert value['MainPID'] in (('', '0') if name.endswith('.timer') else ('0',))
    assert value['RefuseManualStart'] == 'yes' and value['Job'] == ''
    assert value['ActiveState'] in ('inactive', 'failed')


def inspect(command):
    for name in sorted(cohort.UNIT_NAMES | set(sender.UNITS)):
        result = command(['systemctl', 'start', name], check=False)
        assert result.returncode != 0, 'OLD_COHORT_UNIT_REOPENED:'+name
        value = sender.unit_read(name, closure.http.Budget(time.time()+30))
        unit_fenced(name, value)
    plan = retained.read(ROOT/'cohort/plan.json')
    for item in plan['steps']['cohort']['files']:
        assert Path(item['path']).read_bytes() == cohort.closed_bytes(plan, item), 'OLD_COHORT_FILE_REOPENED'
    closed = static.load_plan(ROOT/'static/plan.json', retained.sha(ROOT/'static/plan.json'))
    static.check_parents(closed, final=True)
    for name, binding in closed['files'].items():
        assert static.file_read(binding, final=True) == static.closed_bytes(name, closed['operation'], closed['manifest_sha256'])
    marker = json.loads((RUNTIME/'node-fleet.json').read_bytes())
    assert marker['schema'] == 'fc-mesh-permanent-admission-closed-v1' and marker['activation_permitted'] is False
    for path in [SERIALIZER, LAUNCHER]:
        attempt = command([PYTHON, '-B', str(path)], check=False)
        assert attempt.returncode != 0 and b'FC_MESH_ADMISSION_PERMANENTLY_CLOSED' in attempt.stderr
    return dict(units_fenced=True, launcher_fenced=True, static_paths_fenced=True,
        sender_accepted_operations=0,
        serializer=retained.read(ROOT/'serializer-result.json')['result'],
        proof_sha256=retained.sha(ROOT/'proof-cohort/proof.json'))
