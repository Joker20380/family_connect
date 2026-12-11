"""Pinned native continuity checks; only clocks and external engine IO are isolated."""
import ast
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace


def fixture_function(source, name):
    tree = ast.parse(source.read_text())
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    assert len(selected) == 1
    namespace = {}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(source), 'exec'), namespace)
    return namespace[name]


def prepare(inputs, work, source, archive):
    sys.path[:0] = [str(archive), str(source)]
    from control.friends.access import Access
    from control.friends import paid_beta
    assert str(archive) in paid_beta.__file__ and str(archive) in sys.modules[Access.__module__].__file__
    shutil.copyfile(inputs/'access.db', work/'access.db')
    access = Access(work/'access.db', clock=lambda: 1800000000)
    with access.db() as database:
        before = database.execute('SELECT * FROM devices').fetchall()
        assert len(before) == 1
        device = SimpleNamespace(reference=before[0]['device'])
    bindings = fixture_function(source/'tests/fixtures/mesh_host_rpc/capture_inputs.py', 'seed_paid')(
        access, device, 1800000000)
    with access.db() as database:
        assert [tuple(row) for row in database.execute('SELECT * FROM devices')] == [tuple(row) for row in before]
        support = database.execute('SELECT support_id FROM device_support').fetchone()[0]
    shutil.copyfile(work/'access.db', work/'delivered.db')
    assert (work/'access.db').read_bytes() == (work/'delivered.db').read_bytes()
    with paid_beta.connection(work/'access.db', write=True) as database:
        paid_beta.apply_event(database, support, 'revoke', 'fixture-revoke-event', 'synthetic-only', now=1800000065)
    (work/'bindings.json').write_text(json.dumps(bindings))
    print('PINNED_ENROLLMENT_ONE_DEVICE_IDENTITY_PRESERVED')


def snapshots(inputs, work, source):
    archive = inputs/'paid-reconcile.pyz'
    sys.path.insert(0, str(archive))
    from control.friends import transport_policy as policy
    assert str(archive) in policy.__file__
    result = {}
    for role, node in zip(('RU', 'NL1', 'NL2'), policy.NODES):
        result[role] = dict(
            initial=policy.snapshot(work/'delivered.db', node, clock=lambda: 1800000000),
            successor=policy.snapshot(work/'delivered.db', node, clock=lambda: 1800000060),
            revoked=policy.snapshot(work/'access.db', node, clock=lambda: 1800000065),
            noncohort=policy.snapshot(inputs/'access.db', node, clock=lambda: 1800000060))
    (work/'snapshots.json').write_text(json.dumps(result))
    root = work/'payload-source'
    access_root = root/'friends-access'
    access_root.mkdir(parents=True)
    (access_root/'venv').symlink_to(sys.prefix, target_is_directory=True)
    shutil.copyfile(inputs/'access.db', access_root/'access.db')
    shutil.copyfile(archive, root/'paid-reconcile.pyz')
    from control.friends.access import Access
    access = Access(access_root/'access.db')
    with access.db() as database:
        device = SimpleNamespace(reference=database.execute('SELECT device FROM devices').fetchone()[0])
    bindings = fixture_function(source/'tests/fixtures/mesh_host_rpc/capture_inputs.py', 'seed_paid')(
        access, device, int(time.time()))
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    before = digest(access.path)
    tree = ast.parse((source/'tests/fixtures/mesh_host_rpc/closure_agent.py').read_text())
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ('identity_bindings', 'payload')]
    namespace = dict(Path=lambda spelling: archive, ROLE='RU', read=lambda name: bindings,
        closure=SimpleNamespace(static=SimpleNamespace(BASE=root, LEGACY_PAID='paid-reconcile.pyz',
            SOURCES={'paid-reconcile.pyz': digest(archive)})),
        host=SimpleNamespace(pin=lambda path: dict(sha256=digest(path))), json=json,
        native=SimpleNamespace(NODES={'RU': 'gateway-ru'}, command=lambda arguments:
            subprocess.run(arguments, check=True, capture_output=True)))
    exec(compile(ast.Module(body=functions, type_ignores=[]), 'closure_agent.py', 'exec'), namespace)
    started = int(time.time())
    payload = namespace['payload']()
    decision = payload['paid']['decisions'][0]
    assert all(payload[name] == value == decision[name] for name, value in bindings.items())
    assert started <= decision['observed_at'] <= int(time.time())
    assert decision['valid_until'] == decision['observed_at']+120 and decision['cohort']
    assert digest(access.path) == before
    print('PINNED_READ_ONLY_SNAPSHOTS')


