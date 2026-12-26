import importlib.util
from pathlib import Path
import plistlib
import pytest
import re
import sys
import datetime
import copy


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('ios_project', ROOT / 'clients/ios/project.py')
PROJECT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROJECT)


def test_ios_project_has_real_native_extension_and_unsigned_targets(tmp_path):
    project = PROJECT.generate(ROOT / 'clients/ios', tmp_path, tmp_path / 'native', tmp_path / 'notices')
    text = (project / 'project.pbxproj').read_text()
    assert text.count('com.apple.product-type.app-extension') == 1
    assert text.count('"-lFamilyMesh"') == 2
    assert text.count('"CODE_SIGNING_ALLOWED" = "NO"') == 2
    assert 'PBXCopyFilesBuildPhase' in text
    assert 'PacketBridge.swift' in text
    assert 'PacketTunnelProvider.swift' in text
    assert 'SelfTests.swift' in text
    info = plistlib.loads((tmp_path / 'MeshPacketTunnel.plist').read_bytes())
    assert info['NSExtension']['NSExtensionPointIdentifier'] == 'com.apple.networkextension.packet-tunnel'
    for name in ('MeshPacketTunnel', 'FamilyConnect'):
        entitlement = plistlib.loads((tmp_path / (name+'.entitlements')).read_bytes())
        assert entitlement == {'com.apple.developer.networking.networkextension': ['packet-tunnel-provider'],
                               'keychain-access-groups': ['$(AppIdentifierPrefix)org.familyconnect.mesh.lab.materials']}
        info = plistlib.loads((tmp_path / (name+'.plist')).read_bytes())
        assert info['FCKeychainGroup'] == entitlement['keychain-access-groups'][0]
        assert info['FCTunnelBundleID'] == 'org.familyconnect.mesh.lab.tunnel'
        assert (info['CFBundleShortVersionString'], info['CFBundleVersion']) == (PROJECT.VERSION, PROJECT.BUILD)
        assert re.fullmatch(r'[0-9]{1,4}(\.[0-9]{1,4}){1,3}', PROJECT.VERSION) and int(PROJECT.BUILD) > 0
    assert plistlib.loads((tmp_path / 'FamilyConnect.plist').read_bytes())['CFBundleDisplayName'] == 'Tact VPN'


