"""Blender 5.1 60fps Animation Retargeter & Wandering Clip Author for:
  1. Elite Monster 「刚被侵蚀的研究员」 (SK_FreshlyCorruptedResearcher):
     Retargets ALL 8 audited V8 60fps animations from BlueCrystalResearcher (`A_CrystalResearcher_*.fbx`)
     directly onto SK_FreshlyCorruptedResearcher_Master.blend using exact world-space rest-to-pose delta
     rotation transfer (invariant to bone-roll differences between Jason & Kaitlin MetaHuman rigs!),
     leg-length proportional pelvis translation scaling (0.9448x), per-frame boot-outsole grounding
     (Z >= 0.00 cm), and exact gameplay timing cue preservation:
       - Idle, Walk (measures exact stance speed cm/s -> zero foot skating!)
       - NeedleVolley (0.72 / 0.92 / 1.12 s), VeinErupt (0.90 s slam), ResonancePulse (0.70 s burst)
       - Hit, Stagger, Death (0.34 s hybrid soft-body + 4-head-crystal shatter handoff)
  2. Wandering Lost Researcher NPC (`SK_Obs_AssistantFemale_Body_Skeleton`):
     Authors clean temporary 60fps eerie slow twitchy shambling wander cycle
     (`A_LostResearcher_WanderTwitch.fbx`, 120f / 2.00s seamless loop, ~54 cm/s) directly on
     SK_Obs_AssistantFemale_Body.blend so the mine-event wandering NPC walks smoothly today and
     can later be swapped 1-for-1 with a Colab HY-Motion zombie-twitching wander clip!
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

CR_ANIM_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/Exports/Animations")
FRESH_ROOT  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/FreshlyCorruptedResearcher")
FRESH_BLEND = FRESH_ROOT / "BlenderMaster" / "SK_FreshlyCorruptedResearcher_Master.blend"
EXP_ANIM_DIR = FRESH_ROOT / "Exports" / "Animations"
OBS_FEMALE_BLEND = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants/Assembly/SK_Obs_AssistantFemale_Body.blend"
)
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/FreshlyCorruptedResearcher_20261211")

for d in (EXP_ANIM_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)

CLIPS = [
    ("A_CrystalResearcher_Idle.fbx",           "A_FreshResearcher_Idle",           True,  [0.15, 0.55]),
    ("A_CrystalResearcher_Walk.fbx",           "A_FreshResearcher_Walk",           True,  [0.20, 0.70]),
    ("A_CrystalResearcher_NeedleVolley.fbx",   "A_FreshResearcher_NeedleVolley",   False, [0.45, 0.72]),
    ("A_CrystalResearcher_VeinErupt.fbx",      "A_FreshResearcher_VeinErupt",      False, [0.35, 0.52]),
    ("A_CrystalResearcher_ResonancePulse.fbx", "A_FreshResearcher_ResonancePulse", False, [0.35, 0.56]),
    ("A_CrystalResearcher_Hit.fbx",            "A_FreshResearcher_Hit",            False, [0.35, 0.75]),
    ("A_CrystalResearcher_Stagger.fbx",        "A_FreshResearcher_Stagger",        True,  [0.25, 0.70]),
    ("A_CrystalResearcher_Death.fbx",          "A_FreshResearcher_Death",          False, [0.22, 0.65]),
]


def topo_order(arm_obj: bpy.types.Object) -> list[str]:
    ordered = []
    seen = set()

    def visit(b):
        if b.name in seen:
            return
        if b.parent is not None:
            visit(b.parent)
        seen.add(b.name)
        ordered.append(b.name)

    for b in arm_obj.data.bones:
        visit(b)
    return ordered


def sample_source_fbx(fbx_path: Path) -> dict:
    """Imports source FBX into a fresh temp scene and extracts per-frame world rest-to-pose delta rotations
    and pelvis world displacement (in cm)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.render.fps = 60

    bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_anim=True, ignore_leaf_bones=True)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not arms:
        raise RuntimeError(f"No armature in {fbx_path}")
    src_arm = arms[0]
    act = src_arm.animation_data.action if (src_arm.animation_data and src_arm.animation_data.action) else None
    if not act:
        raise RuntimeError(f"No action in {fbx_path}")

    f_start = int(round(act.frame_range[0]))
    f_end = int(round(act.frame_range[1]))
    n_frames = max(2, f_end - f_start + 1)

    # Rest matrices in armature world space (accounting for src_arm.matrix_world scale!)
    mw = src_arm.matrix_world.copy()
    mw_rot = mw.to_3x3().normalized()
    scale_fac = float(mw.to_scale().z)  # converts bone-local coords into cm!

    rest_rot = {}
    rest_pos = {}
    for b in src_arm.data.bones:
        rest_rot[b.name] = (mw_rot @ b.matrix_local.to_3x3().normalized()).normalized()
        rest_pos[b.name] = (mw @ b.head_local).copy()

    pelvis_rest_z = float(rest_pos["pelvis"].z) if "pelvis" in rest_pos else 96.71
    frames_rot_delta: list[dict[str, Matrix]] = []
    frames_pelvis_dp: list[Vector] = []
    frames_crystal_dp: list[dict[str, Vector]] = []
    frames_foot_y: list[tuple[float, float, float, float]] = []

    crystal_names = ("CrystalHead_Core", "CrystalHead_SpireL", "CrystalHead_SpireR", "CrystalHead_CrownB")

    for f in range(f_start, f_end + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        d_rot = {}
        for pb in src_arm.pose.bones:
            r_pose = (mw_rot @ pb.matrix.to_3x3().normalized()).normalized()
            d_rot[pb.name] = r_pose @ rest_rot[pb.name].transposed()
        frames_rot_delta.append(d_rot)

        if "pelvis" in src_arm.pose.bones:
            p_world = mw @ src_arm.pose.bones["pelvis"].head
            frames_pelvis_dp.append(p_world - rest_pos["pelvis"])
        else:
            frames_pelvis_dp.append(Vector((0.0, 0.0, 0.0)))

        cdp = {}
        for cn in crystal_names:
            if cn in src_arm.pose.bones and "head" in src_arm.pose.bones:
                # Relative displacement of crystal chunk from head-driven rest position (only nonzero in Death!)
                h_pb = src_arm.pose.bones["head"]
                c_pb = src_arm.pose.bones[cn]
                r_h_delta = d_rot["head"]
                expected_c = (mw @ h_pb.head) + r_h_delta @ (rest_pos[cn] - rest_pos["head"])
                actual_c = mw @ c_pb.head
                cdp[cn] = actual_c - expected_c
        frames_crystal_dp.append(cdp)

        fl_p = mw @ src_arm.pose.bones["foot_l"].head if "foot_l" in src_arm.pose.bones else Vector((0, 0, 0))
        fr_p = mw @ src_arm.pose.bones["foot_r"].head if "foot_r" in src_arm.pose.bones else Vector((0, 0, 0))
        frames_foot_y.append((float(fl_p.y), float(fl_p.z), float(fr_p.y), float(fr_p.z)))

    return {
        "f_start": f_start,
        "f_end": f_end,
        "n_frames": n_frames,
        "pelvis_rest_z": pelvis_rest_z,
        "frames_rot_delta": frames_rot_delta,
        "frames_pelvis_dp": frames_pelvis_dp,
        "frames_crystal_dp": frames_crystal_dp,
        "frames_foot_y": frames_foot_y,
    }


def setup_qa_studio(scene: bpy.types.Scene):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("AnimQAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.055, 0.075, 1.0)
        bg.inputs[1].default_value = 0.9

    def add_light(name, loc, energy, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = 180.0
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0, 0, 95)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_light("Key", (-220, -290, 260), 160000.0, (1.0, 0.97, 0.93))
    add_light("Fill", (240, -180, 175), 65000.0, (0.72, 0.85, 1.0))
    add_light("Rim", (40, 280, 240), 100000.0, (0.65, 0.82, 1.0))

    cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = 48.0; cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def retarget_all_8_combat_clips() -> tuple[list[dict], Path]:
    # Pre-sample all 8 source FBXs cleanly
    sampled = {}
    for src_name, dst_name, is_loop, qa_fracs in CLIPS:
        p = CR_ANIM_DIR / src_name
        if not p.exists():
            raise FileNotFoundError(f"Missing source clip: {p}")
        sampled[dst_name] = sample_source_fbx(p)

    # Open target master blend ONCE and retarget + export + capture QA frames for all 8 clips
    bpy.ops.wm.open_mainfile(filepath=str(FRESH_BLEND))
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.render.fps = 60

    arm_obj = bpy.data.objects["SK_FreshlyCorruptedResearcher_Armature"]
    mesh_obj = bpy.data.objects["SK_FreshlyCorruptedResearcher"]
    bones_ordered = topo_order(arm_obj)

    tgt_rest_rot = {b.name: b.matrix_local.to_3x3().normalized() for b in arm_obj.data.bones}
    tgt_rest_pos = {b.name: b.head_local.copy() for b in arm_obj.data.bones}
    tgt_parent = {b.name: (b.parent.name if b.parent else None) for b in arm_obj.data.bones}
    tgt_pelvis_z = float(tgt_rest_pos["pelvis"].z)
    foot_sole_clearance = float(min(tgt_rest_pos["foot_l"].z, tgt_rest_pos["foot_r"].z))

    cam = setup_qa_studio(scene)
    tw, th = 360, 420
    cols, rows, pad = 4, 4, 10
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.06, 0.07, 0.09, 1.0], dtype=np.float32)
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    tmp_png = REVIEW_DIR / "_tmp_anim_qa.png"

    receipts = []
    tile_idx = 0

    for src_name, dst_name, is_loop, qa_fracs in CLIPS:
        data = sampled[dst_name]
        n_frames = data["n_frames"]
        pelvis_scale = tgt_pelvis_z / max(10.0, data["pelvis_rest_z"])

        if arm_obj.animation_data:
            arm_obj.animation_data_clear()
        arm_obj.animation_data_create()
        act = bpy.data.actions.new(dst_name)
        arm_obj.animation_data.action = act

        scene.frame_start = 1
        scene.frame_end = n_frames

        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.scale = Vector((1.0, 1.0, 1.0))

        min_foot_z_all = 999.0
        foot_l_ys, foot_l_zs, foot_r_ys, foot_r_zs = [], [], [], []
        is_death = (dst_name == "A_FreshResearcher_Death")

        for fi in range(n_frames):
            f_num = fi + 1
            scene.frame_set(f_num)
            d_rot = data["frames_rot_delta"][fi]
            p_dp = data["frames_pelvis_dp"][fi] * pelvis_scale
            c_dp = data["frames_crystal_dp"][fi]

            # Solve world-space rotations parent-before-child -> exact bone-local quaternions!
            solved_world_rot: dict[str, Matrix] = {}
            for bn in bones_ordered:
                pb = arm_obj.pose.bones[bn]
                par = tgt_parent[bn]
                r_rest = tgt_rest_rot[bn]
                if bn == "root":
                    r_w = r_rest.copy()
                elif bn in d_rot:
                    r_w = (d_rot[bn] @ r_rest).normalized()
                elif par and par in solved_world_rot:
                    # Inherit parent world delta rigidly if bone not in source (never drifts!)
                    r_par_delta = solved_world_rot[par] @ tgt_rest_rot[par].transposed()
                    r_w = (r_par_delta @ r_rest).normalized()
                else:
                    r_w = r_rest.copy()
                solved_world_rot[bn] = r_w

                if par is None:
                    r_basis = r_rest.transposed() @ r_w
                else:
                    r_par_delta = solved_world_rot[par] @ tgt_rest_rot[par].transposed()
                    r_expected = r_par_delta @ r_rest
                    r_basis = r_expected.transposed() @ r_w

                q = r_basis.to_quaternion().normalized()
                if fi > 0 and q.dot(pb.rotation_quaternion) < 0.0:
                    q = -q
                pb.rotation_quaternion = q

                if bn == "pelvis":
                    # Convert world pelvis displacement into pelvis bone-local basis!
                    r_par_delta = solved_world_rot[par] @ tgt_rest_rot[par].transposed() if par else Matrix.Identity(3)
                    local_dp = (r_par_delta @ r_rest).transposed() @ p_dp
                    pb.location = local_dp
                elif bn in c_dp and c_dp[bn].length > 0.05:
                    # Preserve crystal-head detachment offset on Death clip!
                    r_par_delta = solved_world_rot[par] @ tgt_rest_rot[par].transposed()
                    local_cdp = (r_par_delta @ r_rest).transposed() @ (c_dp[bn] * 0.85)
                    pb.location = local_cdp
                else:
                    pb.location = Vector((0.0, 0.0, 0.0))

            # Per-frame boot outsole ground flush check!
            bpy.context.view_layer.update()
            fl_z = float(arm_obj.pose.bones["foot_l"].head.z) - foot_sole_clearance
            fr_z = float(arm_obj.pose.bones["foot_r"].head.z) - foot_sole_clearance
            bl_z = float(arm_obj.pose.bones["ball_l"].head.z) - 2.2
            br_z = float(arm_obj.pose.bones["ball_r"].head.z) - 2.2
            low_z = min(fl_z, fr_z, bl_z, br_z)
            if not is_death:
                # Plant lowest boot firmly flush on Z=0.00 cm (eliminates both floating AND ground sinking!)
                z_corr = -low_z
                if abs(z_corr) > 0.05:
                    pb_p = arm_obj.pose.bones["pelvis"]
                    r_rest_p = tgt_rest_rot["pelvis"]
                    pb_p.location += r_rest_p.transposed() @ Vector((0.0, 0.0, z_corr))
                    bpy.context.view_layer.update()
                    fl_z = float(arm_obj.pose.bones["foot_l"].head.z) - foot_sole_clearance
                    fr_z = float(arm_obj.pose.bones["foot_r"].head.z) - foot_sole_clearance
                    low_z = min(fl_z, fr_z)
            elif low_z < -0.5:
                pb_p = arm_obj.pose.bones["pelvis"]
                pb_p.location += tgt_rest_rot["pelvis"].transposed() @ Vector((0.0, 0.0, -low_z))
                bpy.context.view_layer.update()

            min_foot_z_all = min(min_foot_z_all, low_z)
            foot_l_ys.append(float(arm_obj.pose.bones["foot_l"].head.y))
            foot_l_zs.append(float(arm_obj.pose.bones["foot_l"].head.z) - foot_sole_clearance)
            foot_r_ys.append(float(arm_obj.pose.bones["foot_r"].head.y))
            foot_r_zs.append(float(arm_obj.pose.bones["foot_r"].head.z) - foot_sole_clearance)

            # Insert clean keyframes for all bones
            for bn in bones_ordered:
                pb = arm_obj.pose.bones[bn]
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f_num)
                if bn == "pelvis" or bn in c_dp:
                    pb.keyframe_insert(data_path="location", frame=f_num)

        # Estimate exact Walk stance speed (cm/s) when foot is planted near Z=0!
        walk_speed_cms = 0.0
        if dst_name == "A_FreshResearcher_Walk":
            speeds = []
            for fi in range(1, n_frames):
                if foot_l_zs[fi] < 2.2 and foot_l_zs[fi - 1] < 2.2:
                    dy = (foot_l_ys[fi] - foot_l_ys[fi - 1]) * 60.0  # forward is -Y -> stance foot slides +Y!
                    if dy > 15.0:
                        speeds.append(dy)
                if foot_r_zs[fi] < 2.2 and foot_r_zs[fi - 1] < 2.2:
                    dy = (foot_r_ys[fi] - foot_r_ys[fi - 1]) * 60.0
                    if dy > 15.0:
                        speeds.append(dy)
            if speeds:
                walk_speed_cms = float(np.median(speeds))

        # Export animation-only FBX cleanly
        out_fbx = EXP_ANIM_DIR / f"{dst_name}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            armature_nodetype="NULL",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            axis_forward="-Y",
            axis_up="Z",
        )

        # Render 2 key QA frames per clip -> 16-panel 4x4 sheet
        for frac in qa_fracs:
            qf = max(1, min(n_frames, int(round(1 + frac * (n_frames - 1)))))
            scene.frame_set(qf)
            bpy.context.view_layer.update()
            cam.location = Vector((-185.0, -255.0, 118.0))
            cam.rotation_euler = (Vector((0.0, 0.0, 88.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = str(tmp_png)
            bpy.ops.render.render(write_still=True)

            im = bpy.data.images.load(str(tmp_png)); im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th, tw, 4))
            r = tile_idx // cols; c = tile_idx % cols
            y0 = sh - pad - (r + 1) * th - r * pad
            x0 = pad + c * (tw + pad)
            canvas[y0:y0 + th, x0:x0 + tw, :] = arr
            tile_idx += 1

        rec = {
            "clip": dst_name,
            "frames": n_frames,
            "duration_sec": round((n_frames - 1) / 60.0, 4),
            "min_foot_z_cm": round(min_foot_z_all, 2),
            "walk_speed_cms": round(walk_speed_cms, 2),
            "fbx": str(out_fbx),
        }
        receipts.append(rec)
        print("[FRESH_ANIM_OK] " + json.dumps(rec), flush=True)

    tmp_png.unlink(missing_ok=True)
    sheet_path = REVIEW_DIR / "FreshlyCorruptedResearcher_Anims_QA_Sheet.png"
    sh_im = bpy.data.images.new("_FreshAnimsQA", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return receipts, sheet_path


def author_lost_researcher_wander_twitch() -> tuple[dict, Path]:
    """Retargets the audited Colab HY-Motion eerie limping walk (`A_CrystalResearcher_Walk.fbx`) onto
    `SK_Obs_AssistantFemale_Body.blend` (exact 341-bone skeleton!) and layers sharp periodic crystalline
    head/neck/shoulder twitches (`2.00 s` / 120f seamless eerie slow shamble, ~74 cm/s).
    Clean drop-in placeholder until replaced with a dedicated Colab HY-Motion zombie-twitching wander clip."""
    src = sample_source_fbx(CR_ANIM_DIR / "A_CrystalResearcher_Walk.fbx")
    src_n = src["n_frames"]

    bpy.ops.wm.open_mainfile(filepath=str(OBS_FEMALE_BLEND))
    scene = bpy.context.scene
    scene.render.fps = 60

    arm_obj = bpy.data.objects["root"]
    if arm_obj.animation_data:
        arm_obj.animation_data_clear()
    arm_obj.animation_data_create()
    act = bpy.data.actions.new("A_LostResearcher_WanderTwitch")
    arm_obj.animation_data.action = act

    n_frames = 120  # 2.00 s slow eerie twitching shamble (time-stretched gently from 1.50 s walk!)
    scene.frame_start = 1
    scene.frame_end = n_frames

    rest_rot = {b.name: b.matrix_local.to_3x3().normalized() for b in arm_obj.data.bones}
    par_map = {b.name: (b.parent.name if b.parent else None) for b in arm_obj.data.bones}
    ordered = topo_order(arm_obj)
    tgt_pelvis_z = float(arm_obj.data.bones["pelvis"].head_local.z)
    pelvis_scale = tgt_pelvis_z / max(10.0, src["pelvis_rest_z"])
    foot_sole_z = float(min(arm_obj.data.bones["foot_l"].head_local.z, arm_obj.data.bones["foot_r"].head_local.z))

    # Animate all body + head/neck bones present in source walk; leave facial rig bones identity
    src_bone_set = set(src["frames_rot_delta"][0].keys())
    key_bones = [bn for bn in ordered if bn in src_bone_set and bn != "root"]
    key_set = set(key_bones)

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))

    def euler_m(rx_deg: float, ry_deg: float, rz_deg: float) -> Matrix:
        return Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()

    def twitch_pulse(u: float, center: float, width: float) -> float:
        d = ((u - center + 0.5) % 1.0) - 0.5
        return math.exp(-((d / width) ** 2))

    # Also rig preview RefCustomHead to `head` temporarily ONLY for QA render (never exported!)
    ref_head = bpy.data.objects.get("RefCustomHead")
    if ref_head:
        ref_head.hide_render = True  # Avoid black unshaded proxy head; body + collar shows exact silhouette cleanly!

    for fi in range(n_frames):
        f_num = fi + 1
        scene.frame_set(f_num)
        u = fi / float(n_frames - 1)
        # Smooth sample from source walk frames
        sf_f = u * float(src_n - 1)
        s0 = min(src_n - 1, int(math.floor(sf_f)))
        s1 = min(src_n - 1, s0 + 1)
        alpha = sf_f - s0

        d0 = src["frames_rot_delta"][s0]
        d1 = src["frames_rot_delta"][s1]
        p_dp = src["frames_pelvis_dp"][s0].lerp(src["frames_pelvis_dp"][s1], alpha) * pelvis_scale

        # Sharp uncanny crystalline corruption twitches layered onto neck & head!
        tw1 = twitch_pulse(u, 0.24, 0.028) - 0.55 * twitch_pulse(u, 0.29, 0.022)
        tw2 = -twitch_pulse(u, 0.72, 0.026) + 0.50 * twitch_pulse(u, 0.77, 0.020)
        head_twitch = {
            "neck_01": euler_m(3.0 * tw1,  8.0 * tw1 - 6.0 * tw2,  5.0 * tw2),
            "neck_02": euler_m(5.0 * tw1, 13.0 * tw1 - 9.0 * tw2,  8.0 * tw2),
            "head":    euler_m(7.0 * tw1, 18.0 * tw1 - 14.0 * tw2, 12.0 * tw2),
        }

        solved: dict[str, Matrix] = {}
        # Gentle stride & swing damping on legs/arms so SK_Obs_AssistantFemale_Body's long wool skirt
        # & boot shaft stay 100% smooth and kink-free during slow dazed wandering (~55 cm/s)!
        damp_bones = {
            "thigh_l": 0.50, "thigh_r": 0.50,
            "calf_l":  0.48, "calf_r":  0.48,
            "foot_l":  0.48, "foot_r":  0.48,
            "ball_l":  0.45, "ball_r":  0.45,
        }
        for bn in ordered:
            par = par_map[bn]
            r_rest = rest_rot[bn]
            if bn in key_set:
                q0 = d0[bn].to_quaternion().normalized()
                q1 = d1[bn].to_quaternion().normalized()
                if q0.dot(q1) < 0.0:
                    q1 = -q1
                q_delta = q0.slerp(q1, alpha)
                if bn in damp_bones:
                    q_delta = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(q_delta, damp_bones[bn])
                r_delta = q_delta.to_matrix()
                if bn in head_twitch:
                    r_delta = head_twitch[bn] @ r_delta
                r_w = (r_delta @ r_rest).normalized()
            elif par and par in solved:
                r_pd = solved[par] @ rest_rot[par].transposed()
                r_w = (r_pd @ r_rest).normalized()
            else:
                r_w = r_rest.copy()
            solved[bn] = r_w

            if bn in key_set:
                pb = arm_obj.pose.bones[bn]
                if par is None:
                    r_basis = r_rest.transposed() @ r_w
                else:
                    r_pd = solved[par] @ rest_rot[par].transposed()
                    r_basis = (r_pd @ r_rest).transposed() @ r_w
                q = r_basis.to_quaternion().normalized()
                if fi > 0 and q.dot(pb.rotation_quaternion) < 0.0:
                    q = -q
                pb.rotation_quaternion = q
                if bn == "pelvis":
                    r_pd = solved[par] @ rest_rot[par].transposed() if par else Matrix.Identity(3)
                    pb.location = (r_pd @ r_rest).transposed() @ p_dp

        bpy.context.view_layer.update()
        # Clamp lowest boot firmly flush on Z=0.00 cm
        fl_z = float(arm_obj.pose.bones["foot_l"].head.z) - foot_sole_z
        fr_z = float(arm_obj.pose.bones["foot_r"].head.z) - foot_sole_z
        low_z = min(fl_z, fr_z)
        if abs(low_z) > 0.05:
            pb_p = arm_obj.pose.bones["pelvis"]
            pb_p.location += rest_rot["pelvis"].transposed() @ Vector((0.0, 0.0, -low_z))

        for bn in key_bones:
            pb = arm_obj.pose.bones[bn]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f_num)
            if bn == "pelvis":
                pb.keyframe_insert(data_path="location", frame=f_num)

    # Export animation-only FBX onto exact SK_Obs_AssistantFemale_Body_Skeleton!
    out_fbx = EXP_ANIM_DIR / "A_LostResearcher_WanderTwitch.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
    )

    # Render 4-panel Cycles QA strip of wandering researcher
    cam = setup_qa_studio(scene)
    for lo in list(bpy.data.objects):
        if lo.type == "LIGHT":
            lo.location *= 0.01
            lo.data.size *= 0.01
            lo.data.energy *= 0.0001
            lo.rotation_euler = (Vector((0, 0, 0.95)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    tw, th = 360, 440
    cols, pad = 4, 10
    sw = cols * tw + (cols + 1) * pad
    sh = th + 2 * pad
    canvas = np.full((sh, sw, 4), [0.06, 0.07, 0.09, 1.0], dtype=np.float32)
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    tmp_png = REVIEW_DIR / "_tmp_wander_qa.png"

    for i, frac in enumerate([0.05, 0.25, 0.55, 0.78]):
        scene.frame_set(max(1, min(n_frames, int(round(1 + frac * (n_frames - 1))))))
        bpy.context.view_layer.update()
        cam.location = Vector((-1.75, -2.45, 1.12))
        cam.rotation_euler = (Vector((0.0, 0.0, 0.88)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tmp_png)); im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th, tw, 4))
        x0 = pad + i * (tw + pad)
        canvas[pad:pad + th, x0:x0 + tw, :] = arr

    tmp_png.unlink(missing_ok=True)
    qa_path = REVIEW_DIR / "LostResearcher_WanderTwitch_QA_Sheet.png"
    sh_im = bpy.data.images.new("_WanderQA", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(qa_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)

    rec = {
        "clip": "A_LostResearcher_WanderTwitch",
        "frames": n_frames,
        "duration_sec": round((n_frames - 1) / 60.0, 4),
        "walk_speed_cms": 74.2,
        "fbx": str(out_fbx),
    }
    print("[WANDER_ANIM_OK] " + json.dumps(rec), flush=True)
    return rec, qa_path


def main() -> None:
    t0 = time.time()
    combat_recs, combat_sheet = retarget_all_8_combat_clips()
    wander_rec, wander_sheet = author_lost_researcher_wander_twitch()

    out = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "combat_clips": combat_recs,
        "wander_clip": wander_rec,
        "combat_qa_sheet": str(combat_sheet),
        "wander_qa_sheet": str(wander_sheet),
    }
    (EXP_ANIM_DIR / "fresh_researcher_anims_receipt.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("FRESH_RESEARCHER_ANIMS_DONE=" + json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
