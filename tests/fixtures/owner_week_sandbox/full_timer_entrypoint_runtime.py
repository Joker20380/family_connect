"""Physical timer-reader integration only; not a full StageExecutor qualification."""

import contextlib
import io
import json
import sys
from types import SimpleNamespace

sys.path.insert(0, '/code')
sys.path.insert(0, '/')
import restore_cases
from timer_cases import Case, child, save
from scripts import owner_week_full_timer_binding as full


def remote(case, source, timeout):
    assert 0 < timeout <= 60
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(source, case.namespace)
    return json.loads(output.getvalue())


def read(case):
    plan = case.namespace['P']['plan']
    plan['paths'] = dict(audit=str(case.root))
    native = SimpleNamespace(read_only_plan=lambda: plan,
        read_only_consumers=lambda: SimpleNamespace(remote=lambda source, timeout: remote(case, source, timeout)))
    return full.read_holds(native)


original_launch = Case.launch


def launch(case):
    observation = remote(case, full.prestate_reader(), 30)
    plan = case.namespace['P']['plan']
    originals = full.intent_originals(observation, plan['operation'], plan['_sha256'])
    assert all(value['active_state'] == 'active' for value in originals.values())
    assert observation['ordered_prestate']['own_hold'] is False
    save(case.root/'full-prestate-reader.json', observation)
    return original_launch(case)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        raise SystemExit(child(sys.argv[2], sys.argv[3]))
    Case.launch = launch
    restore_cases.final_read = read
    restore_cases.main()