def test_ios_project_compiles_every_swift_source_once(tmp_path):
    source = ROOT / 'clients/ios'
    project = PROJECT.generate(source, tmp_path, tmp_path / 'native', tmp_path / 'notices')
    text = (project / 'project.pbxproj').read_text()
    listed = set(re.findall(r'"path" = "(' + re.escape(str(source)) + r'/[^"]+\.swift)"', text))
    present = {str(path) for folder in ('App', 'Shared', 'Extension') for path in (source / folder).glob('*.swift')}
    assert listed == present
    # Shared sources are compiled into both targets, the others into one.
    for path in present:
        expected = 2 if '/Shared/' in path else 1
        reference = re.search(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXFileReference";\n"path" = "' + re.escape(path) + '"', text).group(1)
        assert text.count('"fileRef" = "' + reference + '"') == expected


def test_swift_header_matches_the_go_exports():
    exported = set(re.findall(r'^//export (fc_ios_\w+)$', (ROOT / 'clients/ios/native/main.go').read_text(), re.M))
    declared = set(re.findall(r'\b(fc_ios_\w+)\(', (ROOT / 'clients/ios/Shared/Bridge.h').read_text()))
    assert exported == declared and 'fc_ios_control' in exported
    called = set()
    for folder in ('App', 'Shared', 'Extension'):
        for path in (ROOT / 'clients/ios' / folder).glob('*.swift'):
            called |= set(re.findall(r'\b(fc_ios_\w+)\(', path.read_text()))
    assert called == exported


def test_ios_trust_anchor_is_the_family_one():
    anchor = (ROOT / 'clients/ios/bridge/update.pub').read_bytes()
    assert anchor == (ROOT / 'clients/desktop/update.pub').read_bytes() == (ROOT / 'clients/windows/update.pub').read_bytes()


def test_ios_project_generation_is_stable(tmp_path):
    project = PROJECT.generate(ROOT / 'clients/ios', tmp_path, tmp_path / 'native', tmp_path / 'notices')
    first = (project / 'project.pbxproj').read_bytes()
    (project / 'project.pbxproj').unlink()
    project.rmdir()
    PROJECT.generate(ROOT / 'clients/ios', tmp_path, tmp_path / 'native', tmp_path / 'notices')
    assert (project / 'project.pbxproj').read_bytes() == first


def test_development_parameters_and_matching_groups(tmp_path):
    project = PROJECT.generate(ROOT / 'clients/ios', tmp_path, tmp_path / 'native', tmp_path / 'notices',
                               team='TESTTEAM01', bundle='org.example.mesh',
                               app_profile='11111111-1111-1111-1111-111111111111',
                               tunnel_profile='22222222-2222-2222-2222-222222222222')
    text = (project / 'project.pbxproj').read_text()
    assert text.count('"CODE_SIGNING_ALLOWED" = "YES"') == 2
    assert text.count('"DEVELOPMENT_TEAM" = "TESTTEAM01"') == 2
    assert 'CodeSignOnCopy' in text
    for name in ('MeshPacketTunnel', 'FamilyConnect'):
        info = plistlib.loads((tmp_path / (name+'.plist')).read_bytes())
        assert info['FCKeychainGroup'] == '$(AppIdentifierPrefix)org.example.mesh.materials'
        assert info['FCTunnelBundleID'] == 'org.example.mesh.tunnel'


@pytest.mark.parametrize('kwargs', [{'bundle': 'com.apple.managed.vpn.shared'}, {'bundle': 'bad'},
                                    {'team': 'short'}, {'team': 'TESTTEAM01'}, {'app_profile': 'private.p12'},
                                    {'app_profile': '11111111-1111-1111-1111-111111111111'}])
def test_development_rejects_inconsistent_parameters(tmp_path, kwargs):
    with pytest.raises(ValueError):
        PROJECT.generate(ROOT / 'clients/ios', tmp_path, tmp_path, tmp_path, **kwargs)


def test_provisioning_grants_model(monkeypatch):
    monkeypatch.setitem(sys.modules, 'project', PROJECT)
    spec = importlib.util.spec_from_file_location('ios_development', ROOT / 'clients/ios/development.py')
    development = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(development)
    profile = {'TeamIdentifier': ['TESTTEAM01'], 'ApplicationIdentifierPrefix': ['OTHERPRE01'],
               'ExpirationDate': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1),
               'ProvisionedDevices': ['synthetic-device-only'],
               'Entitlements': {'get-task-allow': True, 'application-identifier': 'OTHERPRE01.org.example.mesh',
                                'com.apple.developer.team-identifier': 'TESTTEAM01',
                                'com.apple.developer.networking.networkextension': ['packet-tunnel-provider'],
                                'keychain-access-groups': ['OTHERPRE01.org.example.mesh.materials']}}
    def check(value):
        return development.validate_profile(value, team='TESTTEAM01', bundle='org.example.mesh', service='org.example.mesh.materials')
    assert check(profile) == 'OTHERPRE01'
    for field, value in [('get-task-allow', False), ('application-identifier', 'OTHERPRE01.wrong.bundle'),
                         ('com.apple.developer.team-identifier', 'WRONGTEAM1'),
                         ('com.apple.developer.networking.networkextension', []),
                         ('keychain-access-groups', ['com.apple.managed.vpn.shared'])]:
        invalid = copy.deepcopy(profile)
        invalid['Entitlements'][field] = value
        with pytest.raises(ValueError):
            check(invalid)
    for field, value in [('TeamIdentifier', ['WRONGTEAM1']), ('ProvisionedDevices', []),
                         ('ExpirationDate', datetime.datetime(2000, 1, 1)), ('ApplicationIdentifierPrefix', [])]:
        invalid = copy.deepcopy(profile)
        invalid[field] = value
        with pytest.raises(ValueError):
            check(invalid)


def load_build(monkeypatch):
    monkeypatch.setitem(sys.modules, 'project', PROJECT)
    spec = importlib.util.spec_from_file_location('ios_build', ROOT / 'clients/ios/build.py')
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build


def test_ios_activation_anchor_is_the_one_the_operator_signs_for():
    anchor = (ROOT / 'clients/ios/bridge/activation.pub').read_bytes()
    assert anchor == (ROOT / 'clients/windows/activation.pub').read_bytes()
    assert re.fullmatch(rb'[A-Za-z0-9+/]{43}=\n?', anchor)


