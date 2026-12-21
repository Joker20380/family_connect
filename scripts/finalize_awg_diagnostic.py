"""Keep beta126 non-Java payloads byte-identical in a private diagnostic APK."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from scripts.prepare_awg_diagnostic_capsule import APK_SHA


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def retained(name):
    return name.startswith(('lib/', 'assets/'))


def finalize(baseline, compiled, compiled_sha256, output, zipalign):
    if digest(baseline.read_bytes()) != APK_SHA or digest(compiled.read_bytes()) != compiled_sha256:
        raise ValueError('APK input hash mismatch')
    unaligned = output.with_suffix('.unaligned.apk')
    if output.exists() or unaligned.exists():
        raise ValueError('Immutable output exists')
    with zipfile.ZipFile(baseline) as old, zipfile.ZipFile(compiled) as new:
        for archive in (old, new):
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError('Duplicate APK entry')
        with zipfile.ZipFile(unaligned, 'x') as result:
            for entry in new.infolist():
                if not retained(entry.filename):
                    result.writestr(copy.copy(entry), new.read(entry))
            for entry in old.infolist():
                if retained(entry.filename):
                    result.writestr(copy.copy(entry), old.read(entry))
        subprocess.run([str(zipalign), '-P', '16', '4', str(unaligned), str(output)], check=True)
        subprocess.run([str(zipalign), '-c', '-P', '16', '4', str(output)], check=True)
        with zipfile.ZipFile(output) as final:
            expected = {name: digest(old.read(name)) for name in old.namelist() if retained(name)}
            actual = {name: digest(final.read(name)) for name in final.namelist() if retained(name)}
            if actual != expected:
                raise ValueError('Non-Java payload changed')
            for name in new.namelist():
                if not retained(name) and final.read(name) != new.read(name):
                    raise ValueError('Compiled payload changed')
            result = dict(schema=1, baseline_apk_sha256=APK_SHA, compiled_apk_sha256=compiled_sha256,
                          apk_sha256=digest(output.read_bytes()), bytes=output.stat().st_size,
                          preserved_entries=expected, unsigned=True, private_diagnostic_only=True)
            output.with_suffix('.payload.json').write_text(json.dumps(result, indent=2) + '\n')
            return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('baseline', 'compiled', 'output', 'zipalign'):
        parser.add_argument('--' + field, type=Path, required=True)
    parser.add_argument('--compiled-sha256', required=True)
    args = parser.parse_args()
    receipt = finalize(**vars(args))
    print(json.dumps({key: receipt[key] for key in ('apk_sha256', 'bytes', 'unsigned')}))
