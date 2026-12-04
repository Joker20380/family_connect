import argparse
import json
import math
import pathlib
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'config/episode.json').read_text())
POSES = json.loads((ROOT / 'config/poses.json').read_text())
MOTION = CONFIG['motion']
arguments = argparse.ArgumentParser()
arguments.add_argument('--profile', choices=CONFIG['profiles'], default='draft')
arguments.add_argument('--output', default='output/family_connect_v001.blend')
options = arguments.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
PROFILE = CONFIG['profiles'][options.profile]
FPS = PROFILE['fps']
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = CONFIG['render']['engine']
scene.render.resolution_x = PROFILE['width']
scene.render.resolution_y = PROFILE['height']
scene.render.resolution_percentage = 100
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = round(CONFIG['duration'] * FPS)
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.filepath = f'//../build/{options.profile}/A/A_'
scene.render.film_transparent = False
scene.render.threads_mode = 'FIXED'
scene.render.threads = CONFIG['render']['threads']
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = PROFILE['samples']
scene.world = bpy.data.worlds.new('Warm ambient')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.25, 0.32, 0.30, 1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.3
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.render.fps_base = 1
FONT = bpy.data.fonts.load(str(ROOT / CONFIG['fonts']['bold']))
MATERIALS = {}


def rgb(hex_value):
    values = [int(hex_value[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    return tuple(value / 12.92 if value < 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in values)


def material(name, color, roughness=0.65, emission=0):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*rgb(color), 1)
    result.use_nodes = True
    shader = result.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = result.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Specular IOR Level'].default_value = 0.25
    if emission:
        shader.inputs['Emission Color'].default_value = result.diffuse_color
        shader.inputs['Emission Strength'].default_value = emission
    MATERIALS[name] = result
    return result


for name, color in CONFIG['colors'].items():
    material(name, color, {'eye': 0.4, 'iris': 0.4, 'pupil': 0.35}.get(name, 0.65), 0.25 if name == 'screen' else 0)
material('glow', CONFIG['colors']['mint'], 0.5, 1.5)


def empty(name, location=(0, 0, 0), parent=None):
    result = bpy.data.objects.new(name, None)
    scene.collection.objects.link(result)
    result.location = location
    result.parent = parent
    return result


def finish(result, name, location, mat, parent):
    result.name = name
    result.location = location
    result.parent = parent
    result.data.materials.append(MATERIALS[mat])
    return result


def ellipsoid(name, location, scale, mat, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20)
    result = finish(bpy.context.object, name, location, mat, parent)
    result.scale = scale
    for polygon in result.data.polygons:
        polygon.use_smooth = True
    return result


def box(name, location, size, mat, parent=None, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add()
    result = finish(bpy.context.object, name, location, mat, parent)
    for vertex in result.data.vertices:
        vertex.co.x *= size[0] / 2
        vertex.co.y *= size[1] / 2
        vertex.co.z *= size[2] / 2
    if bevel:
        modifier = result.modifiers.new('Soft manufactured edges', 'BEVEL')
        modifier.width = bevel
        modifier.segments = 3
        modifier = result.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
    return result


def curve(name, points, radius, mat, parent=None):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 16
    data.bevel_depth = radius
    data.bevel_resolution = 3
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(len(points) - 1)
    for point, coordinate in zip(spline.bezier_points, points):
        point.co = coordinate
        point.handle_left_type = 'AUTO'
        point.handle_right_type = 'AUTO'
    result = bpy.data.objects.new(name, data)
    scene.collection.objects.link(result)
    result.parent = parent
    data.materials.append(MATERIALS[mat])
    return result


def label(name, text, location, size, mat, parent=None, upright=True):
    data = bpy.data.curves.new(name, 'FONT')
    data.body = text
    data.font = FONT
    data.size = size
    data.align_x = 'CENTER'
    data.align_y = 'CENTER'
    data.extrude = 0.0005
    result = bpy.data.objects.new(name, data)
    scene.collection.objects.link(result)
    finish(result, name, location, mat, parent)
    if upright:
        result.rotation_euler.x = math.pi / 2
    return result


def segment(name, start, end, radius, mat, parent=None):
    result = ellipsoid(name, (0, 0, 0), (1, 1, 1), mat, parent)
    aim_segment(result, start, end, radius)
    return result


def aim_segment(result, start, end, radius):
    start, end = Vector(start), Vector(end)
    result.location = (start + end) / 2
    result.rotation_euler = (end - start).to_track_quat('Z', 'Y').to_euler()
    result.scale = (radius, radius, (end - start).length / 2 + radius * 0.35)


room = empty('SET • warm home office')
box('Floor', (0, 0, -0.10), (7, 7, 0.18), 'floor', room)
for plank in range(-9, 10):
    box('Floor joint', (plank * 0.35, 0, -0.005), (0.009, 7, 0.006), 'wood_edge', room, 0)
box('Back wall', (0, 2.05, 3.6), (7, 0.12, 7.4), 'wall', room)
box('Left wall', (-3, 0, 2.6), (0.12, 4.2, 5.4), 'wall_side', room)
box('Skirting', (0, 1.94, 0.13), (6.2, 0.06, 0.22), 'wood_edge', room)
box('Rug', (0, -0.25, 0.013), (3.4, 2.6, 0.025), 'cream', room, 0.1)
for stripe in (-1.5, 1.5):
    box('Rug border', (stripe, -0.25, 0.03), (0.06, 2.35, 0.01), 'ochre', room)
box('Floating shelf', (-1.0, 1.66, 3.40), (1.7, 0.48, 0.10), 'wood', room)
for book in range(6):
    item = box('Shelf book', (-1.55 + book * 0.11, 1.70, 3.65), (0.08, 0.25, 0.42 + (book % 3) * 0.04), ['cream', 'ochre', 'sweater'][book % 3], room, 0.008)
    item.rotation_euler.y = -0.08 if book == 5 else 0
box('Art frame', (1.28, 1.93, 3.46), (0.98, 0.09, 1.21), 'wood', room)
box('Art paper', (1.28, 1.87, 3.46), (0.86, 0.035, 1.09), 'cream', room)
ellipsoid('Art sun', (1.42, 1.84, 3.69), (0.19, 0.015, 0.19), 'ochre', room)
ellipsoid('Art hill', (1.23, 1.83, 3.14), (0.39, 0.016, 0.25), 'wall', room)
ellipsoid('Art hill near', (1.52, 1.81, 3.06), (0.19, 0.016, 0.16), 'sweater', room)
box('Plant stand', (-1.9, 1.15, 0.59), (0.72, 0.65, 1.15), 'wood', room)
ellipsoid('Ceramic pot', (-1.9, 1.1, 1.30), (0.27, 0.27, 0.27), 'cream', room)
for leaf in range(7):
    angle = leaf * math.tau / 7
    tip = (-1.9 + math.cos(angle) * 0.42, 1.1 + math.sin(angle) * 0.32, 1.8 + (leaf % 3) * 0.18)
    curve('Plant stem', [(-1.9, 1.1, 1.4), tip], 0.016, 'wall', room)
    foliage = ellipsoid('Plant leaf', tip, (0.12, 0.07, 0.29), 'wall', room)
    foliage.rotation_euler = (0.3 * math.sin(angle), 0.6 * math.cos(angle), angle)
box('Desk • rounded solid oak', (0, -0.58, 1.40), (3.35, 1.52, 0.16), 'wood', room, 0.09)
box('Desk apron', (0, -0.55, 1.25), (2.9, 1.0, 0.16), 'wood_edge', room)
for horizontal in (-1.4, 1.4):
    for depth in (-1.1, 0):
        segment('Desk leg', (horizontal, depth, 1.3), (horizontal * 1.07, depth, 0.07), 0.065, 'wood_edge', room)
box('Desk mat', (0.38, -0.65, 1.491), (1.54, 0.85, 0.018), 'wall', room, 0.05)
box('Laptop base', (0.58, -0.70, 1.53), (0.93, 0.62, 0.05), 'ink', room)
lid = box('Laptop lid', (0.58, -0.99, 1.85), (0.93, 0.045, 0.62), 'pants', room)
lid.rotation_euler.x = -0.12
ellipsoid('Laptop badge', (0.58, -1.023, 1.86), (0.046, 0.006, 0.046), 'mint', room)
box('Notebook', (-1.22, -0.26, 1.51), (0.42, 0.56, 0.05), 'cream', room)
segment('Pencil', (-1.38, -0.34, 1.55), (-1.12, -0.51, 1.55), 0.014, 'ochre', room)
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.12, depth=0.24)
finish(bpy.context.object, 'Coffee cup', (1.29, -0.25, 1.61), 'cream', room)
ellipsoid('Coffee', (1.29, -0.25, 1.735), (0.103, 0.103, 0.008), 'wood_edge', room)
curve('Cup handle', [(1.37, -0.25, 1.69), (1.49, -0.25, 1.64), (1.37, -0.25, 1.55)], 0.028, 'cream', room)
box('Chair seat', (0, 0.48, 1.04), (0.95, 0.78, 0.18), 'pants', room)
box('Chair back', (0, 0.80, 1.58), (0.89, 0.18, 1.0), 'pants', room, 0.14)
segment('Chair pedestal', (0, 0.48, 0.13), (0, 0.48, 0.99), 0.065, 'ink', room)
for leg in range(5):
    angle = leg * math.tau / 5
    segment('Chair foot', (0, 0.48, 0.15), (math.cos(angle) * 0.52, 0.48 + math.sin(angle) * 0.52, 0.09), 0.04, 'ink', room)

hero = empty('HERO • reusable object rig', (0, 0.23, 1.98))
hero['poses'] = 'rest / expert / embarrassed; config/poses.json'
ellipsoid('Knit sweater torso', (0, 0, -0.05), (0.49, 0.29, 0.61), 'sweater', hero)
ellipsoid('Sweater hem', (0, -0.01, -0.52), (0.44, 0.27, 0.11), 'cuff', hero)
ellipsoid('Neck', (0, 0, 0.47), (0.15, 0.15, 0.21), 'skin', hero)
ellipsoid('Crew neck rib', (0, -0.01, 0.42), (0.24, 0.21, 0.09), 'cuff', hero)
ellipsoid('Neck opening', (0, -0.015, 0.47), (0.15, 0.14, 0.11), 'skin', hero)
for stitch in range(-5, 6):
    curve('Knit hem stitch', [(stitch * 0.068, -0.259, -0.52), (stitch * 0.068, -0.253, -0.44)], 0.006, 'sweater', hero)
for side in (-1, 1):
    segment('Trouser thigh', (side * 0.23, 0, -0.84), (side * 0.27, -0.65, -0.85), 0.20, 'pants', hero)
    segment('Trouser shin', (side * 0.27, -0.65, -0.87), (side * 0.28, -0.69, -1.75), 0.14, 'pants', hero)
    ellipsoid('Suede slipper', (side * 0.28, -0.80, -1.83), (0.17, 0.29, 0.10), 'wood_edge', hero)
head = empty('Head • turn / chin / nod', (0, -0.015, 0.94), hero)
ellipsoid('Head sculpt', (0, 0, 0.02), (0.425, 0.345, 0.52), 'skin', head)
for side in (-1, 1):
    ellipsoid('Ear', (side * 0.42, 0.0, -0.015), (0.09, 0.068, 0.145), 'skin', head)
    ellipsoid('Ear inner', (side * 0.452, -0.048, -0.015), (0.041, 0.025, 0.08), 'skin_light', head)
    eye = ellipsoid('Eye white', (side * 0.17, -0.316, 0.075), (0.114, 0.049, 0.084), 'eye', head)
    iris = ellipsoid('Iris', (side * 0.17 + 0.008, -0.358, 0.072), (0.050, 0.018, 0.055), 'iris', head)
    pupil = ellipsoid('Pupil', (side * 0.17 + 0.008, -0.374, 0.072), (0.025, 0.008, 0.034), 'pupil', head)
    ellipsoid('Eye sparkle', (side * 0.17 - 0.004, -0.383, 0.091), (0.011, 0.004, 0.011), 'eye', head)
    for blink_time in MOTION['blinks']:
        for offset, factor in ((-MOTION['blink_close'], 1), (0, 0.08), (MOTION['blink_open'], 1)):
            for eye_part in (eye, iris, pupil):
                original_z = {'Eye white': 0.084, 'Iris': 0.055, 'Pupil': 0.034}[eye_part.name.split('.')[0]]
                eye_part.scale.z = original_z * factor
                eye_part.keyframe_insert('scale', frame=1 + round((blink_time + offset) * FPS))
ellipsoid('Nose bridge', (0, -0.326, 0.015), (0.060, 0.060, 0.14), 'skin_light', head)
ellipsoid('Nose tip', (0, -0.397, -0.06), (0.092, 0.087, 0.080), 'skin_light', head)
for side in (-1, 1):
    ellipsoid('Nose wing', (side * 0.067, -0.367, -0.085), (0.040, 0.050, 0.041), 'skin', head)
curve('Smile', [(-0.15, -0.285, -0.235), (0, -0.301, -0.256), (0.15, -0.285, -0.23)], 0.014, 'wood_edge', head)
ellipsoid('Chin tuft', (0, -0.255, -0.35), (0.095, 0.021, 0.052), 'hair', head)
for side in (-1, 1):
    tuft = ellipsoid('Trim moustache', (side * 0.066, -0.321, -0.185), (0.075, 0.028, 0.028), 'hair', head)
    tuft.rotation_euler.y = side * 0.12
brows = []
for side in (-1, 1):
    brow = curve('Expressive brow', [(-0.10, 0, -0.01), (0, -0.012, 0.013), (0.10, 0, 0)], 0.027, 'hair', head)
    brow.location = (side * 0.17, -0.305, 0.235)
    brows.append(brow)
vertices, faces = [], []
for ring in range(13):
    for section in range(64):
        longitude = section * math.tau / 64
        boundary = 1.45 + 0.25 * math.sin(longitude)
        polar = 0.02 + (boundary - 0.02) * ring / 12
        vertices.append((0.438 * math.sin(polar) * math.cos(longitude), 0.355 * math.sin(polar) * math.sin(longitude), 0.05 + 0.525 * math.cos(polar)))
        if ring:
            current = ring * 64 + section
            previous = ring * 64 + (section + 1) % 64
            faces.append((current - 64, previous - 64, previous, current))
mesh = bpy.data.meshes.new('Hair cap mesh')
mesh.from_pydata(vertices, [], faces)
cap = bpy.data.objects.new('Tailored hair silhouette', mesh)
scene.collection.objects.link(cap)
finish(cap, cap.name, (0, 0, 0), 'hair', head)
for polygon in mesh.polygons:
    polygon.use_smooth = True
for index, (location, size) in enumerate([((-0.15, -0.16, 0.46), (0.30, 0.25, 0.17)), ((0.09, -0.17, 0.48), (0.25, 0.23, 0.18)), ((0.28, -0.10, 0.37), (0.15, 0.20, 0.20))]):
    tuft = ellipsoid('Swept quiff', location, size, 'hair', head)
    tuft.rotation_euler.y = -0.26
for side in (-1, 1):
    ellipsoid('Sideburn', (side * 0.381, -0.035, 0.07), (0.045, 0.13, 0.19), 'hair', head)

arms = {}
for name, side in (('left', -1), ('right', 1)):
    upper = segment(name + ' sleeve', (side * 0.39, 0, 0.27), (side * 0.67, 0, -0.2), 0.16, 'sweater', hero)
    forearm = segment(name + ' forearm', (side * 0.67, 0, -0.2), (side * 0.65, -0.8, -0.4), 0.12, 'sweater', hero)
    hand = empty(name + ' hand', parent=hero)
    ellipsoid(name + ' ribbed cuff', (0, 0, -0.05), (0.13, 0.11, 0.075), 'cuff', hand)
    ellipsoid(name + ' palm', (0, 0, 0.09), (0.115, 0.064, 0.13), 'skin', hand)
    fingers = []
    for finger in range(4):
        root = empty(name + ' finger pivot', (-0.075 + finger * 0.049, 0, 0.15), hand)
        length = 0.105 + (1 - abs(finger - 1) / 3) * 0.025
        ellipsoid(name + ' finger', (0, 0, length / 2), (0.028, 0.032, length / 2 + 0.022), 'skin', root)
        fingers.append(root)
    thumb = ellipsoid(name + ' thumb', (side * -0.105, -0.01, 0.10), (0.041, 0.05, 0.084), 'skin', hand)
    thumb.rotation_euler.y = -side * 0.5
    arms[name] = (upper, forearm, hand, fingers)

phone = empty('PROP • telephone', (-0.80, -0.73, 1.53))
box('Phone graphite body', (0, 0, 0), (0.31, 0.59, 0.047), 'ink', phone, 0.035)
box('Phone screen', (0, 0, 0.027), (0.276, 0.54, 0.009), 'screen', phone, 0.025)
box('Phone speaker', (0, 0.23, 0.036), (0.072, 0.009, 0.004), 'ink', phone, 0.004)
label('Caller name', 'Мама', (0, 0.12, 0.038), 0.067, 'cream', phone, False)
label('Call status', 'входящий звонок', (0, 0.045, 0.038), 0.021, 'mint', phone, False)
ellipsoid('Answer button', (0, -0.17, 0.039), (0.045, 0.045, 0.008), 'mint', phone)
curve('Handset icon', [(-0.022, -0.161, 0.050), (0, -0.18, 0.05), (0.022, -0.161, 0.05)], 0.008, 'deep', phone)
box('Phone volume key', (-0.158, 0.06, 0), (0.009, 0.09, 0.021), 'wood_edge', phone, 0.004)

fantasy_objects = []
for index, (location, size) in enumerate([((-1.12, -0.1, 2.70), (0.85, 0.65)), ((1.05, 0.1, 3.20), (0.83, 0.60)), ((-0.95, 0.4, 3.63), (0.72, 0.47))]):
    panel = empty('IMAGINATION • panel ' + str(index), location)
    panel.rotation_euler.z = (-0.10, 0.08, -0.06)[index]
    width, height = size
    box('Panel mint rim', (0, 0, 0), (width, 0.055, height), 'glow', panel, 0.04)
    box('Panel dark glass', (0, -0.034, 0), (width - 0.035, 0.018, height - 0.035), 'deep', panel, 0.025)
    label('Fantasy label', CONFIG['copy']['panel_labels'][index], (0, -0.051, height * 0.32), 0.059, 'mint', panel)
    for node in range(3):
        node_x = (node - 1) * width * 0.27
        node_z = (-0.04, 0.04, -0.08)[node]
        ellipsoid('Diagram node', (node_x, -0.059, node_z), (0.034, 0.013, 0.034), 'glow', panel)
        if node < 2:
            curve('Diagram connection', [(node_x, -0.057, node_z), (node_x + width * 0.27, -0.057, (-0.04, 0.04, -0.08)[node + 1])], 0.006, 'mint', panel)
    for row in range(2):
        box('Data line', (-width * 0.12, -0.059, -height * 0.25 - row * 0.05), (width * (0.50 - row * 0.13), 0.008, 0.012), 'cyan', panel, 0.004)
    fantasy_objects.append((panel, Vector(location)))
server = empty('IMAGINATION • server cabinet', (1.32, 0.88, 0.1))
box('Server housing', (0, 0, 1.05), (0.64, 0.62, 2.0), 'ink', server)
box('Server front rim', (0, -0.32, 1.05), (0.59, 0.025, 1.90), 'wood_edge', server)
for unit in range(7):
    box('Server rack unit', (0, -0.344, 0.31 + unit * 0.23), (0.53, 0.05, 0.18), 'pants', server, 0.012)
    for vent in range(5):
        box('Server vent', (-0.17 + vent * 0.055, -0.377, 0.31 + unit * 0.23), (0.025, 0.01, 0.09), 'ink', server, 0.003)
    ellipsoid('Server LED', (0.19, -0.383, 0.31 + unit * 0.23), (0.016, 0.006, 0.016), 'glow', server)
fantasy_objects.append((server, server.location.copy()))

lights = {}
for name, spec in CONFIG['lights'].items():
    bpy.ops.object.light_add(type='AREA', location=spec['location'])
    light = bpy.context.object
    light.name = 'LIGHT • ' + name
    light.rotation_euler = (Vector(spec['target']) - light.location).to_track_quat('-Z', 'Y').to_euler()
    light.data.energy = spec['energy']
    light.data.color = rgb(spec['color'])
    light.data.shape = 'DISK'
    light.data.size = spec['size']
    lights[name] = light
for name, spec in CONFIG['cameras'].items():
    bpy.ops.object.camera_add(location=spec['location'])
    camera = bpy.context.object
    camera.name = name
    camera.rotation_euler = (Vector(spec['target']) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = spec['lens']
    camera.data.sensor_width = 36
    camera.data.clip_end = 100
scene.camera = bpy.data.objects['PhoneCamera']
for shot in CONFIG['shots']:
    marker = scene.timeline_markers.new(shot['id'], frame=1 + round(shot['start'] * FPS))
    marker.camera = bpy.data.objects[shot['camera_a']]
    if 'reaction_at' in shot:
        marker = scene.timeline_markers.new('Caller reaction', frame=1 + round(shot['reaction_at'] * FPS))
        marker.camera = bpy.data.objects[shot['reaction_camera']]


def smooth(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def sample_pose(time):
    timeline = POSES['timeline']
    for (start, name), (end, next_name) in zip(timeline, timeline[1:]):
        if start <= time <= end:
            factor = smooth((time - start) / (end - start))
            return {key: Vector(POSES[name][key]).lerp(Vector(POSES[next_name][key]), factor) for key in POSES[name]}
    return {key: Vector(value) for key, value in POSES['help'].items()}


fantasy_start = CONFIG['shots'][2]['start']
pause_start = CONFIG['shots'][3]['start']
home_start = CONFIG['shots'][4]['start']
answer_start = CONFIG['shots'][1]['start']
for frame in range(1, scene.frame_end + 1):
    time = (frame - 1) / FPS
    pose = sample_pose(time)
    hero.rotation_euler = pose['body']
    hero.keyframe_insert('rotation_euler', frame=frame)
    head.rotation_euler = pose['head']
    if home_start + MOTION['nod_start'] < time < home_start + MOTION['nod_end']:
        head.rotation_euler.x += MOTION['nod_amplitude'] * math.sin((time - home_start - MOTION['nod_start']) * math.tau * MOTION['nod_hz'])
    head.keyframe_insert('rotation_euler', frame=frame)
    for index, brow in enumerate(brows):
        brow.rotation_euler.y = pose['brow'][index]
        brow.keyframe_insert('rotation_euler', frame=frame)
    for name, side in (('left', -1), ('right', 1)):
        upper, forearm, hand, fingers = arms[name]
        elbow = pose[name + '_elbow'] - Vector((0, 0.23, 1.98))
        wrist = pose[name + '_wrist'] - Vector((0, 0.23, 1.98))
        aim_segment(upper, (side * 0.39, 0, 0.27), elbow, 0.153)
        aim_segment(forearm, elbow, wrist, 0.115)
        for limb in (upper, forearm):
            for channel in ('location', 'rotation_euler', 'scale'):
                limb.keyframe_insert(channel, frame=frame)
        hand.location = wrist
        lifting = smooth((time - answer_start - MOTION['lift_delay']) / MOTION['lift_duration'])
        hand.rotation_euler = Vector((math.pi / 2, 0, 0)).lerp(Vector((wrist - elbow).to_track_quat('Z', 'Y').to_euler()), lifting if name == 'left' else smooth((time - fantasy_start) / MOTION['gesture_duration']))
        if name == 'right':
            factor = smooth((time - fantasy_start) / MOTION['gesture_duration']) * (1 - smooth((time - home_start) / MOTION['panel_transition']))
            hand.rotation_euler = Vector(hand.rotation_euler).lerp(Vector((0, -0.16, -0.12)), factor)
            for index, finger in enumerate(fingers):
                finger.rotation_euler.x = 0 if index == 0 else factor * 1.5
                finger.keyframe_insert('rotation_euler', frame=frame)
        for channel in ('location', 'rotation_euler'):
            hand.keyframe_insert(channel, frame=frame)
    lift = smooth((time - answer_start - MOTION['lift_delay']) / MOTION['lift_duration'])
    bpy.context.view_layer.update()
    destination = hero.matrix_world @ Vector((-0.53, -0.25, 0.98))
    phone.location = Vector((-0.80, -0.73, 1.53)).lerp(destination, lift)
    phone.rotation_euler = (math.pi / 2 * lift, 0, -0.08 * lift)
    for channel in ('location', 'rotation_euler'):
        phone.keyframe_insert(channel, frame=frame)
    presence = smooth((time - fantasy_start) / MOTION['panel_transition']) * (1 - smooth((time - home_start) / MOTION['panel_transition']))
    for index, (item, origin) in enumerate(fantasy_objects):
        item.scale = (max(0.0001, presence),) * 3
        item.location = origin.copy()
        if index < 3:
            item.location.z += MOTION['panel_float_amplitude'] * math.sin(min(time, pause_start) * MOTION['panel_float_rate'] + index) * presence
        item.keyframe_insert('scale', frame=frame)
        item.keyframe_insert('location', frame=frame)
    for name, light in lights.items():
        base_energy = CONFIG['lights'][name]['energy']
        light.data.energy = base_energy * (presence if name == 'fantasy' else (1 - presence * 0.32))
        light.data.keyframe_insert('energy', frame=frame)

for material_item in MATERIALS.values():
    material_item.use_fake_user = True
for collection_name, roots in [('Reusable hero', [hero]), ('Reusable set', [room]), ('Reusable imagination', [entry[0] for entry in fantasy_objects]), ('Reusable phone', [phone])]:
    collection = bpy.data.collections.new(collection_name)
    scene.collection.children.link(collection)
    for root_object in roots:
        for item in [root_object, *root_object.children_recursive]:
            for old_collection in list(item.users_collection):
                old_collection.objects.unlink(item)
            collection.objects.link(item)
scene['episode_config'] = '//../config/episode.json'
scene['dialogue'] = '//../config/dialogue.json'
scene['profile'] = options.profile
scene['note'] = '24s. A camera markers. B first shot: HeroCamera. Titles/audio/interface are assembled separately.'
scene.frame_set(1 + round(6.5 * FPS))
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        area.spaces.active.region_3d.view_perspective = 'CAMERA'
FONT.pack()
FONT.filepath = '//../' + CONFIG['fonts']['bold']
destination = ROOT / options.output
destination.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(destination))
print('BUILD_COMPLETE', destination, 'objects', len(scene.objects), 'frames', scene.frame_end)
