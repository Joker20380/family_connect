import copy
import json
from pathlib import Path
import sys

import pytest

from scripts import server_consumer_transport_v1 as transport


@pytest.fixture
def profile(monkeypatch):
    monkeypatch.setattr(transport, 'checked', lambda binding, owners=(0,): None)
    def binding(path):
        return dict(path=path, sha256='a'*64, uid=0, gid=0, mode=0o644)
    value = dict(schema=transport.SCHEMA, operation='server-consumer-test-0001',
        provenance='ISOLATED_NOT_PRODUCTION_ADMISSION', issued_at=100, expires_at=300,
        sources={'RU-renewal': transport.CANDIDATE, 'RU-directory': transport.BASELINE,
                 'NL1': transport.BASELINE, 'NL2': transport.BASELINE},
        files=dict(adapter=binding(str(Path(transport.__file__).resolve())),
                   python=binding(str(Path(sys.executable).resolve()))),
        endpoints={node: dict(address=address, listen_port=port) for node, address, port in
                   [('NL1', '185.10.158.212', 45012), ('NL2', '185.10.158.196', 45096)]}, consumers={})
    for consumer in transport.CONSUMERS:
        value['consumers'][consumer] = dict(uid=994 if consumer == 'load' else 0,
            gid=982 if consumer == 'load' else 0, ssh=binding('/run/original-ssh'), dependencies=[],
            routes={node: dict(address=endpoint['address'],
                account='family-restricted' if consumer in ('renewal', 'directory') else 'root',
                key=binding('/private/'+consumer), pins=binding('/pins/'+consumer))
                for node, endpoint in value['endpoints'].items()})
    return value


@pytest.mark.parametrize('consumer', sorted(transport.CONSUMERS))
@pytest.mark.parametrize('node', ['NL1', 'NL2'])
def test_exact_four_consumers_preserve_inner_identity_and_dynamic_endpoint(profile, consumer, node):
    spec = profile['consumers'][consumer]
    argv = transport.caller_argv(consumer, spec['routes'][node])
    result = transport.command(profile, consumer, argv, spec['uid'], spec['gid'], 150, '/config.json', 'b'*64)
    assert result[-len(argv):] == argv
    assert 'IdentityAgent=none' in result and 'ConnectionAttempts=1' in result
    assert '--stream '+node in result[-len(argv)-1]
    assert not any('40212' in item or '40196' in item for item in result)
    assert argv[-1] == {'renewal': 'restricted-sync', 'directory': 'restricted-sync',
                       'http': 'register', 'load': 'load'}[consumer]


@pytest.mark.parametrize('change', ['source', 'nl-candidate', 'uid', 'gid', 'target', 'role', 'port',
                                    'expiry', 'future', 'provenance', 'missing', 'origin', 'argv'])
def test_closed_contract(profile, change):
    consumer = 'http'
    spec = profile['consumers'][consumer]
    argv = transport.caller_argv(consumer, spec['routes']['NL1'])
    if change == 'source': profile['sources']['RU-renewal'] = transport.BASELINE
    if change == 'nl-candidate': profile['sources']['NL1'] = transport.CANDIDATE
    if change == 'uid': spec['uid'] = 1
    if change == 'gid': spec['gid'] = 1
    if change == 'target': spec['routes']['NL1']['address'] = '127.0.0.1'
    if change == 'role': spec['routes']['NL1']['account'] = 'family-restricted'
    if change == 'port': profile['endpoints']['NL2']['listen_port'] = 45012
    if change == 'expiry': profile['expires_at'] = 150
    if change == 'future': profile['issued_at'] = 151
    if change == 'provenance': profile['provenance'] = 'PRODUCTION'
    if change == 'missing': del profile['consumers']['directory']
    if change == 'origin': profile['files']['adapter']['path'] = '/other'
    if change == 'argv': argv += ['-o', 'ProxyCommand=other']
    with pytest.raises(ValueError):
        transport.command(profile, consumer, argv, 0, 0, 150, '/config.json', 'b'*64)


def test_expiry_does_not_fall_back_to_direct_http(profile):
    route = profile['consumers']['http']['routes']['NL1']
    with pytest.raises(ValueError, match='EXPIRED'):
        transport.command(profile, 'http', transport.caller_argv('http', route), 0, 0, 300, '/config', 'b'*64)


def test_route_config_duplicate_is_rejected():
    with pytest.raises(ValueError, match='DUPLICATE'):
        json.loads('{"expiry":1,"expiry":2}', object_pairs_hook=transport.unique)


def test_file_verification_failure_never_builds_command(profile, monkeypatch):
    def failed(binding):
        raise ValueError('FILE_HASH')
    monkeypatch.setattr(transport, 'checked', failed)
    with pytest.raises(ValueError, match='FILE_HASH'):
        transport.command(profile, 'http', [], 0, 0, 150, '/config', 'b'*64)
