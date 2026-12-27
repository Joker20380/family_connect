"""deploy/friends/install-awg.py: the address network of a gateway, fixed for the two first and given for a server of the list."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('install_awg', Path(__file__).resolve().parents[1] / 'deploy/friends/install-awg.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_the_two_first_gateways_keep_their_networks():
    assert module.network_for('ru') == '10.84.0.0/16' and module.network_for('nl') == '10.83.0.0/16'
    with pytest.raises(AssertionError):
        module.network_for('nl', '10.83.0.0/16')


def test_a_server_of_the_list_gets_the_network_of_its_entry_in_the_catalogue():
    assert module.network_for('de-frankfurt-1', '10.91.0.0/16') == '10.91.0.0/16'
    assert module.network_for('fi-helsinki-12', '10.254.0.0/16') == '10.254.0.0/16'


@pytest.mark.parametrize('target, network', [
    ('de-frankfurt-1', None), ('de-frankfurt-1', '10.83.0.0/16'), ('de-frankfurt-1', '10.84.0.0/16'), ('de-frankfurt-1', '10.91.0.0/24'),
    ('de-frankfurt-1', '10.91.1.0/16'), ('de-frankfurt-1', '192.168.0.0/16'), ('de-frankfurt-1', '10.0.0.0/16'), ('de-frankfurt-1', '10.255.0.0/16'),
    ('nl-amsterdam-1', '10.91.0.0/16'), ('nl-amsterdam-2', '10.91.0.0/16'), ('DE-frankfurt-1', '10.91.0.0/16'), ('de-frankfurt-0', '10.91.0.0/16'),
    ('de', '10.91.0.0/16'), ('../de-frankfurt-1', '10.91.0.0/16')])
def test_wrong_names_and_networks_are_refused(target, network):
    with pytest.raises((AssertionError, ValueError, TypeError)):
        module.network_for(target, network)
