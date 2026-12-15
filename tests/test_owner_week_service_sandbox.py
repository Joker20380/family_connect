import base64
import copy
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_native_inputs as native_inputs
from scripts import owner_week_load_sandbox as native_load
from scripts import owner_week_root_sandbox as native_root
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_successor as core


def test_native_unit_readback_requests_load_state_instead_of_inventing_absence(monkeypatch):
    requested = []
    def show(command, **options):
        assert command[:2] == ['systemctl', 'show']
        fields = command[command.index('-p') + 1].split(',')
        requested.extend(fields)
        values = dict(Id=command[2], LoadState='not-found', ActiveState='inactive')
        return SimpleNamespace(returncode=0, stdout='\n'.join(name + '=' + value for name, value in values.items()
            if name in fields).encode())
    monkeypatch.setattr(sandbox, 'run', show)
    observed = sandbox.unit_state('fc-native-offline-absent.service', allow_missing=True)
    assert 'LoadState' in requested
    assert observed['LoadState'] == 'not-found' and observed['read_returncode'] == 0


def test_native_topology_is_an_explicit_airgapped_fixture_profile(monkeypatch):
    monkeypatch.setattr(sandbox, 'LINKS', sandbox.LINKS)
    monkeypatch.setattr(sandbox, 'run', lambda *args: SimpleNamespace(stdout=b''))
    specification = dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY', production_credentials=[],
                         fixture_operation='preview-sandbox-' + 'a' * 16)
    sandbox.activate_native_topology(specification)
    assert {entry[2] for entry in sandbox.LINKS['RU']} == {'185.251.89.19'}
    assert all(entry[3] == '185.251.89.19' for role in ('NL1', 'NL2') for entry in sandbox.LINKS[role])
    monkeypatch.setattr(sandbox, 'run', lambda *args: SimpleNamespace(stdout=b'default via 10.0.0.1'))
    with pytest.raises(Exception, match='NATIVE_.*DEFAULT|NATIVE_.*NETWORK'):
        sandbox.activate_native_topology(specification)


@pytest.mark.parametrize('defect', [None, 'source', 'identity', 'helper', 'override', 'modules', 'carrier'])
def test_root_selection_preserves_installed_set_without_http(retained, tmp_path, monkeypatch, defect):
    previous, old, candidate, overrides = retained
    names = ['production_transport.py', 'scheduled_evaluate.py'] + ['module' + str(index) + '.py' for index in range(12)]
    modules, sources = {}, {}
    for name in names:
        raw = name.encode()
        path = native_root.RUNTIME + '/' + name
        target = tmp_path / 'executable_sources' / path.lstrip('/')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw + b'broken' if defect == 'source' and name == names[0] else raw)
        sources[path] = dict(sha256=core.digest(raw), mode=0o600, uid=0, gid=0)
        modules[name] = core.digest(raw)
    monkeypatch.setattr(native_root, 'SOURCE_SHA', core.digest(core.canonical(modules)))
    monkeypatch.setattr(native_root, 'CLIENTS', {name: (filename, modules[filename])
        for name, filename in [('renewal', names[0]), ('directory', names[1])]})
    properties = dict(User='root', Group='', Environment='', SupplementaryGroups='')
    report = dict(consumers={name: dict(unit=adapter.UNITS[name], installed_properties=properties,
        source_paths=list(sources)[:-1] if defect == 'modules' else list(sources)) for name in native_root.CLIENTS},
        executable_sources=sources, original_carriers=copy.deepcopy(previous['carriers']['files']),
        native_ready=False, vm_launch_allowed=False)
    report['consumers']['http'] = dict(native_ready=False, missing_sources=['not-selected'])
    if defect == 'helper':
        next(value for path, value in report['original_carriers'].items()
             if path.endswith('-root/owner_control_ssh.py'))['sha256'] = '0' * 64
    transitions = copy.deepcopy(overrides)
    if defect == 'override':
        transitions[adapter.UNITS['renewal']]['sha256'] = '0' * 64
    generation = copy.deepcopy(candidate)
    if defect == 'carrier':
        next(value for path, value in generation['carriers']['files'].items()
             if path.endswith('-root/owner_control_ssh.py'))['sha256'] = '0' * 64
    identity = dict(uid=0, gid=1 if defect == 'identity' else 0, groups=[0], environment_files=[])
    (tmp_path / 'inventory.private.json').write_text(json.dumps(report))
    if defect:
        with pytest.raises(core.Rejected, match='ROOT_'):
            native_root.selected_inputs(tmp_path, generation, transitions, identity)
    else:
        selected = native_root.selected_inputs(tmp_path, generation, transitions, identity)
        assert set(selected['consumers']) == {'renewal', 'directory'}
        assert selected['source_files'] == modules and len(modules) == 14
        assert report['native_ready'] is report['vm_launch_allowed'] is False


@pytest.mark.parametrize('mask', [0o022, 0o077])
def test_canonical_profile_parent_is_explicit_under_private_umask(tmp_path, monkeypatch, mask):
    import stat
    import sys
    folder = tmp_path / 'node'
    (folder / 'live').mkdir(parents=True)
    for name in ('gateway.json', 'directory.json'):
        (folder / 'live' / name).write_bytes(b'{}')
        (folder / 'live' / name).chmod(0o600)
    def metadata(info):
        return dict(uid=info.st_uid, gid=info.st_gid, mode=stat.S_IMODE(info.st_mode))
    class Locator:
        @classmethod
        def load(cls, path):
            value = json.loads(path.read_bytes())
            assert Path(value['profile']).parent.stat().st_mode & 0o777 == 0o750
            assert Path(value['profile']).stat().st_mode & 0o777 == 0o640
            assert Path(value['operations']).stat().st_mode & 0o777 == 0o700
            return cls()
        def validate(self):
            pass
    monkeypatch.setitem(sys.modules, 'control.friends.profile_store', SimpleNamespace(Locator=Locator, metadata=metadata))
    ownership = []
    monkeypatch.setattr(os, 'chown', lambda path, uid, gid: ownership.append((path, uid, gid)))
    old_mask = os.umask(mask)
    try:
        binding = native_root.canonical_locator(folder)
    finally:
        os.umask(old_mask)
    assert binding['profile_locator_sha256'] == core.digest(Path(binding['profile_locator']).read_bytes())
    assert ownership == [(folder / 'canonical', 0, 991), (folder / 'canonical/profile.json', 0, 991)]
    assert (folder / 'control').stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize('consumer', ['renewal', 'directory'])
@pytest.mark.parametrize('restored', [False, True])
def test_root_acceptance_never_promotes_missing_native_evidence(consumer, restored):
    with pytest.raises(core.Rejected, match='ROOT_BINDING_NOT_RESTORED|ROOT_NATIVE_CLIENT_FAILED'):
        native_root.evaluate(consumer, dict(cases={}, binding_restored=restored), {}, {})


def test_native_dependency_conflict_fails_closed():
    entry = dict(path='/test/runtime.py', sha256='a' * 64, uid=0, gid=0, mode=0o600)
    assert native_inputs.dependencies([entry, entry]) == {entry['path']: entry}
    with pytest.raises(core.Rejected, match='NATIVE_DEPENDENCY_CONFLICT'):
        native_inputs.dependencies([entry, dict(entry, sha256='b' * 64)])


