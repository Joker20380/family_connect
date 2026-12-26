import copy
import datetime
import importlib.util
import json
from pathlib import Path
import plistlib
import re
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'clients/ios'
MAC = ROOT / 'clients/macos'
SPEC = importlib.util.spec_from_file_location('ios_project', IOS / 'project.py')
PROJECT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROJECT)
GROUP = '$(AppIdentifierPrefix)org.familyconnect.mesh.lab.materials'


def generate(tmp_path, **kwargs):
    return PROJECT.generate(IOS, tmp_path, tmp_path / 'native', tmp_path / 'notices', platform='macos', **kwargs)


def settings(text, name):
    """The build settings of one target, as the generated project spells them."""
    block = re.search(r'"buildSettings" = \{\n("PRODUCT_NAME" = "' + name + r'";\n.*?)\};\n\}', text, re.S).group(1)
    return dict(re.findall(r'^"(\w+)" = (.+);$', block, re.M))


def test_mac_project_is_a_sandboxed_application_with_a_packet_tunnel(tmp_path):
    text = (generate(tmp_path) / 'project.pbxproj').read_text()
    assert text.count('com.apple.product-type.app-extension') == 1 and text.count('com.apple.product-type.application') == 1
    assert 'PBXCopyFilesBuildPhase' in text and '"dstSubfolderSpec" = 13' in text
    for name in ('MeshPacketTunnel', 'FamilyConnect'):
        built = settings(text, name)
        assert built['SDKROOT'] == '"macosx"' and built['MACOSX_DEPLOYMENT_TARGET'] == '"13.0"'
        assert built['ARCHS'] == '"arm64 x86_64"' and built['ONLY_ACTIVE_ARCH'] == '"NO"'
        assert built['CODE_SIGNING_ALLOWED'] == '"NO"' and '"-lFamilyMesh"' in built['OTHER_LDFLAGS']
        # One link map for each architecture, and nothing that belongs to the iPhone.
        assert built['LD_MAP_FILE_PATH'].endswith('/' + name + '-$(CURRENT_ARCH).map"')
        assert not {'IPHONEOS_DEPLOYMENT_TARGET', 'TARGETED_DEVICE_FAMILY', 'ENABLE_BITCODE', 'ENABLE_HARDENED_RUNTIME'} & set(built)
        info = plistlib.loads((tmp_path / (name + '.plist')).read_bytes())
        assert (info['CFBundleShortVersionString'], info['CFBundleVersion']) == (PROJECT.MAC_VERSION, PROJECT.MAC_BUILD)
        assert info['LSMinimumSystemVersion'] == PROJECT.MAC_MINIMUM == '13.0'
        assert info['FCKeychainGroup'] == GROUP and info['FCTunnelBundleID'] == 'org.familyconnect.mesh.lab.tunnel'
        assert 'UILaunchScreen' not in info and 'LSRequiresIPhoneOS' not in info
        entitlement = plistlib.loads((tmp_path / (name + '.entitlements')).read_bytes())
        assert entitlement['com.apple.security.app-sandbox'] is True and entitlement['com.apple.security.network.client'] is True
        assert entitlement['com.apple.developer.networking.networkextension'] == ['packet-tunnel-provider']
        assert entitlement['keychain-access-groups'] == [GROUP]
    application = plistlib.loads((tmp_path / 'FamilyConnect.entitlements').read_bytes())
    tunnel = plistlib.loads((tmp_path / 'MeshPacketTunnel.entitlements').read_bytes())
    # Nothing is granted that the code does not use.
    assert set(application) == {'com.apple.security.app-sandbox', 'com.apple.security.network.client',
                                'com.apple.security.files.user-selected.read-write', 'com.apple.security.personal-information.location',
                                'com.apple.developer.networking.networkextension', 'keychain-access-groups'}
    assert set(tunnel) == {'com.apple.security.app-sandbox', 'com.apple.security.network.client', 'com.apple.security.network.server',
                           'com.apple.developer.networking.networkextension', 'keychain-access-groups'}
    info = plistlib.loads((tmp_path / 'MeshPacketTunnel.plist').read_bytes())
    assert info['NSExtension']['NSExtensionPointIdentifier'] == 'com.apple.networkextension.packet-tunnel'
    info = plistlib.loads((tmp_path / 'FamilyConnect.plist').read_bytes())
    assert info['CFBundleDisplayName'] == 'Tact VPN' and info['NSPrincipalClass'] == 'NSApplication'
    # The question about the place says what it is for, under the name an older and a newer system reads, in both languages.
    names = ('NSLocationUsageDescription', 'NSLocationWhenInUseUsageDescription')
    assert [info[name] for name in names] == [PROJECT.PLACE['ru']] * 2 and 'NSLocationDefaultAccuracyReduced' not in info
    for language, sentence in PROJECT.PLACE.items():
        words = (tmp_path / (language + '.lproj') / 'InfoPlist.strings').read_text(encoding='utf-8')
        assert re.findall(r'^"(\w+)" = "(.+)";$', words, re.M) == [(name, sentence) for name in names]
    assert 'CFBundleIconFile' not in info
    assert re.fullmatch(r'[0-9]{1,4}(\.[0-9]{1,4}){1,3}', PROJECT.MAC_VERSION) and int(PROJECT.MAC_BUILD) > 0


