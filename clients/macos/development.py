"""Signs the application for Mac for the owner's own registered Macs.

Run on the owner's Mac from a clean checkout of the exact commit and its verified
unsigned output. Certificates, keys and profiles stay outside the repository. The
installation itself is a separate, explicit step; this helper never performs it.
"""
import argparse
import datetime
import fnmatch
import hashlib
import importlib.util
import json
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
IOS = ROOT / 'clients/ios'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


project = sys.modules.get('project') or load('project', IOS / 'project.py')

# What the code signature of each bundle must claim besides its identity.
SANDBOX = {'FamilyConnect': ('com.apple.security.app-sandbox', 'com.apple.security.network.client',
                             'com.apple.security.files.user-selected.read-write', 'com.apple.security.personal-information.location'),
           'MeshPacketTunnel': ('com.apple.security.app-sandbox', 'com.apple.security.network.client',
                                'com.apple.security.network.server')}


def validate_profile(profile, *, team, bundle, service):
    """A development profile of this team for this App ID and registered Macs.

    A profile for the iPhone names its App ID under another key and is refused here;
    one that provisions all devices is a Developer ID profile, which cannot carry a
    packet tunnel packaged as an application extension."""
    entitlements = profile.get('Entitlements', {})
    prefixes = profile.get('ApplicationIdentifierPrefix', [])
    expiry = profile.get('ExpirationDate')
    if (profile.get('TeamIdentifier') != [team] or len(prefixes) != 1
            or not isinstance(expiry, datetime.datetime)
            or expiry.replace(tzinfo=datetime.timezone.utc) <= datetime.datetime.now(datetime.timezone.utc)
            or not profile.get('ProvisionedDevices') or profile.get('ProvisionsAllDevices')
            or entitlements.get('com.apple.application-identifier') != prefixes[0] + '.' + bundle
            or entitlements.get('com.apple.developer.team-identifier') != team
            or 'packet-tunnel-provider' not in entitlements.get('com.apple.developer.networking.networkextension', [])):
        raise ValueError('Mac development provisioning identity/capability/device/expiry mismatch')
    group = prefixes[0] + '.' + service
    if not any(fnmatch.fnmatchcase(group, grant) for grant in entitlements.get('keychain-access-groups', [])):
        raise ValueError('Provisioning does not grant the app-specific Keychain group')
    return prefixes[0]


def main(args):
    result = args.unsigned.resolve()
    manifest = json.loads((result / 'manifest.json').read_text())
    for relative, expected in json.loads((result / 'sha256.json').read_text()).items():
        path = (result / relative).resolve()
        if not path.is_relative_to(result) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Unsigned artifact hash mismatch')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if manifest['source_sha'] != head:
        raise ValueError('Unsigned artifact source must equal this checkout HEAD')
    subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', 'clients/macos', 'clients/ios', 'clients/assets/macos-door.png',
                    'clients/assets/fonts', 'clients/assets/maps'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    profiles = []
    for path in (args.app_profile, args.tunnel_profile):
        if path.resolve().is_relative_to(ROOT):
            raise ValueError('Keep provisioning outside the repository')
        profiles.append(plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(path)], stderr=subprocess.DEVNULL)))
    prefixes = [validate_profile(profile, team=args.team, bundle=args.bundle + suffix, service=args.bundle+'.materials')
                for profile, suffix in zip(profiles, ('', '.tunnel'))]
    if prefixes[0] != prefixes[1]:
        raise ValueError('App and extension must share the actual provisioning App ID prefix')
    output = args.out.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError('Keep development products outside the repository')
    output.mkdir(parents=True, exist_ok=False)
    build = sys.modules.get('macos_build') or load('macos_build', ROOT / 'clients/macos/build.py')
    with tempfile.TemporaryDirectory(prefix='fc-macos-icon-') as directory:
        generated = project.generate(IOS, output, result / 'macosx', result / 'notices', platform='macos', icon=build.icon(Path(directory)),
                                     bundle=args.bundle, team=args.team, app_profile=profiles[0]['UUID'], tunnel_profile=profiles[1]['UUID'])
        subprocess.run(['xcodebuild', '-project', str(generated), '-target', 'FamilyConnect', '-configuration', 'Release',
                        '-sdk', 'macosx', 'CONFIGURATION_BUILD_DIR='+str(output / 'products'), 'build'], check=True)
    app = output / 'products/FamilyConnect.app'
    group = prefixes[0]+'.'+args.bundle+'.materials'
    for name, product, bundle in (('MeshPacketTunnel', app / 'Contents/PlugIns/MeshPacketTunnel.appex', args.bundle+'.tunnel'),
                                  ('FamilyConnect', app, args.bundle)):
        subprocess.run(['codesign', '--verify', '--strict', str(product)], check=True)
        signed = plistlib.loads(subprocess.check_output(['codesign', '-d', '--entitlements', '-', '--xml', str(product)], stderr=subprocess.DEVNULL))
        info = plistlib.loads((product / 'Contents/Info.plist').read_bytes())
        if (signed.get('keychain-access-groups') != [group]
                or signed.get('com.apple.application-identifier') != prefixes[0]+'.'+bundle
                or signed.get('com.apple.developer.team-identifier') != args.team
                or signed.get('com.apple.developer.networking.networkextension') != ['packet-tunnel-provider']
                or any(signed.get(key) is not True for key in SANDBOX[name])
                or not (product / 'Contents/embedded.provisionprofile').is_file()
                or info.get('CFBundleIdentifier') != bundle or info.get('FCKeychainGroup') != group
                or info.get('FCMaterialService') != args.bundle+'.materials'
                or info.get('FCTunnelBundleID') != args.bundle+'.tunnel'):
            raise ValueError('Signed entitlements and app/extension parameters do not match')
    receipt = {'source_sha': head, 'unsigned_manifest_sha256': hashlib.sha256((result / 'manifest.json').read_bytes()).hexdigest(),
               'development_signed': True, 'mac_install': 'NOT_RUN', 'system_VPN': 'NOT_RUN'}
    (output / 'development-receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print('Signed development candidate verified locally. Installation and acceptance on a Mac remain separate.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--unsigned', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--team', required=True)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--app-profile', type=Path, required=True)
    parser.add_argument('--tunnel-profile', type=Path, required=True)
    main(parser.parse_args())
