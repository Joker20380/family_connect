"""Partition the full collected suite by its explicit UID/interpreter contract."""
import json
import os
from pathlib import Path
import sys

import pytest

ROOT_FILES = frozenset(('tests/test_profile_store.py', 'tests/test_profile_snapshot.py',
                        'tests/test_ci_root_pytest.py',
                        'tests/test_restricted_maintenance.py', 'tests/test_mesh_whole_state.py',
                        'tests/test_mesh_receiver_entrypoint.py', 'tests/test_mesh_receiver_retirement.py',
                        'tests/test_mesh_ssh_retirement.py', 'tests/test_mesh_mailbox.py',
                        'tests/test_mesh_static_close.py', 'tests/test_mesh_sender_retirement.py',
                        'tests/test_mesh_host_rpc.py', 'tests/test_mesh_host_observation.py',
                        'tests/test_mesh_runtime_history.py', 'tests/test_mesh_closure_rpc.py',
                        'tests/test_mesh_closure_proof.py', 'tests/test_mesh_closure_host.py',
                        'tests/test_mesh_physical_cohort_inputs.py',
                        'tests/test_mesh_capture_delivery.py', 'tests/test_mesh_capture_rpc.py',
                        'tests/test_mesh_successor_receiver.py', 'tests/test_mesh_successor_host.py',
                        'tests/test_mesh_successor_distributed.py', 'tests/test_mesh_successor_maintenance.py',
                        'tests/test_mesh_physical_normal_inputs.py'))
ROOT_CLASS = 'tests/test_gateway_credential_publication.py::IsolatedRootTests::'
SNAPSHOT_FILE = 'tests/test_profile_snapshot_launcher.py'
NATIVE314_FILES = frozenset((
    'tests/test_capture_launch.py', 'tests/test_capture_renewal_state.py',
    'messenger/tests/test_control_ha_mailbox_fence.py',
    'messenger/tests/test_control_ha_mailbox_links.py',
    'messenger/tests/test_control_ha_mailbox_startup.py',
    'tests/test_control_ha_legacy_http.py', 'tests/test_control_ha_legacy_support.py',
    'tests/test_control_ha_support_quiesce.py', 'tests/test_control_ha_support_exit.py',
    'tests/test_control_ha_support_replace.py', 'tests/test_control_ha_support_witness.py',
    'tests/test_control_ha_support_terminal.py', 'tests/test_control_ha_support_terminal_native.py',
    'tests/test_control_ha_support_handoff.py', 'tests/test_control_ha_support_handoff_system.py'))
CONTEXTS = ('standard', 'root', 'snapshot314', 'native314')


def context(nodeid):
    path = nodeid.split('::')[0]
    if path in ROOT_FILES or nodeid.startswith(ROOT_CLASS):
        return 'root'
    if path in NATIVE314_FILES:
        return 'native314'
    return 'snapshot314' if path == SNAPSHOT_FILE else 'standard'


def pytest_addoption(parser):
    parser.addoption('--fixture-context', choices=(*CONTEXTS, 'inventory'))
    parser.addoption('--fixture-collection', type=Path)


def pytest_collection_modifyitems(config, items):
    selected = config.getoption('--fixture-context')
    if not selected:
        return
    if selected == 'root' and os.geteuid() != 0:
        raise pytest.UsageError('Ownership fixtures require isolated UID 0')
    if selected in ('standard', 'snapshot314', 'native314') and os.geteuid() == 0:
        raise pytest.UsageError('Non-ownership fixtures must run unprivileged')
    if selected in ('snapshot314', 'native314') and (sys.version_info[:2] != (3, 14) or
                                                   not sys._is_gil_enabled()):
        raise pytest.UsageError('Native fixtures require Python 3.14 with GIL')
    groups = {name: [] for name in CONTEXTS}
    for item in items:
        groups[context(item.nodeid)].append(item.nodeid.split('[')[0])
    groups = {name: sorted(values) for name, values in groups.items()}
    output = config.getoption('--fixture-collection')
    if output:
        output.write_text(json.dumps(groups, sort_keys=True))
    if selected != 'inventory':
        rejected = [item for item in items if context(item.nodeid) != selected]
        items[:] = [item for item in items if context(item.nodeid) == selected]
        config.hook.pytest_deselected(items=rejected)
        if not items:
            raise pytest.UsageError('Empty required fixture context: ' + selected)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    if item.config.getoption('--fixture-context'):
        print('\nFIXTURE TEST: ' + item.nodeid.split('[')[0], flush=True)
    previous = os.umask(0o022)
    os.umask(previous)
    try:
        yield
    finally:
        os.umask(previous)
