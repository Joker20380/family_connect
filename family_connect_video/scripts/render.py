import argparse
import json
import pathlib
import sys
import time

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[1]
config = json.loads((ROOT / 'config/episode.json').read_text())
parser = argparse.ArgumentParser()
parser.add_argument('--mode', choices=['keys', 'animation'], default='keys')
parser.add_argument('--resume', action='store_true')
arguments = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
scene = bpy.context.scene
for marker in scene.timeline_markers:
    marker.camera = None
fps = scene.render.fps
profile = scene['profile']
records = []
if arguments.mode == 'keys':
    samples = [('A', seconds) for seconds in config['keyframes'] if seconds < config['shots'][5]['start']]
    samples.append(('B', config['keyframes'][0]))
else:
    samples = [('A', frame / fps) for frame in range(round(config['shots'][5]['start'] * fps))]
    samples.extend(('B', frame / fps) for frame in range(round(config['shots'][0]['end'] * fps)))
for variant, seconds in samples:
    frame = 1 + round(seconds * fps)
    destination = ROOT / 'build' / profile / ('keys' if arguments.mode == 'keys' else variant) / f'{variant}_{frame:04d}.png'
    if arguments.resume and destination.exists():
        continue
    destination.parent.mkdir(parents=True, exist_ok=True)
    scene.frame_set(frame)
    shot = next(shot for shot in config['shots'] if shot['start'] <= seconds < shot['end'])
    scene.camera = bpy.data.objects[shot['camera_' + variant.lower()]]
    if variant == 'A' and 'reaction_at' in shot and seconds >= shot['reaction_at']:
        scene.camera = bpy.data.objects[shot['reaction_camera']]
    scene.render.filepath = str(destination)
    started = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = time.perf_counter() - started
    records.append({'variant': variant, 'seconds': seconds, 'frame': frame, 'render_seconds': round(elapsed, 3), 'path': str(destination.relative_to(ROOT))})
    print('FRAME_COMPLETE', json.dumps(records[-1]), flush=True)
report = ROOT / 'build' / profile / f'{arguments.mode}_timings.json'
report.write_text(json.dumps(records, indent=2), encoding='utf-8')
print('RENDER_COMPLETE', len(records), 'total_seconds', sum(record['render_seconds'] for record in records))
