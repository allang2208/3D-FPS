"""Offline DW715_BasiliskFull_20261221 Blender 5.1 master builder & FBX exporter.

- Preserves existing reload source file read-only (never modifies DanWesson715_PalmClearance_Editable.blend).
- Builds all 20 new MW2022 Basilisk non-reload actions + 4 preserved R1 transition actions at 180 Hz.
- Exports SK_DW715_Manny_Contact.fbx + individual FBX/Animations/A_DW715_*.fbx.
- Smoothly aligns 1P camera to exact DW715_aim sight axis across ads_in -> aim_idle/charge_ads/fire_ads -> ads_out.
"""
from pathlib import Path
import json
import math
import re
import shutil
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths_full import *

timeline = json.loads((job / 'Timeline.json').read_text(encoding='utf8'))
clips = timeline['clips']
hz = timeline['fps']
fbx = assets / 'FBX'
animations = fbx / 'Animations'
animations.mkdir(exist_ok=True, parents=True)

targets = np.load(job / 'target.npz')
names = targets['names'].tolist()
shapes = np.load(job / 'Contact.npz')

bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
bpy.context.preferences.filepaths.save_version = 0

sc = bpy.context.scene
sc.name = 'DW715 | Basilisk Full • R1'
sc.render.fps = hz
sc.render.fps_base = 1.0
sc.sync_mode = 'AUDIO_SYNC'
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = 100
sc.render.use_motion_blur = False
sc.render.filepath = '//Frames/'
sc.timeline_markers.clear()
if sc.sequence_editor:
    sc.sequence_editor_clear()

rig = bpy.data.objects[model]
skin = bpy.data.objects[arms]
gun = [x for x in bpy.data.collections['DW715_LOW'].objects if x.type == 'MESH']
wanted = [rig, skin] + gun

for x in wanted:
    if x.name not in sc.collection.objects:
        sc.collection.objects.link(x)
    for old in list(x.users_collection):
        if old != sc.collection:
            old.objects.unlink(x)
    x.hide_viewport = x.hide_render = False
    x.hide_set(False)
    x.animation_data_clear()

for x in list(sc.collection.children):
    sc.collection.children.unlink(x)
for x in list(sc.collection.objects):
    if x not in wanted:
        sc.collection.objects.unlink(x)
for a in list(bpy.data.actions):
    if not a.library:
        a.use_fake_user = False

for b in rig.pose.bones:
    b.rotation_mode = 'QUATERNION'
    b.matrix_basis = Matrix.Identity(4)
rig.show_in_front = False
bpy.context.view_layer.objects.active = rig
bpy.context.view_layer.update()

# Localize & pack Detail structural maps (identical to R1)
for ob in [skin] + gun:
    if ob.data.library:
        ob.data = ob.data.copy()
    for slot in ob.material_slots:
        m = slot.material
        if not m:
            continue
        if m.library:
            local = bpy.data.materials.get(m.name + '_DW715')
            if not local:
                local = m.copy()
                local.name = m.name + '_DW715'
            slot.material = local
            m = local
        if not m.node_tree:
            continue
        for node in m.node_tree.nodes:
            if node.type != 'TEX_IMAGE' or not node.image:
                continue
            im = node.image
            if im.name.startswith('T_DW715_Hero_'):
                p = detail / (im.name.replace('T_DW715_Hero_', 'T_DW715_Detail_').split('.')[0] + '.png')
                if p.exists():
                    new = bpy.data.images.load(str(p), check_existing=True)
                    new.colorspace_settings.name = im.colorspace_settings.name
                    node.image = new
                    im = new
            if im.library:
                tag = im.name + '_DW715'
                local = bpy.data.images.get(tag)
                if not local:
                    local = im.copy()
                    local.name = tag
                im = node.image = local
            if not im.packed_file and im.source == 'FILE' and Path(bpy.path.abspath(im.filepath)).is_file():
                im.pack()
            if im.packed_file:
                im.filepath = '//Textures/' + Path(im.filepath).name
            if 'BaseColor' in im.name:
                m.node_tree.nodes.active = node

# Attach index-finger contact morphs (exact R1 parity)
skin.shape_key_add(name='Basis', from_mix=False)
xyz = np.array([tuple(v.co) for v in skin.data.vertices], dtype='d')
tr = np.array((rig.matrix_world.inverted() @ skin.matrix_world).to_3x3().inverted())
for n, delta in zip(shapes['names'].tolist(), shapes['shape']):
    kb = skin.shape_key_add(name=n, from_mix=False)
    kb.data.foreach_set('co', np.ascontiguousarray(xyz + delta @ tr.T, 'f').ravel())
    kb.value = 0.0
