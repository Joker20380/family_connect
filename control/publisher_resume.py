"""Operation-specific publisher continuation through a live, non-restarted admission ledger."""
import fcntl
import json
import time

from control.capture_native import require
from control.docker_cold import boot, publish
from control.publisher_lifecycle import digest, lifecycle


class Unknown(ValueError):
    pass


class Publisher:
    def __init__(self, engine, control, binding, ready, *, seconds=45, crash=lambda point: None):
        self.engine, self.control, self.binding, self.ready = engine, control, binding, ready
        self.seconds, self.crash = seconds, crash

    def ledger(self, action, epoch=None):
        status, raw = self.control.call('POST', '/fc-publisher',
            dict(action=action, binding=self.binding['binding'], epoch=epoch))
        require(status == 200, 'PUBLISHER_ADMISSION_OBSERVATION_FAILED')
        value = json.loads(raw)
        require(value['binding'] == self.binding['binding'], 'PUBLISHER_BINDING_CHANGED')
        return value

    def observation(self, ledger):
        status, raw = self.engine.call('GET', '/containers/' + self.binding['name'] + '/json')
        if status == 404:
            row = None
        else:
            require(status == 200, 'PUBLISHER_INSPECT_FAILED')
            row = json.loads(raw)
        if any(effect['state'] != 'DONE' for effect in ledger['effects'].values()):
            return 'DISPATCH_INCOMPLETE', row
        state = lifecycle(row, self.binding, ledger['created'], ledger['networks'])
        if state == 'RUNNING_NOT_READY' and self.ready(row):
            state = 'READY'
        return state, row

    def result(self, row):
        return dict(phase='publisher', boot=self.binding['boot'], capture_lease=None,
            id=row['Id'], image=row['Image'], specification=digest(self.binding['spec']),
            publisher_binding=self.binding['binding'], lifecycle='READY')

    def observe(self):
        state, row = self.observation(self.ledger('read'))
        return self.result(row) if state == 'READY' else None

    def resume(self, operation):
        with (operation / 'publisher-continuation.lock').open('a+b') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            ledger = self.ledger('fence')
            epoch = ledger['epoch']
            deadline = time.monotonic() + self.seconds
            headers = {'X-FC-Publisher-Epoch': epoch, 'X-FC-Publisher-Binding': self.binding['binding']}
            while True:
                require(time.monotonic() < deadline, 'PUBLISHER_CONTINUATION_DEADLINE')
                ledger = self.ledger('observe', epoch)
                effects = ledger['effects']
                if any(effect['state'] == 'UNKNOWN' for effect in effects.values()):
                    raise Unknown('PUBLISHER_DISPATCH_OUTCOME_UNKNOWN')
                if any(effect['state'] == 'PENDING' for effect in effects.values()):
                    self.crash('waiting-old-dispatch')
                    time.sleep(.05)
                    continue
                state, row = self.observation(ledger)
                self.crash('observed-' + state)
                if state == 'READY':
                    self.crash('ready-before-complete')
                    return self.result(row)
                if state == 'ABSENT':
                    if effects:
                        raise Unknown('PUBLISHER_ACCEPTED_OBJECT_MISSING')
                    path, body, effect, expected = '/containers/create?name=' + self.binding['name'], self.binding['spec'], 'create', 201
                elif state == 'NETWORK_INCOMPLETE':
                    missing = [name for name in self.binding['networks'] if name not in row['NetworkSettings']['Networks']]
                    network = missing[0]
                    path, body, effect, expected = '/networks/' + network + '/connect', dict(
                        Container=row['Id'], EndpointConfig=dict(Aliases=[self.binding['name']])), 'connect-' + network, 200
                elif state == 'CREATED_NEVER_STARTED':
                    path, body, effect, expected = '/containers/' + row['Id'] + '/start', None, 'start', 204
                elif state == 'RUNNING_NOT_READY':
                    time.sleep(.05)
                    continue
                else:
                    raise Unknown('PUBLISHER_' + state)
                if effect in effects:
                    raise Unknown('PUBLISHER_COMPLETED_EFFECT_NOT_OBSERVED')
                self.crash('before-' + effect)
                status, raw = self.engine.call('POST', path, body, headers=headers)
                require(status == expected, 'PUBLISHER_DISPATCH_RESPONSE_UNKNOWN')
                self.crash('after-' + effect)


def step(transition, observe, resume):
    require(transition.lock is not None and 'publisher' in transition.plan, 'PUBLISHER_BOUND_TRANSITION_REQUIRED')
    transition.guard()
    name = 'application-publisher'
    completed = transition.root / (name + '-complete.json')
    if completed.exists():
        expected = json.loads(completed.read_bytes())
        if observe() != expected['observed']:
            transition.refuse('COLD_COMPLETED_EFFECT_CHANGED')
        return expected
    publish(transition.root / (name + '-intent.json'),
        dict(operation=transition.plan['operation'], boot=boot(), step=name))
    try:
        result = resume()
        if isinstance(result, dict) and result.get('publisher_refusal'):
            raise Unknown(result['publisher_refusal'])
        require(result is not None and result.get('publisher_binding') == transition.plan['publisher']['binding'] and
                result.get('lifecycle') == 'READY', 'PUBLISHER_RESUME_NOT_CONFIRMED')
        require(observe() == result, 'PUBLISHER_RESUME_READBACK_CHANGED')
    except ValueError as error:
        transition.refuse(str(error) if str(error).startswith('PUBLISHER_') else 'PUBLISHER_READBACK_UNKNOWN')
    receipt = dict(operation=transition.plan['operation'], boot=boot(), step=name, observed=result)
    publish(completed, receipt)
    return receipt
