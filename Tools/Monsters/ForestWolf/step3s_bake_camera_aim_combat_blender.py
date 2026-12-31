"""
Stage 3s: Bake All 5 Camera-Facing Combat Clips (V2.4 CameraAim) on SKEL_CanineMaster (60fps)
and Render a True First-Person Standing Player Camera POV (Z=162cm, Dist=210cm) Before-vs-After
Visual QA Contact Sheet + 3/4 Hero Profile Verification!

Re-bakes (preserving Run/Walk/Trot/Idle/Death/Hit/Howl untouched):
  1. A_ForestWolf_AttackBite.fbx        (50f / 0.817s)
  2. A_ForestWolf_AttackClaw.fbx        (56f / 0.917s)
  3. A_ForestWolf_ER_DoubleSnapBite.fbx (64f / 1.050s)
  4. A_ForestWolf_ER_DashCarveBite.fbx  (52f / 0.850s)
  5. A_ForestWolf_AttackPounce.fbx      (64f / 1.050s)

Output:
  - FBX:    F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/A_ForestWolf_*.fbx
  - Review: F:/FPSGAMEData/ArtReviews/ForestWolf/20261229-CameraAimCombat/BeforeAfter_1P_POV_Compare.png
  - JSON:   F:/FPSGAMEData/ArtProduction/ForestWolf/CameraAimCombat_20261229/bake_receipt.json
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

SCRIPT_DIR   = Path(__file__).resolve().parent
COMBAT_NPZ   = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_CombatV2_20261222/combat_v2.npz")
COMBAT_AUDIT = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/combat_v2_audit.json")
MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
BEFORE_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/CameraAimCombat_20261229/Before/F_SourceAnims")
PROD_OUT     = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/CameraAimCombat_20261229")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/ForestWolf/20261229-CameraAimCombat")
WORK_DIR     = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_CameraAimCombat_20261229")


def enforce_quat_continuity(arm, key_poses: list[dict]) -> None:
    import numpy as np
    from mathutils import Quaternion

    n_frames = len(key_poses)
    for bn in arm.pose.bones.keys():
        qs = np.array([[p[bn][1].w, p[bn][1].x, p[bn][1].y, p[bn][1].z] for p in key_poses], dtype=float)
        for fi in range(1, n_frames):
            if float(np.dot(qs[fi], qs[fi - 1])) < 0.0:
                qs[fi] *= -1.0
        for fi in range(n_frames):
            key_poses[fi][bn] = (
                key_poses[fi][bn][0],
                Quaternion((qs[fi, 0], qs[fi, 1], qs[fi, 2], qs[fi, 3])).normalized(),
            )


def run_bake_and_qa() -> None:
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import bpy
    import numpy as np
    from mathutils import Vector
    from step3b_bake_forest_wolf_batch2_blender import (
        WolfRigBaker,
        apply_solved_frame,
        simulate_wolf_tail_480hz_v2,
        snapshot_pose,
    )
    from step3p_bake_combat_v2_blender import setup_studio_self_contained

    t0 = time.time()
    for d in (ANIM_DIR, PROD_OUT, REVIEW_DIR, WORK_DIR):
        d.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)
    combat_npz = dict(np.load(str(COMBAT_NPZ)))
    combat_audit = json.loads(COMBAT_AUDIT.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    scene.render.fps = 60

    def export_arm_fbx(asset_name: str, key_poses: list[dict]) -> dict:
        n_frames = len(key_poses)
        if arm.animation_data is None:
            arm.animation_data_create()
        act = bpy.data.actions.new(name=asset_name)
        arm.animation_data.action = act
        scene.frame_start = 0
        scene.frame_end = n_frames - 1

        prev_q = {}
        for fi in range(n_frames):
            scene.frame_set(fi)
            snap = key_poses[fi]
            for bn, (loc, q) in snap.items():
                qc = q.copy()
                if bn in prev_q and prev_q[bn].dot(qc) < 0.0:
                    qc.negate()
                prev_q[bn] = qc
                pb = arm.pose.bones[bn]
                pb.location = loc
                pb.rotation_quaternion = qc
                if bn == "pelvis":
                    pb.keyframe_insert(data_path="location", frame=fi)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)

        out_fbx = ANIM_DIR / f"{asset_name}.fbx"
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
        sz = out_fbx.stat().st_size
        print(f"[CAM-AIM-FBX-OK] {out_fbx.name:36s} frames={n_frames:2d} bytes={sz}", flush=True)
        return {"fbx": out_fbx.name, "frames": n_frames, "bytes": sz}

    combat_tail_cfgs = (
        ("AttackBite",        dict(carriage=-26.0, tip=3.5, k=215.0, drag=8.6, wind=160.0, sway=50.0, freq=2.0)),
        ("AttackClaw",        dict(carriage=-28.0, tip=3.5, k=220.0, drag=8.6, wind=185.0, sway=55.0, freq=1.9)),
        ("ER_DoubleSnapBite", dict(carriage=-28.0, tip=4.0, k=215.0, drag=8.4, wind=205.0, sway=60.0, freq=2.1)),
        ("ER_DashCarveBite",  dict(carriage=-20.0, tip=3.0, k=220.0, drag=8.2, wind=320.0, sway=45.0, freq=2.0)),
        ("AttackPounce",      dict(carriage=-18.0, tip=3.0, k=210.0, drag=8.0, wind=340.0, sway=35.0, freq=1.9)),
    )

    baked_poses = {}
    export_receipt = []
    for name, tc in combat_tail_cfgs:
        n_frames = int(combat_audit[name]["frames"])
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        key_poses = []
        for fi in range(n_frames):
            baker.reset_pose()
            apply_solved_frame(arm, name, combat_npz, fi)
            bpy.context.view_layer.update()
            key_poses.append(snapshot_pose(arm))

        simulate_wolf_tail_480hz_v2(
            baker, n_frames, key_poses, loop=False,
            carriage_pitch_deg=tc["carriage"], tip_curl_deg=tc["tip"],
            spring_k=tc["k"], drag_rate=tc["drag"], wind_y_cms2=tc["wind"],
            sway_amp_cms2=tc["sway"], sway_freq_hz=tc["freq"],
            floor_z_cm=6.0, is_death=False,
        )
        enforce_quat_continuity(arm, key_poses)
        baked_poses[name] = key_poses
        export_receipt.append(export_arm_fbx(f"A_ForestWolf_{name}", key_poses))

    # Load BEFORE poses from backed-up FBXs so we render an exact 1:1 Before-vs-After comparison!
    before_poses = {}
    for name, _ in combat_tail_cfgs:
        fbx_path = BEFORE_DIR / f"A_ForestWolf_{name}.fbx"
        bpy.context.view_layer.objects.active = arm
        if arm.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        before_objs = set(bpy.data.objects.keys())
        before_acts = set(bpy.data.actions.keys())
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        new_objs = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before_objs]
        new_acts = [bpy.data.actions[k] for k in bpy.data.actions.keys() if k not in before_acts]
        src_arm = next((o for o in new_objs if o.type == "ARMATURE"), None)
        n_frames = int(combat_audit[name]["frames"])
        snaps = []
        if src_arm is not None:
            for fi in range(n_frames):
                scene.frame_set(fi)
                bpy.context.view_layer.update()
                snaps.append({
                    pb.name: (pb.matrix_basis.to_translation().copy(), pb.matrix_basis.to_quaternion().copy())
                    for pb in src_arm.pose.bones
                    if pb.name in arm.pose.bones
                })
        before_poses[name] = snaps
        for o in new_objs:
            bpy.data.objects.remove(o, do_unlink=True)
        for a in new_acts:
            bpy.data.actions.remove(a, do_unlink=True)

    # Render TRUE 1P Standing Player Camera POV (eye at Y=-215cm, Z=162cm looking at wolf head Z=85cm!)
    # + 3/4 Side Profile so we verify BOTH 1P face-to-camera lock AND clean organic canine neck curve!
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True
            ob.hide_render = True

    mapping, cam = setup_studio_self_contained()
    # In SK_ForestWolf_Master.blend: 1 unit = 1 cm, wolf faces -Y, up is +Z!
    # Standing 1P player camera: 195 cm in front of wolf center (~135 cm from nose tip!), eye height 162 cm!
    cam_1p = (Vector((0.0, -210.0, 162.0)), Vector((0.0, -52.0, 82.0)), 26.0)
    cam_34 = (Vector((-215.0, -225.0, 108.0)), Vector((0.0, -22.0, 68.0)), 38.0)

    tiles_dir = WORK_DIR / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 420
    scene.render.resolution_y = 280
    scene.cycles.samples = 10

    # Key frames representing peak open-jaw / claw strike / pounce across all 5 attacks
    qa_rows = [
        ("AttackBite",        14, "AttackBite f14 (0.23s Peak Gape)"),
        ("AttackClaw",        19, "AttackClaw f19 (0.32s Claw Cleave)"),
        ("ER_DoubleSnapBite", 16, "DoubleSnap f16 (0.27s Bite 1)"),
        ("ER_DoubleSnapBite", 34, "DoubleSnap f34 (0.57s Bite 2)"),
        ("ER_DashCarveBite",  14, "DashCarve f14 (0.23s Lunge Bite)"),
        ("AttackPounce",      35, "Pounce f35 (0.58s Impact Chomp)"),
    ]

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    rendered_rows = []
    for row_i, (clip_name, fi, label) in enumerate(qa_rows):
        row_files = []
        for variant, pose_src, cam_cfg, tag in (
            ("BEFORE", before_poses[clip_name], cam_1p, "BEFORE_1P"),
            ("AFTER",  baked_poses[clip_name],  cam_1p, "AFTER_1P"),
            ("AFTER",  baked_poses[clip_name],  cam_34, "AFTER_34"),
        ):
            baker.reset_pose()
            snap = pose_src[min(fi, len(pose_src) - 1)]
            for bn, (l, q) in snap.items():
                if bn in arm.pose.bones:
                    arm.pose.bones[bn].location = l
                    arm.pose.bones[bn].rotation_quaternion = q
            bpy.context.view_layer.update()
            eye, tgt, lens = cam_cfg
            cam.location = eye
            cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            out_png = tiles_dir / f"r{row_i}_{clip_name}_f{fi:02d}_{tag}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            row_files.append((tag, str(out_png)))
        rendered_rows.append({"label": label, "files": row_files})

    sheet_path = REVIEW_DIR / "BeforeAfter_1P_POV_Compare.png"
    receipt = {
        "exported": export_receipt,
        "tiles_dir": str(tiles_dir),
        "qa_sheet": str(sheet_path),
        "elapsed_s": round(time.time() - t0, 2),
    }
    (PROD_OUT / "bake_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")

    # Compose contact sheet if Pillow is installed in Blender's Python (otherwise compose via system python)
    try:
        from PIL import Image, ImageDraw, ImageFont
        tw, th = 420, 280
        hdr_h = 52
        row_lbl_h = 26
        pad = 8
        cols = 3
        W = cols * tw + (cols + 1) * pad
        H = hdr_h + len(rendered_rows) * (th + row_lbl_h + pad) + pad
        canvas = Image.new("RGB", (W, H), (18, 20, 24))
        draw = ImageDraw.Draw(canvas)
        try:
            font_hdr = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 19)
            font_sub = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 14)
        except Exception:
            font_hdr = ImageFont.load_default()
            font_sub = ImageFont.load_default()

        draw.text((pad, 8), "ForestWolf 5-Attack Camera-Aim Upgrade | Standing 1P Camera (Z=162cm, D=210cm) BEFORE vs AFTER", fill=(240, 242, 248), font=font_hdr)
        col_titles = ["BEFORE (1P Player Camera POV)", "AFTER (1P Player Camera POV)", "AFTER (3/4 Neck & Jaw Profile)"]
        for ci, ct in enumerate(col_titles):
            cx = pad + ci * (tw + pad)
            col_c = (255, 130, 120) if ci == 0 else (120, 240, 150) if ci == 1 else (150, 205, 255)
            draw.text((cx + 6, hdr_h - 18), ct, fill=col_c, font=font_sub)

        for ri, rinfo in enumerate(rendered_rows):
            y0 = hdr_h + pad + ri * (th + row_lbl_h + pad)
            draw.text((pad + 4, y0), rinfo["label"], fill=(235, 220, 155), font=font_sub)
            for ci, (tag, fpath) in enumerate(rinfo["files"]):
                x0 = pad + ci * (tw + pad)
                im = Image.open(fpath).convert("RGB")
                canvas.paste(im, (x0, y0 + row_lbl_h))
        canvas.save(str(sheet_path))
    except ImportError:
        print("[STAGE3S-NOTE] PIL not present in Blender Python; tiles saved for external composition.", flush=True)
    print(f"[STAGE3S-OK] {sheet_path} elapsed={receipt['elapsed_s']}s", flush=True)


if __name__ == "__main__":
    run_bake_and_qa()