keyset = skin.data.shape_keys


def export_fbx(path, animate):
    args = dict(
        filepath=str(path),
        use_selection=True,
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=animate,
        object_types={'ARMATURE'} if animate else {'ARMATURE', 'MESH'},
        mesh_smooth_type='FACE',
        use_mesh_modifiers=False,
        path_mode='STRIP',
        embed_textures=False,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )
    if 'FINISHED' not in bpy.ops.export_scene.fbx(**args):
        raise RuntimeError(str(path))


bpy.ops.object.select_all(action='DESELECT')
for x in wanted:
    x.select_set(True)
bpy.context.view_layer.objects.active = rig
export_fbx(fbx / 'SK_DW715_Manny_Contact.fbx', False)
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)


def bag_for(obj, name):
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type=obj.id_type, name=obj.name)
    return a, slot, a.layers.new('DW715').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)


def curve(bag, path, idx, y, x=None, fixed=False):
    if x is None:
        x = np.arange(len(y))
        if np.ptp(y) < 1e-7:
            x = x[[0, -1]]
            y = y[[0, -1]]
    fc = bag.fcurves.new(path, index=idx)
    pts = fc.keyframe_points
    pts.add(len(x))
    pts.foreach_set('co', np.stack([x, y], 1).astype('f').ravel())
    for pt in pts:
        pt.interpolation = 'CONSTANT' if fixed else 'LINEAR'
    fc.update()


def make_action(obj, name, seg):
    a, slot, bag = bag_for(obj, name)
    a.use_frame_range = True
    a.frame_start = 0
    a.frame_end = seg['end'] - seg['start']
    a['record'] = seg['record']
    a['sequence'] = seg['sequence']
    a['source_fps'] = seg['source_fps']
    a['rate'] = seg['playback_fps']
    for k, t_s in seg['markers'].items():
        a.pose_markers.new(k).frame = round(t_s * hz)
    return a, slot, bag


registry = []
for seq in clips:
    key = seq['key']
    v = np.load(job / 'Actions' / (key + '.npz'))
    c = v['channels']
    sc.frame_start = 0
    sc.frame_end = len(c) - 1
    a, slot, bag = make_action(rig, seq['action'], seq)
    for j, n in enumerate(names):
        pb = rig.pose.bones[n]
        for k, y in enumerate(c[:, j].T):
            if k >= 7 and n != 'WPN_Loader':
                continue
            path, axis = ('location', k) if k < 3 else ('rotation_quaternion', k - 3) if k < 7 else ('scale', k - 7)
            curve(bag, pb.path_from_id(path), axis, y)
    a.asset_mark()
    a.asset_data.description = f"DW715 Full • {key} / rec {seq['record']} / 180 Hz"
    ad = rig.animation_data_create()
    ad.action = a
    ad.action_slot = slot
    sc.frame_set(0)
    bpy.context.view_layer.update()
    export_fbx(animations / (seq['action'] + '.fbx'), True)
    b, bs, bag = make_action(keyset, 'Contact_' + key, seq)
    for i, n in enumerate(shapes['names'].tolist()):
        curve(bag, keyset.key_blocks[n].path_from_id('value'), 0, v['weights'][:, i])
    registry.append(((a, slot), (b, bs)))
    print('EXPORTED', key, f'({len(c)}f)', flush=True)

rig.animation_data.action = None
tracks = []
for obj, n in [(rig, '715 Full | motions'), (keyset, '715 Full | index contact')]:
    ad = obj.animation_data_create()
    ad.use_nla = True
    t = ad.nla_tracks.new()
    t.name = n
    tracks.append(t)

sc.frame_start = 1
sc.frame_end = clips[-1]['end'] + round(hz * 0.35)
editor = sc.sequence_editor_create()
for i, (seq, acts) in enumerate(zip(clips, registry)):
    key = seq['key']
    start = seq['start']
    end = seq['end']
    for t, (a, slot) in zip(tracks, acts):
        st = t.strips.new(key, start, a)
        st.action_slot = slot
        st.blend_type = 'REPLACE'
        st.extrapolation = 'HOLD_FORWARD'
        st.use_auto_blend = False
        st.blend_in = 0
        st.blend_out = 0
        st.action_frame_start = 0
        st.action_frame_end = end - start
        st.frame_start = start
        st.frame_end = end
        st.scale = 1.0
    sc.timeline_markers.new('%02d  %s' % (i + 1, key), frame=start)
    for n, at in seq['markers'].items():
        sc.timeline_markers.new(n, frame=start + round(hz * at))
    sound = editor.strips.new_sound(key, str(assets / 'Audio' / (key + '.wav')), channel=1 + i % 3, frame_start=start)
    if not sound.sound.packed_file:
        sound.sound.pack()
    sound.sound.filepath = '//Audio/' + key + '.wav'


