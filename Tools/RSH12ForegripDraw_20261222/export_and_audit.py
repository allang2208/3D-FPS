"""Blender 5.1 headless exporter & 4-foregrip 1P runtime-mirror audit for RSH12ForegripDraw_20261222 R1.

Part 1:
  - Bakes 180 Hz A_RSH12_foregrip_draw onto SK_DW715_Manny (preserving WPN_Loader scale 0.0001).
  - Exports FBX to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R1/FBX/Animations/A_RSH12_foregrip_draw.fbx.
  - Saves clean editable master .blend to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R1/RSH12_ForegripDraw_R1.blend.
  - Writes D:/FPS3D/FPSGAME/Work/RSH12ForegripDraw_20261222/R1/curves.json for UE 5.8 import.

Part 2:
  - Opens each of the 4 RSh-12 foregrip neutral profile blends (vertical, canted, prism, angled HRX-8M),
    mounts the real SM_RSH12_{family}.fbx underbarrel foregrip mesh onto WPN_root,
    simulates the EXACT FRevolverBasiliskFit::ETake::ForegripDraw C++ runtime algorithm across all 121 frames,
    verifies bone-length precision, twist continuity, frustum clearance, and 0.000 cm end seam,
    and renders 1P raised-camera frames (-2.2, 4.6, -1.8 cm, 75 deg VFOV) for contact sheet review.
"""
from pathlib import Path
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

fbx_dir = P.assets / 'FBX' / 'Animations'
fbx_dir.mkdir(parents=True, exist_ok=True)
audit_dir = P.work / 'AuditFrames'
audit_dir.mkdir(parents=True, exist_ok=True)
P.review.mkdir(parents=True, exist_ok=True)

rig_npz = np.load(P.r1_work / 'target.npz')
names = rig_npz['names'].tolist()
act_npz = np.load(P.work / 'Actions' / 'foregrip_draw.npz')
channels = act_npz['channels']
weights = act_npz['weights']
hz = int(round(float(act_npz['fps'])))
t_catch = float(act_npz['catch_contact'])
T = len(channels)


def bag_for(obj, name):
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type=obj.id_type, name=obj.name)
    return a, slot, a.layers.new('RSH12ForegripDraw').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)


def add_curve(bag, path, idx, y):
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


def setup_1p_stage(sc):
    """Exact FPSGAME raised revolver hip 1P camera: RevolverHipViewmodelLocation = (-2.2, 4.6, -1.8) cm, 75 deg VFOV."""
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
        bg.inputs[0].default_value = (0.11, 0.13, 0.17, 1.0)
        bg.inputs[1].default_value = 0.72

    key_l = bpy.data.objects.new('KeyLight', bpy.data.lights.new('KeyLight', 'AREA'))
    sc.collection.objects.link(key_l)
    key_l.location = Vector((-0.22, -0.42, 0.44))
    key_l.rotation_euler = (math.radians(52), math.radians(-18), math.radians(-24))
    key_l.data.energy = 28.0
    key_l.data.size = 0.55

    fill_l = bpy.data.objects.new('FillLight', bpy.data.lights.new('FillLight', 'AREA'))
    sc.collection.objects.link(fill_l)
    fill_l.location = Vector((0.42, -0.28, 0.12))
    fill_l.rotation_euler = (math.radians(75), math.radians(20), math.radians(48))
    fill_l.data.energy = 14.0
    fill_l.data.size = 0.50

    rim_l = bpy.data.objects.new('RimLight', bpy.data.lights.new('RimLight', 'AREA'))
    sc.collection.objects.link(rim_l)
    rim_l.location = Vector((0.05, -0.85, 0.25))
    rim_l.rotation_euler = (math.radians(105), math.radians(0), math.radians(0))
    rim_l.data.energy = 12.0
    rim_l.data.size = 0.40

    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 800
    sc.render.resolution_y = 450
    sc.render.image_settings.file_format = 'PNG'
    sc.render.use_motion_blur = False
    return cam


# ===========================================================================
# PART 1: Export canonical 180 Hz FBX + editable master .blend + curves.json
# ===========================================================================
bpy.ops.wm.open_mainfile(filepath=str(P.dw715_blend), load_ui=False)
bpy.context.preferences.filepaths.save_version = 0

