"""Prepare a private beta126-derived Java diagnostic build; never publish or sign."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile

BASE = 'ba3e93703d407c945350c1187e3738d25a3c9eab'
SOURCE_SHA = '3bcf9a6ff44e8d65b80cf8f3c6436c873040bbebaec4cbfe016d78b4079d764e'
APK_SHA = '4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134'
JAVA = 'clients/android/app/src/main/java/com/familyconnect/app/'
OVERLAY = [JAVA + name + '.java' for name in (
    'AwgDiagnosticSample', 'AwgNetworkObservation', 'DiagnosticRing', 'Diagnostics',
    'DiagnosticRecordBudget', 'ConnectionService', 'TunnelEngine')]
OVERLAY += ['clients/android/app/src/main/res/' + locale + '/strings.xml'
            for locale in ('values', 'values-ru')]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(repo, source, apk, generated, output):
    if sha(source) != SOURCE_SHA or sha(apk) != APK_SHA:
        raise ValueError('Published beta126 input mismatch')
    if output.exists():
        raise ValueError('Immutable capsule already exists')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', *OVERLAY], cwd=repo, check=True)
    output.mkdir(mode=0o700, parents=True)
    root = output / 'source'
    root.mkdir()
    with tarfile.open(source) as archive:
        for item in archive:
            parts = Path(item.name).parts
            if not parts or parts[0] != 'family-connect-ba3e9370' or '..' in parts:
                raise ValueError('Archive path')
            if len(parts) == 1:
                continue
            target = root.joinpath(*parts[1:])
            if item.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif item.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(item).read())
                target.chmod(item.mode & 0o777)
            else:
                raise ValueError('Archive nonregular input')
    changes = []
    for relative in OVERLAY:
        target = root / relative
        before = sha(target) if target.exists() else None
        if before is not None:
            accepted = subprocess.check_output(['git', 'show', BASE + ':' + relative], cwd=repo)
            if hashlib.sha256(accepted).hexdigest() != before:
                raise ValueError('Published source preimage mismatch: ' + relative)
        target.write_bytes((repo / relative).read_bytes())
        changes.append(dict(path=relative, before=before, after=sha(target)))
    android = root / 'clients/android'
    shutil.copytree(generated / 'java', android / 'awg-generated/java')
    with zipfile.ZipFile(apk) as archive:
        for name in archive.namelist():
            if name.startswith('lib/arm64-v8a/') and not name.endswith('/'):
                filename = Path(name).name
                directory = 'awg-generated' if filename == 'libfc-awg.so' else 'restricted-generated' if filename == 'libfc_restricted.so' else 'audio-generated' if filename in ('libexit_audio.so', 'libcodec2.so') else None
                if directory is not None:
                    target = android / directory / 'jniLibs/arm64-v8a' / filename
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(name))
        for name, directory in [('awg-build.json', 'awg-generated'), ('restricted-build.json', 'restricted-generated')]:
            target = android / directory / 'assets' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read('assets/' + name))
    metadata = json.loads((android / 'awg-generated/assets/awg-build.json').read_text())
    if metadata['interface_patch_sha256'] != sha(root / 'pilot/android-awg/awg31-interface.patch'):
        raise ValueError('AWG Java patch provenance')
    generated_config = android / 'awg-generated/java/org/amnezia/awg/config/Interface.java'
    if not generated_config.is_file():
        raise ValueError('AWG generated Java missing')
    package_spec = importlib.util.spec_from_file_location('frozen_restricted_package', root / 'pilot/android-restricted/package_ci.py')
    package = importlib.util.module_from_spec(package_spec)
    package_spec.loader.exec_module(package)
    restricted = android / 'restricted-generated'
    native_revision = json.loads((restricted / 'assets/restricted-build.json').read_text())['source_revision']
    package.verify_generated(restricted / 'jniLibs/arm64-v8a/libfc_restricted.so',
                             restricted / 'assets/restricted-build.json', native_revision)
    package.verify_native_source(native_revision, BASE, root=repo)
    build = android / 'app/build.gradle'
    text = build.read_text()
    text = text.replace("versionCode 126", "versionCode 128").replace("versionName '0.1.18-beta126'", "versionName '0.1.18-beta128'")
    start = text.index("def verifyFriendsRestrictedInputs =")
    end = text.index("tasks.configureEach", start)
    text = text[:start] + """def verifyFriendsRestrictedInputs = tasks.register('verifyFriendsRestrictedInputs', Exec) {
    commandLine 'python3', rootProject.file('../../diagnostic-capsule-check.py').absolutePath,
        providers.gradleProperty('fcDiagnosticManifestSha').get()
}
""" + text[end:]
    build.write_text(text)
    changes.append(dict(path='clients/android/app/build.gradle', scope='private build identity and exact capsule input gate', after=sha(build)))
    check = root / 'diagnostic-capsule-check.py'
    check.write_text('''import hashlib, json, sys
from pathlib import Path
root = Path(__file__).resolve().parent
raw = (root.parent / "capsule.json").read_bytes()
if len(sys.argv) != 2 or hashlib.sha256(raw).hexdigest() != sys.argv[1]:
    raise SystemExit("Capsule manifest mismatch")
manifest = json.loads(raw)
for entry in manifest["files"]:
    path = root / entry["path"]
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise SystemExit("Capsule input mismatch: " + entry["path"])
print("Exact diagnostic capsule inputs verified")
''')
    manifest = dict(schema=1, baseline=BASE, source_checkpoint=head, preparer_sha256=sha(Path(__file__)), baseline_archive_sha256=SOURCE_SHA,
                    baseline_apk_sha256=APK_SHA, package='com.familyconnect.app.friends', version_code=128,
                    version='0.1.18-beta128', private_diagnostic_only=True, changes=changes,
                    files=[dict(path=str(path.relative_to(root)), sha256=sha(path))
                           for path in sorted(root.rglob('*')) if path.is_file() and '__pycache__' not in path.parts])
    (output / 'capsule.json').write_text(json.dumps(manifest, indent=2) + '\n')
    patch = subprocess.run(['git', 'diff', '--no-index', '/dev/null', check], capture_output=True).stdout
    (output / 'build-gate.patch').write_bytes(patch)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repo', 'source', 'apk', 'generated', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    result = prepare(**vars(args))
    print(json.dumps({key: result[key] for key in ('baseline', 'source_checkpoint', 'version', 'private_diagnostic_only')}))
