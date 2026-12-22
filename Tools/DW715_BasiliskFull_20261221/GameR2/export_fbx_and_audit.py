"""Blender 5.1 headless exporter & 1P raised-camera visual audit for DW715_BasiliskFull_20261221 GameR2.
Exports 180 Hz FBXs:
  - A_DW715_speed_cod.fbx (preserving scale tracks on WPN_Loader + WPN_Case_0..5 + WPN_Round_0..5!)
  - A_DW715_inspect.fbx (fixed +77.6 deg LEFT crane swing)
  - A_DW715_draw_first.fbx (fixed +77.6 deg LEFT crane swing)
Also renders 1P visual verification frames at the NEW RevolverHipViewmodelLocation = (-2.2, 4.6, -1.8) cm!
"""
from pathlib import Path
import json
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

here = Path(__file__).resolve().parent
parent = here.parent
sys.path.insert(0, str(parent))
from paths_full import project, job, production, arms, model, source, detail

work_r2 = project / 'Work' / parent.name / here.name
act_r2 = work_r2 / 'Actions'
art_r2 = production / 'SourceAssets' / 'Weapons' / parent.name / here.name
fbx_dir = art_r2 / 'FBX' / 'Animations'
fbx_dir.mkdir(exist_ok=True, parents=True)
audit_dir = work_r2 / 'AuditFrames'
audit_dir.mkdir(exist_ok=True, parents=True)

targets = np.load(job / 'target.npz')
names = targets['names'].tolist()
shapes = np.load(job / 'Contact.npz')
hz = 180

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

# Localize Detail textures for crisp audit render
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


# Setup raised 1P camera matching NEW RevolverHipViewmodelLocation = (-2.2, 4.6, -1.8) cm, 75 deg VFOV
cam_data = bpy.data.cameras.new('Raised1PCam')
cam = bpy.data.objects.new('Raised1PCam', cam_data)
sc.collection.objects.link(cam)
cam_data.sensor_fit = 'HORIZONTAL'
cam_data.sensor_width = 36.0
# 75 deg vertical FOV @ 16:9 -> horizontal FOV = 2*atan(tan(37.5)*16/9)
hfov = 2.0 * math.atan(math.tan(math.radians(75.0) * 0.5) * (16.0 / 9.0))
cam_data.lens = 36.0 / (2.0 * math.tan(hfov * 0.5))
cam_data.clip_start = 0.012
cam_data.clip_end = 5.0
# RevolverHipViewmodelLocation = (fwd=-2.2, right=+4.6, up=-1.8) cm -> exact master_full.py hip_pos & hip_rot
cam.location = Vector((0.046, -0.022, 0.018))
cam.rotation_mode = 'QUATERNION'
cam.rotation_quaternion = Matrix(((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))).to_quaternion().normalized()
sc.camera = cam

# Lighting + EEVEE setup for quick audit frames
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

fill_l = bpy.data.objects.new('FillLight', bpy.data.lights.new('FillLight', 'AREA'))
sc.collection.objects.link(fill_l)
fill_l.location = Vector((0.40, -0.30, 0.12))
fill_l.rotation_euler = (math.radians(75), math.radians(20), math.radians(48))
fill_l.data.energy = 10.0
fill_l.data.size = 0.5

sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x = 960
sc.render.resolution_y = 540
sc.render.image_settings.file_format = 'PNG'

shots_to_render = {
    'A_DW715_speed_cod': [
        ('01_idle_raised', 0.00),
        ('02_open', 0.48),
        ('03_eject', 0.77),
        ('04_align', 1.83),
        ('05_seat', 2.17),
        ('06_whip', 2.86),
    ],
    'A_DW715_draw_first': [
        ('07_drawfirst_leftswing', 0.17),
    ],
    'A_DW715_inspect': [
        ('08_inspect_leftswing', 5.17),
    ],
}

meta_clips = [
    ('A_DW715_speed_cod', 'speed_cod.npz', True),
    ('A_DW715_inspect', 'inspect.npz', False),
    ('A_DW715_draw_first', 'draw_first.npz', False),
]

for action_name, npz_name, include_cartridge_scales in meta_clips:
    v = np.load(act_r2 / npz_name)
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
            if k >= 7:
                if include_cartridge_scales:
                    if n not in scale_bones:
                        continue
                else:
                    if n != 'WPN_Loader':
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
    print(f'FBX_EXPORTED {action_name}: frames={len(c)} ({(len(c)-1)/float(hz):.4f}s) size={out_fbx.stat().st_size}B', flush=True)

    # Render audit verification frames at raised (-2.2, 4.6, -1.8) camera!
    for tag, t_sec in shots_to_render.get(action_name, []):
        f_idx = min(len(c) - 1, max(0, round(t_sec * hz)))
        sc.frame_set(f_idx)
        bpy.context.view_layer.update()
        # Verify WPN_Cylinder world X in gun frame for left-swing check
        wp_m = rig.matrix_world @ rig.pose.bones['WPN_root'].matrix
        cy_m = rig.matrix_world @ rig.pose.bones['WPN_Cylinder'].matrix
        rel_c = (wp_m.inverted() @ cy_m).translation
        sc.render.filepath = str(audit_dir / f'{tag}.png')
        bpy.ops.render.render(write_still=True)
        print(f'AUDIT_FRAME {tag:24s} t={t_sec:.2f}s (f={f_idx}) cyl_in_gun=({rel_c.x*100:+.2f}, {rel_c.y*100:+.2f}, {rel_c.z*100:+.2f})cm', flush=True)

print('EXPORT_AND_AUDIT_DONE', flush=True)