sc = bpy.context.scene
sc.render.fps = hz
sc.render.fps_base = 1.0
sc.frame_start = 0
sc.frame_end = T - 1

rig = bpy.data.objects['SK_DW715_Manny']
skin = bpy.data.objects['SK_Manny_Arms_Export']
gun_obs = [x for x in bpy.data.collections['DW715_LOW'].objects if x.type == 'MESH']
wanted = [rig, skin] + gun_obs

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

action, slot, bag = bag_for(rig, P.clip_name)
action.use_frame_range = True
action.frame_start = 0
action.frame_end = T - 1

for j, n in enumerate(names):
    pb = rig.pose.bones[n]
    for k, y in enumerate(channels[:, j].T):
        if k >= 7 and n != 'WPN_Loader':
            continue
        path, axis = ('location', k) if k < 3 else ('rotation_quaternion', k - 3) if k < 7 else ('scale', k - 7)
        add_curve(bag, pb.path_from_id(path), axis, y)

ad = rig.animation_data_create()
ad.action = action
ad.action_slot = slot
sc.frame_set(0)
bpy.context.view_layer.update()

# Record base clip's WPN_root world matrices & right-index local rotations across all 121 frames
# so Part 2 mirrors the exact runtime pose input that FRevolverBasiliskFit::ETake::ForegripDraw receives!
base_wp_mats = []
base_r_index_locs = []
r_index_names = ['index_01_r', 'index_02_r', 'index_03_r']
for f in range(T):
    sc.frame_set(f)
    bpy.context.view_layer.update()
    base_wp_mats.append(rig.pose.bones['WPN_root'].matrix.copy())
    idx_frame = {}
    for rn in r_index_names:
        pb = rig.pose.bones[rn]
        idx_frame[rn] = pb.parent.matrix.inverted() @ pb.matrix
    base_r_index_locs.append(idx_frame)

sc.frame_set(0)
bpy.context.view_layer.update()

