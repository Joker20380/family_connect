"""Finite publisher create/connect/start receipts; never replay an uncertain dispatch."""
import base64
import copy
import hashlib
import json
import re
import secrets
from urllib.parse import parse_qs, urlsplit

from control.capture_native import record, require


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def contract(value, operation, boot, runtime):
    require(set(value) == {'name', 'spec', 'networks'} and
            re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', value['name']) and
            len(value['networks']) == 2 and len(set(value['networks'])) == 2,
            'PUBLISHER_CONTRACT')
    result = copy.deepcopy(value)
    require(value['spec']['HostConfig']['NetworkMode'] in value['networks'] and
            value['spec']['HostConfig']['RestartPolicy']['Name'] == 'no' and
            re.fullmatch('sha256:[a-f0-9]{64}', value['spec']['Image']), 'PUBLISHER_SPEC')
    identity = dict(operation=operation, boot=boot, runtime=runtime, role='publisher')
    labels = result['spec'].setdefault('Labels', {})
    require(not any(key.startswith('fc.publisher.') for key in labels), 'PUBLISHER_RESERVED_LABEL')
    labels.update({'fc.publisher.' + key: item for key, item in identity.items()})
    result.update(identity)
    result['binding'] = digest(result)
    return result


def immutable(row):
    result = {key: copy.deepcopy(row[key]) for key in ('Id', 'Created', 'Name', 'Image', 'Config', 'HostConfig', 'Mounts')}
    result['Mounts'].sort(key=lambda mount: json.dumps(mount, sort_keys=True))
    host = result['HostConfig']
    if 'OomKillDisable' in host and host['OomKillDisable'] is None:
        host['OomKillDisable'] = False
    return result


def created_spec(row, binding, image):
    spec = binding['spec']
    require(row['Image'] == spec['Image'] and row['Name'] == '/' + binding['name'], 'PUBLISHER_CREATE_IDENTITY')
    defaults = image['Config']
    for key, value in spec.items():
        if key == 'HostConfig':
            for field, expected in value.items():
                if field == 'RestartPolicy':
                    expected = dict(MaximumRetryCount=0, **expected)
                require(row['HostConfig'].get(field) == expected, 'PUBLISHER_CREATE_HOST_SPEC')
        elif key == 'Env':
            expected = dict(item.split('=', 1) for item in defaults.get('Env') or [])
            expected.update(item.split('=', 1) for item in value)
            require(dict(item.split('=', 1) for item in row['Config']['Env']) == expected, 'PUBLISHER_CREATE_ENV')
        elif key == 'Labels':
            require(row['Config']['Labels'] == dict(defaults.get('Labels') or {}, **value), 'PUBLISHER_CREATE_LABELS')
        else:
            require(row['Config'].get(key) == value, 'PUBLISHER_CREATE_CONFIG_SPEC')


def lifecycle(row, binding, created, network_ids, ready=False):
    if row is None:
        return 'ABSENT'
    require(created is not None and immutable(row) == created and row['Image'] == binding['spec']['Image'] and
            row['Name'] == '/' + binding['name'] and
            all(row['Config']['Labels'].get(key) == value for key, value in binding['spec']['Labels'].items()),
            'PUBLISHER_IDENTITY_SPEC_CONFLICT')
    networks = row['NetworkSettings']['Networks']
    require(set(networks) <= set(network_ids) and all(
        endpoint['NetworkID'] in ('', network_ids[name]) for name, endpoint in networks.items()),
        'PUBLISHER_NETWORK_IDENTITY_CONFLICT')
    state = row['State']
    never = state['StartedAt'] == '0001-01-01T00:00:00Z' and row['RestartCount'] == 0
    if not state['Running']:
        if never and state['Status'] == 'created':
            return 'CREATED_NEVER_STARTED' if set(networks) == set(network_ids) else 'NETWORK_INCOMPLETE'
        if state['Status'] in ('exited', 'dead') or not never:
            return 'STOPPED_AFTER_START'
        return 'START_INCOMPLETE'
    require(set(networks) == set(network_ids) and not state.get('Restarting') and
            not state.get('Paused'), 'PUBLISHER_RUNNING_NETWORK_OR_STATE_CONFLICT')
    require(all(endpoint['NetworkID'] == network_ids[name] for name, endpoint in networks.items()),
            'PUBLISHER_NETWORK_IDENTITY_CONFLICT')
    return 'READY' if ready else 'RUNNING_NOT_READY'


