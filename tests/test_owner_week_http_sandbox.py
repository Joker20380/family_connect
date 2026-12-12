import pytest

from scripts import owner_week_http_sandbox as native


@pytest.mark.parametrize('metadata', [{}, {'environment_files_dbus': None},
    {'environment_files_dbus': {'type': 'a(sb)'}},
    {'environment_files_dbus': {'type': 's', 'data': []}},
    {'environment_files_dbus': {'type': 'a(sb)', 'data': None}}])
def test_unobserved_environment_files_never_becomes_empty(metadata):
    with pytest.raises(ValueError, match='HTTP_ENVIRONMENT_FILES_UNKNOWN'):
        native.environment_files(metadata)


def test_observed_empty_environment_files_and_unbound_files():
    assert native.environment_files({'environment_files_dbus': {'type': 'a(sb)', 'data': []}}) == []
    with pytest.raises(ValueError, match='HTTP_ENVIRONMENT_FILES_BINDINGS_REQUIRED'):
        native.environment_files({'environment_files_dbus': {'type': 'a(sb)', 'data': [['/etc/private-env', False]]}})


def accepted():
    result = dict(binding_restored=True, operation='test', cases={})
    readbacks = {}
    for index, node in enumerate(native.NODES, 1):
        expected = dict(device=node, public_key=node + '-key', tcp_id=node + '-tcp',
                        address='10.91.' + str(index) + '.2/32', gateway_id='nl-amsterdam-' + str(index), catalog={})
        cases = {name: dict(started_at=index * 10 + offset, finished_at=index * 10 + offset + .1,
                            response=dict(status=status)) for offset, (name, status) in enumerate(
                                [('bad-proof', 400), ('positive', 200), ('spent-proof', 403), ('bad-binding', 503)])}
        cases['positive']['response']['body'] = dict(device=node, country='nl', address=expected['address'],
            tcp_id=expected['tcp_id'], gateway_id=expected['gateway_id'], catalog={})
        result['cases'][node] = dict(expected=expected, cases=cases, binding_negative_proof_consumed=1)
        record = dict(returncode=0, operation='test', at=index * 10 + 1.05,
                      request={name: expected[name] for name in ('device', 'public_key', 'tcp_id')},
                      response=dict(public_key=expected['public_key'], address=expected['address'], transport='amneziawg-3.1'))
        readbacks[node] = dict(records=[record], peers=[[1, expected['public_key']]],
            awg=expected['public_key'] + ' ' + expected['address'],
            tcp=dict(users=[dict(email=node + '@family.test', account=dict(id=expected['tcp_id']))]),
            state=dict(records={node: dict(applied=dict(allowed=True))}))
    return result, readbacks


def test_evaluator_positive_and_exact_reply():
    result, readbacks = accepted()
    assert native.evaluate(result, readbacks) == 'PASS'
    readbacks['nl1']['records'][0]['response']['unexpected'] = True
    with pytest.raises(Exception, match='HTTP_RECEIVER_REPLY'):
        native.evaluate(result, readbacks)


@pytest.mark.parametrize('defect', ['missing', 'binding', 'proof', 'tcp', 'awg', 'paid', 'cross-route'])
def test_independent_readbacks_fail_closed(defect):
    result, readbacks = accepted()
    if defect == 'missing':
        readbacks['nl1']['records'] = []
    elif defect == 'binding':
        result['binding_restored'] = False
    elif defect == 'proof':
        result['cases']['nl1']['binding_negative_proof_consumed'] = 0
    elif defect == 'tcp':
        readbacks['nl1']['tcp']['users'][0]['account']['id'] = 'other'
    elif defect == 'awg':
        readbacks['nl1']['peers'].append([2, 'other'])
    elif defect == 'paid':
        readbacks['nl1']['state']['records']['nl1']['applied']['allowed'] = False
    else:
        readbacks['nl2']['records'][0]['at'] = result['cases']['nl1']['cases']['bad-binding']['started_at']
    with pytest.raises(Exception):
        native.evaluate(result, readbacks)


def test_failed_identity_has_no_http_exec(monkeypatch, capsys):
    monkeypatch.setattr(native.os, 'getuid', lambda: 23)
    called = []
    monkeypatch.setattr(native.os, 'execv', lambda *args: called.append(args))
    with pytest.raises(Exception, match='ROOT_CLIENT_IDENTITY'):
        native.client()
    assert '"consumer": "http"' in capsys.readouterr().err
    assert not called
