import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from scripts import mesh_successor_load as load


def sample(identifier, now=None):
    value = dict(country=load.NODES[identifier], observed_at=int(time.time() if now is None else now),
                 cpu_percent=12.3, rx_mbps=1.2, tx_mbps=2.1, capacity_mbps=1000,
                 capacity_direction='duplex', capacity_basis='configured', channel_percent=.21,
                 load_percent=12.3, reason=None)
    if identifier != 'ru':
        value['gateway_id'] = identifier
    return value


@pytest.mark.parametrize('identifier', load.NODES)
def test_actual_sample_shape_and_preserved_timestamp(identifier):
    value = sample(identifier)
    assert load.validate_sample(value, identifier, time.time()) is value


@pytest.mark.parametrize('field,value', [
    ('country', 'ru'), ('gateway_id', 'nl-amsterdam-2'), ('observed_at', 1),
    ('observed_at', 'future'), ('observed_at', True),
    ('cpu_percent', float('nan')), ('cpu_percent', 101), ('rx_mbps', -1),
    ('capacity_mbps', 0), ('channel_percent', None), ('capacity_direction', 'sum'),
    ('private_profile', 'must-not-be-exported'),
])
def test_wrong_or_stale_sample_refuses(field, value):
    observed_at = time.time()
    received = sample('nl-amsterdam-1', observed_at)
    received[field] = int(observed_at) + 600 if value == 'future' else value
    with pytest.raises(ValueError):
        load.validate_sample(received, 'nl-amsterdam-1', observed_at)


def test_future_case_uses_execution_time_after_delayed_collection(monkeypatch):
    collection_time = 1796490660
    execution_time = collection_time + 600
    received = sample('nl-amsterdam-1', collection_time + 600)
    assert load.validate_sample(received, 'nl-amsterdam-1', execution_time) is received
    monkeypatch.setattr(time, 'time', lambda: execution_time)
    test_wrong_or_stale_sample_refuses('observed_at', 'future')


def test_unknown_capacity_remains_unknown():
    value = sample('ru')
    value.update(capacity_mbps=None, channel_percent=None, load_percent=None, reason='capacity-unknown')
    assert load.validate_sample(value, 'ru', time.time())['load_percent'] is None


@pytest.fixture
def output(tmp_path, monkeypatch):
    identity = os.geteuid(), os.getegid()
    monkeypatch.setattr(load, 'IDENTITY', identity)
    destination = tmp_path / 'snapshot.json'
    plan = dict(nodes={identifier: {} for identifier in load.NODES})
    monkeypatch.setattr(load, 'plan_read', lambda *args: plan)
    monkeypatch.setattr(load, 'remote', lambda config, identifier, deadline: sample(identifier))
    return destination


def test_fresh_all_nodes_roundtrip_and_repeat_are_observation_only(output):
    result = load.run('/bound', 'a' * 64, output, 'sample')
    assert result['result'] == 'CURRENT'
    before = output.read_bytes()
    observed = load.run('/bound', 'a' * 64, output, 'status')
    assert observed['public']['nodes']['nl-amsterdam-1'] == observed['public']['gateways']['nl']
    assert observed['public']['gateways']['ru']['country'] == 'ru'
    assert observed['expires_at'] <= observed['sampled_at'] + 90
    assert load.run('/bound', 'a' * 64, output, 'status') == observed
    assert output.read_bytes() == before


def test_missing_one_node_does_not_publish_partial_or_previous_load(output, monkeypatch):
    load.run('/bound', 'a' * 64, output, 'sample')

    def failed(config, identifier, deadline):
        if identifier == 'nl-amsterdam-2':
            raise subprocess.TimeoutExpired('readonly-load', 6)
        return sample(identifier)

    monkeypatch.setattr(load, 'remote', failed)
    assert load.run('/bound', 'a' * 64, output, 'sample')['result'] == 'UNAVAILABLE'
    assert 'public' not in json.loads(output.read_bytes())
    assert load.run('/bound', 'a' * 64, output, 'status')['result'] == 'UNAVAILABLE'