class PublisherAdmission:
    def __init__(self, binding, engine, bridges, journal):
        self.binding, self.engine, self.bridges, self.journal = binding, engine, bridges, journal
        require(bridges is not None and set(binding['networks']) == set(bridges.specifications),
                'PUBLISHER_BRIDGE_BINDING')
        self.epoch, self.serial, self.created, self.network_ids = None, 0, None, None
        self.effects = {}
        record(journal, 'publisher-binding', binding)

    def write(self, category, value):
        self.serial += 1
        record(self.journal, 'publisher-%08d-%s' % (self.serial, category), value)

    def networks(self):
        current = {name: self.bridges.inspect(self.engine, name)['Id'] for name in self.binding['networks']}
        require(self.network_ids is None or current == self.network_ids, 'PUBLISHER_NETWORK_IDENTITY_CONFLICT')
        self.network_ids = current

    def control(self, request):
        require(request['binding'] == self.binding['binding'], 'PUBLISHER_BINDING_CHANGED')
        require(request['action'] in ('fence', 'observe', 'read'), 'PUBLISHER_CONTROL_ACTION')
        self.networks()
        if request['action'] == 'fence':
            epoch = secrets.token_hex(32)
            self.write('fence', dict(epoch=epoch, previous=self.epoch, binding=self.binding['binding']))
            self.epoch = epoch
        elif request['action'] == 'observe':
            require(request['epoch'] == self.epoch and self.epoch is not None, 'PUBLISHER_FENCED')
        return copy.deepcopy(dict(binding=self.binding['binding'], epoch=self.epoch,
            effects=self.effects, created=self.created, networks=self.network_ids))

    def target(self, request, path, body):
        identifier = self.created['Id'] if self.created else None
        aliases = {self.binding['name'], identifier}
        if path == '/containers/create':
            query = parse_qs(urlsplit(request['RequestURI']).query)
            return query.get('name') == [self.binding['name']] or any(
                key.startswith('fc.publisher.') for key in body.get('Labels', {}))
        if path.startswith('/networks/') and body.get('Container') in aliases - {None}:
            return True
        found = re.fullmatch('/containers/([^/]+)(?:/.*)?', path)
        if found:
            if found[1] in aliases:
                return True
            row = self.engine.get('/containers/' + found[1] + '/json')
            return row['Name'] == '/' + self.binding['name'] or row['Id'] == identifier
        if path.startswith('/exec/'):
            row = self.engine.get('/exec/' + path.split('/')[2] + '/json')
            return row['ContainerID'] == identifier
        return False

    def authorize(self, request, path, request_identity):
        if not path.startswith(('/containers/', '/networks/', '/exec/')):
            return
        body = json.loads(base64.b64decode(request.get('RequestBody') or 'e30=', validate=True))
        if not self.target(request, path, body):
            return
        headers = {key.lower(): value for key, value in request.get('RequestHeaders', {}).items()}
        require(headers.get('x-fc-publisher-epoch') == self.epoch and self.epoch is not None and
                headers.get('x-fc-publisher-binding') == self.binding['binding'], 'PUBLISHER_FENCED')
        require(request['RequestMethod'] == 'POST', 'PUBLISHER_MUTATION_UNSUPPORTED')
        self.networks()
        if path == '/containers/create':
            require(parse_qs(urlsplit(request['RequestURI']).query) == {'name': [self.binding['name']]} and
                    body == self.binding['spec'], 'PUBLISHER_CREATE_SPEC')
            effect = 'create'
        else:
            require(self.created is not None, 'PUBLISHER_NO_CREATE_RECEIPT')
            row = self.engine.get('/containers/' + self.created['Id'] + '/json')
            state = lifecycle(row, self.binding, self.created, self.network_ids)
            require(state in ('CREATED_NEVER_STARTED', 'NETWORK_INCOMPLETE'), 'PUBLISHER_FIRST_START_ONLY')
            require(all(value['state'] == 'DONE' for value in self.effects.values()), 'PUBLISHER_DISPATCH_UNKNOWN')
            if path == '/containers/' + self.created['Id'] + '/start':
                require(state == 'CREATED_NEVER_STARTED' and not body, 'PUBLISHER_START_PRECONDITION')
                effect = 'start'
            else:
                names = [name for name in self.binding['networks'] if path == '/networks/' + name + '/connect']
                require(len(names) == 1 and names[0] not in row['NetworkSettings']['Networks'] and body ==
                        dict(Container=self.created['Id'], EndpointConfig=dict(Aliases=[self.binding['name']])),
                        'PUBLISHER_CONNECT_PRECONDITION')
                effect = 'connect-' + names[0]
        require(effect not in self.effects, 'PUBLISHER_EFFECT_ALREADY_DISPATCHED')
        accepted = dict(state='PENDING', request=request_identity, epoch=self.epoch, effect=effect)
        self.write('accepted', accepted)
        self.effects[effect] = accepted

    def response(self, request, request_identity):
        matching = [value for value in self.effects.values() if value['request'] == request_identity and
                    value['state'] == 'PENDING']
        if not matching:
            return
        require(len(matching) == 1, 'PUBLISHER_RESPONSE_IDENTITY')
        accepted = matching[0]
        expected = 201 if accepted['effect'] == 'create' else 204 if accepted['effect'] == 'start' else 200
        status = request.get('ResponseStatusCode')
        completed = dict(accepted, state='DONE', status=status, response_boundary_observed=True)
        try:
            require(status is None or status == expected, 'PUBLISHER_RESPONSE_STATUS_UNKNOWN')
            identifier = self.created['Id'] if self.created else self.binding['name']
            row = self.engine.get('/containers/' + identifier + '/json')
            completed['observation'] = immutable(row)
            completed['engine_oom_kill_disable'] = row['HostConfig'].get('OomKillDisable')
            if accepted['effect'] == 'create':
                created_spec(row, self.binding, self.engine.get('/images/' + self.binding['spec']['Image'] + '/json'))
                created = immutable(row)
                require(lifecycle(row, self.binding, created, self.network_ids) in
                        ('CREATED_NEVER_STARTED', 'NETWORK_INCOMPLETE'), 'PUBLISHER_CREATE_LIFECYCLE')
                completed['created'] = created
            else:
                state = lifecycle(row, self.binding, self.created, self.network_ids)
                if accepted['effect'] == 'start':
                    require(state in ('RUNNING_NOT_READY', 'STOPPED_AFTER_START'), 'PUBLISHER_START_NOT_OBSERVED')
                    completed['started_at'] = row['State']['StartedAt']
                else:
                    network = accepted['effect'].removeprefix('connect-')
                    require(state == 'CREATED_NEVER_STARTED' and network in row['NetworkSettings']['Networks'],
                            'PUBLISHER_CONNECTION_NOT_OBSERVED')
                    completed['endpoint'] = row['NetworkSettings']['Networks'][network]
        except (ValueError, OSError, KeyError) as error:
            completed.update(state='UNKNOWN', observation_error=type(error).__name__, reason=str(error))
        self.write('response', completed)
        if 'created' in completed:
            self.created = completed['created']
        self.effects[accepted['effect']] = completed
