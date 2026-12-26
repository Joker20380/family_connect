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


def main(what):
    print(run('xcodebuild', '-version').stdout, flush=True)
    fine = typecheck()
    if not fine['iPhone'] or what == 'types':
        return
    with tempfile.TemporaryDirectory(prefix='fc-quick-') as directory:
        work = Path(directory)
        (work / 'stub.c').write_text(STUB)
        (work / 'native').mkdir(); (work / 'notices').mkdir(); (work / 'project').mkdir()
        (work / 'notices/README').write_text('empty\n')
        sdk = run('xcrun', '--sdk', 'iphonesimulator', '--show-sdk-path').stdout.strip()
        print(run('xcrun', 'clang', '-target', 'arm64-apple-ios16.0-simulator', '-isysroot', sdk, '-c', work / 'stub.c', '-o', work / 'stub.o').stdout)
        print(run('xcrun', 'libtool', '-static', '-o', work / 'native/libFamilyMesh.a', work / 'stub.o').stdout)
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
            if what not in ('all', kind):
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