def make_camera(name, lens, near=0.012):
    ob = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    sc.collection.objects.link(ob)
    ob.data.sensor_fit = 'HORIZONTAL'
    ob.data.sensor_width = 36.0
    ob.data.lens = lens
    ob.data.clip_start = near
    ob.data.clip_end = 4.0
    ob.data.display_size = 0.025
    ob.rotation_mode = 'QUATERNION'
    return ob


# Real in-game UE5 camera framing (exact match to FPSGAMECharacter.h / FPSGAMECharacterViewmodel.cpp / R2 game_camera.py)
# - Hip: 75 deg VFOV, RevolverHipViewmodelLocation = (fwd=1, right=3.2, up=-7) -> camera at [right, fwd, -up] cm
# - ADS: 55 deg VFOV, aligned strictly to (FrontSight - RearSight) & WPN_root.Z (0.000 deg dead-level, unrolls DW715_aim -8.355 deg cant!)
def read_game_cameras():
    src_root = project / 'Source/FPSGAME'
    hdr = (src_root / 'FPSGAMECharacter.h').read_text('utf-8-sig')
    ini = (src_root / 'FPSGAMECharacterInitialization.cpp').read_text('utf-8-sig')
    hip_v = float(re.search(r'BaseVerticalFieldOfView\s*=\s*([\d.]+)', hdr).group(1))
    ads_v = float(re.search(r'ADSVerticalFieldOfView\s*=\s*([\d.]+)', hdr).group(1))
    hip_vec = re.search(r'RevolverHipViewmodelLocation\s*=\s*FVector\((.*?)\)', hdr).group(1)
    fwd, right, up = [float(x.strip().rstrip('f')) for x in hip_vec.split(',')]
    eye_dist = float(re.search(r'HipViewmodelLocation\s*=\s*RevolverHipViewmodelLocation;\s*ADSRearEyeDistance\s*=\s*([\d.]+)', ini).group(1))

    aim = targets['aim'][0]
    rear = aim[names.index('WPN_RearSight'), :3, 3]
    front = aim[names.index('WPN_FrontSight'), :3, 3]
    bore = (front - rear) / np.linalg.norm(front - rear)
    z_up = aim[names.index('WPN_root'), :3, 2]
    x_cam = np.cross(bore, z_up)
    x_cam /= np.linalg.norm(x_cam)
    y_cam = np.cross(x_cam, bore)

    hip_pos = np.array([right, fwd, -up], dtype='d') * 0.01
    hip_rot = np.array([[-1., 0., 0.], [0., 0., 1.], [0., 1., 0.]], dtype='d')
    ads_pos = (rear - bore * eye_dist) * 0.01
    ads_rot = np.column_stack((x_cam, y_cam, -bore))
    return hip_pos, hip_rot, hip_v, ads_pos, ads_rot, ads_v


def vfov_to_lens(vfov_deg):
    return 18.0 / (math.tan(math.radians(vfov_deg * 0.5)) * 16.0 / 9.0)


hip_pos, hip_rot, hip_vfov, ads_pos, ads_rot, ads_vfov = read_game_cameras()
hip_lens = vfov_to_lens(hip_vfov)
ads_lens = vfov_to_lens(ads_vfov)
hip_q = Matrix(hip_rot.tolist()).to_quaternion().normalized()
ads_q = Matrix(ads_rot.tolist()).to_quaternion().normalized()
if hip_q.dot(ads_q) < 0.0:
    ads_q = -ads_q

cam = make_camera('01 • DW715 | first person', hip_lens, near=0.04)
sc.camera = cam

cam_xs = []
cam_loc = [[], [], []]
cam_quat = [[], [], [], []]  # Blender WXYZ
cam_lens = []
prev_q = None


