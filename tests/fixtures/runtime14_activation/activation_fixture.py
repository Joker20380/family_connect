"""Exercise the final RU installation CLI through the unchanged operator transport."""
import json
import copy
from pathlib import Path
import time
import uuid

from lab import ROOT, PYTHON, CANDIDATE, BASE, RENEWAL, DIRECTORY, put, encoded, sha, terminal_check, run, write_unit
import delivery_fixture
import runtime14_preacquire_activation as installer


def activate_exact():
    previous = terminal_check('activation-final-precondition')
    delivery_fixture.setup()
    route, adapter_plan = delivery_fixture.adapter()
    timer = RENEWAL.replace('.service', '.timer')
    timer_path = Path('/etc/systemd/system') / timer
    original_timer = timer_path.read_bytes()
    write_unit(timer, '[Timer]\nOnActiveSec=60s\nUnit=' + RENEWAL + '\n[Install]\nWantedBy=timers.target\n')
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', timer])
    created = time.time()
    nonce = uuid.uuid4().hex
    transaction = json.loads((ROOT / 'state/coordinator/transaction.json').read_bytes())
    participants = delivery_fixture.participants_for(transaction['operation_id'], nonce,
        CANDIDATE / 'controller-fleet.json', ('NL', 'NL2'))
    payload = ROOT / 'activation-payload'
    CANDIDATE.rename(payload)
    put(payload / 'review-only-renewal.conf', (ROOT / 'review-dropin.conf').read_bytes())
    files = {str(path.relative_to(payload)): sha(path.read_bytes()) for path in payload.rglob('*') if path.is_file()}
    old_controller = ROOT / 'baseline-controller.json'
    old_config = json.loads(old_controller.read_bytes())
    timers = (RENEWAL.replace('.service', '.timer'), DIRECTORY.replace('.service', '.timer'))
    plan = dict(purpose='RUNTIME14_RU_ONLY_ACTIVATION_V1', created_at=created, expires_at=created + 30,
        forward_expires_at=adapter_plan['forward_expires_at'], nonce=nonce,
        sources={'RU': installer.CANDIDATE, 'NL': installer.BASELINE, 'NL2': installer.BASELINE}, files=files,
        old_controller=dict(path=str(old_controller), sha256=sha(old_controller.read_bytes())),
        old_node_sha256=sha(Path(old_config['node_config']).read_bytes()), baseline_runtime=str(BASE),
        serializer='/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py',
        python=PYTHON, renewal_prestate=installer.unit(RENEWAL),
        transaction_sha256=sha((ROOT / 'state/coordinator/transaction.json').read_bytes()), participants=participants,
        timers={name: dict(prestate=installer.unit(name), definition='/etc/systemd/system/' + name,
            sha256=sha(Path('/etc/systemd/system', name).read_bytes())) for name in timers})
    plan_path = ROOT / 'evidence/final-activation-plan.json'
    put(plan_path, encoded(plan))
    argv = [PYTHON, '-E', '-s', '-B', '/lab/runtime14_preacquire_activation.py', '--plan', str(plan_path),
        '--plan-sha256', sha(plan_path.read_bytes()), '--payload', str(payload)]
    put(ROOT / 'evidence/final-activation-command.json', encoded(argv))
    refusals = {}
    for label in ('expired', 'source', 'unit'):
        altered = copy.deepcopy(plan)
        if label == 'expired':
            altered['expires_at'] = altered['created_at'] - 1
        elif label == 'source':
            altered['sources']['NL'] = installer.CANDIDATE
        else:
            altered['renewal_prestate']['User'] = 'foreign'
        altered_path = ROOT / ('evidence/final-activation-refuse-' + label + '.json')
        put(altered_path, encoded(altered))
        altered_argv = argv[:]
        altered_argv[altered_argv.index('--plan') + 1] = str(altered_path)
        altered_argv[altered_argv.index('--plan-sha256') + 1] = sha(altered_path.read_bytes())
        refused = route.remote_json(adapter_plan, 'RU',
            'import subprocess,json\nresult=subprocess.run(P["argv"],capture_output=True,timeout=10)\n'
            'print(json.dumps(dict(exit=result.returncode,stderr=result.stderr.decode())))',
            dict(argv=altered_argv), timeout=12, interpreter=PYTHON, evidence_dir=ROOT / 'evidence')
        expected = {'expired': 'ACTIVATION_ADMISSION_EXPIRED', 'source': 'MIXED_SOURCE_PLAN', 'unit': 'UNIT_PREIMAGE_CHANGED'}[label]
        assert refused['exit'] != 0 and expected in refused['stderr']
        assert not CANDIDATE.exists()
        assert not (ROOT / ('state/coordinator/runtime14-activation-' + nonce + '.json')).exists()
        refusals[label] = refused
    put(ROOT / 'evidence/final-activation-refusals.json', encoded(refusals))
    result = route.remote_json(adapter_plan, 'RU',
        'import subprocess,json\nresult=subprocess.run(P["argv"],capture_output=True,timeout=29)\n'
        'print(json.dumps(dict(exit=result.returncode,stdout=result.stdout.decode(),stderr=result.stderr.decode())))',
        dict(argv=argv), timeout=30, interpreter=PYTHON, evidence_dir=ROOT / 'evidence')
    put(ROOT / 'evidence/final-activation-result.json', encoded(result))
    assert result['exit'] == 0, 'FINAL_ACTIVATION_REFUSED: ' + result['stderr'][-1200:]
    assert json.loads(result['stdout'])['result'] == 'RU_ONLY_ACTIVATED_OWN_TIMERS_RESTORED'
    observed = installer.unit(RENEWAL)
    assert str(CANDIDATE / 'renewal') in observed['ExecStart']
    put(ROOT / 'evidence/final-activation-independent.json', encoded(dict(unit=observed,
        timers={name: installer.unit(name) for name in timers}, previous=previous,
        elapsed=time.time() - created, source_sha256=sha(Path('/lab/runtime14_preacquire_activation.py').read_bytes()))))
    assert installer.unit(timer)['ActiveState'] == 'active'
    run(['systemctl', 'stop', timer])
    put(timer_path, original_timer, 0o644)
    run(['systemctl', 'daemon-reload'])
