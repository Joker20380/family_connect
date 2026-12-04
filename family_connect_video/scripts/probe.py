import json
import pathlib
import time

import bpy
import gpu

root = pathlib.Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
preferences = bpy.context.preferences.addons['cycles'].preferences
devices = []
for backend in ('OPTIX', 'CUDA'):
    try:
        preferences.compute_device_type = backend
        preferences.get_devices()
        devices.extend([{'backend': backend, 'name': device.name, 'type': device.type} for device in preferences.devices])
    except Exception as error:
        devices.append({'backend': backend, 'error': str(error)})
scene.render.engine = 'CYCLES'
engines = [item.identifier for item in scene.render.bl_rna.properties['engine'].enum_items]
scene.render.engine = 'CYCLES' if 'BLENDER_EEVEE' not in engines else 'BLENDER_EEVEE'
scene.render.resolution_x = 160
scene.render.resolution_y = 160
scene.render.resolution_percentage = 100
bpy.ops.mesh.primitive_uv_sphere_add()
material = bpy.data.materials.new('Mint')
material.diffuse_color = (0.12, 0.6, 0.45, 1)
bpy.context.object.data.materials.append(material)
bpy.ops.object.camera_add(location=(4, -6, 3))
camera = bpy.context.object
from mathutils import Vector
camera.rotation_euler = (Vector((0, 0, 0)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = camera
bpy.ops.object.light_add(type='AREA', location=(1, -3, 5))
bpy.context.object.data.energy = 600
scene.render.filepath = str(root / 'build' / 'engine_probe.png')
started = time.perf_counter()
bpy.ops.render.render(write_still=True)
result = {'blender': bpy.app.version_string, 'engine': scene.render.engine,
          'renderer': gpu.platform.renderer_get(), 'vendor': gpu.platform.vendor_get(),
          'cycles_devices': devices, 'smoke_seconds': time.perf_counter() - started,
          'render_exists': pathlib.Path(scene.render.filepath).exists()}
(root / 'build' / 'environment.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print('ENVIRONMENT', json.dumps(result))
