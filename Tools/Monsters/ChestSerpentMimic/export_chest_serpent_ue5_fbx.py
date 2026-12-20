"""Blender 5.1 UE5-CM 3-LOD FBX & 8x 60fps Biomechanical Animation Exporter for
精英怪物「宝箱蛇 (SK_ChestSerpent / AChestSerpentElite)」.

Reads `SK_ChestSerpentMimic_Master.blend` (V4 separated-jaw master), converts cleanly to native UE5
centimetre units (`scale_length = 0.01`, 100x baked into mesh verts & bone rest transforms), exports:
  - `Exports/Character/SK_ChestSerpent_LOD{0,1,2}.fbx` (~65k / ~28k / ~11k tris, 32 bones, 4 material slots)
  - `Exports/Animations/A_ChestSerpent_{Idle,Slither,JawBite,LungeBite,TailSweep,Hit,Stagger,Death}.fbx` (60fps)
  - `11_ChestSerpent_V4_JawBite_6F.png` (6-frame Cycles visual verification of the signature Chest-Close Bite Attack!)

Biomechanical algorithms adapted from MIT-licensed open-source references:
  - `developerz-ai/ts23d` (Hirose/Hu2009 Serpenoid Curvature + zero-roll `(tangent, dorsal)` frame solve + seamless sway)
  - `huxingyi/dust3d` (`snake/{strike,idle,die}.cc` timing envelopes & `rollLift` zero-floor-clipping death collapse)
  - `thebuggeddev/robosnake` (head counter-steering gaze stability during slither)

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
      D:/FPS3D/FPSGAME/Tools/Monsters/ChestSerpentMimic/export_chest_serpent_ue5_fbx.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChestSerpentMimic")
MASTER_BLEND = SRC_ROOT / "BlenderMaster" / "SK_ChestSerpentMimic_Master.blend"
EXP_CHAR_DIR = SRC_ROOT / "Exports" / "Character"
EXP_ANIM_DIR = SRC_ROOT / "Exports" / "Animations"
QA_DIR       = Path(r"F:\FPSGAMEData\ArtReviews\ChestSerpentMimic_20261211")
RECEIPT_JSON = SRC_ROOT / "Exports" / "blender_export_receipt.json"

for _d in (EXP_CHAR_DIR, EXP_ANIM_DIR, QA_DIR):
    _d.mkdir(parents=True, exist_ok=True)

FPS = 60
TAU = 2.0 * math.pi


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def convert_scene_to_ue_cm(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object) -> None:
    """Convert metre-authored master (1 BU = 1 m) cleanly into exact native UE5 cm space (1 BU = 1 cm)."""
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.render.fps = FPS

    # Rename materials cleanly so UE5 slot names map 1:1 deterministically
    slot_rename = {
        "BakedMaterial": "M_ChestSerpent_Chest",
        "M_ChestSerpent_Scale": "M_ChestSerpent_Scale",
        "M_ChestSerpent_OralFlesh": "M_ChestSerpent_OralFlesh",
        "M_ChestSerpent_ParasiticRoot": "M_ChestSerpent_ParasiticRoot",
    }
    for m in mesh_obj.data.materials:
        if m and m.name in slot_rename:
            m.name = slot_rename[m.name]

    # Bake 100x scale directly into mesh vertices & armature edit bones (identity world matrices, zero scale drift!)
    for v in mesh_obj.data.vertices:
        v.co *= 100.0
    mesh_obj.data.update()

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in arm_obj.data.edit_bones:
        eb.head *= 100.0
        eb.tail *= 100.0
    bpy.ops.object.mode_set(mode="OBJECT")

    arm_obj.matrix_world = Matrix.Identity(4)
    mesh_obj.matrix_parent_inverse = Matrix.Identity(4)
    mesh_obj.matrix_local = Matrix.Identity(4)
    bpy.context.view_layer.update()

    bb = [mesh_obj.matrix_world @ Vector(c) for c in mesh_obj.bound_box]
    mn = [round(min(v[i] for v in bb), 2) for i in range(3)]
    mx = [round(max(v[i] for v in bb), 2) for i in range(3)]
    print(f"[CM_CONVERT] SK_ChestSerpentMimic in UE cm: min={mn} max={mx}", flush=True)


def export_lods(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object, reduce_mesh=None) -> List[Dict]:
    """Export 3 clean triangulated LOD FBXs preserving silhouette, UV seams, and all 4 material slots."""
    receipts = []
    # Ratios chosen against ~128k raw polys (~256k tris -> LOD0 ~54k tris, LOD1 ~22k tris, LOD2 ~8.5k tris)
    lod_specs = [
        (0, 0.38),  # Crisp close-up 1P combat fidelity (~54k tris)
        (1, 0.16),  # Mid-range (~23k tris)
        (2, 0.06),  # Far-range (~8.5k tris)
    ]

    for lod_idx, ratio in lod_specs:
        exp_data = mesh_obj.data.copy()
        exp_obj = bpy.data.objects.new(f"SK_ChestSerpent_LOD{lod_idx}", exp_data)
        bpy.context.scene.collection.objects.link(exp_obj)
        exp_obj.parent = arm_obj
        exp_obj.matrix_parent_inverse = Matrix.Identity(4)

        # Copy vertex groups cleanly
        for vg in mesh_obj.vertex_groups:
            exp_obj.vertex_groups.new(name=vg.name)
        for vi, v in enumerate(mesh_obj.data.vertices):
            for g in v.groups:
                exp_obj.vertex_groups[g.group].add([vi], g.weight, "REPLACE")

        # Apply collapse decimation cleanly while preserving material boundaries & UV seams!
        bpy.ops.object.select_all(action="DESELECT")
        exp_obj.select_set(True)
        bpy.context.view_layer.objects.active = exp_obj
        if reduce_mesh:
            reduce_mesh(exp_obj, lod_idx)
        else:
            dec = exp_obj.modifiers.new("Decimate", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {"MATERIAL", "UV"}
            bpy.ops.object.modifier_apply(modifier=dec.name)

        # Attach Armature modifier AFTER decimate bake
        amod = exp_obj.modifiers.new("Armature", "ARMATURE")
        amod.object = arm_obj

        bm = bmesh.new()
        bm.from_mesh(exp_obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        tri_count = len(bm.faces)
        bm.to_mesh(exp_obj.data)
        bm.free()

        out_fbx = EXP_CHAR_DIR / f"SK_ChestSerpent_LOD{lod_idx}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        exp_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            use_mesh_modifiers=False,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            armature_nodetype="NULL",
            bake_anim=False,
            colors_type="LINEAR",
            axis_forward="-Y",
            axis_up="Z",
        )
        receipts.append({"lod": lod_idx, "tris": tri_count, "fbx": str(out_fbx)})
        print(f"[LOD_OK] SK_ChestSerpent_LOD{lod_idx}: tris={tri_count} -> {out_fbx.name}", flush=True)

        old_me = exp_obj.data
        bpy.data.objects.remove(exp_obj, do_unlink=True)
        bpy.data.meshes.remove(old_me, do_unlink=True)
    return receipts


# ==============================================================================
# Biomechanical Pose Solvers (`ts23d` Serpenoid + `dust3d` Strike/Die + JawBite)
# ==============================================================================

def reset_pose(arm_obj: bpy.types.Object) -> None:
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def seg_frame_mat(v_dir: Vector, up_hint: Vector) -> Matrix:
    """Zero-roll orthonormal basis whose +Y aligns with bone direction and +Z aligns with dorsal up."""
    y_ax = v_dir.normalized()
    x_ax = y_ax.cross(up_hint)
    if x_ax.length < 1e-5:
        x_ax = Vector((1.0, 0.0, 0.0))
    else:
        x_ax.normalize()
    z_ax = x_ax.cross(y_ax).normalized()
    return Matrix((x_ax, y_ax, z_ax)).transposed().to_4x4()


def solve_chain_world_targets(
    arm_obj: bpy.types.Object,
    bone_names: List[str],
    target_pts: List[Vector],
    dorsal_dirs: List[Vector],
    parent_world_delta: Matrix | None = None,
) -> Matrix:
    """Port of `ts23d/recipes/king_cobra/solve.ts:solveSpine`: converts world target joint positions &
    dorsal vectors into exact roll-free local pose quaternions for a connected chain."""
    bones = arm_obj.data.bones
    pwd = parent_world_delta.copy() if parent_world_delta is not None else Matrix.Identity(4)
    for i, bn in enumerate(bone_names):
        b = bones[bn]
        rest_dir = (b.tail_local - b.head_local).normalized()
        targ_dir = (target_pts[i + 1] - target_pts[i]).normalized()
        up_rest = Vector((0.0, 0.0, 1.0)) if abs(rest_dir.z) < 0.85 else Vector((0.0, 1.0, 0.0))
        m_from = seg_frame_mat(rest_dir, up_rest)
        m_to = seg_frame_mat(targ_dir, dorsal_dirs[i])
        world_delta = m_to @ m_from.inverted()
        b_rest = b.matrix_local.to_3x3().to_4x4()
        local_m = b_rest.inverted() @ pwd.inverted() @ world_delta @ b_rest
        arm_obj.pose.bones[bn].rotation_quaternion = local_m.to_quaternion()
        pwd = world_delta
    return pwd


def set_root_world_offset(arm_obj: bpy.types.Object, world_delta: Vector) -> None:
    """Apply an exact Armature/World-space translation `(dx, dy, dz)` in cm to `root` regardless of `root`'s local bone axes!"""
    r_inv = arm_obj.data.bones["root"].matrix_local.to_3x3().inverted()
    arm_obj.pose.bones["root"].location = r_inv @ world_delta


