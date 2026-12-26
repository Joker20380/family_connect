"""Temporary: compiles the applications for iPhone and Mac without the Go library and draws the pages in the simulator."""
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from project import generate, swift_sources

IOS = Path(__file__).resolve().parent
ROOT = IOS.parents[1]
STUB = r'''
#include <stdint.h>
#include <string.h>
uint64_t fc_ios_start(void *c, int32_t s, int32_t m) { return 0; }
int32_t fc_ios_state(uint64_t h) { return -1; }
int32_t fc_ios_write(uint64_t h, void *d, int32_t s, int32_t f) { return -1; }
int32_t fc_ios_read(uint64_t h, void *o, int32_t c, int32_t *f, int32_t w) { return -1; }
void fc_ios_cancel(uint64_t h) {}
int32_t fc_ios_stop(uint64_t h) { return 0; }
int32_t fc_ios_commit_start(uint64_t h) { return 0; }
int32_t fc_ios_handles(void) { return 0; }
int32_t fc_ios_info(uint64_t h, void *o, int32_t c) { return 0; }
int32_t fc_ios_take_cache(uint64_t h, void *o, int32_t c) { return 0; }
int32_t fc_ios_take_meetings(uint64_t h, void *o, int32_t c) { return 0; }
void fc_ios_control_cancel(void) {}
int32_t fc_ios_control(void *r, int32_t s, void *o, int32_t c) {
  static const char a[] = "{\"ok\":true,\"identity\":\"IDENTITY\",\"device\":\"7c04e1d9a3b84f62b0c9d2475e1f8a36\",\"code\":\"FC1-7C04E1D9A3B84F62B0C9D2475E1F8A367C04E1D9A3B84F62B0C9D2475E1F8A36\"}";
  if (c < (int32_t)sizeof a) return -3;
  memcpy(o, a, sizeof a - 1); return sizeof a - 1;
}
'''.replace('IDENTITY', base64.b64encode(bytes(range(1, 97))).decode())


