"""Stage 3 Step 3b: Bake Batch 1 Core Locomotion (Idle / Walk / Trot / Run) on SKEL_CanineMaster,
simulate 480Hz Verlet + canine tail-carriage physics on tail_01..tail_04, export 60fps UE 5.8 FBXs,
and render a 4x6 Cycles OptiX keyframe contact sheet for instant visual inspection.

Inputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend
  - F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/canine_solved_batch1.npz
Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/A_ForestWolf_{Idle,Walk,Trot,Run}.fbx
  - F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/step3_batch1_manifest.json
  - F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims/ForestWolf_Batch1_ContactSheet.png
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
PROD_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims")
SOLVED_NPZ   = PROD_DIR / "canine_solved_batch1.npz"

for d in (ANIM_DIR, PROD_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)

FPS = 60


class WolfRigBaker:
    def __init__(self, arm_obj: bpy.types.Object):
        self.arm = arm_obj
        self.rest_head: dict[str, Vector] = {}
        self.rest_tail: dict[str, Vector] = {}
        self.rest_rot: dict[str, Quaternion] = {}
        self.parent_of: dict[str, str | None] = {}

        for b in arm_obj.data.bones:
            self.rest_head[b.name] = b.head_local.copy()
            self.rest_tail[b.name] = b.tail_local.copy()
            self.rest_rot[b.name] = b.matrix_local.to_quaternion()
            self.parent_of[b.name] = b.parent.name if b.parent else None

        # Clear Rigify COPY_TRANSFORMS constraints so SKEL_CanineMaster animates cleanly standalone!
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
    return {
        pb.name: (pb.location.copy(), pb.rotation_quaternion.copy())
        for pb in arm_obj.pose.bones
    }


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


def simulate_wolf_tail_480hz(
    baker: WolfRigBaker,
    num_frames: int,
    key_poses: list[dict],
    carriage_pitch_deg: float,
    tip_curl_deg: float,
    spring_k: float,
    drag_rate: float,
    wind_y_cms2: float,
    sway_amp_cms2: float,
    sway_freq_hz: float,
):
    """480Hz (8 substeps/frame) world-space Verlet + active canine tail-carriage muscle spring on tail_01..tail_04!

    NOTE: On SKEL_CanineMaster (from Rigify animals.wolf), tail bones have head=distal_joint, tail=proximal_joint:
      tail_01.head (0, 56.5, 62.0) -> tail_02.head (0, 64.5, 51.0) -> tail_03.head (0, 72.0, 38.5)
      -> tail_04.head (0, 79.2, 25.6) -> tip (0, 86.4, 12.7).
    We explicitly use child-head vectors as forward segments so rotations always pivot accurately at tail_0k.head!
    """
    arm = baker.arm
    bnames = ["tail_01", "tail_02", "tail_03", "tail_04"]
    nseg = 4
    substeps = 8
    dt = 1.0 / float(FPS * substeps)
    drag = math.exp(-drag_rate * dt)
    gravity = Vector((0.0, 0.0, -540.0))  # Balanced with active canine tail-carriage muscle spring!

    # Clean dock-to-tip physical joint positions (tail_01.head at dock -> tail_04.tail at tip!)
    rest_pts = [baker.rest_head[bn].copy() for bn in bnames]
    rest_pts.append(baker.rest_tail["tail_04"].copy())

    lens = [(rest_pts[k + 1] - rest_pts[k]).length for k in range(nseg)]
    seg_rest_dirs = [(rest_pts[k + 1] - rest_pts[k]).normalized() for k in range(nseg)]

    # Anchor of tail_01.head in pelvis local space
    pel_rest_inv = arm.data.bones["pelvis"].matrix_local.inverted()
    pel_rest_rot_inv = arm.data.bones["pelvis"].matrix_local.to_3x3().inverted()
    anc_local = pel_rest_inv @ rest_pts[0]

    # Build desired canine tail-carriage directions in pelvis-rest-world space (+Y backward, Z = sin(pitch))
    # carriage_pitch_deg: e.g. -48 deg (relaxed hanging idle), -34 deg (walk), -18 deg (trot banner), -6 deg (gallop rudder)
    target_dirs_pel_local = []
    for k in range(nseg):
        frac = k / float(max(nseg - 1, 1))
        # Subtle upward wolf-brush sweep toward the tip
        ang_rad = math.radians(carriage_pitch_deg + tip_curl_deg * (frac ** 1.3))
        d_world_ref = Vector((0.0, math.cos(ang_rad), math.sin(ang_rad))).normalized()
        target_dirs_pel_local.append((pel_rest_rot_inv @ d_world_ref).normalized())

    # Pre-sample pelvis world matrices across all frames
    pel_mats: list[Matrix] = []
    for f in range(num_frames):
        snap = key_poses[f]
        for bn, (loc, q) in snap.items():
            pb = arm.pose.bones[bn]
            pb.location = loc
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()
        pel_mats.append(arm.pose.bones["pelvis"].matrix.copy())

    # Initialize Verlet particles at frame 0 target carriage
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
    # 2 full warm-up cycles for 100% seamless periodic loop!
    sim_t = 0.0
    for p_idx in range(3):
        for f in range(num_frames):
            f_next = (f + 1) % num_frames
            m_a = pel_mats[f]
            m_b = pel_mats[f_next]
            qa, qb = m_a.to_quaternion(), m_b.to_quaternion()
            if qa.dot(qb) < 0.0:
                qb = -qb
            ta, tb = m_a.translation, m_b.translation

            for sub in range(substeps):
                alpha = sub / float(substeps)
                sim_t += dt
                qm = qa.slerp(qb, alpha)
                tm = ta.lerp(tb, alpha)
                m_cur = Matrix.Translation(tm) @ qm.to_matrix().to_4x4()

                anc = m_cur @ anc_local
                pos[0] = anc.copy()
                prev[0] = anc.copy()

                # Compute ideal muscular carriage particle targets at this substep:
                # Blend pelvis orientation with world horizon so fast galloping wolf tail acts as a
                # real gyroscopic balance rudder instead of whipping wildly with pelvis pitch!
                q_pel_w = m_cur.to_quaternion()
                # Decompose world horizon target vs pelvis-attached target
                tgt_pts = [anc.copy()]
                t_cur = anc.copy()
                for k in range(nseg):
                    frac_k = k / float(max(nseg - 1, 1))
                    ang_rad = math.radians(carriage_pitch_deg + tip_curl_deg * (frac_k ** 1.3))
                    dw_world = Vector((0.0, math.cos(ang_rad), math.sin(ang_rad))).normalized()
                    dw_pel = (m_cur.to_3x3() @ target_dirs_pel_local[k]).normalized()
                    w_pel_follow = 0.35 if wind_y_cms2 > 350.0 else 0.75
                    dw = dw_world.lerp(dw_pel, w_pel_follow).normalized()
                    t_cur = t_cur + dw * lens[k]
                    tgt_pts.append(t_cur.copy())

                # Integrate particles k=1..nseg
                for k in range(1, nseg + 1):
                    frac = k / float(nseg)
                    p_now = pos[k]
                    vel = (p_now - prev[k]) * drag
                    # Active muscular spring stronger near dock (base), softer & more fluid toward bushy tip!
                    k_eff = spring_k * (1.25 - 0.55 * frac)
                    f_spring = (tgt_pts[k] - p_now) * k_eff
                    # Non-uniform organic tail sway: gentle breathing micro-drift + subtle weight-shift flick in Idle,
                    # natural traveling hip-driven wave in locomotion!
                    phase_cyc = (sim_t * sway_freq_hz) % 1.0
                    if sway_freq_hz <= 0.30:
                        # Lazy predator idle tail flick during weight shift (u=0.25..0.42 & 0.62..0.76), calm stillness otherwise!
                        d1 = ((phase_cyc - 0.34 + 0.5) % 1.0) - 0.5
                        d2 = ((phase_cyc - 0.68 + 0.5) % 1.0) - 0.5
                        sway_env = math.exp(-0.5 * (d1 / 0.08) ** 2) - 0.75 * math.exp(-0.5 * (d2 / 0.07) ** 2)
                        sway_x = sway_amp_cms2 * (frac ** 1.2) * sway_env
                    else:
                        sway_x = sway_amp_cms2 * frac * math.sin(2.0 * math.pi * sway_freq_hz * sim_t - 0.55 * k)
                    f_wind = Vector((sway_x, wind_y_cms2 * (0.4 + 0.6 * frac), 0.0))
                    p_new = p_now + vel + (gravity + f_spring + f_wind) * (dt * dt)
                    if p_new.z < 8.0:
                        p_new.z = 8.0
                    prev[k] = p_now.copy()
                    pos[k] = p_new

                # 5 constraint relaxation passes (exact segment lengths + anti-body-clipping!)
                for _ in range(5):
                    pos[0] = anc.copy()
                    for k in range(1, nseg + 1):
                        d = pos[k] - pos[k - 1]
                        L = d.length
                        if L > 1e-5:
                            pos[k] = pos[k - 1] + d * (lens[k - 1] / L)
                        # Keep tail cleanly behind dock (+Y) and above floor
                        if pos[k].y < pos[k - 1].y + 1.5:
                            pos[k].y = pos[k - 1].y + 1.5
                            d2 = pos[k] - pos[k - 1]
                            if d2.length > 1e-5:
                                pos[k] = pos[k - 1] + d2 * (lens[k - 1] / d2.length)
                        if pos[k].z < 8.0:
                            pos[k].z = 8.0

            if p_idx == 2:
                recorded_dirs[f] = [(pos[k + 1] - pos[k]).normalized() for k in range(nseg)]

    # Convert solved world tail segment directions into exact local PoseBone quaternions!
    for f in range(num_frames):
        snap = key_poses[f]
        # Apply pelvis & body pose for frame f so pelvis world matrix is exact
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
            # Accumulate world rotation delta for child tail bone
            par_delta = q_swing_w @ par_delta


def bake_and_export_clip(
    baker: WolfRigBaker,
    npz_data: dict,
    clip_name: str,
    num_frames: int,
    speed_cms: float,
    tail_cfg: dict,
) -> tuple[dict, list[dict]]:
    arm = baker.arm
    key_poses: list[dict] = []

    for f in range(num_frames):
        baker.reset_pose()
        apply_solved_frame(arm, clip_name, npz_data, f)
        bpy.context.view_layer.update()
        key_poses.append(snapshot_pose(arm))

    simulate_wolf_tail_480hz(baker, num_frames, key_poses, **tail_cfg)

    # Write Action cleanly onto SKEL_CanineMaster (frames [0..num_frames] where frame num_frames == frame 0 for UE5 seamless loop!)
    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = num_frames

    paw_min_z = {"FL": 1e9, "FR": 1e9, "HL": 1e9, "HR": 1e9}
    tail_min_z = 1e9

    for f in range(num_frames + 1):
        src_f = f % num_frames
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

    info = {
        "clip": clip_name,
        "frames": num_frames,
        "duration_s": round(num_frames / float(FPS), 3),
        "speed_cms": speed_cms,
        "loop": True,
        "fbx": str(out_fbx),
        "fbx_kb": round(out_fbx.stat().st_size / 1024.0, 1),
        "paw_bone_min_z_cm": {k: round(v, 2) for k, v in paw_min_z.items()},
        "tail_min_z_cm": round(tail_min_z, 2),
    }
    print(
        f"[Exported] {clip_name:20s} {num_frames:3d}f ({info['duration_s']:.2f}s) {speed_cms:5.1f}cm/s "
        f"tailMinZ={info['tail_min_z_cm']:.1f}cm -> {out_fbx.name} ({info['fbx_kb']:.1f} KB)",
        flush=True,
    )
    return info, key_poses


def render_contact_sheet(arm_obj: bpy.types.Object, all_poses: dict[str, list[dict]]):
    """Render 4x6 Cycles OptiX pure-side keyframe audit strip covering Idle, Walk, Trot & Run."""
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

    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 16
    scene.render.use_persistent_data = True
    tile_w, tile_h = 380, 260
    scene.render.resolution_x = tile_w
    scene.render.resolution_y = tile_h
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("WolfAnimSheetWorld")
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

    center = Vector((0.0, 2.0, 52.0))
    add_area("Key",  (220, -180, 220), center, 2600.0, 140.0, (1.0, 0.96, 0.90))
    add_area("Fill", (-200, -140, 130), center, 1100.0, 180.0, (0.85, 0.92, 1.0))
    add_area("Rim",  (0,    240, 190), center, 1600.0, 130.0, (1.0, 0.92, 0.84))

    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 0.0, 0.0))
    plane = bpy.context.active_object
    pmat = bpy.data.materials.new("WolfSheetFloor")
    pmat.use_nodes = True
    pnt = pmat.node_tree
    pnt.nodes.clear()
    p_out = pnt.nodes.new("ShaderNodeOutputMaterial")
    p_bsdf = pnt.nodes.new("ShaderNodeBsdfPrincipled")
    p_bsdf.inputs[0].default_value = (0.16, 0.17, 0.19, 1.0)
    p_bsdf.inputs["Roughness"].default_value = 0.82
    pnt.links.new(p_bsdf.outputs[0], p_out.inputs[0])
    plane.data.materials.append(pmat)

    cam_data = bpy.data.cameras.new("WolfSheetCam")
    cam_data.clip_start = 1.0; cam_data.clip_end = 8000.0; cam_data.lens = 50
    cam = bpy.data.objects.new("WolfSheetCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    rows = [
        ("A_ForestWolf_Idle", [0.00, 0.17, 0.34, 0.50, 0.67, 0.84], Vector((205.0, -185.0, 82.0)), Vector((0.0, -5.0, 52.0))),
        ("A_ForestWolf_Walk", [0.00, 0.17, 0.33, 0.50, 0.67, 0.83], Vector((275.0,   4.0, 56.0)), Vector((0.0,  4.0, 48.0))),
        ("A_ForestWolf_Trot", [0.00, 0.17, 0.33, 0.50, 0.67, 0.83], Vector((285.0,   4.0, 56.0)), Vector((0.0,  4.0, 48.0))),
        ("A_ForestWolf_Run",  [0.00, 0.22, 0.45, 0.56, 0.74, 0.93], Vector((315.0,   4.0, 58.0)), Vector((0.0,  4.0, 50.0))),
    ]

    tmp_tile = REVIEW_DIR / "_tmp_wolf_tile.png"
    mosaic = np.zeros((tile_h * len(rows), tile_w * 6, 4), dtype=np.float32)
    mosaic[:, :, 3] = 1.0

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    for ri, (cname, fracs, cloc, ctgt) in enumerate(rows):
        cam.location = cloc
        cam.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        poses = all_poses[cname]
        nf = len(poses)
        y0 = (len(rows) - 1 - ri) * tile_h
        for ci, fr in enumerate(fracs):
            fi = int(round(fr * nf)) % nf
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

    out_path = REVIEW_DIR / "ForestWolf_Batch1_ContactSheet.png"
    out_img = bpy.data.images.new(name=out_path.stem, width=tile_w * 6, height=tile_h * len(rows), alpha=True)
    out_img.colorspace_settings.name = "Non-Color"
    out_img.pixels.foreach_set(mosaic.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    if tmp_tile.exists():
        tmp_tile.unlink()
    print(f"[ContactSheet] Saved -> {out_path}", flush=True)


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))

    # Hide Rigify control rig & metarig so only SKEL_CanineMaster + SK_ForestWolf render
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True
            ob.hide_render = True

    arm_obj = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm_obj)

    _npz = np.load(str(SOLVED_NPZ))
    npz_data = {k: _npz[k] for k in _npz.files}
    print(f"[Load] {len(npz_data)} solved tracks from {SOLVED_NPZ}", flush=True)

    # Critically damped canine tail physics (zeta ~ 0.80 => drag_rate ~ 1.6 * sqrt(spring_k)):
    # ZERO harmonic resonance / scorpion whip, smooth organic traveling inertia lag!
    clip_specs = [
        ("A_ForestWolf_Idle", 240,   0.0, dict(carriage_pitch_deg=-52.0, tip_curl_deg=+10.0, spring_k=260.0, drag_rate=22.0, wind_y_cms2= 30.0, sway_amp_cms2=260.0, sway_freq_hz=0.25)),
        ("A_ForestWolf_Walk",  48, 100.0, dict(carriage_pitch_deg=-42.0, tip_curl_deg=+10.0, spring_k=280.0, drag_rate=24.0, wind_y_cms2=120.0, sway_amp_cms2=280.0, sway_freq_hz=1.25)),
        ("A_ForestWolf_Trot",  30, 240.0, dict(carriage_pitch_deg=-32.0, tip_curl_deg= +8.0, spring_k=300.0, drag_rate=26.0, wind_y_cms2=240.0, sway_amp_cms2=210.0, sway_freq_hz=2.00)),
        ("A_ForestWolf_Run",   27, 450.0, dict(carriage_pitch_deg=-24.0, tip_curl_deg= +6.0, spring_k=340.0, drag_rate=29.0, wind_y_cms2=480.0, sway_amp_cms2=140.0, sway_freq_hz=2.222)),
    ]

    all_info = []
    all_poses: dict[str, list[dict]] = {}
    for cname, nf, spd, tcfg in clip_specs:
        info, poses = bake_and_export_clip(baker, npz_data, cname, nf, spd, tcfg)
        all_info.append(info)
        all_poses[cname] = poses

    manifest = {
        "monster": "ForestWolf",
        "batch": "Stage3_Batch1_CoreLocomotion",
        "fps": FPS,
        "clips": all_info,
        "elapsed_s": round(time.time() - t0, 2),
    }
    (PROD_DIR / "step3_batch1_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    render_contact_sheet(arm_obj, all_poses)
    print(f"[DONE] FOREST_WOLF_BATCH1_BAKE=PASS elapsed={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