@pytest.mark.parametrize('defect', [None, 'source', 'identity', 'helper', 'override'])
def test_load_selection_checks_only_selected_complete_inputs(retained, tmp_path, monkeypatch, defect):
    previous, old, candidate, overrides = retained
    raw = b'isolated unit-test monitor bytes'
    monkeypatch.setattr(native_load, 'MONITOR_SHA', core.digest(raw))
    source = tmp_path / 'executable_sources' / native_load.MONITOR.lstrip('/')
    source.parent.mkdir(parents=True)
    source.write_bytes(raw if defect != 'source' else b'changed')
    report = dict(consumers=dict(load=dict(missing_sources=[], unbound_entrypoints=[],
        installed_properties=dict(Environment='', SupplementaryGroups='', User='fc-load', Group='fc-load')),
        renewal=dict(missing_sources=['missing']), http=dict(native_ready=False)),
        executable_sources={native_load.MONITOR: dict(sha256=core.digest(raw))},
        original_carriers=copy.deepcopy(previous['carriers']['files']), native_ready=False, vm_launch_allowed=False)
    if defect == 'helper':
        target = next(value for path, value in report['original_carriers'].items() if path.endswith('-load/owner_control_ssh.py'))
        target['sha256'] = '0' * 64
    (tmp_path / 'inventory.private.json').write_text(json.dumps(report))
    identity = dict(uid=994, gid=982, groups=[982], environment_files=[])
    override = copy.deepcopy(overrides[adapter.UNITS['load']])
    if defect == 'identity':
        identity['gid'] = 994
    if defect == 'override':
        override['sha256'] = '0' * 64
    if defect:
        with pytest.raises(core.Rejected, match='LOAD_'):
            native_load.selected_inputs(tmp_path, candidate, override, identity)
    else:
        result = native_load.selected_inputs(tmp_path, candidate, override, identity)
        assert result['identity'] == identity
        assert len(result['files']) == 4
        assert result['operation'] == candidate['operation']
        assert json.loads((tmp_path / 'inventory.private.json').read_bytes())['vm_launch_allowed'] is False


@pytest.mark.parametrize('defect', [None, 'sample', 'gateway-record', 'binding-pass', 'fallback', 'swapped-pass', 'stale'])
def test_load_acceptance_requires_native_semantics_and_independent_records(defect):
    snapshots = {node: dict(country='nl', gateway_id='nl-amsterdam-' + node[-1], observed_at=100)
                 for node in native_load.GATEWAYS}
    positive = dict(operation='preview-sandbox-test-new', finished_at=105,
                    results={node: dict(status='PASS', value=value) for node, value in snapshots.items()})
    negative = dict(started_at=110, finished_at=115, results={node: dict(status='FAIL',
        stderr='OWNER_CONTROL_ROUTE_REFUSED') for node in native_load.GATEWAYS})
    result = dict(cases=dict(positive=positive, **{'bad-binding': negative},
        swapped=dict(results=dict(nl1=dict(status='FAIL', reason='Wrong gateway sample')))))
    records = {node: [dict(operation=positive['operation'], role=node.upper(), at=102 if index == 0 else 120,
                          snapshot_sha256=core.digest(core.canonical(snapshots[node])))
                     for index in range(1 if node == 'nl1' else 3)] for node in native_load.GATEWAYS}
    if defect == 'sample':
        positive['results']['nl1']['value'] = dict(country='nl', observed_at=100)
    elif defect == 'gateway-record':
        records['nl1'][0]['operation'] = 'wrong'
    elif defect == 'binding-pass':
        negative['results']['nl1']['status'] = 'PASS'
    elif defect == 'fallback':
        records['nl1'][0]['at'] = 112
    elif defect == 'swapped-pass':
        result['cases']['swapped']['results']['nl1']['status'] = 'PASS'
    elif defect == 'stale':
        positive['finished_at'] = 146
    if defect:
        with pytest.raises(core.Rejected, match='LOAD_'):
            native_load.evaluate(result, snapshots, records)
    else:
        assert native_load.evaluate(result, snapshots, records) == 'PASS'


def test_load_selected_failure_never_returns_success(monkeypatch):
    monkeypatch.setattr(sandbox, 'acceptance', lambda result: dict(transport_run_acceptance='PASS'))
    outcome = dict(selected_native_consumer='load', native_consumers=dict(load='FAIL'))
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=True)
    assert sandbox.host_exit_code(0, outcome, cleanup) == 1
    outcome['native_consumers']['load'] = 'PASS'
    assert sandbox.host_exit_code(0, outcome, cleanup) == 0


@pytest.mark.parametrize('path', ['relative.py', '/test/../runtime.py'])
def test_native_dependency_paths_fail_closed(path):
    with pytest.raises(core.Rejected, match='NATIVE_DEPENDENCY_PATH'):
        native_inputs.dependencies(dict(path=path, sha256='a' * 64, uid=0, gid=0, mode=0o600))


@pytest.mark.parametrize('defect', ['hash', 'symlink'])
def test_native_sources_require_exact_original_bytes(tmp_path, defect):
    source = tmp_path / 'runtime.py'
    source.write_bytes(b'original pinned helper\n')
    source.chmod(0o600)
    expected = core.digest(source.read_bytes())
    assert native_inputs.source_bytes(source, expected) == source.read_bytes()
    if defect == 'hash':
        source.write_bytes(b'replacement runtime\n')
    else:
        link = tmp_path / 'link.py'
        link.symlink_to(source)
        source = link
    with pytest.raises(core.Rejected, match='NATIVE_SOURCE_'):
        native_inputs.source_bytes(source, expected)


@pytest.mark.parametrize('raw', ['', '/usr/bin/python3 -I client.py',
    '{ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 ; argv[]=extra ; ignore_errors=no }'])
def test_native_execstart_never_invents_argv(raw):
    with pytest.raises(core.Rejected, match='NATIVE_EXECSTART_FORM'):
        native_inputs.executable_argv(dict(ExecStart=raw))


def test_four_overrides_do_not_mean_native_readiness(retained, tmp_path):
    previous, old, candidate, overrides = retained
    trust = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_TRUST']).read_bytes())
    plan = json.loads(core.read_bound(Path(trust['root']) / 'plan.json', trust['files']['plan.json']))
    inventory = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_INVENTORY']).read_bytes())
    before = core.canonical(dict(previous=previous, candidate=candidate, plan=plan, inventory=inventory))
    report = native_inputs.prepare(previous, candidate, inventory, plan,
        os.environ['FC_WEEK_SUCCESSOR_TOOLS'], trust['root'], {})
    assert before == core.canonical(dict(previous=previous, candidate=candidate, plan=plan, inventory=inventory))
    assert set(report['consumers']) == set(adapter.CONSUMERS)
    assert report['native_ready'] is report['vm_launch_allowed'] is False
    assert report['consumers']['http']['readonly_contract']['qualification'] == 'ISOLATED_DISPOSABLE_IDENTITY_REGISTRATION_REQUIRED'
    assert len(report['carriers']) == 11
    assert report['consumers']['renewal']['unbound_entrypoints'] == [
        '/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py']
    assert all(not report['consumers'][name]['unbound_entrypoints'] for name in ('directory', 'load', 'http'))
    assert report['original_carriers'] == previous['carriers']['files']
    assert all(entry['replacement'] is None for entry in report['fixture_bindings'].values())
    for name, consumer in report['consumers'].items():
        assert consumer['result'] == 'NOT_RUN' and consumer['native_ready'] is False
        assert consumer['missing_sources']
        assert consumer['transition']['override_b64'] == overrides[adapter.UNITS[name]]['override_b64']
    tmp_path.chmod(0o700)
    summary = native_inputs.write_package(tmp_path / 'private', report)
    assert not any('bytes_b64' in entry for entry in summary['original_carriers'].values())
    for name, entry in report['original_carriers'].items():
        path = tmp_path / 'private' / 'original_carriers' / name.lstrip('/')
        assert core.digest(path.read_bytes()) == entry['sha256']
        assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(core.Rejected, match='NATIVE_PRIVATE_OUTPUT'):
        native_inputs.write_package(tmp_path / 'private', report)


