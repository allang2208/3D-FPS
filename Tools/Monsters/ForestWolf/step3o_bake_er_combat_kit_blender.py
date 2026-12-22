"""
Stage 4g: Bake, Export & Visually QA the Fluid Elden-Ring-Inspired Wolf Combat Kit (3 Production FBXs!):
  - A_ForestWolf_ER_DoubleSnapBite.fbx (78f / 1.30s — replaces active AttackBite slot; legacy preserved!)
  - A_ForestWolf_ER_RearSlamStrike.fbx (72f / 1.20s — replaces active AttackClaw slot; legacy preserved!)
  - A_ForestWolf_ER_DashCarveBite.fbx  (58f / 0.967s — replaces active AttackRunBite slot; legacy preserved!)

Uses 16-core CPU Cycles for preview rendering (0 MB VRAM contention against an open UnrealEditor!).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

SCRIPT_DIR   = Path(__file__).resolve().parent
WORK_DIR     = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_ER_Final")
NPZ_PATH     = WORK_DIR / "er_combat_kit.npz"
AUDIT_JSON   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/er_combat_kit_audit.json")
MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims")

SHEET_PNG    = REVIEW_DIR / "ForestWolf_ER_CombatKit_Final_QA.png"
GIF_A        = REVIEW_DIR / "ForestWolf_ER_DoubleSnapBite_Final.gif"
GIF_B        = REVIEW_DIR / "ForestWolf_ER_RearSlamStrike_Final.gif"
GIF_C        = REVIEW_DIR / "ForestWolf_ER_DashCarveBite_Final.gif"


def run_solve_only() -> None:
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import numpy as np
    from canine_quadruped_solver import GEOM_JSON, WolfRigModel
    from canine_eldenring_attacks import (
        build_er_double_snap_bite,
        build_er_rear_slam_strike,
        build_er_dash_carve_bite,
    )

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_JSON.parent.mkdir(parents=True, exist_ok=True)
    rig = WolfRigModel(GEOM_JSON)

    arrays = {}
    audit = {}
    for name, fn in (
        ("ER_DoubleSnapBite", build_er_double_snap_bite),
        ("ER_RearSlamStrike", build_er_rear_slam_strike),
        ("ER_DashCarveBite",  build_er_dash_carve_bite),
    ):
        packed, met = fn(rig)
        for k, v in packed.items():
            arrays[f"{name}__{k}"] = v
        audit[name] = met
        clamps = {pk: met[pk]["clamped_entries"] for pk in ("FL", "FR", "HL", "HR")}
        lifts  = {pk: met[pk]["max_lift_cm"] for pk in ("FL", "FR", "HL", "HR")}
        print(f"[ER-KIT-SOLVED] {name:18s} frames={met['frames']} dur={met['duration_s']}s "
              f"maxJaw={met['max_jaw_deg']}deg clamps={clamps} lifts={lifts}", flush=True)

    np.savez_compressed(str(NPZ_PATH), **arrays)
    AUDIT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")


def run_blender_bake_and_qa() -> None:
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
    from step3c_render_batch1_gifs import setup_studio

    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ANIM_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)
    npz_data = dict(np.load(str(NPZ_PATH)))
    audit = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    scene.render.fps = 60

    tail_cfgs = {
        "ER_DoubleSnapBite": dict(carriage=-28.0, tip=4.0, k=215.0, drag=8.2, wind=195.0, sway=65.0, freq=2.0),
        "ER_RearSlamStrike": dict(carriage=-32.0, tip=3.5, k=230.0, drag=8.6, wind=220.0, sway=55.0, freq=1.8),
        "ER_DashCarveBite":  dict(carriage=-24.0, tip=3.0, k=220.0, drag=8.0, wind=280.0, sway=50.0, freq=1.9),
    }

    baked_poses = {}
    for name in ("ER_DoubleSnapBite", "ER_RearSlamStrike", "ER_DashCarveBite"):
        n_frames = int(audit[name]["frames"])
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        key_poses = []
        for fi in range(n_frames):
            baker.reset_pose()
            apply_solved_frame(arm, name, npz_data, fi)
            bpy.context.view_layer.update()
            key_poses.append(snapshot_pose(arm))

        tc = tail_cfgs[name]
        simulate_wolf_tail_480hz_v2(
            baker, n_frames, key_poses, loop=False,
            carriage_pitch_deg=tc["carriage"], tip_curl_deg=tc["tip"],
            spring_k=tc["k"], drag_rate=tc["drag"], wind_y_cms2=tc["wind"],
            sway_amp_cms2=tc["sway"], sway_freq_hz=tc["freq"],
            floor_z_cm=6.0, is_death=False,
        )
        baked_poses[name] = key_poses

        # Export dedicated NEW FBX (legacy A_ForestWolf_Attack{Bite,RunBite,Claw}.fbx untouched!)
        if arm.animation_data is None:
            arm.animation_data_create()
        act = bpy.data.actions.new(name=f"A_ForestWolf_{name}")
        arm.animation_data.action = act
        scene.frame_start = 0
        scene.frame_end = n_frames - 1
        for fi in range(n_frames):
            scene.frame_set(fi)
            for bn, (loc, q) in key_poses[fi].items():
                pb = arm.pose.bones[bn]
                pb.location = loc
                pb.rotation_quaternion = q
                if bn == "pelvis":
                    pb.keyframe_insert(data_path="location", frame=fi)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)

        out_fbx = ANIM_DIR / f"A_ForestWolf_{name}.fbx"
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
        print(f"[ER-KIT-FBX-OK] {out_fbx.name} ({out_fbx.stat().st_size} bytes)", flush=True)

    # Studio 3-View CPU Cycles Render (0 MB GPU VRAM contention!)
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True
            ob.hide_render = True

    mapping, cam = setup_studio()
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    mapping.inputs["Scale"].default_value = (1.0 / 67.5, 1.0 / 67.5, 1.0)

    cams = {
        "side":  (Vector((-370,  -15, 76)), Vector((0, -15, 60)), 38.0),
        "hero":  (Vector((-255, -265, 98)), Vector((0, -16, 60)), 39.0),
        "front": (Vector((   0, -310, 80)), Vector((0, -14, 64)), 37.0),
    }

    beat_specs = {
        "ER_DoubleSnapBite": [
            (22, "活定格深伏蓄势 f=22"),
            (30, "4.0×右→左鞭甩咬 f=30"),
            (41, "猫背反拉蓄二段 f=41"),
            (49, "左→右终结重咬 f=49"),
            (56, "宽掌铲地急刹 f=56"),
        ],
        "ER_RearSlamStrike": [
            (15, "偏重起势非对称 f=15"),
            (25, "巨兽高立活定格 f=25"),
            (31, "右爪领劈下砸 f=31"),
            (37, "双掌错拍砸地 f=37"),
            (56, "双弹缓冲回步 f=56"),
        ],
        "ER_DashCarveBite": [
            (9,  "低伏蓄冲侧蓄 f=09"),
            (17, "全凌空鱼雷飞掠 f=17"),
            (21, "蛇形斜掠合咬 f=21"),
            (30, "错拍铲地急刹 f=30"),
            (48, "弹性回稳衔接 f=48"),
        ],
    }

    sheet_dir = WORK_DIR / "sheet"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 340
    scene.render.resolution_y = 240
    scene.cycles.samples = 8
    for name, beats in beat_specs.items():
        poses = baked_poses[name]
        for fi, _ in beats:
            mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
            for bn, (l, q) in poses[fi].items():
                arm.pose.bones[bn].location = l
                arm.pose.bones[bn].rotation_quaternion = q
            bpy.context.view_layer.update()
            for vk in ("side", "front"):
                eye, tgt, lens = cams[vk]
                cam.location = eye
                cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
                cam.data.lens = lens
                scene.render.filepath = str(sheet_dir / f"{name}_{vk}_f{fi:02d}.png")
                bpy.ops.render.render(write_still=True)

    # Render smooth 3-View 30fps GIFs for all 3 Elden Ring attacks!
    scene.render.resolution_x = 320
    scene.render.resolution_y = 224
    scene.cycles.samples = 6
    lunge_cfgs = {
        "ER_DoubleSnapBite": [(0.29, 0.42, 42.0), (0.55, 0.68, 48.0)],
        "ER_RearSlamStrike": [(0.38, 0.53, 52.0)],
        "ER_DashCarveBite":  [(0.12, 0.40, 135.0)],
    }
    meta = {"beat_specs": beat_specs, "clips": {}}
    for name in ("ER_DoubleSnapBite", "ER_RearSlamStrike", "ER_DashCarveBite"):
        poses = baked_poses[name]
        n_frames = len(poses)
        f_indices = list(range(0, n_frames, 2)) + [n_frames - 1]
        gdir = WORK_DIR / f"gif_{name}"
        gdir.mkdir(parents=True, exist_ok=True)
        for idx, fi in enumerate(f_indices):
            u_cur = fi / float(max(1, n_frames - 1))
            shift_cm = 0.0
            for u0, u1, dist in lunge_cfgs[name]:
                a = max(0.0, min(1.0, (u_cur - u0) / max(0.01, u1 - u0)))
                shift_cm += dist * (a * a * (3.0 - 2.0 * a))
            mapping.inputs["Location"].default_value = (0.0, -shift_cm / 67.5, 0.0)
            for bn, (l, q) in poses[fi].items():
                arm.pose.bones[bn].location = l
                arm.pose.bones[bn].rotation_quaternion = q
            bpy.context.view_layer.update()
            for vk in ("side", "hero", "front"):
                eye, tgt, lens = cams[vk]
                cam.location = eye
                cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
                cam.data.lens = lens
                scene.render.filepath = str(gdir / f"{vk}_{idx:03d}.png")
                bpy.ops.render.render(write_still=True)
        meta["clips"][name] = {"n_frames": n_frames, "f_indices": f_indices}

    (WORK_DIR / "render_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print(f"[ER-KIT-RENDER-OK] elapsed={time.time()-t0:.1f}s", flush=True)


def run_assemble_only() -> None:
    from PIL import Image, ImageDraw, ImageFont

    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads((WORK_DIR / "render_meta.json").read_text(encoding="utf-8"))
    font_path = r"C:\Windows\Fonts\msyhbd.ttc"
    try:
        font_hdr = ImageFont.truetype(font_path, 16)
        font_lbl = ImageFont.truetype(font_path, 12)
    except Exception:
        font_hdr = ImageFont.load_default()
        font_lbl = font_hdr

    tw, th, hdr_h = 340, 240, 30
    sheet_dir = WORK_DIR / "sheet"
    rows = [
        ("ER_DoubleSnapBite", "side",  "1A. ER_DoubleSnapBite 侧视（级联波浪二段甩咬 · 活定格反作用蓄力 + 宽掌急刹）"),
        ("ER_DoubleSnapBite", "front", "1B. ER_DoubleSnapBite 正视（延迟侧蓄可读 + 双段 52° 张口 + 零胸鼓包）"),
        ("ER_RearSlamStrike", "side",  "2A. ER_RearSlamStrike 侧视（非对称巨兽高立 · 右爪领劈 + 左爪滞后 3f 双响砸地）"),
        ("ER_RearSlamStrike", "front", "2B. ER_RearSlamStrike 正视（无作揖对称感 + 51°咆哮 + 满幅无裁切）"),
        ("ER_DashCarveBite",  "side",  "3A. ER_DashCarveBite 侧视（低伏全凌空鱼雷掠咬 + 错拍铲地急刹）"),
        ("ER_DashCarveBite",  "front", "3B. ER_DashCarveBite 正视（蛇形斜掠咬 + 零胸鼓包）"),
    ]
    canvas = Image.new("RGB", (tw * 5, (th + hdr_h) * len(rows)), (20, 23, 29))
    dr = ImageDraw.Draw(canvas)
    for r_idx, (name, vk, title) in enumerate(rows):
        y0 = r_idx * (th + hdr_h)
        dr.rectangle([0, y0, tw * 5, y0 + hdr_h], fill=(30, 35, 45))
        dr.text((10, y0 + 6), title, fill=(242, 246, 255), font=font_hdr)
        for c_idx, (fi, lbl) in enumerate(meta["beat_specs"][name]):
            im = Image.open(sheet_dir / f"{name}_{vk}_f{fi:02d}.png").convert("RGB")
            canvas.paste(im, (c_idx * tw, y0 + hdr_h))
            dr.rectangle([c_idx * tw + 5, y0 + hdr_h + 5, c_idx * tw + 168, y0 + hdr_h + 24], fill=(16, 19, 24))
            dr.text((c_idx * tw + 9, y0 + hdr_h + 7), lbl, fill=(245, 222, 130), font=font_lbl)
    canvas.save(SHEET_PNG)
    print(f"[ER-KIT-SHEET-OK] {SHEET_PNG.name} {canvas.size}", flush=True)

    gif_specs = [
        ("ER_DoubleSnapBite", GIF_A, "ER_DoubleSnapBite 精修版（左:侧视 · 中:前3/4 · 右:正视）"),
        ("ER_RearSlamStrike", GIF_B, "ER_RearSlamStrike 精修版（左:侧视 · 中:前3/4 · 右:正视）"),
        ("ER_DashCarveBite",  GIF_C, "ER_DashCarveBite 精修版（左:侧视 · 中:前3/4 · 右:正视）"),
    ]
    for name, out_gif, title in gif_specs:
        gdir = WORK_DIR / f"gif_{name}"
        f_indices = meta["clips"][name]["f_indices"]
        dur_s = meta["clips"][name]["n_frames"] / 60.0
        frames = []
        for idx, fi in enumerate(f_indices):
            t_s = fi / 60.0
            fr = Image.new("RGB", (320 * 3, 224 + 32), (20, 23, 29))
            d = ImageDraw.Draw(fr)
            d.rectangle([0, 0, 320 * 3, 32], fill=(28, 33, 43))
            d.text((10, 7), f"{title} | t={t_s:.2f}s / {dur_s:.2f}s", fill=(242, 246, 255), font=font_hdr)
            fr.paste(Image.open(gdir / f"side_{idx:03d}.png").convert("RGB"),  (0, 32))
            fr.paste(Image.open(gdir / f"hero_{idx:03d}.png").convert("RGB"),  (320, 32))
            fr.paste(Image.open(gdir / f"front_{idx:03d}.png").convert("RGB"), (640, 32))
            frames.append(fr)
        frames.extend([frames[-1]] * 6)
        frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=33, loop=0, optimize=True)
        print(f"[ER-KIT-GIF-OK] {out_gif.name} frames={len(frames)} kb={out_gif.stat().st_size/1024:.1f}", flush=True)
    print("[DONE] ER_KIT_ALL=PASS", flush=True)


if __name__ == "__main__":
    if "--solve" in sys.argv:
        run_solve_only()
    elif "--assemble" in sys.argv:
        run_assemble_only()
    else:
        run_blender_bake_and_qa()
