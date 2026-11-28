"""Exact two-bridge enrollment, not general Docker network administration."""
import json
import re

from control.capture_native import require


FIELDS = {'Name', 'Driver', 'Internal', 'Attachable', 'Ingress', 'EnableIPv6', 'IPAM', 'Options', 'Labels'}


class Bridges:
    def __init__(self, specifications):
        require(isinstance(specifications, list) and len(specifications) == 2, 'DOCKER_BRIDGE_PAIR_REQUIRED')
        self.specifications = {}
        for value in specifications:
            require(set(value) == FIELDS and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', value['Name']) and
                    value['Name'] not in ('bridge', 'host', 'none') and value['Driver'] == 'bridge' and
                    type(value['Internal']) is bool and type(value['EnableIPv6']) is bool and
                    value['Attachable'] is False and value['Ingress'] is False,
                    'DOCKER_BRIDGE_SPECIFICATION')
            require(value['IPAM'].get('Driver') == 'default' and isinstance(value['IPAM'].get('Config'), list) and
                    len(value['IPAM']['Config']) in (1, 2) and value['IPAM'].get('Options') in ({}, None) and
                    all(set(entry) <= {'Subnet', 'Gateway', 'IPRange', 'AuxiliaryAddresses'} and 'Subnet' in entry
                        for entry in value['IPAM']['Config']) and
                    isinstance(value['Options'], dict) and isinstance(value['Labels'], dict),
                    'DOCKER_BRIDGE_IPAM')
            require(not value['Options'], 'DOCKER_BRIDGE_DRIVER_OPTIONS_UNSUPPORTED')
            require(value['Name'] not in self.specifications, 'DOCKER_BRIDGE_DUPLICATE')
            self.specifications[value['Name']] = json.loads(json.dumps(value))

    def create(self, body):
        require(body == self.specifications.get(body.get('Name')), 'DOCKER_BRIDGE_CREATE_NOT_PINNED')
        return True

    def inspect(self, engine, identifier):
        require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', identifier), 'DOCKER_BRIDGE_IDENTIFIER')
        value = engine.get('/networks/' + identifier)
        expected = self.specifications.get(value['Name'])
        require(expected is not None and identifier in (value['Name'], value['Id']), 'DOCKER_BRIDGE_NOT_PINNED')
        observed = {key: value.get(key) for key in FIELDS}
        for key in ('Options', 'Labels'):
            observed[key] = observed[key] or {}
        observed['IPAM'] = dict(observed['IPAM'], Options=observed['IPAM'].get('Options') or {})
        normalized = dict(expected, IPAM=dict(expected['IPAM'], Options=expected['IPAM'].get('Options') or {}))
        require(observed == normalized and value['Scope'] == 'local', 'DOCKER_BRIDGE_CONFIGURATION_CHANGED')
        return value

    def connect(self, scope, identifier, body):
        require(set(body) == {'Container', 'EndpointConfig'} and isinstance(body['Container'], str) and
                re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}', body['Container']), 'DOCKER_BRIDGE_CONNECT_FORM')
        endpoint = body['EndpointConfig']
        require(isinstance(endpoint, dict) and set(endpoint) <= {'Aliases'} and
                isinstance(endpoint.get('Aliases', []), list) and len(endpoint.get('Aliases', [])) <= 8 and
                all(isinstance(alias, str) and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', alias)
                    for alias in endpoint.get('Aliases', [])), 'DOCKER_BRIDGE_ENDPOINT_UNSUPPORTED')
        self.inspect(scope.engine, identifier)
        require(scope.container(body['Container']), 'DOCKER_BRIDGE_FOREIGN_CONTAINER')
        return True