def test_native_preparation_rejects_unpinned_extra_source(retained):
    previous, old, candidate, overrides = retained
    trust = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_TRUST']).read_bytes())
    plan = json.loads(core.read_bound(Path(trust['root']) / 'plan.json', trust['files']['plan.json']))
    inventory = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_INVENTORY']).read_bytes())
    with pytest.raises(core.Rejected, match='NATIVE_SOURCE_SCOPE'):
        native_inputs.prepare(previous, candidate, inventory, plan,
            os.environ['FC_WEEK_SUCCESSOR_TOOLS'], trust['root'], {'/production/private.key': '/any'})


@pytest.mark.parametrize('conflict', [False, True])
def test_native_supplemental_contract_cannot_replace_accepted_source(retained, conflict):
    previous, old, candidate, overrides = retained
    trust = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_TRUST']).read_bytes())
    plan = json.loads(core.read_bound(Path(trust['root']) / 'plan.json', trust['files']['plan.json']))
    inventory = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_INVENTORY']).read_bytes())
    required = native_inputs.dependencies(previous['carriers']['configs'])
    entry = copy.deepcopy(next(item for name, item in required.items() if name.endswith('/monitor.py')))
    if conflict:
        entry['sha256'] = '0' * 64
    installed = dict(files={entry['path']: entry})
    if conflict:
        with pytest.raises(core.Rejected, match='NATIVE_INSTALLED_CONTRACT_CONFLICT'):
            native_inputs.prepare(previous, candidate, inventory, plan,
                os.environ['FC_WEEK_SUCCESSOR_TOOLS'], trust['root'], {}, installed)
    else:
        report = native_inputs.prepare(previous, candidate, inventory, plan,
            os.environ['FC_WEEK_SUCCESSOR_TOOLS'], trust['root'], {}, installed)
        assert report['installed_contract_sha256'] == core.digest(core.canonical(installed))
        assert report['vm_launch_allowed'] is False
        serializer = report['consumers']['renewal']['unbound_entrypoints'][0]
        installed['files'][serializer] = dict(path=serializer, sha256='1' * 64, uid=0, gid=0, mode=0o600)
        report = native_inputs.prepare(previous, candidate, inventory, plan,
            os.environ['FC_WEEK_SUCCESSOR_TOOLS'], trust['root'], {}, installed)
        assert serializer in report['consumers']['renewal']['missing_sources']


@pytest.mark.parametrize('missing', [False, True])
def test_network_setup_uses_mac_not_interface_enumeration(monkeypatch, missing):
    commands = []
    links = [dict(ifname='lo', address='00:00:00:00:00:00'),
             dict(ifname='eth1', link_type='ether', address='52:54:00:87:01:01'),
             dict(ifname='eth0', link_type='ether', address='52:54:00:87:02:01')]
    if missing:
        links.pop()

    class SetupComplete(Exception):
        pass

    def command(arguments, **kwargs):
        commands.append(arguments)
        if arguments[0] == 'groupadd':
            raise SetupComplete()
        return SimpleNamespace(stdout=json.dumps(links).encode(), returncode=0)

    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(sandbox, 'run', command)
    if missing:
        with pytest.raises(ValueError, match='NETWORK_MAC_SET'):
            sandbox.guest_setup()
    else:
        with pytest.raises(SetupComplete):
            sandbox.guest_setup()
        addresses = [entry for entry in commands if entry[:3] == ['ip', 'addr', 'add']]
        assert ['ip', 'addr', 'add', '10.87.1.1/32', 'dev', 'eth1'] in addresses
        assert ['ip', 'addr', 'add', '10.87.2.1/32', 'dev', 'eth0'] in addresses


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2'])
def test_exact_mac_contract_all_roles(role):
    links = [dict(ifname='lo', address='00:00:00:00:00:00')]
    links += [dict(ifname='eth' + str(5 - index), link_type='ether', address=entry[1])
              for index, entry in enumerate(sandbox.LINKS[role])]
    assert sandbox.network_interfaces(role, links) == {entry['address']: entry['ifname'] for entry in links[1:]}


def tun_record():
    return dict(ifindex=2, ifname='fcopen31', flags=['POINTOPOINT', 'MULTICAST', 'NOARP'],
                mtu=1500, qdisc='noop', operstate='DOWN', group='default', txqlen=500, link_type='none',
                linkinfo=dict(info_kind='tun', info_data=dict(type='tun', pi=False, vnet_hdr=False,
                                                            multi_queue=False, persist=True)), addr_info=[])


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2'])
@pytest.mark.parametrize('http_consumer', [False, True])
def test_real_tun_requires_http_nl_contract(role, http_consumer):
    links = [dict(ifname='eth' + str(index), link_type='ether', address=entry[1])
             for index, entry in enumerate(sandbox.LINKS[role])]
    expected = sandbox.network_interfaces(role, links)
    links.insert(0, tun_record())
    if http_consumer and role != 'RU':
        assert sandbox.network_interfaces(role, links, http_consumer=True) == expected
        assert sandbox.network_interfaces(role, list(reversed(links)), http_consumer=True) == expected
    else:
        with pytest.raises(ValueError, match='NETWORK_HTTP_TUN_CONTRACT'):
            sandbox.network_interfaces(role, links, http_consumer=http_consumer)


@pytest.mark.parametrize('defect', ['unknown_tun', 'tap', 'ethernet', 'unconfirmed_kind', 'unconfirmed_type',
                                  'duplicate_name', 'missing_mac', 'bad_mac', 'missing_type', 'extra_ethernet'])
def test_http_auxiliary_interface_cannot_hide_network_defects(defect):
    ethernet = dict(ifname='eth0', link_type='ether', address=sandbox.LINKS['NL1'][0][1])
    auxiliary = tun_record()
    links = [ethernet, auxiliary]
    if defect == 'unknown_tun':
        auxiliary['ifname'] = 'another-tun'
    elif defect == 'tap':
        auxiliary['linkinfo']['info_data']['type'] = 'tap'
    elif defect == 'ethernet':
        auxiliary.update(link_type='ether', address='52:54:00:ff:ff:ff')
    elif defect == 'unconfirmed_kind':
        auxiliary.pop('linkinfo')
    elif defect == 'unconfirmed_type':
        auxiliary['linkinfo']['info_data'].pop('type')
    elif defect == 'duplicate_name':
        links.append(dict(auxiliary))
    elif defect == 'missing_mac':
        ethernet.pop('address')
    elif defect == 'bad_mac':
        ethernet['address'] = 'invalid'
    elif defect == 'missing_type':
        ethernet.pop('link_type')
    else:
        links.append(dict(ifname='eth1', link_type='ether', address='52:54:00:ff:ff:ff'))
    with pytest.raises(ValueError, match='NETWORK_'):
        sandbox.network_interfaces('NL1', links, http_consumer=True)