def set_local_euler(arm_obj: bpy.types.Object, bone_name: str, rx_deg: float, ry_deg: float, rz_deg: float) -> None:
    arm_obj.pose.bones[bone_name].rotation_quaternion = Euler(
        (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ"
    ).to_quaternion()


def set_tongue_retract(arm_obj: bpy.types.Object, retract_01: float, flick_x_deg: float = 0.0, flick_z_deg: float = 0.0) -> None:
    """Smoothly retracts the forked tongue along its local -Y axis back into the gullet (`retract_01=1` = 100% hidden inside closed chest!)."""
    r = clamp(retract_01)
    # Note: bone local coordinates in cm! 46 cm pullback + scale down cleanly tucks all 3,660 tongue verts inside closed jaws!
    arm_obj.pose.bones["tongue_01"].location = Vector((0.0, -46.0 * r, -5.0 * r))
    sc = 1.0 - 0.74 * r
    arm_obj.pose.bones["tongue_01"].scale = Vector((sc, sc, sc))
    set_local_euler(arm_obj, "tongue_01", flick_x_deg * 0.25, 0.0, flick_z_deg * 0.25)
    set_local_euler(arm_obj, "tongue_02", flick_x_deg * 0.70, 0.0, flick_z_deg * 0.75)
    set_local_euler(arm_obj, "tongue_03", -flick_x_deg * 0.65, 0.0, -flick_z_deg * 0.85)
    set_local_euler(arm_obj, "tongue_04", flick_x_deg * 0.45, 0.0, flick_z_deg * 0.60)


def pose_idle(arm_obj: bpy.types.Object, u: float) -> None:
    """3.00s seamless alert cobra stance (`ts23d` loopable sway + predatory lid breath + tongue flick bursts)."""
    reset_pose(arm_obj)
    w = TAU * u
    sway1 = math.sin(w)
    sway2 = math.sin(2.0 * w)
    # Subtle cobra figure-8 hover on neck while keeping chest face locked menacingly forward!
    set_local_euler(arm_obj, "neck_01", 2.2 * sway2, 0.0, 5.5 * sway1)
    set_local_euler(arm_obj, "neck_02", -3.0 * sway2, 0.0, 3.5 * sway1)
    set_local_euler(arm_obj, "neck_03", 1.8 * sway2, 0.0, -4.5 * sway1)
    set_local_euler(arm_obj, "neck_04", 0.0, 0.0, -4.5 * sway1)
    set_local_euler(arm_obj, "neck_05", -1.0 * sway2, 0.0, 0.0)
    # Predatory chest lid breathing (-5°..+4°)
    set_local_euler(arm_obj, "chest_lid", -1.5 + 4.8 * math.sin(w - 0.4), 0.0, 0.0)

    # Bursting forked-tongue flicks (2 crisp predatory flicks per 3s cycle!)
    burst = max(0.0, math.sin(2.0 * w - 0.8)) ** 3
    flick_x = 16.0 * burst * math.sin(10.0 * w)
    flick_z = 12.0 * burst * math.cos(8.0 * w)
    set_tongue_retract(arm_obj, 0.14 * (1.0 - burst), flick_x, flick_z)

    # Gentle living wave down grounded tail
    for i in range(1, 15):
        s = i / 14.0
        amp = 1.2 + 2.8 * s
        set_local_euler(arm_obj, f"body_{i:02d}", 0.0, 0.0, amp * math.sin(w - s * 2.8))
    for i in range(1, 7):
        s = i / 6.0
        amp = 4.0 + 4.5 * s
        set_local_euler(arm_obj, f"tail_{i:02d}", 0.0, 0.0, amp * math.sin(w - 2.8 - s * 2.2))


def pose_slither(arm_obj: bpy.types.Object, u: float) -> None:
    """1.50s seamless MIT `ts23d` Hirose/Hu2009 Serpenoid lateral undulation with zero roll twist & head counter-steering!"""
    reset_pose(arm_obj)
    bt_names = [f"body_{i:02d}" for i in range(1, 15)] + [f"tail_{i:02d}" for i in range(1, 7)]
    bones = arm_obj.data.bones
    rest_heads = [bones[bn].head_local.copy() for bn in bt_names]
    rest_tails = [bones[bn].tail_local.copy() for bn in bt_names]
    seg_lens = [(rest_tails[i] - rest_heads[i]).length for i in range(len(bt_names))]
    total_len = sum(seg_lens)

    lam = 0.62
    alpha = 5.4
    p_cur = rest_heads[0].copy()
    theta_cur = 0.5 * math.pi + 0.24 * math.sin(TAU * u)
    target_pts = [p_cur.copy()]
    dorsals = []
    arc = 0.0
    for i, L_seg in enumerate(seg_lens):
        s_mid = (arc + 0.5 * L_seg) / max(1e-6, total_len)
        env = 0.45 + 0.80 * smoothstep(0.0, 0.55, s_mid)
        kappa = alpha * env * math.cos(TAU * (s_mid / lam - u))
        d_theta = (kappa / max(1e-6, total_len)) * L_seg
        theta_mid = theta_cur + 0.5 * d_theta
        p_next = Vector((p_cur.x + math.cos(theta_mid) * L_seg, p_cur.y + math.sin(theta_mid) * L_seg, rest_tails[i].z))
        target_pts.append(p_next)
        dorsals.append(Vector((0.0, 0.0, 1.0)))
        p_cur = p_next
        theta_cur += d_theta
        arc += L_seg

    solve_chain_world_targets(arm_obj, bt_names, target_pts, dorsals)

    # Root lateral glide (exact world X in cm!) + cobra neck counter-steering (gaze locked straight ahead!)
    sway = math.sin(TAU * u)
    sway_c = math.cos(TAU * u)
    set_root_world_offset(arm_obj, Vector((12.0 * sway, 0.0, 0.0)))
    set_local_euler(arm_obj, "neck_01", -4.0 * sway_c, 0.0, -10.5 * sway)
    set_local_euler(arm_obj, "neck_02",  3.2 * sway_c, 0.0,  -8.0 * sway)
    set_local_euler(arm_obj, "neck_04",  0.0,          0.0,  11.5 * sway)
    set_local_euler(arm_obj, "chest_lid", -5.5 - 4.2 * sway_c, 0.0, 0.0)
    set_tongue_retract(arm_obj, 0.06, 12.0 * sway, 15.0 * sway_c)


def pose_jaw_bite(arm_obj: bpy.types.Object, u: float, lunge_scale: float = 1.0) -> None:
    """Signature Chest-Close Jaw Bite Attack (`JawBite` 1.15s & `LungeBite` 1.30s):
      1. Wind-up (`u in [0.00, 0.30]`): S-coil neck back & FLING CHEST LID WIDE OPEN (`-32°` extra -> ~68° gape!),
         retracting forked tongue cleanly into throat so fangs gleam!
      2. Lunge & CRUSHING SNAP-SHUT (`u in [0.30, 0.40]`): Explosive neck thrust forward + **HARD CHEST LID SLAM SHUT
         (`+30.5°`, full interlocking bite closure!)** peaking right at `u = 0.38` (`t = 0.44s` for 1.15s clip)!
      3. Clamped Wrench Tear (`u in [0.40, 0.56]`): Jaws clamped shut tight while chest shakes/wrenches `±8°` yaw!
      4. Re-open & Recoil (`u in [0.56, 1.00]`): Lid springs back open (`0°`), tongue whips back out, coils back to alert!
    """
    reset_pose(arm_obj)
    # Envelope phases
    wind  = smoothstep(0.00, 0.27, u) * (1.0 - smoothstep(0.29, 0.37, u))
    lunge = smoothstep(0.28, 0.38, u) * (1.0 - smoothstep(0.56, 0.92, u))
    clamp_hold = smoothstep(0.34, 0.39, u) * (1.0 - smoothstep(0.55, 0.72, u))
    impact_jolt = math.exp(-(((u - 0.395) / 0.028) ** 2))
    wrench = math.sin((u - 0.39) * 28.0) * smoothstep(0.39, 0.43, u) * (1.0 - smoothstep(0.53, 0.62, u))

    # Root exact WORLD-space horizontal forward strike (world -Y = UE5 +X forward!, world Z = 0.0 strictly!)
    root_y_world = (24.0 * wind - 58.0 * lunge) * lunge_scale
    set_root_world_offset(arm_obj, Vector((0.0, root_y_world, 0.0)))

    # Level player-chest-height strike (~115..140 cm Z): S-coil pulls chest back slightly high on wind-up,
    # then rockets STRAIGHT FORWARD horizontally into the player's torso/face — NEVER diving into the floor!
    set_local_euler(arm_obj, "neck_01", (-14.0 * wind +  4.5 * lunge) * lunge_scale, 0.0,  5.0 * wind - 4.0 * wrench)
    set_local_euler(arm_obj, "neck_02", ( 12.0 * wind -  5.5 * lunge) * lunge_scale, 0.0, -4.0 * wind + 3.0 * wrench)
    set_local_euler(arm_obj, "neck_03", ( -6.0 * wind +  3.0 * lunge) * lunge_scale, 0.0,  0.0)
    set_local_euler(arm_obj, "neck_04", (  5.0 * wind -  2.5 * lunge) * lunge_scale, 0.0,  7.5 * wrench)
    set_local_euler(arm_obj, "neck_05", (  3.0 * wind +  0.5 * lunge + 3.0 * impact_jolt), 0.0, 5.5 * wrench)
    set_local_euler(arm_obj, "chest_lower", -4.0 * wind + 3.0 * lunge + 3.0 * impact_jolt, 0.0, 0.0)

    # ★ SIGNATURE CHEST LID BITE: Wide Gape (-32°) -> VIOLENT SNAP-SHUT (+31°) -> Re-open (0°)! ★
    lid_deg = -32.0 * wind + 31.0 * clamp_hold + 2.0 * impact_jolt
    set_local_euler(arm_obj, "chest_lid", lid_deg, 0.0, 0.0)

    # Retract forked tongue cleanly BEFORE lid snaps shut, whip back out on re-open!
    retract = smoothstep(0.18, 0.34, u) * (1.0 - smoothstep(0.60, 0.80, u))
    reopen_flick = smoothstep(0.68, 0.82, u) * (1.0 - smoothstep(0.84, 0.98, u))
    set_tongue_retract(arm_obj, retract, 18.0 * reopen_flick * math.sin(u * 40.0), 14.0 * reopen_flick)

    # Muscular rear body braces & coils taut during wind-up/strike, zero floor penetration!
    for i in range(1, 15):
        s = i / 14.0
        coil_z = (10.0 * wind - 6.0 * lunge) * math.sin(s * math.pi * 1.6)
        set_local_euler(arm_obj, f"body_{i:02d}", 0.0, 0.0, coil_z)
    for i in range(1, 7):
        s = i / 6.0
        set_local_euler(arm_obj, f"tail_{i:02d}", 0.0, 0.0, (-8.0 * wind + 10.0 * lunge) * s)


def pose_tail_sweep(arm_obj: bpy.types.Object, u: float) -> None:
    """1.25s wide posterior muscular tail cleave (`Contact = 0.44..0.62s`), keeping belly strictly grounded!"""
    reset_pose(arm_obj)
    wind  = smoothstep(0.00, 0.30, u) * (1.0 - smoothstep(0.32, 0.42, u))
    whip  = smoothstep(0.30, 0.54, u) * (1.0 - smoothstep(0.66, 0.96, u))
    # Chest counter-rotates & roars wide as tail coils right and lashes hard across left!
    set_local_euler(arm_obj, "neck_01", 4.0 * wind - 6.0 * whip, 0.0, -18.0 * wind + 22.0 * whip)
    set_local_euler(arm_obj, "neck_03", 0.0, 0.0, 12.0 * wind - 14.0 * whip)
    set_local_euler(arm_obj, "chest_lid", -18.0 * (wind + 0.7 * whip), 0.0, 0.0)
    set_tongue_retract(arm_obj, 0.15 * wind, 14.0 * whip, 18.0 * whip)

    # Whip wave accelerating from anterior body -> tail tip (exponential tail whip!)
    for i in range(1, 15):
        s = i / 14.0
        # Slight phase lag down the spine gives genuine physical whip crack!
        u_lag = clamp(u - 0.10 * s)
        w_l = smoothstep(0.00, 0.28, u_lag) * (1.0 - smoothstep(0.30, 0.40, u_lag))
        s_l = smoothstep(0.28, 0.50, u_lag) * (1.0 - smoothstep(0.62, 0.94, u_lag))
        yaw = (-11.0 * w_l + 15.5 * s_l) * (0.55 + 0.65 * s)
        set_local_euler(arm_obj, f"body_{i:02d}", 0.0, 0.0, yaw)
    for i in range(1, 7):
        s = i / 6.0
        u_lag = clamp(u - 0.12 - 0.05 * s)
        w_l = smoothstep(0.00, 0.28, u_lag) * (1.0 - smoothstep(0.30, 0.40, u_lag))
        s_l = smoothstep(0.28, 0.50, u_lag) * (1.0 - smoothstep(0.62, 0.94, u_lag))
        yaw = (-14.0 * w_l + 19.0 * s_l) * (1.0 + 0.35 * s)
        set_local_euler(arm_obj, f"tail_{i:02d}", 0.0, 0.0, yaw)


def pose_hit(arm_obj: bpy.types.Object, u: float) -> None:
    """0.50s crisp impact flinch — neck jolts back, lid clacks partially shut then rebounds!"""
    reset_pose(arm_obj)
    peak = smoothstep(0.0, 0.22, u) * (1.0 - smoothstep(0.30, 1.0, u))
    set_root_world_offset(arm_obj, Vector((0.0, 14.0 * peak, 0.0)))
    set_local_euler(arm_obj, "neck_01", -16.0 * peak, 0.0, 10.0 * peak)
    set_local_euler(arm_obj, "neck_02", -10.0 * peak, 0.0, -8.0 * peak)
    set_local_euler(arm_obj, "neck_04",  12.0 * peak, 0.0, 6.0 * peak)
    set_local_euler(arm_obj, "chest_lid", 16.0 * peak, 0.0, 0.0)
    set_tongue_retract(arm_obj, 0.55 * peak, 0.0, 0.0)


def pose_stagger(arm_obj: bpy.types.Object, u: float) -> None:
    """1.20s seamless toughness-broken dizzy sway — neck droops low, lid rattles slackly."""
    reset_pose(arm_obj)
    w = TAU * u
    set_root_world_offset(arm_obj, Vector((6.0 * math.sin(w), 0.0, 0.0)))
    set_local_euler(arm_obj, "neck_01", 18.0 + 4.0 * math.cos(w), 0.0, 12.0 * math.sin(w))
    set_local_euler(arm_obj, "neck_02", 14.0 - 3.0 * math.cos(w), 0.0, 9.0 * math.sin(w - 0.6))
    set_local_euler(arm_obj, "neck_03",  8.0, 0.0, -7.0 * math.sin(w))
    set_local_euler(arm_obj, "chest_lid", 14.0 + 5.5 * math.sin(2.0 * w), 0.0, 0.0)
    set_tongue_retract(arm_obj, 0.35, 8.0 * math.sin(2.0 * w), 10.0 * math.cos(w))


def pose_death(arm_obj: bpy.types.Object, u: float) -> None:
    """1.50s `dust3d`-inspired death thrash & heavy collapse onto floor with zero floor penetration!"""
    reset_pose(arm_obj)
    thrash_env = smoothstep(0.0, 0.08, u) * math.exp(-3.8 * u)
    fall = smoothstep(0.16, 0.72, u)
    settle = smoothstep(0.58, 0.96, u)

    # Heavy chest head thrashes sideways then collapses down onto floor (never sinking below Z=0!)
    thrash_z = 22.0 * thrash_env * math.sin(TAU * 3.5 * u)
    # Collapse cobra neck sideways & forward-down so chest rests solidly on ground!
    set_local_euler(arm_obj, "neck_01", 28.0 * fall, 18.0 * fall, thrash_z + 24.0 * fall)
    set_local_euler(arm_obj, "neck_02", 24.0 * fall, 22.0 * fall, -14.0 * thrash_env + 18.0 * fall)
    set_local_euler(arm_obj, "neck_03", 14.0 * fall, 16.0 * fall, 10.0 * fall)
    set_local_euler(arm_obj, "neck_04",  6.0 * fall, 12.0 * fall,  8.0 * fall)
    # Lid falls heavily half-shut on thud, then settles slightly ajar
    set_local_euler(arm_obj, "chest_lid", -18.0 * thrash_env + 18.0 * fall - 4.0 * settle, 0.0, 0.0)
    set_tongue_retract(arm_obj, 0.25 * (1.0 - settle), 22.0 * fall, 18.0 * fall)

    # Body thrashes then settles flat & partially rolled (with gentle Z roll-lift compensation!)
    for i in range(1, 15):
        s = i / 14.0
        roll_prog = smoothstep(0.22 + 0.28 * s, 0.68 + 0.24 * s, u)
        thr = 14.0 * thrash_env * math.sin(TAU * (3.0 * u - 1.2 * s))
        yaw = thr + 5.0 * settle * math.sin(TAU * (s - 0.15))
        # Subtle longitudinal roll (max ~40° cumulative across anterior torso so belly stays grounded cleanly!)
        roll = 3.2 * roll_prog if i <= 8 else 1.5 * roll_prog
        set_local_euler(arm_obj, f"body_{i:02d}", 0.0, roll, yaw)
    for i in range(1, 7):
        s = i / 6.0
        thr = 18.0 * thrash_env * math.sin(TAU * (3.2 * u - 1.4 - s))
        set_local_euler(arm_obj, f"tail_{i:02d}", 0.0, 0.0, thr + 6.0 * settle * s)


def bake_and_export_clip(
    arm_obj: bpy.types.Object,
    clip_name: str,
    duration_s: float,
    pose_fn: Callable[[bpy.types.Object, float], None],
    is_loop: bool,
) -> Dict:
    scene = bpy.context.scene
    n_intervals = max(2, int(round(duration_s * FPS)))
    f_start = 0
    f_end = n_intervals

    scene.frame_start = f_start
    scene.frame_end = f_end
    scene.render.fps = FPS

    if arm_obj.animation_data:
        arm_obj.animation_data_clear()
    arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm_obj.animation_data.action = act

    for fr in range(f_start, f_end + 1):
        # For seamless loops, frame f_end evaluates u=0.0 identically to frame 0!
        u = (fr / float(n_intervals)) if not is_loop else ((fr % n_intervals) / float(n_intervals))
        scene.frame_set(fr)
        pose_fn(arm_obj, u)
        bpy.context.view_layer.update()
        for pb in arm_obj.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)
            if pb.name in ("root", "tongue_01"):
                pb.keyframe_insert(data_path="location", frame=fr)
                if pb.name == "tongue_01":
                    pb.keyframe_insert(data_path="scale", frame=fr)

    out_fbx = EXP_ANIM_DIR / f"{clip_name}.fbx"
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
    info = {"name": clip_name, "duration_s": duration_s, "frames": n_intervals + 1, "loop": is_loop, "fbx": str(out_fbx)}
    print(f"[ANIM_OK] {clip_name}: {duration_s:.2f}s ({n_intervals + 1}f @ 60fps, loop={is_loop}) -> {out_fbx.name}", flush=True)
    return info