def native_case(inputs, work, role):
    archive = inputs/role/'paid-transport.pyz'
    sys.path.insert(0, str(archive))
    from control.friends import transport_gateway as transport, transport_policy as policy
    assert str(archive) in transport.__file__ and str(archive) in policy.__file__
    specification = importlib.util.spec_from_file_location('retained_native', inputs/role/'gateway.py')
    native = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = native
    specification.loader.exec_module(native)
    envelopes = json.loads((work/'snapshots.json').read_bytes())[role]
    bindings = json.loads((work/'bindings.json').read_bytes())
    initial = envelopes['initial']['decisions'][0]
    successor = envelopes['successor']['decisions'][0]
    assert all(initial[name] == value == successor[name] for name, value in bindings.items())
    assert initial['cohort'] and initial['allowed'] and initial['state'] == 'active' and initial['revision'] == 1
    assert initial['valid_until'] == initial['observed_at']+120
    assert successor['valid_until'] > initial['valid_until']
    assert all(initial[name] == successor[name] for name in ('cohort', 'revision', 'paid_until', 'grace_until'))
    now, monotonic, boot = [1800000000], [1000], ['original-boot']
    transport.boot_id = lambda: boot[0]
    live, users = {}, []

    def forbidden(*args, **kwargs):
        raise AssertionError('REAL_SUBPROCESS_FORBIDDEN')

    subprocess.Popen = forbidden
    subprocess.run = forbidden

    def external(arguments):
        if arguments[:2] == ['systemctl', 'restart']:
            assert arguments[2] == transport.SERVICES[1]
            config = json.loads((native.ROOT.parent/'friends-tcp/server.json').read_bytes())
            clients = next(item for item in config['inbounds'] if item['tag'] == 'friends')['settings']['clients']
            users[:] = [dict(email=item['email'], account=dict(id=item['id'], flow=item['flow'])) for item in clients]
            return b''
        if Path(arguments[0]).name == 'awg':
            if arguments[1] == 'show':
                return ''.join(public+' '+address+'\n' for public, address in live.items()).encode()
            assert arguments[1:4] == ['set', native.IFACE, 'peer']
            if arguments[5] == 'remove':
                live.pop(arguments[4], None)
            else:
                assert arguments[5] == 'allowed-ips'
                live[arguments[4]] = arguments[6]
            return b''
        if Path(arguments[0]).name == 'xray' and arguments[1:3] == ['api', 'inbounduser']:
            return json.dumps(dict(users=users)).encode()
        raise AssertionError('UNEXPECTED_EXTERNAL_EFFECT')

    transport.execute = external

    def setup(label):
        native.ROOT = work/role/label/'friends-awg'
        native.ROOT.mkdir(parents=True)
        tcp = native.ROOT.parent/'friends-tcp'
        tcp.mkdir()
        for name in ('settings.json', 'transport-enforcement.json'):
            shutil.copyfile(inputs/role/name, native.ROOT/name)
        (tcp/'server.json').write_text(json.dumps(dict(inbounds=[dict(tag='friends', settings=dict(clients=[]))])))
        now[0], monotonic[0], boot[0] = 1800000000, 1000, 'original-boot'
        live.clear()
        users.clear()
        engine = transport.Gateway(native, clock=lambda: now[0], monotonic=lambda: monotonic[0], run=external)
        transport.write(engine.path, dict(schema=1, node=engine.node, records={}, observed_at=now[0]))
        native.paid_engine = lambda: engine
        return engine

    def publish(envelope, register=False):
        decision = envelope['decisions'][0]
        request = dict(paid=envelope, **{name: decision[name] for name in bindings}) if register else dict(
            operation='reconcile', paid=envelope)
        sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(request).encode()))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            native.register()
        return json.loads(output.getvalue())

    def apply(engine, instant):
        now[0], monotonic[0] = instant, 1000+instant-1800000000
        with engine.serialized():
            engine.apply_serialized()

    def counts(engine):
        with native.database() as database:
            peers = database.execute('SELECT count(*) FROM peers').fetchone()[0]
        return len(engine.load()['records']), peers, len(live), len(users)

    def refuses(call, expected):
        try:
            call()
        except ValueError as error:
            assert str(error) == expected, str(error)
        else:
            raise AssertionError('EXPECTED_REFUSAL:'+expected)

    engine = setup('original-fail')
    old = copy.deepcopy(json.loads((inputs/role/'released-payload.json').read_bytes())['paid'])
    old.update(observed_at=1800000000)
    old['decisions'][0].update(observed_at=1800000000, valid_until=1800000120, paid_until=1800003600)
    publish(old, register=True)
    assert counts(engine) == (1, 1, 1, 1)
    now[0], monotonic[0] = 1800000060, 1060
    publish(envelopes['noncohort'])
    assert counts(engine) == (2, 1, 1, 1)
    assert engine.load()['records'][old['decisions'][0]['device']]['decision'] == old['decisions'][0]
    apply(engine, 1800000121)
    assert counts(engine) == (2, 1, 0, 0)
    aligned = dict(old['decisions'][0], **bindings)
    refuses(lambda: policy.successor(aligned, envelopes['noncohort']['decisions'][0]), 'TERMINAL_DECISION')

    engine = setup('fixed-pass')
    publish(envelopes['initial'], register=True)
    assert counts(engine) == (1, 1, 1, 1)
    now[0], monotonic[0] = 1800000060, 1060
    assert publish(envelopes['successor'])['result'] == 'applied'
    assert counts(engine) == (1, 1, 1, 1)
    assert engine.load()['records'][bindings['device']]['decision'] == successor
    refuses(lambda: publish(envelopes['initial']), 'STALE_OR_CONFLICTING_DECISION')
    for field in ('device', 'public_key', 'tcp_id'):
        foreign = dict(successor, **{field: old['decisions'][0][field]})
        refuses(lambda: policy.successor(initial, foreign), 'BINDING_CONFLICT')
        envelope = dict(envelopes['successor'], decisions=[foreign])
        refuses(lambda: publish(envelope), 'DUPLICATE_GATEWAY_BINDING' if field == 'device' else 'BINDING_CONFLICT')
    incompatible = dict(successor, paid_until=successor['paid_until']+1)
    refuses(lambda: publish(dict(envelopes['successor'], decisions=[incompatible])), 'STALE_OR_CONFLICTING_DECISION')
    assert counts(engine) == (1, 1, 1, 1)
    apply(engine, 1800000121)
    assert counts(engine) == (1, 1, 1, 1)
    assert engine.allowed(engine.load()['records'][bindings['device']])
    assert live == {bindings['public_key']: '10.254.90.2/32'}
    assert users[0]['email'] == bindings['device']+'@family.test' and users[0]['account']['id'] == bindings['tcp_id']
    apply(engine, 1800000181)
    assert counts(engine) == (1, 1, 0, 0)

    engine = setup('revocation')
    publish(envelopes['initial'], register=True)
    now[0], monotonic[0] = 1800000065, 1065
    publish(envelopes['revoked'])
    assert counts(engine) == (1, 1, 0, 0)
    refuses(lambda: publish(envelopes['successor']), 'TERMINAL_DECISION')
    assert counts(engine) == (1, 1, 0, 0)

    engine = setup('expiry')
    publish(envelopes['initial'], register=True)
    apply(engine, 1800000121)
    assert counts(engine) == (1, 1, 0, 0)

    engine = setup('boot-fencing')
    publish(envelopes['initial'], register=True)
    apply(engine, 1800000010)
    cached = engine.load()['records'][bindings['device']]
    assert engine.allowed(cached) and counts(engine) == (1, 1, 1, 1)
    boot[0] = 'different-boot'
    assert now[0] < initial['valid_until'] and monotonic[0] < cached['deadline']
    assert not engine.allowed(cached)
    apply(engine, 1800000010)
    assert counts(engine) == (1, 1, 0, 0)
    print(role, 'ORIGINAL_FAIL_1_TO_2 FIXED_PASS_1_TO_1 PEERS_1_TO_1 IDENTITY_RENEWAL_EXPIRY_BOOT_PASS')


if __name__ == '__main__':
    os.umask(0o077)
    action, inputs, work = sys.argv[1:4]
    inputs, work = Path(inputs), Path(work)
    if action == 'prepare':
        prepare(inputs, work, Path(sys.argv[4]), Path(sys.argv[5]))
    elif action == 'snapshots':
        snapshots(inputs, work, Path(sys.argv[4]))
    else:
        native_case(inputs, work, action)
