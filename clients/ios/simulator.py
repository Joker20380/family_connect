"""Runs the application that was just built in simulators: its isolated checks, and pictures of its real pages."""
import argparse
import base64
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
import time

RUNTIME = 'com.apple.CoreSimulator.SimRuntime.iOS-18-5'
BUNDLE = 'org.familyconnect.mesh.lab'
# Which pages are drawn on which device: a usual phone draws all of them, the smallest one and a tablet
# those whose layout depends on the size. The name of a picture begins with the second word.
DEVICES = (('iPhone-16', '', 'all'),
           ('iPhone-SE-3rd-generation', 'se-', 'home,home-off,home-new,easy,easy-new,route,chats,settings,access,sheet-enter,home-large,home-lying,settings-lying'),
           ('iPad-A16', 'pad-', 'home,settings,sheet-mode'))
# The pictures that are also printed into the log, for a review where the artifact cannot be downloaded.
PRINTED = ('home', 'home-off', 'home-fail', 'easy', 'route', 'chats', 'settings', 'access', 'connection', 'help', 'invite', 'sheet-mode', 'home-large', 'home-lying', 'se-home', 'pad-home')
# A picture of an empty page of the smallest phone is far below this.
EMPTY_PICTURE = 12000


def run(*args):
    return subprocess.check_output(list(map(str, args)), text=True).strip()


@contextmanager
def simulator(kind, app):
    """A new device with the application on it, which is deleted afterwards."""
    device = run('xcrun', 'simctl', 'create', 'FC-MESH-isolated', 'com.apple.CoreSimulator.SimDeviceType.'+kind, RUNTIME)
    try:
        run('xcrun', 'simctl', 'boot', device)
        run('xcrun', 'simctl', 'bootstatus', device, '-b')
        run('xcrun', 'simctl', 'install', device, app)
        yield device
    finally:
        subprocess.run(['xcrun', 'simctl', 'shutdown', device], check=False)
        subprocess.run(['xcrun', 'simctl', 'delete', device], check=False)


def launch(device, receipt, seconds, *arguments):
    """Starts the application with these arguments and waits for the file it writes when it is done."""
    told = run('xcrun', 'simctl', 'launch', '--terminate-running-process', device, BUNDLE, *arguments)
    documents = Path(run('xcrun', 'simctl', 'get_app_container', device, BUNDLE, 'data')) / 'Documents'
    deadline = time.monotonic()+seconds
    while not (documents / receipt).exists() and time.monotonic() < deadline:
        time.sleep(1)
    if not (documents / receipt).exists():
        raise RuntimeError('Simulator produced no '+receipt)
    return told, documents, json.loads((documents / receipt).read_text())


def checks(device, output):
    told, _, result = launch(device, 'self-test.json', 90, '--self-test')
    (output / 'simulator-launch.txt').write_text(told+'\n')
    result.update(source_sha=run('git', 'rev-parse', 'HEAD'), runtime=RUNTIME, device='iPhone 16 simulator', architecture='arm64', simulator_runtime_signing='ad-hoc copy; unsigned artifacts preserved')
    (output / 'simulator-result.json').write_text(json.dumps(result, indent=2)+'\n')
    run('xcrun', 'simctl', 'io', device, 'screenshot', output / 'simulator.png')
    if result.get('passed') is not True or result.get('handles') != 0:
        raise RuntimeError('Isolated Swift/C/Go checks failed: '+json.dumps(result, ensure_ascii=False))
    print(json.dumps(result), flush=True)


def pages(device, prefix, names, folder):
    """The real pages over fixtures, as pictures in the size of this device."""
    # A fresh iPad of a busy machine has needed almost four minutes for its first page.
    _, documents, result = launch(device, 'preview.json', 600, '--preview', names)
    drawn = result.get('pictures', {})
    if result.get('passed') is not True or not drawn or names != 'all' and set(drawn) != set(names.split(',')):
        raise RuntimeError('The pages were not drawn: '+json.dumps(result, ensure_ascii=False))
    print('pages', prefix or 'phone', json.dumps(drawn), flush=True)
    for name, (_, _, size) in sorted(drawn.items()):
        if size < EMPTY_PICTURE:
            raise RuntimeError(f'A page was drawn empty: {prefix}{name}, {size} bytes')
        shutil.copy2(documents / (name+'.png'), folder / (prefix+name+'.png'))


def print_pictures(folder, names):
    for name in names:
        with tempfile.TemporaryDirectory(prefix='fc-ios-picture-') as directory:
            small = Path(directory) / 'picture.jpg'
            run('sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '80', folder / (name+'.png'), '--out', small)
            data = base64.b64encode(small.read_bytes()).decode()
        print('picture '+name)
        for at in range(0, len(data), 3000):
            print(data[at:at+3000])


def main(output):
    folder = output / 'screens'
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix='fc-ios-simulator-') as directory:
        app = Path(directory) / 'FamilyConnect.app'
        shutil.copytree(output / 'iphonesimulator/FamilyConnect.app', app)
        run('codesign', '--force', '--sign', '-', app / 'PlugIns/MeshPacketTunnel.appex')
        run('codesign', '--force', '--sign', '-', app)
        for index, (kind, prefix, names) in enumerate(DEVICES):
            with simulator(kind, app) as device:
                if index == 0:
                    checks(device, output)
                pages(device, prefix, names, folder)
    print_pictures(folder, PRINTED)
    hashes = {str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(output.rglob('*')) if path.is_file() and path.name != 'sha256.json'}
    (output / 'sha256.json').write_text(json.dumps(hashes, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    main(parser.parse_args().out.resolve())