def test_mac_project_shares_every_source_with_the_iphone_but_the_screens(tmp_path):
    text = (generate(tmp_path) / 'project.pbxproj').read_text()
    listed = set(re.findall(r'"path" = "(' + re.escape(str(ROOT)) + r'/[^"]+\.swift)"', text))
    shared, application, extension = PROJECT.swift_sources(IOS, 'macos')
    assert listed == {str(path) for path in shared + application + extension}
    phone = {str(path) for folder in ('App', 'Shared', 'Extension') for path in (IOS / folder).glob('*.swift')}
    mac = {str(path) for path in (MAC / 'App').glob('*.swift')}
    assert mac == {str(MAC / 'App/FamilyConnectMac.swift')}
    assert listed == (phone - {str(IOS / 'App/FamilyConnectApp.swift')}) | mac
    for path in listed:
        expected = 2 if '/Shared/' in path else 1
        reference = re.search(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXFileReference";\n"path" = "' + re.escape(path) + '"', text).group(1)
        assert text.count('"fileRef" = "' + reference + '"') == expected
    # The iPhone project is what it was: it knows nothing of the Mac.
    other = tmp_path / 'phone'
    other.mkdir()
    phone_text = (PROJECT.generate(IOS, other, other / 'native', other / 'notices') / 'project.pbxproj').read_text()
    assert 'macos' not in phone_text.replace(str(tmp_path), '') and 'FamilyConnectApp.swift' in phone_text
    assert 'MACOSX_DEPLOYMENT_TARGET' not in phone_text and '"IPHONEOS_DEPLOYMENT_TARGET" = "16.0"' in phone_text
    assert plistlib.loads((other / 'FamilyConnect.entitlements').read_bytes()) == {
        'com.apple.developer.networking.networkextension': ['packet-tunnel-provider'],
        'keychain-access-groups': [GROUP]}


def test_mac_screens_call_nothing_of_the_iphone_and_only_the_shared_library():
    screens = (MAC / 'App/FamilyConnectMac.swift').read_text()
    assert 'import UIKit' not in screens and 'UIPasteboard' not in screens and 'import AppKit' in screens
    assert screens.count('@main') == 1
    # Every entry of the library the Mac sources use is one the library exports.
    exported = set(re.findall(r'^//export (fc_ios_\w+)$', (IOS / 'native/main.go').read_text(), re.M))
    assert set(re.findall(r'\b(fc_ios_\w+)\(', screens)) <= exported
    # What is shown to the owner of a Mac is written for a Mac.
    texts = (IOS / 'App/Texts.swift').read_text()
    mac_texts = re.search(r'#if os\(macOS\)\n(.*?)#else\n(.*?)#endif', texts, re.S)
    assert 'static let product = "Mac"' in mac_texts.group(1) and 'static let product = "iPhone"' in mac_texts.group(2)
    assert 'Mac засыпает' in mac_texts.group(1) and 'мобильную' not in mac_texts.group(1) and 'мобильную' in mac_texts.group(2)


def test_mac_session_differs_from_the_phone_where_the_sources_say():
    store = (IOS / 'Shared/SecureStore.swift').read_text()
    assert re.search(r'#if os\(macOS\)\n\s+static let productMode: Int32 = 6\n\s+#else\n\s+static let productMode: Int32 = 3\n\s+#endif', store)
    assert re.search(r'#if os\(macOS\)\n(?:\s+//[^\n]*\n)*\s+return selection\.merging\(\[kSecUseDataProtectionKeychain as String: true\]\)[^\n]*\n'
                     r'\s+#else\n\s+return selection\n\s+#endif', store)
    provider = (IOS / 'Extension/PacketTunnelProvider.swift').read_text()
    assert 'mode: SessionRequest.productMode' in provider and not re.search(r'mode: \d', provider)
    native = (IOS / 'native/main.go').read_text()
    assert 'case 3, 6:' in native and 'productStart(raw, mode == 6)' in native and 'start.Desktop = desktop' in native
    # Only the iPhone, whose packet tunnel has a memory limit, gets the soft limit.
    assert re.search(r'if mode == 3 \{\n\t+tune\.Do\(func\(\) \{ debug\.SetMemoryLimit\(sessionMemoryLimit\) \}\)\n\t+\}', native)
    watcher = (IOS / 'Shared/ProviderLifecycle.swift').read_text()
    assert re.search(r'#if os\(macOS\)\n\s+return type == \.wifi \|\| type == \.wiredEthernet\n\s+#else\n\s+return type == \.wifi \|\| type == \.cellular\n\s+#endif', watcher)
    model = (IOS / 'App/AppModel.swift').read_text()
    assert re.search(r'#if os\(macOS\)\n(?:\s+//[^\n]*\n)*\s+settings\.disconnectOnSleep = true\n\s+#endif', model)
    assert 'settings.includeAllNetworks = false; settings.enforceRoutes = false' in model


def test_mac_project_generation_is_stable_and_takes_an_icon(tmp_path):
    first = (generate(tmp_path) / 'project.pbxproj').read_bytes()
    (tmp_path / 'FamilyConnect.xcodeproj/project.pbxproj').unlink()
    (tmp_path / 'FamilyConnect.xcodeproj').rmdir()
    assert (generate(tmp_path) / 'project.pbxproj').read_bytes() == first
    other = tmp_path / 'icon'
    other.mkdir()
    text = (PROJECT.generate(IOS, other, other / 'native', other / 'notices', platform='macos', icon=other / 'FamilyConnect.icns')
            / 'project.pbxproj').read_text()
    reference = re.search(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXFileReference";\n"path" = "[^"]+/FamilyConnect\.icns"', text).group(1)
    # The icon is a resource of the application only.
    assert text.count('"fileRef" = "' + reference + '"') == 1
    assert plistlib.loads((other / 'FamilyConnect.plist').read_bytes())['CFBundleIconFile'] == 'FamilyConnect'
    assert 'CFBundleIconFile' not in plistlib.loads((other / 'MeshPacketTunnel.plist').read_bytes())
    with pytest.raises(ValueError):
        PROJECT.generate(IOS, tmp_path / 'phone', tmp_path, tmp_path, icon=other / 'FamilyConnect.icns')
    with pytest.raises(ValueError):
        PROJECT.generate(IOS, tmp_path / 'other', tmp_path, tmp_path, platform='windows')


def test_mac_development_parameters(tmp_path):
    text = (generate(tmp_path, team='TESTTEAM01', bundle='org.example.mesh', app_profile='11111111-1111-1111-1111-111111111111',
                     tunnel_profile='22222222-2222-2222-2222-222222222222') / 'project.pbxproj').read_text()
    for name, profile in (('MeshPacketTunnel', '22222222-2222-2222-2222-222222222222'), ('FamilyConnect', '11111111-1111-1111-1111-111111111111')):
        built = settings(text, name)
        assert built['CODE_SIGNING_ALLOWED'] == '"YES"' and built['DEVELOPMENT_TEAM'] == '"TESTTEAM01"'
        assert built['PROVISIONING_PROFILE_SPECIFIER'] == '"' + profile + '"' and built['ENABLE_HARDENED_RUNTIME'] == '"YES"'
        info = plistlib.loads((tmp_path / (name + '.plist')).read_bytes())
        assert info['FCKeychainGroup'] == '$(AppIdentifierPrefix)org.example.mesh.materials'
        assert info['FCTunnelBundleID'] == 'org.example.mesh.tunnel'
    assert 'CodeSignOnCopy' in text


def test_mac_provisioning_grants_model(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, 'project', PROJECT)
    spec = importlib.util.spec_from_file_location('macos_development', MAC / 'development.py')
    development = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(development)
    profile = {'TeamIdentifier': ['TESTTEAM01'], 'ApplicationIdentifierPrefix': ['OTHERPRE01'],
               'ExpirationDate': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1),
               'ProvisionedDevices': ['synthetic-mac-only'],
               'Entitlements': {'com.apple.application-identifier': 'OTHERPRE01.org.example.mesh',
                                'com.apple.developer.team-identifier': 'TESTTEAM01',
                                'com.apple.developer.networking.networkextension': ['packet-tunnel-provider'],
                                'keychain-access-groups': ['OTHERPRE01.*']}}

    def check(value):
        return development.validate_profile(value, team='TESTTEAM01', bundle='org.example.mesh', service='org.example.mesh.materials')
    assert check(profile) == 'OTHERPRE01'
    # A profile of the iPhone names its App ID under another key; a system extension has another capability.
    phone = copy.deepcopy(profile)
    phone['Entitlements']['application-identifier'] = phone['Entitlements'].pop('com.apple.application-identifier')
    with pytest.raises(ValueError):
        check(phone)
    for field, value in [('com.apple.application-identifier', 'OTHERPRE01.wrong.bundle'),
                         ('com.apple.developer.team-identifier', 'WRONGTEAM1'),
                         ('com.apple.developer.networking.networkextension', ['packet-tunnel-provider-systemextension']),
                         ('keychain-access-groups', ['com.apple.managed.vpn.shared'])]:
        invalid = copy.deepcopy(profile)
        invalid['Entitlements'][field] = value
        with pytest.raises(ValueError):
            check(invalid)
    for field, value in [('TeamIdentifier', ['WRONGTEAM1']), ('ProvisionedDevices', []), ('ProvisionsAllDevices', True),
                         ('ExpirationDate', datetime.datetime(2000, 1, 1)), ('ApplicationIdentifierPrefix', [])]:
        invalid = copy.deepcopy(profile)
        invalid[field] = value
        with pytest.raises(ValueError):
            check(invalid)
    # The signed bundles must claim exactly the sandbox the project declares for them.
    generate(tmp_path)
    for name, claimed in development.SANDBOX.items():
        declared = plistlib.loads((tmp_path / (name + '.entitlements')).read_bytes())
        assert set(claimed) == {key for key in declared if key.startswith('com.apple.security.')}


def load_build(monkeypatch):
    monkeypatch.setitem(sys.modules, 'project', PROJECT)
    for name, path in (('ios_build', IOS / 'build.py'), ('macos_build', MAC / 'build.py')):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
    return sys.modules['macos_build']


def test_mac_build_refuses_the_modules_the_iphone_refuses(monkeypatch):
    build = load_build(monkeypatch)
    assert build.ios.EXCLUDED == ('sagernet/sing', 'xtls/reality', 'juju/ratelimit')
    assert [(goarch, architecture) for goarch, architecture, _ in build.TARGETS] == [('arm64', 'arm64'), ('amd64', 'x86_64')]
    assert tuple(architecture for _, architecture, _ in build.TARGETS) == PROJECT.MAC_ARCHITECTURES
    assert all(triple == architecture + '-apple-macos' + PROJECT.MAC_MINIMUM for _, architecture, triple in build.TARGETS)
    asked = []

    def answers(modules):
        def capture(*args, **kwargs):
            asked.append((kwargs['env']['GOOS'], kwargs['env']['GOARCH'], kwargs['env']['CGO_ENABLED']))
            assert '-tags=fc_packet_endpoint' in args and '-mod=readonly' in args and './native' in args
            return '\n'.join(modules)
        return capture
    clean = ['github.com/xtls/xray-core', 'golang.org/x/net', '', 'github.com/apernet/quic-go']
    monkeypatch.setattr(build.ios, 'capture', answers(clean))
    for goarch, _, _ in build.TARGETS:
        assert build.ios.linked('go', Path('ios.mod'), {}, 'darwin', goarch)[1] == clean
    assert set(asked) == {('darwin', 'arm64', '1'), ('darwin', 'amd64', '1')}
    for module in ('github.com/sagernet/sing', 'github.com/xtls/reality', 'github.com/juju/ratelimit'):
        monkeypatch.setattr(build.ios, 'capture', answers(clean + [module]))
        with pytest.raises(RuntimeError):
            build.ios.linked('go', Path('ios.mod'), {}, 'darwin', 'amd64')
    source = (MAC / 'build.py').read_text()
    # The module list is asked before anything is tested or built, on every host, and the
    # Go tests of what a Mac changes run before the host-only build ends.
    assert source.index("ios.linked(go, module, environment, 'darwin', goarch)") < source.index("run(go, 'test'") < source.index('if args.host_only:\n            return')
    for name in re.findall(r'Test\w+', build.TESTS):
        assert re.search(r'^func ' + name + r'\(', ''.join(path.read_text() for path in (IOS / 'bridge').glob('*_test.go')), re.M), name


def test_source_archive_names_the_sources_of_each_system(monkeypatch, tmp_path):
    """The archive of our own sources is asked from Git by path, for the iPhone and for the Mac."""
    build = load_build(monkeypatch)
    dependency = tmp_path / 'dependency'
    (dependency / 'inner').mkdir(parents=True)
    (dependency / 'LICENSE').write_text('licence of the dependency\n')
    (dependency / 'inner/code.go').write_text('package inner\n')
    goroot = tmp_path / 'goroot'
    goroot.mkdir()
    (goroot / 'LICENSE').write_text('licence of Go\n')
    commands = []

    def capture(*args, **kwargs):
        if args[1:] == ('env', 'GOROOT'):
            return str(goroot)
        assert args[1] == 'list' and '-m' in args and args[-1] == 'example.org/dependency'
        return '{"Path": "example.org/dependency", "Version": "v1.2.3", "Sum": "h1:sum", "Dir": "%s"}' % dependency
    monkeypatch.setattr(build.ios, 'linked', lambda *args: (['example.org/dependency/inner'], ['example.org/dependency', '']))
    monkeypatch.setattr(build.ios, 'capture', capture)
    monkeypatch.setattr(build.ios, 'run', lambda *args, **kwargs: commands.append((tuple(map(str, args)), kwargs)))
    own = ('carrier', 'pilot/android-restricted', 'LICENSE')
    look = ('clients/assets/fonts', 'clients/assets/maps')
    assert build.ios.LOOK == look
    for name, extra, family in (('phone', {}, ('clients/ios', *look)),
                                ('mac', dict(family=('clients/ios', 'clients/macos', 'clients/assets/macos-door.png', *look)),
                                 ('clients/ios', 'clients/macos', 'clients/assets/macos-door.png', *look))):
        output = tmp_path / name
        output.mkdir()
        commands.clear()
        notices = build.ios.closure('go', Path('ios.mod'), {}, output, **extra)
        (arguments, options), = commands
        assert arguments == ('git', 'archive', '--format=tar.gz', '-o', str(output / 'family-sources.tar.gz'), 'HEAD') + family + own
        assert options == dict(cwd=ROOT) and all((ROOT / path).exists() for path in family + own)
        assert (notices / 'example.org_dependency/LICENSE').read_text() == 'licence of the dependency\n'
        assert (notices / 'Go-LICENSE').exists() and (notices / 'Xray-modifications.patch').exists()
        assert 'SIL OPEN FONT LICENSE' in (notices / 'Roboto-LICENSE.txt').read_text() and 'Natural Earth' in (notices / 'Natural-Earth-NOTICE.txt').read_text()
        with build.ios.tarfile.open(output / 'dependency-sources.tar.gz') as bundle:
            assert 'example.org/dependency/inner/code.go' in bundle.getnames()
    # What the Mac build asks for is what this test asked for.
    assert "family=('clients/ios', 'clients/macos', 'clients/assets/macos-door.png', *ios.LOOK))" in (MAC / 'build.py').read_text()


def test_the_build_asks_the_window_what_the_window_answers(monkeypatch):
    build = load_build(monkeypatch)
    window = (MAC / 'App/FamilyConnectMac.swift').read_text(encoding='utf-8')
    assert tuple(re.findall(r'try check\("([a-z ]+)"', window)) == build.WINDOW
    # The gallery of the iPhone without its lying and its large pages, four pages again in the low window, and the two sheets of a Mac.
    shots = re.findall(r'Shot\(name: "([a-z-]+)"([^\n]*?)\)(?=[,\n])', (ROOT / 'clients/ios/App/Scenes.swift').read_text(encoding='utf-8'))
    pages = {name for name, rest in shots if 'lying: true' not in rest and 'large: true' not in rest}
    low = re.search(r'Shot\.all\.filter \{ (\[[^\]]+\])\.contains', window)[1]
    drawn = pages | {'low-'+name for name in json.loads(low)} | set(re.findall(r'Shot\(name: "(sheet-[a-z]+)"', window))
    assert len(pages) > 40 and set(build.PRINTED) <= set(build.SCREENS) <= drawn


def test_mac_icon_is_a_picture_of_the_door_mark_for_the_build():
    picture = (ROOT / 'clients/assets/macos-door.png').read_bytes()
    # A PNG of 1024 by 1024 points with transparency, which the tools of macOS reduce.
    assert picture[:8] == b'\x89PNG\r\n\x1a\n' and picture[16:24] == (1024).to_bytes(4, 'big') * 2 and picture[25] == 6
    generator = (ROOT / 'scripts/generate_macos_icon.py').read_text()
    assert 'clients/assets/linux-door.xml' in generator and 'clients/assets/macos-door.png' in generator
    build = (MAC / 'build.py').read_text()
    assert "ROOT / 'clients/assets/macos-door.png'" in build and "'iconutil', '--convert', 'icns'" in build
    assert build.count("'clients/assets/macos-door.png'") == 3  # checked for changes, drawn, and shipped with the sources


def test_mac_workflow_builds_what_the_sources_change():
    workflow = (ROOT / '.github/workflows/macos-app.yml').read_text()
    for path in ("'clients/macos/**'", "'clients/ios/**'", "'carrier/**'", "'tests/test_macos_project.py'", "'clients/assets/macos-door.png'",
                 "'clients/assets/fonts/**'", "'clients/assets/maps/**'"):
        assert workflow.count(path) == 2
    assert 'runs-on: macos-15' in workflow and 'Xcode_16.4.app' in workflow and "go-version: '1.26.1'" in workflow
    assert 'python3 -u clients/macos/build.py --out' in workflow and 'scripts/check_public_sources.py' in workflow
    # Actions are pinned to commits, the ones the iPhone workflow uses.
    pins = set(re.findall(r'uses: (\S+@[0-9a-f]{40})', workflow))
    assert pins == set(re.findall(r'uses: (\S+@[0-9a-f]{40})', (ROOT / '.github/workflows/ios-mesh.yml').read_text())) and len(pins) == 3
    assert not re.search(r'uses: \S+@v\d', workflow)
    assert 'secrets.' not in workflow and 'permissions:\n  contents: read' in workflow