@pytest.mark.parametrize('defect', ['duplicate_mac', 'duplicate_name', 'unexpected', 'missing'])
def test_network_interface_contract_rejects_ambiguity(defect):
    links = [dict(ifname='eth0', link_type='ether', address=sandbox.LINKS['RU'][0][1]),
             dict(ifname='eth1', link_type='ether', address=sandbox.LINKS['RU'][1][1])]
    if defect == 'duplicate_mac':
        links[1]['address'] = links[0]['address']
    elif defect == 'duplicate_name':
        links[1]['ifname'] = links[0]['ifname']
    elif defect == 'unexpected':
        links.append(dict(ifname='eth2', link_type='ether', address='52:54:00:ff:ff:ff'))
    else:
        links.pop()
    with pytest.raises(ValueError, match='NETWORK_'):
        sandbox.network_interfaces('RU', links)


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2'])
@pytest.mark.parametrize('defect', [None, 'source', 'route', 'address', 'down', 'default', 'ipv6-default'])
@pytest.mark.parametrize('with_tun', [False, True])
def test_passive_forward_and_reverse_routes(monkeypatch, role, defect, with_tun):
    links = [dict(ifname='eth' + str(7 - index), link_type='ether', address=entry[1], flags=['UP', 'LOWER_UP'],
                  addr_info=[dict(family='inet', local=entry[2], prefixlen=32)])
             for index, entry in enumerate(sandbox.LINKS[role])]
    if defect == 'address':
        links[0]['addr_info'][0]['prefixlen'] = 24
    if defect == 'down':
        links[0]['flags'] = ['UP']
    if with_tun and role != 'RU':
        links.append(tun_record())
    def command(arguments, **kwargs):
        if arguments == ['ip', '-details', '-j', 'address', 'show']:
            value = links
        elif arguments == ['ip', '-j', 'route', 'show']:
            value = [dict(dst=entry[3]) for entry in sandbox.LINKS[role]]
            if defect == 'default':
                value.append(dict(dst='default'))
        elif arguments == ['ip', '-6', 'route', 'show', 'default']:
            return SimpleNamespace(stdout=b'default via ::1' if defect == 'ipv6-default' else b'')
        else:
            index = next(index for index, entry in enumerate(sandbox.LINKS[role]) if entry[3] == arguments[-1])
            value = [dict(dev='wrong' if defect == 'route' else links[index]['ifname'],
                          prefsrc='wrong' if defect == 'source' else sandbox.LINKS[role][index][2])]
        return SimpleNamespace(stdout=json.dumps(value).encode())
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: role)
    monkeypatch.setattr(sandbox, 'run', command)
    monkeypatch.setattr(sandbox.Path, 'is_file', lambda path: with_tun)
    if defect:
        with pytest.raises(ValueError):
            sandbox.network_readback()
    else:
        readback = sandbox.network_readback()
        assert readback['default_route'] is False
        assert readback['links'] == links
        assert all(value['interface'] != 'fcopen31' for value in readback['selected'].values())


def test_packet_summary_never_exposes_identification_or_payload(tmp_path):
    import struct
    packet = bytearray(54)
    packet[12:14] = b'\x08\x00'
    packet[14] = 0x45
    packet[23] = 6
    packet[46] = 0x50
    packet[47] = 0x18
    secret = b'SSH-2.0-private-fixture-banner\r\n'
    packet.extend(secret)
    path = tmp_path / 'fixture.pcap'
    path.write_bytes(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65536, 1) +
                     struct.pack('<IIII', 1, 200, len(packet), len(packet)) + packet)
    result = sandbox.packet_summary(path)
    assert result['events'][0]['ssh_identification'] is True
    assert result['events'][0]['payload_bytes'] == len(secret)
    assert b'private-fixture' not in json.dumps(result).encode()


def test_banner_diagnostics_requires_prior_failure_and_durable_no_replay(monkeypatch):
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(Path, 'exists', lambda path: False)
    with pytest.raises(ValueError, match='FIRST_FAILURE_REQUIRED'):
        sandbox.banner_diagnostics()
    monkeypatch.setattr(Path, 'exists', lambda path: True)
    monkeypatch.setattr(sandbox, 'save', lambda *args: (_ for _ in ()).throw(FileExistsError()))
    with pytest.raises(FileExistsError):
        sandbox.banner_diagnostics()


def test_diagnostic_events_are_private_bounded_metadata(monkeypatch, tmp_path):
    monkeypatch.setattr(sandbox, 'Path', lambda value: tmp_path / Path(value).name)
    for index in range(500):
        sandbox.diagnostic_event('proxy', 'write', count=64, direction='client_to_socket')
    paths = list(tmp_path.iterdir())
    assert len(paths) == 1 and paths[0].stat().st_mode & 0o777 == 0o600
    assert paths[0].stat().st_size < 33792
    records = [json.loads(line) for line in paths[0].read_text().splitlines()]
    assert len(records) < 500
    assert all(set(record) == {'component', 'stage', 'at', 'monotonic', 'count', 'direction'} for record in records)

@pytest.fixture(scope='module')
def retained():
    names = ('FC_WEEK_SUCCESSOR_TRUST', 'FC_WEEK_SUCCESSOR_TOOLS', 'FC_WEEK_SUCCESSOR_INVENTORY')
    if not all(os.environ.get(name) for name in names):
        pytest.skip('Retained accepted inputs required')
    trust = json.loads(Path(os.environ[names[0]]).read_bytes())
    inventory = json.loads(Path(os.environ[names[2]]).read_bytes())
    now = inventory['finished_at']
    previous = core.load_predecessor(trust['root'], os.environ[names[1]], trust, now)
    old = core.prepare_generation(previous, now, 'preview-sandbox-old', dict(nl2=51196, nl1=51212))
    new = core.prepare_generation(old, now + 1, 'preview-sandbox-new', dict(nl2=52196, nl1=52212))
    transition = adapter.prepare_consumer_transition(previous, new, inventory, os.environ[names[1]], trust['root'])
    overrides = {name: {key: entry[key] for key in ('override_b64', 'sha256')}
                 for name, entry in transition['units'].items()}
    return previous, old, new, overrides


def test_real_retained_generation_capsule_has_no_production_authority(retained):
    previous, old, new, overrides = retained
    original = core.canonical(previous)
    capsule = sandbox.fixture_spec(new, overrides)
    sandbox.validate_spec(capsule)
    assert capsule['native_consumer_acceptance'] == 'NOT_RUN'
    assert capsule['production_apply_allowed'] is False
    assert 'owner' not in capsule and 'key' not in capsule and 'receipts' not in capsule
    assert capsule['source_preview_sha256'] == core.digest(core.canonical(new))
    assert core.canonical(previous) == original
    assert all(not core.resources(old)[category] & core.resources(new)[category]
               for category in core.resources(old))
    for entry in capsule['components'].values():
        assert entry['sha256'] == core.digest(base64.b64decode(entry['bytes_b64']))
    assert len(capsule['consumer_overrides']) == 4
    for entry in capsule['consumer_overrides'].values():
        assert entry['sha256'] == core.digest(base64.b64decode(entry['override_b64']))