def run(*args, **more):
    return subprocess.run(list(map(str, args)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **more)


def show(title, text, limit=20000):
    print('== '+title, flush=True)
    print(text[:limit].replace(str(ROOT)+'/', ''), flush=True)


def typecheck():
    fine = {}
    for name, sdk, target, platform in (('iPhone', 'iphonesimulator', 'arm64-apple-ios16.0-simulator', 'ios'), ('Mac', 'macosx', 'arm64-apple-macos13.0', 'macos')):
        shared, application, extension = swift_sources(IOS, platform)
        start = time.time()
        done = run('xcrun', '--sdk', sdk, 'swiftc', '-typecheck', '-swift-version', '5', '-parse-as-library', '-target', target, '-module-name', 'FamilyConnect',
                   '-import-objc-header', IOS / 'Shared/Bridge.h', '-Xfrontend', '-warn-long-expression-type-checking=1500', *shared, *application)
        fine[name] = done.returncode == 0
        show(f'{name} typecheck {done.returncode} in {time.time()-start:.0f} s', done.stdout)
    return fine


CHECKS = r'''
import Foundation
@main struct Checks {
    static func main() {
        DispatchQueue.global().async {
            Words.russian = true
            let all: [(String, () throws -> Void)] = [("model", ProductTests.model), ("words", LookTests.words), ("wheel", LookTests.wheel), ("sections", LookTests.sections), ("sizes", LookTests.sizes), ("maps", LookTests.maps), ("load", LookTests.load)]
            for (name, test) in all { do { try test(); print("check", name, "ok") } catch { print("check", name, "FAILED", error) } }
            exit(0)
        }
        dispatchMain()
    }
}
'''
ADDRESS = r'''
import Foundation
let done = DispatchSemaphore(value: 0)
for address in ["https://1.1.1.1/", "https://1.1.1.1:443/dns-query"] {
    URLSession(configuration: .ephemeral).dataTask(with: URL(string: address)!) { _, answer, error in
        print("address", address, (answer as? HTTPURLResponse)?.statusCode ?? 0, error.map { ($0 as NSError).code } ?? 0); done.signal()
    }.resume()
    _ = done.wait(timeout: .now() + 20)
}
'''


def checks(work):
    """The checks that need no Go library, as a program for this Mac."""
    folder = work / 'checks'
    folder.mkdir()
    (folder / 'Checks.swift').write_text(CHECKS)
    for name in ('coast.bin', 'land-dots.bin'):
        shutil.copy2(ROOT / 'clients/assets/maps' / name, folder / name)
    shared, application, _ = swift_sources(IOS, 'macos')
    print(run('xcrun', '--sdk', 'macosx', 'clang', '-target', 'arm64-apple-macos13.0', '-c', work / 'stub.c', '-o', folder / 'stub.o').stdout)
    start = time.time()
    done = run('xcrun', '--sdk', 'macosx', 'swiftc', '-swift-version', '5', '-parse-as-library', '-target', 'arm64-apple-macos13.0', '-module-name', 'FamilyConnect',
               '-import-objc-header', IOS / 'Shared/Bridge.h', '-o', folder / 'checks', *shared, *application[1:], folder / 'Checks.swift', folder / 'stub.o')
    show(f'checks built {done.returncode} in {time.time()-start:.0f} s', done.stdout[-6000:])
    if done.returncode == 0:
        try:
            show('checks', run(folder / 'checks', timeout=120).stdout)
        except subprocess.TimeoutExpired as error:
            show('checks did not end', str(error.stdout))


def simulator(app, kind, names, folder):
    runtime = 'com.apple.CoreSimulator.SimRuntime.iOS-18-5'
    device = run('xcrun', 'simctl', 'create', 'FC-look', 'com.apple.CoreSimulator.SimDeviceType.'+kind, runtime).stdout.strip()
    try:
        start = time.time()
        print(run('xcrun', 'simctl', 'boot', device).stdout, run('xcrun', 'simctl', 'bootstatus', device, '-b').returncode, f'boot {time.time()-start:.0f} s', flush=True)
        print(run('xcrun', 'simctl', 'install', device, app).stdout, flush=True)
        print(run('xcrun', 'simctl', 'launch', device, 'org.familyconnect.mesh.lab', '--preview', names).stdout, flush=True)
        documents = Path(run('xcrun', 'simctl', 'get_app_container', device, 'org.familyconnect.mesh.lab', 'data').stdout.strip()) / 'Documents'
        deadline = time.monotonic()+240
        while not (documents / 'preview.json').exists() and time.monotonic() < deadline:
            time.sleep(1)
        if kind == 'iPhone-16':
            # Whether the system lets an application read an https address that is a number: a public one, not a server of the product.
            probe = Path(tempfile.mkdtemp())
            (probe / 'main.swift').write_text(ADDRESS)
            print(run('xcrun', '--sdk', 'iphonesimulator', 'swiftc', '-target', 'arm64-apple-ios17.0-simulator', probe / 'main.swift', '-o', probe / 'probe').stdout[-2000:])
            print(run('xcrun', 'simctl', 'spawn', device, probe / 'probe').stdout[-2000:], flush=True)
        print('receipt', (documents / 'preview.json').read_text() if (documents / 'preview.json').exists() else 'NONE', f'{time.time()-start:.0f} s', flush=True)
        if not (documents / 'preview.json').exists():
            print(run('xcrun', 'simctl', 'spawn', device, 'log', 'show', '--last', '4m', '--predicate', 'process == "FamilyConnect"', '--style', 'compact').stdout[-9000:], flush=True)
            for path in sorted(Path.home().glob('Library/Logs/DiagnosticReports/FamilyConnect*'))[-1:]:
                print(path.read_text()[:9000], flush=True)
        folder.mkdir(parents=True)
        for path in sorted(documents.glob('*.png')):
            run('sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '88', path, '--out', folder / (path.stem+'.jpg'))
    finally:
        run('xcrun', 'simctl', 'shutdown', device)
        run('xcrun', 'simctl', 'delete', device)


def old(work):
    """The screens of the earlier application, for the pictures «before»."""
    import importlib.util
    tree = work / 'old'
    print(run('git', 'fetch', '--depth=1', 'origin', 'fd51b804e4e5b8552ce17a37073260a97e109b48', cwd=ROOT).stdout[-300:])
    print(run('git', 'worktree', 'add', '--detach', tree, 'fd51b804e4e5b8552ce17a37073260a97e109b48', cwd=ROOT).stdout[-300:])
    entry = tree / 'clients/ios/App/FamilyConnectApp.swift'
    text = entry.read_text()
    assert text.count('            } else {\n                RootView(model: model)') == 1
    entry.write_text(text.replace('            } else {\n                RootView(model: model)', '            } else if let name = OldGallery.name {\n                OldGallery(name: name)\n            } else {\n                RootView(model: model)')
                     + (IOS / 'old-gallery.txt').read_text())
    spec = importlib.util.spec_from_file_location('old_project', tree / 'clients/ios/project.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (work / 'oldproject').mkdir()
    project = module.generate(tree / 'clients/ios', work / 'oldproject', work / 'native', work / 'notices')
    done = run('xcodebuild', '-project', project, '-target', 'FamilyConnect', '-configuration', 'Release', '-sdk', 'iphonesimulator', '-arch', 'arm64',
               'CODE_SIGNING_ALLOWED=NO', 'SYMROOT='+str(work / 'oldproducts'), 'build')
    show(f'old xcodebuild {done.returncode}', done.stdout[-5000:] if done.returncode else '')
    if done.returncode:
        return
    app = work / 'oldproducts/Release-iphonesimulator/FamilyConnect.app'
    for part in (app / 'PlugIns/MeshPacketTunnel.appex', app):
        run('codesign', '--force', '--sign', '-', part)
    device = run('xcrun', 'simctl', 'create', 'FC-old', 'com.apple.CoreSimulator.SimDeviceType.iPhone-16', 'com.apple.CoreSimulator.SimRuntime.iOS-18-5').stdout.strip()
    try:
        run('xcrun', 'simctl', 'boot', device); run('xcrun', 'simctl', 'bootstatus', device, '-b')
        run('xcrun', 'simctl', 'status_bar', device, 'override', '--time', '9:41', '--batteryState', 'charged', '--batteryLevel', '100')
        run('xcrun', 'simctl', 'install', device, app)
        for name in ('new', 'off', 'on', 'fail'):
            run('xcrun', 'simctl', 'launch', '--terminate-running-process', device, 'org.familyconnect.mesh.lab', '--old', name, '-AppleLanguages', '(ru)')
            time.sleep(4)
            picture = work / f'old-{name}.png'
            run('xcrun', 'simctl', 'io', device, 'screenshot', picture)
            run('sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '85', picture, '--out', work / f'old-{name}.jpg')
            print('picture old-'+name)
            data = base64.b64encode((work / f'old-{name}.jpg').read_bytes()).decode()
            for at in range(0, len(data), 3000):
                print(data[at:at+3000])
    finally:
        run('xcrun', 'simctl', 'shutdown', device)
        run('xcrun', 'simctl', 'delete', device)


def show_pictures(folder, prefix=''):
    for path in sorted(folder.glob('*.png')):
        small = folder / (path.stem+'.jpg')
        run('sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '88', path, '--out', small)
        print('picture '+prefix+path.stem, flush=True)
        data = base64.b64encode(small.read_bytes()).decode()
        for at in range(0, len(data), 3000):
            print(data[at:at+3000])


def mac(work):
    """The application for Mac with its new window: the check of the window, and its pages."""
    (work / 'macproject').mkdir(); (work / 'macnative').mkdir()
    print(run('xcrun', '--sdk', 'macosx', 'clang', '-target', 'arm64-apple-macos13.0', '-c', work / 'stub.c', '-o', work / 'macstub.o').stdout)
    print(run('xcrun', 'libtool', '-static', '-o', work / 'macnative/libFamilyMesh.a', work / 'macstub.o').stdout)
    project = generate(IOS, work / 'macproject', work / 'macnative', work / 'notices', platform='macos')
    start = time.time()
    done = run('xcodebuild', '-project', project, '-target', 'FamilyConnect', '-configuration', 'Release', '-sdk', 'macosx', 'ARCHS=arm64',
               'CODE_SIGNING_ALLOWED=NO', 'SYMROOT='+str(work / 'macproducts'), 'build')
    text = done.stdout if done.returncode else '\n'.join(line for line in done.stdout.splitlines() if 'warning:' in line or 'error:' in line)
    show(f'mac xcodebuild {done.returncode} in {time.time()-start:.0f} s', text[-14000:])
    if done.returncode:
        return
    app = work / 'macproducts/Release/FamilyConnect.app'
    for part in (app / 'Contents/PlugIns/MeshPacketTunnel.appex', app):
        print(run('codesign', '--force', '--sign', '-', part).stdout, flush=True)
    binary = app / 'Contents/MacOS/FamilyConnect'
    for name, words, limit in (('window', ('--window-test', work / 'window.json'), 90), ('preview', ('--preview', work / 'macpictures'), 240)):
        start = time.time()
        try:
            show('mac '+name, run(binary, *words, timeout=limit).stdout[-9000:])
        except subprocess.TimeoutExpired as error:
            show('mac '+name+' did not end', (error.stdout or b'').decode(errors='replace')[-9000:] if isinstance(error.stdout, bytes) else str(error.stdout)[-9000:])
        print('mac', name, f'{time.time()-start:.0f} s', flush=True)
    print('receipt', (work / 'window.json').read_text() if (work / 'window.json').exists() else 'NONE', flush=True)
    print(run('system_profiler', 'SPDisplaysDataType').stdout, flush=True)
    if (work / 'macpictures').exists():
        show_pictures(work / 'macpictures', 'mac-')


def macold(work):
    """The three screens of the earlier application for Mac, for the pictures «before»."""
    import importlib.util
    tree = work / 'old'
    print(run('git', 'fetch', '--depth=1', 'origin', 'fd51b804e4e5b8552ce17a37073260a97e109b48', cwd=ROOT).stdout[-300:])
    print(run('git', 'worktree', 'add', '--detach', tree, 'fd51b804e4e5b8552ce17a37073260a97e109b48', cwd=ROOT).stdout[-300:])
    spec = importlib.util.spec_from_file_location('old_project', tree / 'clients/ios/project.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ('oldproject', 'macnative'):
        (work / name).mkdir()
    print(run('xcrun', '--sdk', 'macosx', 'clang', '-target', 'arm64-apple-macos13.0', '-c', work / 'stub.c', '-o', work / 'macstub.o').stdout)
    print(run('xcrun', 'libtool', '-static', '-o', work / 'macnative/libFamilyMesh.a', work / 'macstub.o').stdout)
    project = module.generate(tree / 'clients/ios', work / 'oldproject', work / 'macnative', work / 'notices', platform='macos')
    done = run('xcodebuild', '-project', project, '-target', 'FamilyConnect', '-configuration', 'Release', '-sdk', 'macosx', 'ARCHS=arm64',
               'CODE_SIGNING_ALLOWED=NO', 'SYMROOT='+str(work / 'oldproducts'), 'build')
    show(f'old mac xcodebuild {done.returncode}', done.stdout[-5000:] if done.returncode else '')
    if done.returncode:
        return
    app = work / 'oldproducts/Release/FamilyConnect.app'
    for part in (app / 'Contents/PlugIns/MeshPacketTunnel.appex', app):
        run('codesign', '--force', '--sign', '-', part)
    show('old mac preview', run(app / 'Contents/MacOS/FamilyConnect', '--preview', work / 'oldpictures', timeout=120).stdout[-3000:])
    show_pictures(work / 'oldpictures', 'macold-')


def main(what):
    print(run('xcodebuild', '-version').stdout, flush=True)
    draft = IOS.parent / 'macos/draft/FamilyConnectMac.swift'
    if draft.exists():
        shutil.copy2(draft, IOS.parent / 'macos/App/FamilyConnectMac.swift')
    fine = typecheck() if what not in ('old', 'macold', 'few') else {'iPhone': True, 'Mac': True}
    if what == 'types' or not fine['Mac' if what in ('mac', 'macs') else 'iPhone']:
        return
    with tempfile.TemporaryDirectory(prefix='fc-quick-') as directory:
        work = Path(directory)
        (work / 'stub.c').write_text(STUB)
        (work / 'native').mkdir(); (work / 'notices').mkdir(); (work / 'project').mkdir()
        (work / 'notices/README').write_text('empty\n')
        if what in ('mac', 'macold', 'macs', 'few'):
            for one, act in (('mac', mac), ('macold', macold)):
                if what in (one, 'macs') or what == 'few' and one == 'mac':
                    (work / one).mkdir()
                    shutil.copy2(work / 'stub.c', work / one / 'stub.c'); shutil.copytree(work / 'notices', work / one / 'notices')
                    act(work / one)
            if what != 'few':
                return
        if what not in ('old', 'few'):
            checks(work)
        if what == 'checks':
            return
        sdk = run('xcrun', '--sdk', 'iphonesimulator', '--show-sdk-path').stdout.strip()
        print(run('xcrun', 'clang', '-target', 'arm64-apple-ios16.0-simulator', '-isysroot', sdk, '-c', work / 'stub.c', '-o', work / 'stub.o').stdout)
        print(run('xcrun', 'libtool', '-static', '-o', work / 'native/libFamilyMesh.a', work / 'stub.o').stdout)
        if what == 'old':
            old(work)
            return
        project = generate(IOS, work / 'project', work / 'native', work / 'notices')
        start = time.time()
        done = run('xcodebuild', '-project', project, '-target', 'FamilyConnect', '-configuration', 'Release', '-sdk', 'iphonesimulator', '-arch', 'arm64',
                   'CODE_SIGNING_ALLOWED=NO', 'SYMROOT='+str(work / 'products'), 'build')
        text = done.stdout if done.returncode else '\n'.join(line for line in done.stdout.splitlines() if 'warning:' in line or 'error:' in line)
        show(f'xcodebuild {done.returncode} in {time.time()-start:.0f} s', text[-14000:])
        if done.returncode:
            return
        app = work / 'products/Release-iphonesimulator/FamilyConnect.app'
        print(run('find', '.', '-not', '-path', './notices/*', cwd=app).stdout, flush=True)
        print(run('plutil', '-p', app / 'Info.plist').stdout, flush=True)
        for part in (app / 'PlugIns/MeshPacketTunnel.appex', app):
            print(run('codesign', '--force', '--sign', '-', part).stdout, flush=True)
        pictures = work / 'pictures'
        for kind, prefix, names in (('iPhone-16', '', 'all'), ('iPhone-SE-3rd-generation', 'se-', 'home,home-off,home-new,easy,easy-new,route,chats,settings,access,sheet-enter,home-large,home-lying,settings-lying'),
                                    ('iPad-A16', 'pad-', 'home,settings,sheet-mode')):
            if what == 'few' and not prefix:
                names = 'home,home-off,home-fail,home-new,home-offline,home-lying,easy,easy-lying,easy-mode-lying,sheet-enter,sheet-mode,route,settings,connection,invite'
            elif what not in ('all', 'phone', kind):
                continue
            simulator(app, kind, names, pictures / (prefix or 'phone'))
            for path in sorted((pictures / (prefix or 'phone')).glob('*.jpg')):
                print('picture '+prefix+path.stem, flush=True)
                data = base64.b64encode(path.read_bytes()).decode()
                for at in range(0, len(data), 3000):
                    print(data[at:at+3000])
        sys.stdout.flush()


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'all')