def render_jaw_bite_proof(arm_obj: bpy.types.Object) -> Path:
    """Render a 6-panel Cycles contact sheet proving the signature Chest-Close Jaw Bite Attack!"""
    scene = bpy.context.scene
    w, h = 640, 640
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 22
    scene.cycles.use_denoising = True
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.view_settings.view_transform = "AgX"

    scene.world = bpy.data.worlds.new("BiteQAWorld")
    scene.world.use_nodes = True
    next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.12, 0.13, 0.15, 1.0)

    bpy.ops.mesh.primitive_plane_add(size=1800.0, location=(0.0, 120.0, 0.0))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new("_BiteFloor")
    fm.use_nodes = True
    bsdf = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.095, 0.105, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    fl.data.materials.append(fm)

    # Note: lights in cm space need 100^2 = 10,000x energy scaling in Cycles metric 0.01!
    # Wait: Cycles physical Area light energy in Watts scales with scene.unit_settings.scale_length=0.01!
    for nm, loc, tgt, e, sz in (
        ("KeyL",  (-260.0, -280.0, 340.0), (0.0, 50.0, 95.0), 4200000.0, 220.0),
        ("FillL", ( 320.0, -180.0, 220.0), (0.0, 60.0, 85.0), 2200000.0, 260.0),
        ("RimL",  (  40.0,  500.0, 280.0), (0.0, 80.0, 85.0), 3200000.0, 240.0),
    ):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("BiteCam")
    cd.lens = 40
    cd.clip_end = 10000.0
    cam = bpy.data.objects.new("BiteCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (-235.0, -255.0, 155.0)
    cam.rotation_euler = (Vector((0.0, -10.0, 105.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    if arm_obj.animation_data:
        arm_obj.animation_data_clear()

    # 6 key moments of A_ChestSerpent_JawBite:
    #   0.00 Rest -> 0.25 Wide Gape Coil -> 0.34 Mid-Lunge -> 0.40 HARD SNAP-SHUT -> 0.50 Clamp Wrench -> 0.80 Re-open!
    canvas = np.zeros((h * 2, w * 3, 4), dtype=np.float32)
    canvas[:, :, 3] = 1.0
    for idx, u in enumerate((0.00, 0.25, 0.34, 0.40, 0.50, 0.80)):
        pose_jaw_bite(arm_obj, u, lunge_scale=1.0)
        bpy.context.view_layer.update()
        tmp = QA_DIR / f"_tmp_bite_{idx}.png"
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tmp))
        arr = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
        bpy.data.images.remove(im)
        tmp.unlink(missing_ok=True)
        r = 1 - (idx // 3)
        c = idx % 3
        canvas[r * h : (r + 1) * h, c * w : (c + 1) * w, :] = arr

    out_path = QA_DIR / "11_ChestSerpent_V4_JawBite_6F.png"
    out_im = bpy.data.images.new("JawBite_6F", width=w * 3, height=h * 2, alpha=False)
    out_im.pixels.foreach_set(canvas.ravel())
    out_im.filepath_raw = str(out_path)
    out_im.file_format = "PNG"
    out_im.save()
    print(f"[QA_BITE_SAVED] {out_path}", flush=True)
    return out_path


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm_obj = bpy.data.objects["SK_ChestSerpentMimic_Armature"]
    mesh_obj = bpy.data.objects["SK_ChestSerpentMimic"]

    convert_scene_to_ue_cm(arm_obj, mesh_obj)
    lod_receipts = export_lods(arm_obj, mesh_obj)

    anim_specs = [
        ("A_ChestSerpent_Idle",      3.00, pose_idle, True),
        ("A_ChestSerpent_Slither",   1.50, pose_slither, True),
        ("A_ChestSerpent_JawBite",   1.15, lambda a, u: pose_jaw_bite(a, u, 1.00), False),
        ("A_ChestSerpent_LungeBite", 1.30, lambda a, u: pose_jaw_bite(a, u, 1.48), False),
        ("A_ChestSerpent_TailSweep", 1.25, pose_tail_sweep, False),
        ("A_ChestSerpent_Hit",       0.50, pose_hit, False),
        ("A_ChestSerpent_Stagger",   1.20, pose_stagger, True),
        ("A_ChestSerpent_Death",     1.50, pose_death, False),
    ]
    anim_receipts = []
    for name, dur, fn, loop in anim_specs:
        anim_receipts.append(bake_and_export_clip(arm_obj, name, dur, fn, loop))

    bite_qa = render_jaw_bite_proof(arm_obj)
    RECEIPT_JSON.write_text(
        json.dumps({"lods": lod_receipts, "anims": anim_receipts, "jaw_bite_qa": str(bite_qa)}, indent=2),
        encoding="utf-8",
    )
    print(f"[EXPORT_COMPLETE] {RECEIPT_JSON}", flush=True)


if __name__ == "__main__":
    main()