def test_ios_build_applies_every_xray_patch_in_order(monkeypatch):
    build = load_build(monkeypatch)
    listed = [path for _, path, _ in build.PATCHES]
    assert [path.name for path in listed] == ['xray-endpoint-only.patch', 'xray-transport-without-sing.patch',
                                              'xray-xhttp-client.patch', 'xray-xhttp-without-reality.patch']
    # No patch lies beside the build without being applied, shipped and recorded.
    assert set(listed) == set((ROOT / 'clients/ios').glob('*.patch'))
    assert len({name for name, _, _ in build.PATCHES}) == len({notice for _, _, notice in build.PATCHES}) == len(listed)
    assert all(name.endswith('_sha256') and notice.startswith('Xray-') for name, _, notice in build.PATCHES)
    # Each patch touches Xray only, and the later one of the two for XHTTP starts from the earlier.
    for path in listed:
        files = re.findall(r'^diff --git a/(\S+) b/(\S+)$', path.read_text(), re.M)
        assert files and all(old == new and not old.startswith(('.', '/')) and '..' not in old for old, new in files)
    client = (ROOT / 'clients/ios/xray-xhttp-client.patch').read_text()
    without = (ROOT / 'clients/ios/xray-xhttp-without-reality.patch').read_text()
    changed = re.search(r'^index [0-9a-f]+\.\.([0-9a-f]+) 100644\n--- a/transport/internet/splithttp/dialer\.go$', client, re.M).group(1)
    assert re.search(r'^index ' + changed + r'\.\.[0-9a-f]+ 100644\n--- a/transport/internet/splithttp/dialer\.go$', without, re.M)


def test_ios_build_refuses_copyleft_and_unused_reality(monkeypatch):
    build = load_build(monkeypatch)
    assert set(build.EXCLUDED) == {'sagernet/sing', 'xtls/reality', 'juju/ratelimit'}

    def answers(modules):
        def capture(*args, **kwargs):
            assert kwargs['env']['GOOS'] == 'ios' and kwargs['env']['GOARCH'] == 'arm64' and './native' in args
            assert '-tags=fc_packet_endpoint' in args and '-mod=readonly' in args
            return '\n'.join(modules)
        return capture
    clean = ['github.com/xtls/xray-core', 'golang.org/x/net', '', 'github.com/apernet/quic-go']
    monkeypatch.setattr(build, 'capture', answers(clean))
    assert build.linked('go', Path('ios.mod'), {})[1] == clean
    for module in ('github.com/sagernet/sing', 'github.com/xtls/reality', 'github.com/juju/ratelimit'):
        monkeypatch.setattr(build, 'capture', answers(clean + [module]))
        with pytest.raises(RuntimeError):
            build.linked('go', Path('ios.mod'), {})
    # The check comes before any test or build, on every host.
    source = (ROOT / 'clients/ios/build.py').read_text()
    assert source.index("linked(go, module, environment)\n        run(go, 'test'") < source.index('if args.host_only:')


def test_ios_offers_the_modes_the_library_starts():
    store = (ROOT / 'clients/ios/Shared/SecureStore.swift').read_text()
    modes = re.search(r'static let modes = \[([^\]]+)\]', store).group(1)
    offered = re.search(r'static let offered = \[([^\]]+)\]', store).group(1)
    assert modes == offered == '"mesh", "http2", "http3"'
    native = (ROOT / 'clients/ios/native/main.go').read_text()
    started = set(re.findall(r'"(\w+)"', ' '.join(re.findall(r'^\tcase ("[a-z0-9]+"(?:, "[a-z0-9]+")*):$', native, re.M))))
    assert started == {'mesh', 'http2', 'http3'}
    # The limit of a stored activation record is the one the library enforces.
    assert 'const MaxActivation = 8192' in (ROOT / 'clients/ios/bridge/activation.go').read_text()
    assert 'case .http2, .http3: return 8192' in store
    # And so is that of what a session knows of the meetings of its gateway.
    assert 'const MaxMeetingNotes = 8192' in (ROOT / 'carrier/wholedevice/notes.go').read_text()
    assert 'case .meshMeetings: return 8192' in store
