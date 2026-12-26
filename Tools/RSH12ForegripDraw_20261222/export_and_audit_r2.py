"""Blender 5.1 headless exporter & 4-foregrip 1P runtime-mirror audit for RSH12ForegripDraw R2 (Reversed Holster).

Part 1:
  - Bakes 180 Hz A_RSH12_foregrip_draw (91 frames = 0.5000 s) onto SK_DW715_Manny (preserving WPN_Loader scale 0.0001).
  - Exports FBX to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R2/FBX/Animations/A_RSH12_foregrip_draw.fbx.
  - Saves editable master .blend to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R2/RSH12_ForegripDraw_R2.blend.
  - Writes D:/FPS3D/FPSGAME/Work/RSH12ForegripDraw_20261222/R2/curves.json for UE 5.8 import.

Part 2:
  - Opens ALL 4 RSh-12 foregrip neutral profile blends (vertical, canted, prism, angled HRX-8M),
    mounts the real SM_RSH12_{family}.fbx underbarrel foregrip mesh onto WPN_root,
    simulates the EXACT updated C++ FRevolverBasiliskFit::ETake::ForegripDraw algorithm across all 91 frames:
      * WPN_root: 100% reversed Basilisk holster arc + subtle heavy-iron settle
      * hand_r  : rigidly locked via FitArmFromNeutral + trigger-discipline index curl (0.300..0.435 s)
      * hand_l  : exact reversed-holster hand_l (0.000..0.185 s) -> smooth homing blend onto Neutral.Pose's
                  active foregrip SeatedL (0.185..0.360 s) with gentle outward-left clearance bow (+2.4 cm * sin(pi*u))
                  so fingers clear every foregrip shaft & HRX-8M aperture + crisp catch press @ 0.360 s!
      * GraspL  : relaxed 32% open during rise, wrapping smoothly onto exact Neutral.Pose foregrip wrap across 0.285..0.370 s!
  - Audits bone-length accuracy, twist continuity, shoulder/elbow clearance, 0.000 cm end seam,
    and renders 1P raised-camera contact sheets to F:/FPSGAMEData/ArtReviews/Weapons/RSH12ForegripDraw_20261222/R2/.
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

work_r2 = P.project / 'Work' / here.name / 'R2'
assets_r2 = P.production / 'SourceAssets' / 'Weapons' / here.name / 'R2'
review_r2 = P.production.parent / 'ArtReviews' / 'Weapons' / here.name / 'R2'

fbx_dir = assets_r2 / 'FBX' / 'Animations'
fbx_dir.mkdir(parents=True, exist_ok=True)
audit_dir = work_r2 / 'AuditFrames'
audit_dir.mkdir(parents=True, exist_ok=True)
review_r2.mkdir(parents=True, exist_ok=True)

rig_npz = np.load(P.r1_work / 'R2' / 'target.npz')
names = rig_npz['names'].tolist()
act_npz = np.load(work_r2 / 'Actions' / 'foregrip_draw.npz')
channels = act_npz['channels']
weights = act_npz['weights']
hz = int(round(float(act_npz['fps'])))
t_catch = float(act_npz['catch_contact'])
T = len(channels)
dur = (T - 1) / float(hz)


def bag_for(obj, name):
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type=obj.id_type, name=obj.name)
    return a, slot, a.layers.new('RSH12ForegripDrawR2').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)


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

    for name, loc, eul, eng, sz in [
        ('KeyLight',  (-0.22, -0.42, 0.44), (52, -18, -24), 28.0, 0.55),
        ('FillLight', ( 0.42, -0.28, 0.12), (75,  20,  48), 14.0, 0.50),
        ('RimLight',  ( 0.05, -0.85, 0.25), (105,  0,   0), 12.0, 0.40),
    ]:
        l = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
        sc.collection.objects.link(l)
        l.location = Vector(loc)
        l.rotation_euler = tuple(math.radians(a) for a in eul)
        l.data.energy = eng
        l.data.size = sz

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

# Record base clip's WPN_root, hand_l, and right-index transforms across all 91 frames
# (exact mirror of what FRevolverBasiliskFit::ETake::ForegripDraw receives in Output.Pose!)
base_wp_mats = []
base_hl_mats = []
base_ik_hl_mats = []
base_r_index_locs = []
r_index_names = ['index_01_r', 'index_02_r', 'index_03_r']
for f in range(T):
    sc.frame_set(f)
    bpy.context.view_layer.update()
    base_wp_mats.append(rig.pose.bones['WPN_root'].matrix.copy())
    base_hl_mats.append(rig.pose.bones['hand_l'].matrix.copy())
    base_ik_hl_mats.append(rig.pose.bones['ik_hand_l'].matrix.copy())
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

master_blend = assets_r2 / 'RSH12_ForegripDraw_R2.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
print(f'FBX_EXPORTED_R2 {P.clip_name}: frames={T} ({dur:.4f}s) size={out_fbx.stat().st_size}B master={master_blend}', flush=True)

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
(work_r2 / 'curves.json').write_text(json.dumps(curves_payload, indent=2), encoding='utf8')


# ===========================================================================
# PART 2: Exact Runtime Mirror (Reversed Holster ForegripDraw) Across ALL 4 Foregrip Families
# ===========================================================================
models_meta = json.loads((P.rsh12_foregrip_dir / 'models.json').read_text(encoding='utf8'))
rsh_authoring = json.loads((P.project / 'SourceAssets' / 'RSH12Speedloader20261003' / 'Single' / 'authoring.json').read_text(encoding='utf8'))
alignment = Matrix(rsh_authoring['alignment'])


def smooth01(x):
    x = max(0.0, min(1.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def damped_imp(t_val, t0, amp, freq_hz, damp, max_dur):
    dt = t_val - t0
    if dt <= 0.0 or dt >= max_dur:
        return 0.0
    rise = smooth01(dt / 0.010)
    taper = 1.0 - smooth01((dt - max_dur * 0.55) / max(1e-4, max_dur * 0.45))
    return amp * rise * taper * math.exp(-damp * dt) * math.sin(2.0 * math.pi * freq_hz * dt)


def project_perp(v, axis):
    return v - axis * v.dot(axis)


def ortho_frame(direction, normal):
    x = direction.normalized()
    y = project_perp(normal, x)
    if y.length < 1e-7:
        fb = Vector((0.0, 0.0, 1.0)) if abs(x.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        y = project_perp(fb, x)
    y.normalize()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed().to_quaternion()


def fit_arm_from_neutral(pose_world, neutral_world, side, target_hand):
    cl_n, up_n, lo_n, ha_n = f'clavicle_{side}', f'upperarm_{side}', f'lowerarm_{side}', f'hand_{side}'
    n_cl, n_up, n_lo, n_ha = neutral_world[cl_n], neutral_world[up_n], neutral_world[lo_n], neutral_world[ha_n]
    sh0, el0, w0 = n_up.translation.copy(), n_lo.translation.copy(), n_ha.translation.copy()
    upper0, lower0 = el0 - sh0, w0 - el0
    l1, l2 = upper0.length, lower0.length

    wrist = target_hand.translation.copy()
    dw = wrist - w0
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
    orig_axis = (w0 - sh0).normalized()
    axis = v_sw.normalized() if dist > 1e-6 else orig_axis
    sh_final = wrist - axis * span

    along = (l1 * l1 - l2 * l2 + span * span) / (2.0 * span)
    perp = math.sqrt(max(0.0, l1 * l1 - along * along))

    ref_pole = project_perp(upper0, orig_axis)
    if ref_pole.length < 1e-7:
        ref_pole = Vector((0.0, 0.0, -1.0))
    ref_pole.normalize()
    q_axis = orig_axis.rotation_difference(axis)
    pole = project_perp(q_axis @ ref_pole, axis).normalized()

    el_new = sh_final + axis * along + pole * perp
    upper_new, lower_new = el_new - sh_final, wrist - el_new

    normal0, normal_new = upper0.cross(lower0), upper_new.cross(lower_new)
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

    for k_t in ('01', '02'):
        tn = f'upperarm_twist_{k_t}_{side}'
        if tn in neutral_world:
            pose_world[tn] = m_up @ (n_up.inverted() @ neutral_world[tn])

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
    ordered, visited = [], set()
    def visit(b):
        if b.name in visited: return
        if b.parent: visit(b.parent)
        visited.add(b.name); ordered.append(b.name)
    for b in rig_obj.data.bones: visit(b)
    for bn in ordered:
        pb = rig_obj.pose.bones[bn]
        pb.rotation_mode = 'QUATERNION'
        if bn not in pose_world: continue
        target_m = pose_world[bn]
        if pb.parent:
            p_world = pose_world[pb.parent.name]
            local_rest = rig_obj.data.bones[pb.parent.name].matrix_local.inverted() @ rig_obj.data.bones[bn].matrix_local
            pb.matrix_basis = local_rest.inverted() @ (p_world.inverted() @ target_m)
        else:
            pb.matrix_basis = rig_obj.data.bones[bn].matrix_local.inverted() @ target_m
    bpy.context.view_layer.update()


cam_eye_m = Vector((0.046, -0.022, 0.018))
cam_rot_m = Matrix(((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)))
bottom_normal_m = (cam_rot_m.col[1].xyz - cam_rot_m.col[2].xyz * math.tan(math.radians(37.5))).normalized()

def frustum_h_cm(pt_m):
    return float((pt_m - cam_eye_m).dot(bottom_normal_m)) * 100.0


sequence_times = [
    ('01_t000_hidden',    0.000),
    ('02_t065_emerge',    0.065),
    ('03_t140_sweep',     0.140),
    ('04_t220_level',     0.220),
    ('05_t290_approach',  0.290),
    ('06_t345_catch',     0.345),
    ('07_t410_settle',    0.410),
    ('08_t500_idle',      dur),
]
compare_times = [
    ('approach_290', 0.290),
    ('catch_345',    0.345),
    ('idle_500',     dur),
]

audit_results = {}

for family in ('vertical', 'canted', 'prism', 'angled'):
    blend_path = P.rsh12_foregrip_dir / 'Profiles' / f'RSH12_{family}_Editable.blend'
    bpy.ops.wm.open_mainfile(filepath=str(blend_path), load_ui=False)
    sc = bpy.context.scene
    rig_rsh = bpy.data.objects['SK_DW715_Manny']
    bpy.context.view_layer.update()

    fg_fbx = P.rsh12_foregrip_dir / 'Exports' / f'SM_RSH12_{family}.fbx'
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fg_fbx))
    fg_objs = [o for o in bpy.data.objects if o not in before_objs and o.type == 'MESH']
    mount_m = Matrix(models_meta['parts'][family]['mount'])
    wp_to_fg = alignment @ mount_m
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

    neutral_world = {pb.name: pb.matrix.copy() for pb in rig_rsh.pose.bones}
    idle_gun = neutral_world['WPN_root'].copy()
    idle_gun_inv = idle_gun.inverted()

    neutral_local = {}
    for pb in rig_rsh.pose.bones:
        neutral_local[pb.name] = (neutral_world[pb.parent.name].inverted() @ neutral_world[pb.name]) if pb.parent else neutral_world[pb.name].copy()
    rest_local = {}
    for b in rig_rsh.data.bones:
        rest_local[b.name] = (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local.copy()

    all_bones_ordered, seen_b = [], set()
    def _vis(b):
        if b.name in seen_b: return
        if b.parent: _vis(b.parent)
        seen_b.add(b.name); all_bones_ordered.append(b.name)
    for b in rig_rsh.data.bones: _vis(b)

    setup_1p_stage(sc)

    max_err_r = max_err_l = 0.0
    max_sh_h_r = max_sh_h_l = max_el_h_r = max_el_h_l = -999.0
    twists_l, twists_r = [], []
    end_seam_pos_cm = end_seam_rot_deg = 0.0

    render_map = {}
    if family == 'vertical':
        for tag, ts in sequence_times:
            render_map.setdefault(min(T - 1, round(ts * hz)), []).append(f'seq_{tag}')
    for tag, ts in compare_times:
        render_map.setdefault(min(T - 1, round(ts * hz)), []).append(f'cmp_{family}_{tag}')

    for f in range(T):
        t_val = f / float(hz)
        gun_m = base_wp_mats[f]
        gun_delta = gun_m @ idle_gun_inv

        pose_w = {bn: m.copy() for bn, m in neutral_world.items()}
        for bn in all_bones_ordered:
            if bn == 'WPN_root':
                pose_w[bn] = gun_m.copy()
            elif bn.startswith('WPN_') or bn == 'ik_hand_gun':
                pose_w[bn] = gun_delta @ neutral_world[bn]
        if 'WPN_Loader' in pose_w:
            pose_w['WPN_Loader'] = Matrix.LocRotScale(
                pose_w['WPN_Loader'].translation, pose_w['WPN_Loader'].to_quaternion(), Vector((0.0001, 0.0001, 0.0001))
            )

        # Right arm locked rigidly to WPN_root
        hand_r_target = gun_delta @ neutral_world['hand_r']
        err_r, tw_r = fit_arm_from_neutral(pose_w, neutral_world, 'r', hand_r_target)
        max_err_r = max(max_err_r, err_r)
        twists_r.append(tw_r)

        idx_curl = smooth01((t_val - 0.285) / (0.430 - 0.285))
        for bn in all_bones_ordered:
            pb = rig_rsh.pose.bones[bn]
            if not pb.parent or not bn.endswith('_r'):
                continue
            if bn in r_index_names:
                q_cur = base_r_index_locs[f][bn].to_quaternion().slerp(neutral_local[bn].to_quaternion(), idx_curl)
                pose_w[bn] = pose_w[pb.parent.name] @ Matrix.LocRotScale(neutral_local[bn].translation, q_cur, neutral_local[bn].to_scale())
            elif bn.startswith(('thumb', 'index', 'middle', 'ring', 'pinky')):
                pose_w[bn] = pose_w[pb.parent.name] @ neutral_local[bn]

        # Left hand: EXACT coordinate-invariant relative reversed-holster transport onto active foregrip SeatedL!
        #   - pos_off_w = raw_hl - expected_donor_hl (exact reversed-holster separation vector, 0.000 at idle!)
        #   - rot_delta_w = raw_hl.rot * expected_donor_hl.rot.inv() (small natural drop rotation, NEVER -153 deg!)
        #   - Applied cleanly onto Neutral.Pose's active foregrip SeatedL + subtle outward-left clearance bow (+2.2 cm)
        #     so fingers wrap cleanly AROUND vertical/canted/prism/angled HRX-8M without wrist pinch or shaft clipping!
        raw_hl = base_hl_mats[f]
        exp_hl = base_ik_hl_mats[f]
        seated_hl = gun_delta @ neutral_world['hand_l']
        pos_off_w = raw_hl.translation - exp_hl.translation
        rot_delta_w = (raw_hl.to_quaternion() @ exp_hl.to_quaternion().inverted()).normalized()
        if rot_delta_w.w < 0.0:
            rot_delta_w = -rot_delta_w
        rot_soft_w = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(rot_delta_w, 0.42).normalized()

        # Outward-left bow peaks during final approach (0.20..0.345 s) then hits 0.000 at catch lock
        app_u = smooth01((t_val - 0.160) / (t_catch - 0.160))
        bow_out = math.sin(math.pi * app_u) * (1.0 - 0.20 * app_u)
        catch_press = damped_imp(t_val, t_catch, 0.22, 14.0, 24.0, 0.125)
        gun_q = gun_m.to_quaternion()
        extra_off_m = gun_q @ (Vector((+0.022, +0.004, -0.008)) * bow_out + Vector((-0.0018, -0.0010, +0.0024)) * catch_press)

        hl_pos = seated_hl.translation + pos_off_w + extra_off_m
        hl_rot = (rot_soft_w @ seated_hl.to_quaternion()).normalized()
        hand_l_target = Matrix.LocRotScale(hl_pos, hl_rot, seated_hl.to_scale())

        err_l, tw_l = fit_arm_from_neutral(pose_w, neutral_world, 'l', hand_l_target)
        max_err_l = max(max_err_l, err_l)
        twists_l.append(tw_l)

        # Left fingers: open 32% toward ref during sweep, smoothly wrapping shut across 0.265..0.355 s
        l_close = smooth01((t_val - 0.265) / (0.355 - 0.265))
        for bn in all_bones_ordered:
            pb = rig_rsh.pose.bones[bn]
            if not pb.parent or not bn.endswith('_l'):
                continue
            if bn.startswith(('thumb', 'index', 'middle', 'ring', 'pinky')):
                q_seat = neutral_local[bn].to_quaternion()
                q_open = q_seat.slerp(rest_local[bn].to_quaternion(), 0.32)
                q_cur = q_open.slerp(q_seat, l_close)
                pose_w[bn] = pose_w[pb.parent.name] @ Matrix.LocRotScale(neutral_local[bn].translation, q_cur, neutral_local[bn].to_scale())

        max_sh_h_r = max(max_sh_h_r, frustum_h_cm(pose_w['upperarm_r'].translation))
        max_sh_h_l = max(max_sh_h_l, frustum_h_cm(pose_w['upperarm_l'].translation))
        max_el_h_r = max(max_el_h_r, frustum_h_cm(pose_w['lowerarm_r'].translation))
        max_el_h_l = max(max_el_h_l, frustum_h_cm(pose_w['lowerarm_l'].translation))

        if f == T - 1:
            for bn in pose_w:
                if bn == 'WPN_Loader': continue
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
    audit_results[family] = dict(
        bone_len_err_pct=dict(r=round(max_err_r, 6), l=round(max_err_l, 6)),
        shoulder_max_h_cm=dict(r=round(max_sh_h_r, 2), l=round(max_sh_h_l, 2)),
        elbow_max_h_cm=dict(r=round(max_el_h_r, 2), l=round(max_el_h_l, 2)),
        left_twist_delta_deg_range=[round(float(min(twists_l)), 2), round(float(max(twists_l)), 2)],
        max_twist_step_deg=dict(r=round(tw_jump_r, 3), l=round(tw_jump_l, 3)),
        end_seam_cm=round(end_seam_pos_cm, 5),
        end_seam_deg=round(end_seam_rot_deg, 5),
    )
    print(
        f'FOREGRIP_AUDIT_R2 {family:8s}: err=(R:{max_err_r:.5f}%, L:{max_err_l:.5f}%) '
        f'shH=(R:{max_sh_h_r:+.1f}, L:{max_sh_h_l:+.1f}) elH=(R:{max_el_h_r:+.1f}, L:{max_el_h_l:+.1f}) '
        f'twL={audit_results[family]["left_twist_delta_deg_range"]} maxStep={tw_jump_l:.2f}deg '
        f'endSeam=({end_seam_pos_cm:.5f}cm, {end_seam_rot_deg:.4f}deg)',
        flush=True,
    )

(work_r2 / 'foregrip_audit.json').write_text(json.dumps(audit_results, indent=2), encoding='utf8')
print('EXPORT_AND_4FOREGRIP_AUDIT_R2_DONE', flush=True)
