"""SERVER-LIST-20261226: a server of the signed list is a node of the transport policy by the form of its identifier."""
import json

import pytest

from control.friends import transport_policy as policy


def write(root, hosts):
    path = root / 'transport-enforcement.json'
    path.write_text(json.dumps(dict(schema=1, profile=policy.PROFILE, enabled=True, hosts=hosts)))
    path.chmod(0o600)


BUILT_IN = {'185.251.89.19': 'gateway-ru', '185.10.158.212': 'nl-amsterdam-1', '185.10.158.196': 'nl-amsterdam-2'}


def test_known_nodes_are_the_three_of_before_and_every_identifier_of_the_form():
    assert all(policy.known_node(node) for node in policy.NODES)
    assert policy.known_node('de-frankfurt-1') and policy.known_node('fi-helsinki-12')
    assert not policy.known_node('DE-frankfurt-1') and not policy.known_node('de-frankfurt-0') and not policy.known_node('nl') and not policy.known_node(None)
    assert policy.NODES == ('gateway-ru', 'nl-amsterdam-1', 'nl-amsterdam-2'), 'the reconcilers still deliver to these three'


def test_enforcement_takes_a_listed_server_beside_the_three_and_answers_none_for_a_host_not_under_it(tmp_path):
    assert policy.node_for_host(tmp_path, '192.0.2.40') is None, 'no enforcement, no node'
    write(tmp_path, dict(BUILT_IN, **{'192.0.2.40': 'de-frankfurt-1'}))
    assert policy.enabled(tmp_path)
    assert policy.node_for_host(tmp_path, '192.0.2.40') == 'de-frankfurt-1' and policy.node_for_host(tmp_path, '185.10.158.212') == 'nl-amsterdam-1'
    assert policy.node_for_host(tmp_path, '192.0.2.41') is None, 'a server not under enforcement gets no decision, as before enforcement'


@pytest.mark.parametrize('hosts', [
    {'185.251.89.19': 'gateway-ru', '185.10.158.212': 'nl-amsterdam-1'},            # one of the three is missing
    dict(BUILT_IN, **{'192.0.2.40': 'DE-frankfurt-1'}),                              # not the form
    dict(BUILT_IN, **{'192.0.2.40': 'nl-amsterdam-1'}),                              # one node at two hosts
])
def test_an_inventory_that_is_not_whole_or_not_of_the_form_is_refused(tmp_path, hosts):
    write(tmp_path, hosts)
    with pytest.raises(ValueError):
        policy.enabled(tmp_path)
