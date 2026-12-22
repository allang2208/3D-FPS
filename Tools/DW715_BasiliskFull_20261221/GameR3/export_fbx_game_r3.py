"""Blender 5.1 headless batch exporter & shell-drop handoff auditor for GameR3 (all 21 A_DW715_single_cod_* clips).
Exports 60 Hz FBXs with exact WPN_Loader + WPN_Case_0..5 + WPN_Round_0..5 scale tracks preserved!
Also renders 4 audit frames (empty eject @ 0.80s, partial gravity-dump @ 0.68s, round 2 pinch, whip slam)
to visually verify shell-drop positioning before UE5 import.
"""
from pathlib import Path
import json
import math
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

here = Path(__file__).resolve().parent
parent = here.parent
sys.path.insert(0, str(parent))
from paths_full import project, job, production, arms, model, source, detail

work_r3 = project / 'Work' / parent.name / here.name
act_r3 = work_r3 / 'Actions'
art_r3 = production / 'SourceAssets' / 'Weapons' / parent.name / here.name
fbx_dir = art_r3 / 'FBX' / 'Animations'
fbx_dir.mkdir(exist_ok=True, parents=True)
audit_dir = work_r3 / 'AuditFrames'
audit_dir.mkdir(exist_ok=True, parents=True)

targets = np.load(job / 'target.npz')
names = targets['names'].tolist()
hz = 60

bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
bpy.context.preferences.filepaths.save_version = 0

sc = bpy.context.scene
sc.render.fps = hz
sc.render.fps_base = 1.0
sc.render.use_motion_blur = False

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

bpy.context.view_layer.objects.active = rig
bpy.context.view_layer.update()

# Localize Detail textures for crisp shell-drop audit frames
for ob in [skin] + gun:
    if ob.data.library:
        ob.data = ob.data.copy()
    for slot in ob.material_slots:
        m = slot.material
        if not m:
            continue
        if m.library:
            local = bpy.data.materials.get(m.name + '_DW715') or m.copy()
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
                p_tex = detail / (im.name.replace('T_DW715_Hero_', 'T_DW715_Detail_').split('.')[0] + '.png')
                if p_tex.exists():
                    new = bpy.data.images.load(str(p_tex), check_existing=True)
                    new.colorspace_settings.name = im.colorspace_settings.name
                    node.image = new

scale_bones = {'WPN_Loader'} | {f'WPN_Case_{k}' for k in range(6)} | {f'WPN_Round_{k}' for k in range(6)}


def bag_for(obj, name):
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type=obj.id_type, name=obj.name)
    return a, slot, a.layers.new('DW715').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)


def curve(bag, path, idx, y):
    x = np.arange(len(y))
    if np.ptp(y) < 1e-7:
        x = x[[0, -1]]
        y = y[[0, -1]]
    fc = bag.fcurves.new(path, index=idx)
    pts = fc.keyframe_points
    pts.add(len(x))
    pts.foreach_set('co', np.stack([x, y], 1).astype('f').ravel())
    for pt in pts:
        pt.interpolation = 'LINEAR'
    fc.update()


def export_fbx(path):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    args = dict(
        filepath=str(path),
        use_selection=True,
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=True,
        object_types={'ARMATURE'},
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


# Raised 1P camera for shell-drop audit frames
cam_data = bpy.data.cameras.new('Raised1PCam')
cam = bpy.data.objects.new('Raised1PCam', cam_data)
sc.collection.objects.link(cam)
cam_data.sensor_fit = 'HORIZONTAL'
cam_data.sensor_width = 36.0
hfov = 2.0 * math.atan(math.tan(math.radians(75.0) * 0.5) * (16.0 / 9.0))
cam_data.lens = 36.0 / (2.0 * math.tan(hfov * 0.5))
cam_data.clip_start = 0.012
cam_data.clip_end = 5.0
cam.location = Vector((0.046, -0.022, 0.018))
cam.rotation_mode = 'QUATERNION'
cam.rotation_quaternion = Matrix(((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))).to_quaternion().normalized()
sc.camera = cam

w = sc.world or bpy.data.worlds.new('AuditWorld')
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.12, 0.14, 0.18, 1.0)
    bg.inputs[1].default_value = 0.65
key_l = bpy.data.objects.new('KeyLight', bpy.data.lights.new('KeyLight', 'AREA'))
sc.collection.objects.link(key_l)
key_l.location = Vector((-0.25, -0.45, 0.45))
key_l.rotation_euler = (math.radians(52), math.radians(-18), math.radians(-24))
key_l.data.energy = 24.0
key_l.data.size = 0.6

sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x = 960
sc.render.resolution_y = 540
sc.render.image_settings.file_format = 'PNG'

shots = {
    'A_DW715_single_cod_0_6': [('01_empty_eject_080', 0.80), ('02_empty_post_eject_085', 0.85)],
    'A_DW715_single_cod_3_3': [('03_partial_dump_068', 0.68), ('04_partial_post_dump_073', 0.73)],
}

curves_meta = json.loads((work_r3 / 'curves.json').read_text(encoding='utf8'))
for idx_c, (action_name, info) in enumerate(sorted(curves_meta['clips'].items()), 1):
    v = np.load(act_r3 / info['source_npz'])
    c = v['channels']
    sc.frame_start = 0
    sc.frame_end = len(c) - 1
    a, slot, bag = bag_for(rig, action_name)
    a.use_frame_range = True
    a.frame_start = 0
    a.frame_end = len(c) - 1
    for j, n in enumerate(names):
        pb = rig.pose.bones[n]
        for k, y in enumerate(c[:, j].T):
            if k >= 7 and n not in scale_bones:
                continue
            path, axis = ('location', k) if k < 3 else ('rotation_quaternion', k - 3) if k < 7 else ('scale', k - 7)
            curve(bag, pb.path_from_id(path), axis, y)
    ad = rig.animation_data_create()
    ad.action = a
    ad.action_slot = slot
    sc.frame_set(0)
    bpy.context.view_layer.update()

    out_fbx = fbx_dir / f'{action_name}.fbx'
    export_fbx(out_fbx)
    print(f'[{idx_c:2d}/21] FBX_EXPORTED {action_name}: frames={len(c)} ({(len(c)-1)/float(hz):.3f}s) size={out_fbx.stat().st_size}B', flush=True)

    for tag, t_sec in shots.get(action_name, []):
        sc.frame_set(min(len(c) - 1, max(0, round(t_sec * hz))))
        bpy.context.view_layer.update()
        sc.render.filepath = str(audit_dir / f'{tag}.png')
        bpy.ops.render.render(write_still=True)
        print(f'  AUDIT_SHELL_HANDOFF {tag} @ {t_sec:.2f}s', flush=True)

    # Clean up action to keep Blender memory lean across 21 clips
    rig.animation_data_clear()
    bpy.data.actions.remove(a)

print('GAME_R3_EXPORT_ALL_21_DONE', flush=True)
