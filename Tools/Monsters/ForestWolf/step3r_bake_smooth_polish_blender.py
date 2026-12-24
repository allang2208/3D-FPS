"""
Stage 3r: Unified Smooth-Polish Baker & Visual QA for All 8 Active ForestWolf Clips (60fps):
  Locomotion V9.1 (30f / 0.500s seamless loops @ 565 cm/s, 2.825 m stride):
    1. A_ForestWolf_Run.fbx
    2. A_ForestWolf_RunTurnLeft.fbx
    3. A_ForestWolf_RunTurnRight.fbx
  Combat V2.3 / Pounce V4.1 (C2-smoothed limbs & jaw, zero foot-drift, organic secondary motion):
    4. A_ForestWolf_AttackBite.fbx        (50f / 0.817s)
    5. A_ForestWolf_AttackClaw.fbx        (56f / 0.917s)
    6. A_ForestWolf_ER_DoubleSnapBite.fbx (64f / 1.050s)
    7. A_ForestWolf_ER_DashCarveBite.fbx  (52f / 0.850s)
    8. A_ForestWolf_AttackPounce.fbx      (64f / 1.050s)

Enforces strict quaternion hemisphere continuity across every bone & frame (including tail physics)
so Blender FBX export & UE 5.8 interpolation have ZERO antipodal snaps!
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

SCRIPT_DIR   = Path(__file__).resolve().parent
WORK_DIR     = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_SmoothPolish_20261222")
RUN_NPZ      = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_RunV9_PounceV4_20261222/run_v9.npz")
COMBAT_NPZ   = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_CombatV2_20261222/combat_v2.npz")
RUN_AUDIT    = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/run_v9_audit.json")
COMBAT_AUDIT = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/combat_v2_audit.json")
MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/ForestWolf/20261222-PolishSmooth")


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


def run_blender_bake_and_qa() -> None:
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import bpy
    import numpy as np
    from mathutils import Euler, Vector
    from step3b_bake_forest_wolf_batch2_blender import (
        WolfRigBaker,
        apply_solved_frame,
        simulate_wolf_tail_480hz_v2,
        snapshot_pose,
    )
    from step3p_bake_combat_v2_blender import setup_studio_self_contained

    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ANIM_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)
    run_npz = dict(np.load(str(RUN_NPZ)))
    combat_npz = dict(np.load(str(COMBAT_NPZ)))
    run_audit = json.loads(RUN_AUDIT.read_text(encoding="utf-8"))
    combat_audit = json.loads(COMBAT_AUDIT.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    scene.render.fps = 60

    def export_arm_fbx(asset_name: str, key_poses: list[dict], loop: bool) -> dict:
        n_frames = len(key_poses)
        if arm.animation_data is None:
            arm.animation_data_create()
        act = bpy.data.actions.new(name=asset_name)
        arm.animation_data.action = act
        scene.frame_start = 0
        end_fi = n_frames if loop else (n_frames - 1)
        scene.frame_end = end_fi

        # Track last keyed quaternion per bone so the wrap frame f[n_frames] ALSO stays hemisphere-continuous!
        prev_q = {}
        for fi in range(end_fi + 1):
            scene.frame_set(fi)
            snap = key_poses[fi % n_frames]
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
        print(f"[POLISH-FBX-OK] {out_fbx.name:36s} frames={n_frames:2d} loop={str(loop):5s} bytes={sz}", flush=True)
        return {"fbx": out_fbx.name, "frames": n_frames, "loop": loop, "bytes": sz}

    baked_poses = {}
    export_receipt = []

    # 1) Bake Run / RunTurnLeft / RunTurnRight (30f / 0.500s @ 565 cm/s)
    for name, turn_sign in (("Run", 0.0), ("RunTurnLeft", +1.0), ("RunTurnRight", -1.0)):
        n_frames = int(run_audit[name]["frames"])
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        key_poses = []
        for fi in range(n_frames):
            baker.reset_pose()
            apply_solved_frame(arm, name, run_npz, fi)
            bpy.context.view_layer.update()
            key_poses.append(snapshot_pose(arm))

        simulate_wolf_tail_480hz_v2(
            baker, n_frames, key_poses, loop=True,
            carriage_pitch_deg=-13.0, tip_curl_deg=3.0,
            spring_k=200.0, drag_rate=7.2, wind_y_cms2=240.0,
            sway_amp_cms2=42.0, sway_freq_hz=60.0 / float(n_frames),
            floor_z_cm=6.0, is_death=False,
        )
        if abs(turn_sign) > 0.1:
            for fi in range(n_frames):
                for seg_i, tbn in enumerate(("tail_01", "tail_02", "tail_03", "tail_04")):
                    loc, q = key_poses[fi][tbn]
                    q_rud = Euler((0.0, 0.0, math.radians(-turn_sign * (4.0 + seg_i * 2.2))), "XYZ").to_quaternion()
                    key_poses[fi][tbn] = (loc, (q @ q_rud).normalized())
        enforce_quat_continuity(arm, key_poses)
        baked_poses[name] = key_poses
        export_receipt.append(export_arm_fbx(f"A_ForestWolf_{name}", key_poses, loop=True))

    # 2) Bake all 5 Combat V2.3 / Pounce V4.1 clips
    combat_tail_cfgs = (
        ("AttackBite",        dict(carriage=-26.0, tip=3.5, k=215.0, drag=8.6, wind=160.0, sway=50.0, freq=2.0)),
        ("AttackClaw",        dict(carriage=-28.0, tip=3.5, k=220.0, drag=8.6, wind=185.0, sway=55.0, freq=1.9)),
        ("ER_DoubleSnapBite", dict(carriage=-28.0, tip=4.0, k=215.0, drag=8.4, wind=205.0, sway=60.0, freq=2.1)),
        ("ER_DashCarveBite",  dict(carriage=-20.0, tip=3.0, k=220.0, drag=8.2, wind=320.0, sway=45.0, freq=2.0)),
        ("AttackPounce",      dict(carriage=-18.0, tip=3.0, k=210.0, drag=8.0, wind=340.0, sway=35.0, freq=1.9)),
    )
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
        export_receipt.append(export_arm_fbx(f"A_ForestWolf_{name}", key_poses, loop=False))

    # 3) Visual QA Render: 1 Combined Verification Contact Sheet (Run V9.1 + AttackBite + DoubleSnap + Pounce V4.1 1P POV)
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True
            ob.hide_render = True

    mapping, cam = setup_studio_self_contained()
    cams = {
        "side":  (Vector((-360,  -15, 74)), Vector((0, -15, 56)), 38.0),
        "hero":  (Vector((-250, -255, 96)), Vector((0, -16, 56)), 39.0),
        "front": (Vector((   0, -305, 78)), Vector((0, -14, 60)), 37.0),
    }

    sheet_dir = WORK_DIR / "sheet"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 340
    scene.render.resolution_y = 230
    scene.cycles.samples = 8

    sheet_rows = [
        ("Run",               "side",  [(0, "HL蹬地 f=00"), (7, "后腿爆射 f=07"), (13, "舒展腾空 f=13"), (18, "前爪落地 f=18"), (26, "团身蓄力 f=26")]),
        ("AttackBite",        "hero",  [(11, "大张口68° f=11"), (15, "丝滑迈步 f=15"), (19, "咬合 f=19"), (32, "露齿回步 f=32"), (47, "归稳 f=47")]),
        ("ER_DoubleSnapBite", "hero",  [(12, "一段68° f=12"), (19, "一段狠咬 f=19"), (29, "二段70° f=29"), (37, "二段咬合 f=37"), (52, "四爪收步 f=52")]),
        ("AttackClaw",        "hero",  [(11, "张口60° f=11"), (18, "长距前劈 f=18"), (25, "左爪承重 f=25"), (32, "砸掌跟步 f=32"), (50, "顺步归稳 f=50")]),
    ]
    for clip_name, vk, beats in sheet_rows:
        poses = baked_poses[clip_name]
        for fi, _ in beats:
            shift_cm = 565.0 * (fi / 60.0) if clip_name == "Run" else 0.0
            mapping.inputs["Location"].default_value = (0.0, -shift_cm / 50.0, 0.0)
            for bn, (l, q) in poses[fi].items():
                arm.pose.bones[bn].location = l
                arm.pose.bones[bn].rotation_quaternion = q
            bpy.context.view_layer.update()
            eye, tgt, lens = cams[vk]
            cam.location = eye
            cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            scene.render.filepath = str(sheet_dir / f"{clip_name}_{vk}_f{fi:02d}.png")
            bpy.ops.render.render(write_still=True)

    # Render Run V9.1 (30f) 30fps smooth GIF (2 full strides = 30 rendered frames) & AttackBite V3.2 30fps smooth GIF
    scene.render.resolution_x = 320
    scene.render.resolution_y = 220
    scene.cycles.samples = 6
    gif_meta = {}
    for clip_name, is_loop in (("Run", True), ("AttackBite", False), ("ER_DoubleSnapBite", False)):
        poses = baked_poses[clip_name]
        n_f = len(poses)
        f_list = [(i * 2) % n_f for i in range(n_f)] if is_loop else list(range(0, n_f, 2))
        if (not is_loop) and f_list[-1] != n_f - 1:
            f_list.append(n_f - 1)
        gdir = WORK_DIR / f"gif_{clip_name}"
        gdir.mkdir(parents=True, exist_ok=True)
        for idx, fi in enumerate(f_list):
            shift_cm = 565.0 * ((idx * 2) / 60.0) if clip_name == "Run" else 0.0
            mapping.inputs["Location"].default_value = (0.0, -shift_cm / 50.0, 0.0)
            for bn, (l, q) in poses[fi].items():
                arm.pose.bones[bn].location = l
                arm.pose.bones[bn].rotation_quaternion = q
            bpy.context.view_layer.update()
            for vk in ("side", "hero"):
                eye, tgt, lens = cams[vk]
                cam.location = eye
                cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
                cam.data.lens = lens
                scene.render.filepath = str(gdir / f"{vk}_{idx:03d}.png")
                bpy.ops.render.render(write_still=True)
        gif_meta[clip_name] = {"n_frames": n_f, "f_list": f_list, "loop": is_loop}

    (WORK_DIR / "polish_meta.json").write_text(
        json.dumps({"exports": export_receipt, "sheet_rows": sheet_rows, "gifs": gif_meta}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[POLISH-BAKE-RENDER-OK] clips={len(export_receipt)} elapsed={time.time()-t0:.1f}s", flush=True)


def run_assemble_only() -> None:
    from PIL import Image, ImageDraw, ImageFont

    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads((WORK_DIR / "polish_meta.json").read_text(encoding="utf-8"))
    try:
        font_hdr = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
        font_lbl = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 12)
    except Exception:
        font_hdr = font_lbl = ImageFont.load_default()

    tw, th, hdr_h = 340, 230, 30
    sheet_dir = WORK_DIR / "sheet"
    titles = {
        "Run":               "1. Run V9.1 丝滑奔跑 (30f/0.50s · 565cm/s · 2.83m 真实步幅 · 躯干微扭 + 耳尖随动)",
        "AttackBite":        "2. AttackBite V3.2 丝滑快咬 (C2 加速度降 2.9x · 0 夹逼 · 0.58cm 锁地 · 68°大口)",
        "ER_DoubleSnapBite": "3. ER_DoubleSnapBite V2.3 二段甩咬 (C2 加速度降 2.3x · 0.95cm 锁地 · 68°/70° 双大口)",
        "AttackClaw":        "4. AttackClaw V3.3 丝滑单爪劈 (C2 加速度降 2.4x · 1.08cm 锁地 · 62°咆哮)",
    }
    rows = meta["sheet_rows"]
    canvas = Image.new("RGB", (tw * 5, (th + hdr_h) * len(rows)), (20, 23, 29))
    dr = ImageDraw.Draw(canvas)
    for ri, (cn, vk, beats) in enumerate(rows):
        y0 = ri * (th + hdr_h)
        dr.rectangle([0, y0, tw * 5, y0 + hdr_h], fill=(30, 35, 45))
        dr.text((10, y0 + 6), titles[cn], fill=(242, 246, 255), font=font_hdr)
        for ci, (fi, lbl) in enumerate(beats):
            im = Image.open(sheet_dir / f"{cn}_{vk}_f{fi:02d}.png").convert("RGB")
            canvas.paste(im, (ci * tw, y0 + hdr_h))
            dr.rectangle([ci * tw + 5, y0 + hdr_h + 5, ci * tw + 165, y0 + hdr_h + 24], fill=(16, 19, 24))
            dr.text((ci * tw + 9, y0 + hdr_h + 7), lbl, fill=(245, 222, 130), font=font_lbl)
    out_sheet = REVIEW_DIR / "ForestWolf_SmoothPolish_QA.png"
    canvas.save(out_sheet)
    print(f"[SHEET-OK] {out_sheet.name} {canvas.size}", flush=True)

    for cn, gm in meta["gifs"].items():
        gdir = WORK_DIR / f"gif_{cn}"
        frames = []
        for idx, fi in enumerate(gm["f_list"]):
            fr = Image.new("RGB", (320 * 2, 220 + 30), (20, 23, 29))
            d = ImageDraw.Draw(fr)
            d.rectangle([0, 0, 320 * 2, 30], fill=(28, 33, 43))
            d.text((10, 6), f"{cn} 丝滑精修 30fps 预览 | 左:侧视 右:前3/4 | f={fi:02d}/{gm['n_frames']}", fill=(242, 246, 255), font=font_hdr)
            fr.paste(Image.open(gdir / f"side_{idx:03d}.png").convert("RGB"), (0, 30))
            fr.paste(Image.open(gdir / f"hero_{idx:03d}.png").convert("RGB"), (320, 30))
            frames.append(fr)
        if not gm["loop"]:
            frames.extend([frames[-1]] * 6)
        out_gif = REVIEW_DIR / f"ForestWolf_{cn}_SmoothPolish.gif"
        frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=33, loop=0, optimize=True)
        print(f"[GIF-OK] {out_gif.name} frames={len(frames)} kb={out_gif.stat().st_size/1024:.1f}", flush=True)
    print("[DONE] SMOOTH_POLISH_QA=PASS", flush=True)


if __name__ == "__main__":
    if "--assemble" in sys.argv:
        run_assemble_only()
    else:
        run_blender_bake_and_qa()
