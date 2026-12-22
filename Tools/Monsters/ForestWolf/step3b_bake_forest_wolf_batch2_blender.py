"""Stage 3 Step 3b (Batch 2): Bake all 17 ForestWolf Combat, Turning & Reaction clips on SKEL_CanineMaster,
simulate 480Hz Verlet canine tail physics (periodic for loops, forward-settled for one-shots, floor-settled
for Death, centrifugal counter-swing for Turns), export 17 60fps UE 5.8 FBXs, and render 2 Cycles OptiX
keyframe contact sheets covering all 17 clips!

Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/A_ForestWolf_<17 clips>.fbx
  - F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/step3_batch2_manifest.json
  - F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims/ForestWolf_Batch2_ContactSheet_{A,B}.png
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
PROD_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims")
SOLVED_NPZ   = PROD_DIR / "canine_solved_batch2.npz"

for d in (ANIM_DIR, PROD_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)

FPS = 60


class WolfRigBaker:
    def __init__(self, arm_obj: bpy.types.Object):
        self.arm = arm_obj
        self.rest_head: dict[str, Vector] = {}
        self.rest_tail: dict[str, Vector] = {}
        self.rest_rot: dict[str, Quaternion] = {}
        for b in arm_obj.data.bones:
            self.rest_head[b.name] = b.head_local.copy()
            self.rest_tail[b.name] = b.tail_local.copy()
            self.rest_rot[b.name] = b.matrix_local.to_quaternion()

        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm_obj.pose.bones:
            for c in list(pb.constraints):
                pb.constraints.remove(c)
            pb.rotation_mode = "QUATERNION"

    def reset_pose(self):
        for pb in self.arm.pose.bones:
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.scale = Vector((1.0, 1.0, 1.0))


def snapshot_pose(arm_obj: bpy.types.Object) -> dict[str, tuple[Vector, Quaternion]]:
    return {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in arm_obj.pose.bones}


def apply_solved_frame(arm_obj: bpy.types.Object, clip_name: str, npz_data: dict, fi: int):
    prefix = f"{clip_name}__"
    loc_key = f"{prefix}pelvis__loc"
    if loc_key in npz_data:
        v = npz_data[loc_key][fi]
        arm_obj.pose.bones["pelvis"].location = Vector((float(v[0]), float(v[1]), float(v[2])))
    for key, arr in npz_data.items():
        if key.startswith(prefix) and key.endswith("__quat"):
            bname = key[len(prefix):-len("__quat")]
            pb = arm_obj.pose.bones.get(bname)
            if pb is not None:
                q = arr[fi]
                pb.rotation_quaternion = Quaternion((float(q[0]), float(q[1]), float(q[2]), float(q[3])))


def simulate_wolf_tail_480hz_v2(
    baker: WolfRigBaker,
    num_frames: int,
    key_poses: list[dict],
    loop: bool,
    carriage_pitch_deg: float,
    tip_curl_deg: float,
    spring_k: float,
    drag_rate: float,
    wind_y_cms2: float,
    sway_amp_cms2: float,
    sway_freq_hz: float,
    sway_bias_x_cms2: float = 0.0,
    floor_z_cm: float = 8.0,
    is_death: bool = False,
):
    """480Hz Verlet canine tail simulator: periodic warm-up for loops, static start for one-shots, ground flop for Death."""
    arm = baker.arm
    bnames = ["tail_01", "tail_02", "tail_03", "tail_04"]
    nseg = 4
    substeps = 8
    dt = 1.0 / float(FPS * substeps)
    drag = math.exp(-drag_rate * dt)
    gravity = Vector((0.0, 0.0, -540.0))

    rest_pts = [baker.rest_head[bn].copy() for bn in bnames]
    rest_pts.append(baker.rest_tail["tail_04"].copy())
    lens = [(rest_pts[k + 1] - rest_pts[k]).length for k in range(nseg)]
    seg_rest_dirs = [(rest_pts[k + 1] - rest_pts[k]).normalized() for k in range(nseg)]

    pel_rest_inv = arm.data.bones["pelvis"].matrix_local.inverted()
    pel_rest_rot_inv = arm.data.bones["pelvis"].matrix_local.to_3x3().inverted()
    anc_local = pel_rest_inv @ rest_pts[0]

    target_dirs_pel_local = []
    for k in range(nseg):
        frac = k / float(max(nseg - 1, 1))
        ang_rad = math.radians(carriage_pitch_deg + tip_curl_deg * (frac ** 1.3))
        d_world_ref = Vector((0.0, math.cos(ang_rad), math.sin(ang_rad))).normalized()
        target_dirs_pel_local.append((pel_rest_rot_inv @ d_world_ref).normalized())

    pel_mats: list[Matrix] = []
    for f in range(num_frames):
        snap = key_poses[f]
        for bn, (loc, q) in snap.items():
            pb = arm.pose.bones[bn]
            pb.location = loc
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()
        pel_mats.append(arm.pose.bones["pelvis"].matrix.copy())

    m0 = pel_mats[0]
    p0 = m0 @ anc_local
    pos = [p0.copy()]
    cur = p0.copy()
    for k in range(nseg):
        dw = (m0.to_3x3() @ target_dirs_pel_local[k]).normalized()
        cur = cur + dw * lens[k]
        pos.append(cur.copy())
    prev = [p.copy() for p in pos]

    recorded_dirs: list[list[Vector]] = [[] for _ in range(num_frames)]
    n_passes = 3 if loop else 1
    sim_t = 0.0

    for p_idx in range(n_passes):
        for f in range(num_frames):
            f_next = ((f + 1) % num_frames) if loop else min(f + 1, num_frames - 1)
            m_a = pel_mats[f]
            m_b = pel_mats[f_next]
            qa, qb = m_a.to_quaternion(), m_b.to_quaternion()
            if qa.dot(qb) < 0.0:
                qb = -qb
            ta, tb = m_a.translation, m_b.translation
            u_frame = f / float(max(num_frames - 1, 1))

            for sub in range(substeps):
                alpha = sub / float(substeps)
                sim_t += dt
                qm = qa.slerp(qb, alpha)
                tm = ta.lerp(tb, alpha)
                m_cur = Matrix.Translation(tm) @ qm.to_matrix().to_4x4()

                anc = m_cur @ anc_local
                pos[0] = anc.copy()
                prev[0] = anc.copy()

                # On Death, muscular tail tone fades cleanly to 0 after u=0.55 so tail flops peacefully on ground!
                tone = max(0.08, 1.0 - 1.35 * max(0.0, u_frame - 0.18)) if is_death else 1.0
                drag_eff = math.exp(-(drag_rate + (22.0 if (is_death and u_frame > 0.60) else 0.0)) * dt)

                tgt_pts = [anc.copy()]
                t_cur = anc.copy()
                for k in range(nseg):
                    frac_k = k / float(max(nseg - 1, 1))
                    ang_rad = math.radians(carriage_pitch_deg + tip_curl_deg * (frac_k ** 1.3))
                    dw_world = Vector((0.0, math.cos(ang_rad), math.sin(ang_rad))).normalized()
                    dw_pel = (m_cur.to_3x3() @ target_dirs_pel_local[k]).normalized()
                    w_pel_follow = 0.35 if (wind_y_cms2 > 350.0 or is_death) else 0.72
                    dw = dw_world.lerp(dw_pel, w_pel_follow).normalized()
                    t_cur = t_cur + dw * lens[k]
                    tgt_pts.append(t_cur.copy())

                for k in range(1, nseg + 1):
                    frac = k / float(nseg)
                    p_now = pos[k]
                    vel = (p_now - prev[k]) * drag_eff
                    k_eff = spring_k * tone * (1.25 - 0.55 * frac)
                    f_spring = (tgt_pts[k] - p_now) * k_eff
                    sway_x = (
                        sway_bias_x_cms2 * (0.35 + 0.65 * frac)
                        + sway_amp_cms2 * tone * frac * math.sin(2.0 * math.pi * sway_freq_hz * sim_t - 0.55 * k)
                    )
                    f_wind = Vector((sway_x, wind_y_cms2 * (0.4 + 0.6 * frac), 0.0))
                    p_new = p_now + vel + (gravity + f_spring + f_wind) * (dt * dt)
                    if p_new.z < floor_z_cm:
                        p_new.z = floor_z_cm
                    prev[k] = p_now.copy()
                    pos[k] = p_new

                for _ in range(5):
                    pos[0] = anc.copy()
                    for k in range(1, nseg + 1):
                        d = pos[k] - pos[k - 1]
                        L = d.length
                        if L > 1e-5:
                            pos[k] = pos[k - 1] + d * (lens[k - 1] / L)
                        if (not is_death) and (pos[k].y < pos[k - 1].y + 1.2):
                            pos[k].y = pos[k - 1].y + 1.2
                            d2 = pos[k] - pos[k - 1]
                            if d2.length > 1e-5:
                                pos[k] = pos[k - 1] + d2 * (lens[k - 1] / d2.length)
                        if pos[k].z < floor_z_cm:
                            pos[k].z = floor_z_cm

            if p_idx == n_passes - 1:
                recorded_dirs[f] = [(pos[k + 1] - pos[k]).normalized() for k in range(nseg)]

    for f in range(num_frames):
        snap = key_poses[f]
        for bn, (loc, q) in snap.items():
            pb = arm.pose.bones[bn]
            pb.location = loc
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()

        par_delta = (arm.pose.bones["pelvis"].matrix.to_3x3() @ pel_rest_rot_inv).to_quaternion()
        for k, bn in enumerate(bnames):
            cur_zero_dir = (par_delta @ seg_rest_dirs[k]).normalized()
            desired_dir = recorded_dirs[f][k]
            q_swing_w = cur_zero_dir.rotation_difference(desired_dir)
            base_q = par_delta @ baker.rest_rot[bn]
            q_loc = base_q.inverted() @ q_swing_w @ base_q
            q_loc.normalize()
            snap[bn] = (Vector((0.0, 0.0, 0.0)), q_loc)
            par_delta = q_swing_w @ par_delta


def bake_and_export_clip(
    baker: WolfRigBaker,
    npz_data: dict,
    clip_name: str,
    num_frames: int,
    speed_cms: float,
    loop: bool,
    tail_cfg: dict,
) -> tuple[dict, list[dict]]:
    arm = baker.arm
    key_poses: list[dict] = []
    for f in range(num_frames):
        baker.reset_pose()
        apply_solved_frame(arm, clip_name, npz_data, f)
        bpy.context.view_layer.update()
        key_poses.append(snapshot_pose(arm))

    simulate_wolf_tail_480hz_v2(baker, num_frames, key_poses, loop=loop, **tail_cfg)

    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    # Loops close seamlessly with frame num_frames == frame 0; one-shots end at num_frames - 1!
    export_end = num_frames if loop else (num_frames - 1)
    scene.frame_end = export_end

    paw_min_z = {"FL": 1e9, "FR": 1e9, "HL": 1e9, "HR": 1e9}
    tail_min_z = 1e9

    for f in range(export_end + 1):
        src_f = (f % num_frames) if loop else min(f, num_frames - 1)
        snap = key_poses[src_f]
        scene.frame_set(f)
        for bn, (loc, q) in snap.items():
            pb = arm.pose.bones[bn]
            pb.location = loc
            pb.rotation_quaternion = q
            if bn == "pelvis":
                pb.keyframe_insert(data_path="location", frame=f)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
        if f < num_frames:
            bpy.context.view_layer.update()
            for pk, bn in (("FL", "front_toe_l"), ("FR", "front_toe_r"), ("HL", "rear_toe_l"), ("HR", "rear_toe_r")):
                paw_min_z[pk] = min(paw_min_z[pk], float(arm.pose.bones[bn].tail.z))
            tail_min_z = min(tail_min_z, float(arm.pose.bones["tail_04"].tail.z))

    out_fbx = ANIM_DIR / f"{clip_name}.fbx"
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm

    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        armature_nodetype="NULL",
    )
    bpy.ops.object.mode_set(mode="POSE")
    bpy.data.actions.remove(act)

    dur_s = round((num_frames if loop else (num_frames - 1)) / float(FPS), 3)
    info = {
        "clip": clip_name,
        "frames": num_frames,
        "duration_s": dur_s,
        "speed_cms": speed_cms,
        "loop": loop,
        "fbx": str(out_fbx),
        "fbx_kb": round(out_fbx.stat().st_size / 1024.0, 1),
        "paw_bone_min_z_cm": {k: round(v, 2) for k, v in paw_min_z.items()},
        "tail_min_z_cm": round(tail_min_z, 2),
    }
    print(
        f"[Exported B2] {clip_name:30s} {num_frames:3d}f ({dur_s:.2f}s, {'LOOP' if loop else 'ONCE'}) "
        f"tailMinZ={info['tail_min_z_cm']:4.1f}cm -> {out_fbx.name} ({info['fbx_kb']:.1f} KB)",
        flush=True,
    )
    return info, key_poses


def render_contact_sheets(arm_obj: bpy.types.Object, all_poses: dict[str, list[dict]]):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == "OPTIX")
    except Exception:
        scene.cycles.device = "CPU"

    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 12
    scene.render.use_persistent_data = True
    tile_w, tile_h = 340, 232
    scene.render.resolution_x = tile_w
    scene.render.resolution_y = tile_h
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("WolfB2SheetWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (0.20, 0.22, 0.25, 1.0)
    bg.inputs[1].default_value = 1.05
    wnt.links.new(bg.outputs[0], w_out.inputs[0])

    def add_area(name, loc, target, energy, sz, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = sz; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    center = Vector((0.0, 2.0, 50.0))
    add_area("Key",  (220, -180, 220), center, 2600.0, 140.0, (1.0, 0.96, 0.90))
    add_area("Fill", (-200, -140, 130), center, 1100.0, 180.0, (0.85, 0.92, 1.0))
    add_area("Rim",  (0,    240, 190), center, 1600.0, 130.0, (1.0, 0.92, 0.84))

    bpy.ops.mesh.primitive_plane_add(size=1400.0, location=(0.0, 0.0, 0.0))
    plane = bpy.context.active_object
    pmat = bpy.data.materials.new("WolfB2Floor")
    pmat.use_nodes = True
    pnt = pmat.node_tree
    pnt.nodes.clear()
    p_out = pnt.nodes.new("ShaderNodeOutputMaterial")
    p_bsdf = pnt.nodes.new("ShaderNodeBsdfPrincipled")
    p_bsdf.inputs[0].default_value = (0.16, 0.17, 0.19, 1.0)
    p_bsdf.inputs["Roughness"].default_value = 0.82
    pnt.links.new(p_bsdf.outputs[0], p_out.inputs[0])
    plane.data.materials.append(pmat)

    cam_data = bpy.data.cameras.new("WolfB2Cam")
    cam_data.clip_start = 1.0; cam_data.clip_end = 8000.0; cam_data.lens = 48
    cam = bpy.data.objects.new("WolfB2Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    cam_hero  = (Vector((205.0, -195.0, 92.0)),  Vector((0.0, -4.0, 48.0)))
    cam_hero_r= (Vector((-205.0, -195.0, 92.0)), Vector((0.0, -4.0, 48.0)))
    cam_top34 = (Vector((195.0, -185.0, 145.0)), Vector((0.0,  2.0, 42.0)))
    cam_side  = (Vector((285.0,   4.0, 56.0)),   Vector((0.0,  4.0, 48.0)))
    cam_death = (Vector((195.0, -210.0, 130.0)), Vector((-12.0, 8.0, 24.0)))

    sheet_groups = [
        ("ForestWolf_Batch2_ContactSheet_A.png", [
            ("A_ForestWolf_WalkTurnLeft",     [0.00, 0.25, 0.50, 0.75], *cam_top34),
            ("A_ForestWolf_WalkTurnRight",    [0.00, 0.25, 0.50, 0.75], *cam_top34),
            ("A_ForestWolf_RunTurnLeft",      [0.00, 0.30, 0.55, 0.88], *cam_top34),
            ("A_ForestWolf_RunTurnRight",     [0.00, 0.30, 0.55, 0.88], *cam_top34),
            ("A_ForestWolf_TurnInPlaceLeft",  [0.00, 0.22, 0.50, 0.75], *cam_top34),
            ("A_ForestWolf_TurnInPlaceRight", [0.00, 0.22, 0.50, 0.75], *cam_top34),
            ("A_ForestWolf_IdleAlert",        [0.00, 0.25, 0.50, 0.75], *cam_hero),
            ("A_ForestWolf_Howl",             [0.14, 0.34, 0.52, 0.84], *cam_side),
        ]),
        ("ForestWolf_Batch2_ContactSheet_B.png", [
            ("A_ForestWolf_AttackBite",       [0.16, 0.30, 0.38, 0.62], *cam_hero),
            ("A_ForestWolf_AttackRunBite",    [0.14, 0.30, 0.42, 0.68], *cam_side),
            ("A_ForestWolf_AttackPounce",     [0.09, 0.24, 0.41, 0.56], *cam_side),
            ("A_ForestWolf_AttackClaw",       [0.18, 0.33, 0.46, 0.72], *cam_hero_r),
            ("A_ForestWolf_HitFront",         [0.00, 0.28, 0.44, 0.78], *cam_side),
            ("A_ForestWolf_HitLeft",          [0.00, 0.28, 0.44, 0.78], *cam_hero),
            ("A_ForestWolf_HitRight",         [0.00, 0.28, 0.44, 0.78], *cam_hero_r),
            ("A_ForestWolf_StunLoop",         [0.00, 0.25, 0.50, 0.75], *cam_hero),
            ("A_ForestWolf_Death",            [0.14, 0.34, 0.56, 0.96], *cam_death),
        ]),
    ]

    tmp_tile = REVIEW_DIR / "_tmp_b2_tile.png"
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    for fname, rows in sheet_groups:
        mosaic = np.zeros((tile_h * len(rows), tile_w * 4, 4), dtype=np.float32)
        mosaic[:, :, 3] = 1.0
        for ri, (cname, fracs, cloc, ctgt) in enumerate(rows):
            cam.location = cloc
            cam.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
            poses = all_poses[cname]
            nf = len(poses)
            y0 = (len(rows) - 1 - ri) * tile_h
            for ci, fr in enumerate(fracs):
                fi = min(int(round(fr * (nf - 1))), nf - 1)
                for bn, (loc, q) in poses[fi].items():
                    pb = arm_obj.pose.bones[bn]
                    pb.location = loc
                    pb.rotation_quaternion = q
                bpy.context.view_layer.update()
                scene.render.filepath = str(tmp_tile)
                bpy.ops.render.render(write_still=True)

                img = bpy.data.images.load(str(tmp_tile), check_existing=False)
                img.colorspace_settings.name = "Non-Color"
                arr = np.empty(tile_w * tile_h * 4, dtype=np.float32)
                img.pixels.foreach_get(arr)
                bpy.data.images.remove(img)
                mosaic[y0 : y0 + tile_h, ci * tile_w : (ci + 1) * tile_w] = arr.reshape((tile_h, tile_w, 4))

        out_path = REVIEW_DIR / fname
        out_img = bpy.data.images.new(name=out_path.stem, width=tile_w * 4, height=tile_h * len(rows), alpha=True)
        out_img.colorspace_settings.name = "Non-Color"
        out_img.pixels.foreach_set(mosaic.ravel())
        out_img.filepath_raw = str(out_path)
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[ContactSheet] Saved -> {out_path}", flush=True)

    if tmp_tile.exists():
        tmp_tile.unlink()


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True
            ob.hide_render = True

    arm_obj = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm_obj)

    _npz = np.load(str(SOLVED_NPZ))
    npz_data = {k: _npz[k] for k in _npz.files}
    print(f"[Load B2] {len(npz_data)} solved tracks from {SOLVED_NPZ}", flush=True)

    clip_specs = [
        ("A_ForestWolf_WalkTurnLeft",     48, 100.0, True,  dict(carriage_pitch_deg=-42.0, tip_curl_deg=+10.0, spring_k=280.0, drag_rate=24.0, wind_y_cms2=120.0, sway_amp_cms2=240.0, sway_freq_hz=1.25, sway_bias_x_cms2=-380.0)),
        ("A_ForestWolf_WalkTurnRight",    48, 100.0, True,  dict(carriage_pitch_deg=-42.0, tip_curl_deg=+10.0, spring_k=280.0, drag_rate=24.0, wind_y_cms2=120.0, sway_amp_cms2=240.0, sway_freq_hz=1.25, sway_bias_x_cms2=+380.0)),
        ("A_ForestWolf_RunTurnLeft",      27, 450.0, True,  dict(carriage_pitch_deg=-22.0, tip_curl_deg= +6.0, spring_k=340.0, drag_rate=29.0, wind_y_cms2=480.0, sway_amp_cms2=140.0, sway_freq_hz=2.22, sway_bias_x_cms2=-680.0)),
        ("A_ForestWolf_RunTurnRight",     27, 450.0, True,  dict(carriage_pitch_deg=-22.0, tip_curl_deg= +6.0, spring_k=340.0, drag_rate=29.0, wind_y_cms2=480.0, sway_amp_cms2=140.0, sway_freq_hz=2.22, sway_bias_x_cms2=+680.0)),
        ("A_ForestWolf_TurnInPlaceLeft",  36,   0.0, True,  dict(carriage_pitch_deg=-44.0, tip_curl_deg= +8.0, spring_k=280.0, drag_rate=25.0, wind_y_cms2= 40.0, sway_amp_cms2=280.0, sway_freq_hz=1.67, sway_bias_x_cms2=-420.0)),
        ("A_ForestWolf_TurnInPlaceRight", 36,   0.0, True,  dict(carriage_pitch_deg=-44.0, tip_curl_deg= +8.0, spring_k=280.0, drag_rate=25.0, wind_y_cms2= 40.0, sway_amp_cms2=280.0, sway_freq_hz=1.67, sway_bias_x_cms2=+420.0)),
        ("A_ForestWolf_IdleAlert",        90,   0.0, True,  dict(carriage_pitch_deg=-36.0, tip_curl_deg=+12.0, spring_k=300.0, drag_rate=26.0, wind_y_cms2= 50.0, sway_amp_cms2=220.0, sway_freq_hz=0.67)),
        ("A_ForestWolf_Howl",            144,   0.0, False, dict(carriage_pitch_deg=-48.0, tip_curl_deg= +8.0, spring_k=260.0, drag_rate=24.0, wind_y_cms2= 30.0, sway_amp_cms2=120.0, sway_freq_hz=0.50)),
        ("A_ForestWolf_AttackBite",       48,   0.0, False, dict(carriage_pitch_deg=-26.0, tip_curl_deg= +8.0, spring_k=320.0, drag_rate=28.0, wind_y_cms2=180.0, sway_amp_cms2=260.0, sway_freq_hz=1.80)),
        ("A_ForestWolf_AttackRunBite",    42, 320.0, False, dict(carriage_pitch_deg=-20.0, tip_curl_deg= +6.0, spring_k=340.0, drag_rate=29.0, wind_y_cms2=420.0, sway_amp_cms2=220.0, sway_freq_hz=2.00)),
        ("A_ForestWolf_AttackPounce",     66,   0.0, False, dict(carriage_pitch_deg=-16.0, tip_curl_deg= +5.0, spring_k=350.0, drag_rate=30.0, wind_y_cms2=480.0, sway_amp_cms2=160.0, sway_freq_hz=1.50)),
        ("A_ForestWolf_AttackClaw",       54,   0.0, False, dict(carriage_pitch_deg=-30.0, tip_curl_deg= +8.0, spring_k=310.0, drag_rate=27.0, wind_y_cms2=120.0, sway_amp_cms2=280.0, sway_freq_hz=1.60, sway_bias_x_cms2=+320.0)),
        ("A_ForestWolf_HitFront",         42,   0.0, False, dict(carriage_pitch_deg=-52.0, tip_curl_deg= +4.0, spring_k=250.0, drag_rate=24.0, wind_y_cms2= 20.0, sway_amp_cms2=180.0, sway_freq_hz=2.00)),
        ("A_ForestWolf_HitLeft",          42,   0.0, False, dict(carriage_pitch_deg=-50.0, tip_curl_deg= +4.0, spring_k=250.0, drag_rate=24.0, wind_y_cms2= 20.0, sway_amp_cms2=200.0, sway_freq_hz=2.00, sway_bias_x_cms2=+400.0)),
        ("A_ForestWolf_HitRight",         42,   0.0, False, dict(carriage_pitch_deg=-50.0, tip_curl_deg= +4.0, spring_k=250.0, drag_rate=24.0, wind_y_cms2= 20.0, sway_amp_cms2=200.0, sway_freq_hz=2.00, sway_bias_x_cms2=-400.0)),
        ("A_ForestWolf_StunLoop",         96,   0.0, True,  dict(carriage_pitch_deg=-62.0, tip_curl_deg= +2.0, spring_k=210.0, drag_rate=22.0, wind_y_cms2= 10.0, sway_amp_cms2=240.0, sway_freq_hz=0.625)),
        ("A_ForestWolf_Death",            96,   0.0, False, dict(carriage_pitch_deg=-58.0, tip_curl_deg= +0.0, spring_k=140.0, drag_rate=20.0, wind_y_cms2= 10.0, sway_amp_cms2= 40.0, sway_freq_hz=0.50, floor_z_cm=4.5, is_death=True)),
    ]

    all_info = []
    all_poses: dict[str, list[dict]] = {}
    for cname, nf, spd, lp, tcfg in clip_specs:
        info, poses = bake_and_export_clip(baker, npz_data, cname, nf, spd, lp, tcfg)
        all_info.append(info)
        all_poses[cname] = poses

    manifest = {
        "monster": "ForestWolf",
        "batch": "Stage3_Batch2_CombatTurningReactions",
        "fps": FPS,
        "clips": all_info,
        "elapsed_s": round(time.time() - t0, 2),
    }
    (PROD_DIR / "step3_batch2_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    render_contact_sheets(arm_obj, all_poses)
    print(f"[DONE] FOREST_WOLF_BATCH2_BAKE=PASS clips={len(all_info)} elapsed={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