@pytest.mark.parametrize('change', ['production', 'ttl', 'forward', 'duplicate', 'low-port', 'high-port',
                                  'bool-port', 'path', 'component', 'authority', 'operation'])
def test_capsule_rejects_contract_changes(retained, change):
    unused_previous, unused_old, new, overrides = retained
    spec = sandbox.fixture_spec(new, overrides)
    if change == 'production':
        spec['production_apply_allowed'] = True
    elif change == 'ttl':
        spec['expires_at'] += 1
    elif change == 'forward':
        spec['forward_expires_at'] += 1
    elif change == 'duplicate':
        spec['ports'] = dict(nl1=51212, nl2=51212)
    elif change in ('low-port', 'high-port', 'bool-port'):
        spec['ports'] = dict(nl1={'low-port': 22, 'high-port': 65536, 'bool-port': True}[change], nl2=51212)
    elif change == 'path':
        spec['paths'] = dict(spec['paths'], audit='/root/foreign')
    elif change == 'component':
        spec['components'] = copy.deepcopy(spec['components'])
        next(iter(spec['components'].values()))['bytes_b64'] = base64.b64encode(b'tampered').decode()
    elif change == 'authority':
        spec['authority'] = 'PRODUCTION'
    else:
        spec['operation'] = 'production-successor'
    with pytest.raises(ValueError):
        sandbox.validate_spec(spec)


def test_preview_is_not_promoted(retained):
    unused_previous, unused_old, new, overrides = retained
    changed = copy.deepcopy(new)
    changed['simulation_only'] = False
    with pytest.raises(ValueError, match='PREVIEW_REQUIRED_NOT_PRODUCTION'):
        sandbox.fixture_spec(changed, overrides)
    assert new['simulation_only'] is True


def test_durable_intent_refuses_replay(tmp_path):
    target = tmp_path / 'intent.json'
    sandbox.save(target, dict(outcome='UNKNOWN'))
    original = target.read_bytes()
    with pytest.raises(FileExistsError):
        sandbox.save(target, dict(outcome='APPLIED'))
    assert target.read_bytes() == original
    assert target.stat().st_mode & 0o777 == 0o600


def test_host_cannot_execute_guest_effect(monkeypatch):
    monkeypatch.setattr(os, 'geteuid', lambda: 1000)
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kwargs: pytest.fail('Host effect'))
    with pytest.raises(ValueError, match='SYSTEMD_PID1'):
        sandbox.guest_stage('new')


def test_no_switch_or_login_execution_surface():
    assert sandbox.TRANSPORT_STAGES == adapter.STAGES[3:5]
    assert not hasattr(sandbox, 'switch_consumers')
    assert not hasattr(sandbox, 'prepare_login_launcher')


def test_fixture_mutation_does_not_change_preview(retained):
    unused_previous, unused_old, new, overrides = retained
    original = core.canonical(new)
    spec = sandbox.fixture_spec(new, overrides)
    spec['ports']['nl1'] = 1
    spec['paths']['audit'] = '/foreign'
    assert core.canonical(new) == original


def test_existing_rehearsal_cannot_be_replayed(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kwargs: pytest.fail('Replayed effect'))
    with pytest.raises(ValueError, match='NEW_PRIVATE_ROOT_REQUIRED'):
        sandbox.launch(tmp_path, '', '', '')


@pytest.mark.parametrize('available', [0, 8 * 1024**3, 12 * 1024**3])
def test_original_three_kernel_disk_gate_not_reduced(monkeypatch, available):
    from scripts import test_mesh_successor_kernel as existing
    original_exists = Path.exists
    monkeypatch.setattr(Path, 'exists', lambda path: True if str(path) == '/dev/kvm' else original_exists(path))
    monkeypatch.setattr(existing, 'host_capacity', lambda: {})
    monkeypatch.setattr(os.path, 'ismount', lambda path: True)
    monkeypatch.setattr(sandbox.shutil, 'disk_usage', lambda path: SimpleNamespace(free=available))
    with pytest.raises(ValueError, match='ISOLATED_DISK_HEADROOM_12_GIB'):
        sandbox.resource_admission(Path('/mnt/data/family-connect-work/unused-sandbox-fixture'))


def test_missing_runner_binary_fails_before_intent_or_image_creation(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, 'run', lambda *args, **kwargs: SimpleNamespace(stdout=b''))
    monkeypatch.setattr(sandbox.shutil, 'which', lambda name: None)
    with pytest.raises(ValueError, match='RUNNER_EXECUTABLE_MISSING:qemu-system-x86_64'):
        sandbox.inside(tmp_path)
    assert not list(tmp_path.iterdir())


def test_unknown_evidence_is_not_deleted():
    assert sandbox.preserve_unknown_images(None)
    assert sandbox.preserve_unknown_images(dict(potential_guest_effects=True, diagnostic_errors=dict(RU='TimeoutError')))
    assert not sandbox.preserve_unknown_images(dict(potential_guest_effects=False))
    assert sandbox.preserve_unknown_images(dict(potential_guest_effects=True, diagnostic_errors={}))


def test_unknown_mandatory_flush_retains_images():
    result = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN',
                  potential_guest_effects=True, diagnostic_errors={}, process_cleanup=True,
                  flush=dict(RU=dict(result='PASS', acknowledged=True),
                             NL1=dict(result='UNKNOWN'), NL2=dict(result='PASS', acknowledged=True)))
    assert sandbox.preserve_unknown_images(result)


def test_initial_eof_then_hello(monkeypatch):
    monkeypatch.setattr(sandbox.os, 'umask', lambda unused: 0o022)
    class Channel:
        reads = iter([b'', b'{"action":"hello"}\n'])
        responses = []

        def __enter__(self):
            return self

        def __exit__(self, *unused):
            return False

        def readline(self, unused):
            try:
                return next(self.reads)
            except StopIteration:
                raise InterruptedError('TEST_COMPLETE')

        def write(self, raw):
            self.responses.append(json.loads(bytes(raw)))
            return len(raw)

    channel = Channel()
    monkeypatch.setattr('builtins.open', lambda *args, **kwargs: channel)
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(sandbox, 'control_device', lambda: Path('/dev/vport0p1'), raising=False)
    with pytest.raises(InterruptedError, match='TEST_COMPLETE'):
        sandbox.guest_agent()
    assert channel.responses == [dict(ok=True, result=dict(role='RU'), request_id=None, action='hello')]


