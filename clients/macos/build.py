"""Builds the unsigned application for Mac and checks what a build can check.

The Go library, the packet tunnel and everything but the screens are the sources of
the iPhone application in clients/ios; this script reuses the steps of its build.
On Linux, with --host-only, only the module list and the Go tests of what a Mac
changes are run.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'clients/macos'
IOS = ROOT / 'clients/ios'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# The build of the iPhone application imports its project generator by this name.
project = sys.modules.get('project') or load('project', IOS / 'project.py')
ios = sys.modules.get('ios_build') or load('ios_build', IOS / 'build.py')
simulator = sys.modules.get('ios_simulator') or load('ios_simulator', IOS / 'simulator.py')
run, capture = ios.run, ios.capture

XCODE = 'Xcode 16.4\nBuild version 16F6'
SDK = '15.5'
# Go names the architectures its own way; the clang triple fixes the oldest macOS.
TARGETS = (('arm64', 'arm64', 'arm64-apple-macos'+project.MAC_MINIMUM), ('amd64', 'x86_64', 'x86_64-apple-macos'+project.MAC_MINIMUM))
# What a Mac changes in the shared Go code: how many connections a session may have,
# the system the access service is told, and the binding to the physical interface,
# which only a Mac can try for real.
TESTS = '^(TestHTTPStreamsAreBounded|TestStartNamesItsSystemOnlyThroughTheNativeLayer|TestDarwinSocketBindingReadback)$'
SYMBOLS = ['_fc_ios_start', '_fc_ios_write', '_fc_ios_read', '_fc_ios_commit_start', '_fc_ios_info', '_fc_ios_take_cache',
           '_fc_ios_take_meetings', 'wholedevice', 'tcpforward', 'familysession', 'bootstrap', 'telemost', 'desktopmesh', 'xray-core/proxy/tun']
# What the window has to answer, in this order; the application prints the same names.
WINDOW = ('size', 'buttons', 'menu', 'row', 'back', 'escape', 'link', 'home', 'simple', 'list', 'list closed', 'full', 'carried', 'question', 'stay', 'closed')
# Pages of the gallery that must not be missing: one of each kind, the low window and what only a Mac has.
SCREENS = ('home', 'home-off', 'home-fail', 'home-new', 'home-en', 'easy', 'easy-server', 'easy-mode', 'route', 'chats', 'settings', 'access', 'connection', 'view',
           'help', 'about', 'special', 'invite', 'sheet-mode', 'low-home', 'low-easy', 'low-route', 'sheet-save', 'sheet-quit')
# The pictures that are also printed into the log, for a review where the artifact cannot be downloaded.
PRINTED = ('home', 'home-fail', 'easy', 'route', 'chats', 'settings', 'access', 'connection', 'help', 'sheet-mode', 'sheet-quit', 'low-home', 'low-route')
# A picture of an empty window is far below this.
EMPTY_PICTURE = 12000
BINARIES = (('FamilyConnect', 'Contents/MacOS/FamilyConnect'),
            ('MeshPacketTunnel', 'Contents/PlugIns/MeshPacketTunnel.appex/Contents/MacOS/MeshPacketTunnel'))


def typecheck(sdkpath, environment):
    """Both targets through the Swift compiler alone: a mistake in a screen is told in
    seconds, before the library is built."""
    shared, application, extension = project.swift_sources(IOS, 'macos')
    common = ['xcrun', '--sdk', 'macosx', 'swiftc', '-typecheck', '-swift-version', '5', '-parse-as-library', '-sdk', sdkpath,
              '-import-objc-header', IOS / 'Shared/Bridge.h']
    for _, architecture, triple in TARGETS:
        run(*common, '-target', triple, '-module-name', 'FamilyConnect', *shared, *application, env=environment)
        run(*common, '-target', triple, '-module-name', 'MeshPacketTunnel', '-application-extension', *shared, *extension, env=environment)


def icon(workspace):
    """The icon file of the application, from the committed picture of the door mark."""
    iconset = workspace / 'FamilyConnect.iconset'
    iconset.mkdir()
    for points in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            name = f'icon_{points}x{points}' + ('@2x' if scale == 2 else '') + '.png'
            run('sips', '-z', points*scale, points*scale, ROOT / 'clients/assets/macos-door.png', '--out', iconset / name)
    target = workspace / 'FamilyConnect.icns'
    run('iconutil', '--convert', 'icns', '--output', target, iconset)
    return target


def selftest(binary, architecture, output):
    """Runs the isolated checks inside the built binary. They cross Swift, C and Go for
    real and touch no VPN configuration, no Keychain and no network."""
    receipt = output / f'self-test-{architecture}.json'
    done = subprocess.run(['arch', '-'+architecture, str(binary), '--self-test', str(receipt)], timeout=240,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (output / f'self-test-{architecture}.log').write_text(done.stdout)
    print(done.stdout, flush=True)
    result = json.loads(receipt.read_text()) if receipt.exists() else {}
    if done.returncode != 0 or result.get('passed') is not True or result.get('handles') != 0 or result.get('architecture') != architecture:
        raise RuntimeError('Isolated Swift/C/Go checks failed on '+architecture+': '+json.dumps(result, ensure_ascii=False))
    return result


def shown(binary, *arguments, seconds, log):
    """Runs the application with its window, in the display session of the build machine."""
    done = subprocess.run([str(binary), *map(str, arguments)], timeout=seconds, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log.write_text(done.stdout)
    print(done.stdout, flush=True)
    return done


def window(binary, output):
    """The real window over fixtures, pressed with events of a mouse and a keyboard: its size, the round
    buttons of the system in the header, the ways through the pages, the question before it closes."""
    receipt = output / 'window.json'
    # Only a build machine carries the window with its real pointer: the owner may be using theirs.
    pointer = os.environ.get('GITHUB_ACTIONS') == 'true'
    if not pointer:
        print('NOT CHECKED here: the window carried by its header with a real pointer', flush=True)
    done = shown(binary, '--window-test', receipt, *(['--pointer'] if pointer else []), seconds=120, log=output / 'window.log')
    result = json.loads(receipt.read_text()) if receipt.exists() else {}
    expected = tuple(name for name in WINDOW if pointer or name != 'carried')
    if done.returncode != 0 or result.get('passed') is not True or tuple(result.get('checks', ())) != expected:
        raise RuntimeError('The window does not answer as it should: '+json.dumps(result, ensure_ascii=False)+done.stdout[-400:])
    return result['checks']


def preview(binary, output):
    """The real window over fixtures, page by page, as pictures. A build that cannot draw them fails."""
    folder = output / 'screens'
    done = shown(binary, '--preview', folder, seconds=240, log=output / 'screens.log')
    receipt = folder / 'preview.json'
    drawn = json.loads(receipt.read_text()).get('pictures', {}) if receipt.exists() else {}
    if done.returncode != 0 or not set(SCREENS) <= set(drawn) or set(drawn) != {path.stem for path in folder.glob('*.png')}:
        raise RuntimeError('The pages were not drawn: '+done.stdout[-400:])
    print('pages', json.dumps(drawn), flush=True)
    for name, (wide, high, size) in sorted(drawn.items()):
        if (wide, high) != (380, 660 if name.startswith('low-') else 725) or size < EMPTY_PICTURE:
            raise RuntimeError(f'A page was drawn empty or in another size: {name}, {wide} by {high}, {size} bytes')
    simulator.print_pictures(folder, PRINTED)
    return sorted(drawn)


def build(args):
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    go = str(Path(args.go).resolve())
    version = capture(go, 'version')
    if 'go1.26.1 ' not in version:
        raise RuntimeError('Go 1.26.1 required')
    run('git', 'diff', '--exit-code', 'HEAD', '--', 'clients/macos', 'clients/ios', 'clients/assets/macos-door.png', *ios.LOOK,
        'carrier', 'pilot/android-restricted', cwd=ROOT)
    environment = {key: value for key, value in os.environ.items() if key not in ('GOFLAGS', 'FC_TELEMOST_ROOM', 'YANDEX_TELEMOST_OAUTH_TOKEN')}
    environment.update(GOTOOLCHAIN='local', GOWORK='off')
    manifest = dict(source_sha=capture('git', 'rev-parse', 'HEAD', cwd=ROOT), version=project.MAC_VERSION, build=project.MAC_BUILD,
                    go=version, xray=ios.XRAY, patch_sha256=hashlib.sha256(ios.PATCH.read_bytes()).hexdigest(), targets=[],
                    **{name: hashlib.sha256(patch.read_bytes()).hexdigest() for name, patch, _ in ios.PATCHES},
                    system=platform.platform(), python=platform.python_version(), image=os.environ.get('ImageVersion'),
                    signing='unsigned', installed='NOT_RUN', real_vpn='NOT_RUN', gateway='NOT_RUN')
    darwin = platform.system() == 'Darwin'
    if not darwin and not args.host_only:
        raise RuntimeError('A Mac is required; on another system use --host-only')
    with tempfile.TemporaryDirectory(prefix='fc-macos-') as directory:
        workspace = Path(directory)
        if not args.host_only:
            if capture('xcodebuild', '-version') != XCODE:
                raise RuntimeError('macOS and Xcode 16.4 (16F6) required')
            sdkpath = capture('xcrun', '--sdk', 'macosx', '--show-sdk-path')
            if capture('xcrun', '--sdk', 'macosx', '--show-sdk-version') != SDK:
                raise RuntimeError('macOS SDK '+SDK+' required')
            manifest.update(xcode=capture('xcodebuild', '-version'), swift=capture('xcrun', 'swift', '--version'),
                            clang=capture('xcrun', 'clang', '--version'), sdk=SDK, minimum=project.MAC_MINIMUM)
            typecheck(sdkpath, environment)
        module, _ = ios.prepare(workspace, go)
        flags = ['-tags=fc_packet_endpoint', '-mod=readonly', '-modfile='+str(module)]
        # The same modules are refused as on the iPhone, for both kinds of Mac.
        lists = [sorted(set(ios.linked(go, module, environment, 'darwin', goarch)[1])) for goarch, _, _ in TARGETS]
        if lists[0] != lists[1]:
            raise RuntimeError('The two architectures link different modules')
        run(go, 'test', *flags, '-v', '-race', '-count=1', '-timeout=180s', '-run='+TESTS, '-ldflags=-checklinkname=0', './bridge',
            cwd=IOS, env=environment)
        if args.host_only:
            return
        destination = output / 'macosx'
        destination.mkdir()
        libraries = []
        for goarch, architecture, triple in TARGETS:
            compiler = workspace / (architecture+'-clang')
            compiler.write_text('#!/bin/sh\nexec xcrun --sdk macosx clang -target '+triple+' -isysroot "'+sdkpath+'" "$@"\n')
            compiler.chmod(0o755)
            native = environment | dict(GOOS='darwin', GOARCH=goarch, CGO_ENABLED='1', CC=str(compiler))
            library = workspace / architecture / 'libFamilyMesh.a'
            library.parent.mkdir()
            run(go, 'build', *flags, '-trimpath', '-ldflags=-checklinkname=0', '-buildmode=c-archive', '-o', library, './native',
                cwd=IOS, env=native)
            libraries.append(library)
            manifest['targets'].append(dict(sdk='macosx', sdk_version=SDK, target=triple, goos='darwin', goarch=goarch, signing='unsigned'))
        run('xcrun', 'lipo', '-create', *libraries, '-output', destination / 'libFamilyMesh.a')
        notices = ios.closure(go, module, environment, output, 'darwin', 'arm64',
                              family=('clients/ios', 'clients/macos', 'clients/assets/macos-door.png', *ios.LOOK))
        project_dir = workspace / 'project'
        project_dir.mkdir()
        generated = project.generate(IOS, project_dir, destination, notices, platform='macos', icon=icon(workspace))
        run('xcodebuild', '-project', generated, '-target', 'FamilyConnect', '-configuration', 'Release', '-sdk', 'macosx',
            'CODE_SIGNING_ALLOWED=NO', 'SYMROOT='+str(project_dir / 'products'), 'build', env=environment)
        app = destination / 'FamilyConnect.app'
        shutil.copytree(project_dir / 'products/Release/FamilyConnect.app', app, symlinks=True)
        for name, relative in BINARIES:
            binary = app / relative
            if sorted(capture('xcrun', 'lipo', '-archs', binary).split()) != sorted(architecture for _, architecture, _ in TARGETS):
                raise RuntimeError('Not a binary for both kinds of Mac: '+name)
            for _, architecture, _ in TARGETS:
                symbols = capture('xcrun', 'nm', '-arch', architecture, binary)
                for symbol in SYMBOLS + (['_fc_ios_control'] if name == 'FamilyConnect' else []):
                    if symbol not in symbols:
                        raise RuntimeError('Missing linked symbol: '+symbol)
                (destination / f'{name}-{architecture}-symbols.txt').write_text(symbols+'\n')
                loads = capture('xcrun', 'vtool', '-arch', architecture, '-show-build', binary)
                if 'platform MACOS\n' not in loads or 'minos '+project.MAC_MINIMUM+'\n' not in loads:
                    raise RuntimeError('Wrong Mach-O platform or oldest system: '+loads)
                (destination / f'{name}-{architecture}-platform.txt').write_text(loads+'\n')
                shutil.copy2(project_dir / f'{name}-{architecture}.map', destination)
        application = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
        tunnel = plistlib.loads((app / 'Contents/PlugIns/MeshPacketTunnel.appex/Contents/Info.plist').read_bytes())
        if (application.get('CFBundleIdentifier') != 'org.familyconnect.mesh.lab' or tunnel.get('CFBundleIdentifier') != application.get('FCTunnelBundleID')
                or any((item.get('CFBundleShortVersionString'), item.get('CFBundleVersion'), item.get('LSMinimumSystemVersion'))
                       != (project.MAC_VERSION, project.MAC_BUILD, project.MAC_MINIMUM) for item in (application, tunnel))
                or tunnel.get('NSExtension', {}).get('NSExtensionPointIdentifier') != 'com.apple.networkextension.packet-tunnel'
                or tunnel['NSExtension'].get('NSExtensionPrincipalClass') != 'MeshPacketTunnel.PacketTunnelProvider'
                or not (app / 'Contents/Resources' / (application.get('CFBundleIconFile', '')+'.icns')).is_file()):
            raise RuntimeError('The built bundles do not say what the project declared')
        # The isolated checks run in the binary that was just built, natively and, where
        # this Mac can translate Intel code, in the Intel half as well. A Mac starts only
        # signed code, so they run in a copy signed for this machine alone; what is
        # delivered stays unsigned.
        running = workspace / 'running/FamilyConnect.app'
        shutil.copytree(app, running, symlinks=True)
        run('codesign', '--force', '--sign', '-', running / 'Contents/PlugIns/MeshPacketTunnel.appex')
        run('codesign', '--force', '--sign', '-', running)
        binary = running / BINARIES[0][1]
        manifest['run_signing'] = 'ad-hoc copy; unsigned artifacts preserved'
        manifest['self_test'] = {'arm64': 'NOT_RUN', 'x86_64': 'NOT_RUN'}
        native_architecture = 'arm64' if platform.machine() == 'arm64' else 'x86_64'
        for _, architecture, _ in TARGETS:
            if architecture != native_architecture and (native_architecture != 'arm64' or subprocess.run(
                    ['arch', '-x86_64', '/usr/bin/true'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0):
                continue
            result = selftest(binary, architecture, output)
            manifest['self_test'][architecture] = {'passed': True, 'checks': len(result['checks'])}
        if manifest['self_test'][native_architecture] == 'NOT_RUN':
            raise RuntimeError('The isolated checks did not run')
        manifest['window'] = window(binary, output)
        manifest['screens'] = preview(binary, output)
        run('ditto', '-c', '-k', '--keepParent', app, output / 'FamilyConnect-macos-unsigned.zip')
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    hashes = {str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(output.rglob('*')) if path.is_file()}
    (output / 'sha256.json').write_text(json.dumps(hashes, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--go', default=shutil.which('go'))
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--host-only', action='store_true')
    build(parser.parse_args())
