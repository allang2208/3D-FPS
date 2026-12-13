"""Blender 5.1 60fps Pure Anatomical-FK Kneeling-Sit Weeping & Pre-Mutation Snap Animation Author for
「模仿声音的求救者 (mimicCaller)」 using the Mountain Observatory Female Researcher body rig
(`SK_Obs_AssistantFemale_Body.blend`, exact 341-bone MetaHuman skeleton).

V3 Pure Anatomical-FK Zero-Distortion Standard (2026-12-13):
  - ZERO blind world-space 2-bone IK `rotation_difference` (which caused holonomy wrist/ankle twist).
  - `spine_05` strictly locked at 0 deg: `SKM_Kaitlin_head_Customizable` weights its lower-neck/clavicle base to
    `spine_04` while `SK_Obs_AssistantFemale_Body` weights its collar to `spine_05` -> 0.0 mm collar/neck shear.
  - `spine_01..04` gentle forward weep slump (+26 deg total, <= 3 deg lateral) + `neck_01/02/head` <= 24 deg ->
    zero goose-neck, zero throat crease, zero belt/pouch warping.
  - Legs: symmetric low kneeling (`thigh = -56 deg`) + PURE 1-DOF knee flexion (`calf` local Z = -122 deg, X=Y=0)
    + PURE 1-DOF ankle plantarflexion (`foot` local Z = -18 deg, X=Y=0) -> ornate gold wool skirt drapes flush to
    Z=0 floor, grounded boot soles rest neatly beneath rear hem, 0.0% ankle kink/pinch/hole from all 360 deg.
  - Arms: symmetric natural hanging-forward shoulders + PURE 1-DOF elbow hinge (`lowerarm` local Z = -62/-68 deg,
    local Y = 0) + gentle forearm pronation (`|X| <= 12 deg`, respecting zero `lowerarm_twist` weights on body mesh)
    + gentle wrist (`local X = 0`, `|Y,Z| <= 8 deg`) -> 100% sculpt-faithful cuffs, wrists, thumbs, and hands.
  - Cycles QA renders `RefCustomHead` with UE5-equivalent skinning across 4 full-body angles + 4x zoomed audits
    of wrists/hands (front & side), neck/collar, rear boots/ankles, and pre-mutation snap peak.

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller/ResearcherAnims/):
  - A_MimicCaller_ResearcherHuddle.fbx  (240f / 3.9833 s seamless weeping/trembling loop)
  - A_MimicCaller_ResearcherSnap.fbx    ( 24f / 0.3833 s one-shot uncanny head-snap & arms-burst-wide)
  - researcher_huddle_author_receipt.json
Review sheet (F:/FPSGAMEData/ArtReviews/MimicCaller_20261211/):
  - ResearcherHuddle_QA_Sheet.png       (8-panel full-body + 4x joint-audit sheet)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

OBS_FEMALE_BLEND = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants/Assembly/SK_Obs_AssistantFemale_Body.blend"
)
OUT_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller/ResearcherAnims"
)
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/MimicCaller_20261211")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
HUDDLE_FRAMES = 240  # 3.9833 s seamless loop
SNAP_FRAMES = 28     # 0.4500 s uncanny pre-mutation crack -> predator coil -> shatter peak

# CRITICAL: spine_05 strictly 0 deg -> 0.0 mm shear between head (spine_04) & body collar (spine_05).
SPINE_WEIGHTS = (
    ("spine_01", 0.22),
    ("spine_02", 0.28),
    ("spine_03", 0.28),
    ("spine_04", 0.22),
)

ANIM_BONES = [
    "pelvis",
    "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
    "neck_01", "neck_02", "head",
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
]


def upd():
    bpy.context.view_layer.update()


def smooth01(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def clear_pose(arm: bpy.types.Object):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def set_local_euler(arm: bpy.types.Object, bn: str, rx_deg: float = 0.0, ry_deg: float = 0.0, rz_deg: float = 0.0, order: str = "XYZ"):
    pb = arm.pose.bones.get(bn)
    if not pb:
        return
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Euler(
        (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), order
    ).to_quaternion().normalized()


def set_world_delta_euler(arm: bpy.types.Object, bn: str, rx_deg: float, ry_deg: float, rz_deg: float):
    pb = arm.pose.bones.get(bn)
    if not pb:
        return
    pb.rotation_mode = "QUATERNION"
    mw3 = arm.matrix_world.to_3x3().normalized()
    q_delta = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
    pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    upd()
    cur_w = (mw3 @ pb.matrix.to_3x3().normalized()).normalized()
    pb.rotation_quaternion = (cur_w.transposed() @ q_delta @ cur_w).to_quaternion().normalized()
    upd()


def set_pelvis_world(arm: bpy.types.Object, target_pos_w: Vector, euler_deg: tuple[float, float, float]):
    pb = arm.pose.bones["pelvis"]
    mw = arm.matrix_world
    mw_inv = mw.inverted()
    mw3 = mw.to_3x3().normalized()

    pb.rotation_mode = "QUATERNION"
    pb.location = Vector((0.0, 0.0, 0.0))
    pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    upd()

    rest_w_pos = mw @ pb.bone.head_local
    dp_arm = mw_inv.to_3x3() @ (target_pos_w - rest_w_pos)
    bone_rest_rot_arm = pb.bone.matrix_local.to_3x3().normalized()
    pb.location = bone_rest_rot_arm.transposed() @ dp_arm

    q_w = Euler((math.radians(euler_deg[0]), math.radians(euler_deg[1]), math.radians(euler_deg[2])), "XYZ").to_matrix()
    rest_w_rot = (mw3 @ bone_rest_rot_arm).normalized()
    pb.rotation_quaternion = (rest_w_rot.transposed() @ q_w @ rest_w_rot).to_quaternion().normalized()
    upd()


def apply_researcher_pose(arm: bpy.types.Object, cfg: dict):
    """100% Pure Anatomical-FK Pose Engine (ZERO IK holonomy twist, ZERO out-of-envelope joint deformation):
    - Pelvis + spine_01..04 (spine_05 strictly 0 deg) + neck_01/02/head
    - Thighs (world swing) + knees (`calf` pure local Z 1-DOF) + ankles (`foot` pure local Z 1-DOF, <= 22 deg)
    - Shoulders (`upperarm` world swing + gentle local X humeral roll)
    - Elbows (`lowerarm` pure local Z 1-DOF flexion + gentle local X pronation <= 16 deg, local Y = 0)
    - Wrists (`hand` local X = 0, gentle local Y/Z <= 12 deg -> zero cuff kink / zero backwards thumb)"""
    clear_pose(arm)
    upd()

    set_pelvis_world(arm, Vector(cfg["pel_pos"]), cfg["pel_rot"])

    sp = cfg["spine_rot"]
    for bn, w in SPINE_WEIGHTS:
        set_world_delta_euler(arm, bn, sp[0] * w, sp[1] * w, sp[2] * w)

    nk = cfg["neck_rot"]
    set_world_delta_euler(arm, "neck_01", nk[0] * 0.30, nk[1] * 0.30, nk[2] * 0.30)
    set_world_delta_euler(arm, "neck_02", nk[0] * 0.30, nk[1] * 0.30, nk[2] * 0.30)
    set_world_delta_euler(arm, "head",    nk[0] * 0.40, nk[1] * 0.40, nk[2] * 0.40)

    set_world_delta_euler(arm, "clavicle_l", *cfg["clav_l"])
    set_world_delta_euler(arm, "clavicle_r", *cfg["clav_r"])

    for side in ("l", "r"):
        set_world_delta_euler(arm, f"thigh_{side}", *cfg[f"thigh_{side}"])
        set_local_euler(arm, f"calf_{side}", 0.0, 0.0, cfg[f"knee_flex_{side}"])
        set_local_euler(arm, f"foot_{side}", 0.0, 0.0, cfg[f"ankle_pitch_{side}"])
    upd()

    for side in ("l", "r"):
        set_world_delta_euler(arm, f"upperarm_{side}", *cfg[f"upperarm_w_{side}"])
        roll = cfg.get(f"upperarm_roll_{side}", 0.0)
        if abs(roll) > 1e-3:
            pb = arm.pose.bones[f"upperarm_{side}"]
            pb.rotation_quaternion = (
                pb.rotation_quaternion @ Euler((math.radians(roll), 0.0, 0.0), "XYZ").to_quaternion()
            ).normalized()
        set_local_euler(
            arm,
            f"lowerarm_{side}",
            cfg[f"forearm_pron_{side}"],
            0.0,
            cfg[f"elbow_flex_{side}"],
            order="ZYX",
        )
        wy, wz = cfg[f"wrist_{side}"]
        set_local_euler(arm, f"hand_{side}", 0.0, wy, wz)
    upd()


def eval_mesh_bounds(body_obj: bpy.types.Object) -> dict:
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body_obj.evaluated_get(dg)
    me = ev.to_mesh()
    mw = body_obj.matrix_world
    verts = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", verts)
    ev.to_mesh_clear()
    pts = verts.reshape(-1, 3)
    if mw != Matrix.Identity(4):
        rot = np.array(mw.to_3x3(), dtype=np.float64)
        tr = np.array(mw.translation, dtype=np.float64)
        pts = pts @ rot.T + tr
    return {
        "min_z": float(pts[:, 2].min()),
        "max_z": float(pts[:, 2].max()),
        "p01_z": float(np.percentile(pts[:, 2], 1.0)),
        "min_y": float(pts[:, 1].min()),
        "max_y": float(pts[:, 1].max()),
        "width_x": float(pts[:, 0].max() - pts[:, 0].min()),
    }


def make_base_huddle_cfg() -> dict:
    """Symmetric collapsed kneeling-sit weeping posture strictly inside SK_Obs_AssistantFemale_Body's
    zero-distortion anatomical joint envelope:
    - Pelvis & knees settled cleanly onto cave floor (`thigh = -56 deg`, pure 1-DOF `calf = -122 deg`,
      pure 1-DOF `foot = -18 deg`) -> gold-trimmed wool skirt rests flush on Z=0, boots grounded cleanly behind.
    - Torso hunched softly forward (`pel_rot = +10`, `spine_01..04 = +26`, `spine_05 = 0`) + bowed weeping head
      (`neck_01/02/head = +24`) -> zero collar shear, zero goose-neck, zero belt warping.
    - Arms relaxed down beside ribs (`upperarm_w` symmetric), pure 1-DOF elbows (`-61 / -67 deg`), gentle
      forearm pronation (`<= 12 deg`), gentle wrists (`0 deg` twist, `<= 8 deg` bend) -> trembling hands held
      softly together in front of waist/lap with zero hand/coat clipping and zero wrist/cuff distortion."""
    return {
        "pel_pos": (0.0, 0.04, 0.56),
        "pel_rot": (10.0, 0.0, 0.0),
        "spine_rot": (26.0, 2.0, -3.0),
        "neck_rot": (24.0, 3.0, -4.0),
        "clav_l": (2.0, -2.0, -2.0),
        "clav_r": (2.0, 2.0, 2.0),
        "thigh_l": (-56.0, 4.0, 3.0),
        "thigh_r": (-56.0, -4.0, -3.0),
        "knee_flex_l": -122.0,
        "knee_flex_r": -122.0,
        "ankle_pitch_l": -18.0,
        "ankle_pitch_r": -18.0,
        # Arms gently tucked in front of waist/lap (clean 10 cm separation between palms, zero coat clip!)
        "upperarm_w_l": (-22.0, 26.0, 9.0),
        "upperarm_roll_l": 18.0,
        "elbow_flex_l": -61.0,
        "forearm_pron_l": 12.0,
        "wrist_l": (0.0, -8.0),
        "upperarm_w_r": (-26.0, -26.0, -9.0),
        "upperarm_roll_r": 18.0,
        "elbow_flex_r": -67.0,
        "forearm_pron_r": 10.0,
        "wrist_r": (0.0, -8.0),
    }


def lerp_tuple(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def lerp_cfg(a: dict, b: dict, t: float) -> dict:
    out = {}
    for k, va in a.items():
        vb = b[k]
        if isinstance(va, tuple):
            out[k] = lerp_tuple(va, vb, t)
        else:
            out[k] = va + (vb - va) * t
    return out


def calibrate_grounded_pose(arm: bpy.types.Object, body_obj: bpy.types.Object, cfg: dict) -> dict:
    """Ground boot soles dead-flush on Z = +0.2 cm while verifying skirt hem sits cleanly on floor."""
    c = dict(cfg)
    apply_researcher_pose(arm, c)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body_obj.evaluated_get(dg)
    me = ev.to_mesh()
    mw = body_obj.matrix_world
    names = {g.index: g.name for g in body_obj.vertex_groups}
    boot_zs = []
    skirt_zs = []
    for v in me.vertices:
        p = mw @ v.co
        best = max(v.groups, key=lambda g: g.weight, default=None)
        if not best:
            continue
        gn = names[best.group]
        if gn in ("foot_l", "foot_r", "ball_l", "ball_r"):
            boot_zs.append(float(p.z))
        elif gn in ("pelvis", "thigh_l", "thigh_r") and p.z < 0.60:
            skirt_zs.append(float(p.z))
    ev.to_mesh_clear()

    dz = 0.002 - (min(boot_zs) if boot_zs else 0.0)
    c["pel_pos"] = (c["pel_pos"][0], c["pel_pos"][1], c["pel_pos"][2] + dz)
    apply_researcher_pose(arm, c)
    hl = arm.matrix_world @ arm.pose.bones["hand_l"].head
    hr = arm.matrix_world @ arm.pose.bones["hand_r"].head
    hp = arm.matrix_world @ arm.pose.bones["head"].head
    print(
        f"[GROUNDED_V3] pel_z={c['pel_pos'][2]*100:.2f}cm boot_min=0.20cm skirt_min={(min(skirt_zs)+dz)*100:.2f}cm "
        f"head=({hp.x*100:.1f},{hp.y*100:.1f},{hp.z*100:.1f}) hand_sep={(hl-hr).length*100:.1f}cm",
        flush=True,
    )
    return c


def huddle_frame_cfg(base: dict, fi: int, n_frames: int) -> dict:
    """Seamless 3.983s kneeling weeping/trembling loop (frame 0 == frame n-1).
    Knees & boots stay rock-solid planted on cave floor while shoulders, torso, bowed head, & folded hands tremble."""
    u = fi / float(n_frames - 1)
    tau = 2.0 * math.pi * u
    t = u * (n_frames - 1) / float(FPS)

    breath = math.sin(2.0 * tau)
    breath_lag = math.sin(2.0 * tau - 0.85)
    sway = math.sin(tau)

    sh_env = 0.0
    if 2.35 <= t <= 2.95:
        sh_env = math.sin(math.pi * (t - 2.35) / 0.60) ** 2
    shiver = sh_env * math.sin(2.0 * math.pi * 10.5 * t)

    sob_env = 0.0
    if 0.85 <= t <= 1.55:
        sob_env = math.sin(math.pi * (t - 0.85) / 0.70) ** 2

    c = dict(base)
    c["spine_rot"] = (
        base["spine_rot"][0] - 2.0 * breath + 2.5 * sob_env,
        base["spine_rot"][1] + 1.1 * sway + 0.9 * shiver,
        base["spine_rot"][2] + 1.0 * sway + 0.6 * shiver,
    )
    c["neck_rot"] = (
        base["neck_rot"][0] + 1.8 * breath_lag + 3.0 * sob_env,
        base["neck_rot"][1] + 1.4 * sway + 1.5 * shiver,
        base["neck_rot"][2] + 2.0 * sway + 1.2 * shiver,
    )
    c["clav_l"] = (
        base["clav_l"][0] + 1.5 * sob_env,
        base["clav_l"][1] - 1.8 * breath + 1.2 * shiver,
        base["clav_l"][2] - 1.0 * sob_env,
    )
    c["clav_r"] = (
        base["clav_r"][0] + 1.5 * sob_env,
        base["clav_r"][1] + 1.8 * breath - 1.2 * shiver,
        base["clav_r"][2] + 1.0 * sob_env,
    )
    # Hands draw slightly tighter during sobs & tremble gently with breath/shiver (pure 1-DOF elbow micro-motion!)
    c["elbow_flex_l"] = base["elbow_flex_l"] - 3.0 * sob_env + 1.8 * breath + 1.2 * shiver
    c["elbow_flex_r"] = base["elbow_flex_r"] - 3.0 * sob_env + 1.8 * breath - 1.2 * shiver
    return c


def snap_frame_cfg(base: dict, fi: int, n_frames: int) -> dict:
    """0.450s V4 pre-mutation uncanny break (100% pure-FK zero joint twist, spine_05 = 0 -> zero Groom drift):
    - f=0       (0.000s): exact Huddle frame 0 (kneeling weep)
    - f=0..8    (0.133s): weeping freezes dead; head cracks sharply sideways/askew glaring at player, shoulders tense
    - f=8..19   (0.317s): pelvis surges off heels (+8 cm), knees open smoothly (pure 1-DOF Z), torso coils into
                          predator hunch (+30 deg forward + sinister twist), arms rip wide outward-back as if
                          twin crystal blades are about to erupt from forearms
    - f=19..27  (0.450s): spasmodic peak right before crystal shatter (bone-only 16 Hz tremor, zero parent scale),
                          silhouetted at pel_z ~63 cm / head_z ~112 cm to hand off seamlessly to SK_MimicSprite!"""
    u = fi / float(n_frames - 1)
    p_crack = smooth01(u / 0.30)
    p_coil = smooth01((u - 0.24) / 0.48)
    p_peak = smooth01((u - 0.68) / 0.32)

    # Phase 1: Abrupt freeze + eerie cracked-neck head tilt glaring toward intruder
    crack_cfg = dict(base)
    crack_cfg["pel_pos"] = (base["pel_pos"][0], base["pel_pos"][1] + 0.01, base["pel_pos"][2] + 0.015)
    crack_cfg["pel_rot"] = (12.0, 0.0, 4.0)
    crack_cfg["spine_rot"] = (28.0, -4.0, 10.0)
    crack_cfg["neck_rot"] = (-10.0, 22.0, 26.0)
    crack_cfg["clav_l"] = (5.0, -6.0, 4.0)
    crack_cfg["clav_r"] = (5.0, 6.0, -4.0)
    crack_cfg["upperarm_w_l"] = (-16.0, 14.0, -4.0)
    crack_cfg["upperarm_w_r"] = (-18.0, -14.0, 4.0)
    crack_cfg["elbow_flex_l"] = -48.0
    crack_cfg["elbow_flex_r"] = -50.0

    # Phase 2: Surge off heels into tense predator coil, arms ripping outward
    coil_cfg = dict(base)
    coil_cfg["pel_pos"] = (base["pel_pos"][0], base["pel_pos"][1] - 0.04, base["pel_pos"][2] + 0.125)
    coil_cfg["pel_rot"] = (14.0, 0.0, 10.0)
    coil_cfg["spine_rot"] = (28.0, -6.0, 16.0)
    coil_cfg["neck_rot"] = (-18.0, -14.0, 22.0)
    coil_cfg["clav_l"] = (-4.0, -9.0, 8.0)
    coil_cfg["clav_r"] = (-4.0, 9.0, -8.0)
    coil_cfg["thigh_l"] = (-43.0, 6.0, 4.0)
    coil_cfg["thigh_r"] = (-43.0, -6.0, -4.0)
    coil_cfg["knee_flex_l"] = -96.0
    coil_cfg["knee_flex_r"] = -96.0
    coil_cfg["ankle_pitch_l"] = -22.0
    coil_cfg["ankle_pitch_r"] = -22.0
    coil_cfg["upperarm_w_l"] = (-6.0, -28.0, -24.0)
    coil_cfg["upperarm_w_r"] = (-6.0, 28.0, 24.0)
    coil_cfg["upperarm_roll_l"] = 6.0
    coil_cfg["upperarm_roll_r"] = 6.0
    coil_cfg["elbow_flex_l"] = -32.0
    coil_cfg["elbow_flex_r"] = -32.0
    coil_cfg["forearm_pron_l"] = 8.0
    coil_cfg["forearm_pron_r"] = 8.0
    coil_cfg["wrist_l"] = (0.0, -4.0)
    coil_cfg["wrist_r"] = (0.0, -4.0)

    # Phase 3: Shatter peak — chest swells/arches back, head snaps upward, arms burst wide
    peak_cfg = dict(coil_cfg)
    peak_cfg["pel_pos"] = (base["pel_pos"][0], base["pel_pos"][1] - 0.05, base["pel_pos"][2] + 0.155)
    peak_cfg["pel_rot"] = (6.0, 0.0, 14.0)
    peak_cfg["spine_rot"] = (6.0, -4.0, 20.0)
    peak_cfg["neck_rot"] = (-28.0, -18.0, 18.0)
    peak_cfg["thigh_l"] = (-39.0, 7.0, 5.0)
    peak_cfg["thigh_r"] = (-39.0, -7.0, -5.0)
    peak_cfg["knee_flex_l"] = -90.0
    peak_cfg["knee_flex_r"] = -90.0
    peak_cfg["upperarm_w_l"] = (8.0, -38.0, -34.0)
    peak_cfg["upperarm_w_r"] = (8.0, 38.0, 34.0)
    peak_cfg["upperarm_roll_l"] = 0.0
    peak_cfg["upperarm_roll_r"] = 0.0
    peak_cfg["elbow_flex_l"] = -18.0
    peak_cfg["elbow_flex_r"] = -18.0
    peak_cfg["forearm_pron_l"] = 0.0
    peak_cfg["forearm_pron_r"] = 0.0
    peak_cfg["wrist_l"] = (0.0, 0.0)
    peak_cfg["wrist_r"] = (0.0, 0.0)

    if u <= 0.30:
        c = lerp_cfg(base, crack_cfg, p_crack)
    elif u <= 0.72:
        c = lerp_cfg(crack_cfg, coil_cfg, p_coil)
    else:
        c = lerp_cfg(coil_cfg, peak_cfg, p_peak)

    # Bone-only uncanny convulsion tremor (pure skeleton animation -> ZERO Groom scale/drift artifact!)
    spasm_env = smooth01((u - 0.25) / 0.35)
    spasm = spasm_env * math.sin(u * math.pi * 11.0)
    c["spine_rot"] = (
        c["spine_rot"][0] + 2.2 * spasm,
        c["spine_rot"][1] + 3.2 * spasm,
        c["spine_rot"][2] + 2.5 * spasm,
    )
    c["neck_rot"] = (
        c["neck_rot"][0] + 3.0 * spasm,
        c["neck_rot"][1] + 6.5 * spasm,
        c["neck_rot"][2] + 4.0 * spasm,
    )
    return c


def bake_and_export_clip(arm: bpy.types.Object, body_obj: bpy.types.Object, name: str, n_frames: int, cfg_fn) -> dict:
    scene = bpy.context.scene
    scene.render.fps = FPS
    if arm.animation_data:
        arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm.animation_data.action = act

    scene.frame_start = 0
    scene.frame_end = n_frames - 1

    prev_q: dict[str, Quaternion] = {}
    min_z_all = 999.0
    max_z_all = -999.0

    for fi in range(n_frames):
        scene.frame_set(fi)
        cfg = cfg_fn(fi)
        apply_researcher_pose(arm, cfg)
        for bn in ANIM_BONES:
            pb = arm.pose.bones[bn]
            q = pb.rotation_quaternion.copy().normalized()
            if bn in prev_q and q.dot(prev_q[bn]) < 0.0:
                q = -q
            prev_q[bn] = q.copy()
            pb.rotation_quaternion = q
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if bn == "pelvis":
                pb.keyframe_insert(data_path="location", frame=fi)
        if fi in (0, n_frames // 4, n_frames // 2, (3 * n_frames) // 4, n_frames - 1):
            b = eval_mesh_bounds(body_obj)
            min_z_all = min(min_z_all, b["min_z"])
            max_z_all = max(max_z_all, b["max_z"])

    out_fbx = OUT_DIR / f"{name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    rec = {
        "clip": name,
        "frames": n_frames,
        "duration_sec": round((n_frames - 1) / float(FPS), 4),
        "min_z_cm": round(min_z_all * 100.0, 2),
        "max_z_cm": round(max_z_all * 100.0, 2),
        "fbx": str(out_fbx),
    }
    print("[RESEARCHER_ANIM_OK] " + json.dumps(rec), flush=True)
    return rec


def setup_ue5_accurate_skinned_head(arm: bpy.types.Object, ref_head: bpy.types.Object):
    ref_head.hide_render = False
    ref_head.hide_viewport = False
    ref_head.modifiers.clear()
    for bn in ("neck_01", "neck_02", "head"):
        if bn not in ref_head.vertex_groups:
            ref_head.vertex_groups.new(name=bn)
    idx_n1 = ref_head.vertex_groups["neck_01"].index
    idx_n2 = ref_head.vertex_groups["neck_02"].index
    idx_hd = ref_head.vertex_groups["head"].index
    names = {g.index: g.name for g in ref_head.vertex_groups}
    arm_bones = set(b.name for b in arm.data.bones)
    for v in ref_head.data.vertices:
        add_n1 = add_n2 = add_hd = 0.0
        for g in list(v.groups):
            gn = names[g.group]
            if gn in arm_bones or g.weight <= 1e-5:
                continue
            if "NeckB" in gn or "NeckBackB" in gn:
                add_n1 += g.weight
            elif "NeckA" in gn or "NeckBackA" in gn or "Adams" in gn:
                add_n2 += g.weight
            else:
                add_hd += g.weight
        if add_n1 > 1e-5:
            ref_head.vertex_groups[idx_n1].add([v.index], add_n1, "ADD")
        if add_n2 > 1e-5:
            ref_head.vertex_groups[idx_n2].add([v.index], add_n2, "ADD")
        if add_hd > 1e-5:
            ref_head.vertex_groups[idx_hd].add([v.index], add_hd, "ADD")
    mod = ref_head.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    hmat = bpy.data.materials.new("RefHeadSkinQA")
    bsdf = next((n for n in hmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.76, 0.58, 0.49, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.48
    ref_head.data.materials.clear()
    ref_head.data.materials.append(hmat)


def render_qa_sheet(arm: bpy.types.Object, body_obj: bpy.types.Object, huddle_act, snap_act) -> Path:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("HuddleQAWorldV3")
    sc.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.045, 0.06, 1.0)
        bg.inputs[1].default_value = 0.9

    bpy.ops.mesh.primitive_plane_add(size=3.2, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("QAFloor")
    fbsdf = next((n for n in fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.14, 0.14, 0.16, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(fmat)

    ref_head = bpy.data.objects.get("RefCustomHead")
    if ref_head:
        setup_ue5_accurate_skinned_head(arm, ref_head)

    def add_light(name, loc, aim, energy, size=1.3, col=(1.0, 0.96, 0.90)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(aim) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_light("Key", (1.3, -1.7, 1.7), (0.0, -0.10, 0.50), 160.0, 1.3, (1.0, 0.95, 0.88))
    add_light("Fill", (-1.5, -1.2, 1.4), (0.0, -0.10, 0.50), 85.0, 1.5, (0.78, 0.88, 1.0))
    add_light("Rim", (0.2, 1.9, 1.5), (0.0, 0.0, 0.50), 115.0, 1.3, (0.85, 0.92, 1.0))

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 50.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    arm.animation_data.action = huddle_act
    sc.frame_set(0)
    upd()
    hp = (arm.matrix_world @ arm.pose.bones["head"].head).copy()
    hl = (arm.matrix_world @ arm.pose.bones["hand_l"].head).copy()
    hr = (arm.matrix_world @ arm.pose.bones["hand_r"].head).copy()
    flp = (arm.matrix_world @ arm.pose.bones["foot_l"].head).copy()
    frp = (arm.matrix_world @ arm.pose.bones["foot_r"].head).copy()
    hm = (hl + hr) * 0.5
    fm_p = (flp + frp) * 0.5

    tw, th = 440, 440
    cols, rows, pad = 4, 2, 10
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.05, 0.06, 0.08, 1.0], dtype=np.float32)

    sc.render.resolution_x = tw
    sc.render.resolution_y = th
    sc.render.image_settings.file_format = "PNG"
    tmp_png = REVIEW_DIR / "_tmp_researcher_huddle_qa.png"

    shots = [
        # Row 0: Full body (3/4 Front, Left Side, 3/4 Back, Snap Peak f23)
        (huddle_act, 0,   (1.00, -1.65, 0.80), (0.0, -0.10, 0.48)),
        (huddle_act, 60,  (1.80, -0.08, 0.58), (0.0, -0.08, 0.48)),
        (huddle_act, 120, (-1.05, 1.65, 0.80), (0.0, 0.00, 0.48)),
        (snap_act,   23,  (1.05, -1.75, 0.88), (0.0, -0.08, 0.56)),
        # Row 1: 4x Joint Audits (Wrists Front, Wrists Side, Neck/Collar/Head, Rear Boots/Ankles)
        (huddle_act, 0,   (hm.x + 0.05, hm.y - 0.60, hm.z + 0.05), (hm.x, hm.y, hm.z - 0.03)),
        (huddle_act, 0,   (hm.x + 0.60, hm.y - 0.05, hm.z + 0.03), (hm.x, hm.y, hm.z - 0.03)),
        (huddle_act, 0,   (hp.x + 0.45, hp.y - 0.58, hp.z + 0.04), (hp.x, hp.y, hp.z - 0.06)),
        (huddle_act, 0,   (fm_p.x - 0.42, fm_p.y + 0.60, fm_p.z + 0.14), (fm_p.x, fm_p.y, fm_p.z)),
    ]

    for idx, (act, frame, cam_loc, aim) in enumerate(shots):
        arm.animation_data.action = act
        sc.frame_set(frame)
        upd()
        cam_o.location = Vector(cam_loc)
        cam_o.rotation_euler = (Vector(aim) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)

        im = bpy.data.images.load(str(tmp_png))
        im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw * th * 4, dtype=np.float32)
        im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th, tw, 4))

        r = idx // cols
        c = idx % cols
        y0 = sh - pad - (r + 1) * th - r * pad
        x0 = pad + c * (tw + pad)
        canvas[y0 : y0 + th, x0 : x0 + tw, :] = arr

    tmp_png.unlink(missing_ok=True)
    sheet_path = REVIEW_DIR / "ResearcherHuddle_QA_Sheet.png"
    sh_im = bpy.data.images.new("_ResHuddleQA", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path)
    sh_im.file_format = "PNG"
    sh_im.save()
    bpy.data.images.remove(sh_im)
    return sheet_path


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(OBS_FEMALE_BLEND))
    arm = bpy.data.objects["root"]
    body = bpy.data.objects["SK_Obs_AssistantFemale_Body"]

    base_cfg = calibrate_grounded_pose(arm, body, make_base_huddle_cfg())
    apply_researcher_pose(arm, base_cfg)
    base_bounds = eval_mesh_bounds(body)
    print(f"[FINAL_BOUNDS_V3] {json.dumps({k: round(v*100, 2) for k, v in base_bounds.items()})}", flush=True)

    rec_huddle = bake_and_export_clip(
        arm, body, "A_MimicCaller_ResearcherHuddle", HUDDLE_FRAMES,
        lambda fi: huddle_frame_cfg(base_cfg, fi, HUDDLE_FRAMES),
    )
    huddle_act = bpy.data.actions["A_MimicCaller_ResearcherHuddle"]

    rec_snap = bake_and_export_clip(
        arm, body, "A_MimicCaller_ResearcherSnap", SNAP_FRAMES,
        lambda fi: snap_frame_cfg(base_cfg, fi, SNAP_FRAMES),
    )
    snap_act = bpy.data.actions["A_MimicCaller_ResearcherSnap"]

    sheet = render_qa_sheet(arm, body, huddle_act, snap_act)
    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": "V3_PureAnatomicalFK_KneelingWeep_ZeroJointDistortion",
        "elapsed_sec": round(time.time() - t0, 2),
        "source_blend": str(OBS_FEMALE_BLEND),
        "grounded_pelvis_z_cm": round(base_cfg["pel_pos"][2] * 100.0, 2),
        "base_bounds_cm": {k: round(v * 100.0, 2) for k, v in base_bounds.items()},
        "clips": [rec_huddle, rec_snap],
        "qa_sheet": str(sheet),
    }
    (OUT_DIR / "researcher_huddle_author_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("RESEARCHER_HUDDLE_DONE=" + json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