# Export FBX
out_fbx = fbx_dir / f'{P.clip_name}.fbx'
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
res = bpy.ops.export_scene.fbx(
    filepath=str(out_fbx),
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
if 'FINISHED' not in res:
    raise RuntimeError(f'FBX export failed: {out_fbx}')

# Save clean editable master .blend on F: drive
master_blend = P.assets / 'RSH12_ForegripDraw_R1.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
print(f'FBX_EXPORTED {P.clip_name}: frames={T} ({(T-1)/float(hz):.4f}s) size={out_fbx.stat().st_size}B master={master_blend}', flush=True)

# Write curves.json for UE 5.8 headless import
curves_payload = {
    'fps': hz,
    'names': ['DW715_Index_Seat', 'DW715_Index_Press', 'DW715_Index_Cocked'],
    'clips': {
        P.clip_name: {
            'target_folder': P.ue_anim_folder,
            'weights': [[round(float(x), 6) for x in row] for row in weights.tolist()],
        }
    },
}
(P.work / 'curves.json').write_text(json.dumps(curves_payload, indent=2), encoding='utf8')


# ===========================================================================
# PART 2: Exact Runtime Simulation (FRevolverBasiliskFit::ETake::ForegripDraw)
#         & 1P Visual Audit Across ALL 4 Foregrip Families
# ===========================================================================
models_meta = json.loads((P.rsh12_foregrip_dir / 'models.json').read_text(encoding='utf8'))
rsh_authoring = json.loads((P.project / 'SourceAssets' / 'RSH12Speedloader20261003' / 'Single' / 'authoring.json').read_text(encoding='utf8'))
alignment = Matrix(rsh_authoring['alignment'])


def smooth01(x):
    x = max(0.0, min(1.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def quintic01(x):
    x = max(0.0, min(1.0, float(x)))
    return x * x * x * (10.0 + x * (-15.0 + 6.0 * x))


def damped_imp(t_val, t0, amp, freq_hz, damp, max_dur):
    dt = t_val - t0
    if dt <= 0.0 or dt >= max_dur:
        return 0.0
    rise = smooth01(dt / 0.010)
    taper = 1.0 - smooth01((dt - max_dur * 0.65) / max(1e-4, max_dur * 0.35))
    return amp * rise * taper * math.exp(-damp * dt) * math.sin(2.0 * math.pi * freq_hz * dt)


def project_perp(v, axis):
    return v - axis * v.dot(axis)


def ortho_frame(direction, normal):
    x = direction.normalized()
    y = project_perp(normal, x)
    if y.length < 1e-7:
        # fallback perpendicular
        fb = Vector((0.0, 0.0, 1.0)) if abs(x.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        y = project_perp(fb, x)
    y.normalize()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed().to_quaternion()


def fit_arm_from_neutral(pose_world, neutral_world, rest_world, side, target_hand):
    """Exact 1:1 mirror of C++ FRevolverBasiliskFit::FitArmFromNeutral.

    - Transports Neutral.Pose's OWN clavicle, upperarm, lowerarm, and flexion plane!
    - Preserves exact bone lengths (0.0000% stretch).
    - Redistributes incremental forearm twist delta onto lowerarm_twist_01 (0.95) & 02 (0.55),
      matching Neutral.Pose to 0.0000 cm / 0.0000 deg when target_hand == neutral_hand!
    """
    cl_n = f'clavicle_{side}'
    up_n = f'upperarm_{side}'
    lo_n = f'lowerarm_{side}'
    ha_n = f'hand_{side}'

    n_cl = neutral_world[cl_n]
    n_up = neutral_world[up_n]
    n_lo = neutral_world[lo_n]
    n_ha = neutral_world[ha_n]

    sh0 = n_up.translation.copy()
    el0 = n_lo.translation.copy()
    w0 = n_ha.translation.copy()
    upper0 = el0 - sh0
    lower0 = w0 - el0
    l1 = upper0.length
    l2 = lower0.length

    wrist = target_hand.translation.copy()
    dw = wrist - w0

    # Gentle clavicle/shoulder follow in armature space (meters in Blender; cm in UE)
    # Clamped in meters: [-0.05..0.05, -0.05..0.05, -0.095..0.025]
    sh_delta = Vector((
        max(-0.050, min(0.050, dw.x * 0.16)),
        max(-0.050, min(0.050, dw.y * 0.16)),
        max(-0.095, min(0.025, dw.z * 0.24)),
    ))
    sh_new = sh0 + sh_delta

    v_sw = wrist - sh_new
    dist = v_sw.length
    orig_span = (w0 - sh0).length
    max_span = max((l1 + l2) * 0.96, min((l1 + l2) * 0.999, orig_span))
    min_span = abs(l1 - l2) + 0.0035
    span = max(min_span, min(max_span, dist))
    axis = v_sw.normalized() if dist > 1e-6 else (w0 - sh0).normalized()
    sh_final = wrist - axis * span

    along = (l1 * l1 - l2 * l2 + span * span) / (2.0 * span)
    perp = math.sqrt(max(0.0, l1 * l1 - along * along))

    orig_axis = (w0 - sh0).normalized()
    ref_pole = project_perp(upper0, orig_axis)
    if ref_pole.length < 1e-7:
        ref_pole = Vector((0.0, 0.0, -1.0))
    ref_pole.normalize()
    q_axis = orig_axis.rotation_difference(axis)
    pole = project_perp(q_axis @ ref_pole, axis).normalized()

    el_new = sh_final + axis * along + pole * perp
    upper_new = el_new - sh_final
    lower_new = wrist - el_new

    normal0 = upper0.cross(lower0)
    normal_new = upper_new.cross(lower_new)
    if normal0.length < 1e-7 or normal_new.length < 1e-7:
        q_up_rot = upper0.normalized().rotation_difference(upper_new.normalized())
        q_lo_rot = lower0.normalized().rotation_difference(lower_new.normalized())
    else:
        q_up_rot = ortho_frame(upper_new, normal_new) @ ortho_frame(upper0, normal0).inverted()
        q_lo_rot = ortho_frame(lower_new, normal_new) @ ortho_frame(lower0, normal0).inverted()

    m_cl = n_cl.copy()
    m_cl.translation = n_cl.translation + (sh_final - sh0)
    m_up = Matrix.LocRotScale(sh_final, (q_up_rot @ n_up.to_quaternion()).normalized(), n_up.to_scale())
    m_lo = Matrix.LocRotScale(el_new, (q_lo_rot @ n_lo.to_quaternion()).normalized(), n_lo.to_scale())

    pose_world[cl_n] = m_cl
    pose_world[up_n] = m_up
    pose_world[lo_n] = m_lo
    pose_world[ha_n] = target_hand.copy()
    if f'ik_hand_{side}' in pose_world:
        pose_world[f'ik_hand_{side}'] = target_hand.copy()

    # Carry upperarm twists rigidly with upperarm
    for k_t in ('01', '02'):
        tn = f'upperarm_twist_{k_t}_{side}'
        if tn in neutral_world:
            pose_world[tn] = m_up @ (n_up.inverted() @ neutral_world[tn])

    # Incremental forearm twist redistribution (0.95 near wrist, 0.55 mid-forearm) relative to Neutral!
    # At idle (target_hand == n_ha, m_lo == n_lo), twist_delta == 0.0 -> EXACT 0.000 deg seam!
    lower_axis = lower_new.normalized()
    expected_hand_q = m_lo.to_quaternion() @ (n_lo.to_quaternion().inverted() @ n_ha.to_quaternion())
    diff_q = target_hand.to_quaternion() @ expected_hand_q.inverted()
    diff_q.normalize()
    twist_rad = 2.0 * math.atan2(Vector((diff_q.x, diff_q.y, diff_q.z)).dot(lower_axis), diff_q.w)
    twist_rad = (twist_rad + math.pi) % (2.0 * math.pi) - math.pi

    for k_t, share in (('01', 0.95), ('02', 0.55)):
        tn = f'lowerarm_twist_{k_t}_{side}'
        if tn in neutral_world:
            carried = m_lo @ (n_lo.inverted() @ neutral_world[tn])
            q_tw = Quaternion(lower_axis, twist_rad * share) @ carried.to_quaternion()
            pose_world[tn] = Matrix.LocRotScale(carried.translation, q_tw.normalized(), carried.to_scale())

    err_u = abs(upper_new.length - l1) / max(l1, 1e-6) * 100.0
    err_l = abs(lower_new.length - l2) / max(l2, 1e-6) * 100.0
    return max(err_u, err_l), math.degrees(twist_rad)


def apply_pose_world_to_rig(rig_obj, pose_world):
    """Apply world-space (armature-space) transforms to Blender pose bones in parent-first order."""
    ordered = []
    visited = set()

    def visit(b):
        if b.name in visited:
            return
        if b.parent:
            visit(b.parent)
        visited.add(b.name)
        ordered.append(b.name)

    for b in rig_obj.data.bones:
        visit(b)

    for bn in ordered:
        pb = rig_obj.pose.bones[bn]
        pb.rotation_mode = 'QUATERNION'
        if bn not in pose_world:
            continue
        target_m = pose_world[bn]
        if pb.parent:
            p_world = pose_world[pb.parent.name]
            p_rest = rig_obj.data.bones[pb.parent.name].matrix_local
            b_rest = rig_obj.data.bones[bn].matrix_local
            local_rest = p_rest.inverted() @ b_rest
            pb.matrix_basis = local_rest.inverted() @ (p_world.inverted() @ target_m)
        else:
            b_rest = rig_obj.data.bones[bn].matrix_local
            pb.matrix_basis = b_rest.inverted() @ target_m
    bpy.context.view_layer.update()


# Raised 1P bottom frustum plane in meters (matches game_camera.py)
cam_eye_m = Vector((0.046, -0.022, 0.018))
cam_rot_m = Matrix(((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)))
# cam_rot_m columns: col0=right(-X), col1=up(+Z), col2=back(+Y -> look is -col2 = -Y)
bottom_normal_m = (cam_rot_m.col[1].xyz - cam_rot_m.col[2].xyz * math.tan(math.radians(37.5))).normalized()


def frustum_h_cm(pt_m):
    return float((pt_m - cam_eye_m).dot(bottom_normal_m)) * 100.0


l_finger_names = [
    f'{d}_0{k}_l'
    for d in ('thumb', 'index', 'middle', 'ring', 'pinky')
    for k in (1, 2, 3)
]
r_grasp_names = [
    f'{d}_0{k}_r'
    for d in ('thumb', 'middle', 'ring', 'pinky')
    for k in (1, 2, 3)
]
# Add metacarpals if present
for side_c, lst in (('l', l_finger_names), ('r', r_grasp_names)):
    for mc in ('thumb_01', 'index_metacarpal', 'middle_metacarpal', 'ring_metacarpal', 'pinky_metacarpal'):
        nm = f'{mc}_{side_c}'
        if nm not in lst:
            lst.append(nm)

sequence_times = [
    ('01_t000_hidden', 0.000),
    ('02_t075_entry', 0.075),
    ('03_t120_surge', 0.120),
    ('04_t165_approach', 0.165),
    ('05_t215_catch_lock', 0.215),
    ('06_t275_rebound', 0.275),
    ('07_t350_dip', 0.350),
    ('08_t667_idle', P.DURATION),
]
compare_times = [
    ('pre_catch_155', 0.155),
    ('catch_lock_215', 0.215),
    ('idle_seam_667', P.DURATION),
]

audit_results = {}

for family in ('vertical', 'canted', 'prism', 'angled'):
    blend_path = P.rsh12_foregrip_dir / 'Profiles' / f'RSH12_{family}_Editable.blend'
    bpy.ops.wm.open_mainfile(filepath=str(blend_path), load_ui=False)
    sc = bpy.context.scene
    rig_rsh = bpy.data.objects['SK_DW715_Manny']
    bpy.context.view_layer.update()

    # Mount the real foregrip FBX onto WPN_root via alignment @ mount
    fg_fbx = P.rsh12_foregrip_dir / 'Exports' / f'SM_RSH12_{family}.fbx'
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fg_fbx))
    fg_objs = [o for o in bpy.data.objects if o not in before_objs and o.type == 'MESH']
    mount_m = Matrix(models_meta['parts'][family]['mount'])
    wp_to_fg = alignment @ mount_m
    # Give mounted foregrip a high-contrast tactical charcoal audit material (in-memory only!)
    # so foregrip-to-palm clearance and finger wrap read unmistakably in clay audit sheets.
    fg_mat = bpy.data.materials.new(f'AuditForegrip_{family}')
    fg_mat.use_nodes = True
    bsdf = fg_mat.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.045, 0.055, 0.070, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
        bsdf.inputs['Metallic'].default_value = 0.45
    for fg in fg_objs:
        fg.parent = None
        fg.data.materials.clear()
        fg.data.materials.append(fg_mat)

    # Capture exact Neutral.Pose (armature space) & Rest pose
    rest_world = {b.name: b.matrix_local.copy() for b in rig_rsh.data.bones}
    neutral_world = {pb.name: pb.matrix.copy() for pb in rig_rsh.pose.bones}
    idle_gun = neutral_world['WPN_root'].copy()
    idle_gun_inv = idle_gun.inverted()

    # Neutral local transforms for child bones
    neutral_local = {}
    for pb in rig_rsh.pose.bones:
        if pb.parent:
            neutral_local[pb.name] = neutral_world[pb.parent.name].inverted() @ neutral_world[pb.name]
        else:
            neutral_local[pb.name] = neutral_world[pb.name].copy()

    rest_local = {}
    for b in rig_rsh.data.bones:
        if b.parent:
            rest_local[b.name] = b.parent.matrix_local.inverted() @ b.matrix_local
        else:
            rest_local[b.name] = b.matrix_local.copy()

    # Precompute parent-first bone traversal
    all_bones_ordered = []
    seen_b = set()

    def _vis(b):
        if b.name in seen_b:
            return
        if b.parent:
            _vis(b.parent)
        seen_b.add(b.name)
        all_bones_ordered.append(b.name)

    for b in rig_rsh.data.bones:
        _vis(b)

    setup_1p_stage(sc)

    max_err_r = 0.0
    max_err_l = 0.0
    max_sh_h_r = -999.0
    max_sh_h_l = -999.0
    max_el_h_r = -999.0
    max_el_h_l = -999.0
    twists_l = []
    twists_r = []

    render_map = {}
    if family == 'vertical':
        for tag, ts in sequence_times:
            render_map.setdefault(min(T - 1, round(ts * hz)), []).append(f'seq_{tag}')
    for tag, ts in compare_times:
        render_map.setdefault(min(T - 1, round(ts * hz)), []).append(f'cmp_{family}_{tag}')

    end_seam_pos_cm = 0.0
    end_seam_rot_deg = 0.0

    for f in range(T):
        t_val = f / float(hz)
        # Gun world transform from authored 180 Hz clip
        gun_m = base_wp_mats[f]
        gun_delta = gun_m @ idle_gun_inv

        pose_w = {bn: m.copy() for bn, m in neutral_world.items()}
        # Transport WPN_root & all WPN_* children rigidly from Neutral.Pose (exact RSH-12 5-shot drum/crane/rounds)
        for bn in all_bones_ordered:
            if bn == 'WPN_root':
                pose_w[bn] = gun_m.copy()
            elif bn.startswith('WPN_') or bn == 'ik_hand_gun':
                pose_w[bn] = gun_delta @ neutral_world[bn]
        if 'WPN_Loader' in pose_w:
            pose_w['WPN_Loader'] = Matrix.LocRotScale(
                pose_w['WPN_Loader'].translation,
                pose_w['WPN_Loader'].to_quaternion(),
                Vector((0.0001, 0.0001, 0.0001)),
            )

        # Right hand locked rigidly to gun via Neutral.Pose
        hand_r_target = gun_delta @ neutral_world['hand_r']
        err_r, tw_r = fit_arm_from_neutral(pose_w, neutral_world, rest_world, 'r', hand_r_target)
        max_err_r = max(max_err_r, err_r)
        twists_r.append(tw_r)

        # Right fingers: Grasp from Neutral, IndexR curls from safe discipline -> Neutral across 0.34..0.53 s
        idx_curl = smooth01((t_val - 0.340) / (0.530 - 0.340))
        for bn in all_bones_ordered:
            pb = rig_rsh.pose.bones[bn]
            if not pb.parent or not bn.endswith('_r'):
                continue
            if bn in r_index_names:
                q_safe = base_r_index_locs[f][bn].to_quaternion()
                q_idle = neutral_local[bn].to_quaternion()
                q_cur = q_safe.slerp(q_idle, idx_curl)
                loc_m = Matrix.LocRotScale(neutral_local[bn].translation, q_cur, neutral_local[bn].to_scale())
                pose_w[bn] = pose_w[pb.parent.name] @ loc_m
            elif bn.startswith(('thumb', 'index', 'middle', 'ring', 'pinky')):
                pose_w[bn] = pose_w[pb.parent.name] @ neutral_local[bn]

        # Left hand: EXACT active foregrip seated target + staggered visible left-below-rear approach + catch press!
        # In Blender gun space (+X=left, -Y=forward, +Z=up):
        #   +7.2 cm LEFT (+X), +4.0 cm REAR (+Y), -7.2 cm BELOW (-Z) -> clear visible whip-in interception!
        u_app = max(0.0, min(1.0, (t_val - 0.075) / (t_catch - 0.075)))
        approach_u = 1.0 - smooth01(u_app ** 1.45)
        catch_press = damped_imp(t_val, t_catch, 0.30, 15.0, 22.0, 0.16)
        local_off_m = (
            Vector((+0.072, +0.040, -0.072)) * approach_u
            + Vector((-0.0022, -0.0014, +0.0034)) * catch_press
        )
        local_rot_q = Euler((
            math.radians(+15.0 * approach_u),
            math.radians(-10.0 * approach_u),
            math.radians(-7.0 * approach_u),
        ), 'XYZ').to_quaternion()

        seated_hl = gun_delta @ neutral_world['hand_l']
        gun_q = gun_m.to_quaternion()
        hl_pos = seated_hl.translation + (gun_q @ local_off_m)
        hl_rot = ((gun_q @ local_rot_q @ gun_q.inverted()) @ seated_hl.to_quaternion()).normalized()
        hand_l_target = Matrix.LocRotScale(hl_pos, hl_rot, seated_hl.to_scale())

        err_l, tw_l = fit_arm_from_neutral(pose_w, neutral_world, rest_world, 'l', hand_l_target)
        max_err_l = max(max_err_l, err_l)
        twists_l.append(tw_l)

        # Left fingers: open 36% toward ref pose before catch, snapping shut onto exact foregrip wrap across 0.150..0.228 s
        l_close = smooth01((t_val - 0.150) / (0.228 - 0.150))
        for bn in all_bones_ordered:
            pb = rig_rsh.pose.bones[bn]
            if not pb.parent or not bn.endswith('_l'):
                continue
            if bn.startswith(('thumb', 'index', 'middle', 'ring', 'pinky')):
                q_seat = neutral_local[bn].to_quaternion()
                q_open = q_seat.slerp(rest_local[bn].to_quaternion(), 0.36)
                q_cur = q_open.slerp(q_seat, l_close)
                loc_m = Matrix.LocRotScale(neutral_local[bn].translation, q_cur, neutral_local[bn].to_scale())
                pose_w[bn] = pose_w[pb.parent.name] @ loc_m

        max_sh_h_r = max(max_sh_h_r, frustum_h_cm(pose_w['upperarm_r'].translation))
        max_sh_h_l = max(max_sh_h_l, frustum_h_cm(pose_w['upperarm_l'].translation))
        max_el_h_r = max(max_el_h_r, frustum_h_cm(pose_w['lowerarm_r'].translation))
        max_el_h_l = max(max_el_h_l, frustum_h_cm(pose_w['lowerarm_l'].translation))

        if f == T - 1:
            for bn in pose_w:
                if bn == 'WPN_Loader':
                    continue
                dp = (pose_w[bn].translation - neutral_world[bn].translation).length * 100.0
                dq = pose_w[bn].to_quaternion().rotation_difference(neutral_world[bn].to_quaternion()).angle
                end_seam_pos_cm = max(end_seam_pos_cm, dp)
                end_seam_rot_deg = max(end_seam_rot_deg, math.degrees(dq))

        if f in render_map:
            apply_pose_world_to_rig(rig_rsh, pose_w)
            fg_world = rig_rsh.matrix_world @ pose_w['WPN_root'] @ wp_to_fg
            for fg in fg_objs:
                fg.matrix_world = fg_world
            bpy.context.view_layer.update()
            for fname in render_map[f]:
                sc.render.filepath = str(audit_dir / f'{fname}.png')
                bpy.ops.render.render(write_still=True)

    tw_jump_l = float(np.abs(np.diff(twists_l)).max()) if len(twists_l) > 1 else 0.0
    tw_jump_r = float(np.abs(np.diff(twists_r)).max()) if len(twists_r) > 1 else 0.0
    tw_range_l = [round(float(min(twists_l)), 2), round(float(max(twists_l)), 2)]
    audit_results[family] = dict(
        bone_len_err_pct=dict(r=round(max_err_r, 6), l=round(max_err_l, 6)),
        shoulder_max_h_cm=dict(r=round(max_sh_h_r, 2), l=round(max_sh_h_l, 2)),
        elbow_max_h_cm=dict(r=round(max_el_h_r, 2), l=round(max_el_h_l, 2)),
        left_twist_delta_deg_range=tw_range_l,
        max_twist_step_deg=dict(r=round(tw_jump_r, 3), l=round(tw_jump_l, 3)),
        end_seam_cm=round(end_seam_pos_cm, 5),
        end_seam_deg=round(end_seam_rot_deg, 5),
    )
    print(
        f'FOREGRIP_AUDIT {family:8s}: err=(R:{max_err_r:.5f}%, L:{max_err_l:.5f}%) '
        f'shH=(R:{max_sh_h_r:+.1f}, L:{max_sh_h_l:+.1f}) elH=(R:{max_el_h_r:+.1f}, L:{max_el_h_l:+.1f}) '
        f'twL={tw_range_l} maxStep={tw_jump_l:.2f}deg endSeam=({end_seam_pos_cm:.5f}cm, {end_seam_rot_deg:.4f}deg)',
        flush=True,
    )

(P.work / 'foregrip_audit.json').write_text(json.dumps(audit_results, indent=2), encoding='utf8')
print('EXPORT_AND_4FOREGRIP_AUDIT_DONE', flush=True)