def test_no_sample_or_old_snapshot_never_becomes_current(output, monkeypatch):
    assert load.run('/bound', 'a' * 64, output, 'status')['reason'] == 'NO_SUCCESSOR_SAMPLE'
    load.run('/bound', 'a' * 64, output, 'sample')
    actual = time.time()
    monkeypatch.setattr(load.time, 'time', lambda: actual + 91)
    before = output.read_bytes()
    assert load.run('/bound', 'a' * 64, output, 'status')['result'] == 'UNAVAILABLE'
    assert output.read_bytes() == before


def test_changed_output_pin_or_owner_refuses(output):
    load.run('/bound', 'a' * 64, output, 'sample')
    with pytest.raises(ValueError, match='LOAD_OUTPUT_BINDING'):
        load.run('/bound', 'b' * 64, output, 'status')
    output.chmod(0o666)
    with pytest.raises(ValueError, match='LOAD_FILE_METADATA'):
        load.run('/bound', 'a' * 64, output, 'status')


def test_symlink_output_is_not_followed(output, tmp_path):
    other = tmp_path / 'history'
    other.write_text('original historical snapshot')
    output.symlink_to(other)
    with pytest.raises(ValueError, match='LOAD_UNSAFE_PATH'):
        load.run('/bound', 'a' * 64, output, 'sample')
    assert other.read_text() == 'original historical snapshot'


@pytest.mark.parametrize('program,reason', [
    ('import sys;sys.stdout.write("x"*5000)', 'LOAD_RESPONSE_SIZE'),
    ('import sys;sys.stderr.write("x"*5000)', 'LOAD_RESPONSE_SIZE'),
    ('import time;time.sleep(5)', 'LOAD_READ_DEADLINE'),
    ('raise SystemExit(4)', 'LOAD_TRANSPORT_FAILED'),
])
def test_transport_is_bounded_and_child_is_reaped(program, reason):
    with pytest.raises(ValueError, match=reason):
        load.transport([sys.executable, '-I', '-c', program], time.monotonic() + .2, {})


def test_actual_readonly_transport_bytes():
    assert load.transport([sys.executable, '-I', '-c', 'print("{}")'], time.monotonic() + 2, {}) == b'{}\n'


def test_exact_projection_and_physical_roles(tmp_path, monkeypatch):
    monkeypatch.setattr(load, 'IDENTITY', (os.geteuid(), os.getegid()))
    tmp_path.chmod(0o755)
    output = tmp_path / 'snapshot.json'
    plan = dict(schema=load.CONFIG, identity=dict(uid=os.geteuid(), gid=os.getegid()), output=str(output),
                ssh={}, nodes={identifier: dict(host='10.254.93.' + str(11 + index),
                    key={}, known_hosts={}, country=country, gateway_id=identifier)
                    for index, (identifier, country) in enumerate(load.NODES.items())})
    raw = json.dumps(plan).encode()
    monkeypatch.setattr(load, 'read_file', lambda *args: raw)
    monkeypatch.setattr(load, 'pinned', lambda *args, **kwargs: '/usr/bin/ssh')
    assert load.plan_read('/config', hashlib.sha256(raw).hexdigest(), output) == plan
    for role, changed in [('nl-amsterdam-1', '186.246.45.246'), ('nl-amsterdam-2', '10.254.93.11')]:
        altered = copy.deepcopy(plan)
        altered['nodes'][role]['host'] = changed
        raw = json.dumps(altered).encode()
        with pytest.raises(ValueError):
            load.plan_read('/config', hashlib.sha256(raw).hexdigest(), output)
    raw = json.dumps(plan).encode()
    with pytest.raises(ValueError, match='LOAD_OUTPUT_MAPPING'):
        load.plan_read('/config', hashlib.sha256(raw).hexdigest(), tmp_path / 'wrong')