def append_cam_key(frame_idx, alpha):
    global prev_q
    pos_f = hip_pos * (1.0 - alpha) + ads_pos * alpha
    q = hip_q.slerp(ads_q, alpha)
    q_wxyz = np.array([q.w, q.x, q.y, q.z], dtype='d')
    if prev_q is not None and float(np.dot(prev_q, q_wxyz)) < 0.0:
        q_wxyz = -q_wxyz
    prev_q = q_wxyz
    vfov = hip_vfov * (1.0 - alpha) + ads_vfov * alpha
    cam_xs.append(frame_idx)
    for j in range(3):
        cam_loc[j].append(float(pos_f[j]))
    for j in range(4):
        cam_quat[j].append(float(q_wxyz[j]))
    cam_lens.append(float(vfov_to_lens(vfov)))


for s in clips:
    key = s['key']
    st, en = s['start'], s['end']
    v_npz = np.load(job / 'Actions' / (key + '.npz'))
    a_arr = v_npz['ads_alpha']
    if key in ('ads_in', 'ads_out'):
        for k_i, a_val in enumerate(a_arr):
            append_cam_key(st + k_i, float(a_val))
    else:
        a0 = float(a_arr[0])
        append_cam_key(st, a0)
        append_cam_key(en, a0)

xs_np = np.array(cam_xs, dtype='f')
a, slot, bag = bag_for(cam, 'DW715 | game sight alignment')
for j in range(3):
    curve(bag, 'location', j, np.array(cam_loc[j], dtype='f'), xs_np, fixed=False)
for j in range(4):
    curve(bag, 'rotation_quaternion', j, np.array(cam_quat[j], dtype='f'), xs_np, fixed=False)
ad = cam.animation_data_create()
ad.action = a
ad.action_slot = slot

la, lslot, lbag = bag_for(cam.data, 'DW715 | game fov zoom')
curve(lbag, 'lens', 0, np.array(cam_lens, dtype='f'), xs_np, fixed=False)
lad = cam.data.animation_data_create()
lad.action = la
lad.action_slot = lslot

detailcam = make_camera('02 • DW715 | mechanism', 54.0, 0.003)
adap = detailcam.constraints.new('CHILD_OF')
adap.target = rig
adap.subtarget = 'WPN_root'
adap.inverse_matrix = Matrix.Identity(4)
detailcam.location = (0.36, 0.11, 0.105)
detailcam.rotation_quaternion = (Vector((0.0, -0.048, 0.013)) - detailcam.location).to_track_quat('-Z', 'Y')

sc.world = bpy.data.worlds.new('DW715 | studio')
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.24, 0.275, 0.325, 1.0)
bg.inputs[1].default_value = 0.74
for i, (loc, power, color) in enumerate([
    ((-0.38, -0.08, 0.65), 10, (1.0, 0.91, 0.83)),
    ((0.55, -0.44, 0.2), 7, (0.74, 0.86, 1.0)),
    ((0.1, -1.1, 0.28), 13, (0.86, 0.94, 1.0)),
]):
    light = bpy.data.lights.new('Softbox ' + str(i + 1), 'AREA')
    light.energy = power
    light.color = color
    light.shape = 'RECTANGLE'
    light.size = 0.6
    light.size_y = 0.24
    ob = bpy.data.objects.new(light.name, light)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector((0.0, -0.4, -0.14)) - ob.location).to_track_quat('-Z', 'Y').to_euler()

sc['Source'] = 'Local 3529260905 • mg_iw9_swhiskey • v48 • 715 single full non-reload (20 new + 4 R1 seams)'
sc['Timing'] = '180 Hz. Preserves existing DW715 single/speedloader reloads untouched.'
sc['Camera'] = '01 first person (smooth ADS eye alignment). 02 follows the 715 mechanism.'
sc['Engine'] = 'Offline review master. No UE imports or C++ changes.'

info = bpy.data.texts.new('DW715 Full • action index')
info.write(
    'Dan-Wesson 715   /   Basilisk Full   /   R1\n'
    + '\n'.join(f"{s['start']:05d} – {s['end']:05d}    {s['key']}" for s in clips)
)

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            sp = area.spaces.active
            sp.overlay.show_overlays = False
            sp.clip_start = 0.003
            sp.clip_end = 12.0
            sp.region_3d.view_perspective = 'CAMERA'
            sp.shading.type = 'SOLID'
            sp.shading.color_type = 'TEXTURE'
            sp.shading.show_specular_highlight = True

sc.frame_set(clips[4]['start'])  # Start viewport on idle
bpy.context.view_layer.update()
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(assets / 'DW715_BasiliskFull_R1.blend'), compress=True, relative_remap=False)
shutil.copy2(job / 'Timeline.json', assets / 'Timeline.json')
print('SAVED_MASTER', len(registry), str(assets / 'DW715_BasiliskFull_R1.blend'), flush=True)
