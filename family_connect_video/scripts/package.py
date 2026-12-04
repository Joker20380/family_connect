import argparse
import hashlib
import json
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--profile', choices=['draft', 'final'], default='draft')
options = parser.parse_args()
profile = options.profile
config = json.loads((ROOT / 'config/episode.json').read_text())
scene_name = 'family_connect_v001' + ('' if profile == 'draft' else '_final') + '.blend'
artifacts = [ROOT / 'output' / filename for filename in (
    scene_name, f'family_connect_A_{profile}.mp4', f'family_connect_B_{profile}.mp4',
    'contact_sheet.jpg', 'opening_B.png', 'key_fantasy.png', 'key_reaction.png', 'key_end.png',
    'validation.json')]
artifacts.extend(sorted((ROOT / 'output/subtitles').glob('*')))
artifacts.append(ROOT / config['audio']['effects'])
for path in [config['audio']['mother'], config['audio']['son'], config['recording']['path']]:
    if path:
        artifacts.append(ROOT / path)
assert all(path.is_file() for path in artifacts)
manifest = {'episode': 'you-are-a-programmer-v001', 'profile': profile,
            'distribution': 'local draft; not published', 'artifacts': []}
for path in artifacts:
    manifest['artifacts'].append({'path': str(path.relative_to(ROOT)), 'bytes': path.stat().st_size,
                                  'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
manifest_path = ROOT / ('delivery-manifest.json' if profile == 'draft' else 'delivery-manifest-final.json')
manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
sources = [ROOT / filename for filename in ('README.md', 'ASSETS.md', 'requirements.txt', '.gitignore')]
for directory in ('scripts', 'config', 'docs', 'assets/fonts'):
    sources.extend(path for path in (ROOT / directory).rglob('*') if path.is_file() and '__pycache__' not in path.parts)
sources.extend([ROOT / 'assets/brand-source.xml', ROOT / 'assets/audio/README.md', ROOT / 'assets/recordings/.gitkeep', manifest_path])
archive = ROOT / 'output' / ('family_connect_video_v001.zip' if profile == 'draft' else 'family_connect_video_v001_final.zip')
with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
    for path in sorted(set(sources + artifacts)):
        package.write(path, pathlib.Path('family_connect_video') / path.relative_to(ROOT))
with zipfile.ZipFile(archive) as package:
    assert package.testzip() is None
print('PACKAGE_PASS', archive, archive.stat().st_size, 'bytes;', len(sources + artifacts), 'files')