def test_guest_rpc_short_write_does_not_discard_response(monkeypatch):
    monkeypatch.setattr(sandbox.os, 'umask', lambda unused: 0o022)
    class Channel:
        reads = iter([b'{"action":"hello"}\n'])
        output = bytearray()
        def __enter__(self):
            return self
        def __exit__(self, *unused):
            return False
        def readline(self, unused):
            try:
                return next(self.reads)
            except StopIteration:
                raise InterruptedError('TEST_COMPLETE')
        def write(self, raw):
            self.output.extend(raw[:3])
            return min(3, len(raw))
    channel = Channel()
    monkeypatch.setattr('builtins.open', lambda *args, **kwargs: channel)
    monkeypatch.setattr(sandbox, 'control_device', lambda: Path('/dev/vport0p1'))
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    with pytest.raises(InterruptedError, match='TEST_COMPLETE'):
        sandbox.guest_agent()
    assert json.loads(channel.output) == dict(ok=True, result=dict(role='RU'), request_id=None, action='hello')


def test_guest_poweroff_uses_systemd_only_after_boundary_flush_and_response(monkeypatch):
    events = []
    monkeypatch.setattr(sandbox.os, 'umask', lambda unused: 0o022)
    monkeypatch.setattr(sandbox.os, 'sync', lambda: events.append('sync'))
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: events.append('boundary') or 'RU')
    monkeypatch.setattr(sandbox, 'control_device', lambda: Path('/dev/vport0p1'))
    class Channel:
        reads = iter([b'{"action":"poweroff","request_id":"offline"}\n'])
        def __enter__(self):
            return self
        def __exit__(self, *unused):
            return False
        def readline(self, unused):
            return next(self.reads)
        def write(self, raw):
            events.append(json.loads(bytes(raw)))
            return len(raw)
    monkeypatch.setattr('builtins.open', lambda *args, **kwargs: Channel())
    def poweroff(arguments):
        events.append(arguments)
        raise InterruptedError('TEST_POWEROFF')
    monkeypatch.setattr(sandbox, 'run', poweroff)
    with pytest.raises(InterruptedError, match='TEST_POWEROFF'):
        sandbox.guest_agent()
    assert events == ['boundary', 'sync', dict(ok=True,
        result=dict(accepted=True, mechanism='systemd-poweroff'), request_id='offline', action='poweroff'),
        ['systemctl', '--no-block', 'poweroff']]


@pytest.mark.parametrize('written', [0, None, -1, 9000])
def test_guest_rpc_rejects_closed_writer(written):
    with pytest.raises(ValueError, match='CONTROL_SHORT_WRITE_CLOSED'):
        sandbox.write_response(SimpleNamespace(write=lambda raw: written), b'{}\n', float('inf'))


def test_guest_rpc_does_not_extend_deadline():
    with pytest.raises(ValueError, match='CONTROL_RESPONSE_DEADLINE'):
        sandbox.write_response(SimpleNamespace(write=lambda raw: pytest.fail('Expired write')), b'{}', 0)


def test_qemu_listener_guest_ready_before_dependent_start(monkeypatch, tmp_path):
    events = []
    class Guest:
        def __init__(self, root, role, kernel, initrd, networks):
            self.role = role
            events.append(('start', role))
        def ready(self):
            events.append(('ready', self.role))
            return dict(role=self.role)
    monkeypatch.setattr(sandbox, 'Guest', Guest)
    result = sandbox.boot_guests(tmp_path, None, None, {})
    assert set(result) == set(sandbox.ROLES)
    assert events == [(event, role) for role in sandbox.ROLES for event in ('start', 'ready')]


@pytest.mark.parametrize('defect', [None, 'disconnected', 'wrong_peer', 'duplicate', 'crossed'])
def test_qemu_link_requires_both_owned_established_sockets(defect):
    entries, owners = [], {}
    for index, role in enumerate(('NL1', 'NL2')):
        server = '0100007F:' + format(23456 + index, '04X')
        client = '0100007F:' + format(40000 + index, '04X')
        entries += [dict(local=server, remote=client, state='01', inode='server' + role),
                    dict(local=client, remote=server, state='01', inode='client' + role)]
        owners.update({'server' + role: 'RU', 'client' + role: role})
    if defect == 'disconnected':
        entries[0]['state'] = '0A'
    elif defect == 'wrong_peer':
        entries[1]['remote'] = entries[3]['remote']
    elif defect == 'duplicate':
        entries.append(dict(entries[0]))
    elif defect == 'crossed':
        owners['clientNL1'] = 'NL2'
    if defect:
        with pytest.raises(ValueError, match='QEMU_LINK_'):
            sandbox.validate_qemu_links(entries, owners)
    else:
        assert set(sandbox.validate_qemu_links(entries, owners)) == {'NL1', 'NL2'}


