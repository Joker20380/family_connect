import hashlib
import json
import plistlib
import re
import uuid
from pathlib import Path

# The version the owner sees and the build number the MESH access service is told.
VERSION = '0.2.0'
BUILD = '4'
# The same for the application for Mac, which is built from the same sources.
MAC_VERSION = '0.1.0'
MAC_BUILD = '1'
MAC_MINIMUM = '13.0'
MAC_ARCHITECTURES = ('arm64', 'x86_64')

SHARED = ('PacketBridge.swift', 'SecureStore.swift', 'ProviderLifecycle.swift')
APPLICATION = ('AppModel.swift', 'Control.swift', 'Texts.swift', 'Look.swift', 'Parts.swift', 'Wheel.swift', 'Earth.swift', 'Globe.swift',
               'Signals.swift', 'Shell.swift', 'Home.swift', 'Pages.swift', 'Sheets.swift', 'Scenes.swift',
               'SelfTests.swift', 'DevelopmentTests.swift', 'ProductTests.swift', 'LookTests.swift')
# What the look needs besides the code, in clients/assets: the letters and the maps, the same files as in the other applications.
LETTERS = ('Roboto-Regular.ttf', 'Roboto-Medium.ttf', 'Roboto-Light.ttf', 'FCMatrix-Regular.ttf', 'FCMatrixSolid-Regular.ttf')
MAPS = ('coast.bin', 'land-dots.bin')
# Why the application asks for the place, in the languages it speaks. The system shows these words in its own question.
PLACE = {'ru': 'Приблизительное место нужно только для точки на карте. Оно не сохраняется и никуда не отправляется.',
         'en': 'The approximate place is only for a dot on the map. It is never saved and never sent.'}


def swift_sources(root: Path, platform='ios'):
    """The Swift sources of both targets: shared, application only, packet tunnel only.

    `root` is clients/ios. A Mac has its own entry point and screens, in clients/macos,
    and everything else in common with the iPhone."""
    if platform not in ('ios', 'macos'):
        raise ValueError('Unknown platform')
    screens = root.parent / 'macos/App/FamilyConnectMac.swift' if platform == 'macos' else root / 'App/FamilyConnectApp.swift'
    return ([root / 'Shared' / name for name in SHARED], [screens] + [root / 'App' / name for name in APPLICATION],
            [root / 'Extension/PacketTunnelProvider.swift'])


