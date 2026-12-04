import json
import pathlib

import bpy

root = pathlib.Path(__file__).resolve().parents[1]
config = json.loads((root / 'config/episode.json').read_text())
scene = bpy.context.scene
profile = config['profiles'][scene['profile']]
assert scene.frame_end == round(config['duration'] * profile['fps'])
assert scene.render.resolution_x == profile['width']
assert scene.render.resolution_y == profile['height']
assert scene.render.fps == profile['fps']
assert scene.render.pixel_aspect_x == scene.render.pixel_aspect_y == 1
assert scene.render.engine == config['render']['engine']
assert len(scene.timeline_markers) == len(config['shots']) + 1
fonts = [font for font in bpy.data.fonts if font.filepath != '<builtin>']
assert fonts and all(font.packed_file for font in fonts)
assert all(font.filepath.startswith('//') for font in fonts)
assert not bpy.data.libraries
assert not [image for image in bpy.data.images if image.source == 'FILE' and not image.packed_file]
scene.frame_set(1 + round(6.5 * scene.render.fps))
scene.camera = bpy.data.objects['FantasyCamera']
scene.render.filepath = str(root / 'build/rebuild_check.png')
bpy.ops.render.render(write_still=True)
report = {'scene': pathlib.Path(bpy.data.filepath).name, 'frame_count': scene.frame_end,
          'objects': len(scene.objects), 'packed_fonts': [font.name for font in fonts],
          'external_dependencies': 0, 'checks': 'PASS'}
(root / 'build/scene_check.json').write_text(json.dumps(report, indent=2))
print('SCENE_CHECK', json.dumps(report))