def test_generation_echo_does_not_prove_new_forwarding(retained, monkeypatch):
    unused_previous, unused_old, new, overrides = retained
    spec = sandbox.fixture_spec(new, overrides)
    monkeypatch.setattr(sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(Path, 'read_bytes', lambda path: core.canonical(spec))
    monkeypatch.setattr(Path, 'stat', lambda path: SimpleNamespace(st_mode=0o140660, st_uid=0, st_gid=982))
    def external(arguments, **kwargs):
        if arguments[0] == 'ssh':
            node = next(node for node in core.NODES if sandbox.GATEWAYS[node] in arguments[-2])
            return SimpleNamespace(returncode=0, stdout=json.dumps(dict(node=node.upper(),
                generation='new', action='fixture-read-only')).encode(), stderr=b'')
        return SimpleNamespace(returncode=0, stdout=b'ExecStart=OLD_FORWARDING\n', stderr=b'')
    monkeypatch.setattr(sandbox, 'run', external)
    with pytest.raises(ValueError):
        sandbox.guest_verify('new')


@pytest.mark.parametrize('scenario', ['late', 'absent', 'ambiguous', 'not-ready'])
def test_control_device_bounded_discovery(tmp_path, monkeypatch, scenario):
    clock = [0.0]
    monkeypatch.setattr(sandbox.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(sandbox, 'run', lambda *args, **kwargs: None)
    original_exists = Path.exists
    monkeypatch.setattr(Path, 'exists', lambda path: scenario != 'not-ready' if str(path).startswith('/dev/vport')
                        else original_exists(path))
    def create(name):
        directory = tmp_path / name
        directory.mkdir(exist_ok=True)
        (directory / 'name').write_text('fc.fixture\n')
    def advance(duration):
        clock[0] += duration
        if scenario == 'late' and clock[0] >= .2:
            create('vport0p1')
    monkeypatch.setattr(sandbox.time, 'sleep', advance)
    if scenario == 'ambiguous':
        create('vport0p1')
        create('vport1p1')
    if scenario == 'not-ready':
        create('vport0p1')
    if scenario == 'late':
        assert sandbox.control_device(root=tmp_path, timeout=1) == Path('/dev/vport0p1')
        assert clock[0] >= .2
    else:
        with pytest.raises(ValueError, match='CONTROL_DEVICE_' + ('AMBIGUOUS' if scenario == 'ambiguous' else 'TIMEOUT')):
            sandbox.control_device(root=tmp_path, timeout=1)
        assert clock[0] < 1.2


@pytest.mark.parametrize('missing', ['RU', 'NL1', 'NL2'])
def test_transport_success_requires_all_flush_acknowledgements(missing):
    result = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN', process_cleanup=True,
                  potential_guest_effects=True, diagnostic_errors={}, diagnostic_roles=list(sandbox.ROLES),
                  packet_evidence=dict(status='PASS', captures=sorted(sandbox.CAPTURES), frames_per_capture=6),
                  flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'PASS'
    assert sandbox.acceptance(result)['overall_2b1_acceptance'] == 'NOT_ACCEPTED'
    result['flush'][missing] = dict(result='UNKNOWN')
    assert sandbox.acceptance(result)['transport_qualification'] == 'PASS'
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'NOT_ACCEPTED'
    assert sandbox.preserve_unknown_images(result)


@pytest.mark.parametrize('missing', ['diagnostic_roles', 'process_cleanup', 'status'])
def test_missing_acceptance_evidence_preserves_private_disks(missing):
    result = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN', process_cleanup=True,
                  potential_guest_effects=True, diagnostic_errors={}, diagnostic_roles=list(sandbox.ROLES),
                  flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    del result[missing]
    assert sandbox.preserve_unknown_images(result)
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'NOT_ACCEPTED'


@pytest.mark.parametrize('bad', ['container_absent', 'sockets_removed', 'authority_removed', 'flush', 'inside'])
def test_host_exit_does_not_hide_unconfirmed_cleanup(bad):
    outcome = dict(status='TRANSPORT_QUALIFIED_NATIVE_CONSUMERS_NOT_RUN', process_cleanup=True,
                   diagnostic_roles=list(sandbox.ROLES),
                   packet_evidence=dict(status='PASS', captures=sorted(sandbox.CAPTURES), frames_per_capture=6),
                   flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    cleanup = dict(container_absent=True, sockets_removed=True, authority_removed=True)
    assert sandbox.host_exit_code(0, outcome, cleanup) == 0
    code = 0
    if bad == 'flush':
        outcome['flush']['NL1'] = dict(result='UNKNOWN')
    elif bad == 'inside':
        code = 1
    else:
        cleanup[bad] = False
    assert sandbox.host_exit_code(code, outcome, cleanup) == 1


def test_image_preflight_does_not_create_operation(tmp_path, monkeypatch):
    calls = []
    def command(arguments):
        calls.append(arguments)
        raise RuntimeError('MISSING_GUEST_DEPENDENCY')
    monkeypatch.setattr(sandbox, 'command', command)
    with pytest.raises(RuntimeError, match='MISSING_GUEST_DEPENDENCY'):
        sandbox.image_preflight('sha256:guest', 'sha256:runner')
    assert not list(tmp_path.iterdir())
    assert '--network' in calls[0] and 'none' in calls[0]
    assert all('/mnt/' not in argument and 'SSH_AUTH_SOCK' not in argument for argument in calls[0])


@pytest.mark.parametrize('bad_route', ['old-forwarding', 'swapped-gateway', 'wrong-port', 'missing-listener'])
def test_independent_chain_rejects_misrouting_before_ssh(retained, monkeypatch, bad_route):
    unused_previous, old, new, overrides = retained
    spec = sandbox.fixture_spec(new, overrides)
    port = {'old-forwarding': old['ports']['nl1'], 'swapped-gateway': new['ports']['nl2'],
            'wrong-port': 53999, 'missing-listener': new['ports']['nl1']}[bad_route]
    socket_unit = spec['paths']['socket_units']['nl1']
    proxy_unit = spec['paths']['proxy_units']['nl1']
    def state(name):
        return dict(ActiveState='active', Listen=spec['paths']['sockets']['nl1'] + ' (Stream)',
                    Triggers=proxy_unit, ExecStart='127.0.0.1:' + str(port),
                    FragmentPath='/run/systemd/system/' + name)
    monkeypatch.setattr(sandbox, 'unit_state', state)
    monkeypatch.setattr(sandbox, 'binding', lambda path: dict(next(entry for entry in spec['components'].values()
                                                                if entry['path'] == path), uid=0, gid=0))
    monkeypatch.setattr(Path, 'read_text', lambda path: 'header\n')
    monkeypatch.setattr(sandbox, 'run', lambda *args, **kwargs: pytest.fail('Silent fallback/SSH'))
    reason = 'LISTENER_MISSING_OR_AMBIGUOUS' if bad_route == 'missing-listener' else 'PROXY_DESTINATION_BINDING'
    with pytest.raises(ValueError, match=reason):
        sandbox.route_chain(spec, 'nl1', 'new')


def test_permanent_initial_eof_has_deadline(monkeypatch):
    monkeypatch.setattr(sandbox.os, 'umask', lambda unused: 0o022)
    clock = [0.0]
    monkeypatch.setattr(sandbox.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(sandbox.time, 'sleep', lambda delay: clock.__setitem__(0, clock[0] + delay))
    monkeypatch.setattr(sandbox, 'control_device', lambda: Path('/dev/vport0p1'))
    class ClosedChannel:
        def __enter__(self):
            return self
        def __exit__(self, *unused):
            return False
        def readline(self, unused):
            return b''
    monkeypatch.setattr('builtins.open', lambda *args, **kwargs: ClosedChannel())
    with pytest.raises(ValueError, match='CONTROL_INITIAL_EOF_TIMEOUT'):
        sandbox.guest_agent()
    assert 120 <= clock[0] < 120.2


def test_real_makefile_timeout_poisoning_reproduced():
    import socket
    client, server = socket.socketpair()
    try:
        client.settimeout(.02)
        with client.makefile('rwb', buffering=0) as stream:
            with pytest.raises(TimeoutError):
                stream.readline()
            stream.write(b'flush\n')
            assert server.recv(32) == b'flush\n'
            server.sendall(b'{"flushed":true}\n')
            with pytest.raises(OSError, match='timed out'):
                stream.readline()
    finally:
        client.close()
        server.close()


@pytest.mark.parametrize('reply', ['valid', 'valid-fragmented', 'late-only', 'wrong-id', 'wrong-action'])
def test_real_socketpair_late_diagnostics_cannot_ack_flush(reply):
    import socket
    import threading
    client, server = socket.socketpair()
    guest = sandbox.Guest.__new__(sandbox.Guest)
    guest.channel, guest.stream, guest.role = client, None, 'RU'
    guest.process = SimpleNamespace(poll=lambda: None)
    errors, dispatched = [], []
    def peer():
        try:
            with server.makefile('rb') as stream:
                diagnostic = json.loads(stream.readline())
                late = json.dumps(dict(ok=True, result=dict(flushed=True),
                    request_id=diagnostic['request_id'], action='diagnostics')).encode() + b'\n'
                if reply == 'valid-fragmented':
                    server.sendall(late[:17])
                flush = json.loads(stream.readline())
                dispatched.extend([diagnostic['action'], flush['action']])
                server.sendall(late[17:] if reply == 'valid-fragmented' else late)
                if reply != 'late-only':
                    server.sendall(json.dumps(dict(ok=True, result=dict(flushed=True),
                        request_id='unrecognized' if reply == 'wrong-id' else flush['request_id'],
                        action='diagnostics' if reply == 'wrong-action' else 'flush')).encode() + b'\n')
        except Exception as error:
            errors.append(error)
        finally:
            server.close()
    worker = threading.Thread(target=peer)
    worker.start()
    try:
        with pytest.raises(TimeoutError):
            guest.request('diagnostics', _timeout=.02)
        assert guest.flush_confirmed()['result'] == ('PASS' if reply.startswith('valid') else 'UNKNOWN')
    finally:
        guest.disconnect()
        worker.join(timeout=2)
    assert not worker.is_alive() and not errors
    assert dispatched == ['diagnostics', 'flush']


@pytest.mark.parametrize('defect', [None, 'missing', 'empty', 'wrong-nonce', 'outside-interval', 'truncated',
                                  'qemu-clock-offset', 'missing-window', 'replaced-inode', 'bad-header',
                                  'unfinished-tail', 'split-record-boundary', 'replaced-file'])
def test_four_pcap_exact_ethernet_evidence(tmp_path, defect):
    import struct
    nonce = 'a' * 32
    ethernet = dict(status='PASS', started=9, finished=11, sent={}, received={})
    for role, links in sandbox.LINKS.items():
        ethernet['sent'][role] = dict(records={})
        ethernet['received'][role] = dict(records={})
        for link, mac, unused_address, unused_peer, unused_transport in links:
            peer = sandbox.ethernet_peers(role)[mac]
            sent = [sandbox.ethernet_frame(mac, peer, nonce, sequence) for sequence in range(3)]
            received = [sandbox.ethernet_frame(peer, mac, nonce, sequence) for sequence in range(3)]
            ethernet['sent'][role]['records'][mac] = dict(hashes=[core.digest(frame) for frame in sent])
            ethernet['received'][role]['records'][mac] = dict(hashes=[core.digest(frame) for frame in received])
            raw = struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65536, 1)
            for frame in sent + received:
                raw += struct.pack('<IIII', 10, 0, len(frame), len(frame)) + frame
            (tmp_path / (role + '-' + link + '.pcap')).write_bytes(raw)
    capture = tmp_path / 'RU-nl1.pcap'
    ethernet['capture_end'] = sandbox.capture_snapshot(tmp_path)
    ethernet['capture_start'] = {name: dict(metadata, size=24) for name, metadata in ethernet['capture_end'].items()}
    if defect == 'missing':
        capture.unlink()
    elif defect == 'empty':
        capture.write_bytes(capture.read_bytes()[:24])
    elif defect == 'wrong-nonce':
        capture.write_bytes(capture.read_bytes().replace(nonce.encode(), b'b' * 32))
    elif defect == 'outside-interval':
        ethernet['capture_start']['RU-nl1.pcap']['size'] += 1
    elif defect == 'truncated':
        capture.write_bytes(capture.read_bytes()[:-1])
    elif defect == 'qemu-clock-offset':
        ethernet['started'], ethernet['finished'] = 100.2, 100.8
    elif defect == 'missing-window':
        del ethernet['capture_start']
    elif defect == 'replaced-inode':
        ethernet['capture_start']['RU-nl1.pcap']['inode'] += 1
    elif defect == 'bad-header':
        raw = bytearray(capture.read_bytes())
        raw[4:6] = b'\x03\x00'
        capture.write_bytes(raw)
    elif defect == 'unfinished-tail':
        assert sandbox.capture_evidence(tmp_path, ethernet, 'before-tail.json')['status'] == 'PASS'
        with capture.open('ab') as stream:
            stream.write(b'\x00' * 7)
    elif defect == 'split-record-boundary':
        ethernet['capture_end']['RU-nl1.pcap']['size'] -= 1
    elif defect == 'replaced-file':
        replacement = tmp_path / 'replacement'
        replacement.write_bytes(capture.read_bytes())
        replacement.replace(capture)
    if defect and defect not in ('qemu-clock-offset', 'unfinished-tail'):
        with pytest.raises(ValueError):
            sandbox.capture_evidence(tmp_path, ethernet)
    else:
        assert sandbox.capture_evidence(tmp_path, ethernet)['status'] == 'PASS'
    if defect == 'unfinished-tail':
        with pytest.raises(ValueError, match='PCAP_RECORD'):
            sandbox.capture_evidence(tmp_path, ethernet, 'full-file.json', full_file=True)


def test_empty_capture_set_never_completes_evidence():
    result = dict(status='TRANSPORT_QUALIFIED', process_cleanup=True, diagnostic_roles=list(sandbox.ROLES),
                  flush={role: dict(result='PASS', acknowledged=True) for role in sandbox.ROLES})
    assert sandbox.acceptance(result)['evidence_completeness'] == 'UNKNOWN'
    assert sandbox.acceptance(result)['transport_run_acceptance'] == 'NOT_ACCEPTED'


@pytest.mark.parametrize('reason,deferred', [('PCAP_RECORD', True), ('PCAP_CAPTURE_LENGTH', True),
    ('PCAP_ETHERNET_INCOMPLETE', True), ('FOUR_CAPTURES_REQUIRED', True),
    ('PCAP_CAPTURE_IDENTITY', False), ('PCAP_ETHERNET_EVIDENCE', False),
    ('NETWORK_SOURCE_ROUTE_BINDING', False), ('ETHERNET_NOT_QUALIFIED', False), ('UNEXPECTED', False)])
def test_optional_capture_observation_has_no_general_exception_bypass(reason, deferred):
    def observe():
        raise ValueError(reason)
    if deferred:
        assert sandbox.capture_observation(observe) == dict(status='UNKNOWN', reason=reason)
    else:
        with pytest.raises(ValueError, match=reason):
            sandbox.capture_observation(observe)


def test_capture_observation_does_not_hide_unexpected_io():
    def observe():
        raise OSError('unexpected I/O failure')
    with pytest.raises(OSError, match='unexpected'):
        sandbox.capture_observation(observe)


@pytest.mark.parametrize('lost', [None, 'RU-nl1', 'RU-nl2', 'NL1-ru', 'NL2-ru'])
def test_ethernet_gate_requires_all_four_independent_receivers(tmp_path, lost):
    import struct
    for name in sandbox.CAPTURES:
        (tmp_path / name).write_bytes(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65536, 1))
    actions = []
    class Peer:
        def __init__(self, role):
            self.role = role
        def request(self, action, nonce):
            actions.append(action)
            if action == 'ethernet-arm':
                return dict(armed=True)
            records = {}
            for link, mac, unused_address, unused_peer, unused_transport in sandbox.LINKS[self.role]:
                peer = sandbox.ethernet_peers(self.role)[mac]
                source, destination = (mac, peer) if action == 'ethernet-send' else (peer, mac)
                hashes = [core.digest(sandbox.ethernet_frame(source, destination, nonce, sequence)) for sequence in range(3)]
                if action == 'ethernet-receive' and lost == self.role + '-' + link:
                    hashes = []
                records[mac] = dict(peer=peer, count=len(hashes), hashes=hashes)
            return dict(records=records)
    guests = {role: Peer(role) for role in sandbox.ROLES}
    if lost:
        with pytest.raises(ValueError, match='ETHERNET_DELIVERY'):
            sandbox.qualify_ethernet(guests, tmp_path)
        assert json.loads((tmp_path / 'ethernet.json').read_text())['status'] == 'UNKNOWN'
    else:
        assert sandbox.qualify_ethernet(guests, tmp_path)['status'] == 'PASS'
    assert actions == ['ethernet-arm'] * 3 + ['ethernet-send'] * 3 + ['ethernet-receive'] * 3