def generate(root: Path, output: Path, native: Path, notices: Path, *,
             bundle='org.familyconnect.mesh.lab', team=None, app_profile=None, tunnel_profile=None, platform='ios', icon=None):
    mac = platform == 'macos'
    shared_paths, app_paths, extension_paths = swift_sources(root, platform)
    if icon is not None and not mac:
        raise ValueError('Only the application for Mac takes an icon file')
    if not re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+){2,}', bundle) or bundle.startswith('com.apple.'):
        raise ValueError('Invalid app-specific bundle identifier')
    if team is not None and not re.fullmatch(r'[A-Z0-9]{10}', team):
        raise ValueError('Team must be a ten-character identifier')
    if any(value is not None for value in (team, app_profile, tunnel_profile)) and not all((team, app_profile, tunnel_profile)):
        raise ValueError('Development signing requires Team and both local profile UUIDs')
    for profile in (app_profile, tunnel_profile):
        if profile is not None:
            try:
                valid = str(uuid.UUID(profile)) == profile.lower()
            except ValueError:
                valid = False
            if not valid:
                raise ValueError('Provisioning profile must be a UUID, not a file or secret')
    service = bundle + '.materials'
    group_name = '$(AppIdentifierPrefix)' + service
    objects = {}

    def add(key, kind, **fields):
        identifier = hashlib.sha256(key.encode()).hexdigest()[:24].upper()
        objects[identifier] = dict(isa=kind, **fields)
        return identifier

    def reference(path, kind='sourcecode.swift', tree='<absolute>'):
        return add(str(path), 'PBXFileReference', path=str(path), sourceTree=tree, lastKnownFileType=kind)

    def buildfile(name, reference_id, **fields):
        return add(name, 'PBXBuildFile', fileRef=reference_id, **fields)

    shared = [reference(path) for path in shared_paths]
    app_files = [reference(path) for path in app_paths]
    extension_files = [reference(path) for path in extension_paths]
    resource = reference(notices, 'folder')
    picture = reference(icon, 'image.icns') if icon is not None else None
    assets = root.parent / 'assets'
    look = [reference(assets / 'fonts' / name, 'file') for name in LETTERS] + [reference(assets / 'maps' / name, 'file') for name in MAPS]
    # A Mac asks with a key of its own; its newer systems read the one of the iPhone as well.
    question = ('NSLocationUsageDescription', 'NSLocationWhenInUseUsageDescription') if mac else ('NSLocationWhenInUseUsageDescription',)
    words = []
    for language, sentence in PLACE.items():
        folder = output / (language+'.lproj')
        folder.mkdir(exist_ok=True)
        (folder / 'InfoPlist.strings').write_text(''.join('"'+key+'" = '+json.dumps(sentence, ensure_ascii=False)+';\n' for key in question), encoding='utf-8')
        words.append(add('words'+language, 'PBXFileReference', path=str(folder / 'InfoPlist.strings'), sourceTree='<absolute>',
                         lastKnownFileType='text.plist.strings', name=language))
    look.append(add('words', 'PBXVariantGroup', name='InfoPlist.strings', children=words, sourceTree='<group>'))
    products = [reference('FamilyConnect.app', 'wrapper.application', 'BUILT_PRODUCTS_DIR'),
                reference('MeshPacketTunnel.appex', 'wrapper.app-extension', 'BUILT_PRODUCTS_DIR')]
    product_group = add('products', 'PBXGroup', children=products, sourceTree='<group>', name='Products')
    group = add('root', 'PBXGroup', children=shared+app_files+extension_files+look+[resource]+([picture] if picture else [])+[product_group],
                sourceTree='<group>')
    targets = []
    for index, name in enumerate(('MeshPacketTunnel', 'FamilyConnect')):
        is_extension = index == 0
        files = extension_files if is_extension else app_files
        sources = add(name+'sources', 'PBXSourcesBuildPhase', buildActionMask=2147483647,
                      files=[buildfile(name+item, item) for item in shared+files], runOnlyForDeploymentPostprocessing=0)
        # The packet tunnel draws nothing: it gets neither the icon nor what the look needs.
        pictures = [buildfile(name+'icon', picture)] if picture and not is_extension else []
        if not is_extension:
            pictures += [buildfile(name+item, item) for item in look]
        resources = add(name+'resources', 'PBXResourcesBuildPhase', buildActionMask=2147483647,
                        files=[buildfile(name+'notices', resource)]+pictures, runOnlyForDeploymentPostprocessing=0)
        info = dict(CFBundleIdentifier='$(PRODUCT_BUNDLE_IDENTIFIER)', CFBundleName=name,
                    CFBundleExecutable='$(EXECUTABLE_NAME)', CFBundlePackageType='XPC!' if is_extension else 'APPL',
                    CFBundleShortVersionString=MAC_VERSION if mac else VERSION, CFBundleVersion=MAC_BUILD if mac else BUILD,
                    CFBundleDevelopmentRegion='ru',
                    FCKeychainGroup=group_name, FCMaterialService=service, FCTunnelBundleID=bundle+'.tunnel')
        if mac:
            info.update(CFBundleInfoDictionaryVersion='6.0', LSMinimumSystemVersion=MAC_MINIMUM)
        if is_extension:
            info['NSExtension'] = dict(NSExtensionPointIdentifier='com.apple.networkextension.packet-tunnel',
                                      NSExtensionPrincipalClass='$(PRODUCT_MODULE_NAME).PacketTunnelProvider')
        elif mac:
            info.update(CFBundleDisplayName='Tact VPN', NSPrincipalClass='NSApplication', NSHighResolutionCapable=True,
                        LSApplicationCategoryType='public.app-category.utilities', ATSApplicationFontsPath='.',
                        **dict.fromkeys(question, PLACE['ru']))
            if picture:
                info['CFBundleIconFile'] = Path(icon).stem
        else:
            sides = ['UIInterfaceOrientation'+side for side in ('Portrait', 'LandscapeLeft', 'LandscapeRight')]
            info.update(UILaunchScreen={}, LSRequiresIPhoneOS=True, CFBundleDisplayName='Tact VPN', UIAppFonts=list(LETTERS),
                        UIUserInterfaceStyle='Dark', UISupportedInterfaceOrientations=sides,
                        **{'UISupportedInterfaceOrientations~ipad': sides+['UIInterfaceOrientationPortraitUpsideDown']},
                        NSLocationDefaultAccuracyReduced=True, **dict.fromkeys(question, PLACE['ru']))
        if not is_extension:
            info['CFBundleLocalizations'] = list(PLACE)
        plist = output / (name+'.plist')
        plist.write_bytes(plistlib.dumps(info))
        entitlements = output / (name+'.entitlements')
        granted = {'com.apple.developer.networking.networkextension': ['packet-tunnel-provider'],
                   'keychain-access-groups': [group_name]}
        if mac:
            # On a Mac an application extension is loaded only when it is sandboxed, and the
            # application shares the Keychain group with it from a sandbox of its own. Both
            # connect out; the application also reads the activation file the owner picks, writes
            # the diagnostics where the owner says, and may ask for the place for a dot on the map.
            granted.update({'com.apple.security.app-sandbox': True, 'com.apple.security.network.client': True})
            if is_extension:
                granted['com.apple.security.network.server'] = True
            else:
                granted.update({'com.apple.security.files.user-selected.read-write': True,
                                'com.apple.security.personal-information.location': True})
        entitlements.write_bytes(plistlib.dumps(granted))
        settings = dict(PRODUCT_NAME=name, PRODUCT_BUNDLE_IDENTIFIER=bundle+('.tunnel' if is_extension else ''),
                        INFOPLIST_FILE=str(plist), CODE_SIGN_ENTITLEMENTS=str(entitlements), SWIFT_VERSION='5.0',
                        IPHONEOS_DEPLOYMENT_TARGET='16.0', TARGETED_DEVICE_FAMILY='1,2',
                        SWIFT_OBJC_BRIDGING_HEADER=str(root / 'Shared/Bridge.h'),
                        LIBRARY_SEARCH_PATHS=[str(native)],
                        OTHER_LDFLAGS=['-lFamilyMesh', '-lresolv', '-framework', 'Security', '-framework', 'CoreFoundation'],
                        LD_GENERATE_MAP_FILE='YES', LD_MAP_FILE_PATH=str(output / (name+'.map')),
                        CODE_SIGNING_ALLOWED='NO', ENABLE_BITCODE='NO',
                        APPLICATION_EXTENSION_API_ONLY='YES' if is_extension else 'NO',
                        SKIP_INSTALL='YES' if is_extension else 'NO')
        if mac:
            # One binary for both kinds of Mac, and one link map for each architecture.
            del settings['IPHONEOS_DEPLOYMENT_TARGET'], settings['TARGETED_DEVICE_FAMILY'], settings['ENABLE_BITCODE']
            settings.update(SDKROOT='macosx', MACOSX_DEPLOYMENT_TARGET=MAC_MINIMUM, ARCHS=' '.join(MAC_ARCHITECTURES),
                            ONLY_ACTIVE_ARCH='NO', LD_MAP_FILE_PATH=str(output / (name+'-$(CURRENT_ARCH).map')))
        if team:
            settings.update(DEVELOPMENT_TEAM=team, CODE_SIGNING_ALLOWED='YES', CODE_SIGN_STYLE='Manual',
                            CODE_SIGN_IDENTITY='Apple Development',
                            PROVISIONING_PROFILE_SPECIFIER=tunnel_profile if is_extension else app_profile)
            if mac:
                settings['ENABLE_HARDENED_RUNTIME'] = 'YES'
        config = add(name+'release', 'XCBuildConfiguration', name='Release', buildSettings=settings)
        configs = add(name+'configs', 'XCConfigurationList', buildConfigurations=[config], defaultConfigurationName='Release', defaultConfigurationIsVisible=0)
        phases = [sources, resources]
        dependencies = []
        if not is_extension:
            embedded = buildfile('embedded-extension', products[1], settings={'ATTRIBUTES': ['RemoveHeadersOnCopy'] + (['CodeSignOnCopy'] if team else [])})
            phases.append(add('embed', 'PBXCopyFilesBuildPhase', buildActionMask=2147483647, files=[embedded],
                              dstPath='', dstSubfolderSpec=13, runOnlyForDeploymentPostprocessing=0))
            dependencies.append(add('extension-dependency', 'PBXTargetDependency', target=targets[0]))
        targets.append(add(name, 'PBXNativeTarget', name=name, productName=name, buildConfigurationList=configs,
                           buildPhases=phases, dependencies=dependencies, buildRules=[],
                           productReference=products[1 if is_extension else 0],
                           productType='com.apple.product-type.app-extension' if is_extension else 'com.apple.product-type.application'))
    config = add('projectrelease', 'XCBuildConfiguration', name='Release', buildSettings={})
    configs = add('projectconfigs', 'XCConfigurationList', buildConfigurations=[config], defaultConfigurationName='Release', defaultConfigurationIsVisible=0)
    project = add('project', 'PBXProject', buildConfigurationList=configs, compatibilityVersion='Xcode 14.0',
                  developmentRegion='ru', hasScannedForEncodings=0, knownRegions=['ru', 'en', 'Base'],
                  mainGroup=group, productRefGroup=product_group, projectDirPath='', projectRoot='', targets=targets)

    def encode(value):
        if isinstance(value, dict):
            return '{\n' + ''.join(f'{json.dumps(key)} = {encode(item)};\n' for key, item in value.items()) + '}'
        if isinstance(value, list):
            return '(' + ','.join(encode(item) for item in value) + ')'
        return json.dumps(value)

    path = output / 'FamilyConnect.xcodeproj'
    path.mkdir()
    (path / 'project.pbxproj').write_text(encode(dict(archiveVersion=1, classes={}, objectVersion=56, objects=objects, rootObject=project)))
    return path
